import tomllib
from contextlib import closing
from datetime import UTC, datetime
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import import_module
from sqlite3 import connect
from threading import Thread
from time import sleep

import pytest

from ics.fetch import FetchDeferred, Fetcher, FetchError, FetchRestartRequired, SourceSuspended


@pytest.fixture
def server():
    replies = []
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.headers["User-Agent"])
            status, headers, body, delay = replies.pop(0)
            if callable(headers):
                headers = headers(self.headers)
            sleep(delay)
            self.send_response(status)
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            if not delay:
                self.wfile.write(body)

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as http:
        thread = Thread(target=http.serve_forever, args=(0.01,))
        thread.start()
        try:
            yield f"http://127.0.0.1:{http.server_port}/", replies, requests
        finally:
            http.shutdown()
            thread.join()


@pytest.fixture
def client(tmp_path):
    config = tmp_path / "sources.toml"
    config.write_text(
        '[sources.test]\nrpm = 60\nrph = 600\nrpd = 6000\n'
        'min_interval_s = 0.12\ntimeout_s = 0.2\nmax_retries = 1\n'
        'user_agent = "ics-test"\nenabled = true\n'
        'allowed_hosts = ["127.0.0.1"]\n'
        '[sources.disabled]\nenabled = false\n',
        encoding="utf-8",
    )
    evidence = {}
    return Fetcher(config, tmp_path / "fetch.sqlite3", evidence.__setitem__), evidence


def test_response_and_evidence(server, client):
    url, replies, requests = server
    fetcher, evidence = client
    replies.append((200, {"Content-Type": "text/plain"}, b"abc", 0))
    response = fetcher.fetch("test", url)
    assert response.status == 200
    assert response.headers["Content-Type"] == "text/plain"
    assert response.body_bytes == b"abc"
    assert response.sha256 == sha256(b"abc").hexdigest()
    assert response.fetched_at.tzinfo == UTC
    assert response.from_cache is False
    assert evidence == {response.sha256: b"abc"}
    assert requests[0] == "ics-test"
    assert fetcher.stats()["test"]["bytes"] == 3


@pytest.fixture
def clock(monkeypatch):
    now = 100_000
    sleeps = []

    def advance(seconds):
        nonlocal now
        sleeps.append(seconds)
        now += seconds

    fetch_module = import_module("ics.fetch")
    monkeypatch.setattr(fetch_module, "time", lambda: now)
    monkeypatch.setattr(fetch_module, "sleep", advance)
    return sleeps


def test_retry_after(server, client, clock):
    url, replies, _ = server
    fetcher, evidence = client
    replies.extend([(429, {"Retry-After": "2"}, b"wait", 0), (200, {}, b"ok", 0)])
    assert fetcher.fetch("test", url).status == 200
    assert reservations(fetcher) == [100_000, 100_002]
    assert fetcher.stats()["test"]["requests"] == 2
    assert fetcher.stats()["test"]["bytes"] == 6
    assert set(evidence.values()) == {b"wait", b"ok"}


@pytest.mark.parametrize("status", [403, 429])
def test_repeated_block_suspends_persistently(server, client, status, clock):
    url, replies, requests = server
    fetcher, _ = client
    replies.extend([(status, {}, b"blocked", 0)] * 2)
    with pytest.raises(SourceSuspended, match=str(status)):
        fetcher.fetch("test", url)
    other = Fetcher(fetcher.config_path, fetcher.state_path)
    with pytest.raises(SourceSuspended):
        other.fetch("test", url)
    assert other.stats()["test"]["status"] == "suspended"
    assert len(requests) == 2


@pytest.mark.parametrize(("status", "body"), [
    (403, b'<div class="g-recaptcha"></div>'),
    (429, b'<div class="h-captcha"></div>'),
    (503, b'<div class="cf-turnstile"></div>'),
    (200, b'<h1>Verify you are human</h1>'),
    (200, b'<title>Just a moment...</title><script src="/cdn-cgi/challenge-platform/x"></script>'),
])
def test_captcha_suspends_without_retry(server, client, status, body):
    url, replies, requests = server
    fetcher, _ = client
    replies.append((status, {"Content-Type": "text/html"}, body, 0))
    with pytest.raises(SourceSuspended, match="CAPTCHA"):
        fetcher.fetch("test", url)
    assert len(requests) == 1
    assert fetcher.stats()["test"]["status"] == "suspended"


def test_captcha_widget_in_normal_form_keeps_source_active(server, client):
    url, replies, _ = server
    fetcher, _ = client
    replies.append((200, {"Content-Type": "text/html"},
                    b'<form><div class="g-recaptcha"></div></form>', 0))
    assert fetcher.fetch("test", url).status == 200
    assert fetcher.stats()["test"]["status"] == "active"


def test_timeout_is_counted(server, client, clock):
    url, replies, requests = server
    fetcher, _ = client
    replies.extend([(200, {}, b"", 0.5)] * 2)
    with pytest.raises(FetchError) as error:
        fetcher.fetch("test", url)
    assert isinstance(error.value.__cause__, TimeoutError)
    assert len(requests) == fetcher.stats()["test"]["requests"] == 2


@pytest.mark.parametrize("source", ["disabled", "unknown"])
def test_source_without_permission_never_requests(server, client, source):
    url, _, requests = server
    fetcher, _ = client
    with pytest.raises(FetchError):
        fetcher.fetch(source, url)
    assert requests == []


def reservations(fetcher):
    with closing(connect(fetcher.state_path)) as db:
        return [started for started, in db.execute(
            "SELECT started FROM requests WHERE source_id = ? ORDER BY started", ("test",)
        )]


def test_minimum_interval_is_shared_between_clients(server, client):
    url, replies, requests = server
    fetcher, evidence = client
    replies.extend([(200, {}, b"", 0)] * 2)
    fetcher.fetch("test", url)
    Fetcher(fetcher.config_path, fetcher.state_path, evidence.__setitem__).fetch("test", url)
    first, second = reservations(fetcher)
    assert len(requests) == 2
    assert second >= first + 0.12


@pytest.mark.parametrize(("limit", "window"), [("rpm", 60), ("rph", 3600), ("rpd", 86400)])
def test_rate_windows_apply_across_clients(server, client, clock, limit, window):
    url, replies, requests = server
    fetcher, evidence = client
    config = fetcher.config_path.read_text(encoding="utf-8")
    limits = {"rpm": 60, "rph": 600, "rpd": 6000}
    config = config.replace(f"{limit} = {limits[limit]}", f"{limit} = 1")
    config = config.replace("enabled = true", f"max_wait_s = {window}\nenabled = true")
    fetcher.config_path.write_text(config, encoding="utf-8")
    replies.extend([(200, {}, b"", 0)] * 2)
    fetcher.fetch("test", url)
    Fetcher(fetcher.config_path, fetcher.state_path, evidence.__setitem__).fetch("test", url)
    assert sum(clock) == window
    assert len(requests) == 2


def test_redirect_does_not_launch_an_unaccounted_request(server, client):
    url, replies, requests = server
    fetcher, _ = client
    replies.append((302, {"Location": url + "other"}, b"", 0))
    assert fetcher.fetch("test", url).status == 302
    assert len(requests) == 1


@pytest.mark.parametrize(("status", "headers", "wait"), [
    (429, {"Retry-After": "3600"}, 3600),
    (200, {}, 86400),
])
def test_long_wait_reports_release_and_preserves_state(server, client, monkeypatch,
                                                       status, headers, wait):
    url, replies, requests = server
    fetcher, evidence = client
    module = import_module("ics.fetch")
    monkeypatch.setattr(module, "time", lambda: 100_000)
    monkeypatch.setattr(module, "sleep", lambda _: pytest.fail("espera acima do teto"))
    if status == 200:
        path = fetcher.config_path
        path.write_text(path.read_text().replace("rpd = 6000", "rpd = 1"), encoding="utf-8")
    replies.append((status, headers, b"first", 0))
    if status == 200:
        fetcher.fetch("test", url)

    other = Fetcher(fetcher.config_path, fetcher.state_path, evidence.__setitem__)
    for instance in (fetcher, other):
        with pytest.raises(FetchDeferred) as error:
            instance.fetch("test", url)
        assert error.value.ready_at == datetime.fromtimestamp(100_000 + wait, UTC)
    assert len(requests) == fetcher.stats()["test"]["requests"] == 1
    assert set(evidence.values()) == {b"first"}


def test_default_config_works_outside_repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with Fetcher().config_path.open("rb") as config:
        sources = tomllib.load(config)["sources"]
    assert set(sources) == {
        "receita_cnpj", "ibge_cnefe", "ibge_geo", "ibge_api", "osm_geofabrik",
        "common_crawl", "site_estabelecimento", "site_inventario", "wikidata",
    }
    assert {name for name, source in sources.items() if source["enabled"]} == {
        "receita_cnpj", "ibge_cnefe", "ibge_geo", "osm_geofabrik", "wikidata",
    }
    assert all(source["allowed_hosts"] for name, source in sources.items() if name not in {"site_estabelecimento", "site_inventario"})
    assert sources["site_estabelecimento"]["enabled"] is False


def test_forbidden_host_and_redirect(server, client):
    url, replies, requests = server
    fetcher, _ = client
    with pytest.raises(FetchError, match="host permitido"):
        fetcher.fetch("test", url.replace("127.0.0.1", "localhost"))
    assert requests == []
    assert not fetcher.state_path.exists()
    replies.append((302, {"Location": "//localhost/"}, b"", 0))
    with pytest.raises(FetchError, match="host permitido"):
        fetcher.fetch("test", url)
    assert len(requests) == 1


@pytest.mark.parametrize("hosts", ["[]", '["*.example.org"]', '["127.0.0.1:80"]'])
def test_invalid_host_config(server, client, hosts):
    url, _, requests = server
    fetcher, _ = client
    path = fetcher.config_path
    path.write_text(path.read_text().replace('["127.0.0.1"]', hosts))
    with pytest.raises(FetchError, match="allowed_hosts"):
        fetcher.fetch("test", url)
    assert requests == []


def test_default_storage_is_lazy_and_uses_source_metadata(server, client, clock, monkeypatch):
    url, replies, _ = server
    fetcher, _ = client
    calls = []
    path = fetcher.config_path
    path.write_text(path.read_text().replace("enabled = true", "enabled = true\nreproducible = true"))

    class Storage:
        def __init__(self):
            calls.append("init")

        def put(self, body, **metadata):
            calls.append((body, metadata))
            if body == b"fail":
                raise OSError("disk")

    monkeypatch.setattr(import_module("ics.storage"), "StorageManager", Storage)
    default = Fetcher(path, fetcher.state_path)
    assert calls == []
    replies.extend([(200, {}, b"ok", 0), (200, {}, b"fail", 0)])
    result = default.fetch("test", url)
    assert calls == ["init", (b"ok", {
        "group": f"evidencia/test/{result.fetched_at:%Y-%m}", "reproducible": True,
    })]
    with pytest.raises(FetchError, match="guardar evidência"):
        default.fetch("test", url)
    assert calls.count("init") == 1


def stream_evidence(fetcher):
    with closing(connect(fetcher.state_path)) as db:
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE name = 'stream_evidence'").fetchone()
        return db.execute("SELECT source_id, url, sha256, size FROM stream_evidence").fetchall() if exists else []


def test_stream_only_publishes_evidence_after_consumption(server, client, clock):
    url, replies, _ = server
    fetcher, evidence = client

    def headers(request):
        assert request["Accept-Encoding"] == "identity"
        return {"Content-Length": "70000"}

    body = b"a" * 70000
    replies.extend([(200, headers, body, 0)] * 2)
    with fetcher.fetch_stream("test", url) as stream:
        first = next(iter(stream))
        assert 0 < len(first) <= 65536
        assert stream.sha256 is stream.size is None
    assert stream_evidence(fetcher) == []
    assert fetcher.stats()["test"]["bytes"] == len(first)
    with fetcher.fetch_stream("test", url) as stream:
        assert b"".join(stream) == body
        assert stream.sha256 == sha256(body).hexdigest()
        assert stream.size == len(body)
        assert stream.expected_size == len(body)
        assert stream.mode == "direct"
    assert stream_evidence(fetcher) == [("test", url, stream.sha256, len(body))]
    assert not evidence
    assert fetcher.stats()["test"]["bytes"] == len(first) + len(body)


def test_manual_exception_bypasses_only_daily_limit_once(server, client, clock):
    url, replies, requests = server
    fetcher, _ = client
    fetcher.config_path.write_text(
        fetcher.config_path.read_text(encoding="utf-8").replace("rpd = 6000", "rpd = 1"),
        encoding="utf-8",
    )
    replies.extend([(200, {"Content-Length": "3"}, b"old", 0),
                    (200, {"Content-Length": "3"}, b"new", 0)])
    with fetcher.fetch_stream("test", url) as stream:
        assert b"".join(stream) == b"old"
    reason = "tentativa anterior 0 bytes, autorizada pelo Maestro"
    exception_id = fetcher.authorize_manual_exception("test", url, reason)
    with fetcher.fetch_stream("test", url, manual_exception_id=exception_id) as stream:
        assert b"".join(stream) == b"new"
    assert len(requests) == 2
    first, second = reservations(fetcher)
    assert second == pytest.approx(first + 0.12)
    with closing(connect(fetcher.state_path)) as db:
        source, target, recorded_reason, authorized, used, request_at = db.execute(
            "SELECT source_id,url,reason,authorized_at,used_at,request_started "
            "FROM manual_exceptions WHERE id=?", (exception_id,),
        ).fetchone()
        assert (source, target, recorded_reason) == ("test", url, reason)
        assert authorized == 100_000
        assert used == request_at == second
    with pytest.raises(FetchError, match="Exceção manual inválida"):
        with fetcher.fetch_stream("test", url, manual_exception_id=exception_id) as stream:
            list(stream)
    assert len(requests) == 2


@pytest.mark.parametrize(("key", "tag"), [
    ("ETag", '"v1"'), ("Last-Modified", "Wed, 02 Dec 2026 00:00:00 GMT"),
])
def test_stream_resumes_exact_range(server, client, clock, key, tag):
    url, replies, requests = server
    fetcher, _ = client

    def remaining(headers):
        assert headers["Range"] == "bytes=3-"
        assert headers["If-Range"] == tag
        return {"Content-Range": "bytes 3-5/6", "Content-Length": "3", key: tag}

    replies.extend([(200, {"Content-Length": "6", key: tag}, b"abc", 0),
                    (206, remaining, b"def", 0)])
    with fetcher.fetch_stream("test", url) as stream:
        assert b"".join(stream) == b"abcdef"
        assert stream.mode == "resumed"
        assert stream.sha256 == sha256(b"abcdef").hexdigest()
    assert len(requests) == fetcher.stats()["test"]["requests"] == 2
    assert stream_evidence(fetcher) == [("test", url, stream.sha256, 6)]


@pytest.mark.parametrize(("initial_tag", "status", "range_value", "tag"), [
    ('"v1"', 200, None, '"v1"'),
    ('"v1"', 206, "bytes 3-5/6", '"changed"'),
    ('"v1"', 206, "bytes 2-4/6", '"v1"'),
    ('W/"v1"', None, None, None),
])
def test_stream_requires_restart_when_resume_cannot_be_verified(
    server, client, clock, initial_tag, status, range_value, tag,
):
    url, replies, requests = server
    fetcher, _ = client
    replies.append((200, {"Content-Length": "6", "ETag": initial_tag}, b"abc", 0))
    if status:
        headers = {"Content-Length": "3", "ETag": tag}
        if range_value:
            headers["Content-Range"] = range_value
        replies.append((status, headers, b"def", 0))
    chunks = []
    with fetcher.fetch_stream("test", url) as stream:
        with pytest.raises(FetchRestartRequired):
            chunks.extend(stream)
        assert stream.sha256 is stream.size is None
        assert stream.mode == "restart_required"
    assert b"".join(chunks) == b"abc"
    assert len(requests) == (2 if status else 1)
    assert stream_evidence(fetcher) == []


@pytest.mark.parametrize(("status", "headers", "body", "error"), [
    (200, {"Content-Type": "text/html", "Content-Length": "20"}, b"Verify you are human", SourceSuspended),
    (429, {"Retry-After": "3600"}, b"", FetchDeferred),
    (404, {"Content-Length": "0"}, b"", FetchError),
    (200, {}, b"sem tamanho anunciado", FetchError),
    (200, {"Content-Length": "6"}, b"", FetchError),
])
def test_stream_errors_do_not_create_evidence(server, client, clock, status, headers, body, error):
    url, replies, _ = server
    fetcher, _ = client
    replies.extend([(status, headers, body, 0)] * 2)
    with fetcher.fetch_stream("test", url) as stream:
        with pytest.raises(error):
            list(stream)
        assert stream.sha256 is stream.size is None
    assert stream_evidence(fetcher) == []


def test_reactivate_cli_audits_and_preserves_wait(server, client, clock, monkeypatch):
    url, replies, requests = server
    fetcher, _ = client
    replies.extend([(403, {}, b"", 0), (429, {"Retry-After": "3600"}, b"", 0)])
    with pytest.raises(SourceSuspended):
        fetcher.fetch("test", url)
    before = reservations(fetcher)
    prior = fetcher.stats()["test"]["reason"]
    module = import_module("ics.fetch")
    monkeypatch.setattr(module, "_default", fetcher)
    monkeypatch.setattr(module.getpass, "getuser", lambda: "operador")
    with pytest.raises(FetchError, match="motivo"):
        fetcher.reactivate("test", " ")
    module.main(["reactivate", "test", "--motivo", "revisado"])
    assert fetcher.stats()["test"]["status"] == "active"
    with pytest.raises(FetchError, match="não suspensa"):
        fetcher.reactivate("test", "novamente")
    with pytest.raises(FetchDeferred):
        fetcher.fetch("test", url)
    with closing(connect(fetcher.state_path)) as db:
        actor, at, reason, previous = db.execute(
            "SELECT actor, reactivated_at, reason, previous_reason FROM reactivations WHERE source_id='test'"
        ).fetchone()
        assert (actor, reason, previous) == ("operador", "revisado", prior)
        assert datetime.fromisoformat(at).tzinfo == UTC
        assert db.execute("SELECT blocked FROM sources WHERE id='test'").fetchone() == (0,)
    assert reservations(fetcher) == before
    assert len(requests) == 2
