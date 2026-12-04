"""Classificação determinística do recorte comercial de São Carlos."""

import argparse
import hashlib
import json
import random
import re
import time
import tomllib
from collections import Counter, defaultdict
from datetime import date
from itertools import batched
from pathlib import Path
from unicodedata import combining, normalize

from psycopg.rows import tuple_row
from psycopg.types.json import Jsonb


DEFAULT_RULES = Path(__file__).resolve().parents[1] / "config" / "segmentos.toml"
SOURCE = "classificador_v1"
EXTRACTOR = "classify-v1"
ATTRIBUTES = ("segmento", "relevancia_comercial", "tipo_operacao")


def load_rules(path=DEFAULT_RULES):
    """Valida a configuração e identifica a versão pelos bytes do TOML."""
    content = Path(path).read_bytes()
    rules = tomllib.loads(content.decode("utf-8"))
    version = rules.get("versao")
    segments = rules.get("segmentos")
    cnaes = rules.get("cnae")
    if not isinstance(version, str) or not version.strip():
        raise ValueError("versao deve ser texto não vazio")
    if not isinstance(segments, dict) or "outros" not in segments:
        raise ValueError("segmentos deve conter outros")
    for name, segment in segments.items():
        if (not isinstance(segment, dict)
                or segment.get("relevancia") not in ("alta", "media", "baixa", "nao_aplicavel")
                or segment.get("operacao") not in ("presencial", "digital", "indefinida")):
            raise ValueError(f"Definição inválida do segmento {name}")
    if not isinstance(cnaes, dict):
        raise ValueError("cnae deve ser uma tabela")
    for code, entry in cnaes.items():
        if (not re.fullmatch(r"[0-9]{7}", code) or not isinstance(entry, dict)
                or not isinstance(entry.get("segmento"), str) or entry["segmento"] not in segments):
            raise ValueError(f"Definição inválida de CNAE {code}")
        names = entry.get("por_nome", {})
        if not isinstance(names, dict) or any(
            name not in segments or not isinstance(terms, list)
            or any(not isinstance(term, str) or not term.strip() for term in terms)
            for name, terms in names.items()
        ):
            raise ValueError(f"por_nome inválido para CNAE {code}")
        ties = entry.get("desempate", [])
        if not isinstance(ties, list) or any(
            not isinstance(name, str) or name not in segments for name in ties
        ):
            raise ValueError(f"desempate inválido para CNAE {code}")
    divisions = rules.get("divisao", {})
    if not isinstance(divisions, dict) or any(
            not re.fullmatch(r"[0-9]{2}", code) or name not in segments for code, name in divisions.items()):
        raise ValueError("divisao inválida")
    digest = hashlib.sha256(content).hexdigest()
    return {**rules, "sha256": digest, "regra": f"{version}-{digest[:12]}"}


def simplified(text):
    return "".join(char for char in normalize("NFKD", text or "") if not combining(char)).upper()


def choose_segment(record, rules, cnae):
    entry = rules["cnae"].get(cnae)
    if entry is None:
        division = rules.get("divisao", {}).get((cnae or "")[:2])
        if division:
            return division, "divisao_cnae"
        return "outros", "cnae_nao_mapeado" if cnae else "cnae_ausente"
    name = simplified(record.get("nome_fantasia"))
    for segment, terms in entry.get("por_nome", {}).items():
        if any(simplified(term) in name for term in terms):
            return segment, "por_nome"
    allowed = entry.get("desempate", [])
    if allowed:
        for secondary in sorted(code for code in record.get("cnaes_secundarios") or [] if code):
            candidate = rules["cnae"].get(secondary, {}).get("segmento")
            if candidate in allowed:
                return candidate, "desempate_cnae_secundario"
    return entry["segmento"], "cnae_principal"


def prioridade_fila(relevancia: str) -> int | None:
    """Traduz a relevância em prioridade, nunca em filtro de investigação.

    None indica que nao_aplicavel fica fora da fila.
    """
    try:
        return {"alta": 1, "media": 2, "baixa": 3, "nao_aplicavel": None}[relevancia]
    except KeyError:
        raise ValueError(f"Relevância desconhecida: {relevancia!r}") from None


def relevance(segment, active, nature, excluded_natures, has_street, residential_mei):
    if not active:
        return "nao_aplicavel", "situacao_nao_ativa"
    if any(nature.startswith(item[:-1]) if item.endswith("*") else nature == item
           for item in excluded_natures):
        return "nao_aplicavel", "natureza_nao_aplicavel"
    if segment["relevancia"] == "nao_aplicavel":
        return "nao_aplicavel", "segmento_nao_aplicavel"
    if not has_street:
        return "baixa", "sem_logradouro"
    if residential_mei and segment["relevancia"] != "baixa":
        return {"alta": "media", "media": "baixa"}[segment["relevancia"]], "mei_residencial"
    return segment["relevancia"], "relevancia_do_segmento"


def operation(segment, active, cnae, settings, has_street, residential_mei):
    if not active:
        return "nao_verificado", "situacao_nao_ativa"
    if not cnae:
        return "nao_verificado", "cnae_ausente"
    if cnae in settings.get("cnaes_digitais", []):
        return "digital_provavel", "cnae_digital"
    if segment["operacao"] == "digital":
        return "digital_provavel", "segmento_digital"
    if not has_street:
        return "sem_operacao_verificavel", "sem_logradouro"
    if cnae in settings.get("cnaes_sem_ponto", []):
        return "sem_operacao_verificavel", "cnae_sem_ponto"
    if residential_mei:
        return "sem_operacao_verificavel", "mei_residencial"
    if segment["operacao"] == "presencial":
        return "fisico_provavel", "segmento_presencial"
    return "nao_verificado", "operacao_indefinida"


def classify(registro, regras):
    """Aplica as regras a um estabelecimento, sem alterar os argumentos."""
    cnae = registro.get("cnae_principal")
    name, segment_reason = choose_segment(registro, regras, cnae)
    segment = regras["segmentos"][name]
    active = registro.get("situacao_cadastral") == "02"
    address = registro.get("endereco") or {}
    has_street = bool((address.get("logradouro") or "").strip())
    settings = regras.get("tipo_operacao", {})
    complement = simplified(address.get("complemento"))
    residential_mei = registro.get("opcao_mei") is True and any(
        re.search(rf"(?<!\w){re.escape(simplified(term))}(?!\w)", complement)
        for term in settings.get("termos_residenciais", [])
    )
    commercial, relevance_reason = relevance(
        segment, active, registro.get("natureza_juridica") or "",
        regras.get("natureza", {}).get("nao_aplicavel", []), has_street, residential_mei,
    )
    kind, operation_reason = operation(segment, active, cnae, settings, has_street, residential_mei)
    return {
        "segmento": name, "relevancia_comercial": commercial, "tipo_operacao": kind,
        "motivos": dict(zip(ATTRIBUTES, (segment_reason, relevance_reason, operation_reason))),
    }


READ_ESTABLISHMENTS = """
    WITH facts AS MATERIALIZED (
        SELECT entity_id, jsonb_object_agg(atributo, valor) AS facts
        FROM public.estado_em(%s, clock_timestamp())
        WHERE atributo IN ('cnae_principal', 'cnaes_secundarios', 'situacao_cadastral',
                           'natureza_juridica', 'endereco', 'nome_fantasia', 'opcao_mei',
                           'rel_pessoa_juridica')
          AND valor IS NOT NULL
        GROUP BY entity_id
    )
    SELECT entity.id, entity.chave_natural,
           establishment.facts || jsonb_build_object(
               'natureza_juridica', COALESCE(establishment.facts->'natureza_juridica', person.facts->'natureza_juridica'),
               'opcao_mei', COALESCE(establishment.facts->'opcao_mei', person.facts->'opcao_mei')
           )
    FROM facts establishment
    JOIN public.entity entity ON entity.id = establishment.entity_id
    LEFT JOIN facts person ON person.entity_id =
        (establishment.facts->'rel_pessoa_juridica'->>'entity_id')::bigint
    WHERE entity.tipo = 'estabelecimento_cadastral' AND establishment.facts->'endereco'->>'municipio' = '7079'
    ORDER BY entity.id
"""


def run(conn, regras, data=None):
    """Classifica o recorte, grava lotes e publica o resultado completo."""
    started = time.perf_counter()
    counts = Counter()
    samples = defaultdict(list)
    with conn.cursor(row_factory=tuple_row) as cursor:
        with conn.transaction():
            if data is None:
                data, = cursor.execute("SELECT current_date").fetchone()
            elif isinstance(data, str):
                data = date.fromisoformat(data)
            run_id, = cursor.execute(
                """INSERT INTO public.ingestion_run
                   (fonte, url, metodo, sha256_origem, versao_codigo, versao_schema)
                   VALUES (%s, 'config/segmentos.toml', 'classificacao', %s, %s, '1') RETURNING id""",
                (SOURCE, regras["sha256"], EXTRACTOR),
            ).fetchone()
        try:
            with conn.transaction():
                rows = cursor.execute(READ_ESTABLISHMENTS, (data,)).fetchall()
            for batch in batched(rows, 250):
                facts = []
                for entity, cnpj, record in batch:
                    result = classify(record, regras)
                    counts["|".join(result[key] for key in ATTRIBUTES)] += 1
                    samples[result["segmento"]].append({
                        "cnpj": f"**.***.{cnpj[5:8]}/{cnpj[8:12]}-**",
                        "relevancia_comercial": result["relevancia_comercial"],
                        "tipo_operacao": result["tipo_operacao"],
                    })
                    facts.extend({
                        "entity_id": entity, "atributo": key, "valor": result[key],
                        "motivo": result["motivos"][key],
                        "estado": "nao_verificado" if result[key] == "nao_verificado" else "provavel",
                    } for key in ATTRIBUTES)
                with conn.transaction():
                    cursor.execute(
                        """SELECT count(registration.observation_id)
                           FROM jsonb_to_recordset(%s) AS f(
                               entity_id bigint, atributo text, valor text, motivo text, estado text
                           )
                           CROSS JOIN LATERAL public.registrar_observacao(
                               f.entity_id, f.atributo, to_jsonb(f.valor), %s, %s, %s, %s, %s,
                               p_estado => f.estado, p_evidence_sha256 => %s, p_evidence_ref => f.motivo
                           ) registration""",
                        (Jsonb(facts), SOURCE, data, run_id, regras["regra"], EXTRACTOR, regras["sha256"]),
                    )
            with conn.transaction():
                cursor.execute("SELECT public.publicar_lote(%s)", (run_id,))
        except (Exception, KeyboardInterrupt) as error:
            with conn.transaction():
                cursor.execute("UPDATE public.ingestion_run SET estado = 'falhou', erro = %s WHERE id = %s",
                               (type(error).__name__, run_id))
            raise
    rng = random.Random(109)
    return {"run_id": run_id, "regra": regras["regra"], "estabelecimentos": len(rows),
            "contagem": dict(counts),
            "amostra": {key: rng.sample(items, min(20, len(items))) for key, items in sorted(samples.items())},
            "segundos": round(time.perf_counter() - started, 3)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", choices=("dev", "lab"), required=True)
    parser.add_argument("--data", type=date.fromisoformat)
    parser.add_argument("--relatorio", type=Path)
    args = parser.parse_args(argv)
    from ics.importers.cnpj import app_connection

    rules = load_rules()
    with app_connection(args.env) as conn:
        report = run(conn, rules, args.data)
    body = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.relatorio:
        args.relatorio.write_text(body, encoding="utf-8")
    print(body, end="")
    return report


if __name__ == "__main__":
    main()
