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
EXTRACTOR = "site-v1"
SOURCE = "site_estabelecimento"
_CONTACT = re.compile(r"(?i)\b(?:desenvolvido|feito|criado|powered)\s+(?:por|by)\b")
_INTERMEDIARY = re.compile(r"(?i)\b(?:pagamento|processado\s+por|intermediado\s+por|marketplace|vendido\s+e\s+entregue\s+por|hospedado\s+por|pagseguro|mercado\s*pago|paypal|stripe|pagar\.me|adyen)\b")
_CNPJ_LABEL = re.compile(r"(?i)\b(?:CNPJ(?:\s*/\s*MF)?|raz[aã]o\s+social)\b")
_CNPJ = re.compile(r"(?<![A-Z0-9])[A-Z0-9]{2}[.\s]?[A-Z0-9]{3}[.\s]?[A-Z0-9]{3}/?[A-Z0-9]{4}-?[0-9]{2}(?![A-Z0-9])", re.I)
_EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
_PHONE = re.compile(r"(?<!\w)(?:\+?\d{1,3}[ .()-]*)?(?:\(?\d{2,3}\)?[ .()-]*)?\d{4,5}[ .-]?\d{4}(?!\w)")
_PERSON = re.compile(r"(?i)\b(?:contato|respons[aá]vel|fale com)\s+[A-ZÀ-Ý][a-zà-ÿ]+(?:\s+[A-ZÀ-Ý][a-zà-ÿ]+){0,2}")
_CEP = re.compile(r"(?<!\d)\d{5}-?\d{3}(?!\d)")
_NUMBER = re.compile(r"(?i)\b(?:n(?:[º°o.]|ú?mero)?|n[uú]mero)\s*[:#.-]?\s*(\d+[A-Z]?)\b")
_JS_PROMPT = re.compile(r"(?is)(?:ative|habilite|enable|activate|turn\s+on).{0,60}javascript|javascript.{0,60}(?:necess[aá]rio|required|enabled|habilitado)")
SITE_PLATFORMS = ROOT / "config" / "site_platforms.toml"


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

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag.lower() == "footer":
            self._footer += 1
        if tag.lower() == "a" and attrs.get("href"):
            self._link = [attrs["href"], []]
        if tag.lower() in ("script", "style", "noscript"):
            self._hidden += 1
            self._link = None

    def handle_endtag(self, tag):
        if tag.lower() == "footer" and self._footer:
            self._footer -= 1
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


def _normalized(value):
    import unicodedata

    return "".join(char for char in unicodedata.normalize("NFKD", value).casefold()
                   if not unicodedata.combining(char) and char.isalnum())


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


def analyze_html(html: str, *, establishment_name: str = "", establishment_cep: str = "",
                 establishment_number: str = "", platforms_path=SITE_PLATFORMS) -> PageAnalysis:
    parser = _Page()
    parser.feed(html)
    lines = parser.text
    cnpjs = set()
    contexts = []
    last_text_index = len(lines) - 1
    footer_lines = set(parser.footer_text)
    for index, line in enumerate(lines):
        previous = lines[index - 1] if index else ""
        if any(pattern.search(line) or pattern.search(previous) for pattern in (_CONTACT, _INTERMEDIARY)):
            continue
        contextual = bool(_CNPJ_LABEL.search(line) or _CNPJ_LABEL.search(previous)
                          or line in footer_lines or index == last_text_index)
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
    cep = re.sub(r"\D", "", establishment_cep)
    number = _normalized(establishment_number)
    page_ceps = {re.sub(r"\D", "", item) for item in _CEP.findall(text)}
    page_numbers = {_normalized(item) for item in _NUMBER.findall(text)}
    address_number = bool(number and number in page_numbers)
    name_match = bool(establishment_name and cep and number
                      and _normalized(establishment_name) in _normalized(text)
                      and cep in page_ceps and address_number)
    snippets = []
    for value in contexts[:8] or lines[:4]:
        value = _EMAIL.sub("[email removido]", value)
        value = _PHONE.sub("[telefone removido]", value)
        value = _PERSON.sub("Contato [nome removido]", value)
        value = re.sub(r"\s+", " ", value).strip()[:500]
        if value and value not in snippets:
            snippets.append(value)
    return PageAnalysis(cnpjs, features, name_match, address_number, tuple(snippets), tuple(parser.links),
                        confirmed_features, text)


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


def _request_pinned(url: str, address: str, timeout: float) -> _Reply:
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
        connection.request("GET", path, headers={"Host": parsed.netloc, "User-Agent": "ICS/0.0.1", "Accept-Encoding": "gzip, deflate"})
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
                 transport=None, max_pages=3, min_interval_s=10, timeout_s=20,
                 config_path=ROOT / "config" / "sources.toml",
                 platforms_path=SITE_PLATFORMS):
        self.state_path = Path(state_path)
        self.storage = storage
        self.transport = transport or _request_pinned
        self.max_pages = max_pages
        self.min_interval_s = min_interval_s
        self.timeout_s = timeout_s
        self.config_path = Path(config_path)
        self.platforms_path = Path(platforms_path)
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
    def decompress(body: bytes, encoding: str | None) -> bytes:
        encoding = (encoding or "identity").lower().strip()
        try:
            if encoding == "identity":
                result = body
            elif encoding in ("gzip", "deflate"):
                window = 16 + zlib.MAX_WBITS if encoding == "gzip" else zlib.MAX_WBITS
                decoder = zlib.decompressobj(window)
                result = decoder.decompress(body, MAX_DECOMPRESSED + 1)
                if len(result) > MAX_DECOMPRESSED or decoder.unconsumed_tail:
                    raise SiteTooLarge("limite_2mb")
                result += decoder.flush(MAX_DECOMPRESSED + 1 - len(result))
                if not decoder.eof or decoder.unused_data:
                    raise ValueError("Corpo comprimido inválido ou concatenado")
            else:
                raise ValueError("Codificação não suportada")
        except zlib.error as error:
            raise ValueError("Corpo comprimido inválido") from error
        if len(result) > MAX_DECOMPRESSED:
            raise SiteTooLarge("limite_2mb")
        return result

    def _reserve(self, domain, *, page=False):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.state_path, timeout=30) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS site_domain_state (domain TEXT PRIMARY KEY, requests INTEGER NOT NULL DEFAULT 0, pages INTEGER NOT NULL DEFAULT 0, last_at REAL NOT NULL DEFAULT 0, busy_until REAL NOT NULL DEFAULT 0, busy_token TEXT)")
            columns = {row[1] for row in db.execute("PRAGMA table_info(site_domain_state)")}
            if "busy_until" not in columns:
                db.execute("ALTER TABLE site_domain_state ADD COLUMN busy_until REAL NOT NULL DEFAULT 0")
            if "busy_token" not in columns:
                db.execute("ALTER TABLE site_domain_state ADD COLUMN busy_token TEXT")
            db.execute("INSERT OR IGNORE INTO site_domain_state(domain) VALUES (?)", (domain,))
            requests, pages, last_at, busy_until = db.execute(
                "SELECT requests,pages,last_at,busy_until FROM site_domain_state WHERE domain=?", (domain,)).fetchone()
            if page and pages >= self.max_pages:
                raise SiteBlocked(f"Limite de {self.max_pages} páginas em {domain}")
            now = clock.time()
            reserved = max(now, last_at + self.min_interval_s, busy_until)
            token = uuid.uuid4().hex
            db.execute("UPDATE site_domain_state SET requests=requests+1,pages=pages+?,last_at=?,busy_until=?,busy_token=? WHERE domain=?",
                       (int(page), reserved, reserved + self.timeout_s, token, domain))
        if reserved > now:
            clock.sleep(reserved - now)
        return token

    def _release(self, domain, token):
        with sqlite3.connect(self.state_path, timeout=30) as db:
            db.execute("UPDATE site_domain_state SET busy_until=0,busy_token=NULL WHERE domain=? AND busy_token=?",
                       (domain, token))

    def _once(self, url, domain, *, page):
        parsed = self.validate_url(url)
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        addresses = resolve_public(parsed.hostname, port)
        token = self._reserve(domain, page=page)
        try:
            reply = self.transport(url, addresses[0], self.timeout_s)
        finally:
            self._release(domain, token)
        if reply.status in (401, 403, 429):
            raise SiteBlocked(f"Acesso bloqueado: HTTP {reply.status}", reason_code="http_bloqueado")
        if 300 <= reply.status < 400:
            return _Redirect(reply.headers.get("location", reply.headers.get("Location", "")))
        if reply.status >= 500:
            raise SiteUnavailable(f"HTTP {reply.status}")
        if reply.status >= 400 and reply.status != 404:
            raise SiteUnavailable(f"HTTP {reply.status}")
        return reply

    def get(self, url, *, page=True, check_redirect_robots=True):
        current = url
        domain = registrable_domain(self.validate_url(current).hostname)
        redirects = 0
        while True:
            reply = self._once(current, domain, page=page and redirects == 0)
            if not isinstance(reply, _Redirect):
                return reply
            redirects += 1
            if redirects > 3 or not reply.location:
                raise SiteBlocked("Redirecionamento inválido ou acima de 3 saltos")
            target = urljoin(current, reply.location)
            target_parsed = self.validate_url(target)
            resolve_public(target_parsed.hostname, target_parsed.port or (443 if target_parsed.scheme == "https" else 80))
            if check_redirect_robots and (reason := self.robots_block_reason(target)):
                raise SiteBlocked("robots.txt impede o redirecionamento", reason_code=reason)
            current = target
            domain = registrable_domain(target_parsed.hostname)

    def robots_allowed(self, url):
        return self.robots_block_reason(url) is None

    def robots_block_reason(self, url):
        parsed = self.validate_url(url)
        robots = urlunsplit((parsed.scheme, parsed.netloc, "/robots.txt", "", ""))
        try:
            response = self.get(robots, page=False, check_redirect_robots=False)
        except SiteVerificationError:
            return "robots_indisponivel"
        rules = RobotFileParser()
        rules.set_url(robots)
        if response.status < 200 or response.status >= 400:
            return "robots_indisponivel"
        rules.parse(response.body.decode("utf-8", "replace").splitlines())
        return None if rules.can_fetch("ICS/0.0.1", url) else "robots_disallow"

    def check_candidate(self, url, *, establishment_name="", establishment_cnpj="",
                        establishment_cep="", establishment_number=""):
        try:
            with self.config_path.open("rb") as file:
                enabled = tomllib.load(file)["sources"][SOURCE]["enabled"]
        except (OSError, KeyError, ValueError) as error:
            raise SiteBlocked("Fonte site_estabelecimento sem configuração válida") from error
        if enabled is not True:
            raise SiteBlocked("Fonte site_estabelecimento desabilitada até aprovação do piloto")
        storage = self.storage or _configured_storage()
        collected_at = datetime.now(UTC)
        expire_site_html(self.state_path, storage, now=collected_at)
        if reason := self.robots_block_reason(url):
            raise SiteBlocked("robots.txt impede a coleta ou não pôde ser consultado", reason_code=reason)
        reply = self.get(url)
        if reply.status == 404:
            raise SiteUnavailable("Página não encontrada: HTTP 404")
        body = self.decompress(reply.body, reply.headers.get("content-encoding"))
        content_type = reply.headers.get("content-type", "").lower()
        html = body.decode("utf-8", "replace")
        if requires_javascript(html):
            raise JavaScriptRequired("Conteúdo depende de JavaScript")
        if "html" not in content_type and body.lstrip()[:1] != b"<":
            raise SiteUnavailable("Resposta não é HTML")
        page_bodies = [body]
        analyse = lambda page: analyze_html(page, establishment_name=establishment_name,
                                            establishment_cep=establishment_cep,
                                            establishment_number=establishment_number,
                                            platforms_path=self.platforms_path)
        analyses = [analyse(html)]
        base_domain = registrable_domain(self.validate_url(url).hostname)
        priority = ("contato", "contact", "sobre", "about", "termos", "terms", "privacidade", "privacy")
        prioritized = sorted((item for item in analyses[0].links if any(
            word in (item[0] + " " + item[1]).lower() for word in priority)), key=lambda item: next(
            (i for i, word in enumerate(priority) if word in (item[0] + " " + item[1]).lower()), 99))
        visited = {url}
        for href, _ in prioritized:
            if len(analyses) >= self.max_pages:
                break
            target = urljoin(url, href)
            try:
                if target in visited or registrable_domain(self.validate_url(target).hostname) != base_domain:
                    continue
                visited.add(target)
                if self.robots_allowed(target):
                    page = self.get(target)
                    page_body = self.decompress(page.body, page.headers.get("content-encoding"))
                    page_bodies.append(page_body)
                    analyses.append(analyse(page_body.decode("utf-8", "replace")))
            except SiteVerificationError:
                continue
        cnpjs = set().union(*(item.cnpjs for item in analyses))
        features = set().union(*(item.features for item in analyses))
        confirmed_features = set().union(*(item.confirmed_features for item in analyses))
        analysis = PageAnalysis(cnpjs, features, any(item.name_cep_match for item in analyses),
                                any(item.address_number for item in analyses),
                                tuple(dict.fromkeys(snippet for item in analyses for snippet in item.snippets)),
                                tuple(dict.fromkeys(link for item in analyses for link in item.links)),
                                confirmed_features, " ".join(item.visible_text for item in analyses))
        page_hashes = [hashlib.sha256(page_body).hexdigest() for page_body in page_bodies]
        digest = hashlib.sha256(json.dumps(page_hashes, separators=(",", ":")).encode("ascii")).hexdigest()
        html_group, html_refs = store_site_html(self.state_path, storage, page_bodies,
                                                collected_at=collected_at)
        evidence = json.dumps({"url": url, "urls": [url, *sorted(visited - {url})],
                               "content_sha256": digest, "page_sha256": page_hashes,
                               "html_sha256": html_refs, "html_group": html_group,
                               "colhido_em": collected_at.isoformat(),
                               "extrator_versao": EXTRACTOR, "cabecalhos": {k: v for k, v in reply.headers.items()
                               if k in ("content-type", "last-modified", "etag")},
                               "fragmentos": [{"seletor": "texto_visivel", "texto": value}
                                              for value in analysis.snippets]},
                              ensure_ascii=False, sort_keys=True).encode("utf-8")
        ref = storage.put(evidence, group=f"evidencia/site_estabelecimento/{date.today():%Y-%m}", reproducible=False)
        cnpj = re.sub(r"\W", "", establishment_cnpj.upper())
        owns = cnpj in analysis.cnpjs if cnpj else False
        feature_state = ("confirmado" if analysis.confirmed_features else
                         "provavel" if analysis.features else "nao_verificado")
        result = {
            "site_disponibilidade": {"estado": "confirmado", "valor": {"http_status": reply.status}},
            "site_titularidade": {"estado": "confirmado" if owns and len(analysis.cnpjs) == 1 else
                                  "provavel" if (owns and len(analysis.cnpjs) > 1) or
                                  (analysis.name_cep_match and analysis.address_number) else "nao_verificado",
                                  "valor": {"cnpj_encontrados": sorted(analysis.cnpjs),
                                            "nome_cep": analysis.name_cep_match,
                                            "numero_endereco": analysis.address_number}},
            "site_associacao": {"estado": "confirmado" if owns and analysis.confirmed_features else
                                "provavel" if owns and analysis.features else "nao_verificado",
                                "valor": {"canal_estrutural": sorted(analysis.features)}},
            "site_funcionalidades": {"estado": feature_state,
                                     "valor": {"funcionalidades": sorted(analysis.features),
                                               "confirmadas": sorted(analysis.confirmed_features)}},
        }
        return {"status": reply.status, "analysis": analysis, "observations": result,
                "content_sha256": digest, "evidence_sha256": ref, "evidence": evidence}

    def check_candidates(self, site_candidates, email_domains=(), *, establishment_name="", establishment_cnpj="",
                         establishment_cep="", establishment_number=""):
        urls = list(site_candidates)
        urls.extend(f"https://{domain.rsplit('@', 1)[-1].strip().lower()}/" for domain in email_domains if domain)
        results = []
        for url in dict.fromkeys(urls):
            try:
                results.append({"candidate": url, "result": self.check_candidate(
                    url, establishment_name=establishment_name, establishment_cnpj=establishment_cnpj,
                    establishment_cep=establishment_cep, establishment_number=establishment_number)})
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
                establishment_cep="", establishment_number=""):
    """Entrada pública de coleta em ics.fetch, sempre sujeita ao gate do piloto."""
    from .fetch import _default

    return _default.verify_site(url, establishment_name=establishment_name,
                                establishment_cnpj=establishment_cnpj,
                                establishment_cep=establishment_cep,
                                establishment_number=establishment_number)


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
