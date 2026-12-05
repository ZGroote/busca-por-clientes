"""Extração passiva de canais corporativos de páginas verificadas."""

import re
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit

from ics.site_verifier import SiteVerifier, _EMAIL, _PHONE, registrable_domain


_GENERICOS = {"contato", "comercial", "vendas", "atendimento", "sac", "relacionamento", "faleconosco"}
_CONTATO = re.compile(r"(?i)(?:^|[\W_])(?:contato|fale[-_ ]?conosco|contact)(?:$|[\W_])")
_PESSOA = re.compile(r"(?i)\b(?:corretor(?:a)?|consultor(?:a)?|responsável|fale com|atendido por)\b")
_NOME = re.compile(r"\b[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+\s+(?:(?:de|da|do|dos|das)\s+)?[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]+\b")
_CONTENEDORES = {"footer", "address", "article", "section", "table", "ul"}
_CARTAO = re.compile(r"(?i)(?:^|[\W_])(?:card|cart[aã]o|vcard)(?:$|[\W_])")
_ROTULO_TELEFONE = {
    "a", "ao", "atendimento", "central", "comercial", "com", "contato", "da", "de", "do",
    "equipe", "fale", "ligação", "ligar", "ligue", "nosso", "recepção", "sac",
    "tel", "telefone", "vendas", "whatsapp", "conosco",
}
_HOSTS_WHATSAPP = {"wa.me", "api.whatsapp.com", "web.whatsapp.com", "whatsapp.com", "www.whatsapp.com"}
_BLOCOS = {"p", "li", "div", "section", "footer", "address", "tr", "br"}
_OCULTOS = {"script", "style", "template", "noscript"}
_VAZIOS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class _Pagina(HTMLParser):
    def __init__(self, html, url):
        super().__init__()
        self.pilha = []
        self.contato = bool(_CONTATO.search(urlsplit(url).path))
        self.blocos = []
        self.textos = []
        self.telefones = []
        self.rotulo_telefonico = None
        self.rotulos_telefonicos = []
        self.emails = []
        self.formularios = []
        self.formulario = None
        self.feed(html)
        self.close()
        self._bloco()

    def _bloco(self):
        proximos = [texto for tag, _, texto, _ in self.pilha if tag == "div"][-2:]
        escopos = [texto for _, _, texto, agrupar in self.pilha if agrupar] + proximos
        self.blocos.append((" ".join(self.textos), self.telefones, self.contato or any(
            contato for _, contato, _, _ in self.pilha
        ), escopos, self.rotulos_telefonicos))
        self.textos = []
        self.telefones = []
        self.rotulos_telefonicos = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in _BLOCOS:
            self._bloco()
        if tag not in _VAZIOS:
            identificador = " ".join(attrs.get(chave) or "" for chave in ("id", "class"))
            self.pilha.append((tag, tag in {"footer", "address"} or bool(_CONTATO.search(identificador)),
                               [], tag in _CONTENEDORES or bool(_CARTAO.search(identificador))))
        if any(tag in _OCULTOS for tag, *_ in self.pilha):
            return
        if tag == "a":
            href = unquote(attrs.get("href") or "").strip()
            try:
                host = urlsplit(href).hostname
            except ValueError:
                host = None
            rotulo = " ".join(attrs.get(key) or "" for key in ("title", "aria-label"))
            self.textos.append(rotulo)
            if href.lower().startswith("mailto:"):
                self.emails.append(href[7:].split("?", 1)[0])
            elif href.lower().startswith(("tel:", "whatsapp:")) or host in _HOSTS_WHATSAPP:
                if href.lower().startswith("tel:"):
                    self.telefones.append(href[4:])
                self.rotulo_telefonico = [rotulo]
                self.rotulos_telefonicos.append(self.rotulo_telefonico)
        if tag == "form":
            self.formulario = (attrs.get("action") or "", set())
        elif self.formulario is not None:
            if tag == "textarea":
                self.formulario[1].add("mensagem")
            if tag == "input":
                self.formulario[1].add((attrs.get("type") or "").lower())

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VAZIOS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in _BLOCOS:
            self._bloco()
        if tag == "a":
            self.rotulo_telefonico = None
        if tag == "form" and self.formulario:
            self.formularios.append(self.formulario)
            self.formulario = None
        for i in range(len(self.pilha) - 1, -1, -1):
            if self.pilha[i][0] == tag:
                del self.pilha[i:]
                break

    def handle_data(self, data):
        if not any(tag in _OCULTOS for tag, *_ in self.pilha):
            self.textos.append(data)
            for tag, _, texto, agrupar in self.pilha:
                if tag == "div" or agrupar:
                    texto.append(data)
            if self.rotulo_telefonico is not None:
                self.rotulo_telefonico.append(data)


def _pessoal(texto):
    return _PESSOA.search(texto) or _NOME.search(texto)


def extrair_canais(paginas, *, dominio, data):
    """Recebe pares (URL, HTML descomprimido), sem buscar recursos adicionais."""
    encontrados = {}
    for url, corpo in paginas:
        parsed = SiteVerifier.validate_url(url)
        if registrable_domain(parsed.hostname) != dominio:
            continue
        pagina = _Pagina(corpo.decode("utf-8", "replace"), url)
        url = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))

        def guardar(tipo, valor):
            encontrados.setdefault((tipo, valor), {"tipo": tipo, "valor": valor, "url": url, "data": data})

        for texto, telefones, contato, escopos, rotulos in pagina.blocos:
            pagina.emails.extend(_EMAIL.findall(texto))
            if not telefones and not contato:
                continue
            if (_pessoal(texto) or any(_pessoal(" ".join(partes)) for partes in escopos)
                    or any(set(re.findall(r"[^\W\d_]+", " ".join(rotulo).casefold())) - _ROTULO_TELEFONE
                           for rotulo in rotulos)):
                continue
            for telefone in [*telefones, *(_PHONE.findall(texto) if contato else [])]:
                numero = re.sub(r"[^0-9]", "", telefone)
                if len(numero) in {12, 13} and numero.startswith("55"):
                    numero = numero[2:]
                if len(numero) in {10, 11}:
                    guardar("telefone", "+55" + numero)
        for email in pagina.emails:
            if not _EMAIL.fullmatch(email):
                continue
            local, host = email.lower().split("@")
            if local in _GENERICOS and host == dominio:
                guardar("email", email.lower())
        for acao, campos in pagina.formularios:
            try:
                alvo = SiteVerifier.validate_url(urljoin(url, acao))
            except ValueError:
                continue
            if ("password" not in campos and "mensagem" in campos
                    and ("email" in campos or pagina.contato or _CONTATO.search(alvo.path))
                    and registrable_domain(alvo.hostname) == dominio):
                guardar("formulario", url)
    return list(encontrados.values())
