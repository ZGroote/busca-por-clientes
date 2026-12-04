"""Descobre sites candidatos no Wikidata; associação exata só por CNPJ.

``site_candidato`` é JSON e consumidores devem aceitar tanto a lista usada
por esta fonte (vários sites por entidade) quanto o texto usado pelo OSM.

Fontes (lidas em 2026-12-03):
- User-Agent: “informative User-Agent string with contact information” —
  https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy
- WDQS: “~4 qps, no more than 240 requests per minute” —
  https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service/API
- Licença: dados estruturados sob CC0 — https://www.wikidata.org/wiki/Wikidata:Data_access
O projeto usa limites internos menores: 1 solicitação/minuto e 10/dia.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import tomllib
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlencode, urlsplit, urlunsplit

from ics.importers.cnpj import idna_domain, load_public_suffixes, registrable_domain


ROOT = Path(__file__).resolve().parents[1]
SOURCE = "wikidata"
ENDPOINT = "https://query.wikidata.org/sparql"
QUERY_DIR = ROOT / "scripts" / "piloto" / "wikidata"
PROTOCOL = "wikidata_sites_v1"
EXTRACTOR = "wikidata_sites_v1"
QUERY_FILES = ("01_sao_carlos.rq", "02_brasil_cnpj_site.rq")
_CNPJ = re.compile(r"^[A-Z0-9]{14}$")
_COORD = re.compile(r"^Point\(\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\)$")
_PREFIX_GROUPS = (
    tuple("0123456789"), tuple("ABC"), tuple("DEF"), tuple("GHI"),
    tuple("JKL"), tuple("MNO"), tuple("PQRS"), tuple("TUVWXYZ"),
)


class WikidataError(RuntimeError):
    pass


def normalize_cnpj(value: str | None) -> str | None:
    if not value:
        return None
    raw = re.sub(r"[^A-Z0-9]", "", value.upper())
    if not _CNPJ.fullmatch(raw):
        return None
    numbers = [ord(char) - 48 for char in raw]
    for length, weights in ((12, (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)),
                            (13, (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))):
        remainder = sum(value * weight for value, weight in zip(numbers[:length], weights)) % 11
        if numbers[length] != (0 if remainder < 2 else 11 - remainder):
            return None
    return raw


def normalize_cnpj_root(value: str | None) -> str | None:
    normalized = normalize_cnpj(value)
    return normalized[:8] if normalized else None


def normalize_site(value: str | None, suffixes=None) -> tuple[str, str] | None:
    if not value or not value.strip():
        return None
    value = value.strip()
    try:
        parsed = urlsplit(value if "://" in value else "https://" + value)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname or parsed.username:
            return None
        host = idna_domain(parsed.hostname.rstrip("."))
        registrable = registrable_domain(host, suffixes if suffixes is not None else load_public_suffixes())
        if not registrable:
            return None
        port = parsed.port
        if port and port != (443 if parsed.scheme.lower() == "https" else 80):
            return None
        url = urlunsplit((parsed.scheme.lower(), host, parsed.path or "/", "", ""))
        return url, registrable
    except (UnicodeError, ValueError):
        return None


def _binding(bindings, key):
    value = bindings.get(key)
    return value.get("value") if isinstance(value, dict) else None


def _qid(uri: str | None) -> str | None:
    match = re.fullmatch(r"https?://www\.wikidata\.org/entity/(Q[1-9][0-9]*)", uri or "")
    return match.group(1) if match else None


def _coordinate(value: str | None) -> tuple[float, float] | None:
    match = _COORD.fullmatch(value or "")
    if not match:
        return None
    lon, lat = map(float, match.groups())
    if not math.isfinite(lon) or not math.isfinite(lat) or abs(lon) > 180 or abs(lat) > 90:
        return None
    return lon, lat


def _date(value: str | None) -> date | None:
    match = re.match(r"^\+?(\d{4}-\d{2}-\d{2})", value or "")
    if not match:
        return None
    try:
        return date.fromisoformat(match.group(1))
    except ValueError:
        return None


def parse_results(response: bytes | str | dict, *, suffixes=None) -> list[dict]:
    if isinstance(response, bytes):
        response = response.decode("utf-8")
    payload = json.loads(response) if isinstance(response, str) else response
    try:
        bindings = payload["results"]["bindings"]
    except (KeyError, TypeError) as error:
        raise WikidataError("Resposta SPARQL sem results.bindings") from error
    records = {}
    for row in bindings:
        qid = _qid(_binding(row, "item"))
        if not qid:
            continue
        raw_cnpj = _binding(row, "cnpj")
        normalized_cnpj = normalize_cnpj(raw_cnpj)
        normalized_site = normalize_site(_binding(row, "site"), suffixes)
        coord = _coordinate(_binding(row, "coord"))
        kind = _qid(_binding(row, "businessType"))
        site, domain = normalized_site if normalized_site else (None, None)
        record = {
            "qid": qid,
            "label": _binding(row, "itemLabel") or "",
            "cnpj": normalized_cnpj,
            "cnpj_raw": raw_cnpj,
            "site": site,
            "domain": domain,
            "coordinate": coord,
            "date_start": _date(_binding(row, "inception")),
            "date_end": _date(_binding(row, "dissolved")),
            "is_company_or_organization": kind in {"Q43229", "Q783794"},
            "business_type_qid": kind,
        }
        key = (qid, normalized_cnpj, raw_cnpj, site, coord, record["date_start"], record["date_end"], kind)
        records[key] = record
    return list(records.values())


def _normalized_name(value: str | None) -> str:
    decomposed = unicodedata.normalize("NFKD", value or "").casefold()
    return "".join(char for char in decomposed if not unicodedata.combining(char) and char.isalnum())


def _distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    hav = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6_371_008.8 * 2 * math.asin(min(1, math.sqrt(hav)))


def _entity_coordinate(entity: dict) -> tuple[float, float] | None:
    point = entity.get("coordinate", entity.get("point"))
    if isinstance(point, (tuple, list)) and len(point) == 2:
        try:
            return float(point[0]), float(point[1])
        except (TypeError, ValueError):
            return None
    if entity.get("lon") is not None and entity.get("lat") is not None:
        try:
            return float(entity["lon"]), float(entity["lat"])
        except (TypeError, ValueError):
            pass
    return None


# Leitor próprio: sem exigir coordenada (CNPJ casa sem ela) e com uma única chamada a estado_em.
ESTABLISHMENTS_SQL = """
    WITH state AS MATERIALIZED (
        SELECT entity_id, atributo, valor, observation_id
        FROM public.estado_em(current_date, clock_timestamp())
        WHERE atributo IN ('endereco', 'nome_fantasia', 'razao_social', 'geo', 'rel_pessoa_juridica')
    ), facts AS (
        SELECT s.entity_id,
               max(s.valor->>'municipio') FILTER (WHERE s.atributo = 'endereco') AS municipio,
               max(s.valor #>> '{}') FILTER (WHERE s.atributo = 'nome_fantasia') AS nome_fantasia,
               max(s.valor #>> '{}') FILTER (WHERE s.atributo = 'razao_social') AS razao_social,
               max(s.valor->>'entity_id') FILTER (WHERE s.atributo = 'rel_pessoa_juridica') AS pessoa,
               max(ST_X(o.valor_geom)) FILTER (WHERE s.atributo = 'geo') AS lon,
               max(ST_Y(o.valor_geom)) FILTER (WHERE s.atributo = 'geo') AS lat
        FROM state s LEFT JOIN public.observation o ON o.id = s.observation_id AND s.atributo = 'geo'
        GROUP BY s.entity_id
    )
    SELECT branch.entity_id, e.chave_natural, branch.nome_fantasia,
           COALESCE(company.razao_social, branch.razao_social), branch.lon, branch.lat
    FROM facts branch
    JOIN public.entity e ON e.id = branch.entity_id AND e.tipo = 'estabelecimento_cadastral'
    LEFT JOIN facts company ON company.entity_id = branch.pessoa::bigint
    WHERE branch.municipio = '7079'
    ORDER BY branch.entity_id
"""


def load_establishments(conn) -> list[dict]:
    from psycopg.rows import tuple_row

    with conn.cursor(row_factory=tuple_row) as cursor:
        rows = cursor.execute(ESTABLISHMENTS_SQL).fetchall()
    return [{"entity_id": entity, "cnpj": cnpj, "nome_fantasia": name, "razao_social": company,
             "lon": lon, "lat": lat} for entity, cnpj, name, company, lon, lat in rows]


def match_candidates(records: list[dict], establishments: list[dict], *, reference: date | None = None,
                     max_distance_m: float = 500) -> list[dict]:
    """Match by CNPJ strongly; only CNPJ-absent records may use exact normalized name + nearby point."""
    reference = reference or date.today()
    by_cnpj: dict[str, list[dict]] = defaultdict(list)
    by_root: dict[str, list[dict]] = defaultdict(list)
    for entity in establishments:
        cnpj = normalize_cnpj(entity.get("cnpj"))
        if cnpj:
            by_cnpj[cnpj].append(entity)
        root = normalize_cnpj_root(entity.get("cnpj"))
        if root:
            by_root[root].append(entity)
    sites_by_root: dict[str, set[str]] = defaultdict(set)
    for record in records:
        root = normalize_cnpj_root(record.get("cnpj"))
        if root and record.get("site"):
            sites_by_root[root].add(record["site"])
    by_name: dict[str, list[dict]] | None = None  # montado uma vez, só se algum registro precisar
    matches = []
    for record in records:
        if not record.get("site"):
            continue
        entity_matches = []
        level = None
        if record.get("cnpj"):
            entity_matches = by_cnpj.get(record["cnpj"], [])
            level = "cnpj"
            if not entity_matches:
                root = record["cnpj"][:8]
                entity_matches = by_root.get(root, []) if len(sites_by_root[root]) <= 3 else []
                level = "cnpj_raiz"
        elif not record.get("cnpj_raw") and record.get("coordinate"):
            name = _normalized_name(record.get("label"))
            if name:
                if by_name is None:
                    by_name = defaultdict(list)
                    for entity in establishments:
                        for known in {_normalized_name(entity.get(key))
                                      for key in ("nome_fantasia", "razao_social", "name")} - {""}:
                            by_name[known].append(entity)
                for entity in by_name.get(name, []):
                    point = _entity_coordinate(entity)
                    if point and _distance_m(record["coordinate"], point) <= max_distance_m:
                        entity_matches.append(entity)
                level = "nome_coordenada"
        for entity in entity_matches:
            end = record.get("date_end")
            matches.append({**record, "entity_id": entity["entity_id"], "match_level": level,
                            "estado": "desatualizado" if end and end <= reference else
                                      "confirmado" if level == "cnpj" else "provavel"})
    return matches


def _shared_root_diagnostic(records: list[dict], establishments: list[dict]) -> dict:
    sites_by_root: dict[str, set[str]] = defaultdict(set)
    exact_cnpjs = set()
    for record in records:
        if record.get("site") and (root := normalize_cnpj_root(record.get("cnpj"))):
            sites_by_root[root].add(record["site"])
        if record.get("cnpj"):
            exact_cnpjs.add(record["cnpj"])
    shared = {root: sites for root, sites in sites_by_root.items() if len(sites) > 3}
    affected = {entity.get("entity_id") for entity in establishments
                if (root := normalize_cnpj_root(entity.get("cnpj"))) in shared
                and normalize_cnpj(entity.get("cnpj")) not in exact_cnpjs}
    return {"raizes": len(shared), "estabelecimentos_afetados": len(affected),
            "sites": sum(len(sites) for sites in shared.values())}


def _query_text(filename: str) -> str:
    return (QUERY_DIR / filename).read_text(encoding="utf-8")


def _request_url(query: str) -> str:
    return ENDPOINT + "?" + urlencode({"query": query, "format": "json"})


def _fetch_bindings(fetcher, query: str) -> tuple[list[dict], str, int, int]:
    response = fetcher.fetch(SOURCE, _request_url(query))
    if response.status != 200:
        raise WikidataError(f"WDQS respondeu HTTP {response.status}; consulta interrompida")
    records = parse_results(response.body_bytes)
    for record in records:
        record["evidence_sha256"] = response.sha256
        record["evidence_bytes"] = len(response.body_bytes)
    return records, response.sha256, len(response.body_bytes), response.status


def _range_query(query: str, prefixes: tuple[str, ...]) -> str:
    marker = re.compile(r"(?m)^\s*VALUES \?cnpjFirst \{[^\n]*\n?(?:\s*\"[A-Z0-9]\"[^\n]*\n?)*\s*\}")
    values = "VALUES ?cnpjFirst { " + " ".join(f'"{prefix}"' for prefix in prefixes) + " }"
    updated, count = marker.subn(values, query, count=1)
    if count != 1:
        raise WikidataError("Query de CNPJ sem VALUES ?cnpjFirst particionável")
    return updated


def fetch_queries(fetcher) -> tuple[list[dict], list[tuple[str, int]]]:
    """Run reviewed queries; national HTTP 504 or FetchError uses bounded partitions."""
    from ics.fetch import FetchDeferred, FetchError, SourceSuspended

    def partitionable(error):
        if isinstance(error, WikidataError):
            match = re.search(r"HTTP (\d{3})", str(error))
            return bool(match and (int(match[1]) == 408 or 500 <= int(match[1]) < 600))
        if isinstance(error, (FetchDeferred, SourceSuspended)):
            return False
        cause = error
        while cause:
            if isinstance(cause, TimeoutError):
                return True
            if isinstance(getattr(cause, "reason", None), TimeoutError):
                return True
            cause = cause.__cause__ or cause.__context__
        return False

    city, city_hash, city_bytes, _ = _fetch_bindings(fetcher, _query_text(QUERY_FILES[0]))
    query = _query_text(QUERY_FILES[1])
    national_counts = []
    try:
        national, digest, size, _ = _fetch_bindings(fetcher, query)
        national_counts.append((digest, size))
    except (WikidataError, FetchError) as error:
        if not partitionable(error):
            raise
        national = []
        for group in _PREFIX_GROUPS:
            part, digest, size, _ = _fetch_bindings(fetcher, _range_query(query, group))
            national.extend(part)
            national_counts.append((digest, size))
    return city + national, [(city_hash, city_bytes), *national_counts]


def summarize(records: list[dict]) -> dict:
    by_item: dict[str, dict] = {}
    for record in records:
        item = by_item.setdefault(record["qid"], {"cnpj": set(), "sites": set()})
        if record.get("cnpj"):
            item["cnpj"].add(record["cnpj"])
        if record.get("site"):
            item["sites"].add(record["site"])
    return {
        "itens": len(by_item),
        "com_cnpj_valido": sum(bool(item["cnpj"]) for item in by_item.values()),
        "com_site": sum(bool(item["sites"]) for item in by_item.values()),
        "sites_candidatos": sum(len(item["sites"]) for item in by_item.values()),
        "casados_por_cnpj": "não executado; exige comparação posterior com DEV",
    }


def publish_matches(conn, matches: list[dict], *, reference: date) -> list[int]:
    """Publish one Wikidata batch. Call only after the owner runs the approved DEV matching step."""
    from psycopg.types.json import Jsonb

    # Uma observação por entidade: um segundo lote da mesma fonte substituiria os sites do primeiro.
    entities: dict[int, list[dict]] = defaultdict(list)
    for match in matches:
        entities[match["entity_id"]].append(match)
    grouped: dict[tuple[str, int], list] = defaultdict(list)
    for entity_id, candidates in entities.items():
        first = min(candidates, key=lambda item: item["evidence_sha256"])
        grouped[(first["evidence_sha256"], first["evidence_bytes"])].append((entity_id, candidates))
    run_ids = []
    for (run_sha256, source_bytes), members in grouped.items():
        with conn.transaction():
            run_row = conn.execute(
                """INSERT INTO public.ingestion_run
                   (fonte,url,metodo,sha256_origem,bytes,versao_codigo,versao_schema)
                   VALUES (%s,%s,'GET',%s,%s,%s,'temporal-v1') RETURNING id""",
                (SOURCE, ENDPOINT, run_sha256, source_bytes, EXTRACTOR),
            ).fetchone()
            run_id = run_row["id"] if isinstance(run_row, dict) else run_row[0]
            for entity_id, candidates in members:
                current = [candidate for candidate in candidates if candidate["estado"] != "desatualizado"]
                values = current or candidates
                state = ("desatualizado" if not current else
                         "confirmado" if any(item["match_level"] == "cnpj" for item in current) else "provavel")
                sites = sorted({item["site"] for item in values})
                hashes = sorted({item["evidence_sha256"] for item in values})
                evidence_ref = ";".join(
                    f"storage://sha256/{digest}#qids="
                    + ",".join(sorted({item["qid"] for item in values if item["evidence_sha256"] == digest}))
                    for digest in hashes)
                conn.execute(
                    """SELECT * FROM public.registrar_observacao(
                       %s,'site_candidato',%s,%s,%s,%s,%s,%s,
                       p_estado=>%s,p_evidence_sha256=>%s,p_evidence_ref=>%s)""",
                    (entity_id, Jsonb(sites), SOURCE, reference, run_id, PROTOCOL, EXTRACTOR,
                     state, hashes[0], evidence_ref),
                )
            conn.execute("SELECT public.publicar_lote(%s)", (run_id,))
        run_ids.append(run_id)
    return run_ids


def main(argv=None, *, fetcher=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contagens", action="store_true", help="Executa consultas WDQS e imprime apenas contagens")
    parser.add_argument("--casar", action="store_true", help="Casa candidatos com estabelecimentos do ambiente selecionado")
    parser.add_argument("--env", choices=("dev", "lab"))
    parser.add_argument("--dry-run", action="store_true", help="Com --casar, só imprime contagens sem publicar")
    args = parser.parse_args(argv)
    if args.contagens == args.casar:
        parser.error("use exatamente um entre --contagens e --casar")
    if args.contagens and (args.env or args.dry_run):
        parser.error("--env e --dry-run só se aplicam a --casar")
    if args.casar and not args.env:
        parser.error("--casar exige --env dev ou lab")
    if fetcher is None:
        from ics.fetch import Fetcher
        fetcher = Fetcher()
    rows, evidence = fetch_queries(fetcher)
    report = {**summarize(rows), "consultas": len(evidence),
              "evidencia_sha256": [digest for digest, _ in evidence]}
    if args.casar:
        from ics.importers.cnpj import app_connection

        conn = app_connection(args.env)
        try:
            establishments = load_establishments(conn)
            matches = match_candidates(rows, establishments)
            report["raiz_compartilhada"] = _shared_root_diagnostic(rows, establishments)
            report["casamentos"] = len(matches)
            report["por_estado"] = {state: sum(item["estado"] == state for item in matches)
                                    for state in ("confirmado", "provavel", "desatualizado")}
            report["dry_run"] = args.dry_run
            if not args.dry_run:
                report["ingestion_runs"] = publish_matches(conn, matches, reference=date.today())
        finally:
            conn.close()
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return report


if __name__ == "__main__":
    main()
