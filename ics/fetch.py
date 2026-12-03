"""Coleta HTTP com limites persistentes e evidência por SHA-256.

SQLite preserva limites, suspensões e contadores entre processos e reinícios.
As reservas são transacionais, sem depender do PostgreSQL nem bloquear durante a espera.
O intervalo mínimo é medido entre reservas, antes do envio ao servidor.
"""

import math
import re
import sqlite3
import tempfile
import tomllib
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from email.message import Message
from email.utils import parsedate_to_datetime
from hashlib import sha256
from http.client import HTTPException
from pathlib import Path
from random import uniform
from time import sleep, time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class FetchError(RuntimeError):
    pass


class SourceSuspended(FetchError):
    pass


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


def _stub_evidence(digest, body):
    # shortcut: evidência local temporária, substituir pelo Storage Manager na F1-02
    directory = Path(tempfile.gettempdir()) / "ics-fetch-evidence"
    directory.mkdir(exist_ok=True)
    target = directory / digest
    if not target.exists():
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as file:
            temporary = Path(file.name)
            try:
                file.write(body)
                file.close()
                temporary.replace(target)
            finally:
                file.close()
                temporary.unlink(missing_ok=True)


class Fetcher:
    """Cada fonte é uma tabela em [sources.<id>] de config/sources.toml."""

    def __init__(
        self,
        config_path=DEFAULT_CONFIG,
        state_path=Path(r"C:\ics\state\fetch.sqlite3"),
        store_evidence=_stub_evidence,
    ):
        self.config_path = Path(config_path)
        self.state_path = Path(state_path)
        self.store_evidence = store_evidence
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
            db.execute("CREATE INDEX IF NOT EXISTS request_times ON requests(source_id, started)")
            yield db

    def _reserve(self, source_id, config, earliest):
        deadline = time() + config["max_wait_s"]
        while True:
            with self._state() as db:
                db.execute("INSERT OR IGNORE INTO sources(id) VALUES (?)", (source_id,))
                suspended, ready_at, last_at = db.execute(
                    "SELECT suspended, ready_at, last_at FROM sources WHERE id = ?", (source_id,)
                ).fetchone()
                if suspended:
                    raise SourceSuspended(f"{source_id}: {suspended}")

                now = time()
                ready_at = max(ready_at, earliest, last_at + config["min_interval_s"])
                db.execute("DELETE FROM requests WHERE source_id = ? AND started <= ?", (source_id, now - 86400))
                for key, window in (("rpm", 60), ("rph", 3600), ("rpd", 86400)):
                    threshold = db.execute(
                        """SELECT started FROM requests WHERE source_id = ? AND started > ?
                           ORDER BY started DESC LIMIT 1 OFFSET ?""",
                        (source_id, now - window, config[key] - 1),
                    ).fetchone()
                    if threshold:
                        ready_at = max(ready_at, threshold[0] + window)
                if ready_at <= now:
                    db.execute("INSERT INTO requests VALUES (?, ?)", (source_id, now))
                    db.execute(
                        "UPDATE sources SET requests = requests + 1, last_at = ? WHERE id = ?",
                        (now, source_id),
                    )
                    return
            if ready_at > deadline:
                raise FetchDeferred(source_id, ready_at)
            sleep(min(ready_at - now, 60))

    def _record_status(self, source_id, status, retry_after):
        with self._state() as db:
            blocked, reason = db.execute(
                "SELECT blocked, suspended FROM sources WHERE id = ?", (source_id,)
            ).fetchone()
            blocked = blocked + 1 if status in _BLOCKED else 0
            if blocked >= 2 and not reason:
                reason = f"Bloqueio HTTP repetido (último status {status})"
            retry_at, = db.execute(
                """UPDATE sources SET blocked = ?, suspended = ?, ready_at = max(ready_at, ?)
                   WHERE id = ? RETURNING ready_at""",
                (blocked, reason, min(time() + retry_after, _LATEST_RELEASE), source_id),
            ).fetchone()
        return reason, retry_at

    def _read(self, source_id, reply):
        if reply.length is not None and reply.length > _MAX_BODY_BYTES:
            raise FetchError("Resposta acima de 1 GB. Esta fonte exige processamento em streaming.")
        body = bytearray()
        try:
            while chunk := reply.read1(65536):
                body.extend(chunk)
                if len(body) > _MAX_BODY_BYTES:
                    raise FetchError("Resposta acima de 1 GB. Esta fonte exige processamento em streaming.")
            if reply.length:
                raise HTTPException("Corpo HTTP incompleto")
        finally:
            with self._state() as db:
                db.execute("UPDATE sources SET bytes = bytes + ? WHERE id = ?", (len(body), source_id))
        return bytes(body)

    def fetch(self, source_id, url, *, method="GET"):
        """Inclui respostas HTTP finais de erro. Falhas de transporte lançam FetchError."""
        config = self._source(source_id)
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None:
            raise FetchError("URL HTTP(S) sem credenciais obrigatória")
        method = method.upper()
        request = Request(url, method=method, headers={"User-Agent": config["user_agent"]})
        retries = config["max_retries"] if method in ("GET", "HEAD", "OPTIONS") else 0
        earliest = 0

        for attempt in range(retries + 1):
            self._reserve(source_id, config, earliest)
            reason = None
            try:
                try:
                    reply = self.opener.open(request, timeout=config["timeout_s"])
                except HTTPError as error:
                    reply = error
                with reply:
                    status = reply.code
                    headers = reply.headers
                    retry_after = _retry_after(headers.get("Retry-After")) if status >= 300 else 0
                    reason, retry_at = self._record_status(source_id, status, retry_after)
                    body = self._read(source_id, reply)
            except (OSError, HTTPException, FetchError) as error:
                if reason:
                    raise SourceSuspended(f"{source_id}: {reason}") from error
                if isinstance(error, FetchError):
                    raise
                if attempt == retries:
                    raise FetchError(f"Falha de transporte para {source_id}") from error
            else:
                if headers.get_content_type() in ("text/html", "application/xhtml+xml") and _is_challenge(status, body):
                    reason = "Possível CAPTCHA"
                    with self._state() as db:
                        db.execute("UPDATE sources SET suspended = ? WHERE id = ?", (reason, source_id))
                digest = sha256(body).hexdigest()
                response = Response(status, headers, body, digest, datetime.now(UTC))
                self.store_evidence(digest, body)
                if reason:
                    raise SourceSuspended(f"{source_id}: {reason}")
                if retry_at - time() > config["max_wait_s"]:
                    raise FetchDeferred(source_id, retry_at)
                if status not in _BLOCKED | _TRANSIENT or attempt == retries:
                    return response

            earliest = time() + 2.0 ** min(attempt, 8) + uniform(0, 0.25)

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


_default = Fetcher()


def fetch(source_id, url, *, method="GET"):
    return _default.fetch(source_id, url, method=method)


def stats():
    return _default.stats()
