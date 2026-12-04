"""Motor determinístico que transforma lacunas observadas em hipóteses verificáveis.

Entrada: linhas já filtradas de ``estado_em`` com ``observation_id``, ``atributo``,
``valor`` e ``estado``. Para usar uma ausência, ``site_funcionalidades.valor``
precisa declarar ``cobertura_ampliada`` e o estado da funcionalidade precisa ser
``nao_detectada``. Não consulta dados nem persiste.
"""

from __future__ import annotations

import tomllib
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RULES = ROOT / "config" / "oportunidades.toml"
DEFAULT_PROTOCOLS = ROOT / "config" / "protocolos.toml"
_ELIGIBLE_SITE_STATES = {"confirmado", "provavel"}
_OBSERVED_STATES = {"confirmado", "provavel", "nao_verificado", "nao_localizado",
                    "conflitante", "desatualizado", "nao_aplicavel"}


def _read_toml(path):
    try:
        with Path(path).open("rb") as source:
            return tomllib.load(source)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ValueError(f"Configuração ausente ou inválida: {path}") from error


def carregar_regras(path=DEFAULT_RULES, protocols_path=DEFAULT_PROTOCOLS):
    config = _read_toml(path)
    protocol_config = _read_toml(protocols_path)
    protocols = dict(protocol_config.get("segmentos", {}))
    if isinstance(protocol_config.get("generico"), dict):
        protocols["generico"] = protocol_config["generico"]
    rules = config.get("regras")
    weights = config.get("pesos", {})
    if not isinstance(rules, list) or not rules:
        raise ValueError("oportunidades.toml precisa declarar [[regras]]")
    if not isinstance(weights.get("relevancia"), dict) or not isinstance(weights.get("confianca"), dict):
        raise ValueError("pesos de relevância e confiança são obrigatórios")
    ids = set()
    required = {"id", "segmentos", "condicao", "categoria", "descricao", "beneficio_potencial",
                "complexidade", "solucoes_existentes", "requer_validacao_humana", "status"}
    for rule in rules:
        if not required <= rule.keys() or rule["id"] in ids:
            raise ValueError("regra incompleta ou id duplicado")
        ids.add(rule["id"])
        if rule["status"] not in {"observavel", "nao_observavel_ainda"}:
            raise ValueError(f"status inválido na regra {rule['id']}")
        if rule["complexidade"] not in {"baixa", "media", "alta"}:
            raise ValueError(f"complexidade inválida na regra {rule['id']}")
        if not isinstance(rule["requer_validacao_humana"], bool):
            raise ValueError(f"validação humana deve ser bool em {rule['id']}")
        if rule.get("confianca") is not None and rule["confianca"] not in weights["confianca"]:
            raise ValueError(f"confiança inválida na regra {rule['id']}")
        if rule["status"] == "observavel":
            condition = rule["condicao"]
            if (not isinstance(condition, dict)
                    or not isinstance(condition.get("site_disponibilidade"), list)
                    or not isinstance(condition.get("site_titularidade"), list)
                    or condition.get("paginas_prioritarias_lidas") is not True
                    or not isinstance(condition.get("funcionalidades_ausentes"), list)
                    or not condition["funcionalidades_ausentes"]
                    or not isinstance(condition.get("tecnologias_presentes", []), list)
                    or condition.get("site_esquema") not in (None, "http", "https")):
                raise ValueError(f"condição incompleta em {rule['id']}")
            for segment in rule["segmentos"]:
                feature_ids = {item["id"] for item in protocols.get(segment, {}).get("funcionalidades", [])}
                if not set(condition["funcionalidades_ausentes"]) <= feature_ids:
                    raise ValueError(f"funcionalidade não existe no protocolo de {segment}: {rule['id']}")
    return config


def _rule_applies(rule, segment, protocols):
    return segment in rule["segmentos"] or (
        bool(segment) and segment not in protocols and "generico" in rule["segmentos"]
    )


def _canonical_features(features, aliases):
    if not isinstance(features, list):
        return set()
    return {aliases.get(feature, feature) for feature in features if isinstance(feature, str)}


def _pages_read(value):
    return isinstance(value, dict) and value.get("cobertura") == "cobertura_ampliada"


def _scalar(value):
    return value if isinstance(value, str) else None


def _normalise_rows(observations):
    if not isinstance(observations, list):
        raise TypeError("observacoes deve ser a lista de linhas filtradas de estado_em")
    rows = []
    for row in observations:
        if (not isinstance(row, dict) or not isinstance(row.get("atributo"), str)
                or row.get("estado") not in _OBSERVED_STATES or "valor" not in row):
            raise ValueError("cada observação precisa ter atributo, estado conhecido e valor")
        row = dict(row)
        row["id"] = row.get("observation_id", row.get("id"))
        rows.append(row)
    return rows


def _urls(value):
    if isinstance(value, str):
        return {value} if value.startswith(("https://", "http://")) else set()
    if isinstance(value, list):
        return set().union(*(_urls(item) for item in value)) if value else set()
    if isinstance(value, dict):
        result = set()
        url = value.get("url_candidata")
        if isinstance(url, str) and url.startswith(("https://", "http://")):
            result.add(url)
        return result
    return set()


def _candidate_url(row):
    value = row["valor"]
    if isinstance(value, dict) and isinstance(value.get("url_candidata"), str):
        return value["url_candidata"]
    return None


def _candidate_groups(rows):
    candidate_rows = [row for row in rows if row["atributo"] == "site_candidato"]
    candidates = set().union(*(_urls(row["valor"]) for row in candidate_rows)) if candidate_rows else set()
    for row in rows:
        if row["atributo"].startswith("site_") and row["atributo"] != "site_candidato":
            url = _candidate_url(row)
            if url:
                candidates.add(url)
    groups = defaultdict(list)
    for row in rows:
        if row["atributo"].startswith("site_") and row["atributo"] != "site_candidato":
            url = _candidate_url(row)
            if url:
                groups[url].append(row)
    return candidates, groups


def _value(row):
    return row.get("valor") if isinstance(row.get("valor"), dict) else {}


def _feature_states(value):
    states = value.get("estados_funcionalidade", {})
    return states if isinstance(states, dict) else {}


def _technologies(rows):
    found = defaultdict(list)
    for row in rows:
        if row["atributo"] != "site_tecnologias":
            continue
        for detection in _value(row).get("tecnologias", []):
            if isinstance(detection, dict) and detection.get("estado") in _ELIGIBLE_SITE_STATES:
                found[detection.get("id")].append((row, detection))
    return found


def _verified_candidate(rows, condition, aliases):
    by_attribute = defaultdict(list)
    for row in rows:
        by_attribute[row["atributo"]].append(row)
    availability = [row for row in by_attribute["site_disponibilidade"]
                    if row["estado"] in condition["site_disponibilidade"]
                    and 200 <= (_value(row).get("http_status") or 0) < 400]
    ownership = [row for row in by_attribute["site_titularidade"]
                 if row["estado"] in condition["site_titularidade"]]
    required_features = set(condition["funcionalidades_ausentes"])
    full_reads = [row for row in by_attribute["site_funcionalidades"]
                  if _pages_read(_value(row).get("paginas_prioritarias_lidas")) is condition["paginas_prioritarias_lidas"]
                  and (not condition.get("site_esquema") or
                       urlsplit(_value(row).get("url_resposta", "")).scheme == condition["site_esquema"])
                  and required_features <= _canonical_features(
                      _value(row).get("funcionalidades_procuradas", []), aliases)
                  and required_features <= _canonical_features(
                      [feature for feature, state in _feature_states(_value(row)).items()
                       if state == "nao_detectada"], aliases)]
    if not availability or not ownership or not full_reads:
        return None
    return by_attribute, availability, ownership, full_reads


def _features(rows, aliases):
    present = set()
    for row in rows:
        value = _value(row)
        features = value.get("funcionalidades", [])
        if isinstance(features, list):
            present.update(_canonical_features(features, aliases))
        present.update(_canonical_features([feature for feature, state in _feature_states(value).items()
                                            if state == "detectada"], aliases))
    return present


def _confidence(evidence_rows, full_reads, config, *, technology_states=()):
    formula = config["formula_confianca"]
    # A lacuna vista uma única vez tem confiança baixa, mesmo com os outros sinais confirmados.
    evidence_states = ["confirmado" if row["atributo"] == "site_funcionalidades"
                       and _pages_read(_value(row).get("paginas_prioritarias_lidas")) else row["estado"]
                       for row in evidence_rows if row["atributo"] != "site_tecnologias"]
    evidence_states.extend(technology_states)
    one_read = any(len({row.get("coleta_id") or row.get("evidence_ref") or row["id"]
                        for row in candidate_reads}) <= 1 for candidate_reads in full_reads.values())
    if one_read:
        return formula["ausencia_uma_coleta"]
    if any(state == "provavel" for state in evidence_states):
        return formula["alguma_provavel"]
    if evidence_states and all(state == "confirmado" for state in evidence_states):
        return formula["todas_confirmadas"]
    return None


def _refs(rows):
    return sorted({row["id"] for row in rows if row.get("id") is not None}, key=str)


def avaliar_oportunidades(observacoes, *, entity_id=None, rules_path=DEFAULT_RULES,
                          protocols_path=DEFAULT_PROTOCOLS):
    """Avalia uma entidade sem abrir banco; entradas são estados já selecionados por ``estado_em``."""
    rows = _normalise_rows(observacoes)
    config = carregar_regras(rules_path, protocols_path)
    candidates, groups = _candidate_groups(rows)
    email_domain_hints = [row for row in rows if row["atributo"] == "dominio_email"
                          and row["estado"] != "nao_aplicavel"
                          and row["valor"] != "compartilhado"]
    aliases = config.get("mapa_funcionalidades", {})
    segments = [row for row in rows if row["atributo"] == "segmento"]
    segment_row = segments[-1] if segments else None
    segment = _scalar(segment_row["valor"]) if segment_row else None
    rules = config["regras"]
    protocol_config = _read_toml(protocols_path)
    protocol_segments = protocol_config.get("segmentos", {})
    unobservable = [{"regra_id": rule["id"], "estado": "nao_observavel_ainda"}
                   for rule in rules if rule["status"] == "nao_observavel_ainda"
                   and _rule_applies(rule, segment, protocol_segments)]
    if not candidates:
        return {"entity_id": entity_id, "estado": "nao_verificado" if email_domain_hints else "nao_localizado",
                "prioridade_investigacao": "manual", "oportunidades": [], "nao_observaveis": unobservable}

    relevance = [row for row in rows if row["atributo"] in {"relevancia", "relevancia_comercial"}]
    relevance_row = relevance[-1] if relevance else None
    relevance_value = _scalar(relevance_row["valor"]) if relevance_row else None
    relevance_weights = config["pesos"]["relevancia"]
    if (not segment or not relevance_row or relevance_row["estado"] not in _ELIGIBLE_SITE_STATES
            or relevance_value not in relevance_weights or relevance_value == "nao_aplicavel"):
        return {"entity_id": entity_id, "estado": "nao_verificado", "oportunidades": [],
                "nao_observaveis": unobservable}

    # Every known candidate must be checked before absence across the establishment can be asserted.
    opportunities = []
    if segment in protocol_segments:
        applicable_rules = [rule for rule in rules
                            if rule["status"] == "observavel" and _rule_applies(rule, segment, protocol_segments)]
        if any(any(_verified_candidate(groups.get(url, []), rule["condicao"], aliases) is None
                   for url in candidates) for rule in applicable_rules):
            return {"entity_id": entity_id, "estado": "nao_verificado", "oportunidades": [],
                    "nao_observaveis": unobservable}
    for rule in rules:
        if rule["status"] != "observavel" or not _rule_applies(rule, segment, protocol_segments):
            continue
        condition = rule["condicao"]
        checked = {url: _verified_candidate(groups.get(url, []), condition, aliases) for url in candidates}
        if any(checked[url] is None for url in candidates):
            continue
        if any(_features(checked[url][0]["site_funcionalidades"], aliases)
               .intersection(condition["funcionalidades_ausentes"]) for url in candidates):
            continue
        required_technologies = condition.get("tecnologias_presentes", [])
        tech_rows, tech_detections = [], []
        for technology in required_technologies:
            matches = [(row, detection) for url in candidates for row, detection in _technologies(groups[url]).get(technology, [])]
            if not matches:
                break
            tech_rows.extend(row for row, _ in matches)
            tech_detections.extend(detection for _, detection in matches)
        else:
            if not required_technologies or tech_rows:
                site_evidence = []
                full_reads = {}
                for url in candidates:
                    by_attribute, availability, ownership, reads = checked[url]
                    site_evidence.extend(availability + ownership + reads)
                    full_reads[url] = reads
                confidence_rows = [*site_evidence, *tech_rows]
                if any(row.get("id") is None for row in confidence_rows):
                    continue
                confidence = _confidence(confidence_rows, full_reads, config,
                                         technology_states=[item["estado"] for item in tech_detections])
                confidence = rule.get("confianca", confidence)
                if confidence is None:
                    continue
                evidence = _refs(confidence_rows)
                if not evidence:
                    continue
                priority = (relevance_weights[relevance_value]
                            * config["pesos"]["confianca"][confidence])
                opportunities.append({
                    "entity_id": entity_id,
                    "oportunidade_id": rule["id"],
                    "categoria": rule["categoria"],
                    "descricao": rule["descricao"],
                    "evidencias": evidence,
                    "beneficio_potencial": rule["beneficio_potencial"],
                    "complexidade": rule["complexidade"],
                    "confianca": confidence,
                    "prioridade_investigacao": priority,
                    "requer_validacao_humana": rule["requer_validacao_humana"],
                    "solucoes_existentes": list(rule["solucoes_existentes"]),
                })
    opportunities.sort(key=lambda item: (-item["prioridade_investigacao"], item["oportunidade_id"]))
    return {"entity_id": entity_id, "estado": "avaliado", "oportunidades": opportunities,
            "nao_observaveis": unobservable}
