import socket
import sqlite3

import pytest

from ics import site_verifier
from ics.construtoras.inventario import inventariar
from ics.site_verifier import SiteVerifier, _Reply


BASE = "https://construtora.example"
LISTA = """
<nav><a href="/lancamentos">Lançamento</a></nav>
<main><h1>Projetos</h1>
<a href="/empreendimentos/cedro">Cedro</a>
<a href="/empreendimentos/ipe">Ipê</a>
<a href="/empreendimentos/jatoba">Jatobá</a></main>
"""
PAGINAS = {
    "/": LISTA,
    "/lancamentos": "<h1>Lançamento</h1>",
    "/empreendimentos/cedro": """
<h1>Residencial Cedro</h1><p>Projeto aprovado. Corretora Maria da Silva (11) 99999-0000,
maria@example.test</p><p>Obras ainda não iniciadas</p><p>Pré-lançamento</p>
<p>Endereço: Rua Inventada, 12 - Cidade de Exemplo/SP</p>
<a href="/plantas.pdf">Plantas 2D</a>
<iframe src="https://my.matterport.com/show/?m=ficcao"></iframe>
<footer>Endereço: Rua da Sede, 1</footer>""",
    "/empreendimentos/ipe": """
<h1>Residencial Ipê</h1><p>Licenciado</p><p>Obras em andamento</p><p>Esgotado</p>
<nav>Lançamento</nav><footer><span itemprop="addressLocality">Sede Exemplo</span></footer>""",
    "/empreendimentos/jatoba": """
<h1>Residencial Jatobá</h1><p>Em aprovação</p><p>Obras paralisadas</p><p>Vendas abertas</p>""",
}


def _fixture(tmp_path, monkeypatch, *, paginas=PAGINAS, max_pages=9, enabled=True,
             robots="User-agent: *\nDisallow:"):
    config = tmp_path / "sources.toml"
    config.write_text(
        "[sources.site_inventario]\n"
        f"enabled = {str(enabled).lower()}\nmax_pages = {max_pages}\n"
        "[sources.site_estabelecimento]\nmax_pages = 1\n",
        encoding="utf-8",
    )
    acessos = []
    horario = [1000.0]
    monkeypatch.setattr(site_verifier.clock, "time", lambda: horario[0])
    monkeypatch.setattr(site_verifier.clock, "sleep", lambda secs: horario.__setitem__(0, horario[0] + secs))

    def dns(host, port, **kwargs):
        address = "127.0.0.1" if host == "127.0.0.1" else "93.184.216.34"
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port))]

    def transporte(url, ip, timeout, user_agent):
        assert url.startswith(BASE + "/") and ip == "93.184.216.34"
        acessos.append((url, horario[0]))
        path = url.removeprefix(BASE)
        if path == "/robots.txt":
            return _Reply(200, {}, robots.encode())
        body = paginas[path]
        if isinstance(body, _Reply):
            return body
        return _Reply(200, {"content-type": "text/html"}, body.encode())

    monkeypatch.setattr(site_verifier.socket, "getaddrinfo", dns)
    return {"config_path": config, "state_path": tmp_path / "state.sqlite", "transport": transporte}, acessos


def test_lista_detalhes_e_evidencias(tmp_path, monkeypatch):
    opcoes, acessos = _fixture(tmp_path, monkeypatch)
    resultado = inventariar(BASE + "/", **opcoes)
    assert resultado["cobertura"] == "ampliada"
    assert not resultado["pendencias"]
    cedro, ipe, jatoba = resultado["empreendimentos"]
    assert [item["nome"] for item in (cedro, ipe, jatoba)] == [
        "Residencial Cedro", "Residencial Ipê", "Residencial Jatobá",
    ]
    assert cedro["endereco"] == "Rua Inventada, 12"
    assert (cedro["cidade"], cedro["uf"]) == ("Cidade de Exemplo", "SP")
    assert ipe["cidade"] is None
    assert [e["estado"] for e in cedro["etapas"].values()] == ["aprovado", "nao_iniciada", "pre_lancamento"]
    assert [e["estado"] for e in ipe["etapas"].values()] == ["licenciado", "em_execucao", "esgotado"]
    assert [e["estado"] for e in jatoba["etapas"].values()] == ["em_aprovacao", "paralisada", "em_comercializacao"]
    assert cedro["sinais"]["matterport"]["estado"] == "detectado"
    assert cedro["sinais"]["plantas_2d"]["estado"] == "detectado"
    assert cedro["sinais"]["tour_3d"]["estado"] == "nao_detectado"
    assert cedro["natureza_evidencia"] == "divulgação"
    for evidencia in (*cedro["evidencias"].values(),
                      *(item["evidencia"] for item in cedro["sinais"].values()),
                      *(e for etapa in cedro["etapas"].values() for e in etapa["evidencias"])):
        assert evidencia["url"] == cedro["url"]
        assert evidencia["trecho"] and evidencia["data"] and len(evidencia["sha256"]) == 64
        assert not any(dado in evidencia["trecho"] for dado in ("Maria", "99999", "maria@"))
    assert all(b[1] - a[1] >= 10 for a, b in zip(acessos, acessos[1:]))


def test_javascript_e_orcamento(tmp_path, monkeypatch):
    paginas = dict(PAGINAS, **{"/empreendimentos/jatoba": '<div id="app"></div><script src="/app.js"></script>'})
    opcoes, _ = _fixture(tmp_path, monkeypatch, paginas=paginas, max_pages=5)
    resultado = inventariar(BASE + "/", **opcoes)
    assert resultado["cobertura"] == "limitada"
    assert {s["estado"] for s in resultado["empreendimentos"][-1]["sinais"].values()} == {"nao_avaliavel"}
    assert any(p["motivo"] == "javascript" for p in resultado["pendencias"])
    repeticao = inventariar(BASE + "/", **opcoes)
    assert repeticao["cobertura"] == "limitada"
    assert not repeticao["empreendimentos"]
    assert repeticao["pendencias"]


def test_orcamento_parcial_e_contadores_separados(tmp_path, monkeypatch):
    opcoes, acessos = _fixture(tmp_path, monkeypatch, max_pages=3)
    titularidade = SiteVerifier(**opcoes)
    titularidade.get(BASE + "/")
    resultado = inventariar(BASE + "/", **opcoes)
    assert resultado["cobertura"] == "limitada"
    assert any(p["motivo"] == "orcamento" for p in resultado["pendencias"])
    assert len(resultado["empreendimentos"]) == 1
    assert acessos[1][1] - acessos[0][1] >= 10
    with sqlite3.connect(opcoes["state_path"]) as db:
        assert db.execute("SELECT count(*) FROM site_page_history").fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM site_inventory_page_history").fetchone() == (3,)


def test_robots_e_redirecionamento_privado(tmp_path, monkeypatch):
    paginas = dict(PAGINAS, **{
        "/empreendimentos/ipe": _Reply(302, {"location": "http://127.0.0.1/empreendimentos/ipe"}, b""),
    })
    opcoes, acessos = _fixture(tmp_path, monkeypatch, paginas=paginas,
                              robots="User-agent: *\nDisallow: /empreendimentos/cedro")
    resultado = inventariar(BASE + "/", **opcoes)
    assert resultado["cobertura"] == "limitada"
    assert {p["motivo"] for p in resultado["pendencias"]} == {"robots_disallow", "SiteBlocked"}
    assert [e["nome"] for e in resultado["empreendimentos"]] == ["Residencial Jatobá"]
    assert not any("cedro" in url or "127.0.0.1" in url for url, _ in acessos)
    bloqueado = inventariar("http://127.0.0.1/", **opcoes)
    assert not bloqueado["empreendimentos"]
    assert bloqueado["pendencias"]


@pytest.mark.parametrize("fonte_ausente", [False, True])
def test_desligado_nao_resolve_dns_nem_abre_estado(tmp_path, monkeypatch, fonte_ausente):
    opcoes, acessos = _fixture(tmp_path, monkeypatch, enabled=False)
    if fonte_ausente:
        opcoes["config_path"].write_text("[sources.site_estabelecimento]\nenabled = true\n", encoding="utf-8")

    def sem_dns(*args, **kwargs):
        raise AssertionError("Modo seco não consulta DNS")

    monkeypatch.setattr(site_verifier.socket, "getaddrinfo", sem_dns)
    resultado = inventariar(BASE + "/", **opcoes)
    assert resultado["pendencias"][0]["motivo"] == "fonte_desabilitada"
    assert acessos == []
    assert not opcoes["state_path"].exists()


def test_etapas_contexto_e_frases_sanitizadas(tmp_path, monkeypatch):
    paginas = {
        "/empreendimentos/cedro": """
            <h1>Residencial Cedro</h1>
            <p>Nosso site está em construção. Página em construção.</p>
            <p>Crédito aprovado. Financiamento aprovado. Corretor licenciado.</p>
            <p>Breve lançamento de novas unidades.</p>""",
        "/empreendimentos/ipe": """
            <h1>Residencial Ipê</h1>
            <p>Fale com o corretor João da Silva. Obras em andamento desde maio.</p>
            <a href="/tour">Corretora Maria Souza: tour 3D do apartamento modelo.</a>
            <a href="/plantas.pdf">Confira as plantas 2D pelo e-mail maria@example.test
                ou telefone (11) 99999-0000.</a>""",
        "/empreendimentos/jatoba": "<h1>Residencial Jatobá</h1><p>Pronto para morar desde junho.</p>",
        "/empreendimentos/pinheiro": "<h1>Edifício Pinheiro</h1><p>Empreendimento em obras.</p>",
    }
    opcoes, _ = _fixture(tmp_path, monkeypatch, paginas=paginas)

    def projeto(nome):
        resultado = inventariar(f"{BASE}/empreendimentos/{nome}", **opcoes)
        return resultado["empreendimentos"][0]

    cedro = projeto("cedro")
    assert cedro["etapas"]["regulatoria"]["estado"] == "nao_verificado"
    assert cedro["etapas"]["construtiva"]["estado"] == "nao_verificado"
    assert cedro["etapas"]["comercial"]["estado"] == "pre_lancamento"
    assert cedro["etapas"]["comercial"]["evidencias"][0]["trecho"] == "Breve lançamento de novas unidades."
    assert projeto("jatoba")["etapas"]["construtiva"]["estado"] == "concluida"
    assert projeto("pinheiro")["etapas"]["construtiva"]["estado"] == "em_execucao"

    ipe = projeto("ipe")
    assert ipe["etapas"]["construtiva"]["evidencias"][0]["trecho"] == "Obras em andamento desde maio."
    assert ipe["sinais"]["tour_3d"]["evidencia"]["trecho"] == "tour 3D do apartamento modelo."
    planta = ipe["sinais"]["plantas_2d"]["evidencia"]["trecho"]
    assert "Confira as plantas 2D" in planta
    assert "maria@" not in planta and "99999" not in planta
    assert all(len(item["evidencia"]["trecho"]) <= 160 for item in ipe["sinais"].values())
