"""Recorte local OSM via Geofabrik e candidatos de sites (F1-11)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import tempfile
import unicodedata
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from psycopg.types.json import Jsonb
from psycopg.rows import dict_row

from ics.fetch import Fetcher
from ics.importers.cnpj import app_connection
from ics.storage import StorageManager


SOURCE_URL = "https://download.geofabrik.de/south-america/brazil/sudeste/sudeste-261201.osm.pbf"
EXTRACT_DATE = date(2026, 12, 1)
ATTRIBUTION = "© OpenStreetMap contributors"
LICENSE_URL = "https://opendatacommons.org/licenses/odbl/1-0/"
GROUP = "osm/geofabrik/sudeste/20261201/3548906"
EXTRACTOR_VERSION = "osm_sites_v1"
PROTOCOLO = "osm_sites_v1"
MAX_PBF_BYTES = 900_000_000
MAX_FEATURES = 250_000
_TAG_KEYS = {"name", "brand", "amenity", "shop", "craft", "office", "healthcare",
             "website", "contact:website", "url", "opening_hours"}
_OSM_SEGMENTS = {
    ("shop", "supermarket"): "supermercados", ("shop", "bakery"): "padarias",
    ("shop", "hairdresser"): "saloes_beleza", ("shop", "chemist"): "farmacias",
    ("shop", "pet"): "pet_shops", ("shop", "clothes"): "lojas_vestuario",
    ("shop", "shoes"): "lojas_vestuario", ("shop", "convenience"): "mercearias_acougues",
    ("shop", "butcher"): "mercearias_acougues", ("amenity", "restaurant"): "restaurantes",
    ("amenity", "fast_food"): "lanchonetes", ("amenity", "cafe"): "lanchonetes",
    ("amenity", "bar"): "bares", ("amenity", "pub"): "bares",
    ("amenity", "pharmacy"): "farmacias", ("amenity", "clinic"): "clinicas",
    ("amenity", "doctors"): "consultorios", ("amenity", "dentist"): "consultorios",
    ("amenity", "veterinary"): "pet_shops", ("amenity", "school"): "escolas_cursos",
    ("amenity", "gym"): "academias", ("office", "estate_agent"): "imobiliarias",
    ("office", "accountant"): "contabilidade_juridico", ("office", "lawyer"): "contabilidade_juridico",
    ("craft", "car_repair"): "oficinas_mecanicas",
}
_TRACKING = {"fbclid", "gclid"}
_TRIGRAM_THRESHOLD = 0.55
_GRID_DEGREES = 0.005


def normalize_site_url(value: str | None) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    if "://" not in value:
        value = "https://" + value
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname or parsed.username:
            return None
        host = parsed.hostname.encode("idna").decode("ascii").lower()
        if parsed.port and parsed.port != (443 if parsed.scheme.lower() == "https" else 80):
            host += f":{parsed.port}"
        query = urlencode([(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
                           if k.lower() not in _TRACKING and not k.lower().startswith("utm_")])
        path = parsed.path.rstrip("/") or "/"
        return urlunsplit((parsed.scheme.lower(), host, path, query, ""))
    except (UnicodeError, ValueError):
        return None


def _normalize_text(value: str | None) -> str:
    if not value:
        return ""
    ascii_text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().upper()
    return " ".join(re.findall(r"[A-Z0-9]+", ascii_text))


def _trigrams(value: str) -> set[str]:
    padded = f"  {value} "
    return {padded[i:i + 3] for i in range(len(padded) - 2)}


def trigram_similarity(left: str, right: str) -> float:
    a, b = _trigrams(_normalize_text(left)), _trigrams(_normalize_text(right))
    return 0.0 if not a or not b else 2 * len(a & b) / (len(a) + len(b))


def distance_meters(a: tuple[float, float], b: tuple[float, float]) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    hav = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6_371_008.8 * 2 * math.asin(min(1.0, math.sqrt(hav)))


def _ring_centroid(ring):
    points = [(float(p[0]), float(p[1])) for p in ring if len(p) >= 2]
    if len(points) < 3:
        return None
    if points[0] == points[-1]:
        points.pop()
    cross = [points[i][0] * points[(i + 1) % len(points)][1]
             - points[(i + 1) % len(points)][0] * points[i][1] for i in range(len(points))]
    area6 = 3 * sum(cross)
    if abs(area6) < 1e-15:
        return None
    return (sum((points[i][0] + points[(i + 1) % len(points)][0]) * cross[i]
                for i in range(len(points))) / area6,
            sum((points[i][1] + points[(i + 1) % len(points)][1]) * cross[i]
                for i in range(len(points))) / area6,
            area6 / 6)


def _point_from_object(obj):
    if obj.is_node():
        return (obj.location.lon, obj.location.lat) if obj.location.valid() else None
    if obj.is_area():
        rings = []
        for outer in obj.outer_rings():
            rings.append([(n.lon, n.lat) for n in outer if n.location.valid()])
            rings.extend([(n.lon, n.lat) for n in inner if n.location.valid()]
                         for inner in obj.inner_rings(outer))
        weighted = [_ring_centroid(r) for r in rings]
        weighted = [r for r in weighted if r]
        total = sum(r[2] for r in weighted)
        if abs(total) > 1e-15:
            return (sum(r[0] * r[2] for r in weighted) / total,
                    sum(r[1] * r[2] for r in weighted) / total)
        points = [p for ring in rings for p in ring]
        return (sum(x for x, _ in points) / len(points), sum(y for _, y in points) / len(points)) if points else None
    if obj.is_way():
        points = [(n.lon, n.lat) for n in obj.nodes if n.location.valid()]
        return (sum(x for x, _ in points) / len(points), sum(y for _, y in points) / len(points)) if points else None
    return None


def _belongs_to_bbox(point, bbox):
    return point is not None and bbox[0] <= point[0] <= bbox[2] and bbox[1] <= point[1] <= bbox[3]


def extract_pois(pbf_path: Path, bbox: tuple[float, float, float, float], *, index_path: Path):
    """Retém POIs dentro do bbox; pyosmium lê o PBF e guarda o índice de nós em disco."""
    import osmium

    rows = {}
    processor = osmium.FileProcessor(pbf_path).with_locations(f"sparse_file_array,{index_path}").with_areas()
    for obj in processor:
        if not (obj.is_node() or obj.is_way() or obj.is_area()):
            continue
        tags = {tag.k: tag.v for tag in obj.tags}
        is_category = any(tags.get(k) for k in ("amenity", "shop", "craft", "office", "healthcare"))
        has_site = any(tags.get(k) for k in ("website", "contact:website", "url"))
        if not (is_category or (has_site and tags.get("name"))):
            continue
        point = _point_from_object(obj)
        if not _belongs_to_bbox(point, bbox):
            continue
        if obj.is_area():
            osm_type, osm_id = ("w", obj.orig_id()) if obj.from_way() else ("r", obj.orig_id())
        else:
            osm_type, osm_id = ("n", obj.id) if obj.is_node() else ("w", obj.id)
        allowed = {k: v for k, v in tags.items()
                   if k in _TAG_KEYS or (k.startswith("addr:") and k not in {"addr:phone", "addr:email"})}
        rows[(osm_type, osm_id)] = {
            "osm_type": osm_type, "osm_id": osm_id, "osm_version": obj.version,
            "geom": point, "tags": allowed,
        }
        if len(rows) > MAX_FEATURES:
            raise ValueError(f"Recorte excedeu o limite de {MAX_FEATURES} POIs")
    return [rows[k] for k in sorted(rows)]


def _build_spatial_index(pois: list[dict]):
    index = {}
    for poi in pois:
        lon, lat = poi["geom"]
        index.setdefault((math.floor(lon / _GRID_DEGREES), math.floor(lat / _GRID_DEGREES)), []).append(poi)
    return index


def match_candidate(establishment: dict, pois: list[dict] | dict):
    """Casamento por endereço, distância e trigramas; empate ou score baixo não casa."""
    ep = establishment.get("point")
    if not ep:
        return {"status": "nao_localizado", "candidates": []}
    street = _normalize_text(establishment.get("logradouro"))
    number = re.sub(r"[^A-Z0-9]", "", _normalize_text(establishment.get("numero")))
    cep = re.sub(r"\D", "", establishment.get("cep") or "")
    name = establishment.get("nome_fantasia") or establishment.get("razao_social") or ""
    if isinstance(pois, dict):
        gx, gy = math.floor(ep[0] / _GRID_DEGREES), math.floor(ep[1] / _GRID_DEGREES)
        nearby = (poi for dx in range(-2, 3) for dy in range(-2, 3)
                  for poi in pois.get((gx + dx, gy + dy), ()))
    else:
        nearby = iter(pois)
    candidates = []
    for poi in nearby:
        tags = poi["tags"]
        point = poi["geom"]
        distance = distance_meters(ep, point)
        poi_street = _normalize_text(tags.get("addr:street"))
        poi_number = re.sub(r"[^A-Z0-9]", "", _normalize_text(tags.get("addr:housenumber")))
        poi_cep = re.sub(r"\D", "", tags.get("addr:postcode", ""))
        level, limit = ("exato", 80) if number and number == poi_number else (
            ("logradouro", 200) if street and street == poi_street else (
                ("cep", 500) if cep and cep == poi_cep else (None, 0)))
        if level is None or distance > limit:
            continue
        similarity = max(trigram_similarity(name, tags.get("name", "")),
                         trigram_similarity(name, tags.get("brand", "")))
        osm_segment = next((_OSM_SEGMENTS[(key, value)] for key, value in
                            (("shop", tags.get("shop")), ("amenity", tags.get("amenity")),
                             ("craft", tags.get("craft")), ("office", tags.get("office")))
                            if (key, value) in _OSM_SEGMENTS), None)
        segment_match = bool(establishment.get("segmento") and osm_segment == establishment["segmento"])
        score = (similarity * 0.65 + (0.2 if level == "exato" else 0.1 if level == "logradouro" else 0)
                 + (0.15 if segment_match else 0))
        if score >= _TRIGRAM_THRESHOLD:
            candidates.append({"poi": poi, "level": level, "distance_m": round(distance, 2),
                               "score": score, "segment_match": segment_match})
    candidates.sort(key=lambda c: (-c["score"], c["distance_m"], c["poi"]["osm_type"], c["poi"]["osm_id"]))
    if not candidates:
        return {"status": "nao_casado", "candidates": []}
    if len(candidates) > 1 and abs(candidates[0]["score"] - candidates[1]["score"]) < 1e-9:
        return {"status": "empate", "candidates": candidates}
    return {"status": "provavel", **candidates[0], "candidates": candidates}


def _read_osm_records(pbf_path, bbox, extract_date):
    with tempfile.TemporaryDirectory(prefix="ics-osm-index-") as index_dir:
        rows = extract_pois(Path(pbf_path), bbox, index_path=Path(index_dir) / "locations.data")
    return [{**row, "extract_date": extract_date} for row in rows]


def _current_establishments(conn, known_at: datetime):
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(
        """SELECT state.entity_id, entity.chave_natural AS cnpj,
                  max(state.valor->>'logradouro') FILTER (WHERE state.atributo='endereco') AS logradouro,
                  max(state.valor->>'tipo_logradouro') FILTER (WHERE state.atributo='endereco') AS tipo_logradouro,
                  max(state.valor->>'numero') FILTER (WHERE state.atributo='endereco') AS numero,
                  max(state.valor->>'cep') FILTER (WHERE state.atributo='endereco') AS cep,
                  max(state.valor->>'nome') FILTER (WHERE state.atributo='nome_fantasia') AS nome_fantasia,
                  max(state.valor->>'nome') FILTER (WHERE state.atributo='razao_social') AS razao_social,
                  max(state.valor #>> '{}') FILTER (WHERE state.atributo='segmento') AS segmento,
                  max(ST_X(obs.valor_geom)) FILTER (WHERE state.atributo='geo') AS lon,
                  max(ST_Y(obs.valor_geom)) FILTER (WHERE state.atributo='geo') AS lat
           FROM public.estado_em(current_date, %s) state
           JOIN public.entity entity ON entity.id=state.entity_id
           LEFT JOIN public.observation obs ON obs.id=state.observation_id
           WHERE entity.tipo='estabelecimento_cadastral'
             AND state.atributo IN ('endereco','nome_fantasia','razao_social','segmento','geo')
             AND EXISTS (
                 SELECT 1 FROM public.estado_em(current_date, %s) address
                 WHERE address.entity_id=state.entity_id AND address.atributo='endereco'
                   AND address.valor->>'municipio'='7079'
             )
           GROUP BY state.entity_id, entity.chave_natural
           HAVING bool_or(obs.valor_geom IS NOT NULL) FILTER (WHERE state.atributo='geo')""",
            (known_at, known_at),
        ).fetchall()
    establishments = []
    for row in rows:
        item = dict(row)
        item["point"] = (item.pop("lon"), item.pop("lat"))
        item["logradouro"] = " ".join(filter(None, (item.get("tipo_logradouro"), item.get("logradouro"))))
        establishments.append(item)
    return establishments


def _register_match_results(conn, run_id, digest, clip_hash, run_date, establishments, pois):
    from ics.temporal import load_config

    index = _build_spatial_index(pois)
    totals = {"provavel": 0, "nao_casado": 0, "empate": 0, "nao_localizado": 0}
    levels = {"exato": 0, "logradouro": 0, "cep": 0}
    samples = []
    evidence_ref = f"storage://sha256/{clip_hash}"
    load_config(conn)
    for offset in range(0, len(establishments), 200):
        with conn.transaction():
            batch = establishments[offset:offset + 200]
            for establishment in batch:
                result = match_candidate(establishment, index)
                totals[result["status"]] += 1
                candidates = result["candidates"]
                if result["status"] == "provavel":
                    levels[result["level"]] += 1
                best = result if result["status"] == "provavel" else None
                poi = best["poi"] if best else None
                conn.execute(
                    """INSERT INTO public.osm_match_result
                       (extract_date,entity_id,ingestion_run_id,status,nivel,distancia_m,score,osm_type,osm_id,candidatos)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                       ON CONFLICT (extract_date,entity_id) DO UPDATE SET
                         ingestion_run_id=excluded.ingestion_run_id,
                         status=excluded.status,nivel=excluded.nivel,distancia_m=excluded.distancia_m,
                         score=excluded.score,osm_type=excluded.osm_type,osm_id=excluded.osm_id,
                         candidatos=excluded.candidatos""",
                    (run_date, establishment["entity_id"], run_id, result["status"],
                     best["level"] if best else None, best["distance_m"] if best else None,
                     best["score"] if best else None, poi["osm_type"] if poi else None,
                     poi["osm_id"] if poi else None,
                     Jsonb([{"osm_type": c["poi"]["osm_type"], "osm_id": c["poi"]["osm_id"],
                             "nivel": c["level"], "distancia_m": c["distance_m"], "score": round(c["score"], 6)}
                            for c in candidates])),
                )
                if poi:
                    tags = poi["tags"]
                    url = next((normalize_site_url(tags.get(k)) for k in ("website", "contact:website", "url")
                                if normalize_site_url(tags.get(k))), None)
                    ref = f"https://www.openstreetmap.org/{poi['osm_type']}/{poi['osm_id']}"
                    for attribute, value in (("osm_ref", ref), ("site_candidato", url)):
                        if value:
                            conn.execute(
                                """SELECT * FROM public.registrar_observacao(
                                    %s,%s,%s,'osm_geofabrik',%s,%s,%s,%s,
                                    p_estado => 'provavel',p_evidence_sha256 => %s,p_evidence_ref => %s)""",
                                (establishment["entity_id"], attribute, Jsonb(value), run_date, run_id,
                                 PROTOCOLO, EXTRACTOR_VERSION, digest, evidence_ref),
                            )
                if poi and len(samples) < 30:
                    cnpj = establishment["cnpj"]
                    samples.append({"cnpj_mascarado": cnpj[:2] + "********" + cnpj[-4:],
                                    "osm_type": poi["osm_type"], "osm_id": poi["osm_id"],
                                    "site": normalize_site_url(poi["tags"].get("website") or
                                                                poi["tags"].get("contact:website") or
                                                                poi["tags"].get("url")),
                                    "nivel": best["level"], "distancia_m": best["distance_m"],
                                    "score": round(best["score"], 3)})
    return totals, levels, samples


def store_clip(records, *, digest, source_bytes, run_date, source_url, bbox, storage):
    if not records:
        raise ValueError("O recorte não contém POIs; interrompendo antes de publicar lote vazio")
    manifest = {"source_url": source_url, "source_sha256": digest, "extract_date": run_date.isoformat(),
                "source_bytes": source_bytes, "extractor": EXTRACTOR_VERSION,
                "attribution": ATTRIBUTION, "license": LICENSE_URL,
                "bbox": bbox, "features": len(records)}
    clipped = b"".join(json.dumps({**r, "extract_date": r["extract_date"].isoformat()},
                                   ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode() + b"\n"
                       for r in records)
    clip_hash = storage.put(clipped, group=GROUP, reproducible=True)
    storage.put(json.dumps(manifest, ensure_ascii=False, sort_keys=True).encode(), group=GROUP, reproducible=True)
    if clip_hash != hashlib.sha256(clipped).hexdigest():
        raise RuntimeError("Hash do recorte divergiu no StorageManager")
    return clip_hash, manifest


def store_and_import(records, *, digest, source_bytes, run_date, source_url, bbox, conn, storage):
    clip_hash, _ = store_clip(records, digest=digest, source_bytes=source_bytes,
                              run_date=run_date, source_url=source_url, bbox=bbox, storage=storage)
    with conn.transaction():
        from ics.temporal import load_config
        load_config(conn)
        run_row = conn.execute(
            """INSERT INTO public.ingestion_run
               (fonte, url, metodo, sha256_origem, bytes, versao_codigo, versao_schema)
               VALUES ('osm_geofabrik', %s, 'fetch_stream+pyosmium', %s, %s, %s, '0203') RETURNING id""",
            (source_url, digest, source_bytes, EXTRACTOR_VERSION),
        ).fetchone()
        run_id = run_row["id"] if isinstance(run_row, dict) else run_row[0]
    try:
        for offset in range(0, len(records), 1000):
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.executemany(
                        """INSERT INTO public.osm_poi
                           (ingestion_run_id, osm_type, osm_id, osm_version, extract_date, geom, name, brand, amenity, shop, craft,
                            office, healthcare, website, contact_website, url, opening_hours, addr, source_sha256)
                           VALUES (%s,%s,%s,%s,%s,ST_SetSRID(ST_MakePoint(%s,%s),4326),%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                           ON CONFLICT (extract_date, osm_type, osm_id) DO UPDATE SET
                             ingestion_run_id=excluded.ingestion_run_id,
                             osm_version=excluded.osm_version, geom=excluded.geom, name=excluded.name, brand=excluded.brand,
                             amenity=excluded.amenity, shop=excluded.shop, craft=excluded.craft, office=excluded.office,
                             healthcare=excluded.healthcare, website=excluded.website,
                             contact_website=excluded.contact_website, url=excluded.url, opening_hours=excluded.opening_hours,
                             addr=excluded.addr, source_sha256=excluded.source_sha256""",
                        [(run_id, r["osm_type"], r["osm_id"], r["osm_version"], r["extract_date"], *r["geom"],
                          *(r["tags"].get(k) for k in ("name", "brand", "amenity", "shop", "craft", "office",
                                                        "healthcare", "website", "contact:website", "url", "opening_hours")),
                          Jsonb({k: v for k, v in r["tags"].items() if k.startswith("addr:")}), digest)
                         for r in records[offset:offset + 1000]],
                    )
        establishments = _current_establishments(conn, datetime.now(timezone.utc))
        totals, levels, samples = _register_match_results(conn, run_id, digest, clip_hash, run_date,
                                                           establishments, records)
        with conn.transaction():
            conn.execute("SELECT public.publicar_lote(%s)", (run_id,))
    except Exception as error:
        with conn.transaction():
            conn.execute(
                "UPDATE public.ingestion_run SET estado = 'falhou', erro = %s WHERE id = %s AND estado = 'em_andamento'",
                (f"{type(error).__name__}: {error}"[:2000], run_id),
            )
        raise
    return {"run_id": run_id, "source_sha256": digest, "clip_sha256": clip_hash,
            "features": len(records), "sites": sum(any(r["tags"].get(k) for k in ("website", "contact:website", "url"))
                                                      for r in records),
            "matches_by_status": totals, "matches_by_level": levels, "validation_sample": samples}


def download_pbf(fetcher: Fetcher, url: str, path: Path):
    size = 0
    with fetcher.fetch_stream("osm_geofabrik", url) as stream, path.open("wb") as output:
        for chunk in stream:
            size += len(chunk)
            if size > MAX_PBF_BYTES:
                raise ValueError(f"PBF excedeu limite de {MAX_PBF_BYTES} bytes")
            output.write(chunk)
        output.flush()
        os.fsync(output.fileno())
        if stream.size != size or not stream.sha256:
            raise RuntimeError("Streaming incompleto ou sem SHA-256")
        return stream.sha256, size


def main(argv=None, *, fetcher=None, storage=None, conn=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", choices=("dev",), default="dev")
    parser.add_argument("--stage-only", action="store_true",
                        help="guarda o recorte no StorageManager sem acessar o PostgreSQL")
    parser.add_argument("--url", default=SOURCE_URL)
    parser.add_argument("--bbox", nargs=4, type=float, default=(-48.11, -22.18, -47.70, -21.59),
                        metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    args = parser.parse_args(argv)
    if args.bbox[0] >= args.bbox[2] or args.bbox[1] >= args.bbox[3]:
        parser.error("bbox inválido")
    parsed_url = urlsplit(args.url)
    version = re.search(r"sudeste-(\d{6})\.osm\.pbf$", parsed_url.path)
    if (parsed_url.scheme != "https" or parsed_url.hostname != "download.geofabrik.de"
            or not version):
        parser.error("Use URL HTTPS datada do PBF Sudeste no host oficial Geofabrik")
    run_date = datetime.strptime("20" + version.group(1), "%Y%m%d").date()
    bbox = tuple(args.bbox)
    owns_conn = conn is None and not args.stage_only
    conn = conn or (None if args.stage_only else app_connection("dev"))
    fetcher = fetcher or Fetcher()
    storage = storage or StorageManager()
    started = datetime.now(timezone.utc)
    try:
        with tempfile.TemporaryDirectory(prefix="ics-osm-") as temp:
            pbf_path = Path(temp) / "sudeste.osm.pbf"
            digest, bytes_received = download_pbf(fetcher, args.url, pbf_path)
            records = _read_osm_records(pbf_path, bbox, run_date)
        if args.stage_only:
            clip_hash, manifest = store_clip(records, digest=digest, source_bytes=bytes_received,
                                             run_date=run_date, source_url=args.url, bbox=bbox,
                                             storage=storage)
            report = {**manifest, "source_sha256": digest, "clip_sha256": clip_hash,
                      "download_bytes": bytes_received, "sites": sum(any(
                          row["tags"].get(k) for k in ("website", "contact:website", "url")) for row in records),
                      "env": None, "staged_only": True,
                      "elapsed_seconds": (datetime.now(timezone.utc) - started).total_seconds()}
            print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
            return report
        report = store_and_import(records, digest=digest, source_bytes=bytes_received,
                                  run_date=run_date, source_url=args.url, bbox=bbox,
                                  conn=conn, storage=storage)
        report.update({"url": args.url, "download_bytes": bytes_received, "env": "dev",
                       "extract_date": run_date.isoformat(), "bbox": bbox,
                       "attribution": ATTRIBUTION, "license": LICENSE_URL,
                       "elapsed_seconds": (datetime.now(timezone.utc) - started).total_seconds()})
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
        return report
    finally:
        if owns_conn and conn is not None:
            conn.close()


if __name__ == "__main__":
    main()
