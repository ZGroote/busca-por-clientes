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

from ics.fetch import FetchDeferred, Fetcher, FetchError, SourceSuspended


@pytest.fixture
def server():
    replies = []
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.headers["User-Agent"])
            status, headers, body, delay = replies.pop(0)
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
    assert set(sources) == {"receita_cnpj", "ibge_cnefe", "ibge_api", "geofabrik", "common_crawl"}
    assert all(source["enabled"] is False for source in sources.values())
