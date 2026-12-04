"""Verificação conservadora e auditável de sites candidatos."""

from __future__ import annotations

import gzip
import hashlib
import http.client
import ipaddress
import json
import os
import time as clock
import re
import socket
import sqlite3
import ssl
import tomllib
import uuid
import zlib
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from threading import Timer
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

from ics.importers.cnpj import load_public_suffixes, registrable_domain as _registrable_domain
from ics.storage import StorageConfig, StorageManager

ROOT = Path(__file__).resolve().parents[1]
PSL = ROOT / "config" / "public_suffix_list.dat"
MAX_DECOMPRESSED = 2 * 1024 * 1024
MAX_WIRE = 16 * 1024 * 1024
EXTRACTOR = "site-v3-adr012-emenda4"
SOURCE = "site_estabelecimento"
_CONTACT = re.compile(r"(?i)\b(?:desenvolvido|feito|criado|powered)\s+(?:por|by)\b")
_INTERMEDIARY = re.compile(r"(?i)\b(?:pagamento|processado\s+por|intermediado\s+por|marketplace|parceir[oa]|partner|vendido\s+e\s+entregue\s+por|hospedado\s+por|pagseguro|mercado\s*pago|paypal|stripe|pagar\.me|adyen)\b")
_CNPJ_LABEL = re.compile(r"(?i)\b(?:CNPJ(?:\s*/\s*MF)?|raz[aã]o\s+social)\b")
_CNPJ = re.compile(r"(?<![A-Z0-9])[A-Z0-9]{2}[.\s]?[A-Z0-9]{3}[.\s]?[A-Z0-9]{3}/?[A-Z0-9]{4}-?[0-9]{2}(?![A-Z0-9])", re.I)
_EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
_PHONE = re.compile(r"(?<!\w)(?:\+?\d{1,3}[ .()-]*)?(?:\(?\d{2,3}\)?[ .()-]*)?\d{4,5}[ .-]?\d{4}(?!\w)")
_PERSON = re.compile(r"(?i)\b(?:contato|respons[aá]vel|fale com)\s+[A-ZÀ-Ý][a-zà-ÿ]+(?:\s+[A-ZÀ-Ý][a-zà-ÿ]+){0,2}")
_CEP = re.compile(r"(?<!\d)\d{5}-?\d{3}(?!\d)")
_NUMBER = re.compile(r"(?i)(?:\b(?:n(?:[º°o.]|ú?mero)?|n[uú]mero)\s*[:#.-]?\s*|,\s*)(\d+[A-Z]?)\b")
_JS_PROMPT = re.compile(r"(?is)(?:ative|habilite|enable|activate|turn\s+on).{0,60}javascript|javascript.{0,60}(?:necess[aá]rio|required|enabled|habilitado)")
SITE_PLATFORMS = ROOT / "config" / "site_platforms.toml"
PROTOCOLS = ROOT / "config" / "protocolos.toml"
DISTINCTIVE_NAMES = ROOT / "config" / "nome_distintivo.toml"
SEGMENTS = ROOT / "config" / "segmentos.toml"


def _configured(path, source=SOURCE):
    defaults = {"enabled": False, "max_pages": 3, "min_interval_s": 10, "timeout_s": 20,
                "max_decompressed_bytes": MAX_DECOMPRESSED, "max_redirects": 3,
                "janela_orcamento_dias": 30, "user_agent": "ICS/0.0.1"}
    try:
        with Path(path).open("rb") as file:
            config = tomllib.load(file)["sources"][source]
    except (OSError, KeyError, TypeError, UnicodeError, tomllib.TOMLDecodeError):
        return defaults
    if not isinstance(config, dict):
        return defaults
    result = dict(defaults)
    for name in ("max_pages", "timeout_s", "max_decompressed_bytes", "max_redirects"):
        value = config.get(name)
        if isinstance(value, int) and not isinstance(value, bool) and value >= (0 if name == "max_redirects" else 1):
            result[name] = value
    value = config.get("janela_orcamento_dias")
    if isinstance(value, int) and not isinstance(value, bool) and value >= 1:
        result["janela_orcamento_dias"] = value
    value = config.get("min_interval_s")
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
        result["min_interval_s"] = value
    if isinstance(config.get("user_agent"), str) and config["user_agent"].strip():
        result["user_agent"] = config["user_agent"]
    result["enabled"] = config.get("enabled") is True
    return result


class SiteVerificationError(RuntimeError):
    """Falha tipada ao verificar o candidato."""


class SiteTimeout(SiteVerificationError):
    pass


class SiteDNSNotFound(SiteVerificationError):
    pass


class SiteBlocked(SiteVerificationError):
    def __init__(self, message, *, reason_code=None):
        self.reason_code = reason_code
        super().__init__(message)


class SiteTooLarge(SiteVerificationError):
    pass


class SiteUnavailable(SiteVerificationError):
    pass


class SiteTemporarilyUnavailable(SiteUnavailable):
    def __init__(self, message, *, retry_at=None):
        self.retry_at = retry_at
        super().__init__(message)


class JavaScriptRequired(SiteVerificationError):
    pass


def _configured_storage():
    secrets_dir = Path(os.environ.get("ICS_SECRETS_DIR", r"C:\ics\secrets"))
    config_file = secrets_dir / ".env.storage"
    if config_file.is_file():
        for line in config_file.read_text(encoding="utf-8").splitlines():
            key, separator, value = line.partition("=")
            if separator and key in {"ICS_STORAGE_ROOT", "ICS_COLD_REMOTE", "PACK_TARGET_MB",
                                     "HOT_BUDGET_BYTES", "CACHE_BUDGET_BYTES", "MIN_FREE_DISK_BYTES",
                                     "RCLONE_BIN"}:
                os.environ.setdefault(key, value)
    os.environ.setdefault("RCLONE_CONFIG", str(secrets_dir / "rclone.conf"))
    return StorageManager(StorageConfig.from_env())


def is_public_address(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
            return False
        return address.is_global and not (address.is_private or address.is_loopback or address.is_link_local
                                          or address.is_reserved or address.is_multicast or address.is_unspecified)
    except ValueError:
        return False


def resolve_public(host: str, port: int) -> list[str]:
    try:
        records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as error:
        raise SiteDNSNotFound(f"DNS inexistente: {host}") from error
    addresses = sorted({record[4][0] for record in records})
    if not addresses or any(not is_public_address(address) for address in addresses):
        raise ValueError(f"Destino privado ou reservado recusado: {host}")
    return addresses


def registrable_domain(host: str) -> str:
    host = host.rstrip(".").encode("idna").decode("ascii").lower()
    if not host or is_ip(host):
        return host
    result = _registrable_domain(host, load_public_suffixes())
    if not result:
        raise ValueError(f"Domínio sem registrável conhecido no PSL: {host}")
    return result


def is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def _valid_cnpj(value: str) -> bool:
    raw = re.sub(r"[^A-Z0-9]", "", value.upper())
    if len(raw) != 14 or not raw.isalnum():
        return False
    digits = [ord(char) - 48 for char in raw]
    for length, weights in ((12, (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)),
                            (13, (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))):
        remainder = sum(value * weight for value, weight in zip(digits[:length], weights)) % 11
        expected = 0 if remainder < 2 else 11 - remainder
        if digits[length] != expected:
            return False
    return True


def _cnpj_number(value: str) -> str:
    return "".join(char for char in value.upper() if char.isalnum())


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text = []
        self.links = []
        self._link = None
        self._hidden = 0
        self._footer = 0
        self.footer_text = []
        self.identity_text = []
        self._identity_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag.lower() == "footer":
            self._footer += 1
        if tag.lower() in {"title", "header", "h1", "h2", "h3", "h4", "h5", "h6"}:
            self._identity_depth += 1
        if tag.lower() == "a" and attrs.get("href"):
            self._link = [attrs["href"], []]
        if tag.lower() in ("script", "style", "noscript"):
            self._hidden += 1
            self._link = None

    def handle_endtag(self, tag):
        if tag.lower() == "footer" and self._footer:
            self._footer -= 1
        if tag.lower() in {"title", "header", "h1", "h2", "h3", "h4", "h5", "h6"} and self._identity_depth:
            self._identity_depth -= 1
        if tag.lower() in ("script", "style", "noscript") and self._hidden:
            self._hidden -= 1
        if tag.lower() == "a" and self._link:
            self.links.append((self._link[0], " ".join(self._link[1])))
            self._link = None

    def handle_data(self, data):
        if self._hidden:
            return
        clean = " ".join(data.split())
        if clean:
            self.text.append(clean)
            if self._identity_depth:
                self.identity_text.append(clean)
            if self._footer:
                self.footer_text.append(clean)
            if self._link is not None:
                self._link[1].append(clean)


@dataclass(frozen=True)
class PageAnalysis:
    cnpjs: set[str]
    features: set[str]
    name_cep_match: bool
    address_number: bool
    snippets: tuple[str, ...]
    links: tuple[tuple[str, str], ...]
    confirmed_features: set[str]
    visible_text: str
    protocol_features: set[str]
    confirmed_protocol_features: set[str]
    company_address_match: bool
    identity_name_match: bool
    city_match: bool


def _normalized(value):
    import unicodedata

    return "".join(char for char in unicodedata.normalize("NFKD", value).casefold()
                   if not unicodedata.combining(char) and char.isalnum())


def _normalized_street(value):
    import unicodedata

    aliases = {"r": "rua", "av": "avenida", "al": "alameda", "pca": "praca",
               "est": "estrada", "rod": "rodovia", "tv": "travessa", "trav": "travessa"}
    text = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode("ascii").lower()
    return "".join(aliases.get(word, word) for word in re.findall(r"[a-z0-9]+", text))


def _ownership_state(analysis, establishment_cnpj, *, declared_domain=False):
    cnpj = _cnpj_number(establishment_cnpj)
    if _valid_cnpj(cnpj):
        root = cnpj[:8]
        other_root = any(found[:8] != root for found in analysis.cnpjs)
        if cnpj in analysis.cnpjs:
            # um segundo CNPJ no rodapé (agência, plataforma) impede confirmar, mas não é conflito
            return ("provavel" if other_root else "confirmado"), None
        if any(found[:8] == root for found in analysis.cnpjs):
            return "provavel", "mesma_pj_outra_unidade"
        if other_root:
            return "conflitante", None
    if analysis.company_address_match:
        return "provavel", None
    if declared_domain and analysis.identity_name_match and analysis.city_match:
        return "provavel", None
    return "nao_verificado", None


def _distinctive_name_matches(names, heading, *, city, uf, segment, names_path=DISTINCTIVE_NAMES,
                              segments_path=SEGMENTS):
    import unicodedata

    def words(value):
        plain = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode("ascii").casefold()
        return re.findall(r"[a-z0-9]+", plain)

    with Path(names_path).open("rb") as source:
        config = tomllib.load(source)
    with Path(segments_path).open("rb") as source:
        segment_config = tomllib.load(source).get("segmentos", {})
    segment_name = segment_config.get(segment, {}).get("nome", "")
    excluded = {word for value in config.get("palavras_comuns", []) + config.get("palavras_de_ramo", [])
                + config.get("conectivos", [])
                + config.get("sufixos_societarios", []) for word in words(value)}
    excluded.update(words(city))
    excluded.update(words(uf))
    excluded.update(words(config.get("uf_nomes", {}).get(uf, "")))
    for word in words(segment_name):
        excluded.add(word)
        if len(word) > 3 and word.endswith("s"):
            excluded.add(word[:-1])
    headings = set(words(heading))
    return any((distinctive := [word for word in words(name) if len(word) > 1 and word not in excluded])
               and all(word in headings for word in distinctive) for name in names if name)


def _functionality_states(features, specifications, *, javascript_dependent=False):
    return {item["id"]: ("detectada" if item["id"] in features else
                          "nao_avaliavel" if javascript_dependent or not item.get("sinais") else
                          "nao_detectada") for item in specifications}


def _priority_category(url, label=""):
    priorities = {
        "contato": ("contato", "contact", "fale-conosco", "fale conosco"),
        "sobre": ("sobre", "about", "quem-somos", "quem somos"),
        "termos": ("termos", "terms", "condicoes", "conditions"),
        "privacidade": ("privacidade", "privacy", "lgpd"),
        "servicos": ("servicos", "services", "especialidades"),
        "produtos": ("produtos", "products", "catalogo", "catalog"),
    }
    value = _normalized(f"{urlsplit(url).path} {label}")
    return next((category for category, words in priorities.items()
                 if any(_normalized(word) in value for word in words)), None)


def _platforms(path=SITE_PLATFORMS):
    try:
        with Path(path).open("rb") as file:
            config = tomllib.load(file)
        return {feature: set(domains) for feature, domains in config.items()
                if feature in {"agendamento", "pedido", "loja"} and isinstance(domains, list)}
    except (OSError, ValueError) as error:
        raise ValueError("Lista de plataformas de site ausente ou inválida") from error


def _has_feature_word(value, words):
    return re.search(r"(?<!\w)(?:" + "|".join(map(re.escape, words)) + r")(?!\w)", value, re.I) is not None


def _protocols(path=PROTOCOLS):
    try:
        raw = Path(path).read_bytes()
        config = tomllib.loads(raw.decode("utf-8"))
        config["segmentos"]
    except (OSError, KeyError, UnicodeError, tomllib.TOMLDecodeError) as error:
        raise ValueError("Protocolos de site ausentes ou inválidos") from error
    return config, "sha256:" + hashlib.sha256(raw).hexdigest()


def _protocol_signal(signal, html, links, segment, common, url):
    prefix, _, value = signal.partition(":")
    lowered, needle = html.casefold(), value.casefold()
    if prefix == "comum":
        return any(_protocol_signal(item, html, links, segment, common, url)
                   for item in common.get(value, []))
    if prefix == "dominio":
        values = [href for href, _ in links]
        values.extend(re.findall(r"(?i)\b(?:href|src|action)\s*=\s*['\"]([^'\"]+)", html))
        for href in values:
            host = urlsplit(href).hostname
            if host:
                host = host.encode("idna").decode("ascii").lower()
                if host == needle or host.endswith("." + needle):
                    return True
        return False
    if prefix == "href":
        return any(needle in href.casefold() for href, _ in links)
    if prefix == "sufixo_host":
        host = (urlsplit(url).hostname or "").casefold()
        return host.endswith(needle.lstrip("."))
    if prefix == "esquema_https":
        return urlsplit(url).scheme.casefold() == "https"
    if prefix == "pdf":
        return any(".pdf" in href.casefold() and needle in href.casefold() for href, _ in links)
    if prefix == "jsonld":
        blocks = re.findall(r"(?is)<script[^>]*type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>", html)
        if value.startswith("@type="):
            expected = re.escape(value.split("=", 1)[1])
            return any(re.search(r"(?i)@type\s*[\"']?\s*:\s*[\"']?" + expected + r"\b", block)
                       for block in blocks)
        return any(needle in block.casefold() for block in blocks)
    if prefix == "iframe":
        blocks = re.findall(r"(?is)<iframe\b[^>]*>.*?</iframe>|<iframe\b[^>]*/?>", html)
        return any(needle in block.casefold() for block in blocks)
    if prefix == "script":
        blocks = re.findall(r"(?is)<script\b[^>]*>.*?</script>|<script\b[^>]*/?>", html)
        return any(needle in block.casefold() for block in blocks)
    if prefix == "meta":
        blocks = re.findall(r"(?is)<meta\b[^>]*>", html)
        return any(needle in block.casefold() for block in blocks)
    if prefix == "script_ou_meta":
        blocks = re.findall(r"(?is)<script\b[^>]*>.*?</script>|<meta\b[^>]*>", html)
        return any(needle in block.casefold() for block in blocks)
    if prefix in {"campo_form", "campo_input", "pagina_form"}:
        blocks = re.findall(r"(?is)<(?:form|input|select|textarea)\b[^>]*>", html)
        return any(needle in block.casefold() for block in blocks)
    # Os demais sinais são marcadores de integração/plugin existentes no HTML coletado.
    return needle in lowered


def _protocol_features(html, links, *, segment, url, protocols_path):
    config, version = _protocols(protocols_path)
    if segment is None:
        return set(), set(), [], version
    protocol = config.get("generico") if segment == "generico" else config["segmentos"].get(segment)
    if not isinstance(protocol, dict):
        raise ValueError(f"Segmento ausente em protocolos.toml: {segment}")
    common = config.get("sinais_comuns", {})
    features, confirmed, searched = set(), set(), []
    for item in protocol.get("funcionalidades", []):
        feature_id = item["id"]
        searched.append(feature_id)
        matches = [signal for signal in item.get("sinais", [])
                   if _protocol_signal(signal, html, links, segment, common, url)]
        if matches:
            features.add(feature_id)
            # Domain/provider and structural markup signals are deterministic matches.
            if any(signal.partition(":")[0] in {"dominio", "href", "jsonld", "script", "script_ou_meta",
                                                       "iframe", "pdf", "comum", "plugin", "esquema_https"}
                   for signal in matches):
                confirmed.add(feature_id)
    return features, confirmed, searched, version


def analyze_html(html: str, *, establishment_name: str = "", establishment_cep: str = "",
                 establishment_legal_name: str = "", establishment_street: str = "",
                 establishment_complement: str = "", establishment_city: str = "",
                 establishment_uf: str = "",
                 establishment_number: str = "", platforms_path=SITE_PLATFORMS,
                 segment=None, protocols_path=PROTOCOLS, url="") -> PageAnalysis:
    parser = _Page()
    parser.feed(html)
    lines = parser.text
    cnpjs = set()
    contexts = []
    footer_lines = set(parser.footer_text)
    for index, line in enumerate(lines):
        previous = lines[index - 1] if index else ""
        if any(pattern.search(line) or pattern.search(previous) for pattern in (_CONTACT, _INTERMEDIARY)):
            continue
        contextual = bool(_CNPJ_LABEL.search(line) or _CNPJ_LABEL.search(previous) or line in footer_lines)
        if not contextual:
            continue
        for match in _CNPJ.finditer(line):
            normalized = _cnpj_number(match.group())
            if _valid_cnpj(normalized):
                cnpjs.add(normalized)
                contexts.append(line)
    features = set()
    confirmed_features = set()
    providers = _platforms(platforms_path)
    by_registrable = {feature: {registrable_domain(domain) for domain in domains} for feature, domains in providers.items()}
    feature_words = {
        "agendamento": ("agenda", "agendar", "agendamento", "reserva", "reservar", "booking"),
        "loja": ("carrinho", "cart", "checkout", "comprar", "loja", "shop", "store"),
        "pedido": ("pedido", "pedidos", "order", "cardápio", "cardapio", "delivery", "pedir"),
    }
    for href, label in parser.links:
        host = urlsplit(href).hostname
        domain = registrable_domain(host) if host else None
        for feature, words in feature_words.items():
            if domain in by_registrable.get(feature, set()):
                confirmed_features.add(feature)
                features.add(feature)
            elif _has_feature_word(f"{urlsplit(href).path} {label}", words):
                features.add(feature)
    text = " ".join(lines)
    protocol_features, confirmed_protocol_features, _, _ = _protocol_features(
        html, parser.links, segment=segment, url=url, protocols_path=protocols_path)
    if segment is not None:
        protocol_config = _protocols(protocols_path)[0]
        protocol = (protocol_config.get("generico") if segment == "generico"
                    else protocol_config["segmentos"].get(segment, {}))
        ids = {item["id"] for item in protocol.get("funcionalidades", [])}
        for legacy, canonical in (("agendamento", "agenda"), ("loja", "loja"), ("pedido", "pedido")):
            if legacy in features and canonical in ids:
                protocol_features.add(canonical)
                if legacy in confirmed_features:
                    confirmed_protocol_features.add(canonical)
        from .tecnologias import detectar_tecnologias

        detections = detectar_tecnologias(html, {}, url).get("site_tecnologias", {}).get("valor", {}).get("tecnologias", [])
        categories = {item.get("categoria") for item in detections if item.get("estado") in {"confirmado", "provavel"}}
        for category, feature in (("agendamento", "agenda"), ("cardapio_delivery", "pedido")):
            if category in categories and feature in ids:
                protocol_features.add(feature)
                if any(item.get("categoria") == category and item.get("estado") == "confirmado"
                       for item in detections):
                    confirmed_protocol_features.add(feature)
    cep = re.sub(r"\D", "", establishment_cep)
    number = _normalized(establishment_number)
    page_ceps = {re.sub(r"\D", "", item) for item in _CEP.findall(text)}
    page_numbers = {_normalized(item) for item in _NUMBER.findall(text)}
    address_number = bool(number and number in page_numbers)
    page_street = _normalized_street(text)
    company_address_match = bool(
        establishment_legal_name and establishment_street and number and
        _normalized(establishment_legal_name) in _normalized(text) and
        _normalized_street(establishment_street) in page_street and
        number in page_numbers and
        (not establishment_complement or _normalized(establishment_complement) in _normalized(text))
    )
    name_match = bool(establishment_name and cep and number
                      and _normalized(establishment_name) in _normalized(text)
                      and cep in page_ceps and address_number)
    identity_text = " ".join(parser.identity_text)
    identity_name_match = _distinctive_name_matches(
        (establishment_legal_name, establishment_name), identity_text, city=establishment_city,
        uf=establishment_uf, segment=segment)
    city_match = bool(establishment_city and _normalized(establishment_city) in _normalized(text))
    snippets = []
    for value in contexts[:8] or lines[:4]:
        value = _EMAIL.sub("[email removido]", value)
        value = _PHONE.sub("[telefone removido]", value)
        value = _PERSON.sub("Contato [nome removido]", value)
        value = re.sub(r"\s+", " ", value).strip()[:500]
        if value and value not in snippets:
            snippets.append(value)
    return PageAnalysis(cnpjs, features, name_match, address_number, tuple(snippets), tuple(parser.links),
                        confirmed_features, text, protocol_features, confirmed_protocol_features,
                        company_address_match, identity_name_match, city_match)


def requires_javascript(html: str) -> bool:
    parser = _Page()
    parser.feed(html)
    return len(" ".join(parser.text)) < 200 and bool(re.search(r"(?i)<(?:script|noscript)\b", html)) \
        and bool(_JS_PROMPT.search(html))


@dataclass(frozen=True)
class _Reply:
    status: int
    headers: dict[str, str]
    body: bytes
    url: str | None = None


def _request_pinned(url: str, address: str, timeout: float, user_agent="ICS/0.0.1") -> _Reply:
    parsed = urlsplit(url)
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    cls = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
    connection = cls(address, port, timeout=timeout, **({"context": ssl.create_default_context()} if parsed.scheme == "https" else {}))
    deadline = clock.monotonic() + timeout

    def connect_pinned():
        remaining = deadline - clock.monotonic()
        if remaining <= 0:
            raise socket.timeout("Prazo total da requisição excedido")
        connection.sock = socket.create_connection((address, port), remaining)
        if parsed.scheme == "https":
            connection.sock = connection._context.wrap_socket(connection.sock, server_hostname=parsed.hostname)
        connection.sock.settimeout(max(0.001, deadline - clock.monotonic()))

    def interrupt_at_deadline():
        if connection.sock:
            try:
                connection.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        connection.close()
        if active_reply[0] is not None:
            active_reply[0].close()

    connection.connect = connect_pinned
    path = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
    active_reply = [None]
    watchdog = Timer(timeout, interrupt_at_deadline)
    watchdog.daemon = True
    watchdog.start()
    try:
        connection.request("GET", path, headers={"Host": parsed.netloc, "User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"})
        reply = connection.getresponse()
        active_reply[0] = reply
        raw = bytearray()
        while len(raw) <= MAX_WIRE:
            remaining = deadline - clock.monotonic()
            if remaining <= 0:
                raise socket.timeout("Prazo total da requisição excedido")
            chunk = reply.read1(min(65536, MAX_WIRE + 1 - len(raw)))
            if not chunk:
                break
            raw.extend(chunk)
        headers = {key.lower(): value for key, value in reply.getheaders()}
        return _Reply(reply.status, headers, bytes(raw))
    except (TimeoutError, socket.timeout) as error:
        raise SiteTimeout(f"Tempo excedido: {url}") from error
    except (OSError, http.client.HTTPException) as error:
        if clock.monotonic() >= deadline:
            raise SiteTimeout(f"Prazo total da requisição excedido: {url}") from error
        raise SiteUnavailable(f"Site indisponível: {url}") from error
    finally:
        watchdog.cancel()
        connection.close()


class SiteVerifier:
    def __init__(self, *, state_path=Path(r"C:\ics\state\fetch.sqlite3"), storage=None,
                 transport=None, max_pages=None, min_interval_s=None, timeout_s=None,
                 max_decompressed_bytes=None, max_redirects=None, user_agent=None,
                 janela_orcamento_dias=None,
                 config_path=ROOT / "config" / "sources.toml",
                 platforms_path=SITE_PLATFORMS, protocols_path=PROTOCOLS, source=SOURCE):
        self.state_path = Path(state_path)
        self.storage = storage
        self.transport = transport or _request_pinned
        self.config_path = Path(config_path)
        if source not in (SOURCE, "site_inventario"):
            raise ValueError("Fonte de site inválida")
        self._page_history = ("site_page_history" if source == SOURCE else "site_inventory_page_history")
        configured = _configured(self.config_path, source)
        self.enabled = configured["enabled"]
        self.max_pages = configured["max_pages"] if max_pages is None else max_pages
        self.janela_orcamento_dias = (configured["janela_orcamento_dias"] if janela_orcamento_dias is None
                                     else janela_orcamento_dias)
        self.min_interval_s = configured["min_interval_s"] if min_interval_s is None else min_interval_s
        self.timeout_s = configured["timeout_s"] if timeout_s is None else timeout_s
        self.max_decompressed_bytes = (configured["max_decompressed_bytes"]
                                       if max_decompressed_bytes is None else max_decompressed_bytes)
        self.max_redirects = configured["max_redirects"] if max_redirects is None else max_redirects
        self.user_agent = configured["user_agent"] if user_agent is None else user_agent
        self.platforms_path = Path(platforms_path)
        self.protocols_path = Path(protocols_path)
        self.psl = PSL

    @staticmethod
    def validate_url(url):
        try:
            parsed = urlsplit(url)
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None
                    or parsed.password is not None or port not in (80, 443)):
                raise ValueError
            parsed.hostname.encode("idna")
            return parsed
        except (ValueError, UnicodeError) as error:
            raise ValueError(f"URL inválida: somente HTTP(S), sem credenciais, nas portas 80/443: {url}") from error

    @staticmethod
    def decompress(body: bytes, encoding: str | None, max_bytes=MAX_DECOMPRESSED) -> bytes:
        encoding = (encoding or "identity").lower().strip()
        try:
            if encoding == "identity":
                result = body
            elif encoding in ("gzip", "deflate"):
                window = 16 + zlib.MAX_WBITS if encoding == "gzip" else zlib.MAX_WBITS
                decoder = zlib.decompressobj(window)
                result = decoder.decompress(body, max_bytes + 1)
                if len(result) > max_bytes or decoder.unconsumed_tail:
                    raise SiteTooLarge("limite_2mb")
                result += decoder.flush(max_bytes + 1 - len(result))
                if not decoder.eof or decoder.unused_data:
                    raise ValueError("Corpo comprimido inválido ou concatenado")
            else:
                raise ValueError("Codificação não suportada")
        except zlib.error as error:
            raise ValueError("Corpo comprimido inválido") from error
        if len(result) > max_bytes:
            raise SiteTooLarge("limite_2mb")
        return result

    def _reserve(self, domain, *, page=False):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        blocked = False
        deferred = False
        retry_until = 0
        with sqlite3.connect(self.state_path, timeout=30) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS site_domain_state (domain TEXT PRIMARY KEY, requests INTEGER NOT NULL DEFAULT 0, pages INTEGER NOT NULL DEFAULT 0, last_at REAL NOT NULL DEFAULT 0, busy_until REAL NOT NULL DEFAULT 0, busy_token TEXT)")
            columns = {row[1] for row in db.execute("PRAGMA table_info(site_domain_state)")}
            if "busy_until" not in columns:
                db.execute("ALTER TABLE site_domain_state ADD COLUMN busy_until REAL NOT NULL DEFAULT 0")
            if "busy_token" not in columns:
                db.execute("ALTER TABLE site_domain_state ADD COLUMN busy_token TEXT")
            if "retry_after" not in columns:
                db.execute("ALTER TABLE site_domain_state ADD COLUMN retry_after REAL NOT NULL DEFAULT 0")
            if "page_history_migrated" not in columns:
                db.execute("ALTER TABLE site_domain_state ADD COLUMN page_history_migrated INTEGER NOT NULL DEFAULT 0")
            db.execute("CREATE TABLE IF NOT EXISTS site_page_history (id INTEGER PRIMARY KEY, domain TEXT NOT NULL, visited_at REAL NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS site_page_history_domain_time ON site_page_history(domain,visited_at)")
            db.execute("INSERT OR IGNORE INTO site_domain_state(domain) VALUES (?)", (domain,))
            requests, pages, last_at, busy_until, migrated, retry_until = db.execute(
                "SELECT requests,pages,last_at,busy_until,page_history_migrated,retry_after FROM site_domain_state WHERE domain=?",
                (domain,)).fetchone()
            now = clock.time()
            deferred = retry_until == -1 or retry_until > now
            if retry_until and retry_until != -1 and retry_until <= now:
                db.execute("UPDATE site_domain_state SET retry_after=0 WHERE domain=?", (domain,))
            if not migrated:
                db.executemany("INSERT INTO site_page_history(domain,visited_at) VALUES (?,?)",
                               ((domain, last_at) for _ in range(pages)))
                db.execute("UPDATE site_domain_state SET page_history_migrated=1 WHERE domain=?", (domain,))
            history = self._page_history
            if page:
                if history != "site_page_history":
                    db.execute("CREATE TABLE IF NOT EXISTS site_inventory_page_history (id INTEGER PRIMARY KEY, domain TEXT NOT NULL, visited_at REAL NOT NULL)")
                    db.execute("CREATE INDEX IF NOT EXISTS site_inventory_page_history_domain_time ON site_inventory_page_history(domain,visited_at)")
                cutoff = now - self.janela_orcamento_dias * 86400
                recent_pages, = db.execute(
                    f"SELECT count(*) FROM {history} WHERE domain=? AND visited_at>?", (domain, cutoff),
                ).fetchone()
                blocked = recent_pages >= self.max_pages
            reserved = max(now, last_at + self.min_interval_s, busy_until)
            if not blocked and not deferred:
                token = uuid.uuid4().hex
                db.execute("UPDATE site_domain_state SET requests=requests+1,pages=pages+?,last_at=?,busy_until=?,busy_token=? WHERE domain=?",
                           (int(page and history == "site_page_history"), reserved, reserved + self.timeout_s, token, domain))
                if page:
                    db.execute(f"INSERT INTO {history}(domain,visited_at) VALUES (?,?)", (domain, reserved))
        if deferred:
            raise SiteTemporarilyUnavailable(f"Domínio em espera após HTTP 429: {domain}",
                                             retry_at=None if retry_until == -1 else retry_until)
        if blocked:
            raise SiteBlocked(f"Limite de {self.max_pages} páginas em {domain} na janela de {self.janela_orcamento_dias} dias")
        if reserved > now:
            clock.sleep(reserved - now)
        return token

    def _release(self, domain, token):
        with sqlite3.connect(self.state_path, timeout=30) as db:
            db.execute("UPDATE site_domain_state SET busy_until=0,busy_token=NULL WHERE domain=? AND busy_token=?",
                       (domain, token))

    def _defer_domain(self, domain, retry_at):
        with sqlite3.connect(self.state_path, timeout=30) as db:
            db.execute("UPDATE site_domain_state SET retry_after=? WHERE domain=?",
                       (retry_at if retry_at is not None else -1, domain))

    def _once(self, url, domain, *, page, robots_request=False):
        parsed = self.validate_url(url)
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        token = self._reserve(domain, page=page)
        try:
            addresses = resolve_public(parsed.hostname, port)
            reply = self.transport(url, addresses[0], self.timeout_s, self.user_agent)
        finally:
            self._release(domain, token)
        if robots_request and reply.status in (401, 403, 404, 410, 429):
            return reply
        if reply.status in (401, 403, 429):
            raise SiteBlocked(f"Acesso bloqueado: HTTP {reply.status}", reason_code="http_bloqueado")
        if 300 <= reply.status < 400:
            return _Redirect(reply.headers.get("location", reply.headers.get("Location", "")))
        if reply.status >= 500:
            raise SiteUnavailable(f"HTTP {reply.status}")
        if reply.status >= 400 and reply.status != 404:
            raise SiteUnavailable(f"HTTP {reply.status}")
        return reply

    def get(self, url, *, page=True, check_redirect_robots=True, robots_request=False, max_redirects=None,
            same_domain=False):
        current = url
        domain = registrable_domain(self.validate_url(current).hostname)
        redirects = 0
        redirect_limit = self.max_redirects if max_redirects is None else max_redirects
        while True:
            reply = self._once(current, domain, page=page and redirects == 0, robots_request=robots_request)
            if not isinstance(reply, _Redirect):
                return reply if reply.url else _Reply(reply.status, reply.headers, reply.body, current)
            redirects += 1
            if redirects > redirect_limit or not reply.location:
                raise SiteBlocked(f"Redirecionamento inválido ou acima de {self.max_redirects} saltos")
            target = urljoin(current, reply.location)
            target_parsed = self.validate_url(target)
            target_domain = registrable_domain(target_parsed.hostname)
            if same_domain and target_domain != domain:
                raise SiteBlocked("Redirecionamento para outro domínio registrável")
            resolve_public(target_parsed.hostname, target_parsed.port or (443 if target_parsed.scheme == "https" else 80))
            if check_redirect_robots and (reason := self.robots_block_reason(target)):
                raise SiteBlocked("robots.txt impede o redirecionamento", reason_code=reason)
            current = target
            domain = target_domain

    def robots_allowed(self, url):
        return self.robots_block_reason(url) is None

    def robots_block_reason(self, url):
        parsed = self.validate_url(url)
        robots = urlunsplit((parsed.scheme, parsed.netloc, "/robots.txt", "", ""))
        try:
            response = self.get(robots, page=False, check_redirect_robots=False,
                                robots_request=True, max_redirects=5)
            if response.status == 429:
                domain = registrable_domain(urlsplit(response.url or robots).hostname)
                retry_after = response.headers.get("retry-after")
                try:
                    if retry_after and retry_after.strip().isascii() and retry_after.strip().isdecimal():
                        retry_at = clock.time() + float(retry_after.strip())
                    elif retry_after:
                        parsed_retry = parsedate_to_datetime(retry_after)
                        retry_at = parsed_retry.replace(tzinfo=parsed_retry.tzinfo or UTC).timestamp()
                    else:
                        retry_at = None
                except (ValueError, TypeError, OverflowError, OSError):
                    retry_at = None
                self._defer_domain(domain, retry_at)
                raise SiteTemporarilyUnavailable("robots.txt returned HTTP 429", retry_at=retry_at)
        except SiteDNSNotFound:
            raise  # domínio que não existe não é "robots indisponível" (ADR-012: falhas tipadas)
        except SiteTemporarilyUnavailable:
            raise
        except SiteVerificationError:
            return "robots_indisponivel"
        if response.status in (404, 410):
            return None
        if response.status in (401, 403):
            return "robots_bloqueado"
        if response.status == 429:
            return "robots_indisponivel"
        rules = RobotFileParser()
        rules.set_url(robots)
        if response.status < 200 or response.status >= 400:
            return "robots_indisponivel"
        rules.parse(response.body.decode("utf-8", "replace").splitlines())
        return None if rules.can_fetch(self.user_agent, url) else "robots_disallow"

    def check_candidate(self, url, *, establishment_name="", establishment_legal_name="",
                        establishment_cnpj="", establishment_cep="", establishment_street="",
                        establishment_number="", establishment_complement="", establishment_city="",
                        establishment_uf="",
                        declared_domain=False, segment=None):
        if not self.enabled:
            raise SiteBlocked("Fonte site_estabelecimento desabilitada até aprovação do piloto")
        storage = self.storage or _configured_storage()
        collected_at = datetime.now(UTC)
        expire_site_html(self.state_path, storage, now=collected_at)
        if reason := self.robots_block_reason(url):
            raise SiteBlocked("robots.txt impede a coleta ou não pôde ser consultado", reason_code=reason)
        reply = self.get(url)
        if reply.status == 404:
            raise SiteUnavailable("Página não encontrada: HTTP 404")
        body = self.decompress(reply.body, reply.headers.get("content-encoding"), self.max_decompressed_bytes)
        content_type = reply.headers.get("content-type", "").lower()
        html = body.decode("utf-8", "replace")
        if "html" not in content_type and body.lstrip()[:1] != b"<":
            raise SiteUnavailable("Resposta não é HTML")
        page_bodies = [body]
        def analyse(page, page_url):
            return analyze_html(page, establishment_name=establishment_name,
                                establishment_legal_name=establishment_legal_name,
                                establishment_cep=establishment_cep,
                                establishment_street=establishment_street,
                                establishment_number=establishment_number,
                                establishment_complement=establishment_complement,
                                establishment_city=establishment_city,
                                establishment_uf=establishment_uf,
                                platforms_path=self.platforms_path, segment=segment,
                                protocols_path=self.protocols_path, url=page_url)
        analyses = [analyse(html, url)]
        javascript_dependent = [requires_javascript(html)]
        base_domain = registrable_domain(self.validate_url(url).hostname)
        priority_order = ("contato", "sobre", "termos", "privacidade", "servicos", "produtos")
        visited = {url}
        prioritized, queued = [], set()
        def queue_priorities(page_analysis, page_url):
            for href, label in page_analysis.links:
                category = _priority_category(href, label)
                target = urljoin(page_url, href)
                # mailto:, tel:, javascript: não são páginas; não contam nem como leitura pendente
                if category and urlsplit(target).scheme in ("http", "https") and target not in visited and target not in queued:
                    prioritized.append((category, href, page_url))
                    queued.add(target)
        queue_priorities(analyses[0], url)
        prioritized.sort(key=lambda entry: priority_order.index(entry[0]))
        read_urls = [url]
        read_categories = {_priority_category(url)} - {None}
        prioritized_unread = False
        while prioritized:
            if len(analyses) >= self.max_pages:
                prioritized_unread = True
                break
            order = priority_order
            if any(item.cnpjs for item in analyses):  # titularidade já tem prova: funcionalidades primeiro
                order = ("contato", "sobre", "servicos", "produtos", "termos", "privacidade")
            category, href, source_url = prioritized.pop(
                min(range(len(prioritized)), key=lambda i: order.index(prioritized[i][0])))
            target = urljoin(source_url, href)
            try:
                if target in visited:
                    continue
                if registrable_domain(self.validate_url(target).hostname) != base_domain:
                    prioritized_unread = True
                    continue
                visited.add(target)
                if self.robots_allowed(target):
                    page = self.get(target)
                    page_body = self.decompress(page.body, page.headers.get("content-encoding"),
                                                self.max_decompressed_bytes)
                    page_bodies.append(page_body)
                    page_html = page_body.decode("utf-8", "replace")
                    page_analysis = analyse(page_html, target)
                    analyses.append(page_analysis)
                    javascript_dependent.append(requires_javascript(page_html))
                    read_urls.append(target)
                    read_categories.add(category)
                    queue_priorities(page_analysis, target)
                else:
                    prioritized_unread = True
            except SiteTemporarilyUnavailable:
                raise
            except (SiteVerificationError, ValueError):  # link malformado não derruba o site inteiro
                prioritized_unread = True
                continue
        cnpjs = set().union(*(item.cnpjs for item in analyses))
        features = set().union(*(item.features for item in analyses))
        confirmed_features = set().union(*(item.confirmed_features for item in analyses))
        protocol_features = set().union(*(item.protocol_features for item in analyses))
        confirmed_protocol_features = set().union(*(item.confirmed_protocol_features for item in analyses))
        protocol_config, protocol_version = _protocols(self.protocols_path)
        protocol = (protocol_config.get("generico") if segment == "generico"
                    else protocol_config["segmentos"].get(segment, {}))
        searched_features = protocol.get("funcionalidades", [])
        analysis = PageAnalysis(cnpjs, features, any(item.name_cep_match for item in analyses),
                                any(item.address_number for item in analyses),
                                tuple(dict.fromkeys(snippet for item in analyses for snippet in item.snippets)),
                                tuple(dict.fromkeys(link for item in analyses for link in item.links)),
                                confirmed_features, " ".join(item.visible_text for item in analyses),
                                protocol_features, confirmed_protocol_features,
                                any(item.company_address_match for item in analyses),
                                any(item.identity_name_match for item in analyses),
                                any(item.city_match for item in analyses))
        page_hashes = [hashlib.sha256(page_body).hexdigest() for page_body in page_bodies]
        digest = hashlib.sha256(json.dumps(page_hashes, separators=(",", ":")).encode("ascii")).hexdigest()
        html_group, html_refs = store_site_html(self.state_path, storage, page_bodies,
                                                collected_at=collected_at)
        coverage = ("cobertura_ampliada" if len(read_urls) > 1 and not prioritized_unread
                    and not any(javascript_dependent) else "cobertura_limitada")
        pages_read = {"urls_lidas": read_urls, "categorias_encontradas": sorted(read_categories),
                      "cobertura": coverage}
        evidence = json.dumps({"url": url, "url_resposta": reply.url or url, "urls": read_urls,
                               "content_sha256": digest, "page_sha256": page_hashes,
                               "html_sha256": html_refs, "html_group": html_group,
                               "paginas_prioritarias_lidas": pages_read,
                               "versao_protocolo": protocol_version,
                               "colhido_em": collected_at.isoformat(),
                               "extrator_versao": EXTRACTOR, "cabecalhos": {k: v for k, v in reply.headers.items()
                               if k in ("content-type", "last-modified", "etag")},
                               "fragmentos": [{"seletor": "texto_visivel", "texto": value}
                                              for value in analysis.snippets]},
                              ensure_ascii=False, sort_keys=True).encode("utf-8")
        ref = storage.put(evidence, group=f"evidencia/site_estabelecimento/{date.today():%Y-%m}", reproducible=False)
        cnpj = re.sub(r"\W", "", establishment_cnpj.upper())
        ownership_state, ownership_reason = _ownership_state(
            analysis, cnpj, declared_domain=declared_domain)
        function_states = _functionality_states(protocol_features, searched_features,
                                                javascript_dependent=any(javascript_dependent))
        owns = ownership_state in {"confirmado", "provavel"}
        feature_state = ("confirmado" if confirmed_protocol_features else
                         "provavel" if protocol_features else "nao_verificado")
        result = {
            "site_disponibilidade": {"estado": "confirmado", "valor": {"http_status": reply.status}},
            "site_titularidade": {"estado": ownership_state,
                                  "valor": {"cnpj_encontrados": sorted(analysis.cnpjs),
                                            "nome_cep": analysis.name_cep_match,
                                            "numero_endereco": analysis.address_number,
                                            **({"motivo": ownership_reason} if ownership_reason else {})}},
            "site_associacao": {"estado": "confirmado" if owns and analysis.confirmed_features else
                                "provavel" if owns and analysis.features else "nao_verificado",
                                "valor": {"canal_estrutural": sorted(analysis.features)}},
            "site_funcionalidades": {"estado": feature_state,
                                     "valor": {"url_candidata": url, "url_resposta": reply.url or url,
                                               "funcionalidades": sorted(protocol_features),
                                               "estados_funcionalidade": function_states,
                                               "confirmadas": sorted(confirmed_protocol_features),
                                               "funcionalidades_procuradas": [item["id"] for item in searched_features],
                                               "paginas_prioritarias_lidas": pages_read,
                                               "versao_protocolo": protocol_version}},
        }
        return {"status": reply.status, "analysis": analysis, "observations": result,
                "content_sha256": digest, "evidence_sha256": ref, "evidence": evidence}

    def check_candidates(self, site_candidates, declared_domains=(), *, establishment_name="",
                         establishment_legal_name="", establishment_cnpj="", establishment_cep="",
                         establishment_street="", establishment_number="", establishment_complement="",
                         establishment_city="", establishment_uf="", segment=None):
        urls = list(site_candidates)
        declared_hosts = {domain.rsplit("@", 1)[-1].strip().lower()
                          for domain in declared_domains if isinstance(domain, str) and domain.strip()}
        urls.extend(f"https://{domain}/" for domain in declared_hosts if domain != "compartilhado")
        declared_roots = set()
        for domain in declared_hosts - {"compartilhado"}:
            try:
                declared_roots.add(registrable_domain(domain))
            except ValueError:
                continue
        results = []
        for url in dict.fromkeys(urls):
            try:
                parsed_host = self.validate_url(url).hostname
                domain_declared = registrable_domain(parsed_host) in declared_roots
                results.append({"candidate": url, "result": self.check_candidate(
                    url, establishment_name=establishment_name, establishment_legal_name=establishment_legal_name,
                    establishment_cnpj=establishment_cnpj, establishment_cep=establishment_cep,
                    establishment_street=establishment_street, establishment_number=establishment_number,
                    establishment_complement=establishment_complement, establishment_city=establishment_city,
                    establishment_uf=establishment_uf,
                    declared_domain=domain_declared, segment=segment)})
            except SiteVerificationError as error:
                failure = type(error).__name__
                state = "nao_localizado" if isinstance(error, SiteDNSNotFound) else "nao_verificado"
                results.append({"candidate": url, "failure": failure, "detail": str(error),
                                **({"reason_code": error.reason_code} if isinstance(error, SiteBlocked)
                                   and error.reason_code else {}),
                                "observations": {
                                    "site_disponibilidade": {"estado": state,
                                        "valor": {"falha": failure,
                                                  **({"motivo": error.reason_code} if isinstance(error, SiteBlocked)
                                                     and error.reason_code else {})}},
                                    **{name: {"estado": "nao_verificado",
                                              "valor": {"falha": failure,
                                                        **({"motivo": error.reason_code} if isinstance(error, SiteBlocked)
                                                           and error.reason_code else {})}}
                                       for name in ("site_titularidade", "site_associacao", "site_funcionalidades")},
                                }})
        return results


def record_observations(conn, entity_id, candidate_url, result, reference: date):
    """Persiste as quatro dimensões como uma publicação indivisível da role app."""
    from psycopg.types.json import Jsonb
    from .osm_sites import normalize_site_url

    candidate_url = normalize_site_url(candidate_url)
    if candidate_url is None:
        raise ValueError("URL candidata inválida para registrar observações")
    digest = result.get("content_sha256")
    run = conn.execute(
        """INSERT INTO public.ingestion_run
           (fonte,url,metodo,sha256_origem,bytes,versao_codigo,versao_schema,estado)
           VALUES (%s,%s,'GET',%s,%s,%s,'temporal-v1','em_andamento') RETURNING id""",
        (SOURCE, candidate_url, digest, len(result.get("evidence", b"")), EXTRACTOR),
    ).fetchone()["id"]
    for attribute, fact in result["observations"].items():
        conn.execute(
            """SELECT * FROM public.registrar_observacao(
               %s,%s,%s,%s,%s,%s,'GET',%s,NULL,%s,NULL,%s,%s)""",
            (entity_id, attribute, Jsonb({**fact["valor"], "url_candidata": candidate_url}), SOURCE, reference, run,
             EXTRACTOR, fact["estado"], digest, result.get("evidence_sha256")),
        )
    conn.execute("SELECT public.publicar_lote(%s)", (run,))
    return run


def verify_site(url, *, establishment_name="", establishment_cnpj="",
                establishment_cep="", establishment_number="", segment=None):
    """Entrada pública de coleta em ics.fetch, sempre sujeita ao gate do piloto."""
    from .fetch import _default

    return _default.verify_site(url, establishment_name=establishment_name,
                                establishment_cnpj=establishment_cnpj,
                                establishment_cep=establishment_cep,
                                establishment_number=establishment_number,
                                segment=segment)


def store_site_html(state_path, storage, pages, *, collected_at=None):
    collected_at = collected_at or datetime.now(UTC)
    if not storage.config.cold_remote.startswith("crypt:"):
        raise ValueError("HTML temporário exige ICS_COLD_REMOTE apontando para remote crypt:")
    group = f"evidencia/site_html/{collected_at:%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:12]}"
    stored = []
    for page in pages:
        compressed = gzip.compress(page, mtime=int(collected_at.timestamp()))
        digest = storage.put(compressed, group=group, reproducible=False)
        stored.append(digest)
    state_path = Path(state_path)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(state_path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS site_html_retention "
                   "(sha256 TEXT PRIMARY KEY, group_name TEXT NOT NULL, expires_at TEXT NOT NULL)")
        expiry = (collected_at + timedelta(days=90)).isoformat()
        db.executemany("INSERT OR REPLACE INTO site_html_retention VALUES (?,?,?)",
                       [(digest, group, expiry) for digest in stored])
    packs = storage.pack(group)
    if packs:
        outcome = storage.upload_pending(group_name=group)
        if outcome["failed"] or len(outcome["verified"]) != len(packs):
            raise SiteUnavailable("COLD crypt não confirmou o pacote de HTML temporário")
    return group, stored


def expire_site_html(state_path, storage, *, now=None):
    """Expira as coortes aos 90 dias; chamada antes de cada coleta e pelo agendador diário."""
    state_path = Path(state_path)
    if not state_path.exists():
        return []
    now = (now or datetime.now(UTC)).astimezone(UTC)
    with sqlite3.connect(state_path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS site_html_retention "
                   "(sha256 TEXT PRIMARY KEY, group_name TEXT NOT NULL, expires_at TEXT NOT NULL)")
        groups = [row[0] for row in db.execute(
            "SELECT DISTINCT group_name FROM site_html_retention WHERE expires_at <= ? ORDER BY group_name",
            (now.isoformat(),),
        )]
    expired = []
    for group in groups:
        hashes = storage.expire_group(group, motivo="retenção temporária de HTML: 90 dias")
        with sqlite3.connect(state_path) as db:
            db.execute("DELETE FROM site_html_retention WHERE group_name = ?", (group,))
        expired.extend(hashes)
    return expired


def reanalisar_html_guardado(storage, evidence_sha256, *, segment, establishment_name="",
                             establishment_legal_name="", establishment_cnpj="", establishment_cep="",
                             establishment_street="", establishment_number="", establishment_complement="",
                             establishment_city="", establishment_uf="", declared_domain=False,
                             platforms_path=SITE_PLATFORMS, protocols_path=PROTOCOLS):
    """Reextrai localmente o HTML do piloto e retorna fatos prontos para record_observations."""
    previous = json.loads(storage.get_local(evidence_sha256).decode("utf-8"))
    html_refs = previous.get("html_sha256")
    urls = previous.get("urls")
    if not isinstance(html_refs, list) or not html_refs or not isinstance(urls, list) or len(urls) != len(html_refs):
        raise ValueError("Evidência não contém referências locais alinhadas de HTML e URL")
    analyses, javascript_dependent = [], []
    for ref, page_url in zip(html_refs, urls):
        body = gzip.decompress(storage.get_local(ref))
        html = body.decode("utf-8", "replace")
        javascript_dependent.append(requires_javascript(html))
        analyses.append(analyze_html(html,
                                     establishment_name=establishment_name,
                                     establishment_legal_name=establishment_legal_name,
                                     establishment_street=establishment_street,
                                     establishment_cep=establishment_cep,
                                     establishment_number=establishment_number,
                                     establishment_complement=establishment_complement,
                                     establishment_city=establishment_city,
                                     establishment_uf=establishment_uf,
                                     platforms_path=platforms_path, segment=segment,
                                     protocols_path=protocols_path, url=page_url))
    protocol_config, protocol_version = _protocols(protocols_path)
    protocol_features = set().union(*(item.protocol_features for item in analyses))
    confirmed = set().union(*(item.confirmed_protocol_features for item in analyses))
    protocol = (protocol_config.get("generico") if segment == "generico"
                else protocol_config["segmentos"].get(segment, {}))
    searched = protocol.get("funcionalidades", [])
    priority_urls = {target for analysis, page_url in zip(analyses, urls)
                     for href, label in analysis.links
                     if _priority_category(href, label)
                     and urlsplit(target := urljoin(page_url, href)).scheme in {"http", "https"}}
    read_categories = {_priority_category(page_url) for page_url in urls} - {None}
    coverage = ("cobertura_ampliada" if bool(priority_urls & set(urls))
                and priority_urls <= set(urls) and not any(javascript_dependent)
                else "cobertura_limitada")
    pages_read = {"urls_lidas": urls, "categorias_encontradas": sorted(read_categories),
                  "cobertura": coverage}
    old_date = previous.get("colhido_em", "")
    digest = previous.get("content_sha256")
    if not isinstance(digest, str) or not digest:
        raise ValueError("Evidência não contém o hash original do conteúdo")
    output = {**previous, "content_sha256": digest, "extrator_versao": EXTRACTOR,
              "versao_protocolo": protocol_version, "reextraido_de": evidence_sha256,
              "fragmentos": [{"seletor": "texto_visivel", "texto": value}
                             for value in dict.fromkeys(snippet for item in analyses for snippet in item.snippets)],
              "paginas_prioritarias_lidas": pages_read}
    evidence = json.dumps(output, ensure_ascii=False, sort_keys=True).encode("utf-8")
    group_date = date.fromisoformat(old_date[:10]) if old_date else date.today()
    evidence_ref = storage.put(evidence, group=f"evidencia/site_estabelecimento/{group_date:%Y-%m}",
                               reproducible=False)
    aggregate = PageAnalysis(
        set().union(*(item.cnpjs for item in analyses)),
        set().union(*(item.features for item in analyses)),
        any(item.name_cep_match for item in analyses), any(item.address_number for item in analyses),
        tuple(dict.fromkeys(snippet for item in analyses for snippet in item.snippets)),
        tuple(dict.fromkeys(link for item in analyses for link in item.links)),
        set().union(*(item.confirmed_features for item in analyses)),
        " ".join(item.visible_text for item in analyses), protocol_features, confirmed,
        any(item.company_address_match for item in analyses),
        any(item.identity_name_match for item in analyses), any(item.city_match for item in analyses),
    )
    owner_state, owner_reason = _ownership_state(
        aggregate, establishment_cnpj, declared_domain=declared_domain)
    function_states = _functionality_states(
        protocol_features, searched, javascript_dependent=any(javascript_dependent))
    return {"content_sha256": digest, "evidence_sha256": evidence_ref,
            "evidence": evidence,
            "observations": {"site_titularidade": {
                "estado": owner_state,
                "valor": {"cnpj_encontrados": sorted(aggregate.cnpjs),
                          **({"motivo": owner_reason} if owner_reason else {})}},
            "site_funcionalidades": {
                "estado": "confirmado" if confirmed else "provavel" if protocol_features else "nao_verificado",
                "valor": {"url_candidata": previous["url"],
                          **({"url_resposta": previous["url_resposta"]} if previous.get("url_resposta") else {}),
                          "funcionalidades": sorted(protocol_features),
                          "estados_funcionalidade": function_states,
                          "confirmadas": sorted(confirmed),
                          "funcionalidades_procuradas": [item["id"] for item in searched],
                          "paginas_prioritarias_lidas": pages_read,
                          "versao_protocolo": protocol_version}}}}


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expire", action="store_true")
    args = parser.parse_args(argv)
    if not args.expire:
        parser.error("use --expire")
    storage = _configured_storage()
    removed = expire_site_html(Path(r"C:\ics\state\fetch.sqlite3"), storage)
    print(f"HTML temporário expirado: {len(removed)} objeto(s)")


if __name__ == "__main__":
    main()


@dataclass(frozen=True)
class _Redirect:
    location: str
