import tomllib
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from email.message import Message
from importlib import import_module
from io import BytesIO
from threading import Barrier

import pytest

from ics.fetch import DEFAULT_CONFIG, FetchDeferred, FetchError, Fetcher


HOST = "example.invalid"
URL = f"https://{HOST}/arquivo"
CAP = {"rpm": 99, "rph": 99, "rpd": 99, "min_interval_s": 0}


@pytest.fixture
def setup(tmp_path, monkeypatch):
    clock = [100_000]
    monkeypatch.setattr(import_module("ics.fetch"), "time", lambda: clock[0])
    path = tmp_path / "sources.toml"
    requests = []

    def configure(cap=CAP, *, daily=99, shared=True, response=200):
        lines = []
        for name, host in (("a", HOST), ("b", HOST if shared else "other.invalid"),
                           ("c", "isolated.invalid")):
            lines.extend([
                f"[sources.{name}]", "enabled = true", 'user_agent = "test"',
                f'allowed_hosts = ["{host}"]', "rpm = 99", "rph = 99", f"rpd = {daily}",
                "min_interval_s = 0", "timeout_s = 1", "max_wait_s = 0", "max_retries = 0",
            ])
        if cap is not None:
            lines.append(f'[hosts."{HOST}"]')
            lines.extend(f"{key} = {value}" for key, value in cap.items())
        path.write_text("\n".join(lines), encoding="utf-8")

        def open_request(request, **_kwargs):
            requests.append(request.full_url)
            reply = BytesIO(b"ok")
            reply.code = response
            reply.headers = Message()
            reply.headers["Content-Length"] = "2"
            if response in (429, 503):
                reply.headers["Retry-After"] = "90"
            reply.length = 0
            return reply

        client = Fetcher(path, tmp_path / "state.sqlite", lambda *_: None)
        monkeypatch.setattr(client.opener, "open", open_request)
        return client

    return configure, clock, requests


@pytest.mark.parametrize(("limit", "window"), [
    ("rpm", 60), ("rph", 3600), ("rpd", 86400), ("min_interval_s", 45),
])
def test_host_cap_counts_old_source_history_and_releases_at_boundary(setup, limit, window):
    configure, clock, requests = setup
    original = configure(None, shared=False)
    original.fetch("a", URL)
    cap = CAP | {limit: window if limit == "min_interval_s" else 1}
    updated = configure(cap)
    with pytest.raises(FetchDeferred) as error:
        updated.fetch("b", URL)
    assert error.value.ready_at == datetime.fromtimestamp(clock[0] + window, UTC)
    assert requests == [URL]
    clock[0] += window
    assert updated.fetch("b", URL).status == 200


def test_manual_exception_cannot_bypass_host_cap(setup):
    configure, clock, requests = setup
    client = configure(CAP | {"rpd": 2}, daily=1)
    client.fetch("b", URL)
    clock[0] += 1
    client.fetch("a", URL)
    ticket = client.authorize_manual_exception("a", URL, "teste")
    with pytest.raises(FetchDeferred), client.fetch_stream("a", URL, manual_exception_id=ticket) as stream:
        list(stream)
    with client._state() as db:
        assert db.execute("SELECT used_at FROM manual_exceptions WHERE id = ?", (ticket,)).fetchone() == (None,)
    assert requests == [URL, URL]
    clock[0] += 86399
    with client.fetch_stream("a", URL, manual_exception_id=ticket) as stream:
        assert b"".join(stream) == b"ok"


@pytest.mark.parametrize("status", [429, 503])
def test_retry_after_persists_for_other_sources_but_not_other_hosts(setup, status):
    configure, clock, requests = setup
    with pytest.raises(FetchDeferred):
        configure(response=status).fetch("a", URL)
    client = configure()
    with pytest.raises(FetchDeferred) as error:
        client.fetch("b", URL)
    assert error.value.ready_at == datetime.fromtimestamp(clock[0] + 90, UTC)
    assert client.fetch("c", "https://isolated.invalid/").status == 200
    assert requests == [URL, "https://isolated.invalid/"]
    clock[0] += 90
    assert client.fetch("b", URL).status == 200


def test_two_clients_cannot_reserve_same_host_slot(setup):
    configure, _, requests = setup
    cap = CAP | {"rpm": 1}
    clients = [configure(cap), configure(cap)]
    barrier = Barrier(2, timeout=5)

    def fetch(client, source):
        barrier.wait()
        try:
            return client.fetch(source, URL).status
        except FetchDeferred:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(fetch, client, source) for client, source in zip(clients, ("a", "b"))]
        assert [job.result() for job in jobs].count(200) == 1
    assert requests == [URL]


@pytest.mark.parametrize("cap", [None, {}, CAP | {"rpm": "true"}, CAP | {"min_interval_s": "nan"}])
def test_shared_host_requires_valid_cap(setup, cap):
    configure, _, requests = setup
    with pytest.raises(FetchError, match=HOST.replace(".", r"\.")):
        configure(cap).fetch("a", URL)
    assert requests == []


def test_default_config_covers_all_shared_hosts_and_keeps_receita_limits():
    with DEFAULT_CONFIG.open("rb") as config:
        data = tomllib.load(config)
    memberships = {}
    for name, source in data["sources"].items():
        for host in {host.lower() for host in source.get("allowed_hosts", [])}:
            memberships.setdefault(host, []).append(name)
    missing = {host: names for host, names in memberships.items()
               if len(names) > 1 and host not in data["hosts"]}
    assert not missing
    assert data["hosts"]["arquivos.receitafederal.gov.br"] == {
        key: data["sources"]["receita_cnpj"][key] for key in CAP
    }
