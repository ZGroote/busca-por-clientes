"""Local address matching against the IBGE CNEFE 2022 extract for São Carlos."""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import shutil
import time
import unicodedata
import zipfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from random import Random
from urllib.parse import urljoin

from psycopg.conninfo import make_conninfo
from psycopg.types.json import Jsonb
from psycopg.rows import dict_row

from ics.fetch import Fetcher
from ics.importers.cnpj import app_connection, peak_memory
from ics.postgres_catalog import PostgresCatalog
from ics.storage import StorageManager
from ics.temporal import load_config


SOURCE_URL = (
    "https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/"
    "Censo_Demografico_2022/Arquivos_CNEFE/CSV/Municipio/35_SP/3548906_SAO_CARLOS.zip"
)
GROUP = "ibge/cnefe/2022/3548906"
ATTRIBUTION = "IBGE, Cadastro Nacional de Endereços para Fins Estatísticos (CNEFE), Censo Demográfico 2022"
REFERENCE_DATE = date(2022, 8, 1)
EXTRACTOR_VERSION = "cnefe_2022_v1"
_PREFIXES = {
    "R": "RUA", "RUA": "RUA", "AV": "AVENIDA", "AVENIDA": "AVENIDA",
    "AL": "ALAMEDA", "ALAMEDA": "ALAMEDA", "PCA": "PRACA", "PRACA": "PRACA",
    "EST": "ESTRADA", "ESTRADA": "ESTRADA", "ROD": "RODOVIA", "RODOVIA": "RODOVIA",
    "TV": "TRAVESSA", "TRAV": "TRAVESSA", "TRAVESSA": "TRAVESSA",
}
_REQUIRED_COLUMNS = {
    "COD_UNICO_ENDERECO", "CEP", "NOM_TIPO_SEGLOGR", "NOM_TITULO_SEGLOGR",
    "NOM_SEGLOGR", "NUM_ENDERECO", "DSC_MODIFICADOR", "LATITUDE", "LONGITUDE",
    "NV_GEO_COORD", "COD_ESPECIE",
}


def normalize_logradouro(value: str | None) -> str:
    """Fold accents, expand common street types, and normalize whitespace."""
    folded = unicodedata.normalize("NFKD", value or "")
    text = folded.encode("ascii", "ignore").decode("ascii").upper()
    words = re.findall(r"[A-Z0-9]+", text)
    if words:
        words[0] = _PREFIXES.get(words[0], words[0])
    return " ".join(words)


def normalize_numero(raw: str | None) -> tuple[int | None, str]:
    text = (raw or "").strip().upper().replace(".", "")
    if not text or text in {"0", "SN", "S/N", "S N"}:
        return None, ""
    match = re.fullmatch(r"0*(\d+)\s*-?\s*([A-Z]?)", text)
    if not match:
        return None, ""
    number = int(match.group(1))
    return (number, match.group(2)) if number else (None, "")


def _cep(raw: str | None) -> str:
    return re.sub(r"\D", "", raw or "")


def _number_text(number: int | None, suffix: str) -> str | None:
    return f"{number}{suffix}" if number is not None else None


def parse_cnefe_row(row: dict[str, str], *, line_number: int | None = None) -> dict | None:
    """Parse one CNEFE CSV record; invalid or missing coordinates are discarded."""
    cep = _cep(row.get("CEP"))
    street = " ".join(filter(None, (
        row.get("NOM_TIPO_SEGLOGR", ""), row.get("NOM_TITULO_SEGLOGR", ""),
        row.get("NOM_SEGLOGR", ""),
    )))
    try:
        lat = float((row.get("LATITUDE") or "").strip().replace(",", "."))
        lon = float((row.get("LONGITUDE") or "").strip().replace(",", "."))
    except ValueError:
        return None
    if len(cep) != 8 or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        return None
    number, suffix = normalize_numero(row.get("NUM_ENDERECO"))
    modifier = normalize_logradouro(row.get("DSC_MODIFICADOR", row.get("MODIFICADOR", "")))
    if modifier and len(modifier) == 1 and modifier.isalpha() and not suffix:
        suffix = modifier
    return {
        "cod_unico": row.get("COD_UNICO_ENDERECO", ""), "linha_origem": line_number,
        "cep": cep, "logradouro_norm": normalize_logradouro(street),
        "numero": number, "sufixo": suffix, "numero_texto": _number_text(number, suffix),
        "lat": lat, "lon": lon, "nv_geo_coord": _as_int(row.get("NV_GEO_COORD")),
        "especie": _as_int(row.get("COD_ESPECIE")),
    }


def _as_int(raw: str | None) -> int | None:
    try:
        return int(raw) if raw and raw.strip() else None
    except ValueError:
        return None


def build_cnefe_index(rows):
    by_exact: dict[tuple, list[dict]] = defaultdict(list)
    by_street: dict[tuple, list[dict]] = defaultdict(list)
    by_cep: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        if row is None:
            continue
        by_cep[row["cep"]].append(row)
        by_street[(row["cep"], row["logradouro_norm"])].append(row)
        if row["numero"] is not None:
            by_exact[(row["cep"], row["logradouro_norm"], row["numero"], row["sufixo"])].append(row)
    order = lambda row: (row.get("linha_origem") or 0, row.get("cod_unico", ""))
    for groups in (by_exact, by_street, by_cep):
        for records in groups.values():
            records.sort(key=order)
    return {"exact": by_exact, "street": by_street, "cep": by_cep}


def _match_result(level: str, records: list[dict], *, distance: int | None = None) -> dict:
    records = sorted(records, key=lambda row: (row.get("linha_origem") or 0, row.get("cod_unico", "")))
    return {
        "nivel": level,
        "lat": sum(row["lat"] for row in records) / len(records) if records else None,
        "lon": sum(row["lon"] for row in records) / len(records) if records else None,
        "distancia_numero": distance,
        "empate": len(records) > 1,
        "nv_geo_coord": max((row["nv_geo_coord"] for row in records if row["nv_geo_coord"] is not None), default=None),
        "referencia_count": len(records),
        "referencias": ([row["linha_origem"] for row in records]
                        if len(records) <= 20 and all(row.get("linha_origem") is not None for row in records)
                        else []),
    }


def match_address(endereco: dict, index: dict) -> dict:
    cep = _cep(endereco.get("cep"))
    street = normalize_logradouro(endereco.get("logradouro"))
    number, suffix = normalize_numero(endereco.get("numero"))
    if not cep:
        return _match_result("nao_localizado", [])
    exact = index["exact"].get((cep, street, number, suffix), []) if number is not None else []
    if exact:
        return _match_result("numero_exato", exact)
    candidates = index["street"].get((cep, street), []) if street else []
    if candidates:
        if number is not None:
            numbered = [row for row in candidates if row["numero"] is not None]
            if numbered:
                distance = min(abs(row["numero"] - number) for row in numbered)
                return _match_result("logradouro_cep", [row for row in numbered
                                                          if abs(row["numero"] - number) == distance],
                                     distance=distance)
        return _match_result("logradouro_cep", candidates)
    cep_rows = index["cep"].get(cep, [])
    if cep_rows:
        return _match_result("cep", cep_rows)
    return _match_result("nao_localizado", [])


def _archive_rows(payload: bytes) -> list[dict]:
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = sorted(name for name in archive.namelist() if name.lower().endswith(".csv"))
        if len(names) != 1:
            raise ValueError(f"Esperado um CSV no ZIP do CNEFE, encontrados {len(names)}")
        raw = archive.read(names[0])
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    reader = csv.DictReader(io.StringIO(text), delimiter=";")
    fields = {field.strip().upper() for field in (reader.fieldnames or [])}
    missing = _REQUIRED_COLUMNS - fields
    if missing:
        raise ValueError(f"Colunas CNEFE ausentes: {', '.join(sorted(missing))}")
    result = []
    for line, row in enumerate(reader, start=1):
        normalized = {(key or "").strip().upper(): (value or "").strip()
                      for key, value in row.items() if key is not None}
        parsed = parse_cnefe_row(normalized, line_number=line)
        if parsed is not None:
            result.append(parsed)
    return result


def _manifest_bytes(digest: str, size: int) -> bytes:
    return (json.dumps({"sha256": digest, "size": size, "source_url": SOURCE_URL,
                        "attribution": ATTRIBUTION}, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":")) + "\n").encode("utf-8")


def _insert_reference(conn, digest: str, rows: list[dict]) -> int:
    written = 0
    with conn.cursor() as cur:
        for offset in range(0, len(rows), 1000):
            batch = rows[offset:offset + 1000]
            with conn.transaction():
                cur.executemany(
                    """INSERT INTO public.cnefe_endereco
                       (fonte_sha256, linha_origem, cep, logradouro_normalizado, numero,
                        nv_geo_coord, cod_especie, geom)
                       VALUES (%s, %s, %s, %s, %s, %s, %s,
                               ST_SetSRID(ST_MakePoint(%s, %s), 4326))
                       ON CONFLICT (fonte_sha256, linha_origem) DO UPDATE SET
                         cep = EXCLUDED.cep, logradouro_normalizado = EXCLUDED.logradouro_normalizado,
                         numero = EXCLUDED.numero, nv_geo_coord = EXCLUDED.nv_geo_coord,
                         cod_especie = EXCLUDED.cod_especie, geom = EXCLUDED.geom""",
                    [(digest, row["linha_origem"], row["cep"], row["logradouro_norm"],
                      row["numero_texto"], row["nv_geo_coord"], row["especie"], row["lon"], row["lat"])
                     for row in batch],
                )
            written += len(batch)
    return written


def _active_establishments(conn) -> list[dict]:
    # shortcut: Receita is current top authority for status/address; widen this if resolution changes.
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(
            """WITH latest_snapshot AS (
                   SELECT s.id
                   FROM public.snapshot s JOIN public.ingestion_run sr ON sr.id = s.ingestion_run_id
                   WHERE s.fonte = 'receita_cnpj' AND s.cobertura = 'completa'
                     AND sr.estado = 'concluida' AND sr.publicado_em <= statement_timestamp()
                   ORDER BY s.referencia DESC, sr.publicado_em DESC, s.id DESC LIMIT 1
               )
               SELECT seen.entity_id, status.valor #>> '{}' AS situacao,
                      address.id AS address_observation_id,
                      address.valor->>'logradouro' AS logradouro,
                      address.valor->>'tipo_logradouro' AS tipo_logradouro,
                      address.valor->>'numero' AS numero, address.valor->>'cep' AS cep,
                      address.valor->>'bairro' AS bairro, address.valor->>'municipio' AS municipio,
                      ent.chave_natural AS cnpj
               FROM latest_snapshot latest
               JOIN public.establishment_seen seen ON seen.snapshot_id = latest.id
               JOIN public.entity ent ON ent.id = seen.entity_id
               JOIN LATERAL (
                   SELECT o.* FROM public.observation o
                   JOIN public.ingestion_run r ON r.id = o.ingestion_run_id
                   WHERE o.entity_id = seen.entity_id AND o.atributo = 'situacao_cadastral'
                     AND o.fonte = 'receita_cnpj' AND r.estado = 'concluida'
                     AND r.publicado_em <= statement_timestamp() AND o.valido_desde_max <= current_date
                     AND NOT EXISTS (
                         SELECT FROM public.observation c
                         JOIN public.ingestion_run cr ON cr.id = c.ingestion_run_id
                         WHERE c.corrige_id = o.id AND cr.estado = 'concluida'
                           AND cr.publicado_em <= statement_timestamp())
                   ORDER BY r.publicado_em DESC, o.valido_desde_max DESC, o.id DESC LIMIT 1
               ) status ON true
               JOIN LATERAL (
                   SELECT o.* FROM public.observation o
                   JOIN public.ingestion_run r ON r.id = o.ingestion_run_id
                   WHERE o.entity_id = seen.entity_id AND o.atributo = 'endereco'
                     AND o.fonte = 'receita_cnpj' AND r.estado = 'concluida'
                     AND r.publicado_em <= statement_timestamp() AND o.valido_desde_max <= current_date
                     AND NOT EXISTS (
                         SELECT FROM public.observation c
                         JOIN public.ingestion_run cr ON cr.id = c.ingestion_run_id
                         WHERE c.corrige_id = o.id AND cr.estado = 'concluida'
                           AND cr.publicado_em <= statement_timestamp())
                   ORDER BY r.publicado_em DESC, o.valido_desde_max DESC, o.id DESC LIMIT 1
               ) address ON true
               WHERE ent.tipo = 'estabelecimento_cadastral' AND status.valor #>> '{}' = '02'
                 AND address.valor->>'municipio' = '7079'
               ORDER BY seen.entity_id"""
        ).fetchall()


def _register_matches(conn, run_id: int, digest: str, establishments: list[dict], index: dict) -> tuple[Counter, Counter, list[dict]]:
    totals: Counter = Counter()
    neighborhoods: Counter = Counter()
    matched = []
    with conn.cursor() as cur:
        for offset in range(0, len(establishments), 250):
            batch = establishments[offset:offset + 250]
            facts = []
            for establishment in batch:
                street = " ".join(filter(None, (establishment["tipo_logradouro"], establishment["logradouro"])))
                match = match_address({**establishment, "logradouro": street}, index)
                level = match["nivel"]
                totals[level] += 1
                neighborhoods[(establishment["bairro"] or "(sem bairro)", level)] += 1
                fact = {
                    "entity_id": establishment["entity_id"],
                    "address_observation_id": establishment["address_observation_id"],
                    "lat": match["lat"], "lon": match["lon"],
                    "nivel": level, "distancia": match["distancia_numero"], "empate": match["empate"],
                    "nv": match["nv_geo_coord"], "referencias": match["referencias"],
                    "referencia_count": match["referencia_count"],
                    "chave": {"cep": _cep(establishment["cep"]), "logradouro": normalize_logradouro(street),
                              "numero": normalize_numero(establishment["numero"])},
                    "ausencia": "desconhecido" if level == "nao_localizado" else None,
                }
                facts.append(fact)
                matched.append({**establishment, **match})
            with conn.transaction():
                cur.execute(
                    """SELECT public.registrar_observacao(
                           f.entity_id, 'geo', NULL, 'geocode_cnefe', %s, %s,
                           %s, %s, p_estado => CASE WHEN f.nivel = 'nao_localizado' THEN 'nao_localizado'
                                                     WHEN f.nivel = 'numero_exato' AND NOT f.empate
                                                          AND f.nv IN (1, 2) THEN 'confirmado'
                                                     ELSE 'provavel' END,
                           p_precisao => f.nv, p_evidence_sha256 => %s,
                           p_evidence_ref => f.evidence_ref,
                           p_valor_geom => CASE WHEN f.lat IS NULL THEN NULL
                               ELSE ST_SetSRID(ST_MakePoint(f.lon, f.lat), 4326) END,
                           p_origem_observation_id => f.address_observation_id,
                           p_ausencia => f.ausencia),
                       public.registrar_observacao(
                           f.entity_id, 'geo_casamento', f.metadata, 'geocode_cnefe', %s, %s,
                           %s, %s, p_estado => CASE WHEN f.nivel = 'nao_localizado'
                                                   THEN 'nao_localizado' ELSE 'confirmado' END,
                           p_precisao => f.nv, p_evidence_sha256 => %s,
                           p_evidence_ref => f.evidence_ref)
                       FROM jsonb_to_recordset(%s::jsonb) AS f(
                           entity_id bigint, lat double precision, lon double precision, nivel text,
                           distancia integer, empate boolean, nv smallint, ausencia text,
                           address_observation_id bigint, evidence_ref text, metadata jsonb)""",
                    (REFERENCE_DATE, run_id, "cnefe_match_v1", EXTRACTOR_VERSION, digest,
                     REFERENCE_DATE, run_id, "cnefe_match_v1", EXTRACTOR_VERSION, digest,
                     Jsonb([{**fact, "evidence_ref": json.dumps({
                         "object_sha256": digest, "match_level": fact["nivel"],
                         "numeric_distance": fact["distancia"], "tie": fact["empate"],
                         "cnefe_source_rows": fact["referencias"],
                         "reference_count": fact["referencia_count"], "match_key": fact["chave"],
                     }, separators=(",", ":")), "metadata": {
                         "nivel": fact["nivel"], "nv_geo_coord": fact["nv"],
                         "cnefe_ref": {"sha256": digest, "source_rows": fact["referencias"],
                                       "reference_count": fact["referencia_count"]},
                         "distancia_numeros": fact["distancia"],
                     }} for fact in facts])),
                )
    return totals, neighborhoods, matched


def _validation_sample(matched: list[dict], seed: int = 108) -> list[dict]:
    rng = Random(seed)
    sample = []
    for level in ("numero_exato", "logradouro_cep"):
        candidates = sorted((row for row in matched if row["nivel"] == level),
                            key=lambda row: row["entity_id"])
        if len(candidates) < 30:
            raise RuntimeError(f"Amostra insuficiente para {level}: {len(candidates)} (< 30)")
        for row in rng.sample(candidates, 30):
            cnpj = row["cnpj"] or ""
            masked = cnpj[:8] + "******" if len(cnpj) == 14 else "(mascarado)"
            address = " ".join(filter(None, (row["tipo_logradouro"], row["logradouro"], row["numero"])))
            sample.append({"nivel": level, "cnpj": masked, "endereco": address,
                           "bairro": row["bairro"], "cep": row["cep"],
                           "lat": row["lat"], "lon": row["lon"]})
    return sample


def _write_report(report: dict, *, reviews_dir: Path | None = None) -> Path:
    output = (reviews_dir or Path(__file__).resolve().parents[2] / "docs" / "reviews") / (
        "F1-08-geolocalizacao.md" if report["env"] == "dev" else f"F1-08-geolocalizacao-{report['env']}.md"
    )
    matches = report["matches"]
    lines = [
        "# F1-08 — Validação CNEFE 2022", "",
        f"Execução {report['env'].upper()}, lote `{report['run_id']}`. Acesso ao arquivo em 2026-12-03.",
        f"Fonte: [IBGE CNEFE 2022]({report['source_url']}) — {report['attribution']}.",
        f"Licença do conjunto: **não verificada** na revisão F0-07; acesso ao diretório oficial confirmado.",
        f"SHA-256 `{report['sha256']}`, {report['bytes']:,} bytes; {report['cnefe_rows']:,} registros CNEFE com coordenadas válidas.",
        f"Estabelecimentos ativos em São Carlos: {report['active_establishments']:,}.", "",
        "## Resultado por nível", "", "| Nível | Estabelecimentos |", "|---|---:|",
    ]
    for level, count in matches.items():
        lines.append(f"| `{level}` | {count:,} |")
    lines.extend(["", f"Tempo: {report['seconds']} s; pico RSS: {report['peak_rss_bytes']:,} bytes; espaço livre: {report['disk_free_bytes']:,} bytes.",
                  "", "## Sanidade territorial", "",
                  "Contagem fora do polígono: não calculada. Não há polígono municipal IBGE local no banco/configuração; não foi substituído por uma caixa aproximada.",
                  "", "## Precisão CNEFE", "",
                  "`NV_GEO_COORD`: 1=coordenada original; 2=coordenada modificada para apartamentos; 3=estimada; 4=face de quadra; 5=localidade; 6=setor censitário ([IBGE, Nota Metodológica n. 04, quadro 1](https://www.ibge.gov.br/biblioteca/visualizacao/livros/liv102091.pdf#page=20)).",
                  "Casamentos exatos sem empate e NV 1–2 foram marcados confirmados; os demais pontos, prováveis.",
                  "", "## Amostra fixa (seed 108)", "",
                  "CNPJ aparece mascarado; validar visualmente sem geocodificador externo.", "",
                  "| Nível | CNPJ mascarado | Endereço | Bairro | CEP | Latitude | Longitude |",
                  "|---|---|---|---|---|---:|---:|"])
    for row in report["validation_sample"]:
        lines.append(f"| {row['nivel']} | {row['cnpj']} | {row['endereco']} | {row['bairro'] or ''} | {row['cep'] or ''} | {row['lat'] if row['lat'] is not None else ''} | {row['lon'] if row['lon'] is not None else ''} |")
    lines.extend(["", "## Por bairro", "", "| Bairro | Nível | Total |", "|---|---|---:|"])
    for key, count in report["by_neighborhood"].items():
        neighborhood, level = key.rsplit("|", 1)
        lines.append(f"| {neighborhood} | {level} | {count:,} |")
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output


def main(argv=None, *, fetcher=None, storage=None, conn=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", choices=("dev", "lab"), default="dev")
    args = parser.parse_args(argv)
    started = time.perf_counter()
    owns_conn = conn is None
    if conn is None:
        conn = app_connection(args.env)
    run_id = None
    try:
        if conn.execute("SELECT to_regclass('public.cnefe_endereco')").fetchone()[0] is None:
            raise RuntimeError("Tabela CNEFE ausente; aplique db/migrations/0202_cnefe_endereco.sql via migrate.ps1 -Env dev")
        if fetcher is None:
            fetcher = Fetcher()
        if storage is None:
            os.environ.setdefault("ICS_STORAGE_ROOT", str(Path(r"C:\ics\evidence") / args.env))
            storage = StorageManager(catalog=PostgresCatalog(
                make_conninfo(conn.info.dsn, password=conn.info.password)
            ))
        with fetcher.fetch_stream("ibge_cnefe", SOURCE_URL) as stream:
            payload = b"".join(stream)
            digest, size = stream.sha256, stream.size
        if digest is None or size != len(payload):
            raise RuntimeError("Evidência de streaming incompleta ou divergente")
        if size > 20_000_000:
            raise ValueError(f"ZIP CNEFE maior que o limite esperado: {size} bytes")
        rows = _archive_rows(payload)
        if not rows or len(rows) > 500_000:
            raise ValueError(f"Quantidade de registros CNEFE fora do limite esperado: {len(rows)}")
        stored = storage.put(payload, group=GROUP, reproducible=True)
        if stored != digest:
            raise RuntimeError("SHA-256 do StorageManager diverge da evidência fetch_stream")
        storage.put(_manifest_bytes(digest, size), group=GROUP, reproducible=True)
        index = build_cnefe_index(rows)
        _insert_reference(conn, digest, rows)
        load_config(conn)
        establishments = _active_establishments(conn)
        with conn.transaction():
            run_id, = conn.execute(
                """INSERT INTO public.ingestion_run
                   (fonte, url, metodo, sha256_origem, bytes, versao_codigo, versao_schema)
                   VALUES ('geocode_cnefe', %s, 'fetch_stream', %s, %s, %s, '0202') RETURNING id""",
                (SOURCE_URL, digest, size, EXTRACTOR_VERSION),
            ).fetchone()
        totals, neighborhoods, matched = _register_matches(conn, run_id, digest, establishments, index)
        sample = _validation_sample(matched)
        with conn.transaction():
            conn.execute("SELECT public.publicar_lote(%s)", (run_id,))
        disk = shutil.disk_usage(storage.root)
        report = {
            "env": args.env, "run_id": run_id, "source_url": SOURCE_URL, "attribution": ATTRIBUTION,
            "sha256": digest, "bytes": size, "cnefe_rows": len(rows),
            "active_establishments": len(establishments), "matches": dict(sorted(totals.items())),
            "by_neighborhood": {f"{neighborhood}|{level}": count
                                for (neighborhood, level), count in sorted(neighborhoods.items())},
            "outside_municipality_polygon": None,
            "outside_polygon_reason": "Não há polígono municipal IBGE instalado no banco/configuração atual.",
            "seconds": round(time.perf_counter() - started, 3), "peak_rss_bytes": peak_memory(),
            "disk_free_bytes": disk.free, "seed": 108, "validation_sample": sample,
        }
        report["report_path"] = str(_write_report(report))
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
        return report
    except Exception as error:
        if run_id is not None:
            conn.execute(
                "UPDATE public.ingestion_run SET estado = 'falhou', erro = %s WHERE id = %s AND estado = 'em_andamento'",
                (f"{type(error).__name__}: {error}"[:2000], run_id),
            )
        raise
    finally:
        if owns_conn:
            conn.close()


if __name__ == "__main__":
    main()
