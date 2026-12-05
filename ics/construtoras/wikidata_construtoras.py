"""Descoberta de sites candidatos de construtoras e incorporadoras brasileiras no Wikidata (K-13).

Limitação: o Wikidata cobre sobretudo empresas grandes; ausência de um CNPJ ou domínio
nesta fonte não significa inexistência de site nem ausência de operação.
Todo resultado desta fonte é apenas ``site_candidato`` (nunca titularidade confirmada).

Reaproveita utilitários de ``ics.wikidata_sites`` sem modificá-lo e não escreve em banco.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

from ics.wikidata_sites import (
    ENDPOINT,
    ROOT,
    SOURCE,
    WikidataError,
    _binding,
    _qid,
    _request_url,
    normalize_cnpj,
    normalize_cnpj_root,
    normalize_site,
)

QUERY_FILE = ROOT / "scripts" / "piloto" / "wikidata" / "construtoras.rq"
LIMITACAO = "Wikidata cobre sobretudo empresas grandes; ausência não significa nada."

_CNPJ_ROOT = re.compile(r"^[A-Z0-9]{8}$")

# Domínios de redes sociais e agregadores descartados como site próprio candidato.
IGNORED_SITE_DOMAINS: frozenset[str] = frozenset({
    "instagram.com",
    "facebook.com",
    "fb.com",
    "linkedin.com",
    "twitter.com",
    "x.com",
    "youtube.com",
    "youtu.be",
    "tiktok.com",
    "pinterest.com",
    "threads.net",
    "wa.me",
    "whatsapp.com",
    "linktr.ee",
    "linktree.com",
    "bio.link",
    "beacons.ai",
    "bit.ly",
    "tinyurl.com",
})


def is_ignored_site_domain(domain: str | None) -> bool:
    """Retorna True se o domínio registrável for rede social ou agregador."""
    if not domain:
        return True
    return domain.casefold() in IGNORED_SITE_DOMAINS


def parse_cnpj_field(value: str | None) -> tuple[str | None, str | None, bool]:
    """Analisa o campo CNPJ do Wikidata.

    Retorna ``(cnpj_completo, cnpj_raiz, apenas_raiz)``:
    - CNPJ completo (14 caracteres com DVs válidos): ``(cnpj14, cnpj14[:8], False)``
    - Apenas raiz (8 caracteres alfanuméricos): ``(None, raiz8, True)``
    - Ausente ou inválido: ``(None, None, False)``
    """
    if not value:
        return None, None, False
    full = normalize_cnpj(value)
    if full:
        return full, full[:8], False
    cleaned = re.sub(r"[^A-Z0-9]", "", value.upper())
    if _CNPJ_ROOT.fullmatch(cleaned):
        return None, cleaned, True
    return None, None, False


def parse_results(response: bytes | str | dict, *, suffixes=None) -> list[dict]:
    """Converte resposta JSON do WDQS em candidatos de site de construtoras."""
    if isinstance(response, bytes):
        response = response.decode("utf-8")
    payload = json.loads(response) if isinstance(response, str) else response
    try:
        bindings = payload["results"]["bindings"]
    except (KeyError, TypeError) as error:
        raise WikidataError("Resposta SPARQL sem results.bindings") from error

    records: dict[tuple, dict] = {}
    for row in bindings:
        qid = _qid(_binding(row, "item"))
        if not qid:
            continue
        classe_qid = _qid(_binding(row, "classe"))
        instance_qid = _qid(_binding(row, "instanceOf"))
        if classe_qid == "Q5" or instance_qid == "Q5":
            continue

        normalized_site = normalize_site(_binding(row, "site"), suffixes)
        if not normalized_site:
            continue
        site, domain = normalized_site
        if is_ignored_site_domain(domain):
            continue

        raw_cnpj = _binding(row, "cnpj")
        cnpj_full, cnpj_root, apenas_raiz = parse_cnpj_field(raw_cnpj)
        sede_qid = _qid(_binding(row, "sede"))
        record = {
            "qid": qid,
            "nome": _binding(row, "itemLabel") or "",
            "site": site,
            "dominio": domain,
            "cnpj": cnpj_full,
            "cnpj_raiz": cnpj_root,
            "cnpj_apenas_raiz": apenas_raiz,
            "cnpj_raw": raw_cnpj,
            "classe_qid": classe_qid,
            "classe_label": _binding(row, "classeLabel") or "",
            "sede_qid": sede_qid,
            "sede_label": _binding(row, "sedeLabel") or "",
            "tipo_evidencia": "site_candidato",
            "titularidade_confirmada": False,
        }
        key = (qid, site, cnpj_full, cnpj_root, classe_qid, sede_qid)
        records[key] = record
    return list(records.values())


def match_by_cnpj(records: list[dict], establishments: list[dict]) -> list[dict]:
    """Associa candidatos apenas por CNPJ (completo ou raiz).

    Registros sem CNPJ **nunca** são associados por nome automaticamente.
    """
    by_cnpj: dict[str, list[dict]] = defaultdict(list)
    by_root: dict[str, list[dict]] = defaultdict(list)
    for entity in establishments:
        cnpj = normalize_cnpj(entity.get("cnpj"))
        if cnpj:
            by_cnpj[cnpj].append(entity)
        root = normalize_cnpj_root(entity.get("cnpj"))
        if root:
            by_root[root].append(entity)

    matches: list[dict] = []
    for record in records:
        if not record.get("site"):
            continue
        if record.get("cnpj"):
            exact = by_cnpj.get(record["cnpj"], [])
            if exact:
                for entity in exact:
                    matches.append({
                        **record,
                        "entity_id": entity["entity_id"],
                        "match_level": "cnpj",
                    })
                continue
        if record.get("cnpj_raiz"):
            for entity in by_root.get(record["cnpj_raiz"], []):
                matches.append({
                    **record,
                    "entity_id": entity["entity_id"],
                    "match_level": "cnpj_raiz",
                })
    return matches


def fetch_construtoras(fetcher, *, query_path: Path | None = None, suffixes=None) -> tuple[list[dict], str, int]:
    """Executa a consulta SPARQL via ``fetcher`` respeitando cache, limites e UA da fonte ``wikidata``."""
    path = query_path or QUERY_FILE
    query = path.read_text(encoding="utf-8")
    response = fetcher.fetch(SOURCE, _request_url(query))
    if response.status != 200:
        raise WikidataError(f"WDQS respondeu HTTP {response.status}; consulta interrompida")
    records = parse_results(response.body_bytes, suffixes=suffixes)
    for record in records:
        record["evidence_sha256"] = response.sha256
        record["evidence_bytes"] = len(response.body_bytes)
    return records, response.sha256, len(response.body_bytes)


def summarize(records: list[dict]) -> dict:
    """Resumo agregado sem escrita em banco."""
    qids = {r["qid"] for r in records}
    return {
        "fonte": SOURCE,
        "endpoint": ENDPOINT,
        "itens": len(qids),
        "registros": len(records),
        "com_cnpj_completo": sum(bool(r["cnpj"]) for r in records),
        "com_cnpj_apenas_raiz": sum(bool(r["cnpj_apenas_raiz"]) for r in records),
        "sem_cnpj": sum(not r["cnpj"] and not r["cnpj_raiz"] for r in records),
        "limitacao": LIMITACAO,
    }
