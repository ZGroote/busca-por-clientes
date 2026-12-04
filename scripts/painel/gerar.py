"""Gera um painel local e estático a partir do estado temporal atual."""
from __future__ import annotations

import argparse
import csv
import json
import os
import sqlite3
import tomllib
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PILOT = Path(r"C:\ics\run\piloto")
DEFAULT_OUTPUT = Path(r"C:\ics\run\painel\index.html")
DEFAULT_FETCH_DB = Path(r"C:\ics\state\fetch.sqlite3")
STATE_ATTRIBUTES = (
    "situacao_cadastral", "natureza_juridica", "nome_fantasia", "razao_social", "endereco",
    "geo", "territorio", "segmento", "relevancia_comercial", "site_candidato", "dominio_email",
    "site_disponibilidade", "site_titularidade", "site_associacao", "site_funcionalidades",
    "site_tecnologias", "cnaes_secundarios", "marcas",
)
SITE_ATTRIBUTES = ("site_disponibilidade", "site_titularidade", "site_associacao", "site_funcionalidades")
SITE_STATE_SQL = """SELECT entity_id, atributo, valor, ausencia, observation_id, fonte, estado,
incerto, candidatos, conflito, motivo, valido_desde_min, valido_desde_max, ultima_confirmacao
FROM public.estado_em(%s::date, %s::timestamptz, NULL, %s::bigint[], %s::text[])"""


def _safe_json(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":"))
            .replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def _json_value(value):
    return value if isinstance(value, (dict, list, str, int, float, bool)) or value is None else str(value)


def _value(rows, attribute, default=None):
    fact = rows.get(attribute)
    return fact.get("valor") if fact else default


def _ids_from_state(row):
    ids = set()
    if row.get("observation_id") is not None:
        ids.add(int(row["observation_id"]))
    candidates = row.get("candidatos")
    if isinstance(candidates, list):
        for item in candidates:
            if isinstance(item, dict) and item.get("observation_id") is not None:
                ids.add(int(item["observation_id"]))
    return ids


def _read_evidence_metadata(conn, observation_ids, storage_root):
    metadata = {}
    ids = sorted(observation_ids)
    for offset in range(0, len(ids), 500):
        batch = ids[offset:offset + 500]
        rows = conn.execute(
            """SELECT o.id, o.entity_id, o.atributo, o.estado, o.referencia::text AS referencia,
                      o.fonte, o.evidence_sha256, o.evidence_ref, r.url
               FROM public.observation o JOIN public.ingestion_run r ON r.id=o.ingestion_run_id
               WHERE o.id = ANY(%s::bigint[])""", (batch,)).fetchall()
        for row in rows:
            item = dict(row)
            fragment = ""
            digest = item.get("evidence_sha256")
            if isinstance(digest, str) and len(digest) == 64:
                path = storage_root / "objects" / digest[:2] / digest[2:4] / digest
                try:
                    raw = path.read_bytes()
                    if sha256(raw).hexdigest() == digest:
                        content = json.loads(raw.decode("utf-8"))
                        parts = content.get("fragmentos", []) if isinstance(content, dict) else []
                        fragment = " · ".join(str(part.get("texto", "")) for part in parts
                                               if isinstance(part, dict) and part.get("texto"))[:1200]
                except (OSError, UnicodeError, json.JSONDecodeError):
                    pass
            item["fragmento"] = fragment
            metadata[item["id"]] = item
    return metadata


def _load_json(path, notices, label):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return None
    except (OSError, json.JSONDecodeError) as error:
        notices.append(f"{label}: arquivo não pôde ser lido ({type(error).__name__}).")
        return None


def _load_pilot(pilot_dir, notices):
    results, summary = {}, _load_json(pilot_dir / "resumo.json", notices, "Resumo do piloto")
    try:
        with (pilot_dir / "resultado.csv").open(encoding="utf-8-sig", newline="") as source:
            for row in csv.DictReader(source):
                if row.get("id"):
                    results[row["id"]] = row
    except FileNotFoundError:
        pass
    except (OSError, csv.Error) as error:
        notices.append(f"Resultado do piloto: arquivo não pôde ser lido ({type(error).__name__}).")
    metrics = _load_json(pilot_dir / "metricas.json", notices, "Métricas do piloto")
    return {"resultados": results, "resumo": summary, "metricas": metrics,
            "resultado_count": len(results)}


def _fetch_usage(path):
    if not path.is_file():
        return {"available": False, "sources": [], "site_domains": []}
    uri = path.resolve().as_uri() + "?mode=ro"
    try:
        with sqlite3.connect(uri, uri=True) as db:
            db.row_factory = sqlite3.Row
            sources = [dict(row) for row in db.execute(
                "SELECT id, requests, bytes, blocked, suspended FROM sources ORDER BY id")]
            domains = []
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='site_domain_state'").fetchone():
                domains = [dict(row) for row in db.execute(
                    "SELECT domain, requests, pages FROM site_domain_state ORDER BY domain")]
            return {"available": True, "sources": sources, "site_domains": domains}
    except sqlite3.Error:
        return {"available": False, "sources": [], "site_domains": []}


def _hot_usage(root):
    paths = [root / name for name in ("objects", "packs", "cache")]
    total = 0
    for folder in paths:
        if not folder.is_dir():
            continue
        for current, dirs, files in os.walk(folder, followlinks=False):
            dirs[:] = [name for name in dirs if not (Path(current) / name).is_symlink()]
            for name in files:
                try:
                    total += (Path(current) / name).stat(follow_symlinks=False).st_size
                except OSError:
                    continue
    return {"available": root.exists(), "bytes": total, "root": str(root)}


def _queue_counts(conn):
    if not conn.execute("SELECT to_regclass('public.agent_task') AS table_name").fetchone()["table_name"]:
        return {"available": False, "states": {}}
    rows = conn.execute("SELECT estado, count(*) AS total FROM public.agent_task GROUP BY estado ORDER BY estado").fetchall()
    return {"available": True, "states": {row["estado"]: row["total"] for row in rows}}


def _read_evidence_digests(conn, observation_ids):
    result = {}
    ids = sorted(observation_ids)
    for offset in range(0, len(ids), 500):
        rows = conn.execute("SELECT id,evidence_sha256 FROM public.observation WHERE id=ANY(%s::bigint[])",
                            (ids[offset:offset + 500],)).fetchall()
        result.update({row["id"]: row["evidence_sha256"] for row in rows if row["evidence_sha256"]})
    return result


def _sector_geometry(conn, digest, counts):
    if not digest:
        return []
    table = conn.execute("SELECT to_regclass('public.territorio_setor') AS table_name").fetchone()["table_name"]
    if not table:
        return []
    rows = conn.execute(
        """SELECT s.cd_setor, b.nome AS bairro, ST_AsGeoJSON(s.geom)::jsonb AS geometry
           FROM public.territorio_setor s LEFT JOIN public.territorio_bairro b
             ON b.fonte_sha256=s.fonte_sha256 AND b.cd_bairro=s.cd_bairro
           WHERE s.fonte_sha256=%s ORDER BY s.cd_setor""", (digest,)).fetchall()
    result = []
    for row in rows:
        coverage = counts.get(row["cd_setor"], {})
        result.append({"type": "Feature", "geometry": row["geometry"], "properties": {
            "cd_setor": row["cd_setor"], "bairro": row["bairro"], "total": coverage.get("total", 0),
            "confirmados": coverage.get("confirmados", 0), "investigados": coverage.get("investigados", 0),
            "cobertura": (coverage.get("confirmados", 0) / coverage["total"] if coverage.get("total") else 0),
        }})
    return result


def _group_coverage(establishments, key):
    groups = defaultdict(lambda: {"total": 0, "confirmados": 0, "investigados": 0})
    for item in establishments:
        if not item["ativo"] or not item["elegivel"]:
            continue
        group = groups[item.get(key) or "não localizado"]
        group["total"] += 1
        group["confirmados"] += item["site_titularidade"] == "confirmado"
        group["investigados"] += item["investigado"]
    result = []
    for name, group in sorted(groups.items()):
        total = group["total"]
        result.append({"nome": name, **group,
                       "percentual_confirmado": group["confirmados"] / total if total else 0,
                       "percentual_investigado": group["investigados"] / total if total else 0})
    return result


def _select_detail_ids(items, pilot_ids, limit=500):
    eligible = [item for item in items if item["has_site_observation"] or item["has_candidate"]
                or item["id"] in pilot_ids]
    eligible.sort(key=lambda item: (item["id"] not in pilot_ids,
                                    not item["has_site_observation"], item["id"]))
    selected = [item["entity_id"] for item in eligible[:limit]]
    return selected, len(eligible)


def collect_data(conn, env, *, pilot_dir=DEFAULT_PILOT, fetch_db=DEFAULT_FETCH_DB,
                 storage_root=None, protocols_path=ROOT / "config" / "protocolos.toml",
                 opportunities_path=ROOT / "config" / "oportunidades.toml"):
    """Read-only snapshot. Every business fact comes from filtered estado_em rows."""
    from ics.oportunidades import avaliar_oportunidades

    storage_root = Path(storage_root or os.environ.get("ICS_STORAGE_ROOT", rf"C:\ics\evidence\{env}"))
    pilot_dir = Path(pilot_dir)
    notices = []
    snapshot = conn.execute("SELECT current_date::text AS snapshot, clock_timestamp()::text AS known_until").fetchone()
    entities = conn.execute(
        "SELECT id, chave_natural FROM public.entity WHERE tipo='estabelecimento_cadastral' ORDER BY id").fetchall()
    by_id = {row["id"]: {"entity_id": row["id"], "id": row["chave_natural"], "facts": {},
                          "site_states": {}, "has_site_observation": False, "has_candidate": False,
                          "territory_observation_id": None}
              for row in entities}
    state_counts = defaultdict(Counter)
    ids = list(by_id)
    for offset in range(0, len(ids), 500):
        batch = ids[offset:offset + 500]
        rows = conn.execute(SITE_STATE_SQL, (snapshot["snapshot"], snapshot["known_until"],
                                             batch, list(STATE_ATTRIBUTES))).fetchall()
        for raw in rows:
            attribute, entity = raw["atributo"], by_id[raw["entity_id"]]
            state_counts[attribute][raw["estado"]] += 1
            if attribute in {"situacao_cadastral", "natureza_juridica", "nome_fantasia", "razao_social",
                             "endereco", "geo", "territorio", "segmento", "relevancia_comercial"}:
                entity["facts"][attribute] = {"valor": _json_value(raw["valor"]), "estado": raw["estado"]}
                if attribute == "territorio":
                    entity["territory_observation_id"] = raw["observation_id"]
            elif attribute in SITE_ATTRIBUTES or attribute == "site_tecnologias":
                entity["has_site_observation"] = True
                entity["site_states"][attribute] = raw["estado"]
                if attribute == "site_titularidade":
                    entity["site_titularidade"] = raw["estado"]
                if attribute == "site_disponibilidade":
                    entity["investigado"] = True
            elif attribute == "site_candidato":
                entity["has_candidate"] = bool(raw["valor"])
            elif attribute == "dominio_email" and raw["valor"] not in (None, "compartilhado"):
                entity["has_candidate"] = True

    pilot = _load_pilot(pilot_dir, notices)
    pilot_ids = set(pilot["resultados"])
    population = list(by_id.values())
    for item in population:
        facts = item["facts"]
        item["nome"] = _value(facts, "nome_fantasia") or _value(facts, "razao_social") or item["id"]
        item["razao_social"] = _value(facts, "razao_social") or ""
        item["endereco"] = _value(facts, "endereco") or {}
        item["segmento"] = _value(facts, "segmento") or "não classificado"
        item["municipio"] = item["endereco"].get("municipio", "não localizado") if isinstance(item["endereco"], dict) else "não localizado"
        territory = _value(facts, "territorio") or {}
        if isinstance(territory, dict) and territory.get("cd_setor"):
            item["regiao"] = "Setor " + str(territory["cd_setor"])
            item["setor"] = str(territory["cd_setor"])
        else:
            bairro = item["endereco"].get("bairro") if isinstance(item["endereco"], dict) else None
            item["regiao"] = "Bairro " + str(bairro) if bairro else "não localizado"
            item["setor"] = None
        item["nivel_geo"] = territory.get("nivel") if isinstance(territory, dict) else None
        relevance = _value(facts, "relevancia_comercial")
        item["ativo"] = _value(facts, "situacao_cadastral") == "02"
        item["elegivel"] = relevance in {"alta", "media", "baixa"}
        item.setdefault("site_titularidade", "não verificado")
        item.setdefault("investigado", False)
    selected_ids, eligible_detail_count = _select_detail_ids(population, pilot_ids)
    omitted_count = eligible_detail_count - len(selected_ids)
    notices.append(f"Fichas detalhadas: {len(selected_ids)} de {eligible_detail_count}; limite {500}.")
    if omitted_count:
        notices.append(f"Detalhes limitados a 500 estabelecimentos; {omitted_count} elegíveis ficaram fora das fichas.")

    selected_set = set(selected_ids)
    details = {item["entity_id"]: {**item, "facts": {}} for item in population if item["entity_id"] in selected_set}
    detail_rows = []
    for offset in range(0, len(selected_ids), 500):
        batch = selected_ids[offset:offset + 500]
        rows = conn.execute(SITE_STATE_SQL, (snapshot["snapshot"], snapshot["known_until"],
                                             batch, list(STATE_ATTRIBUTES))).fetchall()
        for raw in rows:
            row = dict(raw)
            detail_rows.append(row)
            details[row["entity_id"]]["facts"][row["atributo"]] = {
                "valor": _json_value(row["valor"]), "ausencia": row["ausencia"], "estado": row["estado"],
                "observation_id": row["observation_id"], "fonte": row["fonte"],
                "incerto": row["incerto"], "conflito": row["conflito"], "motivo": row["motivo"],
                "valido_desde_min": str(row["valido_desde_min"]) if row["valido_desde_min"] else None,
                "valido_desde_max": str(row["valido_desde_max"]) if row["valido_desde_max"] else None,
                "ultima_confirmacao": str(row["ultima_confirmacao"]) if row["ultima_confirmacao"] else None,
            }
    observation_ids = set().union(*(_ids_from_state(row) for row in detail_rows)) if detail_rows else set()
    evidence = _read_evidence_metadata(conn, observation_ids, storage_root)
    territory_ids = {item["territory_observation_id"] for item in population
                     if item["territory_observation_id"] is not None}
    territory_digests = _read_evidence_digests(conn, territory_ids)
    digest_counts = Counter(territory_digests.values())
    evidence_by_entity = defaultdict(list)
    for evidence_row in evidence.values():
        evidence_by_entity[evidence_row["entity_id"]].append({
            "observation_id": evidence_row["id"], "atributo": evidence_row["atributo"],
            "estado": evidence_row["estado"], "url": evidence_row["url"],
            "referencia": evidence_row["referencia"], "sha256": evidence_row["evidence_sha256"],
            "fragmento": evidence_row["fragmento"],
        })
    for item in details.values():
        facts = item["facts"]
        item["site_states"] = {name: facts[name]["estado"] for name in SITE_ATTRIBUTES if name in facts}
        item["site_titularidade"] = item["site_states"].get("site_titularidade", "não verificado")
        item["investigado"] = "site_disponibilidade" in facts
        item["tecnologias"] = _value(facts, "site_tecnologias", {}) or {}
        item["evidencias"] = sorted(evidence_by_entity[item["entity_id"]],
                                    key=lambda row: (row["referencia"] or "", row["observation_id"]))
        rows_for_engine = [{"atributo": name, "valor": fact["valor"], "estado": fact["estado"],
                            "observation_id": fact["observation_id"]}
                           for name, fact in facts.items() if fact["valor"] is not None]
        opportunities = avaliar_oportunidades(rows_for_engine, entity_id=item["entity_id"])
        item["oportunidades"] = opportunities["oportunidades"]
        item["nao_observaveis"] = opportunities.get("nao_observaveis", [])
        for key in ("has_site_observation", "has_candidate", "territory_observation_id"):
            item.pop(key, None)
    establishments = list(details.values())
    for item in establishments:
        item["piloto"] = pilot["resultados"].get(item["id"])
    sector_counts = defaultdict(lambda: {"total": 0, "confirmados": 0, "investigados": 0})
    coverage_population = [item for item in population if item["ativo"] and item["elegivel"]]
    for item in coverage_population:
        if item["setor"]:
            bucket = sector_counts[item["setor"]]
            bucket["total"] += 1
            bucket["confirmados"] += item["site_titularidade"] == "confirmado"
            bucket["investigados"] += item["investigado"]
    available_hashes = set()
    if conn.execute("SELECT to_regclass('public.territorio_setor') AS table_name").fetchone()["table_name"]:
        available_hashes = {row["fonte_sha256"] for row in conn.execute(
            "SELECT DISTINCT fonte_sha256 FROM public.territorio_setor").fetchall()}
    map_hash = next(iter(sorted((digest for digest in digest_counts if digest in available_hashes),
                                key=lambda digest: (-digest_counts[digest], digest))), None)
    protocols = tomllib.loads(Path(protocols_path).read_text(encoding="utf-8"))
    opportunity_rules = tomllib.loads(Path(opportunities_path).read_text(encoding="utf-8"))
    by_city = _group_coverage(population, "municipio")
    by_segment = _group_coverage(population, "segmento")
    by_region = _group_coverage(population, "regiao")
    overview = {
        "identificados": len(population), "ativos": sum(item["ativo"] for item in population),
        "elegiveis": sum(item["elegivel"] for item in population),
        "investigados": sum(item["investigado"] for item in population),
        "site_confirmado": sum(item["site_titularidade"] == "confirmado" for item in population),
        "oportunidades": sum(len(item["oportunidades"]) for item in establishments),
    }
    return {
        "env": env, "snapshot": dict(snapshot), "overview": overview,
        "establishments": establishments, "detail_scope": {"limit": 500, "eligible": eligible_detail_count,
                                                              "included": len(selected_ids), "omitted": omitted_count},
        "coverage": {"cities": by_city, "segments": by_segment,
                                                          "regions": by_region},
        "map": {"features": _sector_geometry(conn, map_hash, sector_counts), "source_sha256": map_hash},
        "quality": {key: dict(value) for key, value in state_counts.items()},
        "pilot": pilot, "operations": {"queue": _queue_counts(conn), "fetch": _fetch_usage(Path(fetch_db)),
                                         "hot": _hot_usage(storage_root)},
        "protocols": protocols, "opportunity_config": opportunity_rules, "notices": notices,
    }


HTML = r'''<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Painel territorial offline</title>
<style>
:root{color-scheme:light;--ink:#182b39;--muted:#617380;--line:#d8e1e7;--paper:#f2f6f7;--white:#fff;--teal:#08635c;--gold:#d9a641;--blue:#2e668f}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:14px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}header{background:#123442;color:#fff;padding:1.4rem max(1rem,calc((100vw - 1280px)/2));border-bottom:4px solid var(--gold)}header h1{margin:0;font-size:1.5rem}header p{margin:.25rem 0;color:#d5e2e7}main{max-width:1280px;margin:auto;padding:1rem}.section{background:var(--white);border:1px solid var(--line);border-radius:8px;padding:1rem;margin:0 0 1rem}.section h2{margin:0 0 .75rem;font-size:1.1rem}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:.65rem}.card{padding:.8rem;border:1px solid var(--line);border-radius:6px}.card strong{display:block;font-size:1.45rem;color:var(--teal)}.muted,small{color:var(--muted)}.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr));gap:1rem}.table-wrap{overflow:auto}table{border-collapse:collapse;width:100%;font-size:.88rem}th,td{padding:.5rem .55rem;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}th{background:#edf3f5;position:sticky;top:0}button,select,input{font:inherit;padding:.45rem .55rem;border:1px solid #aab9c2;border-radius:4px;background:#fff;color:var(--ink)}button{cursor:pointer;background:var(--teal);color:white;border:0}button:hover{background:#064b46}button:focus-visible,select:focus-visible,input:focus-visible{outline:3px solid #e7b44c;outline-offset:2px}.filters{display:flex;gap:.5rem;flex-wrap:wrap;margin-bottom:.75rem}.filters label{display:flex;gap:.35rem;align-items:center}.link-button{background:none;color:var(--blue);padding:0;text-decoration:underline;text-align:left}.empty{padding:.75rem;color:var(--muted)}#map{width:100%;height:530px;border:1px solid var(--line);background:#fbfdfe}#map path{stroke:#536a78;stroke-width:.55;vector-effect:non-scaling-stroke;cursor:pointer}#map path:hover{stroke:#092f3d;stroke-width:1.7}pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:520px;overflow:auto;background:#f5f8f9;padding:.8rem;border:1px solid var(--line);border-radius:5px}details{margin:.5rem 0}details summary{cursor:pointer;font-weight:650}.evidence{border-left:3px solid #6d9d99;padding:.4rem .7rem;margin:.5rem 0;background:#f7faf9}.pill{display:inline-block;border:1px solid var(--line);border-radius:20px;padding:.08rem .5rem;margin:.1rem}.notice{color:#7a4b04;background:#fff6df;border:1px solid #f1d28d;padding:.55rem;margin:.4rem 0}#compare-entities{min-width:17rem;min-height:6rem}.scroll{max-height:480px;overflow:auto}@media(max-width:700px){main{padding:.65rem}.section{padding:.75rem}#map{height:380px}}
</style></head><body><header><h1>Painel territorial · <span id="env"></span></h1><p id="snapshot"></p><p class="muted">Snapshot offline. Nenhum dado é enviado pela página.</p></header><main>
<section class="section"><h2>Visão geral</h2><div class="cards" id="overview"></div><div id="notices"></div></section>
<section class="section"><h2>Cobertura territorial</h2><div id="map-status" class="muted"></div><svg id="map" viewBox="0 0 900 560" role="img" aria-label="Mapa offline de cobertura por setor censitário"></svg><div class="grid2"><div><h3>Por segmento</h3><div class="table-wrap" id="segments"></div></div><div><h3>Por cidade e região</h3><div class="filters"><label>Grupo <select id="coverage-kind"><option value="cities">Cidade</option><option value="regions">Região</option></select></label></div><div class="table-wrap" id="regions"></div></div></div></section>
<section class="section"><h2>Oportunidades</h2><div class="filters"><label>Segmento <select id="filter-segment"><option value="">Todos</option></select></label><label>Categoria <select id="filter-category"><option value="">Todas</option></select></label><label>Confiança <select id="filter-confidence"><option value="">Todas</option></select></label><label>Prioridade mínima <select id="filter-priority"><option value="0">Todas</option><option value="1">1</option><option value="2">2</option><option value="3">3</option></select></label></div><div class="table-wrap scroll" id="opportunities"></div></section>
<section class="section"><h2>Ficha do estabelecimento</h2><label>Selecionar estabelecimento <select id="entity-select"></select></label><div id="profile"></div></section>
<section class="section"><h2>Comparação</h2><div class="grid2"><div><h3>Estabelecimentos (2 a 4)</h3><select id="compare-entities" multiple></select><p><button id="compare-entity-button">Comparar empresas</button></p><div class="table-wrap" id="entity-comparison"></div></div><div><h3>Regiões (duas)</h3><select id="region-a"></select> <select id="region-b"></select><p><button id="compare-region-button">Comparar regiões</button></p><div class="table-wrap" id="region-comparison"></div></div></div></section>
<section class="section"><h2>Qualidade</h2><div class="table-wrap" id="quality"></div><h3>Métricas do piloto</h3><div id="metrics"></div></section>
<section class="section"><h2>Operação</h2><div class="grid2"><div><h3>Piloto</h3><div id="pilot-operation"></div></div><div><h3>Fila e consumo</h3><div id="resources"></div></div></div></section>
<section class="section"><h2>Protocolos de investigação</h2><details><summary>protocolos.toml</summary><pre id="protocol-config"></pre></details><details><summary>oportunidades.toml</summary><pre id="opportunity-config"></pre></details><p class="muted">Pendente para versões futuras: controle de pausa e retomada, limites configuráveis e agentes ativos. A v0 é somente leitura e estática.</p></section>
</main><script id="dashboard-data" type="application/json">@@DATA@@</script><script>
"use strict";
const D=JSON.parse(document.getElementById("dashboard-data").textContent), E=D.establishments;
const $=id=>document.getElementById(id), el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);return n;};
const fmtPct=n=>`${(Number(n||0)*100).toFixed(1)}%`, fmtBytes=n=>{n=Number(n||0);const units=["B","KB","MB","GB","TB"];let i=0;while(n>=1024&&i<units.length-1){n/=1024;i++;}return `${n.toFixed(i?1:0)} ${units[i]}`;};
const json=(v)=>JSON.stringify(v??[],null,2), empty=(node,msg)=>{node.textContent="";node.append(el("p",msg));};
$("env").textContent=D.env;$("snapshot").textContent=`Snapshot ${D.snapshot.snapshot} · conhecido até ${D.snapshot.known_until}`;
D.notices.forEach(msg=>{const n=el("div",msg);n.className="notice";$("notices").append(n);});
const cards=[["Estabelecimentos identificados",D.overview.identificados],["Ativos",D.overview.ativos],["Elegíveis",D.overview.elegiveis],["Investigados",D.overview.investigados],["Site confirmado",D.overview.site_confirmado],["Oportunidades",D.overview.oportunidades]];
cards.forEach(([label,value])=>{const card=el("div");card.className="card";card.append(el("strong",value),el("span",label==="Oportunidades"?"Oportunidades nas fichas":label));$("overview").append(card);});
function table(target,headers,rows){const host=typeof target==="string"?$(target):target;host.textContent="";if(!rows.length){empty(host,"Sem dados para exibir.");return;}const t=el("table"),head=el("thead"),hr=el("tr");headers.forEach(h=>hr.append(el("th",h)));head.append(hr);const body=el("tbody");rows.forEach(row=>{const tr=el("tr");row.forEach(value=>{const td=el("td");if(value instanceof Node)td.append(value);else td.textContent=String(value??"");tr.append(td);});body.append(tr);});t.append(head,body);host.append(t);}
function renderCoverage(key,target){const rows=D.coverage[key]||[];table(target,["Área","Estabelecimentos","Site confirmado","% confirmado","Investigados","% investigado"],rows.map(r=>[r.nome,r.total,r.confirmados,fmtPct(r.percentual_confirmado),r.investigados,fmtPct(r.percentual_investigado)]));}
renderCoverage("segments","segments");renderCoverage("cities","regions");
$("coverage-kind").addEventListener("change",()=>renderCoverage($("coverage-kind").value,"regions"));
function renderMap(){const svg=$("map"),features=D.map.features||[];svg.textContent="";if(!features.length){$("map-status").textContent="Geometria local indisponível; as tabelas de cobertura continuam disponíveis.";return;}
let minX=Infinity,maxX=-Infinity,minY=Infinity,maxY=-Infinity;const visit=(g)=>{if(!g)return;const scan=a=>{if(Array.isArray(a)&&typeof a[0]==="number"){minX=Math.min(minX,a[0]);maxX=Math.max(maxX,a[0]);minY=Math.min(minY,a[1]);maxY=Math.max(maxY,a[1]);}else if(Array.isArray(a))a.forEach(scan);};scan(g.coordinates);};features.forEach(f=>visit(f.geometry));
const cos=Math.cos(((minY+maxY)/2)*Math.PI/180)||1,w=900,h=560,pad=22,s=Math.min((w-2*pad)/(((maxX-minX)*cos)||1),(h-2*pad)/((maxY-minY)||1)),ox=(w-(maxX-minX)*cos*s)/2,oy=(h-(maxY-minY)*s)/2;
const project=pt=>[ox+(pt[0]-minX)*cos*s,h-(oy+(pt[1]-minY)*s)], ring=r=>r.map((p,i)=>{const q=project(p);return `${i?"L":"M"}${q[0].toFixed(2)},${q[1].toFixed(2)}`;}).join(" ")+" Z";
const pathFor=g=>{const polys=g.type==="Polygon"?[g.coordinates]:g.type==="MultiPolygon"?g.coordinates:[];return polys.flatMap(poly=>poly.map(ring)).join(" ");};
const colors=["#edf3f5","#d6ece7","#a8d6ca","#6ab5a5","#338a7d","#08635c"];
features.forEach(f=>{const p=document.createElementNS("http://www.w3.org/2000/svg","path"),props=f.properties||{},ratio=Math.max(0,Math.min(1,Number(props.cobertura||0)));p.setAttribute("d",pathFor(f.geometry));p.setAttribute("fill",colors[Math.min(5,Math.floor(ratio*6))]);const title=document.createElementNS("http://www.w3.org/2000/svg","title");title.textContent=`Setor ${props.cd_setor} · ${props.total} estabelecimentos · ${fmtPct(ratio)} com site confirmado`;p.append(title);p.addEventListener("click",()=>{const match=E.find(x=>x.setor===String(props.cd_setor));if(match){$("entity-select").value=match.id;renderProfile(match);}});svg.append(p);});
$("map-status").textContent=`${features.length} setores · fonte ${D.map.source_sha256||"não identificada"} · preenchimento por proporção de sites confirmados.`;}
renderMap();
const allOpp=E.flatMap(e=>e.oportunidades.map(o=>({...o,entity:e}))), filters=[["filter-segment",[...new Set(allOpp.map(o=>o.entity.segmento))]], ["filter-category",[...new Set(allOpp.map(o=>o.categoria))]], ["filter-confidence",[...new Set(allOpp.map(o=>o.confianca))]]];
filters.forEach(([id,values])=>values.sort().forEach(v=>{const option=el("option",v);option.value=v;$(id).append(option);}));
function renderOpportunities(){const seg=$("filter-segment").value,cat=$("filter-category").value,conf=$("filter-confidence").value,min=Number($("filter-priority").value);const rows=allOpp.filter(o=>(!seg||o.entity.segmento===seg)&&(!cat||o.categoria===cat)&&(!conf||o.confianca===conf)&&Number(o.prioridade_investigacao||0)>=min).map(o=>{const b=el("button",o.entity.nome);b.className="link-button";b.addEventListener("click",()=>{ $("entity-select").value=o.entity.id;renderProfile(o.entity);});return [b,o.entity.segmento,o.oportunidade_id,o.categoria,o.descricao,o.beneficio_potencial,o.complexidade,o.confianca,o.prioridade_investigacao,o.requer_validacao_humana,json(o.solucoes_existentes),json(o.evidencias)];});table("opportunities",["Estabelecimento","Segmento","Regra","Categoria","Descrição","Benefício potencial","Complexidade","Confiança","Prioridade","Validação humana","Soluções existentes","IDs de evidência"],rows);}
filters.forEach(([id])=>$(id).addEventListener("change",renderOpportunities));$("filter-priority").addEventListener("change",renderOpportunities);renderOpportunities();
function factValue(e,key){return e.facts[key]?.valor??"";}function listFact(e,key){const f=e.facts[key];return f?`${f.estado}: ${json(f.valor)}`:"não localizado";}
function renderProfile(e){const host=$("profile");host.textContent="";const top=el("div");top.className="cards";[["Nome",e.nome],["CNPJ",e.id],["Razão social",e.razao_social],["Segmento",e.segmento],["Endereço",[e.endereco.logradouro,e.endereco.numero,e.endereco.bairro,e.endereco.cep].filter(Boolean).join(", ")],["Região",`${e.regiao} · ${e.nivel_geo||"sem nível de casamento"}`],["Geolocalização",e.facts.geo?json(e.facts.geo.valor):"não localizada"]].forEach(([k,v])=>{const box=el("div");box.className="card";box.append(el("small",k),el("div",v||"não localizado"));top.append(box);});host.append(top);
const dim=el("div");table(dim,["Dimensão do site","Estado §9","Valor"],SITE_ATTRS.map(k=>[k,e.facts[k]?e.facts[k].estado:"não localizado",json(e.facts[k]?.valor)]));host.append(dim);
const tech=el("div");table(tech,["Tecnologia","Estado","Evidência"],((e.tecnologias.valor||{}).tecnologias||[]).map(t=>[t.nome||t.id,t.estado,json(t.evidencia)]));host.append(tech);
const opp=el("div");table(opp,["Oportunidade","Categoria","Descrição","Benefício potencial","Complexidade","Confiança","Prioridade","Validação humana","Soluções existentes","Evidências"],e.oportunidades.map(o=>[o.oportunidade_id,o.categoria,o.descricao,o.beneficio_potencial,o.complexidade,o.confianca,o.prioridade_investigacao,o.requer_validacao_humana,json(o.solucoes_existentes),json(o.evidencias)]));host.append(opp);
if(e.piloto){const pilot=el("div");pilot.append(el("h3","Resultado no piloto"));table(pilot,["Campo","Valor"],Object.entries(e.piloto).map(([key,value])=>[key,value]));host.append(pilot);}
const evidence=el("div");evidence.append(el("h3","Evidências individuais"));if(!e.evidencias.length)empty(evidence,"Nenhuma evidência selecionada pelo estado atual.");e.evidencias.forEach(x=>{const box=el("div");box.className="evidence";box.append(el("strong",`${x.atributo} · ${x.estado} · ${x.referencia||"data ausente"}`),el("div",`URL: ${x.url||"não registrada"}`),el("div",`SHA-256: ${x.sha256||"não disponível"}`),el("p",x.fragmento||"Fragmento local indisponível."));evidence.append(box);});host.append(evidence);}
const SITE_ATTRS=["site_disponibilidade","site_titularidade","site_associacao","site_funcionalidades"];
E.forEach(e=>{const option=el("option",`${e.nome} · ${e.id}`);option.value=e.id;$("entity-select").append(option);const multi=el("option",`${e.nome} · ${e.id}`);multi.value=e.id;$("compare-entities").append(multi);});if(E.length)renderProfile(E[0]);$("entity-select").addEventListener("change",()=>{const e=E.find(x=>x.id===$("entity-select").value);if(e)renderProfile(e);});
function renderComparison(){const selected=[...$("compare-entities").selectedOptions].map(o=>E.find(e=>e.id===o.value)).filter(Boolean);if(selected.length<2||selected.length>4){empty($("entity-comparison"),"Escolha de 2 a 4 estabelecimentos.");return;}table("entity-comparison",["Indicador",...selected.map(e=>e.nome)],[["CNPJ",...selected.map(e=>e.id)],["Segmento",...selected.map(e=>e.segmento)],["Região",...selected.map(e=>e.regiao)],["Titularidade do site",...selected.map(e=>e.site_titularidade)],["Oportunidades",...selected.map(e=>e.oportunidades.length)]]);}
$("compare-entity-button").addEventListener("click",renderComparison);
const regions=D.coverage.regions||[];["region-a","region-b"].forEach(id=>regions.forEach(r=>{const o=el("option",r.nome);o.value=r.nome;$(id).append(o);}));
$("compare-region-button").addEventListener("click",()=>{const names=[$("region-a").value,$("region-b").value];if(!names[0]||!names[1]||names[0]===names[1]){empty($("region-comparison"),"Escolha duas regiões diferentes.");return;}const rows=names.map(n=>regions.find(r=>r.nome===n));table("region-comparison",["Indicador",...names],[["Estabelecimentos",...rows.map(r=>r.total)],["Sites confirmados",...rows.map(r=>r.confirmados)],["Cobertura confirmada",...rows.map(r=>fmtPct(r.percentual_confirmado))],["Investigados",...rows.map(r=>r.investigados)],["Cobertura investigada",...rows.map(r=>fmtPct(r.percentual_investigado))]]);});
const qrows=Object.entries(D.quality).flatMap(([attr,states])=>Object.entries(states).map(([state,count])=>[attr,state,count]));table("quality",["Atributo","Estado §9","Contagem"],qrows);
const metrics=D.pilot.metricas;$("metrics").textContent=metrics?json(metrics):"Métricas ainda não disponíveis em metricas.json na pasta do piloto.";
const pilotSummary=D.pilot.resumo;$("pilot-operation").textContent=pilotSummary?json({linhas:D.pilot.resultado_count,resumo:pilotSummary}):"Resumo do piloto ainda não disponível.";
const ops=D.operations, resourceRows=[];(ops.queue.available?Object.entries(ops.queue.states).map(([s,n])=>["Fila",s,n]):[["Fila","indisponível nesta versão do schema",""]]).forEach(r=>resourceRows.push(r));
(ops.fetch.available?ops.fetch.sources.map(s=>["Requisições · "+s.id,`${s.requests} chamadas · ${fmtBytes(s.bytes)} · bloqueios ${s.blocked}`,s.suspended||""]):[["Requisições por fonte","fetch.sqlite3 indisponível",""]]).forEach(r=>resourceRows.push(r));
ops.fetch.site_domains.forEach(s=>resourceRows.push(["Sites verificados · "+s.domain,`${s.requests} requisições · ${s.pages} páginas`,""]));resourceRows.push(["HOT · objetos/pacotes/cache",fmtBytes(ops.hot.bytes),ops.hot.root]);table("resources",["Recurso","Uso/estado","Detalhe"],resourceRows);
$("protocol-config").textContent=json(D.protocols);$("opportunity-config").textContent=json(D.opportunity_config);
</script></body></html>'''


def render(data):
    return HTML.replace("@@DATA@@", _safe_json(data))


def main(argv=None, *, connection=None, output_path=DEFAULT_OUTPUT, fetch_db=DEFAULT_FETCH_DB,
         pilot_default=DEFAULT_PILOT, storage_root=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", choices=("lab", "dev"), required=True)
    parser.add_argument("--piloto", type=Path, default=pilot_default)
    args = parser.parse_args(argv)
    own_connection = connection is None
    if own_connection:
        from ics.importers.cnpj import app_connection
        from psycopg.rows import dict_row
        connection = app_connection(args.env)
        connection.row_factory = dict_row
    root = Path(storage_root or rf"C:\ics\evidence\{args.env}")
    os.environ["ICS_STORAGE_ROOT"] = str(root)
    try:
        with connection.transaction():
            connection.execute("SET TRANSACTION READ ONLY")
            data = collect_data(connection, args.env, pilot_dir=args.piloto, fetch_db=fetch_db,
                               storage_root=root)
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render(data), encoding="utf-8")
    finally:
        if own_connection:
            connection.close()
    print(f"Painel offline gerado: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
