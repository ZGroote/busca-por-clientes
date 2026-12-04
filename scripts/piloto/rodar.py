"""Executa a amostra do piloto usando os verificadores existentes."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sqlite3
import time
import tomllib
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from ics.site_verifier import SiteVerifier, _configured, _configured_storage, record_observations
from ics.oportunidades import avaliar_oportunidades
from ics.tecnologias import detectar_tecnologias
from ics.osm_sites import normalize_site_url

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STATE = Path(r"C:\ics\state\piloto\rodar.sqlite3")
DEFAULT_OUTPUT = Path(r"C:\ics\run\piloto")
ATTRIBUTES = ("endereco", "nome_fantasia", "razao_social", "segmento", "relevancia_comercial",
              "site_candidato", "dominio_email", "rel_pessoa_juridica")
STATE_SQL = """SELECT entity_id, atributo, valor, estado, observation_id
FROM public.estado_em(current_date, clock_timestamp(), NULL, ARRAY[%s]::bigint[], %s::text[])"""


def _read_sample(path, limit=None):
    raw = Path(path).read_bytes()
    rows = list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))
    if not rows or not {"id", "segmento"} <= rows[0].keys():
        raise ValueError("amostra CSV deve conter id e segmento")
    if limit is not None:
        if limit < 1:
            raise ValueError("--limite precisa ser positivo")
        rows = rows[:limit]
    return rows, hashlib.sha256(raw).hexdigest()


def _rows(conn, cnpj):
    entity = conn.execute("SELECT id FROM public.entity WHERE chave_natural=%s AND tipo='estabelecimento_cadastral'",
                          (cnpj,)).fetchone()
    if not entity:
        raise LookupError("estabelecimento não localizado")
    rows = [dict(row) for row in conn.execute(STATE_SQL, (entity["id"], list(ATTRIBUTES))).fetchall()]
    relation = next((row["valor"] for row in rows
                     if row["atributo"] == "rel_pessoa_juridica" and isinstance(row["valor"], dict)), {})
    company_id = relation.get("entity_id")
    if company_id is not None:
        rows.extend(dict(row) for row in conn.execute(STATE_SQL, (company_id, ["razao_social"])).fetchall())
    return entity["id"], rows


def _candidate_inputs(rows):
    sites, emails = set(), set()
    for row in rows:
        value = row["valor"]
        if row["estado"] not in {"confirmado", "provavel"}:
            continue
        if row["atributo"] == "site_candidato":
            values = value if isinstance(value, list) else [value]
            for item in values:
                url = item if isinstance(item, str) else item.get("url_candidata") if isinstance(item, dict) else None
                normalized = normalize_site_url(url)
                if normalized:
                    sites.add(normalized)
        elif row["atributo"] == "dominio_email" and isinstance(value, str) and value != "compartilhado":
            emails.add(value)
    return sorted(sites), sorted(emails)


def _protocol_segment(segment, path=ROOT / "config" / "protocolos.toml"):
    """Usa o catálogo específico ou o protocolo genérico para segmentos sem protocolo próprio."""
    with Path(path).open("rb") as file:
        return segment if segment in tomllib.load(file)["segmentos"] else "generico"


def _entity_facts(rows, sample):
    facts = {row["atributo"]: row for row in rows}
    address = (facts.get("endereco") or {}).get("valor") or {}
    legal_name = (facts.get("razao_social") or {}).get("valor") or ""
    return {"name": (facts.get("nome_fantasia") or {}).get("valor") or legal_name,
            "legal_name": legal_name,
            "cep": address.get("cep", ""), "number": address.get("numero", ""),
            "street": " ".join(filter(None, (address.get("tipo_logradouro"), address.get("logradouro")))),
            "complement": address.get("complemento", ""),
            "uf": address.get("uf", ""),
            "city": "São Carlos" if str(address.get("municipio", "")) == "7079" else "",
            "segment": sample.get("segmento") or (facts.get("segmento") or {}).get("valor") or ""}


def _state_db(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS pilot_run (id INTEGER PRIMARY KEY, env TEXT, sample_hash TEXT, started_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    db.execute("CREATE TABLE IF NOT EXISTS pilot_entity (run_id INTEGER, entity_key TEXT, status TEXT, result TEXT, PRIMARY KEY(run_id, entity_key))")
    return db


def _run_entity(conn, verifier, sample, *, dry):
    timings, ids, failures = {}, [], []
    site_states = defaultdict(list)
    observation_states = Counter()
    started = time.perf_counter()
    t = time.perf_counter(); entity_id, rows = _rows(conn, sample["id"]); timings["candidatos"] = time.perf_counter() - t
    sites, emails = _candidate_inputs(rows)
    facts = _entity_facts(rows, sample)
    if not sites and not emails:
        t = time.perf_counter()
        outcome = avaliar_oportunidades(rows, entity_id=entity_id)
        timings["oportunidades"] = time.perf_counter() - t
        return {"estado": "nao_localizado", "observacao_ids": [], "oportunidades": _opportunity_rows(outcome),
                "site_estados": dict(site_states), "estados_observacao": dict(observation_states),
                "telemetria": {"segundos": timings, "requisicoes": 0, "bytes": 0, "falhas": [],
                               "total_s": time.perf_counter() - started}, "dry": dry}
    checked = []
    requests_before = _request_count(verifier.state_path)
    bytes_read = 0
    if not dry:
        t = time.perf_counter()
        checked = verifier.check_candidates(sites, declared_domains=emails, establishment_name=facts["name"],
            establishment_legal_name=facts["legal_name"],
            establishment_cnpj=sample["id"], establishment_cep=facts["cep"],
            establishment_street=facts["street"], establishment_number=facts["number"],
            establishment_complement=facts["complement"], establishment_city=facts["city"],
            establishment_uf=facts["uf"],
            segment=_protocol_segment(facts["segment"]))
        timings["verificacao"] = time.perf_counter() - t
        storage = verifier.storage
        for item in checked:
            if item.get("failure"):
                failures.append(item["failure"])
                observations = item["observations"]
                result = {"observations": observations}
            else:
                if storage is None:
                    storage = verifier.storage = _configured_storage()
                result = item["result"]
                evidence = json.loads(result["evidence"])
                bodies = []
                t = time.perf_counter()
                for ref, url in zip(evidence.get("html_sha256", []), evidence.get("urls", [])):
                    import gzip
                    body = gzip.decompress(storage.get_local(ref)); bytes_read += len(body)
                    bodies.append(detectar_tecnologias(body.decode("utf-8", "replace"),
                                                       evidence.get("cabecalhos", {}), url)["site_tecnologias"])
                timings["tecnologias"] = timings.get("tecnologias", 0) + time.perf_counter() - t
                if bodies:
                    detections = [d for body in bodies for d in body["valor"]["tecnologias"]]
                    result["observations"]["site_tecnologias"] = {
                        "estado": "confirmado" if any(d["estado"] == "confirmado" for d in detections)
                                  else "provavel" if detections else "nao_verificado",
                        "valor": {"url_candidata": item["candidate"], "tecnologias": detections}}
            for attribute, fact in result["observations"].items():
                site_states[attribute].append(fact["estado"])
                observation_states[fact["estado"]] += 1
            t = time.perf_counter()
            with conn.transaction():
                run_id = record_observations(conn, entity_id, item["candidate"], result, date.today())
            timings["persistencia"] = timings.get("persistencia", 0) + time.perf_counter() - t
            published = conn.execute("SELECT id, atributo, valor, estado FROM public.observation WHERE ingestion_run_id=%s",
                                     (run_id,)).fetchall()
            ids.extend(row["id"] for row in published)
            rows.extend({"entity_id": entity_id, "observation_id": row["id"],
                         "atributo": row["atributo"], "valor": row["valor"], "estado": row["estado"]}
                        for row in published)
    else:
        timings["verificacao"] = 0
    t = time.perf_counter(); opportunities = avaliar_oportunidades(rows, entity_id=entity_id)
    timings["oportunidades"] = time.perf_counter() - t
    validado = any(state in {"confirmado", "provavel"}
                   for state in site_states.get("site_titularidade", []))
    return {"estado": ("falha" if failures else "modo_seco" if dry else "avaliado"),
            "validado": validado, "observacao_ids": ids,
            "oportunidades": _opportunity_rows(opportunities),
            "site_estados": dict(site_states), "estados_observacao": dict(observation_states),
            "telemetria": {"segundos": timings, "requisicoes": _request_count(verifier.state_path)-requests_before,
                           "bytes": bytes_read, "falhas": failures, "total_s": time.perf_counter()-started},
            "dry": dry}


def _opportunity_rows(result):
    return [{"regra_id": item["oportunidade_id"], "confianca": item["confianca"],
             "evidencias": item["evidencias"]} for item in result["oportunidades"]]


def _request_count(path):
    try:
        with sqlite3.connect(path) as db:
            return db.execute("SELECT COALESCE(SUM(requests),0) FROM site_domain_state").fetchone()[0]
    except sqlite3.Error:
        return 0


def main(argv=None, *, connection=None, verifier=None, state_path=DEFAULT_STATE, output_dir=DEFAULT_OUTPUT):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", required=True)
    parser.add_argument("--amostra", type=Path, required=True)
    parser.add_argument("--limite", type=int)
    parser.add_argument("--retomar", action="store_true")
    args = parser.parse_args(argv)
    if args.env not in {"lab", "dev"}:
        parser.error("--env deve ser lab ou dev")
    # mesma raiz de evidência dos importadores; o .env.storage não pode mandar o LAB para outro ambiente
    os.environ.setdefault("ICS_STORAGE_ROOT", rf"C:\ics\evidence\{args.env}")
    samples, sample_hash = _read_sample(args.amostra, args.limite)
    dry = not _configured(ROOT / "config" / "sources.toml")["enabled"]
    if dry:
        print("AVISO: site_estabelecimento.enabled=false; modo seco (candidatos e oportunidades).")
    db = _state_db(state_path)
    own_conn = connection is None
    if own_conn:
        from ics.importers.cnpj import app_connection
        from psycopg.rows import dict_row
        connection = app_connection(args.env)
        connection.row_factory = dict_row
    verifier = verifier or SiteVerifier()
    try:
        runs = db.execute("SELECT id FROM pilot_run WHERE env=? AND sample_hash=? ORDER BY id DESC LIMIT 1",
                          (args.env, sample_hash)).fetchone() if args.retomar else None
        run_id = runs[0] if runs else db.execute("INSERT INTO pilot_run(env,sample_hash) VALUES(?,?)",
                                                 (args.env, sample_hash)).lastrowid
        results = {}
        for sample in samples:
            key = sample["id"]
            prior = db.execute("SELECT status,result FROM pilot_entity WHERE run_id=? AND entity_key=?",
                               (run_id, key)).fetchone()
            if prior:
                results[key] = json.loads(prior[1]) if prior[1] else {"estado": "interrompido", "observacao_ids": [],
                    "telemetria": {"falhas": ["interrompido_no_meio; nao repetido"]}, "oportunidades": 0}
                continue
            db.execute("INSERT INTO pilot_entity(run_id,entity_key,status) VALUES(?,?,'iniciado')", (run_id, key)); db.commit()
            try:
                result = _run_entity(connection, verifier, sample, dry=dry)
            except Exception as error:
                result = {"estado": "falha", "observacao_ids": [], "oportunidades": 0,
                          "telemetria": {"falhas": [type(error).__name__], "erro": str(error)}}
            results[key] = result
            db.execute("UPDATE pilot_entity SET status='concluido', result=? WHERE run_id=? AND entity_key=?",
                       (json.dumps(result, ensure_ascii=False), run_id, key)); db.commit()
    finally:
        db.close()
        if own_conn:
            connection.close()
    output_dir = Path(output_dir); output_dir.mkdir(parents=True, exist_ok=True)
    fields = ["id", "segmento", "estado", "site_disponibilidade", "site_titularidade",
              "site_associacao", "site_funcionalidades", "observacao_ids", "oportunidades", "falhas"]
    with (output_dir / "resultado.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fields); writer.writeheader()
        for sample in samples:
            result = results[sample["id"]]
            writer.writerow({"id": sample["id"], "segmento": sample["segmento"], "estado": result["estado"],
                             **{attribute: json.dumps(result.get("site_estados", {}).get(attribute, []), ensure_ascii=False)
                                for attribute in fields[3:7]},
                             "observacao_ids": json.dumps(result.get("observacao_ids", [])),
                             "oportunidades": json.dumps(result.get("oportunidades", []), ensure_ascii=False),
                             "falhas": json.dumps(result.get("telemetria", {}).get("falhas", []), ensure_ascii=False)})
    states, segments = Counter(), Counter(); observation_states = Counter(); failure_types = Counter()
    telemetry = defaultdict(float); step_seconds = defaultdict(float); validated = 0
    for sample in samples:
        result = results[sample["id"]]; states[result["estado"]] += 1; segments[sample["segmento"]] += 1
        data = result.get("telemetria", {}); validated += bool(result.get("validado"))
        observation_states.update(result.get("estados_observacao", {}))
        failure_types.update(data.get("falhas", []))
        for name in ("requisicoes", "bytes", "total_s"):
            telemetry[name] += data.get(name, 0)
        for name, seconds in data.get("segundos", {}).items():
            step_seconds[name] += seconds
    telemetry["segundos_por_estabelecimento_validado"] = telemetry["total_s"] / validated if validated else None
    telemetry["segundos_por_etapa"] = dict(step_seconds)
    summary = {"env": args.env, "contagens_estado": dict(states), "contagens_segmento": dict(segments),
               "estados_observacao": dict(observation_states), "tipos_falha": dict(failure_types),
               "telemetria": dict(telemetry), "modo_seco": dry}
    (output_dir / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
