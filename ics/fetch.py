"""Coleta HTTP com limites persistentes e evidência por SHA-256.

SQLite preserva limites, suspensões e contadores entre processos e reinícios.
As reservas são transacionais, sem depender do PostgreSQL nem bloquear durante a espera.
O intervalo mínimo é medido entre reservas, antes do envio ao servidor.
"""

import argparse
import getpass
import math
import re
import sqlite3
import tomllib
from contextlib import ExitStack, closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from email.message import Message
from email.utils import parsedate_to_datetime
from hashlib import sha256
from http.client import HTTPException
from itertools import chain
from pathlib import Path
from random import uniform
from time import sleep, time
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class FetchError(RuntimeError):
    pass


class SourceSuspended(FetchError):
    pass


class FetchRestartRequired(FetchError):
    """Descarte os bytes recebidos e recomece do zero."""


class FetchDeferred(FetchError):
    """A próxima tentativa excederia o teto de espera da fonte."""

    def __init__(self, source_id, ready_at):
        self.ready_at = datetime.fromtimestamp(ready_at, UTC)
        super().__init__(f"{source_id}: próxima tentativa a partir de {self.ready_at.isoformat()}")


@dataclass(frozen=True)
class Response:
    status: int
    headers: Message
    body_bytes: bytes
    sha256: str
    fetched_at: datetime
    from_cache: bool = False


class StreamResponse:
    """Iterável de bytes. O modo é direct, resumed ou restart_required."""

    sha256 = None
    size = None
    expected_size = None
    mode = "direct"

    def __iter__(self):
        return self._blocks


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_BLOCKED = {403, 429}
_TRANSIENT = {408, 500, 502, 503, 504}
_CHALLENGE_TEXT = re.compile(
    rb"verify (?:that )?you are human|verifique se voc.{1,2} .{1,2} humano",
    re.IGNORECASE,
)
_CHALLENGE_PLATFORM = re.compile(rb"/cdn-cgi/challenge-platform/", re.IGNORECASE)
_CAPTCHA = re.compile(
    rb"g-recaptcha|h-captcha|cf-turnstile",
    re.IGNORECASE,
)
DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config" / "sources.toml"
_LATEST_RELEASE = datetime(9999, 12, 31, 23, 59, 59, tzinfo=UTC).timestamp()
_MAX_BODY_BYTES = 1_000_000_000
_HOSTNAME = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?")
_RATE_WINDOWS = (("rpm", 60), ("rph", 3600), ("rpd", 86400))


def _is_challenge(status, body):
    if status in (403, 429, 503):
        return _CAPTCHA.search(body) or _CHALLENGE_TEXT.search(body) or _CHALLENGE_PLATFORM.search(body)
    return status == 200 and (
        _CHALLENGE_TEXT.search(body)
        or (_CHALLENGE_PLATFORM.search(body) and re.search(rb"just a moment", body, re.IGNORECASE))
    )


def _retry_after(value):
    if not value:
        return 0
    value = value.strip()
    try:
        if value.isascii() and value.isdecimal():
            return float(value)
        date = parsedate_to_datetime(value)
        return max(0, date.replace(tzinfo=date.tzinfo or UTC).timestamp() - time())
    except (ValueError, TypeError, OverflowError, OSError):
        return 0


def _check_host(url, config):
    try:
        parsed = urlsplit(url)
        if parsed.scheme in ("http", "https") and parsed.hostname and parsed.username is None:
            if parsed.hostname in config["allowed_hosts"]:
                return
    except ValueError:
        pass
    raise FetchError("URL HTTP(S) sem credenciais e com host permitido obrigatória")


def _validator(headers):
    tags = headers.get_all("ETag", [])
    if len(tags) == 1 and re.fullmatch(r'"[\x21\x23-\x7e\x80-\xff]*"', tags[0]):
        return "ETag", tags[0]
    dates = headers.get_all("Last-Modified", [])
    if len(dates) == 1:
        try:
            if parsedate_to_datetime(dates[0]).tzinfo is not None:
                return "Last-Modified", dates[0]
        except (ValueError, TypeError, OverflowError):
            pass
    return None


def _stream_size(reply, offset):
    headers = reply.headers
    lengths = headers.get_all("Content-Length", [])
    transfer = headers.get_all("Transfer-Encoding", [])
    encoding = headers.get_all("Content-Encoding", [])
    if encoding and [value.lower().strip() for value in encoding] != ["identity"]:
        raise FetchError("Codificação incompatível com streaming em bytes")
    if lengths and (len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,19}", lengths[0])):
        raise FetchError("Content-Length inválido")
    if transfer and (lengths or [value.lower().strip() for value in transfer] != ["chunked"]):
        raise FetchError("Transfer-Encoding incompatível com streaming")
    length = int(lengths[0]) if lengths else None
    ranges = headers.get_all("Content-Range", [])
    if reply.code == 200 and not ranges and length is not None:
        return length
    if reply.code == 206 and len(ranges) == 1:
        match = re.fullmatch(r"bytes ([0-9]{1,19})-([0-9]{1,19})/([0-9]{1,19})", ranges[0])
        if match:
            start, end, total = map(int, match.groups())
            if (start == offset <= end == total - 1
                    and (length is None or length == total - offset)):
                return total
    raise FetchError("Resposta sem tamanho verificável ou Content-Range incompatível")


class Fetcher:
    """Cada fonte é uma tabela em [sources.<id>] de config/sources.toml."""

    def __init__(
        self,
        config_path=DEFAULT_CONFIG,
        state_path=Path(r"C:\ics\state\fetch.sqlite3"),
        store_evidence=None,
    ):
        self.config_path = Path(config_path)
        self.state_path = Path(state_path)
        self.store_evidence = store_evidence
        self._storage = None
        self.opener = build_opener(ProxyHandler({}), _NoRedirect())

    def _source(self, source_id):
        try:
            with self.config_path.open("rb") as file:
                config = tomllib.load(file)
        except (OSError, ValueError) as error:
            raise FetchError(f"Configuração de fontes indisponível: {self.config_path}") from error
        sources = config.get("sources", {})
        source = sources.get(source_id) if isinstance(sources, dict) else None
        if not isinstance(source, dict) or source.get("enabled") is not True:
            raise FetchError(f"Fonte desconhecida ou desabilitada: {source_id}")

        for key, minimum in (("rpm", 1), ("rph", 1), ("rpd", 1), ("max_retries", 0)):
            value = source.get(key)
            if type(value) is not int or value < minimum:
                raise FetchError(f"Valor inválido para {source_id}.{key}")
        source.setdefault("max_wait_s", 300)
        for key in ("min_interval_s", "timeout_s", "max_wait_s"):
            value = source.get(key)
            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or value < 0
                or (key == "timeout_s" and not value)
            ):
                raise FetchError(f"Valor inválido para {source_id}.{key}")
        agent = source.get("user_agent")
        if not isinstance(agent, str) or not agent.strip() or not all(32 <= ord(c) <= 126 for c in agent):
            raise FetchError(f"Valor inválido para {source_id}.user_agent")
        hosts = source.get("allowed_hosts")
        if not isinstance(hosts, list) or not hosts or any(
            not isinstance(host, str)
            or not _HOSTNAME.fullmatch(host)
            for host in hosts
        ):
            raise FetchError(f"Valor inválido para {source_id}.allowed_hosts")
        if type(source.get("reproducible", False)) is not bool:
            raise FetchError(f"Valor inválido para {source_id}.reproducible")
        caps = config.get("hosts", {})
        if not isinstance(caps, dict):
            raise FetchError("Configuração inválida para hosts")
        host_policies = {}
        for host, cap in caps.items():
            if (not _HOSTNAME.fullmatch(host) or host.lower() in host_policies
                    or not isinstance(cap, dict)
                    or any(type(cap.get(key)) is not int or cap[key] < 1
                           for key, _ in _RATE_WINDOWS)):
                raise FetchError(f"Teto inválido para hosts.{host}")
            interval = cap.get("min_interval_s")
            if type(interval) not in (int, float) or not math.isfinite(interval) or interval < 0:
                raise FetchError(f"Valor inválido para hosts.{host}.min_interval_s")
            host_policies[host.lower()] = cap
        members = {}
        for name, entry in sources.items():
            allowed = entry.get("allowed_hosts") if isinstance(entry, dict) else None
            if isinstance(allowed, list):
                for host in {value.lower() for value in allowed if isinstance(value, str)}:
                    members.setdefault(host, []).append(name)
        for host, names in members.items():
            if len(names) > 1 and host not in host_policies:
                raise FetchError(f"Host compartilhado sem teto [hosts]: {host} ({', '.join(names)})")
        source["allowed_hosts"] = {host.lower() for host in hosts}
        source["host_limits"] = {
            host: (host_policies[host], members[host])
            for host in source["allowed_hosts"] & host_policies.keys()
        }
        return source

    @contextmanager
    def _state(self):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.state_path, timeout=30)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""
                CREATE TABLE IF NOT EXISTS sources (
                    id TEXT PRIMARY KEY, requests INTEGER DEFAULT 0,
                    bytes INTEGER DEFAULT 0, blocked INTEGER DEFAULT 0,
                    suspended TEXT, ready_at REAL DEFAULT 0, last_at REAL DEFAULT 0
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS requests (source_id TEXT NOT NULL, started REAL NOT NULL)
            """)
            db.execute("""CREATE TABLE IF NOT EXISTS manual_exceptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT, source_id TEXT NOT NULL, url TEXT NOT NULL,
                reason TEXT NOT NULL, authorized_at REAL NOT NULL, used_at REAL, request_started REAL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS request_notes (
                source_id TEXT NOT NULL, started REAL NOT NULL,
                bytes_received INTEGER NOT NULL, note TEXT NOT NULL,
                PRIMARY KEY (source_id, started)
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS request_times ON requests(source_id, started)")
            db.execute("""CREATE TABLE IF NOT EXISTS host_cooldowns (
                host TEXT PRIMARY KEY, ready_at REAL NOT NULL
            )""")
            yield db

    @staticmethod
    def _rate_ready_at(db, source_ids, config, now, *, skip_daily=False):
        placeholders = ", ".join("?" for _ in source_ids)
        last_at, = db.execute(
            f"SELECT coalesce(max(last_at), 0) FROM sources WHERE id IN ({placeholders})",
            source_ids,
        ).fetchone()
        ready_at = last_at + config["min_interval_s"]
        for key, window in _RATE_WINDOWS:
            if key == "rpd" and skip_daily:
                continue
            threshold = db.execute(
                f"""SELECT started FROM requests WHERE source_id IN ({placeholders}) AND started > ?
                    ORDER BY started DESC LIMIT 1 OFFSET ?""",
                (*source_ids, now - window, config[key] - 1),
            ).fetchone()
            if threshold:
                ready_at = max(ready_at, threshold[0] + window)
        return ready_at

    def _reserve(self, source_id, config, earliest, *, url, manual_exception_id=None):
        host = urlsplit(url).hostname
        host_limit = config["host_limits"].get(host)
        deadline = time() + config["max_wait_s"]
        while True:
            with self._state() as db:
                db.execute("INSERT OR IGNORE INTO sources(id) VALUES (?)", (source_id,))
                suspended, ready_at = db.execute(
                    "SELECT suspended, ready_at FROM sources WHERE id = ?", (source_id,)
                ).fetchone()
                if suspended:
                    raise SourceSuspended(f"{source_id}: {suspended}")

                exception = None
                if manual_exception_id is not None:
                    exception = db.execute(
                        "SELECT source_id, url, used_at FROM manual_exceptions WHERE id = ?",
                        (manual_exception_id,),
                    ).fetchone()
                    if not exception or exception != (source_id, url, None):
                        raise FetchError("Exceção manual inválida, usada ou destinada a outra URL")

                now = time()
                ready_at = max(ready_at, earliest)
                db.execute("DELETE FROM requests WHERE source_id = ? AND started <= ?", (source_id, now - 86400))
                ready_at = max(ready_at, self._rate_ready_at(
                    db, [source_id], config, now, skip_daily=bool(exception),
                ))
                cooldown = db.execute("SELECT ready_at FROM host_cooldowns WHERE host = ?", (host,)).fetchone()
                if cooldown:
                    ready_at = max(ready_at, cooldown[0])
                if host_limit:
                    cap, members = host_limit
                    ready_at = max(ready_at, self._rate_ready_at(db, members, cap, now))
                if ready_at <= now:
                    db.execute("INSERT INTO requests VALUES (?, ?)", (source_id, now))
                    if exception:
                        db.execute("UPDATE manual_exceptions SET used_at = ?, request_started = ? WHERE id = ?",
                                   (now, now, manual_exception_id))
                    db.execute(
                        "UPDATE sources SET requests = requests + 1, last_at = ? WHERE id = ?",
                        (now, source_id),
                    )
                    return
            if ready_at > deadline:
                raise FetchDeferred(source_id, ready_at)
            sleep(min(ready_at - now, 60))

    def _record_status(self, source_id, host, status, retry_after):
        with self._state() as db:
            blocked, reason = db.execute(
                "SELECT blocked, suspended FROM sources WHERE id = ?", (source_id,)
            ).fetchone()
            blocked = blocked + 1 if status in _BLOCKED else 0
            if blocked >= 2 and not reason:
                reason = f"Bloqueio HTTP repetido (último status {status})"
            release = min(time() + retry_after, _LATEST_RELEASE)
            retry_at, = db.execute(
                """UPDATE sources SET blocked = ?, suspended = ?, ready_at = max(ready_at, ?)
                   WHERE id = ? RETURNING ready_at""",
                (blocked, reason, release, source_id),
            ).fetchone()
            if status in (429, 503) and retry_after > 0:
                db.execute(
                    """INSERT INTO host_cooldowns VALUES (?, ?)
                       ON CONFLICT(host) DO UPDATE SET ready_at = max(ready_at, excluded.ready_at)""",
                    (host, release),
                )
        return reason, retry_at

    def _body_blocks(self, source_id, reply, *, inspect_prefix=False):
        def account(chunk):
            if chunk:
                with self._state() as db:
                    db.execute("UPDATE sources SET bytes = bytes + ? WHERE id = ?",
                               (len(chunk), source_id))

        if inspect_prefix and (prefix := reply.read(65536)):
            account(prefix)
            yield prefix
        while chunk := reply.read1(65536):
            account(chunk)
            yield chunk
        if reply.length:
            raise HTTPException("Corpo HTTP incompleto")

    def _read(self, reply, blocks):
        body = bytearray()
        if reply.length is None or reply.length <= _MAX_BODY_BYTES:
            for chunk in blocks:
                body.extend(chunk)
                if len(body) > _MAX_BODY_BYTES:
                    break
            else:
                return bytes(body)
        raise FetchError("Resposta acima de 1 GB. Esta fonte exige processamento em streaming.")

    def _save(self, source_id, config, body, fetched_at):
        digest = sha256(body).hexdigest()
        try:
            if self.store_evidence is not None:
                self.store_evidence(digest, body)
            else:
                if self._storage is None:
                    from .storage import StorageManager

                    self._storage = StorageManager()
                self._storage.put(body, group=f"evidencia/{source_id}/{fetched_at:%Y-%m}",
                                  reproducible=config.get("reproducible", False))
        except Exception as error:
            raise FetchError(f"Falha ao guardar evidência de {source_id}") from error
        return digest

    def _attempts(self, source_id, config, method, *, url, manual_exception_id=None):
        retries = config["max_retries"] if method in ("GET", "HEAD", "OPTIONS") else 0
        earliest = 0
        for attempt in range(retries + 1):
            self._reserve(source_id, config, earliest, url=url,
                          manual_exception_id=manual_exception_id)
            manual_exception_id = None
            yield attempt == retries
            earliest = time() + 2.0 ** min(attempt, 8) + uniform(0, 0.25)

    @contextmanager
    def _response(self, source_id, config, request, attempts, *, stream=False):
        for last in attempts:
            with ExitStack() as stack:
                reason = None
                try:
                    try:
                        reply = self.opener.open(request, timeout=config["timeout_s"])
                    except HTTPError as error:
                        reply = error
                    stack.enter_context(reply)
                    status = reply.code
                    headers = reply.headers
                    retry_after = _retry_after(headers.get("Retry-After")) if status >= 300 else 0
                    reason, retry_at = self._record_status(
                        source_id, urlsplit(request.full_url).hostname, status, retry_after,
                    )
                    if 300 <= status < 400:
                        for location in headers.get_all("Location", []):
                            _check_host(urljoin(request.full_url, location), config)
                    html = headers.get_content_type() in ("text/html", "application/xhtml+xml")
                    blocks = stack.enter_context(closing(
                        self._body_blocks(source_id, reply, inspect_prefix=stream and html)
                    ))
                    if stream:
                        body = next(blocks, b"") if html else b""
                    else:
                        body = self._read(reply, blocks)
                except (OSError, HTTPException, FetchError) as error:
                    if reason:
                        raise SourceSuspended(f"{source_id}: {reason}") from error
                    if isinstance(error, FetchError):
                        raise
                    if last:
                        raise FetchError(f"Falha de transporte para {source_id}") from error
                    continue
                if html and _is_challenge(200 if stream and status == 206 else status, body):
                    reason = "Possível CAPTCHA"
                    with self._state() as db:
                        db.execute("UPDATE sources SET suspended = ? WHERE id = ?", (reason, source_id))
                fetched_at = datetime.now(UTC)
                if not stream:
                    digest = self._save(source_id, config, body, fetched_at)
                if reason:
                    raise SourceSuspended(f"{source_id}: {reason}")
                if retry_at - time() > config["max_wait_s"]:
                    raise FetchDeferred(source_id, retry_at)
                if status not in _BLOCKED | _TRANSIENT or last:
                    yield reply, body, blocks, fetched_at, last, None if stream else digest
                    return

    def fetch(self, source_id, url, *, method="GET"):
        """Inclui respostas HTTP finais de erro. Falhas de transporte lançam FetchError."""
        config = self._source(source_id)
        _check_host(url, config)
        method = method.upper()
        request = Request(url, method=method, headers={"User-Agent": config["user_agent"]})
        attempts = self._attempts(source_id, config, method, url=url)
        with self._response(source_id, config, request, attempts) as (reply, body, _, at, _, digest):
            return Response(reply.code, reply.headers, body, digest, at)

    def authorize_manual_exception(self, source_id, url, reason):
        """Authorizes one auditable request that bypasses only the daily limit."""
        reason = reason.strip() if isinstance(reason, str) else ""
        if not reason:
            raise FetchError("Informe o motivo da exceção manual")
        config = self._source(source_id)
        _check_host(url, config)
        with self._state() as db:
            cursor = db.execute(
                "INSERT INTO manual_exceptions(source_id,url,reason,authorized_at) VALUES (?,?,?,?)",
                (source_id, url, reason, time()),
            )
            return cursor.lastrowid

    @contextmanager
    def fetch_stream(self, source_id, url, *, manual_exception_id=None):
        """Entrega blocos e publica sha256 e tamanho após esgotar o iterável."""
        config = self._source(source_id)
        _check_host(url, config)
        response = StreamResponse()
        with closing(self._stream(source_id, config, url, response,
                                  manual_exception_id=manual_exception_id)) as response._blocks:
            yield response

    def verify_site(self, url, *, establishment_name="", establishment_cnpj="",
                    establishment_cep="", establishment_number="", segment=None):
        """Verifica um candidato com transporte SSRF seguro e quotas PSL persistentes."""
        from .site_verifier import SiteVerifier

        verifier = SiteVerifier(state_path=self.state_path, storage=self._storage)
        return verifier.check_candidate(url, establishment_name=establishment_name,
                                       establishment_cnpj=establishment_cnpj,
                                       establishment_cep=establishment_cep,
                                       establishment_number=establishment_number,
                                       segment=segment)

    def _stream(self, source_id, config, url, response, *, manual_exception_id=None):
        attempts = self._attempts(source_id, config, "GET", url=url,
                                  manual_exception_id=manual_exception_id)
        headers = {"User-Agent": config["user_agent"], "Accept-Encoding": "identity"}
        offset = 0
        total = validator = None
        digest = sha256()
        while True:
            request = Request(url, headers=headers)
            try:
                with self._response(source_id, config, request, attempts, stream=True) as opened:
                    reply, first, blocks, at, last, _ = opened
                    if reply.code not in (200, 206):
                        raise FetchError(f"Status HTTP inesperado no streaming: {reply.code}")
                    size = _stream_size(reply, offset)
                    if offset:
                        key, value = validator
                        if (reply.code != 206 or reply.headers.get_all(key) != [value]
                                or total != size):
                            raise FetchError("Servidor não confirmou a retomada do mesmo arquivo")
                        response.mode = "resumed"
                    else:
                        validator = _validator(reply.headers)
                    total = size
                    response.status, response.headers = reply.code, reply.headers
                    response.expected_size = size
                    try:
                        for chunk in chain((first,) if first else (), blocks):
                            if offset + len(chunk) > total:
                                raise FetchError("Corpo HTTP excede o tamanho anunciado")
                            digest.update(chunk)
                            offset += len(chunk)
                            yield chunk
                        if offset != total:
                            raise HTTPException("Corpo HTTP incompleto")
                    except (OSError, HTTPException) as error:
                        if last or (offset and not validator):
                            raise FetchError("Corpo HTTP incompleto") from error
                        if offset:
                            headers.update({"Range": f"bytes={offset}-", "If-Range": validator[1]})
                        continue
            except (SourceSuspended, FetchDeferred):
                if offset:
                    response.mode = "restart_required"
                raise
            except FetchError as error:
                if offset:
                    response.mode = "restart_required"
                    raise FetchRestartRequired(f"{source_id}: descarte os bytes e recomece do zero") from error
                raise
            with self._state() as db:
                db.execute("""CREATE TABLE IF NOT EXISTS stream_evidence (
                    source_id TEXT NOT NULL, url TEXT NOT NULL, sha256 TEXT NOT NULL,
                    size INTEGER NOT NULL, fetched_at TEXT NOT NULL
                )""")
                db.execute("INSERT INTO stream_evidence VALUES (?, ?, ?, ?, ?)",
                           (source_id, url, digest.hexdigest(), offset, at.isoformat()))
            response.sha256, response.size = digest.hexdigest(), offset
            return

    def stats(self):
        """Contadores persistentes de tentativas e bytes de corpo por fonte."""
        with self._state() as db:
            return {
                source: {
                    "requests": requests,
                    "bytes": size,
                    "status": "suspended" if reason else "active",
                    "reason": reason,
                }
                for source, requests, size, reason in db.execute(
                    "SELECT id, requests, bytes, suspended FROM sources ORDER BY id"
                )
            }

    def reactivate(self, source_id, motivo):
        """Reativação manual por decisão humana, com trilha de auditoria."""
        motivo = motivo.strip()
        if not motivo:
            raise FetchError("Informe um motivo para reativar a fonte")
        with self._state() as db:
            previous = db.execute(
                "SELECT suspended FROM sources WHERE id = ?", (source_id,)
            ).fetchone()
            if not previous or not previous[0]:
                raise FetchError(f"Fonte não suspensa: {source_id}")
            db.execute("""CREATE TABLE IF NOT EXISTS reactivations (
                source_id TEXT NOT NULL, actor TEXT NOT NULL, reactivated_at TEXT NOT NULL,
                reason TEXT NOT NULL, previous_reason TEXT NOT NULL
            )""")
            db.execute("INSERT INTO reactivations VALUES (?, ?, ?, ?, ?)",
                       (source_id, getpass.getuser(), datetime.now(UTC).isoformat(), motivo, previous[0]))
            db.execute("UPDATE sources SET suspended = NULL, blocked = 0 WHERE id = ?", (source_id,))


_default = Fetcher()


def fetch(source_id, url, *, method="GET"):
    return _default.fetch(source_id, url, method=method)


def fetch_stream(source_id, url, *, manual_exception_id=None):
    return _default.fetch_stream(source_id, url, manual_exception_id=manual_exception_id)


def stats():
    return _default.stats()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    reactivate = commands.add_parser("reactivate", help="Reativação por decisão humana")
    reactivate.add_argument("fonte")
    reactivate.add_argument("--motivo", required=True)
    args = parser.parse_args(argv)
    try:
        _default.reactivate(args.fonte, args.motivo)
    except FetchError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
