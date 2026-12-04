"""Mapeamento territorial (setores censitários e bairros IBGE 2022) para São Carlos."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sqlite3
import struct
import tempfile
import unicodedata
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
from pathlib import Path

from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from ics.fetch import Fetcher
from ics.importers.cnpj import app_connection
from ics.postgres_catalog import PostgresCatalog
from ics.storage import StorageManager


SETORES_URL = (
    "https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/"
    "malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/setores/gpkg/UF/SP/SP_setores_CD2022.gpkg"
)
BAIRROS_URL = (
    "https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/"
    "malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/bairros/gpkg/UF/SP/SP_bairros_CD2022.gpkg"
)
MUNICIPIO_IBGE = "3548906"
MUNICIPIO_RFB = "7079"
GROUP = "ibge/malhas/2022/3548906"
FONTE = "territorio_v1"
PROTOCOLO_VERSAO = "territorio_v1"
EXTRACTOR_VERSION = "territorio_2022_v1"

_BAIRRO_PREFIXES = {
    "JD": "JARDIM",
    "JARD": "JARDIM",
    "VL": "VILA",
    "PQ": "PARQUE",
    "PRQ": "PARQUE",
    "RES": "RESIDENCIAL",
    "CJ": "CONJUNTO",
    "CONJ": "CONJUNTO",
}

_VALID_ESTADOS = {
    "confirmado", "provavel", "nao_localizado", "nao_verificado",
    "conflitante", "desatualizado", "nao_aplicavel",
}


def normalize_bairro(texto: str | None) -> str:
    """Remove acentos, converte para maiúsculas, normaliza espaços e expande prefixos."""
    if not texto:
        return ""
    folded = unicodedata.normalize("NFKD", str(texto))
    ascii_text = folded.encode("ascii", "ignore").decode("ascii").upper()
    words = re.findall(r"[A-Z0-9]+", ascii_text)
    if not words:
        return ""
    words[0] = _BAIRRO_PREFIXES.get(words[0], words[0])
    return " ".join(words)


def _strip_gpkg_header(blob: bytes) -> tuple[int, bytes]:
    """Extrai (srid, wkb_bytes) de um GeoPackage Binary (GP)."""
    if not blob or len(blob) < 8 or blob[:2] != b"GP":
        raise ValueError("Geometria GeoPackage inválida (cabeçalho GP ausente)")
    flags = blob[3]
    endian = "<" if (flags & 1) else ">"
    envelope_indicator = (flags >> 1) & 0x07
    envelope_sizes = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}
    if envelope_indicator not in envelope_sizes:
        raise ValueError(f"Indicador de envelope GeoPackage inválido: {envelope_indicator}")
    srid = struct.unpack(endian + "i", blob[4:8])[0]
    wkb_offset = 8 + envelope_sizes[envelope_indicator]
    return srid, blob[wkb_offset:]


def _extract_gpkg_municipality(gpkg_path: Path, cd_mun: str = MUNICIPIO_IBGE) -> list[dict]:
    """Lê feições de um GeoPackage filtrando por CD_MUN usando apenas sqlite3."""
    uri = f"{gpkg_path.resolve().as_uri()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as con:
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        row = cur.execute(
            "SELECT table_name, column_name, srs_id FROM gpkg_geometry_columns LIMIT 1"
        ).fetchone()
        if row is None:
            raise RuntimeError(f"Nenhuma camada vetorial encontrada em {gpkg_path.name}")
        table_name = row["table_name"]
        geom_col = row["column_name"]
        default_srid = row["srs_id"] or 4674
        cols = [r["name"] for r in cur.execute(f'PRAGMA table_info("{table_name}")').fetchall()]
        mun_col = next((c for c in cols if c.upper() == "CD_MUN"), None)
        if mun_col is None:
            raise RuntimeError(f"Coluna CD_MUN ausente na camada {table_name}")
        rows = cur.execute(
            f'SELECT * FROM "{table_name}" WHERE CAST("{mun_col}" AS TEXT) = ?',
            (cd_mun,),
        ).fetchall()
        features = []
        for rec in rows:
            blob = rec[geom_col]
            if not blob:
                continue
            srid, wkb = _strip_gpkg_header(bytes(blob))
            item = {k.upper(): rec[k] for k in rec.keys() if k != geom_col}
            item["SRID"] = srid or default_srid
            item["WKB_HEX"] = wkb.hex()
            features.append(item)
        return features


def carregar(conn, sha256: str, setores: list[dict], bairros: list[dict]) -> dict[str, int]:
    """Carrega setores e bairros (WKT em SRID 4326) de forma idempotente."""
    with conn.transaction():
        with conn.cursor() as cur:
            if bairros:
                cur.executemany(
                    """INSERT INTO public.territorio_bairro
                           (fonte_sha256, cd_bairro, nome, nome_normalizado, geom)
                       VALUES (%s, %s, %s, %s, ST_Multi(ST_GeomFromText(%s, 4326)))
                       ON CONFLICT (fonte_sha256, cd_bairro) DO UPDATE SET
                           nome = EXCLUDED.nome,
                           nome_normalizado = EXCLUDED.nome_normalizado,
                           geom = EXCLUDED.geom""",
                    [
                        (sha256, str(b["cd_bairro"]), str(b["nome"]),
                         normalize_bairro(b["nome"]), b["wkt"])
                        for b in bairros
                    ],
                )
            if setores:
                cur.executemany(
                    """INSERT INTO public.territorio_setor
                           (fonte_sha256, cd_setor, cd_bairro, geom)
                       VALUES (%s, %s, %s, ST_Multi(ST_GeomFromText(%s, 4326)))
                       ON CONFLICT (fonte_sha256, cd_setor) DO UPDATE SET
                           cd_bairro = EXCLUDED.cd_bairro,
                           geom = EXCLUDED.geom""",
                    [
                        (sha256, str(s["cd_setor"]),
                         str(s["cd_bairro"]) if s.get("cd_bairro") is not None else None,
                         s["wkt"])
                        for s in setores
                    ],
                )
    return {"setores": len(setores), "bairros": len(bairros)}


def atribuir(conn, sha256: str, itens: list[dict]) -> list[dict]:
    """Atribui setor e bairro por ponto (ST_Covers) ou por nome normalizado do CNPJ."""
    with conn.cursor(row_factory=dict_row) as cur:
        bairros_rows = cur.execute(
            """SELECT cd_bairro, nome, nome_normalizado
               FROM public.territorio_bairro
               WHERE fonte_sha256 = %s
               ORDER BY cd_bairro""",
            (sha256,),
        ).fetchall()

        bairro_by_cd = {r["cd_bairro"]: r["nome"] for r in bairros_rows}
        bairros_by_norm: dict[str, list[dict]] = defaultdict(list)
        for r in bairros_rows:
            bairros_by_norm[r["nome_normalizado"]].append(r)

        resultados = []
        for item in itens:
            entity_id = item["entity_id"]
            lon = item.get("lon")
            lat = item.get("lat")
            bairro_cnpj = item.get("bairro_cnpj")

            if lon is not None and lat is not None:
                setores_hit = cur.execute(
                    """SELECT cd_setor, cd_bairro
                       FROM public.territorio_setor
                       WHERE fonte_sha256 = %s
                         AND ST_Covers(geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326))
                       ORDER BY cd_setor ASC""",
                    (sha256, float(lon), float(lat)),
                ).fetchall()

                if setores_hit:
                    escolhido = setores_hit[0]
                    borda = len(setores_hit) > 1
                    cd_bairro = escolhido["cd_bairro"]
                    if cd_bairro is None:
                        bairro_hit = cur.execute(
                            """SELECT cd_bairro, nome
                               FROM public.territorio_bairro
                               WHERE fonte_sha256 = %s
                                 AND ST_Covers(geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326))
                               ORDER BY cd_bairro ASC
                               LIMIT 1""",
                            (sha256, float(lon), float(lat)),
                        ).fetchone()
                        if bairro_hit:
                            cd_bairro = bairro_hit["cd_bairro"]
                            nome_bairro = bairro_hit["nome"]
                        else:
                            nome_bairro = None
                    else:
                        nome_bairro = bairro_by_cd.get(cd_bairro)

                    resultados.append({
                        "entity_id": entity_id,
                        "nivel": "ponto_setor",
                        "cd_setor": escolhido["cd_setor"],
                        "cd_bairro": cd_bairro,
                        "bairro": nome_bairro,
                        "borda": borda,
                    })
                    continue

            norm = normalize_bairro(bairro_cnpj)
            matches = bairros_by_norm.get(norm, []) if norm else []
            if len(matches) == 1:
                m = matches[0]
                resultados.append({
                    "entity_id": entity_id,
                    "nivel": "nome_bairro",
                    "cd_setor": None,
                    "cd_bairro": m["cd_bairro"],
                    "bairro": m["nome"],
                    "borda": False,
                })
            else:
                resultados.append({
                    "entity_id": entity_id,
                    "nivel": "nao_localizado",
                    "cd_setor": None,
                    "cd_bairro": None,
                    "bairro": None,
                    "borda": False,
                })

    return resultados


def _extract_lon_lat(geo_valor) -> tuple[float | None, float | None]:
    if not isinstance(geo_valor, dict):
        return None, None
    coords = geo_valor.get("coordinates")
    if (
        geo_valor.get("type") == "Point"
        and isinstance(coords, (list, tuple))
        and len(coords) >= 2
        and coords[0] is not None
        and coords[1] is not None
    ):
        return float(coords[0]), float(coords[1])
    return None, None


def _active_establishments(conn, ref_date: date) -> list[dict]:
    """Lê estabelecimentos ativos ('02') de São Carlos via uma única chamada a estado_em."""
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(
            """WITH estado AS MATERIALIZED (
                   SELECT entity_id,
                          max(valor #>> '{}') FILTER (WHERE atributo = 'situacao_cadastral') AS situacao,
                          max(valor->>'municipio') FILTER (WHERE atributo = 'endereco') AS municipio,
                          max(valor->>'bairro') FILTER (WHERE atributo = 'endereco') AS bairro_cnpj,
                          (array_agg(valor) FILTER (WHERE atributo = 'geo' AND fonte = 'geocode_cnefe'))[1] AS geo_valor,
                          max(ausencia) FILTER (WHERE atributo = 'geo' AND fonte = 'geocode_cnefe') AS geo_ausencia,
                          max(estado) FILTER (WHERE atributo = 'geo' AND fonte = 'geocode_cnefe') AS geo_estado,
                          (array_agg(valor) FILTER (WHERE atributo = 'geo_casamento' AND fonte = 'geocode_cnefe'))[1] AS geo_casamento
                   FROM public.estado_em(%s, clock_timestamp())
                   WHERE atributo IN ('situacao_cadastral', 'endereco', 'geo', 'geo_casamento')
                   GROUP BY entity_id
               )
               SELECT ent.id AS entity_id,
                      e.bairro_cnpj,
                      e.geo_valor,
                      e.geo_ausencia,
                      e.geo_estado,
                      e.geo_casamento
               FROM public.entity ent
               JOIN estado e ON e.entity_id = ent.id
               WHERE ent.tipo = 'estabelecimento_cadastral'
                 AND e.situacao = '02'
                 AND e.municipio = %s
               ORDER BY ent.id""",
            (ref_date, MUNICIPIO_RFB),
        ).fetchall()


def run(conn, sha256: str, data: date | None = None) -> dict:
    """Atribui território aos estabelecimentos ativos de São Carlos e grava observações."""
    ref_date = data or date.today()
    rows = _active_establishments(conn, ref_date)

    itens = []
    geo_estado_by_entity: dict[int, str] = {}
    for r in rows:
        lon, lat = (None, None) if r["geo_ausencia"] is not None else _extract_lon_lat(r["geo_valor"])
        itens.append({
            "entity_id": r["entity_id"],
            "lon": lon,
            "lat": lat,
            "bairro_cnpj": r["bairro_cnpj"],
        })
        geo_estado = r["geo_estado"] if r["geo_estado"] in _VALID_ESTADOS else "provavel"
        geo_estado_by_entity[r["entity_id"]] = geo_estado

    atribuidos = atribuir(conn, sha256, itens)

    por_nivel: Counter = Counter()
    por_bairro: Counter = Counter()

    with conn.transaction():
        run_id, = conn.execute(
            """INSERT INTO public.ingestion_run
                   (fonte, url, metodo, sha256_origem, versao_codigo, versao_schema)
               VALUES (%s, %s, 'territorio_run', %s, %s, '0104')
               RETURNING id""",
            (FONTE, SETORES_URL, sha256, EXTRACTOR_VERSION),
        ).fetchone()

    try:
        with conn.cursor() as cur:
            for offset in range(0, len(atribuidos), 250):
                batch = atribuidos[offset:offset + 250]
                with conn.transaction():
                    for rec in batch:
                        nivel = rec["nivel"]
                        por_nivel[nivel] += 1
                        por_bairro[rec["bairro"] or "nao_localizado"] += 1

                        if nivel == "nao_localizado":
                            valor = None
                            ausencia = "nao_informado"
                            estado = "nao_localizado"
                        else:
                            valor = Jsonb({
                                "nivel": nivel,
                                "cd_setor": rec["cd_setor"],
                                "cd_bairro": rec["cd_bairro"],
                                "bairro": rec["bairro"],
                            })
                            ausencia = None
                            if nivel == "ponto_setor":
                                estado = geo_estado_by_entity.get(rec["entity_id"], "provavel")
                            else:
                                estado = "provavel"

                        cur.execute(
                            """SELECT public.registrar_observacao(
                                   %s, 'territorio', %s, %s, %s, %s, %s, %s,
                                   p_estado => %s,
                                   p_evidence_sha256 => %s,
                                   p_ausencia => %s
                               )""",
                            (
                                rec["entity_id"], valor, FONTE, ref_date, run_id,
                                PROTOCOLO_VERSAO, EXTRACTOR_VERSION,
                                estado, sha256, ausencia,
                            ),
                        )

        with conn.transaction():
            conn.execute("SELECT public.publicar_lote(%s)", (run_id,))
    except Exception as exc:
        with conn.transaction():
            conn.execute(
                "UPDATE public.ingestion_run SET estado = 'falhou', erro = %s WHERE id = %s",
                (str(exc), run_id),
            )
        raise

    return {
        "run_id": run_id,
        "sha256": sha256,
        "total": len(atribuidos),
        "por_nivel": dict(sorted(por_nivel.items())),
        "por_bairro": dict(sorted(por_bairro.items())),
    }


def exportar(conn, sha256: str, destino: str | Path, data: date | None = None) -> dict[str, Path]:
    """Exporta bairro_segmento.csv, setores.geojson (sem pontos/CNPJ) e dados.js."""
    ref_date = data or date.today()
    out_dir = Path(destino)
    out_dir.mkdir(parents=True, exist_ok=True)

    with conn.cursor(row_factory=dict_row) as cur:
        est_rows = cur.execute(
            """WITH estado AS MATERIALIZED (
                   SELECT entity_id,
                          max(valor #>> '{}') FILTER (WHERE atributo = 'situacao_cadastral') AS situacao,
                          max(valor->>'municipio') FILTER (WHERE atributo = 'endereco') AS municipio,
                          max(valor->>'bairro') FILTER (WHERE atributo = 'endereco') AS bairro_cnpj,
                          max(valor->>'nivel') FILTER (WHERE atributo = 'territorio') AS ter_nivel,
                          max(valor->>'cd_setor') FILTER (WHERE atributo = 'territorio') AS cd_setor,
                          max(CASE WHEN ausencia IS NULL THEN valor #>> '{}' END) FILTER (WHERE atributo = 'segmento') AS segmento
                   FROM public.estado_em(%s, clock_timestamp())
                   WHERE atributo IN ('situacao_cadastral', 'endereco', 'territorio', 'segmento')
                   GROUP BY entity_id
               )
               SELECT e.bairro_cnpj,
                      e.ter_nivel,
                      e.cd_setor,
                      COALESCE(e.segmento, 'nao_classificado') AS segmento
               FROM public.entity ent
               JOIN estado e ON e.entity_id = ent.id
               WHERE ent.tipo = 'estabelecimento_cadastral'
                 AND e.situacao = '02'
                 AND e.municipio = %s""",
            (ref_date, MUNICIPIO_RFB),
        ).fetchall()

        setores_geom = cur.execute(
            """SELECT cd_setor, ST_AsGeoJSON(geom)::jsonb AS geometry
               FROM public.territorio_setor
               WHERE fonte_sha256 = %s
               ORDER BY cd_setor""",
            (sha256,),
        ).fetchall()

    csv_counts: Counter = Counter()
    seg_by_setor: dict[str, Counter] = defaultdict(Counter)
    bairro_by_setor: dict[str, Counter] = defaultdict(Counter)

    for r in est_rows:
        norm_bairro = normalize_bairro(r["bairro_cnpj"])
        bairro_csv = norm_bairro or "nao_informado"
        segmento = r["segmento"]
        csv_counts[(bairro_csv, "declarado no CNPJ", segmento)] += 1

        if r["ter_nivel"] == "ponto_setor" and r["cd_setor"]:
            cd_setor = r["cd_setor"]
            seg_by_setor[cd_setor][segmento] += 1
            if norm_bairro:
                bairro_by_setor[cd_setor][norm_bairro] += 1

    csv_path = out_dir / "bairro_segmento.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["bairro", "origem", "segmento", "quantidade"])
        for (bairro, origem, segmento), qtd in sorted(csv_counts.items()):
            writer.writerow([bairro, origem, segmento, qtd])

    features = []
    for s in setores_geom:
        cd_setor = s["cd_setor"]
        seg_counts = dict(sorted(seg_by_setor.get(cd_setor, Counter()).items()))
        bairros_setor = bairro_by_setor.get(cd_setor)
        if bairros_setor:
            bairro_declarado = min(bairros_setor.items(), key=lambda kv: (-kv[1], kv[0]))[0]
        else:
            bairro_declarado = None
        features.append({
            "type": "Feature",
            "geometry": s["geometry"],
            "properties": {
                "cd_setor": cd_setor,
                "total": sum(seg_counts.values()),
                "por_segmento": seg_counts,
                "bairro_declarado": bairro_declarado,
                "bairro_rotulo": "declarado no CNPJ",
                "bairro_estado": "provavel",
            },
        })

    geojson_obj = {"type": "FeatureCollection", "features": features}
    geojson_text = json.dumps(geojson_obj, ensure_ascii=False, separators=(",", ":"))

    geojson_path = out_dir / "setores.geojson"
    geojson_path.write_text(geojson_text + "\n", encoding="utf-8")

    dados_js_path = out_dir / "dados.js"
    dados_js_path.write_text(f"window.DADOS = {geojson_text};\n", encoding="utf-8")

    return {
        "csv": csv_path,
        "geojson": geojson_path,
        "dados_js": dados_js_path,
    }


def _wkb_to_wkt_4326(conn, wkb_hex: str, src_srid: int) -> str:
    wkt, = conn.execute(
        "SELECT ST_AsText(ST_Multi(ST_Transform(ST_SetSRID(ST_GeomFromWKB(decode(%s, 'hex')), %s), 4326)))",
        (wkb_hex, src_srid),
    ).fetchone()
    return wkt


def _download_and_clip(fetcher: Fetcher, url: str, tmp_dir: Path, filename: str) -> tuple[list[dict], str]:
    tmp_file = tmp_dir / filename
    with fetcher.fetch_stream("ibge_geo", url) as stream:
        with tmp_file.open("wb") as out:
            for chunk in stream:
                out.write(chunk)
        source_sha = stream.sha256
    features = _extract_gpkg_municipality(tmp_file, MUNICIPIO_IBGE)
    tmp_file.unlink(missing_ok=True)
    return features, source_sha


def main(argv=None, *, fetcher=None, storage=None, conn=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", choices=("dev", "lab"), default="dev")
    parser.add_argument("--exportar", type=Path, default=None)
    args = parser.parse_args(argv)

    owns_conn = conn is None
    if conn is None:
        conn = app_connection(args.env)
    try:
        if conn.execute("SELECT to_regclass('public.territorio_setor')").fetchone()[0] is None:
            raise RuntimeError(
                "Tabelas territoriais ausentes; aplique db/migrations/0104_territorio.sql"
            )
        if fetcher is None:
            fetcher = Fetcher()
        if storage is None:
            os.environ.setdefault("ICS_STORAGE_ROOT", str(Path(r"C:\ics\evidence") / args.env))
            storage = StorageManager(catalog=PostgresCatalog(
                make_conninfo(conn.info.dsn, password=conn.info.password)
            ))

        with tempfile.TemporaryDirectory(prefix="ics_ibge_geo_") as tmp:
            tmp_dir = Path(tmp)
            raw_setores, setores_src_sha = _download_and_clip(
                fetcher, SETORES_URL, tmp_dir, "SP_setores_CD2022.gpkg"
            )
            raw_bairros, bairros_src_sha = _download_and_clip(
                fetcher, BAIRROS_URL, tmp_dir, "SP_bairros_CD2022.gpkg"
            )

        setores = [
            {
                "cd_setor": str(f["CD_SETOR"]),
                "cd_bairro": str(f["CD_BAIRRO"]) if f.get("CD_BAIRRO") else None,
                "wkt": _wkb_to_wkt_4326(conn, f["WKB_HEX"], f["SRID"]),
            }
            for f in raw_setores
        ]
        bairros = [
            {
                "cd_bairro": str(f["CD_BAIRRO"]),
                "nome": str(f["NM_BAIRRO"]),
                "wkt": _wkb_to_wkt_4326(conn, f["WKB_HEX"], f["SRID"]),
            }
            for f in raw_bairros
            if f.get("CD_BAIRRO") and f.get("NM_BAIRRO")
        ]

        clip_payload = json.dumps(
            {
                "municipio": MUNICIPIO_IBGE,
                "setores_source_sha256": setores_src_sha,
                "bairros_source_sha256": bairros_src_sha,
                "setores": setores,
                "bairros": bairros,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        clip_sha = storage.put(clip_payload, group=GROUP, reproducible=True)
        expected_sha = hashlib.sha256(clip_payload).hexdigest()
        if clip_sha != expected_sha:
            raise RuntimeError("SHA-256 do StorageManager diverge do recorte calculado")

        carregar(conn, clip_sha, setores, bairros)
        relatorio = run(conn, clip_sha)
        if args.exportar is not None:
            exportar(conn, clip_sha, args.exportar)
        print(json.dumps(relatorio, ensure_ascii=False, indent=2))
        return relatorio
    finally:
        if owns_conn:
            conn.close()


if __name__ == "__main__":
    main()
