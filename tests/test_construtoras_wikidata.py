"""Testes unitários para K-13 (Wikidata construtoras) usando apenas fixtures inventadas."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from ics.construtoras.wikidata_construtoras import (
    LIMITACAO,
    QUERY_FILE,
    fetch_construtoras,
    is_ignored_site_domain,
    match_by_cnpj,
    parse_cnpj_field,
    parse_results,
    summarize,
)
from ics.wikidata_sites import WikidataError


# CNPJs sintéticos com DVs válidos (nunca de empresas reais).
CNPJ_VALIDO_1 = "11.222.333/0001-81"
CNPJ_VALIDO_1_NORM = "11222333000181"
CNPJ_VALIDO_2 = "12.345.678/0001-95"
CNPJ_VALIDO_2_NORM = "12345678000195"


def _binding_row(
    qid: str,
    nome: str,
    site: str,
    *,
    cnpj: str | None = None,
    classe: str = "Q811930",
    classe_label: str = "construction company",
    sede: str | None = "Q174",
    sede_label: str | None = "Cidade Fictícia",
) -> dict:
    row = {
        "item": {"type": "uri", "value": f"http://www.wikidata.org/entity/{qid}"},
        "itemLabel": {"type": "literal", "value": nome},
        "site": {"type": "uri", "value": site},
        "classe": {"type": "uri", "value": f"http://www.wikidata.org/entity/{classe}"},
        "classeLabel": {"type": "literal", "value": classe_label},
    }
    if cnpj is not None:
        row["cnpj"] = {"type": "literal", "value": cnpj}
    if sede is not None:
        row["sede"] = {"type": "uri", "value": f"http://www.wikidata.org/entity/{sede}"}
    if sede_label is not None:
        row["sedeLabel"] = {"type": "literal", "value": sede_label}
    return row


def test_query_file_tem_regras_e_referencias_conferidas():
    text = QUERY_FILE.read_text(encoding="utf-8")
    assert "wdt:P17 wd:Q155" in text
    assert "wdt:P856 ?site" in text
    assert "FILTER NOT EXISTS { ?item wdt:P31 wd:Q5" in text
    assert "wd:Q811930" in text
    assert "wd:Q17487600" in text
    assert "wd:Q1660104" not in text
    assert "https://www.wikidata.org/wiki/Q811930" in text
    assert "2026-12-04" in text


def test_parse_cnpj_field_completo_raiz_e_invalido():
    assert parse_cnpj_field(CNPJ_VALIDO_1) == (CNPJ_VALIDO_1_NORM, "11222333", False)
    assert parse_cnpj_field("12.345.678") == (None, "12345678", True)
    assert parse_cnpj_field("11.222.333/0001-00") == (None, None, False)
    assert parse_cnpj_field(None) == (None, None, False)


def test_parse_results_filtra_redes_sociais_e_pessoas_e_marca_candidato():
    payload = {
        "results": {
            "bindings": [
                _binding_row("Q900001", "Construtora Alfa Fictícia", "https://alfa-ficticia.com.br", cnpj=CNPJ_VALIDO_1),
                _binding_row("Q900002", "Incorporadora Beta Fictícia", "https://beta-ficticia.com.br/", cnpj="12.345.678", classe="Q17487600"),
                _binding_row("Q900003", "Construtora Sem CNPJ", "https://semcnpj-ficticia.com.br"),
                _binding_row("Q900004", "Perfil Instagram", "https://www.instagram.com/construtora_ficticia/"),
                _binding_row("Q900005", "Agregador Linktree", "https://linktr.ee/construtora_ficticia"),
                _binding_row("Q900006", "Pessoa Física Fictícia", "https://pessoa-ficticia.com.br", classe="Q5"),
            ]
        }
    }
    records = parse_results(payload)
    by_qid = {r["qid"]: r for r in records}

    assert set(by_qid) == {"Q900001", "Q900002", "Q900003"}
    assert by_qid["Q900001"]["cnpj"] == CNPJ_VALIDO_1_NORM
    assert by_qid["Q900001"]["cnpj_apenas_raiz"] is False
    assert by_qid["Q900001"]["tipo_evidencia"] == "site_candidato"
    assert by_qid["Q900001"]["titularidade_confirmada"] is False

    assert by_qid["Q900002"]["cnpj"] is None
    assert by_qid["Q900002"]["cnpj_raiz"] == "12345678"
    assert by_qid["Q900002"]["cnpj_apenas_raiz"] is True

    assert by_qid["Q900003"]["cnpj"] is None
    assert by_qid["Q900003"]["cnpj_raiz"] is None
    assert is_ignored_site_domain("instagram.com") is True
    assert is_ignored_site_domain("alfa-ficticia.com.br") is False


def test_match_by_cnpj_nunca_casa_sem_cnpj_por_nome():
    records = parse_results({
        "results": {
            "bindings": [
                _binding_row("Q900001", "Construtora Alfa Fictícia", "https://alfa-ficticia.com.br", cnpj=CNPJ_VALIDO_1),
                _binding_row("Q900002", "Incorporadora Beta Fictícia", "https://beta-ficticia.com.br", cnpj="12.345.678"),
                _binding_row("Q900003", "Construtora Gama Fictícia", "https://gama-ficticia.com.br"),
            ]
        }
    })
    establishments = [
        {"entity_id": 101, "cnpj": CNPJ_VALIDO_1_NORM, "razao_social": "CONSTRUTORA ALFA FICTICIA LTDA"},
        {"entity_id": 102, "cnpj": CNPJ_VALIDO_2_NORM, "razao_social": "INCORPORADORA BETA FICTICIA S/A"},
        {"entity_id": 103, "cnpj": "99888777000166", "razao_social": "Construtora Gama Fictícia"},
    ]
    matches = match_by_cnpj(records, establishments)
    assert [(m["qid"], m["entity_id"], m["match_level"]) for m in matches] == [
        ("Q900001", 101, "cnpj"),
        ("Q900002", 102, "cnpj_raiz"),
    ]


def test_fetch_construtoras_usa_fetcher_wikidata_e_trata_erro():
    body = json.dumps({
        "results": {
            "bindings": [
                _binding_row("Q900001", "Construtora Alfa Fictícia", "https://alfa-ficticia.com.br", cnpj=CNPJ_VALIDO_1),
            ]
        }
    }).encode("utf-8")

    calls = []

    class FakeFetcher:
        def fetch(self, source, url):
            calls.append((source, url))
            return SimpleNamespace(status=200, body_bytes=body, sha256="abc123")

    records, sha, size = fetch_construtoras(FakeFetcher())
    assert len(calls) == 1
    assert calls[0][0] == "wikidata"
    assert "query.wikidata.org/sparql" in calls[0][1]
    assert sha == "abc123"
    assert size == len(body)
    assert records[0]["evidence_sha256"] == "abc123"

    summary = summarize(records)
    assert summary["itens"] == 1
    assert summary["limitacao"] == LIMITACAO

    class FailingFetcher:
        def fetch(self, source, url):
            return SimpleNamespace(status=503, body_bytes=b"", sha256="err")

    with pytest.raises(WikidataError):
        fetch_construtoras(FailingFetcher())
