from __future__ import annotations

import socket
import gzip
import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest
from datetime import date
from datetime import UTC, datetime, timedelta
import gzip
from time import monotonic, sleep
from urllib.parse import urlsplit

from test_schema_temporal import cluster, db as temporal_db, _entity

from ics.site_verifier import (SiteBlocked, SiteTimeout, SiteTooLarge, SiteUnavailable, SiteVerifier,
                               analyze_html, expire_site_html,
                               is_public_address, record_observations, registrable_domain,
                               store_site_html, requires_javascript)


def _synthetic_cnpj(stem):
    values = [ord(char) - 48 for char in stem]
    digits = []
    for length, weights in ((12, (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)),
                            (13, (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))):
        seq = values if length == 12 else values + digits
        remainder = sum(number * weight for number, weight in zip(seq[:length], weights)) % 11
        digits.append(0 if remainder < 2 else 11 - remainder)
    return stem + "".join(map(str, digits))


@pytest.mark.parametrize("address", [
    "127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "::ffff:127.0.0.1",
    "fc00::1", "fe80::1", "240.0.0.1",
])
def test_ssrf_blocks_non_public_addresses(address):
    assert not is_public_address(address)


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://example.com/", "http://example.com:8080/"])
def test_url_scheme_and_port_are_rejected(url):
    with pytest.raises(ValueError):
        SiteVerifier.validate_url(url)


def test_registrable_domain_shares_quota_across_subdomains():
    assert registrable_domain("a.shop.example.com.br") == "example.com.br"
    assert registrable_domain("b.example.com.br") == "example.com.br"


def test_page_budget_is_enforced_across_subdomains(tmp_path, monkeypatch):
    from ics.site_verifier import _Reply

    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite", max_pages=1,
                            min_interval_s=0, transport=lambda *args: _Reply(200, {}, b"ok"))
    monkeypatch.setattr("ics.site_verifier.resolve_public", lambda host, port: ["93.184.216.34"])
    verifier.get("https://a.example.com.br/")
    with pytest.raises(SiteBlocked, match="Limite de 1 páginas"):
        verifier.get("https://b.example.com.br/")


def test_candidate_failures_remain_independent_and_emit_all_dimensions(tmp_path, monkeypatch):
    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite")

    def check(url, **kwargs):
        if "bad" in url:
            from ics.site_verifier import SiteDNSNotFound
            raise SiteDNSNotFound("DNS inexistente")
        return {"observations": {"site_disponibilidade": {"estado": "confirmado"}}}

    monkeypatch.setattr(verifier, "check_candidate", check)
    results = verifier.check_candidates(["https://bad.example/", "https://ok.example/"],
                                        ["loja@empresa.example"])
    assert len(results) == 3
    assert results[0]["observations"]["site_disponibilidade"]["estado"] == "nao_localizado"
    assert set(results[0]["observations"]) == {
        "site_disponibilidade", "site_titularidade", "site_associacao", "site_funcionalidades",
    }
    assert results[1]["result"]["observations"]["site_disponibilidade"]["estado"] == "confirmado"


def test_check_candidates_marks_site_under_declared_nonshared_domain(tmp_path, monkeypatch):
    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite")
    results = []

    def check(url, **kwargs):
        results.append((url, kwargs["declared_domain"]))
        return {"observations": {"site_disponibilidade": {"estado": "confirmado"}}}

    monkeypatch.setattr(verifier, "check_candidate", check)
    verifier.check_candidates(["https://www.example.com/"], declared_domains=["example.com", "compartilhado"])
    assert results == [("https://www.example.com/", True), ("https://example.com/", True)]


@pytest.mark.parametrize("reason", ["robots_disallow", "robots_indisponivel", "http_bloqueado"])
def test_candidate_failures_preserve_block_reason_on_all_dimensions(tmp_path, monkeypatch, reason):
    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite")

    def check(_url, **_kwargs):
        raise SiteBlocked("abstenção", reason_code=reason)

    monkeypatch.setattr(verifier, "check_candidate", check)
    result = verifier.check_candidates(["https://example.com/"])[0]
    assert result["reason_code"] == reason
    assert all(fact["valor"]["motivo"] == reason
               for fact in result["observations"].values())


def test_maestro_probe_rejects_payment_cnpj_reserved_word_and_unmatched_address():
    html = """<p>Pagamento processado por PagSeguro Internet Ltda 08.561.701/0001-01</p>
        <a href="/x">Todos os direitos reservados</a>
        <p>Padaria Sol CEP 13560-000 nº 99</p>"""
    result = analyze_html(html, establishment_name="Padaria Sol",
                          establishment_cep="13560-000", establishment_number="98")
    assert result.cnpjs == set()
    assert result.features == set()
    assert not result.name_cep_match
    assert not result.address_number


def test_cnpj_labeled_in_footer_counts_and_label_on_previous_line_counts():
    footer = analyze_html("<footer>Razão Social: Padaria Sol<br>CNPJ/MF 11.222.333/0001-81</footer>")
    previous = analyze_html("<p>CNPJ</p><p>11.222.333/0001-81</p>")
    assert footer.cnpjs == previous.cnpjs == {"11222333000181"}


def test_address_match_requires_exact_establishment_name_cep_and_number():
    html = "<footer>Padaria Sol CEP 13560-000 nº 99</footer>"
    match = analyze_html(html, establishment_name="Padaria Sol", establishment_cep="13560-000",
                         establishment_number="99")
    mismatch = analyze_html(html, establishment_name="Padaria Sol", establishment_cep="13560-001",
                            establishment_number="98")
    missing = analyze_html(html, establishment_name="Padaria Sol")
    assert match.name_cep_match and match.address_number
    assert not mismatch.name_cep_match and not mismatch.address_number
    assert not missing.name_cep_match and not missing.address_number


def test_feature_words_are_whole_and_known_provider_link_is_confirmed():
    negative = analyze_html('<a href="/x">Todos os direitos reservados</a>')
    probable = analyze_html('<a href="/agendamento">Agendamento</a>')
    confirmed = analyze_html('<a href="https://calendly.com/padaria/agenda">Agende aqui</a>')
    assert negative.features == set()
    assert probable.features == {"agendamento"}
    assert probable.confirmed_features == set()
    assert confirmed.features == confirmed.confirmed_features == {"agendamento"}


def test_javascript_required_detects_short_page_that_requests_javascript():
    assert not requires_javascript("<p>Site simples com bastante texto " + "x" * 250 + "</p>")
    assert requires_javascript("<noscript>Ative o JavaScript para continuar</noscript><script src='/app.js'></script>")


def test_multiple_cnpjs_mark_association_as_network_and_alphanumeric_validates():
    result = analyze_html("<footer>CNPJ 11.222.333/0001-81 e CNPJ 12.345.678/0001-95</footer>")
    assert len(result.cnpjs) == 2
    base = "AABB1CC20001"
    values = [ord(char) - 48 for char in base]
    def dv(length, weights):
        remainder = sum(value * weight for value, weight in zip(values[:length], weights)) % 11
        return str(0 if remainder < 2 else 11 - remainder)
    first = dv(12, (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))
    values.append(int(first))
    second = dv(13, (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))
    assert analyze_html(f"<footer>CNPJ {base}{first}{second}</footer>").cnpjs == {base + first + second}


def test_name_and_cep_without_number_is_unverified():
    result = analyze_html("<footer>Loja Exemplo, CEP 13560-000</footer>", establishment_name="Loja Exemplo")
    assert not result.name_cep_match and not result.address_number


def test_personal_contact_is_removed_from_evidence():
    result = analyze_html('<footer>Loja Exemplo contato Maria Silva maria.silva@gmail.com (16) 99999-1234</footer>')
    assert "maria.silva@gmail.com" not in result.snippets[0]
    assert "99999-1234" not in result.snippets[0]
    assert "Maria Silva" not in result.snippets[0]


def test_name_cep_without_number_is_unverified():
    result = analyze_html("<footer>Loja Exemplo CEP 13560-000</footer>", establishment_name="Loja Exemplo")
    assert not result.name_cep_match and not result.address_number


def test_business_name_and_normalized_address_confirm_probable_with_comma_number():
    result = analyze_html(
        "<footer>Inove Engenharia Ltda, Av. Tal, 2700 - sala 03</footer>",
        establishment_legal_name="Inove Engenharia Ltda", establishment_street="Avenida Tal",
        establishment_number="2700", establishment_complement="Sala 03",
    )
    assert result.company_address_match and result.address_number


def test_address_without_business_name_does_not_match():
    result = analyze_html("<footer>Av. Tal, 2700 - sala 03</footer>",
                          establishment_street="Avenida Tal", establishment_number="2700",
                          establishment_complement="Sala 03")
    assert not result.company_address_match


def test_owner_cnpj_rules_exact_same_root_and_foreign_root():
    from types import SimpleNamespace
    from ics.site_verifier import _ownership_state

    exact = _synthetic_cnpj("ABCDEF120001")
    same_root = _synthetic_cnpj("ABCDEF120002")
    other_root = _synthetic_cnpj("UVWXYZ120001")
    assert _ownership_state(SimpleNamespace(cnpjs={exact}), exact) == ("confirmado", None)
    assert _ownership_state(SimpleNamespace(cnpjs={same_root}), exact) == (
        "provavel", "mesma_pj_outra_unidade")
    assert _ownership_state(SimpleNamespace(cnpjs={other_root}), exact) == ("conflitante", None)


def test_decompression_limit_is_after_gzip_expansion():
    with pytest.raises(SiteTooLarge, match="limite_2mb"):
        SiteVerifier.decompress(gzip.compress(b"x" * (2 * 1024 * 1024 + 1)), "gzip")


@pytest.mark.parametrize(("status", "expected"), [
    (401, "robots_bloqueado"), (403, "robots_bloqueado"),
    (404, None), (410, None), (500, "robots_indisponivel"),
])
def test_robots_statuses_follow_adr012(tmp_path, monkeypatch, status, expected):
    from ics.site_verifier import _Reply

    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite")
    monkeypatch.setattr(verifier, "get", lambda *_args, **_kwargs: _Reply(status, {}, b""))
    assert verifier.robots_block_reason("https://example.com/private") == expected
    assert verifier.robots_allowed("https://example.com/private") is (expected is None)


def test_robots_follows_up_to_five_redirects_with_ssrf_resolution(tmp_path, monkeypatch):
    from ics.site_verifier import _Reply

    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite", max_redirects=3, min_interval_s=0)
    calls, resolutions = [], []

    def transport(url, *_args):
        calls.append(url)
        count = len(calls)
        return (_Reply(302, {"location": f"/{count}"}, b"") if count <= 5
                else _Reply(200, {}, b"User-agent: *\nAllow: /"))

    verifier.transport = transport
    monkeypatch.setattr("ics.site_verifier.resolve_public",
                        lambda host, port: resolutions.append((host, port)) or ["93.184.216.34"])
    assert verifier.robots_block_reason("https://example.com/private") is None
    assert len(calls) == 6 and len(resolutions) == 11


def test_robots_429_persists_retry_after_and_prevents_domain_requests(tmp_path, monkeypatch):
    import sqlite3
    from ics.site_verifier import SiteTemporarilyUnavailable, _Reply

    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite", min_interval_s=0)
    token = verifier._reserve("example.com")
    verifier._release("example.com", token)
    calls = []
    monkeypatch.setattr(verifier, "get", lambda *args, **kwargs:
                        calls.append(kwargs) or _Reply(429, {"retry-after": "60"}, b""))
    with pytest.raises(SiteTemporarilyUnavailable) as error:
        verifier.robots_block_reason("https://example.com/")
    assert error.value.retry_at is not None
    assert len(calls) == 1
    with sqlite3.connect(verifier.state_path) as db:
        retry_at, = db.execute("SELECT retry_after FROM site_domain_state WHERE domain='example.com'").fetchone()
    assert retry_at == pytest.approx(error.value.retry_at)
    monkeypatch.delattr(verifier, "get")
    monkeypatch.setattr("ics.site_verifier.resolve_public",
                        lambda *_args: pytest.fail("embargo deve ocorrer antes do DNS"))
    with pytest.raises(SiteTemporarilyUnavailable):
        verifier.get("https://example.com/")
    assert len(calls) == 1


def test_robots_disallow_and_http_block_have_distinct_reasons(tmp_path, monkeypatch):
    from ics.site_verifier import _Reply

    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite", min_interval_s=0)
    monkeypatch.setattr(verifier, "get", lambda *_args, **_kwargs:
                        _Reply(200, {}, b"User-agent: *\nDisallow: /private"))
    assert verifier.robots_block_reason("https://example.com/private") == "robots_disallow"
    monkeypatch.delattr(verifier, "get")
    monkeypatch.setattr("ics.site_verifier.resolve_public", lambda *_args: ["93.184.216.34"])
    monkeypatch.setattr(verifier, "transport", lambda *_args: _Reply(403, {}, b""))
    with pytest.raises(SiteBlocked) as error:
        verifier.get("https://example.com/")
    assert error.value.reason_code == "http_bloqueado"


def test_robots_fetch_error_is_fail_closed_and_typed_unavailable(tmp_path, monkeypatch):
    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite")

    def fail(*_args, **_kwargs):
        raise SiteUnavailable("transport down")

    monkeypatch.setattr(verifier, "get", fail)
    assert verifier.robots_block_reason("https://example.com/") == "robots_indisponivel"
    assert not verifier.robots_allowed("https://example.com/")


def test_candidate_output_keeps_four_independent_dimensions(tmp_path, monkeypatch):
    from ics.site_verifier import _Reply

    config = tmp_path / "sources.toml"
    config.write_text('[sources.site_estabelecimento]\nenabled=true\n', encoding="utf-8")
    responses = [
        _Reply(200, {"content-type": "text/plain"}, b"User-agent: *\nAllow: /"),
        _Reply(200, {"content-type": "text/html"},
               b'<footer>CNPJ: 11.222.333/0001-81</footer><a href="/agendamento">Agende</a>'),
    ]
    class Storage:
        config = type("Config", (), {"cold_remote": "crypt:test"})()

        def put(self, body, **kwargs):
            return __import__("hashlib").sha256(body).hexdigest()

        def pack(self, group):
            return []

        def upload_pending(self, **kwargs):
            return {"verified": [], "failed": [], "errors": {}}
    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite", config_path=config,
                            transport=lambda *args: responses.pop(0), storage=Storage(), min_interval_s=0)
    monkeypatch.setattr("ics.site_verifier.resolve_public", lambda host, port: ["93.184.216.34"])
    result = verifier.check_candidate("https://example.com/", establishment_cnpj="11222333000181",
                                      segment="barbearias")
    assert set(result["observations"]) == {
        "site_disponibilidade", "site_titularidade", "site_associacao", "site_funcionalidades",
    }
    assert result["observations"]["site_titularidade"]["estado"] == "confirmado"
    assert result["observations"]["site_associacao"]["estado"] == "provavel"
    functionality = result["observations"]["site_funcionalidades"]["valor"]
    assert functionality["funcionalidades"] == ["agenda"]
    assert functionality["funcionalidades_procuradas"] == ["agenda", "clube", "contato", "site_mobile"]
    assert functionality["paginas_prioritarias_lidas"] == {
        "urls_lidas": ["https://example.com/"], "categorias_encontradas": [],
        "cobertura": "cobertura_limitada",
    }
    assert functionality["versao_protocolo"].startswith("sha256:")


def test_protocol_signals_find_segment_features_and_only_report_that_segments_catalog():
    result = analyze_html(
        '<a href="https://booksy.com/barbearia">Agenda</a><a href="/clube">Clube</a>',
        segment="barbearias", url="https://example.com/",
    )
    assert result.protocol_features == {"agenda", "clube"}
    assert "loja" not in result.protocol_features


def test_generic_protocol_detects_all_defined_channel_signals():
    result = analyze_html(
        '<a href="mailto:oi@fixture.invalid">Contato</a>'
        '<a href="https://wa.me/5516999999999">WhatsApp</a>'
        '<a href="https://instagram.com/fixture">Instagram</a>'
        '<a href="https://www.google.com/maps/place/Fixture">Mapa</a>'
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        segment="generico", url="https://fixture.invalid/",
    )
    assert result.protocol_features == {
        "contato", "whatsapp", "https", "site_mobile", "redes_sociais", "google_business",
    }


def test_functionality_states_mark_missing_signals_and_javascript_as_not_assessable():
    from ics.site_verifier import _functionality_states

    specification = [{"id": "without_signal", "sinais": []}, {"id": "known", "sinais": ["href:/known"]}]
    assert _functionality_states(set(), specification) == {
        "without_signal": "nao_avaliavel", "known": "nao_detectada",
    }
    assert _functionality_states(set(), specification, javascript_dependent=True) == {
        "without_signal": "nao_avaliavel", "known": "nao_avaliavel",
    }


@pytest.mark.parametrize(("max_pages", "expected"), [
    (2, "cobertura_ampliada"), (1, "cobertura_limitada"),
])
def test_coverage_requires_one_read_priority_and_no_unread_links(tmp_path, monkeypatch, max_pages, expected):
    from ics.site_verifier import _Reply

    config = tmp_path / "sources.toml"
    config.write_text(f"[sources.site_estabelecimento]\nenabled=true\nmax_pages={max_pages}\n", encoding="utf-8")
    home = '<a href="/contato">Contato</a><p>' + "texto de teste " * 30 + "</p>"

    def transport(url, *_args):
        if url.endswith("/robots.txt"):
            return _Reply(200, {}, b"User-agent: *\nAllow: /")
        return _Reply(200, {"content-type": "text/html"},
                      (home if url.endswith("/") else "<p>Contato acessível</p>").encode())

    monkeypatch.setattr("ics.site_verifier.resolve_public", lambda *_: ["93.184.216.34"])
    result = SiteVerifier(state_path=tmp_path / "state.sqlite", config_path=config, min_interval_s=0,
                          transport=transport, storage=_Storage(tmp_path), max_pages=max_pages).check_candidate(
                              "https://coverage.example/", segment="generico")
    value = result["observations"]["site_funcionalidades"]["valor"]
    assert value["paginas_prioritarias_lidas"]["cobertura"] == expected
    assert value["estados_funcionalidade"]["contato"] == "detectada"


def test_coverage_counts_priority_links_found_on_read_priority_pages(tmp_path, monkeypatch):
    from ics.site_verifier import _Reply

    config = tmp_path / "sources.toml"
    config.write_text("[sources.site_estabelecimento]\nenabled=true\nmax_pages=2\n", encoding="utf-8")

    def transport(url, *_args):
        if url.endswith("/robots.txt"):
            return _Reply(200, {}, b"User-agent: *\nAllow: /")
        html = ('<a href="/contato">Contato</a>' if url.endswith("/") else
                '<a href="/privacidade">Política de privacidade</a>')
        return _Reply(200, {"content-type": "text/html"}, (html + " texto " * 40).encode())

    monkeypatch.setattr("ics.site_verifier.resolve_public", lambda *_: ["93.184.216.34"])
    result = SiteVerifier(state_path=tmp_path / "state.sqlite", config_path=config, min_interval_s=0,
                          transport=transport, storage=_Storage(tmp_path), max_pages=2).check_candidate(
                              "https://nested.example/", segment="generico")
    pages = result["observations"]["site_funcionalidades"]["valor"]["paginas_prioritarias_lidas"]
    assert pages["cobertura"] == "cobertura_limitada"


def test_saved_html_reextraction_is_local_and_keeps_candidate_url():
    from ics.site_verifier import reanalisar_html_guardado

    class LocalStorage:
        def __init__(self):
            self.data = {}

        def get_local(self, digest):
            return self.data[digest]

        def put(self, body, *, group, reproducible):
            digest = hashlib.sha256(body).hexdigest()
            self.data[digest] = body
            return digest

    storage = LocalStorage()
    html_ref = hashlib.sha256(gzip.compress(b'<a href="/agendamento">Agende</a>')).hexdigest()
    storage.data[html_ref] = gzip.compress(b'<a href="/agendamento">Agende</a>')
    evidence = json.dumps({"url": "https://example.com/", "urls": ["https://example.com/"],
                          "html_sha256": [html_ref], "page_sha256": ["a" * 64],
                          "content_sha256": "b" * 64, "colhido_em": "2026-12-03T10:00:00+00:00",
                          "paginas_prioritarias_lidas": {"urls_lidas": ["https://example.com/"],
                              "categorias_encontradas": [], "completa": True}}).encode()
    evidence_ref = storage.put(evidence, group="fixture", reproducible=False)
    result = reanalisar_html_guardado(storage, evidence_ref, segment="barbearias")
    assert result["observations"]["site_funcionalidades"]["valor"]["url_candidata"] == "https://example.com/"
    assert result["observations"]["site_funcionalidades"]["valor"]["funcionalidades"] == ["agenda"]
    assert result["evidence_sha256"] != evidence_ref


def test_full_html_is_gzipped_and_expires_automatically_at_90_days(tmp_path):
    now = datetime(2026, 12, 3, tzinfo=UTC)

    class Storage:
        config = type("Config", (), {"cold_remote": "crypt:test"})()

        def __init__(self):
            self.data = {}
            self.expired = []

        def put(self, body, *, group, reproducible):
            digest = __import__("hashlib").sha256(body).hexdigest()
            self.data[digest] = (body, group)
            return digest

        def pack(self, group):
            return [{"id": "pack"}]

        def upload_pending(self, *, group_name):
            return {"verified": ["pack"], "failed": [], "errors": {}}

        def expire_group(self, group, *, motivo):
            self.expired.append((group, motivo))
            return [digest for digest, (_, stored_group) in self.data.items() if stored_group == group]

    state = tmp_path / "fetch.sqlite3"
    storage = Storage()
    group, hashes = store_site_html(state, storage, [b"<html>synthetic</html>"], collected_at=now)
    compressed, _ = storage.data[hashes[0]]
    assert gzip.decompress(compressed) == b"<html>synthetic</html>"
    assert expire_site_html(state, storage, now=now + timedelta(days=89)) == []
    assert expire_site_html(state, storage, now=now + timedelta(days=90)) == hashes
    assert storage.expired == [(group, "retenção temporária de HTML: 90 dias")]


def test_observations_publish_through_temporal_functions_as_app_role(temporal_db):
    app, _, _, _, _ = temporal_db
    entity = _entity(app)
    digest = "a" * 64
    result = {
        "content_sha256": digest,
        "evidence_sha256": "b" * 64,
        "evidence": b"sanitized fragment",
        "observations": {
            name: {"estado": "confirmado", "valor": {"teste": name}}
            for name in ("site_disponibilidade", "site_titularidade", "site_associacao", "site_funcionalidades")
        },
    }
    record_observations(app, entity, "HTTPS://Example.ORG/?utm_source=first#fragment", result, date(2026, 12, 3))
    record_observations(app, entity, "https://example.net/", result, date(2026, 12, 3))
    rows = app.execute(
        "SELECT atributo, estado, valor->>'url_candidata' AS url FROM observation "
        "WHERE entity_id=%s AND fonte='site_estabelecimento' ORDER BY atributo, url",
        (entity,),
    ).fetchall()
    assert [row["atributo"] for row in rows] == [
        "site_associacao", "site_associacao", "site_disponibilidade", "site_disponibilidade",
        "site_funcionalidades", "site_funcionalidades", "site_titularidade", "site_titularidade",
    ]
    assert {row["estado"] for row in rows} == {"confirmado"}
    assert {row["url"] for row in rows} == {"https://example.org/", "https://example.net/"}


def test_redirect_to_private_ip_is_rejected_before_second_request(monkeypatch, tmp_path):
    requests = []

    class Reply:
        status = 302
        headers = {"Location": "http://127.0.0.1/private"}
        body = b""

    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite", min_interval_s=0,
                             transport=lambda *a: requests.append(a) or Reply())
    monkeypatch.setattr("ics.site_verifier.resolve_public", lambda host, port: ["93.184.216.34"] if host == "example.com" else (_ for _ in ()).throw(ValueError("Destino privado recusado")))
    with pytest.raises(ValueError, match="privado"):
        verifier.get("https://example.com/")
    assert len(requests) == 1


def test_robots_disallow_is_respected_on_local_synthetic_server(tmp_path, monkeypatch):
    hits = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            body = b"User-agent: *\nDisallow: /private"
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        validate = SiteVerifier.validate_url
        monkeypatch.setattr(SiteVerifier, "validate_url", staticmethod(
            lambda url: __import__("urllib.parse", fromlist=["urlsplit"]).urlsplit(url)
            if "127.0.0.1" in url and __import__("urllib.parse", fromlist=["urlsplit"]).urlsplit(url).port == server.server_port
            else validate(url)))
        monkeypatch.setattr("ics.site_verifier.resolve_public", lambda host, port: ["127.0.0.1"])
        monkeypatch.setattr("ics.site_verifier.is_public_address", lambda address: True)
        verifier = SiteVerifier(state_path=tmp_path / "state.sqlite", min_interval_s=0)
        result = verifier.robots_allowed(f"http://127.0.0.1:{server.server_port}/private")
        assert result is False
        assert hits == ["/robots.txt"]
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def test_total_request_deadline_stops_a_dripping_local_server(tmp_path, monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            try:
                self.wfile.write(b"1\r\nx\r\n")
                self.wfile.flush()
                sleep(0.4)
                self.wfile.write(b"1\r\ny\r\n0\r\n\r\n")
            except OSError:
                pass

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/"
    try:
        validate = SiteVerifier.validate_url
        monkeypatch.setattr(SiteVerifier, "validate_url", staticmethod(
            lambda value: __import__("urllib.parse", fromlist=["urlsplit"]).urlsplit(value)
            if value.startswith(url) else validate(value)))
        monkeypatch.setattr("ics.site_verifier.resolve_public", lambda host, port: ["127.0.0.1"])
        verifier = SiteVerifier(state_path=tmp_path / "state.sqlite", min_interval_s=0, timeout_s=0.15)
        started = monotonic()
        with pytest.raises(SiteTimeout):
            verifier.get(url)
        assert monotonic() - started < 0.4
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def test_sinal_de_formulario_so_vale_dentro_de_formulario():
    from ics.site_verifier import analyze_html

    found = lambda html: analyze_html(html, segment="industria", url="https://x.invalid/").protocol_features
    assert "orcamento_online" not in found("<p>Meu profile e minha file</p><footer>CNPJ, quantidade</footer>")
    assert "orcamento_online" in found('<form><input type="file" name="desenho"></form>')


class _Storage:
    config = type("Config", (), {"cold_remote": "crypt:test"})()

    def __init__(self, _path):
        pass

    def put(self, body, **kwargs):
        return hashlib.sha256(body).hexdigest()

    def pack(self, group):
        return []

    def upload_pending(self, **kwargs):
        return {"verified": [], "failed": [], "errors": {}}


def _verify_fixture(tmp_path, monkeypatch, html, *, cnpj, **identity):
    from ics.site_verifier import _Reply

    tmp_path.mkdir(parents=True, exist_ok=True)
    config = tmp_path / "sources.toml"
    config.write_text('[sources.site_estabelecimento]\nenabled=true\nmax_pages=3\nmin_interval_s=0\n',
                      encoding="utf-8")

    def transport(url, *_args):
        return (_Reply(200, {"content-type": "text/plain"}, b"User-agent: *\nAllow: /")
                if url.endswith("/robots.txt") else
                _Reply(200, {"content-type": "text/html"}, html.encode()))

    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite", config_path=config, min_interval_s=0,
                            transport=transport, storage=_Storage(tmp_path))
    monkeypatch.setattr("ics.site_verifier.resolve_public", lambda *_: ["93.184.216.34"])
    return verifier.check_candidate("https://fixture.example/", establishment_cnpj=cnpj, **identity)


def test_fixture_e2_declared_domain_distinctive_title_and_city_is_probable(tmp_path, monkeypatch):
    result = _verify_fixture(
        tmp_path, monkeypatch, "<title>Imobiliária E2 | São Carlos</title><h1>Imobiliária E2</h1>",
        cnpj=_synthetic_cnpj("ABCDEF120001"), establishment_name="Imobiliária E2",
        establishment_legal_name="Imobiliária E2 Ltda", establishment_city="São Carlos",
        establishment_uf="SP", segment="imobiliarias", declared_domain=True,
    )
    assert result["observations"]["site_titularidade"]["estado"] == "provavel"


def test_common_segment_name_and_branch_terms_do_not_match_in_another_city(tmp_path, monkeypatch):
    result = _verify_fixture(
        tmp_path, monkeypatch,
        "<title>Padaria Pão de Ouro | Campinas</title><h1>Padaria Pão de Ouro</h1><p>Campinas</p>",
        cnpj=_synthetic_cnpj("ABCDEF120001"), establishment_name="Padaria Pão de Ouro Ltda",
        establishment_legal_name="Padaria Pão de Ouro Ltda", establishment_city="São Carlos",
        establishment_uf="SP", segment="padarias", declared_domain=True,
    )
    assert result["observations"]["site_titularidade"]["estado"] == "nao_verificado"


def test_fixture_inove_name_and_address_probable_but_address_alone_not(tmp_path, monkeypatch):
    cnpj = _synthetic_cnpj("ABCDEF120001")
    address = "<footer>Inove Engenharia Ltda, Av. Tal, 2700 - sala 03</footer>"
    with_name = _verify_fixture(
        tmp_path / "with-name", monkeypatch, address, cnpj=cnpj,
        establishment_legal_name="Inove Engenharia Ltda", establishment_street="Avenida Tal",
        establishment_number="2700", establishment_complement="Sala 03",
    )
    without_name = _verify_fixture(
        tmp_path / "without-name", monkeypatch, "<footer>Av. Tal, 2700 - sala 03</footer>", cnpj=cnpj,
        establishment_street="Avenida Tal", establishment_number="2700", establishment_complement="Sala 03",
    )
    assert with_name["observations"]["site_titularidade"]["estado"] == "provavel"
    assert without_name["observations"]["site_titularidade"]["estado"] == "nao_verificado"


def test_fixture_fs_same_root_other_unit_is_probable_with_reason(tmp_path, monkeypatch):
    establishment = _synthetic_cnpj("ABCDEF120001")
    other_unit = _synthetic_cnpj("ABCDEF120002")
    result = _verify_fixture(tmp_path, monkeypatch, f"<footer>CNPJ: {other_unit}</footer>", cnpj=establishment)
    ownership = result["observations"]["site_titularidade"]
    assert ownership["estado"] == "provavel"
    assert ownership["valor"]["motivo"] == "mesma_pj_outra_unidade"


def test_fixture_pratika_other_city_is_unverified_unless_foreign_responsible_cnpj(tmp_path, monkeypatch):
    own_cnpj = _synthetic_cnpj("ABCDEF120001")
    foreign_cnpj = _synthetic_cnpj("UVWXYZ120001")
    identity = {"establishment_name": "Pratika Contábil", "establishment_city": "São Carlos",
                "declared_domain": True}
    other_city = "<title>Contabilidade Pratika | Campinas</title><p>Atendimento em Campinas</p>"
    unverified = _verify_fixture(tmp_path / "unverified", monkeypatch, other_city, cnpj=own_cnpj, **identity)
    conflicting = _verify_fixture(tmp_path / "conflicting", monkeypatch,
                                  other_city + f"<footer>CNPJ: {foreign_cnpj}</footer>",
                                  cnpj=own_cnpj, **identity)
    assert unverified["observations"]["site_titularidade"]["estado"] == "nao_verificado"
    assert conflicting["observations"]["site_titularidade"]["estado"] == "conflitante"


def test_exact_cnpj_mentioned_only_as_incidental_partner_does_not_confirm():
    cnpj = _synthetic_cnpj("ABCDEF120001")
    analysis = analyze_html(f"<p>Marca parceira, CNPJ: {cnpj}</p>")
    from ics.site_verifier import _ownership_state
    assert cnpj not in analysis.cnpjs
    assert _ownership_state(analysis, cnpj)[0] == "nao_verificado"


@pytest.mark.parametrize("home_cnpj, expected", [
    ("", ["/contato", "/sobre", "/termos", "/privacidade"]),
    ("<p>CNPJ 11.222.333/0001-81</p>", ["/contato", "/sobre", "/servicos", "/produtos"]),
])
def test_cinco_paginas_do_config_e_servicos_antes_de_termos_com_cnpj(tmp_path, monkeypatch, home_cnpj, expected):
    from ics.site_verifier import _Reply

    home = home_cnpj + "".join(f'<a href="/{n}">{n}</a>' for n in
                               ("privacidade", "produtos", "termos", "servicos", "sobre", "contato"))
    asked = []

    def transport(url, *args):
        path = urlsplit(url).path
        if path == "/robots.txt":
            return _Reply(200, {"content-type": "text/plain"}, b"User-agent: *\nAllow: /")
        asked.append(path)
        return _Reply(200, {}, (home if path in ("", "/") else "<p>pagina</p>").encode())

    config = tmp_path / "sources.toml"
    config.write_text('[sources.site_estabelecimento]\nenabled = true\nmax_pages = 5\n', encoding="utf-8")
    assert SiteVerifier(state_path=tmp_path / "a.sqlite").max_pages == 5
    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite", config_path=config, min_interval_s=0,
                            transport=transport, storage=_Storage(tmp_path))
    monkeypatch.setattr("ics.site_verifier.resolve_public", lambda host, port: ["93.184.216.34"])
    verifier.check_candidate("https://loja.example.com.br/")
    assert asked[1:] == expected


def test_every_site_verifier_limit_is_configured_and_explicit_arguments_win(tmp_path, monkeypatch):
    from ics.site_verifier import _Reply

    config = tmp_path / "sources.toml"
    config.write_text('''[sources.site_estabelecimento]
enabled = true
max_pages = 1
min_interval_s = 0.25
timeout_s = 7
max_decompressed_bytes = 4
max_redirects = 1
user_agent = "ExampleBot/9"
''', encoding="utf-8")
    delays = []
    monkeypatch.setattr("ics.site_verifier.clock.sleep", delays.append)
    verifier = SiteVerifier(state_path=tmp_path / "configured.sqlite", config_path=config)
    assert (verifier.max_pages, verifier.min_interval_s, verifier.timeout_s,
            verifier.max_decompressed_bytes, verifier.max_redirects, verifier.user_agent) == (
                1, 0.25, 7, 4, 1, "ExampleBot/9")

    token = verifier._reserve("interval.example", page=False)
    verifier._release("interval.example", token)
    verifier._reserve("interval.example", page=False)
    assert delays and 0 < delays[-1] <= 0.25

    monkeypatch.setattr("ics.site_verifier.resolve_public", lambda *_: ["93.184.216.34"])
    requests = []
    verifier.transport = lambda url, address, timeout, user_agent: (
        requests.append((timeout, user_agent)) or _Reply(200, {}, b"ok"))
    verifier.get("https://pages.example/")
    assert requests == [(7, "ExampleBot/9")]
    with pytest.raises(SiteBlocked, match="Limite de 1 páginas"):
        verifier.get("https://pages.example/second")
    with pytest.raises(SiteTooLarge):
        verifier.decompress(gzip.compress(b"12345"), "gzip", verifier.max_decompressed_bytes)

    redirecting = SiteVerifier(state_path=tmp_path / "redirect.sqlite", config_path=config,
                               min_interval_s=0, transport=lambda *_: _Reply(302, {"location": "/again"}, b""))
    redirecting.robots_block_reason = lambda _url: None
    with pytest.raises(SiteBlocked, match="acima de 1 saltos"):
        redirecting.get("https://redirect.example/")

    seen_agents = []
    monkeypatch.setattr(verifier, "get", lambda *_args, **_kwargs:
                        _Reply(200, {}, b"User-agent: *\nAllow: /"))
    monkeypatch.setattr("ics.site_verifier.RobotFileParser.can_fetch",
                        lambda parser, agent, _url: seen_agents.append(agent) or True)
    assert verifier.robots_block_reason("https://pages.example/path") is None
    assert seen_agents == ["ExampleBot/9"]

    overridden = SiteVerifier(state_path=tmp_path / "overridden.sqlite", config_path=config,
                               max_pages=5, min_interval_s=0, timeout_s=3,
                               max_decompressed_bytes=100, max_redirects=0, user_agent="Explicit/1")
    assert (overridden.max_pages, overridden.min_interval_s, overridden.timeout_s,
            overridden.max_decompressed_bytes, overridden.max_redirects, overridden.user_agent) == (
                5, 0, 3, 100, 0, "Explicit/1")


def test_verifier_keeps_conservative_defaults_when_config_or_fields_are_missing(tmp_path):
    missing = SiteVerifier(state_path=tmp_path / "missing.sqlite", config_path=tmp_path / "missing.toml")
    partial_config = tmp_path / "partial.toml"
    partial_config.write_text("[sources.site_estabelecimento]\nenabled = true\n", encoding="utf-8")
    partial = SiteVerifier(state_path=tmp_path / "partial.sqlite", config_path=partial_config)
    for verifier in (missing, partial):
        assert (verifier.max_pages, verifier.min_interval_s, verifier.timeout_s,
                verifier.max_decompressed_bytes, verifier.max_redirects, verifier.user_agent) == (
                    3, 10, 20, 2 * 1024 * 1024, 3, "ICS/0.0.1")
        assert verifier.janela_orcamento_dias == 30
    assert not missing.enabled and partial.enabled


def test_page_budget_expires_after_configured_window(tmp_path, monkeypatch):
    config = tmp_path / "sources.toml"
    config.write_text("[sources.site_estabelecimento]\nenabled = true\nmax_pages = 1\njanela_orcamento_dias = 2\n",
                      encoding="utf-8")
    now = [1_000_000]
    monkeypatch.setattr("ics.site_verifier.clock.time", lambda: now[0])
    first = SiteVerifier(state_path=tmp_path / "state.sqlite", config_path=config, min_interval_s=0)
    assert first.janela_orcamento_dias == 2
    token = first._reserve("window.example", page=True)
    first._release("window.example", token)
    with pytest.raises(SiteBlocked):
        first._reserve("window.example", page=True)
    now[0] += 2 * 86400 + 1
    token = first._reserve("window.example", page=True)
    first._release("window.example", token)


def test_legacy_page_count_is_migrated_at_last_at(tmp_path, monkeypatch):
    import sqlite3

    state = tmp_path / "legacy.sqlite"
    with sqlite3.connect(state) as db:
        db.execute("CREATE TABLE site_domain_state(domain TEXT PRIMARY KEY,requests INTEGER NOT NULL DEFAULT 0,"
                   "pages INTEGER NOT NULL DEFAULT 0,last_at REAL NOT NULL DEFAULT 0,"
                   "busy_until REAL NOT NULL DEFAULT 0,busy_token TEXT)")
        db.execute("INSERT INTO site_domain_state(domain,pages,last_at) VALUES('legacy.example',1,500000)")
    now = [500001]
    monkeypatch.setattr("ics.site_verifier.clock.time", lambda: now[0])
    verifier = SiteVerifier(state_path=state, max_pages=1, min_interval_s=0)
    with pytest.raises(SiteBlocked):
        verifier._reserve("legacy.example", page=True)
    now[0] += 30 * 86400 + 1
    token = verifier._reserve("legacy.example", page=True)
    verifier._release("legacy.example", token)


def test_two_verifier_instances_share_page_budget(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    config = tmp_path / "sources.toml"
    config.write_text("[sources.site_estabelecimento]\nenabled = true\nmax_pages = 1\n", encoding="utf-8")
    monkeypatch.setattr("ics.site_verifier.clock.time", lambda: 1_000_000)
    path = tmp_path / "shared.sqlite"
    first = SiteVerifier(state_path=path, config_path=config, min_interval_s=0)
    second = SiteVerifier(state_path=path, config_path=config, min_interval_s=0)
    barrier = Barrier(2)

    def reserve(verifier):
        barrier.wait()
        try:
            token = verifier._reserve("shared.example", page=True)
            verifier._release("shared.example", token)
            return True
        except SiteBlocked:
            return False

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(reserve, (first, second))) == [False, True]


def test_links_que_nao_sao_pagina_nao_derrubam_a_verificacao(tmp_path, monkeypatch):
    from ics.site_verifier import _Reply

    home = ('<a href="mailto:contato@loja.example.com.br">Contato</a><a href="tel:+550000">contato</a>'
            '<a href="javascript:void(0)">Sobre</a><a href="https://loja.example.com.br:8443/x">Produtos</a>')

    def transport(url, *args):
        if url.endswith("/robots.txt"):
            return _Reply(200, {"content-type": "text/plain"}, b"User-agent: *\nAllow: /")
        return _Reply(200, {}, home.encode())

    config = tmp_path / "sources.toml"
    config.write_text("[sources.site_estabelecimento]\nenabled = true\n", encoding="utf-8")
    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite", config_path=config, min_interval_s=0,
                            transport=transport, storage=_Storage(tmp_path))
    monkeypatch.setattr("ics.site_verifier.resolve_public", lambda host, port: ["93.184.216.34"])
    result = verifier.check_candidate("https://loja.example.com.br/")
    assert result["observations"]["site_disponibilidade"]["estado"] == "confirmado"


def test_dns_inexistente_nao_vira_robots_indisponivel(tmp_path, monkeypatch):
    from ics.site_verifier import SiteDNSNotFound

    def sem_dns(host, port):
        raise SiteDNSNotFound("DNS inexistente: " + host)

    monkeypatch.setattr("ics.site_verifier.resolve_public", sem_dns)
    verifier = SiteVerifier(state_path=tmp_path / "state.sqlite", min_interval_s=0)
    with pytest.raises(SiteDNSNotFound):
        verifier.robots_block_reason("https://nao-existe.example.com.br/")


def test_segundo_cnpj_nao_gera_conflito_e_nome_so_de_ramo_nao_identifica():
    from types import SimpleNamespace

    from ics.site_verifier import _distinctive_name_matches, _ownership_state

    own, other = "11222333000181", "19131243000197"
    both = SimpleNamespace(cnpjs={own, other}, company_address_match=False,
                           identity_name_match=False, city_match=False)
    assert _ownership_state(both, own) == ("provavel", None)
    assert not _distinctive_name_matches(("Comercio e Servicos Ltda",), "Comercio e servicos", city="Sao Carlos",
                                         uf="SP", segment="outros")
