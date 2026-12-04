import csv
import json
import sys
import uuid
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "piloto"))
import rodar  # noqa: E402
from test_schema_temporal import JAN, RECEITA, WEB, _config, _entity, _record, cluster  # noqa: E402,F401


def test_candidates_accept_osm_wikidata_and_skip_shared_email():
    rows = [
        {"atributo": "site_candidato", "valor": "https://osm.example/", "estado": "provavel"},
        {"atributo": "site_candidato", "valor": ["https://wd.example/"], "estado": "confirmado"},
        {"atributo": "dominio_email", "valor": "compartilhado", "estado": "confirmado"},
        {"atributo": "dominio_email", "valor": "loja.example", "estado": "confirmado"},
        {"atributo": "site_candidato", "valor": "https://stale.example/", "estado": "desatualizado"},
    ]
    assert rodar._candidate_inputs(rows) == (
        ["https://osm.example/", "https://wd.example/"], ["loja.example"])


def test_entity_facts_keep_legal_name_and_normalized_address_inputs():
    rows = [
        {"atributo": "nome_fantasia", "valor": "Inove"},
        {"atributo": "razao_social", "valor": "Inove Engenharia Ltda"},
        {"atributo": "endereco", "valor": {"tipo_logradouro": "AV", "logradouro": "Tal",
            "numero": "2700", "complemento": "Sala 03", "cep": "13560000", "municipio": "7079", "uf": "SP"}},
    ]
    facts = rodar._entity_facts(rows, {"segmento": "industria"})
    assert facts == {"name": "Inove", "legal_name": "Inove Engenharia Ltda", "cep": "13560000",
                     "number": "2700", "street": "AV Tal", "complement": "Sala 03",
                     "city": "São Carlos", "uf": "SP", "segment": "industria"}


def test_rows_fetch_company_legal_name_from_related_entity():
    class Result:
        def __init__(self, rows):
            self.rows = rows
        def fetchone(self):
            return self.rows[0] if self.rows else None
        def fetchall(self):
            return self.rows

    class Connection:
        def __init__(self):
            self.calls = []
        def execute(self, query, args):
            self.calls.append((query, args))
            if "FROM public.entity" in query:
                return Result([{"id": 3}])
            if args[0] == 3:
                return Result([{"entity_id": 3, "atributo": "rel_pessoa_juridica",
                                "valor": {"entity_id": 9}}])
            return Result([{"entity_id": 9, "atributo": "razao_social", "valor": "Inove Engenharia"}])

    conn = Connection()
    _, rows = rodar._rows(conn, "CNPJ-FICTICIO")
    assert any(row["atributo"] == "razao_social" and row["valor"] == "Inove Engenharia" for row in rows)
    assert conn.calls[-1][1] == (9, ["razao_social"])


def test_limit_does_not_change_resume_identity(tmp_path, monkeypatch):
    sample = tmp_path / "sample.csv"
    sample.write_text("id,segmento\n123,mercado\n456,mercado\n", encoding="utf-8")
    limited, limited_hash = rodar._read_sample(sample, 1)
    full, full_hash = rodar._read_sample(sample)
    assert len(limited) == 1 and len(full) == 2 and limited_hash == full_hash
    monkeypatch.setattr(rodar, "_configured", lambda *_: {"enabled": False})
    calls = []
    monkeypatch.setenv("ICS_STORAGE_ROOT", "antes")
    monkeypatch.delenv("ICS_STORAGE_ROOT")

    def process(_conn, _verifier, row, *, dry):
        calls.append(row["id"])
        return {"estado": "modo_seco", "validado": False, "observacao_ids": [], "oportunidades": [],
                "site_estados": {}, "estados_observacao": {},
                "telemetria": {"requisicoes": 0, "bytes": 0, "total_s": 0, "falhas": [], "segundos": {}},
                "dry": dry}

    monkeypatch.setattr(rodar, "_run_entity", process)
    args = ["--env", "lab", "--amostra", str(sample)]
    conn = SimpleNamespace()
    assert rodar.main([*args, "--limite", "1"], connection=conn, state_path=tmp_path / "state.sqlite",
                      output_dir=tmp_path / "out") == 0
    assert rodar.main([*args, "--retomar"], connection=conn, state_path=tmp_path / "state.sqlite",
                      output_dir=tmp_path / "out") == 0
    assert calls == ["123", "456"]
    assert rodar.os.environ["ICS_STORAGE_ROOT"].endswith("lab")


@pytest.fixture
def pilot_db(cluster, tmp_path):
    from ics.temporal import load_config

    _, connect = cluster
    name = "pilot_" + uuid.uuid4().hex[:10]
    with connect("postgres", "test_admin") as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE temporal_template OWNER dev_owner").format(
            sql.Identifier(name)))
    try:
        migration = (ROOT / "db" / "pendentes" / "0105_r12_referencia.sql").read_text(encoding="utf-8-sig")
        with connect(name, "dev_owner") as owner:
            owner.execute(migration, prepare=False)
        app = connect(name, "dev_app")
        _config(app, tmp_path, load_config, authority=(RECEITA, WEB))
        yield app
        app.close()
    finally:
        with connect("postgres", "test_admin") as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


class _Storage:
    def __init__(self):
        self.config = SimpleNamespace(cold_remote="crypt:fixture")
        self.objects = {}

    def put(self, data, *, group, reproducible):
        digest = sha256(data).hexdigest()
        self.objects[digest] = data
        return digest

    def get_local(self, digest):
        return self.objects[digest]

    def pack(self, _group):
        return []


def _seed_entity(app, key, url=None):
    entity = _entity(app, key)
    facts = [("nome_fantasia", "Mercado São Carlos"), ("endereco", {
        "logradouro": "Rua Teste", "numero": "10", "bairro": "Centro",
        "cep": "13560000", "municipio": "7079", "uf": "SP"}),
        ("segmento", "restaurantes"), ("relevancia_comercial", "alta")]
    for attribute, value in facts:
        _record(app, entity, value, JAN, attr=attribute, source=RECEITA)
    if url:
        _record(app, entity, [url], JAN, attr="site_candidato", source=WEB)
    return entity


def _read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def test_end_to_end_disposable_postgres_resume_and_dry_mode(pilot_db, tmp_path, monkeypatch):
    from ics.site_verifier import SiteVerifier, _Reply
    import ics.site_verifier as site_module

    app = pilot_db
    confirmed_id, no_candidate_id, blocked_id = "11222333000181", "AB12CD34000199", "AB12CD34000288"
    confirmed_url = "https://confirmed.example/"
    blocked_url = "https://blocked.example/"
    _seed_entity(app, confirmed_id, confirmed_url)
    _seed_entity(app, no_candidate_id)
    _seed_entity(app, blocked_id, blocked_url)

    requests = []
    html = ("<a href='/contato'>Contato</a><p>Mercado São Carlos</p><p>CNPJ/MF 11.222.333/0001-81</p>"
            "<p>CEP 13560-000 nº 10</p>").encode()

    def transport(url, _address, _timeout, _agent):
        requests.append(url)
        host = url.split("/", 3)[2]
        if url.endswith("/robots.txt"):
            body = b"User-agent: *\nDisallow: /\n" if host.startswith("blocked.") else b"User-agent: *\nDisallow:\n"
            return _Reply(200, {"content-type": "text/plain"}, body)
        return _Reply(200, {"content-type": "text/html; charset=utf-8"},
                      b"<p>Contato sem canal de pedidos</p>" if url.endswith("/contato") else html)

    monkeypatch.setattr(site_module, "resolve_public", lambda *_: ["93.184.216.34"])
    config = tmp_path / "sources.toml"
    config.write_text("[sources.site_estabelecimento]\nenabled=true\nmax_pages=2\nmin_interval_s=0\n", encoding="utf-8")
    storage = _Storage()
    fetch_state = tmp_path / "fetch.sqlite3"
    verifier = SiteVerifier(state_path=fetch_state, storage=storage, transport=transport,
                            config_path=config, min_interval_s=0, max_pages=2)
    real_configured = rodar._configured
    enabled = {"value": True}

    def configured(path):
        if Path(path) == ROOT / "config" / "sources.toml":
            return {**real_configured(path), "enabled": enabled["value"]}
        return real_configured(path)

    monkeypatch.setattr(rodar, "_configured", configured)
    sample = tmp_path / "sample.csv"
    sample.write_text("id,segmento\n" + "\n".join(
        f"{key},restaurantes" for key in (confirmed_id, no_candidate_id, blocked_id)) + "\n", encoding="utf-8")
    output = tmp_path / "complete"
    state = tmp_path / "pilot.sqlite3"
    assert rodar.main(["--env", "lab", "--amostra", str(sample)], connection=app, verifier=verifier,
                      state_path=state, output_dir=output) == 0

    rows = {row["id"]: row for row in _read_csv(output / "resultado.csv")}
    assert rows[confirmed_id]["estado"] == "avaliado"
    assert rows[no_candidate_id]["estado"] == "nao_localizado"
    assert rows[blocked_id]["estado"] == "falha"
    assert json.loads(rows[confirmed_id]["site_titularidade"]) == ["confirmado"]
    assert json.loads(rows[blocked_id]["site_disponibilidade"]) == ["nao_verificado"]
    opportunities = json.loads(rows[confirmed_id]["oportunidades"])
    assert any(item["regra_id"] == "restaurante_sem_canal_pedido" and item["confianca"] == "baixa"
               and item["evidencias"] for item in opportunities)
    evidence_ids = {observation_id for item in opportunities for observation_id in item["evidencias"]}
    published_ids = {row["id"] for row in app.execute(
        "SELECT id FROM observation WHERE entity_id=(SELECT id FROM entity WHERE chave_natural=%s)",
        (confirmed_id,)).fetchall()}
    assert evidence_ids <= published_ids
    assert app.execute("SELECT count(*) AS n FROM observation WHERE atributo='site_tecnologias'").fetchone()["n"] == 1
    summary = json.loads((output / "resumo.json").read_text(encoding="utf-8"))
    assert summary["estados_observacao"]["confirmado"] > 0
    assert summary["tipos_falha"]["SiteBlocked"] == 1

    # A queda após processar a segunda entidade mantém as anteriores e impede repetição.
    crash_state = tmp_path / "crash.sqlite3"
    crash_out = tmp_path / "crash"
    real_run = rodar._run_entity

    def crash_after_second(conn, active_verifier, row, *, dry):
        result = real_run(conn, active_verifier, row, dry=dry)
        if row["id"] == no_candidate_id:
            raise SystemExit("falha simulada na segunda entidade")
        return result

    monkeypatch.setattr(rodar, "_run_entity", crash_after_second)
    with pytest.raises(SystemExit, match="falha simulada"):
        rodar.main(["--env", "lab", "--amostra", str(sample)], connection=app, verifier=verifier,
                   state_path=crash_state, output_dir=crash_out)
    before_resume = sum(url.startswith("https://confirmed.example/") for url in requests)
    monkeypatch.setattr(rodar, "_run_entity", real_run)
    assert rodar.main(["--env", "lab", "--amostra", str(sample), "--retomar"], connection=app,
                      verifier=verifier, state_path=crash_state, output_dir=crash_out) == 0
    assert sum(url.startswith("https://confirmed.example/") for url in requests) == before_resume
    resumed = {row["id"]: row for row in _read_csv(crash_out / "resultado.csv")}
    assert resumed[no_candidate_id]["estado"] == "interrompido"
    assert resumed[blocked_id]["estado"] == "falha"

    # With the source disabled, the candidate remains unverified and no HTTP request is made.
    enabled["value"] = False
    dry_sample = tmp_path / "dry.csv"
    dry_sample.write_text(f"id,segmento\n{confirmed_id},restaurantes\n", encoding="utf-8")
    request_count = len(requests)
    dry_output = tmp_path / "dry"
    assert rodar.main(["--env", "lab", "--amostra", str(dry_sample)], connection=app, verifier=verifier,
                      state_path=tmp_path / "dry.sqlite3", output_dir=dry_output) == 0
    dry_result = _read_csv(dry_output / "resultado.csv")[0]
    assert dry_result["estado"] == "modo_seco"
    assert len(requests) == request_count
    dry_summary = json.loads((dry_output / "resumo.json").read_text(encoding="utf-8"))
    assert dry_summary["telemetria"]["segundos_por_estabelecimento_validado"] is None


def test_segmento_sem_protocolo_nao_derruba_a_verificacao():
    assert rodar._protocol_segment("restaurantes") == "restaurantes"
    assert rodar._protocol_segment("laboratorios") == "generico"
