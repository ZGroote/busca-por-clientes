"""Aceite F1-07f em bases descartáveis. Ative com ICS_TEST_R12_PENDING=1."""

import hashlib
import os
from contextlib import contextmanager
from datetime import date, timedelta

import pytest
from psycopg import sql

from test_importer_cnpj import (  # noqa: F401
    BASIC,
    DEC,
    DEC_REF,
    NOV,
    NOV_REF,
    _company_with_nature,
    _establishment,
    _facts,
    _month,
    _published,
    importer,
    scenario,
)
from test_schema_temporal import (  # noqa: F401
    APR,
    FEB,
    JAN,
    MAR,
    ROOT,
    _config,
    _count,
    _cutoff,
    _entity,
    _one,
    _record,
    cluster,
)


pytestmark = pytest.mark.skipif(
    os.environ.get("ICS_TEST_R12_PENDING") != "1",
    reason="0105 pendente: rode este módulo com ICS_TEST_R12_PENDING=1",
)
OPTIONS = ("opcao_simples", "opcao_mei")


@pytest.fixture(scope="session")
def pending_sql():
    path = ROOT / "db" / "pendentes" / "0105_r12_referencia.sql"
    assert path.is_file(), f"Migração pendente ausente: {path}"
    return path.read_text(encoding="utf-8-sig")


@contextmanager
def _database(cluster, pending_sql, name):
    _, connect = cluster
    with connect("postgres", "test_admin") as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE temporal_template OWNER dev_owner").format(
            sql.Identifier(name),
        ))
    with connect(name, "dev_owner") as owner, owner.transaction():
        owner.execute(pending_sql, prepare=False)
    with connect(name, "dev_app") as app:
        yield app


@pytest.fixture
def app(cluster, pending_sql, request, tmp_path):
    from ics.temporal import load_config

    name = "r12_" + hashlib.sha256(request.node.nodeid.encode()).hexdigest()[:12]
    with _database(cluster, pending_sql, name) as conn:
        _config(conn, tmp_path, load_config)
        yield conn


def _id_and_value(row):
    return row["observation_id"], row["valor"]


def test_referencia_antiga_publicada_depois_nao_vence_e_corte_antigo_permanece(app):
    entity = _entity(app)
    initial = _record(app, entity, "Inicial", JAN, effective=JAN)["observation_id"]
    initial_cutoff = _cutoff(app)
    recent = _record(app, entity, "Recente", MAR, effective=FEB)["observation_id"]
    recent_cutoff = _cutoff(app)
    _record(app, entity, "Importação tardia", FEB, effective=JAN)
    assert _id_and_value(_one(app, APR)) == (recent, "Recente")
    assert _id_and_value(_one(app, APR, recent_cutoff)) == (recent, "Recente")
    assert _id_and_value(_one(app, APR, initial_cutoff)) == (initial, "Inicial")


def test_mesma_referencia_prefere_publicacao_mais_nova_mesmo_com_data_efetiva_menor(app):
    entity = _entity(app)
    first = _record(app, entity, "Primeira publicação", MAR, effective=FEB)["observation_id"]
    cutoff = _cutoff(app)
    latest = _record(app, entity, "Segunda publicação", MAR, effective=JAN)["observation_id"]
    assert _id_and_value(_one(app, APR, cutoff)) == (first, "Primeira publicação")
    assert _id_and_value(_one(app, APR)) == (latest, "Segunda publicação")


def test_registrar_compara_com_maior_referencia_em_vez_do_ultimo_lote(app):
    entity = _entity(app)
    newest = _record(app, entity, "Vigente", MAR, effective=JAN)["observation_id"]
    _record(app, entity, "Atrasada", FEB, effective=JAN)
    result = _record(app, entity, "Vigente", APR, effective=JAN)
    assert result == {"observation_id": None, "verification_id": None}
    assert _count(app, "observation") == 2
    assert _id_and_value(_one(app, APR)) == (newest, "Vigente")


def _option_rows(app):
    return app.execute(
        """SELECT o.id, o.atributo, o.valor, o.referencia, o.evidence_ref, o.valido_desde_max,
                  o.extrator_versao
           FROM observation o JOIN entity e ON e.id = o.entity_id
           WHERE e.chave_natural = %s AND o.atributo = ANY(%s) ORDER BY o.id""",
        (BASIC, list(OPTIONS)),
    ).fetchall()


def _value_at(app, attr, when, *, basic=BASIC):
    row = _facts(app, when).get((basic, attr))
    return None if row is None else row["valor"]


def _assert_interval(app, attr, start, end):
    for day, value in [
        (start - timedelta(days=1), None), (start, True), (start + timedelta(days=1), True),
        (end - timedelta(days=1), True), (end, False), (end + timedelta(days=1), False),
    ]:
        assert _value_at(app, attr, day) is value, (attr, day)


def test_intervalo_simples_mei_bordas_e_sem_fatos_novos_no_mes_seguinte_ou_replay(
    scenario, importer, cluster, pending_sql, tmp_path,
):
    app, fetcher, storage, _, _, run = scenario
    options = [BASIC, "N", "20240110", "20240320", "N", "20240211", "20240425"]
    fetcher.months.update({NOV: _month(simples=[options]), DEC: _month(DEC_REF, simples=[options])})
    run()
    periods = [(date(2024, 1, 10), date(2024, 3, 20)), (date(2024, 2, 11), date(2024, 4, 25))]
    initial = _option_rows(app)
    assert {row["atributo"] for row in initial} == set(OPTIONS)
    assert {row["extrator_versao"] for row in initial} == {"cnpj-v5"}
    for attr, (start, end) in zip(OPTIONS, periods):
        _assert_interval(app, attr, start, end)
    assert run(DEC)["observacoes_novas"] == 0
    assert _option_rows(app) == initial

    attempts = fetcher.attempts.copy()
    with _database(cluster, pending_sql, "r12_replay_probe") as replay_conn:
        def replay(month):
            return importer(
                ["--env", "dev", "--from-recorte", "--mes", month],
                conn=replay_conn, workdir=tmp_path / "replay", storage=storage,
                sleep=lambda _: pytest.fail("Espera inesperada no replay"),
            )

        assert replay(NOV)["bytes_trafegados"] == 0
        replay_initial = _option_rows(replay_conn)
        assert {row["atributo"] for row in replay_initial} == set(OPTIONS)
        replay_next = replay(DEC)
        assert replay_next["bytes_trafegados"] == replay_next["observacoes_novas"] == 0
        assert _option_rows(replay_conn) == replay_initial
        for attr, (start, end) in zip(OPTIONS, periods):
            _assert_interval(replay_conn, attr, start, end)
        assert replay(DEC)["status"] == "ja_publicado"
        assert _option_rows(replay_conn) == replay_initial
        assert [row["referencia"] for row in _published(replay_conn)] == [NOV_REF, DEC_REF]
    assert fetcher.attempts == attempts


def test_mudanca_so_na_data_de_inicio_e_reopcao_sao_observadas(scenario):
    app, fetcher, _, _, _, run = scenario
    initial = [BASIC, "N", "20240210", "20240620", "N", "20240311", "20240725"]
    changed = [BASIC, "N", "20240110", "20240620", "N", "20240211", "20240725"]
    renewed = [BASIC, "S", "20270103", "00000000", "S", "20270107", "00000000"]
    jan_ref = date(2027, 1, 14)
    fetcher.months.update({
        NOV: _month(simples=[initial]),
        DEC: _month(DEC_REF, simples=[changed]),
        "2027-01": _month(jan_ref, simples=[renewed]),
    })
    run()
    before = _cutoff(app)
    newly_covered = [date(2024, 1, 15), date(2024, 2, 15)]
    for attr, day in zip(OPTIONS, newly_covered):
        assert _value_at(app, attr, day) is None

    assert run(DEC)["observacoes_novas"] == 2
    for attr, day in zip(OPTIONS, newly_covered):
        assert _value_at(app, attr, day) is True
        assert not app.execute(
            """SELECT 1 FROM estado_em(%s, %s) s JOIN entity e ON e.id = s.entity_id
               WHERE e.chave_natural = %s AND s.atributo = %s""",
            (day, before, BASIC, attr),
        ).fetchall()

    assert run("2027-01")["observacoes_novas"] == 2
    for attr, day in zip(OPTIONS, (date(2027, 1, 3), date(2027, 1, 7))):
        assert _value_at(app, attr, day - timedelta(days=1)) is False
        assert _value_at(app, attr, day) is True
        assert _value_at(app, attr, jan_ref) is True
    assert {row["referencia"] for row in _option_rows(app)} == {NOV_REF, DEC_REF, jan_ref}


def test_n_com_datas_ausentes_ou_incoerentes_nao_inventa_inicio(scenario):
    app, fetcher, _, _, _, run = scenario
    keys = ["IN00AA01", "IN00AA02", "IN00AA03"]
    exclusions = [
        [keys[0], "N", "", "20240420", "N", "", "20240420"],
        [keys[1], "N", "", "", "N", "", ""],
        [keys[2], "N", "20240520", "20240420", "N", "20240520", "20240420"],
    ]
    fetcher.months[NOV] = _month(
        establishments=[_establishment(key) for key in keys],
        companies=[_company_with_nature(key) for key in keys],
        simples=exclusions,
    )
    run()
    exclusion = date(2024, 4, 20)
    for key, effective in zip(keys, (exclusion, NOV_REF, exclusion)):
        for attr in OPTIONS:
            assert _value_at(app, attr, effective - timedelta(days=1), basic=key) is None
            assert _value_at(app, attr, effective, basic=key) is False
            assert _value_at(app, attr, NOV_REF, basic=key) is False
