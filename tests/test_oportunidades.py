import tomllib
from pathlib import Path

import pytest

from ics.oportunidades import avaliar_oportunidades, carregar_regras

ROOT = Path(__file__).resolve().parents[1]


def _row(observation_id, atributo, valor, estado="confirmado", **extra):
    return {"observation_id": observation_id, "atributo": atributo, "valor": valor,
            "estado": estado, **extra}


def _observations(segment="restaurantes", relevance="alta", *, complete=True, features=(),
                  availability=True, ownership="confirmado", whatsapp=False, evidence="capture-a",
                  candidate=True, searched=None):
    url = "https://exemplo.invalid/"
    rows = [
        _row(1, "segmento", segment),
        _row(2, "relevancia_comercial", relevance),
    ]
    if not candidate:
        return rows
    if searched is None:
        searched = {
            "restaurantes": ["pedido"], "barbearias": ["agenda"],
            "clinicas": ["agenda", "resultados"], "industria": ["catalogo"],
            "imobiliarias": ["tour"],
        }.get(segment, [])
    rows.extend([
        _row(3, "site_candidato", [url], "provavel"),
        _row(4, "site_disponibilidade", {"url_candidata": url, "http_status": 200} if availability
             else {"url_candidata": url, "http_status": 503}, "confirmado" if availability else "nao_verificado",
             evidence_ref=evidence),
        _row(5, "site_titularidade", {"url_candidata": url}, ownership, evidence_ref=evidence),
        _row(6, "site_funcionalidades", {
            "url_candidata": url, "funcionalidades": list(features),
            "estados_funcionalidade": {feature: "detectada" if feature in features else "nao_detectada"
                                       for feature in searched},
            "paginas_prioritarias_lidas": {"cobertura": "cobertura_ampliada" if complete
                                            else "cobertura_limitada"},
            "funcionalidades_procuradas": list(searched),
        }, "nao_verificado" if not features else "confirmado", evidence_ref=evidence),
    ])
    if whatsapp:
        rows.append(_row(7, "site_tecnologias", {
            "url_candidata": url,
            "tecnologias": [{"id": "whatsapp", "estado": "confirmado"}],
        }, "confirmado", evidence_ref=evidence))
    return rows


def _opportunities(rows, entity_id=42):
    return avaliar_oportunidades(rows, entity_id=entity_id)["oportunidades"]


def test_restaurant_gap_requires_complete_verified_site_and_emits_contract_fields():
    result = avaliar_oportunidades(_observations(), entity_id=42)
    assert result["estado"] == "avaliado"
    assert len(result["oportunidades"]) == 1
    opportunity = result["oportunidades"][0]
    assert opportunity["oportunidade_id"] == "restaurante_sem_canal_pedido"
    assert opportunity["entity_id"] == 42
    assert opportunity["categoria"] == "canal_digital"
    assert opportunity["evidencias"] == [4, 5, 6]
    assert opportunity["confianca"] == "baixa"
    assert opportunity["prioridade_investigacao"] == 3  # relevância alta (3) x confiança baixa (1)
    assert opportunity["requer_validacao_humana"] is True
    assert set(opportunity) == {
        "entity_id", "oportunidade_id", "categoria", "descricao", "evidencias", "beneficio_potencial",
        "complexidade", "confianca", "prioridade_investigacao", "requer_validacao_humana",
        "solucoes_existentes",
    }
    assert all(isinstance(item, int) for item in opportunity["evidencias"])


def test_structured_priority_page_coverage_from_site_verifier_is_accepted():
    rows = _observations()
    rows[-1]["valor"]["paginas_prioritarias_lidas"] = {
        "urls_lidas": ["https://exemplo.invalid/"],
        "categorias_encontradas": ["contato"], "cobertura": "cobertura_ampliada",
    }
    opportunity, = _opportunities(rows)
    assert opportunity["oportunidade_id"] == "restaurante_sem_canal_pedido"


def test_no_site_candidate_is_manual_investigation_not_a_need_for_a_site():
    result = avaliar_oportunidades(_observations(candidate=False))
    assert result["estado"] == "nao_localizado"
    assert result["prioridade_investigacao"] == "manual"
    assert result["oportunidades"] == []


def test_email_domain_hint_without_site_candidate_is_unverified_not_not_found():
    rows = _observations(candidate=False)
    rows.append(_row(3, "dominio_email", "exemplo.invalid", "provavel"))
    result = avaliar_oportunidades(rows)
    assert result["estado"] == "nao_verificado"
    assert result["oportunidades"] == []


def test_verifier_shape_without_search_coverage_cannot_assert_absence():
    rows = _observations()
    rows[-1]["valor"].pop("paginas_prioritarias_lidas")
    rows[-1]["valor"].pop("funcionalidades_procuradas")
    result = avaliar_oportunidades(rows)
    assert result["estado"] == "nao_verificado"
    assert result["oportunidades"] == []


@pytest.mark.parametrize(("feature_state", "coverage"), [
    ("nao_avaliavel", "cobertura_ampliada"),
    ("nao_detectada", "cobertura_limitada"),
])
def test_absence_requires_nao_detectada_and_ampliada_coverage(feature_state, coverage):
    rows = _observations()
    value = rows[-1]["valor"]
    value["estados_funcionalidade"]["pedido"] = feature_state
    value["paginas_prioritarias_lidas"]["cobertura"] = coverage
    assert _opportunities(rows) == []


@pytest.mark.parametrize("changes", [
    {"availability": False},
    {"complete": False},
    {"ownership": "nao_verificado"},
])
def test_absence_without_verified_owner_and_page_coverage_is_not_an_opportunity(changes):
    result = avaliar_oportunidades(_observations(**changes))
    assert result["oportunidades"] == []
    assert result["estado"] == "nao_verificado"


def test_existing_feature_suppresses_absence_opportunity():
    assert _opportunities(_observations(features=("pedido",))) == []


def test_barber_rule_requires_whatsapp_and_absent_agenda():
    rows = _observations("barbearias", whatsapp=True)
    opportunities = _opportunities(rows)
    assert [item["oportunidade_id"] for item in opportunities] == ["barbearia_agendamento_whatsapp"]
    assert opportunities[0]["confianca"] == "baixa"
    assert 7 in opportunities[0]["evidencias"]
    assert _opportunities(_observations("barbearias", whatsapp=False)) == []
    assert _opportunities(_observations("barbearias", whatsapp=True, features=("agenda",))) == []


def test_agendamento_alias_applies_to_searched_and_found_features():
    rows = _observations("barbearias", whatsapp=True, features=("agendamento",), searched=("agendamento",))
    assert _opportunities(rows) == []


@pytest.mark.parametrize(("segment", "features", "expected"), [
    ("clinicas", (), "clinica_sem_portal_ou_agendamento"),
    ("clinicas", ("agenda",), None),
    ("clinicas", ("resultados",), None),
    ("industria", (), "industria_catalogo_tecnico"),
    ("industria", ("catalogo",), None),
    ("imobiliarias", (), "imobiliaria_visualizacao_interativa"),
    ("imobiliarias", ("tour",), None),
])
def test_protocol_gaps_are_deterministic(segment, features, expected):
    actual = [item["oportunidade_id"] for item in _opportunities(_observations(segment, features=features))]
    assert actual == ([expected] if expected else [])


def test_repeated_confirmed_observations_raise_confidence_and_priority():
    rows = _observations()
    rows.extend([
        _row(8, "site_disponibilidade", {"url_candidata": "https://exemplo.invalid/", "http_status": 200},
             evidence_ref="capture-b"),
        _row(9, "site_titularidade", {"url_candidata": "https://exemplo.invalid/"}, evidence_ref="capture-b"),
        _row(10, "site_funcionalidades", {"url_candidata": "https://exemplo.invalid/", "funcionalidades": [],
                                          "estados_funcionalidade": {"pedido": "nao_detectada"},
                                          "paginas_prioritarias_lidas": {"cobertura": "cobertura_ampliada"},
                                          "funcionalidades_procuradas": ["pedido"]}, "nao_verificado",
             evidence_ref="capture-b"),
    ])
    opportunity, = _opportunities(rows)
    assert opportunity["confianca"] == "alta"
    assert opportunity["prioridade_investigacao"] == 9


def test_any_probable_support_caps_confidence_at_medium():
    rows = _observations(ownership="provavel", evidence="capture-a")
    rows.extend([
        _row(8, "site_disponibilidade", {"url_candidata": "https://exemplo.invalid/", "http_status": 200},
             evidence_ref="capture-b"),
        _row(9, "site_titularidade", {"url_candidata": "https://exemplo.invalid/"}, "provavel", evidence_ref="capture-b"),
        _row(10, "site_funcionalidades", {"url_candidata": "https://exemplo.invalid/", "funcionalidades": [],
                                          "estados_funcionalidade": {"pedido": "nao_detectada"},
                                          "paginas_prioritarias_lidas": {"cobertura": "cobertura_ampliada"},
                                          "funcionalidades_procuradas": ["pedido"]}, "nao_verificado",
             evidence_ref="capture-b"),
    ])
    opportunity, = _opportunities(rows)
    assert opportunity["confianca"] == "media"
    assert opportunity["prioridade_investigacao"] == 6


def test_unobservable_examples_are_marked_and_never_emitted_as_opportunities():
    rows = _observations("construcao_e_reparos_no_local", candidate=False)
    result = avaliar_oportunidades(rows)
    assert result["estado"] == "nao_localizado"
    assert result["oportunidades"] == []
    assert result["nao_observaveis"] == [
        {"regra_id": "construtora_apresentacao_3d", "estado": "nao_observavel_ainda"},
    ]
    stores = avaliar_oportunidades(_observations("lojas_vestuario", candidate=False))
    assert stores["nao_observaveis"] == [
        {"regra_id": "loja_identidade_visual_canais", "estado": "nao_observavel_ainda"},
    ]


def test_rules_reference_protocol_features_and_contain_no_money_or_purchase_fields():
    config = carregar_regras()
    with (ROOT / "config" / "protocolos.toml").open("rb") as source:
        protocols = tomllib.load(source)["segmentos"]
    observable = [rule for rule in config["regras"] if rule["status"] == "observavel"]
    assert len(config["regras"]) == 13
    protocols["generico"] = tomllib.loads((ROOT / "config" / "protocolos.toml").read_text(encoding="utf-8"))["generico"]
    assert all(set(rule["condicao"]["funcionalidades_ausentes"]) <= {
        item["id"] for item in protocols[rule["segmentos"][0]]["funcionalidades"]
    } for rule in observable)
    forbidden = {"faturamento", "orcamento", "intencao_de_compra", "probabilidade_de_contratacao"}
    assert all(not forbidden.intersection(rule) for rule in config["regras"])
    assert all("probabilidade" not in key and "orcamento" not in key for key in config)


def test_generic_rules_apply_only_to_uncovered_segments_and_require_http_for_missing_https():
    features = ["contato", "whatsapp", "https", "site_mobile", "redes_sociais", "google_business"]
    rows = _observations("servicos_administrativos", searched=features)
    rows[-1]["valor"]["url_resposta"] = "http://exemplo.invalid/"
    opportunities = _opportunities(rows)
    assert {item["oportunidade_id"] for item in opportunities} == {
        "generico_sem_contato_detectavel", "generico_sem_whatsapp_detectavel", "generico_site_sem_https",
        "generico_site_sem_viewport_mobile", "generico_site_sem_redes_sociais", "generico_site_sem_google_business",
    }
    assert all(item["confianca"] == "baixa" and item["requer_validacao_humana"] for item in opportunities)

    rows[-1]["valor"]["url_resposta"] = "https://exemplo.invalid/"
    assert "generico_site_sem_https" not in {item["oportunidade_id"] for item in _opportunities(rows)}


def test_generic_rule_skips_only_feature_not_evaluated_and_never_applies_to_segment_with_protocol():
    features = ["contato", "whatsapp", "https", "site_mobile", "redes_sociais", "google_business"]
    rows = _observations("servicos_administrativos", searched=features)
    rows[-1]["valor"]["estados_funcionalidade"]["contato"] = "nao_avaliavel"
    ids = {item["oportunidade_id"] for item in _opportunities(rows)}
    assert "generico_sem_contato_detectavel" not in ids
    assert "generico_sem_whatsapp_detectavel" in ids
    known = _observations("restaurantes", searched=features)
    assert not any(item["oportunidade_id"].startswith("generico_") for item in _opportunities(known))


def test_state_and_values_are_not_copied_into_evidence_refs():
    opportunity, = _opportunities(_observations())
    assert opportunity["evidencias"] == [4, 5, 6]
    assert not any(isinstance(item, (str, dict)) for item in opportunity["evidencias"])
