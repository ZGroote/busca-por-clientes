"""Testes unitários da prioridade comercial de construtoras (K-11)."""

from ics.construtoras.prioridade import avaliar_prioridade, load_prioridade_config


def _emp(
    nome="Residencial Exemplo",
    url="https://construtora-exemplo.test/empreendimentos/exemplo",
    comercial="nao_verificado",
    construtiva="nao_verificado",
    sinais=None,
    data="2026-12-04T12:00:00+00:00",
):
    sinais_padrao = {
        k: {"estado": "nao_detectado", "evidencia": {"url": url, "trecho": "<html>", "data": data}}
        for k in ("plantas_2d", "tour_360", "tour_3d", "matterport", "maquete_interativa")
    }
    for k, estado in (sinais or {}).items():
        sinais_padrao[k] = {
            "estado": estado,
            "evidencia": {"url": url, "trecho": k, "data": data},
        }
    return {
        "nome": nome,
        "url": url,
        "etapas": {
            "regulatoria": {"estado": "nao_verificado", "evidencias": []},
            "construtiva": {
                "estado": construtiva,
                "evidencias": [{"url": url, "trecho": construtiva, "data": data}]
                if construtiva != "nao_verificado"
                else [],
            },
            "comercial": {
                "estado": comercial,
                "evidencias": [{"url": url, "trecho": comercial, "data": data}]
                if comercial != "nao_verificado"
                else [],
            },
        },
        "sinais": sinais_padrao,
    }


def _registro(empreendimentos=None, pendencias=None, titularidade="nao_verificado"):
    return {
        "formato": "construtoras-v1",
        "cidade_piloto": "São Carlos",
        "fontes_etapa": ["site", "receita"],
        "empresa": {"cnpj": "00000000000191", "razao_social": "CONSTRUTORA EXEMPLO LTDA"},
        "site": {
            "url": "https://construtora-exemplo.test",
            "titularidade": titularidade,
            "motivo": None,
            "cobertura": "ampliada",
        },
        "canais": [],
        "empreendimentos": empreendimentos if empreendimentos is not None else [],
        "pendencias": pendencias if pendencias is not None else [],
    }


def test_config_carrega_com_pesos():
    cfg = load_prioridade_config()
    assert cfg["versao"] == "prioridade-v1"
    assert cfg["pesos"]["investimento_visual_previo"] > 0


def test_sem_empreendimento_ou_fonte_desabilitada_retorna_insuficiente_null():
    r1 = avaliar_prioridade(_registro(empreendimentos=[]))
    assert r1["situacao"] == "informacao_insuficiente"
    assert r1["pontos"] is None
    assert r1["natureza"] == "hipotese_comercial"

    r2 = avaliar_prioridade(
        _registro(
            empreendimentos=[_emp(comercial="lancamento")],
            pendencias=[{"url": "https://construtora-exemplo.test", "motivo": "fonte_desabilitada"}],
        )
    )
    assert r2["situacao"] == "informacao_insuficiente"
    assert r2["pontos"] is None


def test_nao_detectado_nao_avaliavel_nao_verificado_nao_pontuam():
    emp = _emp(
        comercial="nao_verificado",
        sinais={"plantas_2d": "nao_avaliavel", "tour_360": "nao_detectado"},
    )
    res = avaliar_prioridade(_registro(empreendimentos=[emp]))
    assert res["situacao"] == "avaliada"
    assert res["pontos"] == 0
    assert res["motivos"] == []


def test_sinais_positivos_completos_e_investimento_previo_nao_penaliza():
    e1 = _emp(
        nome="Torre A",
        url="https://construtora-exemplo.test/empreendimentos/torre-a",
        comercial="pre_lancamento",
        sinais={"plantas_2d": "detectado"},
    )
    e2 = _emp(
        nome="Torre B",
        url="https://construtora-exemplo.test/empreendimentos/torre-b",
        comercial="lancamento",
        sinais={"matterport": "detectado"},
    )
    estande = {
        "url": "https://prefeitura-exemplo.test/alvaras/123",
        "data": "2026-12-04",
    }
    res = avaliar_prioridade(_registro(empreendimentos=[e1, e2]), estande_autorizado=estande)
    assert res["situacao"] == "avaliada"
    assert res["natureza"] == "hipotese_comercial"
    regras = {m["regra"] for m in res["motivos"]}
    assert regras == {
        "pre_lancamento",
        "lancamento",
        "varios_lancamentos_simultaneos",
        "estande_autorizado",
        "plantas_2d",
        "investimento_visual_previo",
    }
    assert res["pontos"] == sum(m["pontos"] for m in res["motivos"])
    for m in res["motivos"]:
        assert m["evidencia_url"]
        assert "recente" not in m["observacao"].lower()


def test_esgotado_e_concluida_nao_somam_nem_penalizam():
    e_esg = _emp(comercial="esgotado", sinais={"plantas_2d": "detectado", "tour_3d": "detectado"})
    e_conc = _emp(comercial="lancamento", construtiva="concluida", sinais={"plantas_2d": "detectado"})
    res = avaliar_prioridade(_registro(empreendimentos=[e_esg, e_conc]))
    assert res["situacao"] == "avaliada"
    assert res["pontos"] == 0
    assert res["motivos"] == []


def test_titularidade_nao_altera_prioridade():
    emp = _emp(comercial="lancamento", sinais={"plantas_2d": "detectado"})
    r_conf = avaliar_prioridade(_registro(empreendimentos=[emp], titularidade="confirmado"))
    r_nver = avaliar_prioridade(_registro(empreendimentos=[emp], titularidade="nao_verificado"))
    assert r_conf["pontos"] == r_nver["pontos"]
    assert r_conf["motivos"] == r_nver["motivos"]
