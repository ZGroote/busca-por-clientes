"""Inventário de divulgação de empreendimentos em HTML público."""

import hashlib
import re
import tomllib
import unicodedata
from collections import deque
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlsplit

from ics.site_verifier import (
    ROOT,
    SiteTemporarilyUnavailable,
    SiteUnavailable,
    SiteVerificationError,
    SiteVerifier,
    _EMAIL,
    _PERSON,
    _PHONE,
    registrable_domain,
    requires_javascript,
)


_IGNORAR = {"head", "header", "footer", "nav", "aside", "script", "style", "noscript", "template", "form"}
_BLOCOS = {"h1", "p", "div", "section", "li", "dd", "dt", "address", "br", "tr"}
_NEGACAO = re.compile(r"\b(?:nao|sem|nunca)\b(?:\W+\w+){0,3}\W*$")
_LOCAL_NO_ENDERECO = re.compile(r"(?P<rua>.+?)\s+[-–]\s+(?P<cidade>[^/]+?)/(?P<uf>[A-Z]{2})$")
_FRASES = re.compile(r"(?<=[.!?;])\s+")
_CONTATO_PESSOAL = re.compile(
    r"\b(?:corretor(?:a)?|consultor(?:a)?|responsavel|contato|fale com|atendido por)\b"
)
_NOME_POSSIVEL = re.compile(r"\b[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+\s+(?:(?:de|da|do|dos|das)\s+)?"
                            r"[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+\b")
_ROTAS_CONTATO = {"contato", "fale-conosco", "faleconosco", "contact", "contact-us"}


def _normalizar(value):
    return "".join(
        c for c in unicodedata.normalize("NFKD", value.lower()) if not unicodedata.combining(c)
    )


def _limpar(value):
    value = _PERSON.sub("", _PHONE.sub("", _EMAIL.sub("", value)))
    return " ".join(value.split())[:240]


class _Pagina(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.ignorados = []
        self.links = []
        self.links_rodape = []
        self.recursos = []
        self.rotulos = []
        self.link_texto = None
        self.textos = []
        self.partes = []
        self.titulo = ""
        self.em_h1 = False
        self.endereco = {}
        self.campo = None
        self.tem_script = False
        self.feed(html)
        self.close()
        self._bloco()

    def _bloco(self):
        if self.partes:
            texto = " ".join(" ".join(self.partes).split())
            if texto:
                self.textos.append(texto)
                if self.em_h1 and not self.titulo:
                    self.titulo = texto
            self.partes.clear()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tem_script |= tag == "script"
        if tag in _IGNORAR:
            self._bloco()
            self.ignorados.append(tag)
        if tag == "a" and attrs.get("href") and not set(self.ignorados) - {"header", "nav"}:
            self.links.append(attrs["href"])
        if tag == "a" and attrs.get("href") and self.ignorados == ["footer"]:
            self.links_rodape.append(attrs["href"])
        if self.ignorados:
            return
        if tag in _BLOCOS:
            self._bloco()
        if tag == "h1":
            self.em_h1 = True
        if tag in {"a", "iframe"}:
            recurso = attrs.get("href" if tag == "a" else "src")
            if recurso and not recurso.startswith(("#", "mailto:", "tel:", "javascript:")):
                self.recursos.append(recurso)
                self.rotulos.append(attrs.get("title") or "")
                if tag == "a":
                    self.link_texto = []
        if tag == "img" and attrs.get("src"):
            self.rotulos.append(attrs.get("alt") or "")
        prop = attrs.get("itemprop")
        if prop in {"streetAddress", "addressLocality", "addressRegion"}:
            if attrs.get("content"):
                self.endereco.setdefault(prop, attrs["content"])
            elif tag not in {"meta", "link", "img", "input", "br"}:
                self.campo = (tag, prop)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.ignorados:
            if tag == self.ignorados[-1]:
                self.ignorados.pop()
            return
        if tag in _BLOCOS:
            self._bloco()
        if tag == "h1":
            self.em_h1 = False
        if tag == "a" and self.link_texto is not None:
            self.rotulos.append(" ".join(self.link_texto))
            self.link_texto = None
        if self.campo and self.campo[0] == tag:
            self.campo = None

    def handle_data(self, data):
        if not self.ignorados:
            self.partes.append(data)
            if self.link_texto is not None:
                self.link_texto.append(data)
            if self.campo and data.strip():
                self.endereco.setdefault(self.campo[1], data.strip())


def _expressao(termo):
    return re.compile(r"(?<!\w)" + re.escape(_normalizar(termo)) + r"(?!\w)")


def _frases(textos):
    for texto in textos:
        limpo = _PHONE.sub("", _EMAIL.sub("", texto))
        yield from (frase.strip() for frase in _FRASES.split(limpo) if frase.strip())


def _trecho(frase, termo):
    # Um rótulo de contato pode anteceder uma frase útil. Sem delimitação
    # confiável, conserva-se somente a expressão configurada que foi encontrada.
    for parte in (frase, *frase.split(":")):
        normalizada = _normalizar(parte)
        if (_expressao(termo).search(normalizada) and not _CONTATO_PESSOAL.search(normalizada)
                and not _NOME_POSSIVEL.search(parte)):
            parte = " ".join(parte.split())
            if len(parte) <= 160:
                return parte
            posicao = _expressao(termo).search(_normalizar(parte)).start()
            return parte[max(0, posicao - 60):max(0, posicao - 60) + 160].strip()
    return termo[:160]


def _etapas(textos, regras, exclusoes, evidencia):
    resultado = {}
    for dimensao, etapas in regras.items():
        achados = {}
        for frase in textos:
            texto = _normalizar(frase)
            for etapa, termos in etapas.items():
                if any(_expressao(contexto).search(texto) for contexto in exclusoes.get(etapa, [])):
                    continue
                termo = next((termo for termo in termos if any(
                    not _NEGACAO.search(texto[:match.start()])
                    for match in _expressao(termo).finditer(texto)
                )), None)
                if termo:
                    achados[etapa] = evidencia(_trecho(frase, termo))
                    # Prioridade local tira o falso positivo de expressões sobrepostas.
                    break
        resultado[dimensao] = {
            "estado": next(iter(achados)) if len(achados) == 1 else "nao_verificado",
            "evidencias": list(achados.values()),
        }
    return resultado


def _url(base, href):
    try:
        url = urldefrag(urljoin(base, href)).url
        return url, SiteVerifier.validate_url(url)
    except (TypeError, ValueError):
        return None, None


def _extrair(pagina, url, corpo, data, regras, javascript):
    sha256 = hashlib.sha256(corpo).hexdigest()

    def evidencia(trecho):
        return {"url": url, "trecho": trecho[:160], "data": data, "sha256": sha256,
                "versao_extrator": "inventario-v1"}

    nome = _limpar(pagina.titulo) or None
    local = {}
    for campo, prop, rotulo in (
        ("endereco", "streetAddress", "endereço"),
        ("cidade", "addressLocality", "cidade"),
        ("uf", "addressRegion", "uf"),
    ):
        valor = pagina.endereco.get(prop)
        if not valor:
            for texto in pagina.textos:
                chave, sep, encontrado = texto.partition(":")
                if sep and _normalizar(chave.strip()) == _normalizar(rotulo):
                    valor = encontrado
                    break
        local[campo] = _limpar(valor or "") or None
    if local["endereco"] and (localidade := _LOCAL_NO_ENDERECO.fullmatch(local["endereco"])):
        local["endereco"] = localidade["rua"]
        local["cidade"] = local["cidade"] or localidade["cidade"]
        local["uf"] = local["uf"] or localidade["uf"]
    etapas = _etapas(list(_frases(pagina.textos)), regras["etapas"], regras["exclusoes_etapas"], evidencia)
    sinais = {}
    rotulos = list(_frases(pagina.rotulos))
    hosts = {parsed.hostname for recurso in pagina.recursos if recurso
             for _, parsed in [_url(url, recurso)] if parsed}
    for sinal, opcoes in regras["sinais"].items():
        achado = next((host for host in opcoes.get("hosts", []) if host in hosts), None)
        if not achado:
            achado = next((_trecho(rotulo, termo) for termo in opcoes.get("texto", []) for rotulo in rotulos
                           if _expressao(termo).search(_normalizar(rotulo))), None)
        estado = "detectado" if achado else "nao_avaliavel" if javascript else "nao_detectado"
        sinais[sinal] = {
            "estado": estado,
            "evidencia": evidencia(achado or ("página depende de JavaScript" if javascript else "<html>")),
        }
    return {
        "nome": nome, "url": url, **local, "natureza_evidencia": "divulgação",
        "etapas": etapas, "sinais": sinais,
        "evidencias": {campo: evidencia(valor) for campo, valor in {"nome": nome, **local}.items() if valor},
    }


def inventariar(url, *, config_path=ROOT / "config/sources.toml",
                regras_path=ROOT / "config/construtoras.toml", ao_ler=None, **transporte):
    """Explora links explícitos de projeto, com o orçamento independente da fonte."""
    verifier = SiteVerifier(config_path=config_path, source="site_inventario", **transporte)
    resultado = {"cobertura": "limitada", "empreendimentos": [], "pendencias": []}
    if not verifier.enabled:
        resultado["pendencias"].append({"url": url, "motivo": "fonte_desabilitada"})
        return resultado
    with Path(regras_path).open("rb") as file:
        regras = tomllib.load(file)
    colecoes = set(regras["navegacao"]["colecoes"])
    reservados = set(regras["navegacao"]["reservados"])
    url, inicial = _url("", url)
    if inicial is None:
        resultado["pendencias"].append({"motivo": "url_invalida"})
        return resultado
    dominio = registrable_domain(inicial.hostname)
    fila = deque([url])
    vistos = {url}
    lidos = set()
    motivo_pendentes = "orcamento"

    def tipo(parsed):
        partes = parsed.path.strip("/").lower().split("/")
        if partes[-1] in colecoes:
            return "lista"
        if len(partes) >= 2 and partes[-2] in colecoes and partes[-1] not in reservados:
            return "projeto"
        return None

    def contato(parsed):
        return ao_ler is not None and parsed.path.rstrip("/").lower().rsplit("/", 1)[-1] in _ROTAS_CONTATO

    for _ in range(verifier.max_pages):
        if not fila:
            break
        alvo = fila.popleft()
        if alvo in lidos:
            continue
        try:
            if motivo := verifier.robots_block_reason(alvo):
                resultado["pendencias"].append({"url": alvo, "motivo": motivo})
                if motivo != "robots_disallow":
                    motivo_pendentes = motivo
                    break
                continue
            resposta = verifier.get(alvo, same_domain=True)
            corpo = verifier.decompress(resposta.body, resposta.headers.get("content-encoding"),
                                        verifier.max_decompressed_bytes)
            if not 200 <= resposta.status < 300 or (
                "html" not in resposta.headers.get("content-type", "").lower()
                and not corpo.lstrip().startswith(b"<")
            ):
                raise SiteUnavailable("Página indisponível")
        except (SiteVerificationError, ValueError) as erro:
            motivo = getattr(erro, "reason_code", None) or type(erro).__name__
            resultado["pendencias"].append({"url": alvo, "motivo": motivo})
            if motivo in {"http_bloqueado", "robots_bloqueado", "robots_indisponivel"} or isinstance(
                erro, SiteTemporarilyUnavailable
            ):
                motivo_pendentes = motivo
                break
            continue
        final = resposta.url
        if final in lidos:
            continue
        lidos.update((alvo, final))
        if ao_ler is not None:
            ao_ler(final, corpo)
        html = corpo.decode("utf-8", "replace")
        pagina = _Pagina(html)
        javascript = requires_javascript(html) or (
            pagina.tem_script and not pagina.recursos and not any(
                texto != pagina.titulo for texto in pagina.textos
            )
        )
        if javascript:
            resultado["pendencias"].append({"url": final, "motivo": "javascript"})
        if tipo(urlsplit(final)) == "projeto":
            if pagina.titulo or javascript:
                resultado["empreendimentos"].append(
                    _extrair(pagina, final, corpo, datetime.now(UTC).isoformat(), regras, javascript)
                )
            else:
                resultado["pendencias"].append({"url": final, "motivo": "projeto_nao_identificado"})
        elif tipo(urlsplit(alvo)) == "projeto":
            resultado["pendencias"].append({"url": alvo, "motivo": "projeto_redirecionado"})
        for href in pagina.links:
            link, parsed = _url(final, href)
            if parsed and link not in vistos and tipo(parsed):
                vistos.add(link)
                if registrable_domain(parsed.hostname) == dominio:
                    fila.append(link)
                elif tipo(parsed) == "projeto":
                    resultado["pendencias"].append({"url": link, "motivo": "outro_dominio"})
        for href in (*pagina.links, *pagina.links_rodape):
            link, parsed = _url(final, href)
            if parsed and link not in vistos and contato(parsed) and registrable_domain(parsed.hostname) == dominio:
                vistos.add(link)
                fila.append(link)
    resultado["pendencias"].extend({"url": alvo, "motivo": motivo_pendentes} for alvo in fila if alvo not in lidos)
    if resultado["empreendimentos"] and not resultado["pendencias"]:
        resultado["cobertura"] = "ampliada"
    return resultado
