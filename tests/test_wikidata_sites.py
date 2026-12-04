import json
import hashlib
import tomllib
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from psycopg import sql

pytest_plugins = ["test_schema_temporal"]

from ics.wikidata_sites import (
    QUERY_DIR,
    SOURCE,
    _PREFIX_GROUPS,
    _range_query,
    fetch_queries,
    match_candidates,
    normalize_cnpj,
    normalize_cnpj_root,
    normalize_site,
    parse_results,
    summarize,
)


def _fake_cnpj(stem="ABCDEF123456"):
    numbers = [ord(char) - 48 for char in stem]
    digits = []
    for length, weights in ((12, (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)),
                            (13, (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))):
        sequence = numbers if length == 12 else numbers + digits
        remainder = sum(value * weight for value, weight in zip(sequence[:length], weights)) % 11
        digits.append(0 if remainder < 2 else 11 - remainder)
    return stem + "".join(map(str, digits))


def _binding(value):
    return {"type": "literal", "value": value}


def _item(qid, *, name, cnpj=None, site=None, coord=None, dissolved=None, kind=None):
    row = {
        "item": {"type": "uri", "value": f"http://www.wikidata.org/entity/{qid}"},
        "itemLabel": _binding(name),
    }
    for key, value in (("cnpj", cnpj), ("site", site), ("coord", coord),
                       ("dissolved", dissolved), ("businessType", kind)):
        if value is not None:
            row[key] = ({"type": "uri", "value": f"http://www.wikidata.org/entity/{value}"}
                        if key == "businessType" else _binding(value))
    return row


def _fixture():
    cnpj = _fake_cnpj()
    return {"results": {"bindings": [
        _item("Q10001", name="Loja Exemplo", cnpj=cnpj, site="https://loja.café.co.uk/path?utm_source=x",
              coord="Point(-47.88 -22.01)", kind="Q43229"),
        _item("Q10001", name="Loja Exemplo", cnpj=cnpj, site="https://segunda.example.org/",
              coord="Point(-47.88 -22.01)", kind="Q43229"),
        _item("Q10002", name="Registro inválido", cnpj="INVÁLIDO", site="https://bad.example.org/"),
        _item("Q10003", name="Sem site", cnpj=_fake_cnpj("BCDEFG123456")),
        _item("Q10004", name="Empresa encerrada", cnpj=_fake_cnpj("CDEFGH123456"),
              site="https://old.example.net/", dissolved="+2020-01-01T00:00:00Z"),
    ]}}


def test_fixture_parses_cnpjs_sites_multiple_sites_idn_dates_and_entity_type():
    rows = parse_results(json.dumps(_fixture()))
    item = [row for row in rows if row["qid"] == "Q10001"]
    assert normalize_cnpj(_fake_cnpj()) == _fake_cnpj()
    assert normalize_cnpj("INVÁLIDO") is None
    assert {row["site"] for row in item} == {
        "https://loja.xn--caf-dma.co.uk/path", "https://segunda.example.org/",
    }
    assert all(row["domain"] for row in item)
    assert all(row["coordinate"] == (-47.88, -22.01) for row in item)
    assert all(row["is_company_or_organization"] for row in item)
    assert next(row for row in rows if row["qid"] == "Q10004")["date_end"].isoformat() == "2020-01-01"
    assert not any(row["site"] for row in rows if row["qid"] == "Q10003")
    counts = summarize(rows)
    assert counts["itens"] == 4
    assert counts["com_cnpj_valido"] == 3
    assert counts["com_site"] == 3  # Q10002 has a site despite its invalid CNPJ.
    assert counts["sites_candidatos"] == 4


def test_matching_uses_cnpj_or_exact_name_near_coordinates_only():
    rows = parse_results(_fixture())
    cnpj = _fake_cnpj()
    establishments = [
        {"entity_id": 1, "cnpj": cnpj},
        {"entity_id": 2, "nome_fantasia": "Mercado Exemplo", "coordinate": (-47.88, -22.01)},
        {"entity_id": 3, "nome_fantasia": "Mercado Exemplo", "coordinate": (1.0, 1.0)},
    ]
    records = [
        {"qid": "Q20001", "label": "Loja qualquer", "cnpj": cnpj, "cnpj_raw": cnpj,
         "site": "https://cnpj.example/", "coordinate": None, "date_end": None},
        {"qid": "Q20002", "label": "Mercado Exemplo", "cnpj": None, "cnpj_raw": None,
         "site": "https://perto.example/", "coordinate": (-47.881, -22.011), "date_end": None},
        {"qid": "Q20003", "label": "Mercado Exemplo", "cnpj": None, "cnpj_raw": None,
         "site": "https://longe.example/", "coordinate": (-46.0, -23.0), "date_end": None},
        {"qid": "Q20004", "label": "Mercado Exemplo", "cnpj": None, "cnpj_raw": "INVÁLIDO",
         "site": "https://inválido.example/", "coordinate": (-47.88, -22.01), "date_end": None},
        {"qid": "Q20005", "label": "Sem coordenada", "cnpj": None, "cnpj_raw": None,
         "site": "https://sem-ponto.example/", "coordinate": None, "date_end": None},
    ]
    matches = match_candidates(records, establishments)
    assert {(row["qid"], row["entity_id"], row["estado"]) for row in matches} == {
        ("Q20001", 1, "confirmado"), ("Q20002", 2, "provavel"),
    }
    stale = match_candidates([{**records[0], "date_end": __import__("datetime").date(2020, 1, 1)}],
                              establishments, reference=__import__("datetime").date(2026, 12, 3))
    assert stale[0]["estado"] == "desatualizado"


def test_matching_by_cnpj_root_is_probable():
    first = _fake_cnpj("ABCDEF123456")
    second = _fake_cnpj("ABCDEF129876")
    assert first[:8] == second[:8]
    record = {"qid": "Q30001", "cnpj": first, "cnpj_raw": first, "site": "https://rede.example/",
              "coordinate": None, "date_end": None}
    matches = match_candidates([record], [{"entity_id": 5, "cnpj": second}])
    assert normalize_cnpj_root(second) == first[:8]
    assert [(row["match_level"], row["estado"]) for row in matches] == [("cnpj_raiz", "provavel")]


@pytest.mark.parametrize(("site_count", "expected"), [(3, 1), (4, 0)])
def test_root_match_is_suppressed_above_three_distinct_sites(site_count, expected):
    branch = _fake_cnpj("ABCDEF120006")
    root_cnpjs = [_fake_cnpj(f"ABCDEF12{index:04d}") for index in range(1, 6)]
    records = [{"qid": f"Q{index + 1}", "cnpj": branch, "site": f"https://site{index}.example/"}
               for index in range(site_count)]
    establishments = [{"entity_id": index, "cnpj": cnpj} for index, cnpj in enumerate(root_cnpjs)]
    assert len(match_candidates(records, establishments)) == expected * site_count * len(establishments)


def test_exact_cnpj_match_survives_shared_root():
    exact = _fake_cnpj("ABCDEF120001")
    other = _fake_cnpj("ABCDEF120002")
    unmatched = _fake_cnpj("ABCDEF120003")
    records = [{"qid": f"Q{index}", "cnpj": unmatched, "site": f"https://site{index}.example/"}
               for index in range(4)]
    records.append({"qid": "Q99", "cnpj": exact, "site": "https://exact.example/"})
    matches = match_candidates(records, [{"entity_id": 1, "cnpj": exact}, {"entity_id": 2, "cnpj": other}])
    assert [(row["qid"], row["entity_id"], row["match_level"]) for row in matches] == [("Q99", 1, "cnpj")]


def test_user_agent_contact_is_confined_to_wikidata_source():
    config_path = Path(__file__).resolve().parents[1] / "config" / "sources.toml"
    with config_path.open("rb") as source:
        sources = tomllib.load(source)["sources"]
    assert sources[SOURCE]["user_agent"] == "ICS/0.0.1 (https://github.com/ZGroote)"
    assert sources[SOURCE]["allowed_hosts"] == ["query.wikidata.org"]
    assert (sources[SOURCE]["rpm"], sources[SOURCE]["rpd"]) == (1, 10)
    assert all("github.com/ZGroote" not in source.get("user_agent", "")
               for name, source in sources.items() if name != SOURCE)


def test_user_contact_occurs_only_in_wikidata_configuration():
    root = Path(__file__).resolve().parents[1]
    contact = "github.com/ZGroote"
    occurrences = []
    for directory in ("ics", "config", "scripts"):
        for path in (root / directory).rglob("*"):
            if path.is_file():
                try:
                    if contact in path.read_text(encoding="utf-8"):
                        occurrences.append(path.relative_to(root).as_posix())
                except UnicodeDecodeError:
                    continue
    assert occurrences == ["config/sources.toml"]
    config_text = (root / "config/sources.toml").read_text(encoding="utf-8")
    assert config_text.count(contact) == 1
    assert '[sources.wikidata]' in config_text[:config_text.index(contact)]


class _FakeFetcher:
    def __init__(self, failure):
        self.failure = failure
        self.calls = []

    def fetch(self, source, url):
        from urllib.parse import parse_qs, urlsplit
        query = parse_qs(urlsplit(url).query)["query"][0]
        self.calls.append(query)
        if len(self.calls) == 2:
            raise self.failure
        body = json.dumps({"results": {"bindings": []}}).encode()
        return SimpleNamespace(status=200, body_bytes=body, sha256=hashlib.sha256(body).hexdigest())


@pytest.mark.parametrize("failure", ["504", "503", "timeout"])
def test_national_transient_failure_is_partitioned(failure):
    from ics.fetch import FetchError
    from ics.wikidata_sites import WikidataError

    if failure in {"503", "504"}:
        exception = WikidataError(f"WDQS respondeu HTTP {failure}")
    else:
        try:
            raise TimeoutError("timed out")
        except TimeoutError as timeout:
            exception = FetchError("Falha de transporte para wikidata")
            exception.__cause__ = timeout
    fake = _FakeFetcher(exception)
    rows, evidence = fetch_queries(fake)
    assert not rows
    assert len(fake.calls) == 10
    assert len(evidence) == 9
    assert all("VALUES ?cnpjFirst" in query for query in fake.calls[2:])


def test_national_nontransient_failure_stops_without_partitions():
    from ics.wikidata_sites import WikidataError

    fake = _FakeFetcher(WikidataError("WDQS respondeu HTTP 400"))
    with pytest.raises(WikidataError):
        fetch_queries(fake)
    assert len(fake.calls) == 2


def test_casar_dev_dry_run_only_reports_counts(monkeypatch, capsys):
    import ics.importers.cnpj as importer
    import ics.wikidata_sites as wikidata

    class Connection:
        closed = False

        def close(self):
            self.closed = True

    conn = Connection()
    shared_cnpj = _fake_cnpj("ABCDEF120006")
    rows = [{"qid": f"Q{index}", "cnpj": shared_cnpj, "cnpj_raw": shared_cnpj,
             "site": f"https://loja{index}.example/", "coordinate": None, "date_end": None,
             "evidence_sha256": "a" * 64, "evidence_bytes": 100} for index in range(4)]
    monkeypatch.setattr(wikidata, "fetch_queries", lambda fetcher: (rows, [("a" * 64, 100)]))
    monkeypatch.setattr(wikidata, "load_establishments", lambda *args: [
        {"entity_id": index, "cnpj": _fake_cnpj(f"ABCDEF12{index:04d}")} for index in range(1, 4)
    ])
    monkeypatch.setattr(importer, "app_connection", lambda environment: conn)
    monkeypatch.setattr(wikidata, "publish_matches", lambda *args, **kwargs: pytest.fail("dry-run published"))

    report = wikidata.main(["--casar", "--env", "dev", "--dry-run"], fetcher=object())
    assert report["casamentos"] == 0 and report["dry_run"] is True
    assert report["raiz_compartilhada"] == {
        "raizes": 1, "estabelecimentos_afetados": 3, "sites": 4,
    }
    assert conn.closed
    assert '"dry_run": true' in capsys.readouterr().out


def test_queries_scope_expected_properties_and_cnpj_range_split():
    city = (QUERY_DIR / "01_sao_carlos.rq").read_text(encoding="utf-8")
    brazil = (QUERY_DIR / "02_brasil_cnpj_site.rq").read_text(encoding="utf-8")
    assert "P131*" in city and 'P1585 "3548906"' in city and "P6204" in city and "P856" in city
    assert "P17 wd:Q155" in brazil and "wdt:P6204 ?cnpj" in brazil and "wdt:P856 ?site" in brazil
    assert len(_PREFIX_GROUPS) == 8
    assert 'FILTER(?item != ?municipality)' in city
    assert 'wikibase:language "pt-br,pt,en"' in city
    parts = [_range_query(brazil, group) for group in _PREFIX_GROUPS]
    assert all("VALUES ?cnpjFirst" in part and "STRSTARTS" in part for part in parts)


def test_postgres_integration_as_app_publishes_per_response_evidence(cluster, tmp_path):
    from test_schema_temporal import JAN, _config, _entity
    from ics.temporal import load_config
    from ics.wikidata_sites import publish_matches

    _, connect = cluster
    database = "wikidata_test_" + uuid.uuid4().hex[:10]
    with connect("postgres", "test_admin") as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE temporal_template OWNER dev_owner").format(
            sql.Identifier(database),
        ))
    try:
        with connect(database, "dev_app") as app:
            _config(app, tmp_path, load_config)
            entity = _entity(app)
            response_hash = "b" * 64
            second_hash = "c" * 64
            runs = publish_matches(app, [{
                "entity_id": entity, "qid": "Q12345", "site": "https://loja.example/",
                "estado": "provavel", "match_level": "cnpj_raiz",
                "evidence_sha256": response_hash, "evidence_bytes": 321,
            }, {
                "entity_id": entity, "qid": "Q54321", "site": "https://rede.example/",
                "estado": "provavel", "match_level": "cnpj_raiz",
                "evidence_sha256": second_hash, "evidence_bytes": 654,
            }], reference=JAN)
            # mesma entidade em duas respostas: um lote, uma observação com os dois sites
            assert len(runs) == 1
            assert app.execute("SELECT current_user").fetchone()["current_user"] == "dev_app"
            observations = app.execute(
                "SELECT evidence_sha256, evidence_ref, valor FROM observation WHERE entity_id=%s AND atributo='site_candidato' ORDER BY evidence_sha256",
                (entity,),
            ).fetchall()
            assert [(row["evidence_sha256"], row["evidence_ref"], row["valor"]) for row in observations] == [
                (response_hash, f"storage://sha256/{response_hash}#qids=Q12345;storage://sha256/{second_hash}#qids=Q54321",
                 ["https://loja.example/", "https://rede.example/"]),
            ]
            _check_loader(app)
            assert app.execute("SELECT estado FROM ingestion_run WHERE id=%s", (runs[0],)).fetchone()["estado"] == "concluida"
    finally:
        with connect("postgres", "test_admin") as admin:
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(database)))


def _check_loader(app):
    from psycopg.types.json import Jsonb

    from ics.wikidata_sites import load_establishments
    from test_schema_temporal import JAN, _entity, _publish, _record, _run

    company = _entity(app, "ABCDEF12", kind="pessoa_juridica")
    _record(app, company, "Razão Inventada", JAN, attr="razao_social", effective=JAN)
    branch = _entity(app, "ABCDEF12000199")
    _record(app, branch, "Loja Inventada", JAN, attr="nome_fantasia", effective=JAN)
    _record(app, branch, {"logradouro": "UM", "numero": "1", "bairro": "C", "cep": "13560000",
                          "municipio": "7079", "uf": "SP"}, JAN, attr="endereco", effective=JAN)
    run = _run(app, "receita_cnpj")
    app.execute("""SELECT * FROM registrar_observacao(%s::bigint, 'rel_pessoa_juridica', %s::jsonb, 'receita_cnpj',
                   %s::date, %s::bigint, 'p1', 'e1', p_valor_entity_id => %s::bigint)""",
                (branch, None, JAN, run, company))
    _publish(app, run)
    row, = load_establishments(app)
    # sem coordenada continua na lista; nome e razão social chegam como texto
    assert (row["entity_id"], row["nome_fantasia"], row["razao_social"], row["lon"]) == (
        branch, "Loja Inventada", "Razão Inventada", None)
