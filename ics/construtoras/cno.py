"""Parser em streaming do Cadastro Nacional de Obras (CNO — Receita Federal).

AVISO SOBRE CABEÇALHOS: Os nomes reais dos cabeçalhos dos CSVs oficiais do CNO
ainda não foram observados diretamente (nenhum arquivo de dados foi baixado).
O mapeamento em ``DEFAULT_COLUMN_MAPS`` segue os nomes descritos no layout PDF
de 5 arquivos (cno-metadados.pdf) e deve ser ajustado via ``column_maps`` caso
os cabeçalhos publicados difiram.

Regras de privacidade e semântica (ADR-013 / K-09b):
- Apenas responsáveis com CNPJ válido de 14 posições (``[A-Z0-9]{12}[0-9]{2}``)
  são mantidos; qualquer linha sem CNPJ válido (vazio, CPF de 11 dígitos ou
  outro formato) é descartada antes de qualquer gravação, sem registrar o valor
  descartado em saída, log, exceção ou contador.
- Nome da obra e nome empresarial passam pelo filtro ``PERSONAL_IN_NAME`` de
  ``ics/importers/cnpj.py``. Complemento e caixa postal não são guardados.
- CNO é sinal de obra cadastrada (não lançamento). ``ATIVA`` permanece como
  ``situacao_cadastral_cno``, sem preencher as 3 dimensões de progresso.
"""

from __future__ import annotations

import csv
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Iterator
from typing import Any

from ics.importers.cnpj import PERSONAL_IN_NAME, REMOVED
from ics.wikidata_sites import normalize_cnpj


CNPJ_RE = re.compile(r"^[A-Z0-9]{12}[0-9]{2}$")
CPF_DIGITS_RE = re.compile(r"^[0-9]{11}$")

# Papéis declarados no layout oficial CNO (cno-metadados.pdf, sem inferir construtora/incorporadora).
QUALIFICACAO_PAPEL_DECLARADO: dict[str, str] = {
    "0053": "pessoa_juridica_construtora",
    "0057": "dono_da_obra",
    "0064": "incorporador",
    "0070": "proprietario_do_imovel",
    "0109": "consorcio",
    "0110": "construcao_em_nome_coletivo",
    "0111": "sociedade_lider_de_consorcio",
}

# Mapa explícito de cabeçalhos conforme layout PDF de 5 arquivos (nomes reais do CSV oficial ainda não vistos).
DEFAULT_COLUMN_MAPS: dict[str, dict[str, str]] = {
    "cno": {
        "cno": "CNO",
        "ni_responsavel": "NI do responsável",
        "qualificacao": "Qualificação do responsável",
        "nome_empresarial": "Nome empresarial",
        "nome_obra": "Nome",
        "situacao": "Situação",
        "data_situacao": "Data da situação",
        "data_inicio": "Data de início",
        "data_registro": "Data de registro",
        "municipio": "Nome do município",
        "uf": "Estado",
        "cep": "CEP",
        "logradouro": "Logradouro",
        "numero": "Número do logradouro",
        "bairro": "Bairro",
        "area_total": "Área total",
        "localizacao": "Localização",
    },
    "cnaes": {
        "cno": "CNO",
        "cnae": "CNAE",
        "data_registro": "Data de registro",
    },
    "areas": {
        "cno": "CNO",
        "categoria": "Categoria",
        "destinacao": "Destinação",
        "tipo_obra": "Tipo de Obra",
        "tipo_area": "Tipo de Area",
        "tipo_area_complementar": "Tipo de Área Complementar",
        "metragem": "Metragem",
    },
    "vinculos": {
        "cno": "CNO",
        "ni_responsavel": "NI do responsável",
        "qualificacao": "Qualificação do contribuinte",
        "data_inicio": "Data de início",
        "data_fim": "Data de fim",
        "data_registro": "Data de registro",
    },
    "totais": {
        "total_obras": "Total de obras",
        "total_cnaes": "Total de cnaes",
        "total_areas": "Total de áreas",
        "total_vinculos": "Total de vínculos",
    },
}

_REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "cno": ("cno", "ni_responsavel", "qualificacao", "nome_empresarial", "nome_obra", "situacao", "data_situacao"),
    "cnaes": ("cno", "cnae"),
    "areas": ("cno", "destinacao"),
    "vinculos": ("cno", "ni_responsavel", "qualificacao"),
    "totais": ("total_obras", "total_cnaes", "total_areas", "total_vinculos"),
}


class CNOError(ValueError):
    """Erro base do parser CNO."""


class CNOHeaderError(CNOError):
    """Coluna esperada ausente no cabeçalho do CSV."""


class CNONiFormatError(CNOError):
    """NI com formato inesperado em massa."""


def _decode_lines(lines: Iterable[str | bytes], encoding: str) -> Iterator[str]:
    for idx, line in enumerate(lines):
        text = line.decode(encoding) if isinstance(line, (bytes, bytearray)) else line
        if idx == 0 and text.startswith("\ufeff"):
            text = text[1:]
        yield text


def _norm_header(name: str) -> str:
    folded = unicodedata.normalize("NFKD", name)
    ascii_text = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return " ".join(ascii_text.casefold().split())


def _classify_ni(raw: str | None) -> tuple[str, str | None, int]:
    """Classifica NI com validação de dígito verificador sem expor valor descartado.

    Retorna ``(kind, cnpj_or_none, cleaned_len)`` onde ``kind`` ∈
    ``{'cnpj', 'empty', 'cpf', 'unexpected'}``.
    """
    cleaned = re.sub(r"[.\-/ ]", "", (raw or "").strip().upper())
    length = len(cleaned)
    if not cleaned:
        return "empty", None, 0
    if CNPJ_RE.fullmatch(cleaned):
        valid = normalize_cnpj(cleaned)
        if valid is not None:
            return "cnpj", valid, length
        return "unexpected", None, length
    if CPF_DIGITS_RE.fullmatch(cleaned):
        return "cpf", None, length
    return "unexpected", None, length


def sanitize_name(text: str | None) -> str | None:
    """Aplica o filtro de nome de pessoa/CPF de ``ics/importers/cnpj.py``."""
    if text is None:
        return None
    stripped = text.strip()
    if not stripped:
        return None
    return PERSONAL_IN_NAME.sub(REMOVED, stripped)


def _normalize_qualificacao(code: str | None) -> dict[str, str | None]:
    cleaned = (code or "").strip()
    if cleaned.isdigit() and len(cleaned) < 4:
        cleaned = cleaned.zfill(4)
    return {
        "codigo": cleaned or None,
        "papel_declarado": QUALIFICACAO_PAPEL_DECLARADO.get(cleaned),
    }


def _resolve_header(
    fieldnames: list[str] | None,
    col_map: dict[str, str],
    required: tuple[str, ...],
    table_name: str,
) -> dict[str, str]:
    if not fieldnames:
        raise CNOHeaderError(f"Cabeçalho ausente no arquivo {table_name}")
    available = {_norm_header(name): name for name in fieldnames if name is not None}
    resolved: dict[str, str] = {}
    missing: list[str] = []
    for logical, header_name in col_map.items():
        target = _norm_header(header_name)
        if target in available:
            resolved[logical] = available[target]
        elif logical in required:
            missing.append(f"{logical} ({header_name})")
    if missing:
        raise CNOHeaderError(
            f"Colunas esperadas ausentes em {table_name}: {', '.join(missing)}"
        )
    return resolved


def _get(row: dict[str, str], resolved: dict[str, str], logical: str) -> str | None:
    col = resolved.get(logical)
    if col is None:
        return None
    val = row.get(col)
    if val is None:
        return None
    stripped = val.strip()
    return stripped or None


def _check_unexpected_ni_mass(
    table_name: str,
    total_rows: int,
    unexpected_rows: int,
    max_unexpected_ratio: float,
) -> None:
    if total_rows > 0 and (unexpected_rows / total_rows) > max_unexpected_ratio:
        raise CNONiFormatError(
            f"NI com formato inesperado em massa em {table_name}: "
            f"{unexpected_rows}/{total_rows} linhas fora do padrão esperado"
        )


def _merge_column_maps(column_maps: dict[str, dict[str, str]] | None) -> dict[str, dict[str, str]]:
    merged = {k: dict(v) for k, v in DEFAULT_COLUMN_MAPS.items()}
    if column_maps:
        for table, mapping in column_maps.items():
            if table in merged:
                merged[table].update(mapping)
            else:
                merged[table] = dict(mapping)
    return merged


def parse_cno_stream(
    cno_lines: Iterable[str | bytes],
    *,
    cnaes_lines: Iterable[str | bytes] | None = None,
    areas_lines: Iterable[str | bytes] | None = None,
    vinculos_lines: Iterable[str | bytes] | None = None,
    totais_lines: Iterable[str | bytes] | None = None,
    encoding: str = "utf-8",
    delimiter: str = ",",
    column_maps: dict[str, dict[str, str]] | None = None,
    max_unexpected_ni_ratio: float = 0.2,
    stats: dict[str, Any] | None = None,
) -> Iterator[dict[str, Any]]:
    """Processa arquivos do CNO em uma passada por arquivo e emite registros por gerador.

    Quando nenhum arquivo auxiliar (``cnaes_lines``, ``areas_lines``, ``vinculos_lines``,
    ``totais_lines``) é informado, os registros são emitidos em streaming puro durante a
    própria leitura de ``cno_lines``. Quando há arquivos auxiliares, apenas os registros
    de CNOs selecionados (com CNPJ válido) são mantidos em memória para anexar CNAEs,
    áreas e vínculos, e emitidos em seguida.
    """
    maps = _merge_column_maps(column_maps)
    report: dict[str, Any] = stats if stats is not None else {}
    report.clear()
    report.update({
        "cabecalhos_oficiais_observados": False,
        "areas_ausente": areas_lines is None,
        "linhas_lidas": {"cno": 0, "cnaes": 0, "areas": 0, "vinculos": 0},
        "descartadas_sem_cnpj": {"cno": 0, "vinculos": 0},
        "ni_comprimentos": {"cno": {}, "vinculos": {}},
        "selecionados_cno": 0,
        "totais_conferencia": {},
        "totais_divergentes": [],
    })
    cno_lengths: Counter[int] = Counter()
    vinc_lengths: Counter[int] = Counter()

    has_aux = any(x is not None for x in (cnaes_lines, areas_lines, vinculos_lines, totais_lines))

    cno_reader = csv.DictReader(_decode_lines(cno_lines, encoding), delimiter=delimiter)
    cno_cols = _resolve_header(cno_reader.fieldnames, maps["cno"], _REQUIRED_COLUMNS["cno"], "cno")

    selected: dict[str, dict[str, Any]] = {}
    cno_unexpected = 0

    for row in cno_reader:
        report["linhas_lidas"]["cno"] += 1
        ni_kind, cnpj, ni_len = _classify_ni(_get(row, cno_cols, "ni_responsavel"))
        cno_lengths[ni_len] += 1
        if ni_kind != "cnpj":
            report["descartadas_sem_cnpj"]["cno"] += 1
            if ni_kind == "unexpected":
                cno_unexpected += 1
            continue

        cno_id = _get(row, cno_cols, "cno")
        if not cno_id:
            continue

        record: dict[str, Any] = {
            "tipo_registro": "sinal_obra_cno",
            "cno": cno_id,
            "cnpj_responsavel": cnpj,
            "qualificacao": _normalize_qualificacao(_get(row, cno_cols, "qualificacao")),
            "nome_empresarial": sanitize_name(_get(row, cno_cols, "nome_empresarial")),
            "nome_obra": sanitize_name(_get(row, cno_cols, "nome_obra")),
            "situacao_cadastral_cno": _get(row, cno_cols, "situacao"),
            "data_situacao": _get(row, cno_cols, "data_situacao"),
            "data_inicio": _get(row, cno_cols, "data_inicio"),
            "data_registro": _get(row, cno_cols, "data_registro"),
            "municipio": _get(row, cno_cols, "municipio"),
            "uf": _get(row, cno_cols, "uf"),
            "cep": _get(row, cno_cols, "cep"),
            "logradouro": _get(row, cno_cols, "logradouro"),
            "numero": _get(row, cno_cols, "numero"),
            "bairro": _get(row, cno_cols, "bairro"),
            "localizacao": _get(row, cno_cols, "localizacao"),
            "area_total": _get(row, cno_cols, "area_total"),
            "cnaes": [],
            "areas": [],
            "vinculos": [],
        }
        report["selecionados_cno"] += 1

        if not has_aux:
            yield record
        else:
            selected[cno_id] = record

    report["ni_comprimentos"]["cno"] = dict(sorted(cno_lengths.items()))
    _check_unexpected_ni_mass(
        "cno", report["linhas_lidas"]["cno"], cno_unexpected, max_unexpected_ni_ratio
    )

    if not has_aux:
        return

    if cnaes_lines is not None:
        reader = csv.DictReader(_decode_lines(cnaes_lines, encoding), delimiter=delimiter)
        cols = _resolve_header(reader.fieldnames, maps["cnaes"], _REQUIRED_COLUMNS["cnaes"], "cnaes")
        for row in reader:
            report["linhas_lidas"]["cnaes"] += 1
            cno_id = _get(row, cols, "cno")
            if cno_id in selected:
                selected[cno_id]["cnaes"].append({
                    "cnae": _get(row, cols, "cnae"),
                    "data_registro": _get(row, cols, "data_registro"),
                })

    if areas_lines is not None:
        reader = csv.DictReader(_decode_lines(areas_lines, encoding), delimiter=delimiter)
        cols = _resolve_header(reader.fieldnames, maps["areas"], _REQUIRED_COLUMNS["areas"], "areas")
        for row in reader:
            report["linhas_lidas"]["areas"] += 1
            cno_id = _get(row, cols, "cno")
            if cno_id in selected:
                selected[cno_id]["areas"].append({
                    "categoria": _get(row, cols, "categoria"),
                    "destinacao": _get(row, cols, "destinacao"),
                    "tipo_obra": _get(row, cols, "tipo_obra"),
                    "tipo_area": _get(row, cols, "tipo_area"),
                    "tipo_area_complementar": _get(row, cols, "tipo_area_complementar"),
                    "metragem": _get(row, cols, "metragem"),
                })

    if vinculos_lines is not None:
        reader = csv.DictReader(_decode_lines(vinculos_lines, encoding), delimiter=delimiter)
        cols = _resolve_header(
            reader.fieldnames, maps["vinculos"], _REQUIRED_COLUMNS["vinculos"], "vinculos"
        )
        vinc_unexpected = 0
        for row in reader:
            report["linhas_lidas"]["vinculos"] += 1
            ni_kind, cnpj, ni_len = _classify_ni(_get(row, cols, "ni_responsavel"))
            vinc_lengths[ni_len] += 1
            if ni_kind != "cnpj":
                report["descartadas_sem_cnpj"]["vinculos"] += 1
                if ni_kind == "unexpected":
                    vinc_unexpected += 1
                continue
            cno_id = _get(row, cols, "cno")
            if cno_id in selected:
                selected[cno_id]["vinculos"].append({
                    "cnpj_responsavel": cnpj,
                    "qualificacao": _normalize_qualificacao(_get(row, cols, "qualificacao")),
                    "data_inicio": _get(row, cols, "data_inicio"),
                    "data_fim": _get(row, cols, "data_fim"),
                    "data_registro": _get(row, cols, "data_registro"),
                })
        report["ni_comprimentos"]["vinculos"] = dict(sorted(vinc_lengths.items()))
        _check_unexpected_ni_mass(
            "vinculos", report["linhas_lidas"]["vinculos"], vinc_unexpected, max_unexpected_ni_ratio
        )

    if totais_lines is not None:
        reader = csv.DictReader(_decode_lines(totais_lines, encoding), delimiter=delimiter)
        cols = _resolve_header(reader.fieldnames, maps["totais"], _REQUIRED_COLUMNS["totais"], "totais")
        field_to_key = {
            "total_obras": ("CNO.CSV", "cno"),
            "total_cnaes": ("CNO_CNAES.CSV", "cnaes"),
            "total_areas": ("CNO_AREAS.CSV", "areas"),
            "total_vinculos": ("CNO_VINCULOS.CSV", "vinculos"),
        }
        for row in reader:
            for logical, (arq_label, key) in field_to_key.items():
                tot_raw = _get(row, cols, logical)
                if tot_raw is None or not tot_raw.isdigit():
                    continue
                expected_count = int(tot_raw)
                observed_count = report["linhas_lidas"][key]
                matches = observed_count == expected_count
                report["totais_conferencia"][arq_label] = {
                    "esperado": expected_count,
                    "lido": observed_count,
                    "confere": matches,
                }
                if not matches and arq_label not in report["totais_divergentes"]:
                    report["totais_divergentes"].append(arq_label)

    for record in selected.values():
        yield record
