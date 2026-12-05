import pytest
import csv
import gzip
import hashlib
import json
import socket
from types import SimpleNamespace

from ics import site_verifier
from ics.construtoras.canais import extrair_canais
from ics.construtoras.piloto import amostrar, executar
from ics.construtoras import supressao as modulo_supressao
from ics.construtoras.supressao import Supressao
from ics.site_verifier import _Reply


CNPJ = "11222333000181"
OUTRO = "12345678000195"


class Storage:
    config = SimpleNamespace(cold_remote="crypt:fixture")

    def __init__(self):
        self.objetos = {}
        self.falha_para = None

    def put(self, corpo, *, group, reproducible):
        if group.startswith("evidencia/site_html") and self.falha_para:
            if self.falha_para in gzip.decompress(corpo):
                raise OSError("Fixture de armazenamento indisponível")
        ref = hashlib.sha256(corpo).hexdigest()
        self.objetos[ref] = corpo
        return ref

    def get(self, ref, *, local_only):
        return self.objetos[ref]

    def pack(self, grupo):
        return [grupo]

    def upload_pending(self, *, group_name):
        return {"failed": [], "verified": [group_name]}

    def expire_group(self, grupo, *, motivo):
        return []


def _fixture(tmp_path, monkeypatch, *, empresas=None, habilitado=True):
    empresas = empresas or [(CNPJ, "2062", "São Carlos", "01")]
    config = tmp_path / "sources.toml"
    config.write_text("".join(
        f"[sources.{fonte}]\nenabled = {str(habilitado).lower()}\nmax_pages = 8\n"
        for fonte in ("site_estabelecimento", "site_inventario")
    ), encoding="utf-8")
    universo = tmp_path / "universo.jsonl"
    universo.write_text("".join(json.dumps({
        "cnpj": cnpj, "natureza_juridica": natureza, "porte": porte, "uf_sede": "MG",
        "municipio": "9999", "tipo": "matriz", "razao_social": "Edificações Modelo Ltda.",
    }) + "\n" for cnpj, natureza, _, porte in empresas), encoding="utf-8")
    candidatos = tmp_path / "sites.csv"
    with candidatos.open("w", newline="", encoding="utf-8") as arquivo:
        writer = csv.writer(arquivo)
        writer.writerow(("cnpj", "url", "cidade_piloto"))
        for cnpj, _, cidade, _ in empresas:
            writer.writerow((cnpj, f"https://obra{cnpj}.example/", cidade))

    segredo = tmp_path / "chave"
    segredo.write_bytes(b"somente-uma-chave-sintetica")
    supressao = Supressao(tmp_path / "supressao.sqlite3", segredo)
    supressao.registrar(tipo="cnpj", valor="90000000000199", escopo="contato",
                       data_pedido="2026-12-04", referencia="pedido-fixture")
    acessos = []
    sem_titularidade = set()
    storage = Storage()
    hora = [1000.0]
    monkeypatch.setattr(site_verifier.clock, "time", lambda: hora[0])
    monkeypatch.setattr(site_verifier.clock, "sleep", lambda s: hora.__setitem__(0, hora[0] + s))
    monkeypatch.setattr(site_verifier.socket, "getaddrinfo", lambda host, port, **kwargs: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))
    ])

    def transporte(url, ip, timeout, agente):
        acessos.append(url)
        host, _, path = url.removeprefix("https://").partition("/")
        cnpj = host.removeprefix("obra").removesuffix(".example")
        if path == "robots.txt":
            return _Reply(404, {}, b"")
        if path == "":
            cnpj_html = f"CNPJ: {cnpj}" if cnpj not in sem_titularidade else ""
            html = f"""<h1>Edificações Modelo</h1><footer>{cnpj_html}
                <p><a href="/contato">Contato</a></p></footer>
                <a href="/empreendimentos/cedro">Residencial Cedro</a>"""
        elif path == "contato":
            html = f"""<h1>Contato</h1>
                <p><a href="mailto:comercial@{host}">Vendas</a></p>
                <p><a href="mailto:joao.silva@{host}">E-mail</a></p>
                <p><a href="mailto:contato@outra.example">Outro domínio</a></p>
                <p>Corretor João da Silva <a href="tel:+5511987654321">Telefone</a></p>
                <footer><p><a href="tel:+551133335555">Central</a></p></footer>
                <form action="/contato"><input type="email"><textarea></textarea></form>"""
        else:
            html = f"<h1>Residencial Cedro</h1><p>Obras em andamento #{cnpj}</p>"
        return _Reply(200, {"content-type": "text/html"}, html.encode())

    opcoes = dict(config=config, estado=tmp_path / "fetch.sqlite3", supressao=supressao,
                  transporte=transporte, storage=storage)
    return universo, candidatos, tmp_path / "saida", opcoes, acessos, sem_titularidade


def _resultados(pasta):
    return [json.loads(linha) for linha in (pasta / "resultados.jsonl").read_text(encoding="utf-8").splitlines()]


def test_desligado_e_amostra_deterministica(tmp_path, monkeypatch):
    empresas = [(CNPJ, "2062", "São Carlos", "01"), (OUTRO, "2062", "São Paulo", "03")]
    universo, candidatos, pasta, opcoes, acessos, _ = _fixture(tmp_path, monkeypatch, empresas=empresas, habilitado=False)
    amostra = amostrar(universo, candidatos, por_estrato=1, semente=33)
    assert amostra == amostrar(universo, candidatos, por_estrato=1, semente=33)
    assert {a["cidade_piloto"] for a in amostra} == {"São Carlos", "São Paulo"}
    assert executar(universo, candidatos, pasta, **opcoes) == (2, 0)
    assert acessos == []
    assert not opcoes["estado"].exists()
    assert all(r["site"]["motivo"] == "fonte_desabilitada" and not r["canais"] for r in _resultados(pasta))
    relatorio = (pasta / "cobertura.md").read_text(encoding="utf-8")
    assert relatorio.count("licenciamento aberto parcial") == 3
    assert "Ribeirão Preto" in relatorio
    assert (pasta / "gabarito.csv").exists()


def test_titularidade_inventario_e_canais_corporativos(tmp_path, monkeypatch):
    universo, candidatos, pasta, opcoes, acessos, _ = _fixture(tmp_path, monkeypatch)
    assert executar(universo, candidatos, pasta, **opcoes) == (1, 0)
    registro, = _resultados(pasta)
    assert registro["site"]["titularidade"] == "confirmado"
    assert registro["empreendimentos"][0]["nome"] == "Residencial Cedro"
    evidencia = registro["empreendimentos"][0]["etapas"]["construtiva"]["evidencias"][0]
    guarda = next(p for p in registro["site"]["html_inventario"]["paginas"] if p["sha256"] == evidencia["sha256"])
    assert hashlib.sha256(gzip.decompress(opcoes["storage"].objetos[guarda["ref"]])).hexdigest() == evidencia["sha256"]
    assert registro["empresa"]["municipio_sede"] == "9999"
    assert registro["sede_indica_local_da_obra"] is False
    dominio = f"obra{CNPJ}.example"
    assert {(c["tipo"], c["valor"]) for c in registro["canais"]} == {
        ("email", f"comercial@{dominio}"), ("telefone", "+551133335555"),
        ("formulario", f"https://{dominio}/contato"),
    }
    assert acessos.count(f"https://{dominio}/contato") == 2


def test_mei_natureza_desconhecida_e_titularidade_nao_verificada(tmp_path, monkeypatch):
    empresas = [(CNPJ, "2135", "São Carlos", "01"), (OUTRO, None, "São Paulo", "03"),
                ("11000000000100", "2062", "Ribeirão Preto", "05")]
    universo, candidatos, pasta, opcoes, _, sem_titularidade = _fixture(tmp_path, monkeypatch, empresas=empresas)
    sem_titularidade.add("11000000000100")
    assert executar(universo, candidatos, pasta, **opcoes) == (3, 0)
    registros = {r["empresa"]["cnpj"]: r for r in _resultados(pasta)}
    assert registros[CNPJ]["empresa"]["mei_ou_empresario_individual"]
    assert registros[CNPJ]["empresa"]["razao_social"] is None
    assert registros["11000000000100"]["site"]["motivo"] == "titularidade_nao_verificada"
    assert all(not r["canais"] for r in registros.values())


def test_supressao_e_retomada(tmp_path, monkeypatch):
    universo, candidatos, pasta, opcoes, acessos, _ = _fixture(tmp_path, monkeypatch)
    supressao = opcoes["supressao"]
    assert executar(universo, candidatos, pasta, **opcoes) == (1, 0)
    total = len(acessos)
    supressao.registrar(tipo="telefone", valor="(11) 3333-5555", escopo="contato",
                       data_pedido="2026-12-04", referencia="pedido-fixture")
    assert executar(universo, candidatos, pasta, **opcoes) == (1, 0)
    assert len(_resultados(pasta)[0]["canais"]) == 2
    assert len(acessos) == total
    supressao.registrar(tipo="dominio", valor=f"obra{CNPJ}.example", escopo="tudo",
                       data_pedido="2026-12-04", referencia="pedido-fixture")
    assert executar(universo, candidatos, pasta / "dominio-suprimido", **opcoes) == (1, 0)
    assert len(acessos) == total
    supressao.registrar(tipo="raiz", valor=CNPJ[:8], escopo="tudo", data_pedido="2026-12-04",
                       referencia="pedido-fixture")
    assert supressao.suprimido(cnpj=CNPJ) == "tudo"
    assert executar(universo, candidatos, pasta, **opcoes) == (1, 0)
    anterior, = _resultados(pasta)
    assert not anterior["canais"] and not anterior["empreendimentos"]
    assert executar(universo, candidatos, pasta / "nova-coleta", **opcoes) == (1, 0)
    assert len(acessos) == total
    supressao.segredo.unlink()
    assert supressao.suprimido(cnpj=CNPJ) == "contato"
    assert executar(universo, candidatos, pasta / "sem-segredo", **opcoes) == (1, 0)
    assert not _resultados(pasta / "sem-segredo")[0]["canais"]


def test_falha_de_armazenamento_nao_publica_e_e_retentada(tmp_path, monkeypatch):
    empresas = [(CNPJ, "2062", "São Carlos", "01"), (OUTRO, "2062", "São Paulo", "03")]
    universo, candidatos, pasta, opcoes, acessos, _ = _fixture(tmp_path, monkeypatch, empresas=empresas)
    opcoes["storage"].falha_para = f"#{CNPJ}".encode()
    assert executar(universo, candidatos, pasta, **opcoes) == (1, 1)
    assert [r["empresa"]["cnpj"] for r in _resultados(pasta)] == [OUTRO]
    assert "FalhaArmazenamento" in (pasta / "revisao.csv").read_text(encoding="utf-8")
    opcoes["storage"].falha_para = None
    acessos.clear()
    assert executar(universo, candidatos, pasta, **opcoes) == (2, 0)
    assert all(OUTRO not in url for url in acessos)


def test_telefones_pessoais_no_rodape_cartao_e_rotulo():
    corpo = """<footer><div>João da Silva</div>
        <div><a href="tel:+5516999990000">WhatsApp</a></div></footer>
        <div><div>Corretora</div><div><a href="tel:+5516999990001">Telefone</a></div></div>
        <p><a href="tel:+5516999990002" aria-label="WhatsApp de Ana">WhatsApp</a></p>
        <p><a href="https://wa.me/5516999990003">Ana: (16) 99999-0003</a></p>
        <p><a href="tel:+551633335555">Central de atendimento</a></p>""".encode()
    canais = extrair_canais([("https://obra.example/contato", corpo)], dominio="obra.example", data="2026-12-04")
    assert {item["valor"] for item in canais} == {"+551633335555"}


def test_inicializa_lista_vazia_sem_criar_segredo(tmp_path):
    caminho, segredo = tmp_path / "supressao.sqlite3", tmp_path / "chave"
    lista = Supressao(caminho, segredo)
    assert lista.suprimido(cnpj=CNPJ) == "contato"
    assert not caminho.exists()
    modulo_supressao.main(["inicializar", "--lista", str(caminho)])
    assert caminho.exists() and not segredo.exists()
    assert lista.suprimido(cnpj=CNPJ) == "contato"
    segredo.write_bytes(b"chave-sintetica")
    assert lista.suprimido(cnpj=CNPJ) is None
    lista.registrar(tipo="cnpj", valor=CNPJ, escopo="tudo",
                    data_pedido="2026-12-04", referencia="pedido-fixture")
    modulo_supressao.main(["inicializar", "--lista", str(caminho)])
    assert lista.suprimido(cnpj=CNPJ) == "tudo"


@pytest.mark.parametrize("html", [
    "<table><tr><td>Pedro Alves</td></tr><tr><td><a href='tel:+5516999990002'>ligar</a></td></tr></table>",
    "<ul><li>Pedro Alves</li><li><a href='tel:+5516999990002'>ligar</a></li></ul>",
])
def test_telefone_sob_nome_em_tabela_ou_lista_nao_e_guardado(html):
    from ics.construtoras.canais import extrair_canais

    assert extrair_canais([("https://inventada.com.br/", html.encode())], dominio="inventada.com.br", data="d") == []
