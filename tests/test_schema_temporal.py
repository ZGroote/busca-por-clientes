"""Contrato F1-06a em PostgreSQL descartável com dados sintéticos."""

import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
import uuid
from contextlib import suppress
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


ROOT = Path(__file__).resolve().parents[1]
JAN = date(2026, 1, 1)
FEB = date(2026, 2, 1)
MAR = date(2026, 3, 1)
APR = date(2026, 4, 1)
FORGED = datetime(2000, 1, 1, tzinfo=timezone.utc)
RECEITA = "receita_cnpj"
WEB = "site_sintetico"
OUTRA = "fonte_sintetica"
DIGEST = "a" * 64
CLUSTER_PREFIX = "ics-temporal-pg-"


def _pid_alive(pid):
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True

    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not handle:
        return ctypes.get_last_error() != 87  # ERROR_INVALID_PARAMETER: PID inexistente.
    try:
        return kernel.WaitForSingleObject(handle, 0) != 0
    finally:
        kernel.CloseHandle(handle)


def _server_stopped(pg_ctl, data, env):
    if not (data / "postmaster.pid").exists():
        return True
    status = subprocess.run(
        [str(pg_ctl), "-D", str(data), "status"], env=env,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10,
    )
    return status.returncode == 3


def _remove_stale_clusters(temp_root, pg_ctl, env):
    for candidate in temp_root.glob(f"{CLUSTER_PREFIX}*"):
        match = re.fullmatch(rf"{CLUSTER_PREFIX}([1-9][0-9]*)-[a-z0-9_]+", candidate.name)
        if not match or not candidate.is_dir() or candidate.is_symlink() or candidate.is_junction():
            continue
        if candidate.resolve().parent != temp_root or _pid_alive(int(match[1])):
            continue
        data = candidate / "data"
        if data.is_symlink() or data.is_junction():
            continue
        if _server_stopped(pg_ctl, data, env):
            with suppress(FileNotFoundError):
                shutil.rmtree(candidate)


@pytest.fixture(scope="session")
def cluster():
    directory = Path(os.environ.get("ICS_PG_BIN") or r"C:\ics\pgsql\bin").resolve()
    suffix = ".exe" if os.name == "nt" else ""
    tools = {name: directory / (name + suffix) for name in ("initdb", "pg_ctl", "postgres", "psql")}
    missing = [str(path) for path in tools.values() if not path.is_file()]
    if missing:
        pytest.skip("Binários PostgreSQL ausentes (ICS_PG_BIN): " + ", ".join(missing))
    migrations = sorted(
        path for path in (ROOT / "db" / "migrations").glob("01[0-9][0-9]_*.sql")
    )
    assert migrations, "Implementação F1-06a ainda sem migrações 0100–0199"

    env = {key: value for key, value in os.environ.items() if not key.startswith("PG")}
    temp_root = Path(tempfile.gettempdir()).resolve()
    if os.name == "nt" and temp_root.is_relative_to(Path(r"C:\ics").resolve()):
        pytest.fail(f"Raiz temporária de testes proibida: {temp_root}")
    _remove_stale_clusters(temp_root, tools["pg_ctl"], env)
    work = temp_root / f"{CLUSTER_PREFIX}{os.getpid()}-{uuid.uuid4().hex}"
    work.mkdir()
    data = work / "data"
    log = work / "postgres.log"
    server = None

    def command(name, *args):
        output = work / f"{name}.log"
        # No Windows o servidor pode herdar os handles do pg_ctl.
        with output.open("ab") as stream:
            result = subprocess.run(
                [str(tools[name]), *map(str, args)], cwd=work, env=env,
                stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT, timeout=90,
            )
        if result.returncode:
            server_log = log.read_text(errors="replace") if log.exists() else ""
            pytest.fail(
                f"{name} saiu com {result.returncode}\n{output.read_text(errors='replace')}\n"
                f"{server_log}", pytrace=False,
            )

    def connect(dbname, user):
        return psycopg.connect(
            host="127.0.0.1", hostaddr="127.0.0.1", port=port, dbname=dbname,
            user=user, autocommit=True, connect_timeout=5, row_factory=dict_row,
        )

    try:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        command("initdb", "-D", data, "-U", "test_admin", "-A", "trust", "--no-locale", "-E", "UTF8")
        with (data / "postgresql.conf").open("a", encoding="ascii") as config:
            config.write(f"\nlisten_addresses = '127.0.0.1'\nport = {port}\nunix_socket_directories = ''\n")
        with log.open("ab") as output:
            server = subprocess.Popen(
                [str(tools["postgres"]), "-D", str(data)], cwd=work, env=env,
                stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            )
        deadline = time.monotonic() + 60
        while True:
            if server.poll() is not None or time.monotonic() >= deadline:
                pytest.fail(f"PostgreSQL descartável não iniciou:\n{log.read_text(errors='replace')}", pytrace=False)
            try:
                with connect("postgres", "test_admin") as admin:
                    actual = admin.execute("SHOW data_directory").fetchone()["data_directory"]
                    assert Path(actual).resolve() == data.resolve()
                break
            except psycopg.OperationalError:
                time.sleep(0.1)
        with connect("postgres", "test_admin") as admin:
            admin.execute("CREATE ROLE dev_owner LOGIN NOSUPERUSER")
            admin.execute("CREATE ROLE dev_app LOGIN NOSUPERUSER")
            admin.execute("CREATE DATABASE temporal_template OWNER dev_owner")
        with connect("temporal_template", "test_admin") as admin:
            admin.execute("CREATE EXTENSION postgis")
        for migration in migrations:
            command(
                "psql", "-X", "-h", "127.0.0.1", "-p", port, "-U", "dev_owner",
                "-d", "temporal_template", "-v", "ON_ERROR_STOP=1", "-1", "-f", migration,
            )
        yield port, connect
    finally:
        try:
            if not _server_stopped(tools["pg_ctl"], data, env):
                try:
                    command("pg_ctl", "-D", data, "-w", "-m", "fast", "stop")
                except (pytest.fail.Exception, subprocess.TimeoutExpired):
                    if not _server_stopped(tools["pg_ctl"], data, env):
                        command("pg_ctl", "-D", data, "-w", "-m", "immediate", "stop")
        finally:
            if server is not None:
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.terminate()
                    server.wait(timeout=10)
            if work.resolve().parent == temp_root and _server_stopped(tools["pg_ctl"], data, env):
                shutil.rmtree(work)


@pytest.fixture
def db(cluster, request, tmp_path):
    from ics.temporal import load_config

    port, connect = cluster
    name = "temporal_" + request.node.name[5:7]
    with connect("postgres", "test_admin") as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE temporal_template OWNER dev_owner").format(
            sql.Identifier(name),
        ))
    with connect(name, "dev_app") as app, connect(name, "dev_owner") as owner:
        version = _config(app, tmp_path, load_config)
        assert re.fullmatch(r"[0-9a-f]{64}", version)
        yield app, owner, name, port, version


def _config(app, path, load_config, authority=(RECEITA, WEB)):
    resolution = path / "resolution.toml"
    resolution.write_text(
        f"[autoridade]\ndefault = {json.dumps(authority)}\n"
        '[verificacao]\npor_presenca = ["receita_cnpj"]\n',
        encoding="utf-8",
    )
    freshness = path / "freshness.toml"
    freshness.write_text("[prazo_dias]\ndefault = 1000\nendereco = 30\n", encoding="utf-8")
    return load_config(app, resolution_path=resolution, freshness_path=freshness)


def _entity(app, key="AB12CD34000199", kind="estabelecimento_cadastral"):
    return app.execute(
        "INSERT INTO entity (tipo, chave_natural) VALUES (%s, %s) RETURNING id",
        (kind, key),
    ).fetchone()["id"]


def _run(app, source):
    return app.execute(
        """INSERT INTO ingestion_run
           (fonte, url, coletado_em, metodo, sha256_origem, bytes, versao_codigo,
            versao_schema, estado)
           VALUES (%s, 'https://example.invalid/snapshot', now(), 'fixture',
                   %s, 100, 'teste', 'v1', 'em_andamento')
           RETURNING id""",
        (source, DIGEST),
    ).fetchone()["id"]


def _publish(app, run):
    app.execute("SELECT publicar_lote(%s)", (run,))
    return app.execute("SELECT publicado_em FROM ingestion_run WHERE id = %s", (run,)).fetchone()["publicado_em"]


def _record(app, entity, value, ref, *, attr="nome", source=RECEITA,
            effective=None, state="confirmado", precision=1, corrects=None,
            absence=None, run=None, evidence_ref=None):
    own_run = run is None
    if own_run:
        run = _run(app, source)
    result = app.execute(
        """SELECT * FROM registrar_observacao(
               %s::bigint, %s, %s::jsonb, %s, %s, %s::bigint, 'p1', 'e1', %s::date,
               %s, %s::smallint, %s, %s, %s::bigint,
               p_ausencia => %s::text)""",
        (entity, attr, Jsonb(value) if value is not None else None, source,
         ref, run, effective, state, precision, DIGEST, evidence_ref, corrects, absence),
    ).fetchone()
    if own_run:
        _publish(app, run)
    return result


def _at(app, world, known=None, *, function="estado_em", version=None):
    params = [world]
    if known is not None:
        params.append(known)
    if version is not None:
        assert known is not None
        params.append(version)
    query = sql.SQL("SELECT * FROM {}({}) ORDER BY entity_id, atributo").format(
        sql.Identifier(function), sql.SQL(", ").join(sql.Placeholder() for _ in params),
    )
    return app.execute(query, params).fetchall()


def _one(app, world, known=None, **kwargs):
    row, = _at(app, world, known, **kwargs)
    return row


def _count(app, table):
    return app.execute(sql.SQL("SELECT count(*) AS n FROM {}").format(sql.Identifier(table))).fetchone()["n"]


def _cutoff(app):
    return app.execute("SELECT clock_timestamp() AS stamp").fetchone()["stamp"]


def _snapshot(app, ref, coverage="completa", *, run=None, seen=None):
    own_run = run is None
    if own_run:
        run = _run(app, RECEITA)
    layout, digest = (None, None) if coverage == "lacuna" else ("v1", DIGEST)
    snapshot = app.execute(
        """INSERT INTO snapshot
           (fonte, referencia, layout_versao, manifesto_sha256, obtido_em, cobertura, ingestion_run_id)
           VALUES (%s, %s, %s, %s, now(), %s, %s) RETURNING id""",
        (RECEITA, ref, layout, digest, coverage, run),
    ).fetchone()["id"]
    if seen is not None:
        _seen(app, seen, snapshot)
    if own_run:
        _publish(app, run)
    return snapshot


def _seen(app, entity, snapshot):
    app.execute("INSERT INTO establishment_seen (entity_id, snapshot_id) VALUES (%s, %s)", (entity, snapshot))


def _presence(app, entity, known=None):
    if known is None:
        query, args = "SELECT * FROM presenca(%s, %s)", (entity, RECEITA)
    else:
        query, args = "SELECT * FROM presenca(%s, %s, %s)", (entity, RECEITA, known)
    rows = app.execute(query + " ORDER BY referencia", args)
    return [(row["referencia"], row["status"]) for row in rows]


def _address(street, municipality="7079"):
    return {
        "logradouro": street, "numero": "10", "bairro": "Centro", "cep": "00000000",
        "municipio": municipality, "uf": "SP",
    }


def _window(app, observation):
    return app.execute(
        """SELECT valido_desde_min, valido_desde_max, data_efetiva_conhecida
           FROM observation WHERE id = %s""", (observation,),
    ).fetchone()


def test_01_reconstroi_primeiro_mes(db):
    app, _, _, _, version = db
    entity = _entity(app)
    first = _record(app, entity, "Loja A", JAN)["observation_id"]
    second = _record(app, entity, "Loja B", FEB)["observation_id"]
    assert first != second
    assert _at(app, date(2025, 12, 31)) == []
    assert _window(app, first)["valido_desde_min"] is None
    for month, value, chosen in [(JAN, "Loja A", first), (FEB, "Loja B", second)]:
        row = _one(app, month)
        assert (row["entity_id"], row["atributo"], row["valor"]) == (entity, "nome", value)
        assert (row["observation_id"], row["incerto"], row["regra_versao"]) == (chosen, False, version)
    assert _count(app, "observation") == 2
    assert _count(app, "verification") == 0


def test_02_verificacoes_idempotentes_e_presenca_da_receita(db):
    app, *_ = db
    common = _entity(app)
    receita = _entity(app, "AB12CD34000288")
    first_run = _run(app, WEB)
    first = _record(app, common, "Loja A", JAN, source=WEB, run=first_run)["observation_id"]
    _record(app, common, "Loja A", JAN, source=WEB, run=first_run)
    with pytest.raises(psycopg.Error):
        _record(app, common, "Outro valor", JAN, source=WEB, run=first_run)
    _publish(app, first_run)
    assert first is not None
    assert _record(app, common, "Loja A", JAN, source=WEB) == {
        "observation_id": None, "verification_id": None,
    }
    for month in (FEB, MAR):
        run = _run(app, WEB)
        result = _record(app, common, "Loja A", month, source=WEB, run=run)
        assert result["observation_id"] is None
        assert result["verification_id"] is not None
        _record(app, common, "Loja A", month, source=WEB, run=run)
        _publish(app, run)
    for month in (JAN, FEB, MAR):
        run = _run(app, RECEITA)
        _snapshot(app, month, run=run, seen=receita)
        result = _record(app, receita, "Loja B", month, run=run)
        assert (result["observation_id"] is not None) == (month == JAN)
        assert result["verification_id"] is None
        _publish(app, run)
    rows = app.execute(
        "SELECT observation_id, verificado_em, resultado FROM verification ORDER BY verificado_em"
    ).fetchall()
    assert rows == [{"observation_id": first, "verificado_em": day, "resultado": "confirmado"}
                    for day in (FEB, MAR)]
    assert _count(app, "observation") == 2
    current = {row["entity_id"]: row for row in _at(app, MAR)}
    assert {key: (row["valor"], row["ultima_confirmacao"]) for key, row in current.items()} == {
        common: ("Loja A", MAR), receita: ("Loja B", MAR),
    }


def test_03_fato_antigo_so_aparece_apos_publicacao(db):
    app, *_ = db
    entity = _entity(app)
    run = _run(app, RECEITA)
    late = _record(app, entity, "ativa", MAR, attr="situacao", effective=JAN, run=run)["observation_id"]
    before = _cutoff(app)
    assert _at(app, FEB, before) == []
    published = _publish(app, run)
    assert published > before
    assert _at(app, FEB, before) == []
    seen = _one(app, FEB, published)
    assert (seen["observation_id"], seen["valor"], seen["valido_desde_max"]) == (late, "ativa", JAN)


def test_04_precedencia_fixa_conflito_e_consolidacao(db):
    app, _, _, _, version = db
    entity = _entity(app)
    old = _record(app, entity, "Cadastral", JAN, precision=1)["observation_id"]
    _record(app, entity, "Site", FEB, source=WEB, precision=9)
    resolved = _one(app, MAR)
    assert (resolved["observation_id"], resolved["valor"], resolved["motivo"], resolved["conflito"]) == (
        old, "Cadastral", "precedencia", True,
    )
    assert _count(app, "observation") == 2
    competing = _record(app, entity, "ativa", FEB, attr="situacao", source=WEB)["observation_id"]
    _record(app, entity, None, MAR, attr="situacao", state="nao_localizado", absence="inexistente")
    rows = {row["atributo"]: row for row in _at(app, MAR)}
    assert (rows["situacao"]["valor"], rows["situacao"]["motivo"], rows["situacao"]["conflito"]) == (
        "ativa", "estado", False,
    )
    assert _count(app, "observation") == 4
    app.execute("SELECT consolidar()")
    consolidated = app.execute(
        "SELECT atributo, valor, observation_id_escolhida, regra_versao, motivo, conflito "
        "FROM consolidated_attribute ORDER BY atributo"
    ).fetchall()
    assert [(r["atributo"], r["valor"], r["observation_id_escolhida"], r["regra_versao"],
             r["motivo"], r["conflito"]) for r in consolidated] == [
        ("nome", "Cadastral", old, version, "precedencia", True),
        ("situacao", "ativa", competing, version, "estado", False),
    ]


def test_05_ausencia_nao_encerra_estabelecimento(db):
    app, *_ = db
    entity = _entity(app)
    _snapshot(app, JAN, seen=entity)
    _record(app, entity, "ativa", JAN, attr="situacao")
    _snapshot(app, FEB)
    _snapshot(app, MAR, "parcial")
    assert _presence(app, entity) == [(JAN, "presente"), (FEB, "ausente"), (MAR, "desconhecido")]
    assert _count(app, "establishment_seen") == 1
    assert _count(app, "observation") == 1
    assert _one(app, FEB)["valor"] == "ativa"


def test_06_retorno_preserva_identidade(db):
    app, *_ = db
    entity = _entity(app)
    _snapshot(app, JAN, seen=entity)
    _snapshot(app, FEB)
    _snapshot(app, MAR, seen=entity)
    assert _presence(app, entity) == [(JAN, "presente"), (FEB, "ausente"), (MAR, "presente")]
    assert _count(app, "entity") == 1
    assert _count(app, "establishment_seen") == 2
    assert _count(app, "observation") == 0


def test_07_correcao_retroativa_preserva_original(db):
    app, *_ = db
    entity = _entity(app)
    another = _entity(app, "AB12CD34000288")
    first = _record(app, entity, "Errada", FEB, effective=JAN)["observation_id"]
    before = _cutoff(app)
    with pytest.raises(psycopg.Error):
        _record(app, another, "Outra", MAR, corrects=first)
    with pytest.raises(psycopg.Error):
        _record(app, entity, "Outra", MAR, attr="situacao", corrects=first)
    corrected = _record(app, entity, "Certa", MAR, corrects=first)["observation_id"]
    original, amendment = app.execute(
        "SELECT id, valor, corrige_id, valido_desde_min, valido_desde_max FROM observation ORDER BY id"
    ).fetchall()
    assert (original["id"], original["valor"], original["corrige_id"]) == (first, "Errada", None)
    assert (amendment["id"], amendment["corrige_id"]) == (corrected, first)
    assert (amendment["valido_desde_min"], amendment["valido_desde_max"]) == (JAN, JAN)
    assert _one(app, FEB, before)["valor"] == "Errada"
    assert _one(app, FEB)["valor"] == "Certa"

    later_original = _record(app, entity, "baixada", MAR, attr="situacao", effective=MAR)["observation_id"]
    before_earlier_correction = _cutoff(app)
    correction_run = _run(app, RECEITA)

    def insert_correction(target_entity, attr):
        return app.execute(
            """INSERT INTO observation
               (entity_id, atributo, valor, fonte, referencia, valido_desde_min, valido_desde_max,
                data_efetiva_conhecida, ingestion_run_id, evidence_sha256, estado,
                protocolo_versao, extrator_versao, corrige_id)
               VALUES (%s, %s, %s, %s, %s, %s, %s, true, %s, %s, 'confirmado', 'p1', 'e1', %s)
               RETURNING id""",
            (target_entity, attr, Jsonb("ativa"), RECEITA, APR, JAN, JAN,
             correction_run, DIGEST, later_original),
        ).fetchone()["id"]

    with pytest.raises(psycopg.Error):
        insert_correction(another, "situacao")
    with pytest.raises(psycopg.Error):
        insert_correction(entity, "nome")
    earlier_correction = insert_correction(entity, "situacao")
    assert _window(app, earlier_correction) == {
        "valido_desde_min": JAN, "valido_desde_max": JAN, "data_efetiva_conhecida": True,
    }
    _publish(app, correction_run)
    for world in (MAR, APR):
        earlier = {row["atributo"]: row for row in _at(app, world, before_earlier_correction)}
        current = {row["atributo"]: row for row in _at(app, world)}
        assert (earlier["situacao"]["observation_id"], earlier["situacao"]["valor"]) == (
            later_original, "baixada",
        )
        assert (current["situacao"]["observation_id"], current["situacao"]["valor"]) == (
            earlier_correction, "ativa",
        )
    assert _count(app, "observation") == 4


def test_08_janela_usa_ultima_confirmacao_antiga(db):
    app, *_ = db
    entity = _entity(app)
    _record(app, entity, _address("Rua A"), JAN, attr="endereco")
    _snapshot(app, FEB, seen=entity)
    new = _record(app, entity, _address("Rua B"), MAR, attr="endereco")["observation_id"]
    assert _window(app, new) == {
        "valido_desde_min": FEB, "valido_desde_max": MAR, "data_efetiva_conhecida": False,
    }
    assert _count(app, "observation") == 2
    assert _count(app, "verification") == 0


def test_09_data_efetiva_exata(db):
    app, *_ = db
    entity = _entity(app)
    _record(app, entity, "ativa", JAN, attr="situacao", effective=JAN)
    effective = date(2026, 1, 20)
    new = _record(app, entity, "baixada", FEB, attr="situacao", effective=effective)["observation_id"]
    before = _one(app, date(2026, 1, 19))
    assert (before["valor"], before["incerto"]) == ("ativa", False)
    current = _one(app, effective)
    assert (current["valor"], current["observation_id"], current["incerto"]) == ("baixada", new, False)
    assert _window(app, new) == {
        "valido_desde_min": effective, "valido_desde_max": effective, "data_efetiva_conhecida": True,
    }


def test_10_lacuna_explicita_sem_observacao_inventada(db):
    app, *_ = db
    entity = _entity(app)
    _snapshot(app, JAN, seen=entity)
    _record(app, entity, _address("Rua A"), JAN, attr="endereco")
    run = _run(app, RECEITA)
    gap = _snapshot(app, FEB, "lacuna", run=run)
    with pytest.raises(psycopg.Error):
        _seen(app, entity, gap)
    _publish(app, run)
    assert _count(app, "observation") == 1
    assert _count(app, "verification") == 0
    _snapshot(app, MAR, "lacuna")
    _snapshot(app, MAR, seen=entity)
    assert _presence(app, entity) == [(JAN, "presente"), (FEB, "lacuna"), (MAR, "presente")]
    new = _record(app, entity, _address("Rua C"), MAR, attr="endereco")["observation_id"]
    assert _window(app, new) == {
        "valido_desde_min": JAN, "valido_desde_max": MAR, "data_efetiva_conhecida": False,
    }
    row = _one(app, FEB)
    assert (row["valor"], row["incerto"]) == (None, True)
    assert _count(app, "observation") == 2


def test_11_corte_de_publicacao_preserva_saida_e_regra(db, tmp_path):
    from ics.temporal import load_config

    app, _, _, _, original_version = db
    entity = _entity(app)
    wrong = _record(app, entity, "Nome errado", JAN)["observation_id"]
    _record(app, entity, "Nome do site", JAN, source=WEB)
    _record(app, entity, "ativa", JAN, attr="situacao", source=WEB)
    _snapshot(app, JAN, seen=entity)
    cutoff = _cutoff(app)
    expected = _at(app, APR, cutoff)
    assert {row["valor"] for row in expected} == {"Nome errado", "ativa"}
    assert {row["regra_versao"] for row in expected} == {original_version}
    frozen_presence = [(JAN, "presente")]
    assert _presence(app, entity, cutoff) == frozen_presence

    assert _record(app, entity, "ativa", FEB, attr="situacao", source=WEB)["verification_id"] is not None
    _snapshot(app, MAR, seen=entity)
    _record(app, entity, "Nome certo", MAR, corrects=wrong)
    _record(app, entity, "microempresa", MAR, attr="porte")
    new_version = _config(app, tmp_path, load_config, authority=(WEB, RECEITA))
    assert new_version != original_version

    assert _at(app, APR, cutoff) == expected
    assert _presence(app, entity, cutoff) == frozen_presence
    current = {row["atributo"]: row for row in _at(app, APR)}
    assert current["nome"]["valor"] == "Nome do site"
    assert current["situacao"]["ultima_confirmacao"] == FEB
    assert current["porte"]["valor"] == "microempresa"
    assert {row["regra_versao"] for row in current.values()} == {new_version}
    historical_replay = {row["atributo"]: row for row in _at(app, APR, _cutoff(app), version=original_version)}
    assert historical_replay["nome"]["valor"] == "Nome certo"


def _authorize(owner, *, scope="observation", expired=False):
    return owner.execute(
        """INSERT INTO admin_authorization (categoria, motivo, autorizado_por, escopo, expira_em)
           VALUES ('migracao', 'teste', 'operador sintetico', %s, clock_timestamp() + %s::interval)
           RETURNING id""",
        (scope, "-1 minute" if expired else "15 minutes"),
    ).fetchone()["id"]


def _session_authorization(conn, authorization):
    conn.execute("SELECT set_config('ics.admin_authorization_id', %s, true)", (str(authorization),))


def _audit(app):
    return app.execute("SELECT * FROM admin_audit ORDER BY id").fetchall()


class _AuditStorage:
    def __init__(self):
        self.exports = []

    def put(self, data, *, group, reproducible):
        self.exports.append((data, group, reproducible))
        return DIGEST


@pytest.fixture
def override(db, tmp_path, monkeypatch):
    from scripts.admin.override import main

    _, _, name, port, _ = db
    env_file = tmp_path / "owner.env"
    settings = {
        "PGHOST": "127.0.0.1", "PGHOSTADDR": "127.0.0.1", "PGPORT": str(port),
        "PGDATABASE": name, "PGUSER": "dev_owner", "PGPASSWORD": "descartavel",
    }
    for key in tuple(os.environ):
        if key.startswith("PG"):
            monkeypatch.delenv(key)
    for key, value in settings.items():
        monkeypatch.setenv(key, value)
    env_file.write_text("".join(f"{key}={value}\n" for key, value in settings.items()), encoding="utf-8")
    storage = _AuditStorage()

    def invoke(ids, *, motive="teste", category="migracao", action="redigir"):
        return main([
            "--env-file", str(env_file), "--motivo", motive, "--autorizado-por",
            "operador sintetico", "--categoria", category, "--tabela", "observation",
            "--ids", str(ids), "--acao", action,
        ], storage=storage)

    return invoke, storage


def _must_reject(invoke, ids, **kwargs):
    try:
        result = invoke(ids, **kwargs)
    except (ValueError, psycopg.Error):
        return
    except SystemExit as exc:
        result = exc.code
    assert isinstance(result, int) and result != 0


def test_12_imutabilidade_override_auditado_e_cli(db, override):
    app, owner, *_ = db
    invoke, storage = override
    for table in (
        "entity", "observation", "verification", "snapshot", "establishment_seen",
        "resolution_config", "admin_audit", "admin_authorization",
    ):
        operations = ["UPDATE", "DELETE", "TRUNCATE"]
        if table in ("admin_audit", "admin_authorization"):
            operations.append("INSERT")
        for operation in operations:
            assert not app.execute(
                "SELECT has_table_privilege(%s, %s) AS allowed", (f"public.{table}", operation),
            ).fetchone()["allowed"], (table, operation)

    entity = _entity(app)
    observation = _record(app, entity, "Original", JAN, evidence_ref="evidencia-sintetica")["observation_id"]
    update = "UPDATE observation SET valor = %s WHERE id = %s"
    delete = "DELETE FROM observation WHERE id = %s"
    value = (Jsonb("Alterada"), observation)
    for statement, params in [(update, value), (delete, (observation,))]:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            app.execute(statement, params)
    for authorization in [
        None, 999999, _authorize(owner, expired=True), _authorize(owner, scope="verification"),
    ]:
        with pytest.raises(psycopg.Error), owner.transaction():
            if authorization is not None:
                _session_authorization(owner, authorization)
            owner.execute(update, value)
    valid = _authorize(owner)
    sequence = owner.execute(
        "SELECT parse_ident(pg_get_serial_sequence('public.admin_audit', 'id')) AS parts"
    ).fetchone()["parts"]
    audit_sequence = sql.Identifier(*sequence)
    owner.execute("GRANT UPDATE, DELETE ON observation TO dev_app")
    owner.execute("GRANT SELECT ON admin_authorization TO dev_app")
    owner.execute("GRANT INSERT ON admin_audit TO dev_app")
    owner.execute(sql.SQL("GRANT USAGE ON SEQUENCE {} TO dev_app").format(audit_sequence))
    try:
        assert app.execute(
            "SELECT id FROM admin_authorization WHERE id = %s", (valid,),
        ).fetchone() == {"id": valid}
        for statement, params in [(update, value), (delete, (observation,))]:
            with pytest.raises(psycopg.errors.InsufficientPrivilege, match="observation"), app.transaction():
                _session_authorization(app, valid)
                app.execute(statement, params)
    finally:
        owner.execute(sql.SQL("REVOKE USAGE ON SEQUENCE {} FROM dev_app").format(audit_sequence))
        owner.execute("REVOKE INSERT ON admin_audit FROM dev_app")
        owner.execute("REVOKE SELECT ON admin_authorization FROM dev_app")
        owner.execute("REVOKE UPDATE, DELETE ON observation FROM dev_app")
    assert _audit(app) == []

    _must_reject(invoke, observation, motive="")
    _must_reject(invoke, f"{observation},999999")
    assert _audit(app) == []
    assert storage.exports == []
    assert _one(app, JAN)["valor"] == "Original"
    assert invoke(observation) in (None, 0)
    assert (row := _one(app, JAN))["valor"] is None
    assert row["ausencia"] == "removido"
    assert app.execute("SELECT evidence_ref FROM observation").fetchone()["evidence_ref"] is None
    audit, = _audit(app)
    assert (audit["quem"], audit["motivo"], audit["autorizado_por"], audit["tabela"], audit["ids"]) == (
        "dev_owner", "teste", "operador sintetico", "observation", str(observation),
    )
    assert audit["authorization_id"] is not None
    assert audit["antes"]["valor"] == "Original"
    with pytest.raises(psycopg.Error), owner.transaction():
        _session_authorization(owner, _authorize(owner, scope="admin_audit"))
        owner.execute("DELETE FROM admin_audit")
    with pytest.raises(psycopg.Error):
        owner.execute("DELETE FROM admin_authorization WHERE id = %s", (valid,))
    assert _audit(app) == [audit]


def test_13_incerteza_devolve_os_dois_candidatos(db):
    app, *_ = db
    entity = _entity(app)
    before_value, after_value = _address("Rua A"), _address("Rua B")
    old = _record(app, entity, before_value, JAN, attr="endereco")["observation_id"]
    new = _record(app, entity, after_value, MAR, attr="endereco")["observation_id"]
    inside = _one(app, FEB)
    assert (inside["valor"], inside["observation_id"], inside["ausencia"], inside["incerto"]) == (
        None, None, None, True,
    )
    assert len(inside["candidatos"]) == 2
    assert {row["observation_id"]: row for row in inside["candidatos"]} == {
        old: {"observation_id": old, "valor": before_value, "ausencia": None, "fonte": RECEITA},
        new: {"observation_id": new, "valor": after_value, "ausencia": None, "fonte": RECEITA},
    }
    for world, value, chosen in [(JAN, before_value, old), (MAR, after_value, new)]:
        row = _one(app, world)
        assert (row["valor"], row["observation_id"], row["incerto"]) == (value, chosen, False)


def test_14_correcao_invisivel_no_contemporaneo_anterior(db):
    app, *_ = db
    entity = _entity(app)
    original = _record(app, entity, "Errada", JAN)["observation_id"]
    run = _run(app, RECEITA)
    corrected = _record(app, entity, "Certa", FEB, corrects=original, run=run)["observation_id"]
    cutoff = _cutoff(app)
    earlier = _one(app, JAN, cutoff, function="estado_contemporaneo")
    assert (earlier["observation_id"], earlier["valor"]) == (original, "Errada")
    published = _publish(app, run)
    assert _one(app, JAN, cutoff, function="estado_contemporaneo") == earlier
    after = _one(app, JAN, published, function="estado_contemporaneo")
    assert (after["observation_id"], after["valor"]) == (corrected, "Certa")
    assert _one(app, JAN, function="estado_retrospectivo") == after


def test_15_atualidade_depende_do_corte_e_nao_da_data_do_mundo(db):
    app, *_ = db
    entity = _entity(app)
    ref = app.execute("SELECT current_date - 1 AS ref").fetchone()["ref"]
    _record(app, entity, _address("Rua A"), ref, attr="endereco")
    cutoff = _cutoff(app)
    boundary = cutoff + timedelta(days=29)
    fresh = _one(app, ref, boundary)
    stale = _one(app, ref, boundary + timedelta(days=1))
    assert (fresh["estado"], stale["estado"]) == ("confirmado", "desatualizado")
    assert fresh["ultima_confirmacao"] == stale["ultima_confirmacao"] == ref
    assert app.execute("SELECT estado FROM observation").fetchone()["estado"] == "confirmado"


def test_16_lote_nao_publicado_e_timestamp_nao_forjavel(db):
    app, *_ = db
    entity = _entity(app)
    with app.transaction():
        run = _run(app, RECEITA)
        try:
            with app.transaction():
                inserted = app.execute(
                    """INSERT INTO ingestion_run
                       (fonte, url, coletado_em, metodo, sha256_origem, bytes, versao_codigo,
                        versao_schema, estado, publicado_em)
                       SELECT fonte, url, coletado_em, metodo, sha256_origem, bytes, versao_codigo,
                              versao_schema, estado, %s FROM ingestion_run WHERE id = %s
                       RETURNING id, publicado_em""",
                    (FORGED, run),
                ).fetchone()
        except psycopg.errors.InsufficientPrivilege:
            pass
        else:
            assert inserted["publicado_em"] is None
            run = inserted["id"]
        started = app.execute("SELECT transaction_timestamp() AS stamp").fetchone()["stamp"]
        recorded = app.execute(
            """INSERT INTO observation
               (entity_id, atributo, valor, fonte, referencia, valido_desde_max,
                data_efetiva_conhecida, registrado_em, ingestion_run_id, evidence_sha256,
                estado, protocolo_versao, extrator_versao)
               VALUES (%s, 'nome', %s, %s, %s, %s, false, %s, %s, %s, 'confirmado', 'p1', 'e1')
               RETURNING id, registrado_em""",
            (entity, Jsonb("Loja A"), RECEITA, JAN, JAN, FORGED, run, DIGEST),
        ).fetchone()
        observation = recorded["id"]
        verified = app.execute(
            """INSERT INTO verification
               (observation_id, verificado_em, registrado_em, fonte, protocolo_versao,
                resultado, ingestion_run_id)
               VALUES (%s, %s, %s, %s, 'p1', 'confirmado', %s) RETURNING registrado_em""",
            (observation, FEB, FORGED, RECEITA, run),
        ).fetchone()
        snapshot = _snapshot(app, JAN, run=run)
        cutoff = _cutoff(app)
        assert FORGED < started <= recorded["registrado_em"] <= cutoff
        assert FORGED < started <= verified["registrado_em"] <= cutoff
        assert _at(app, JAN, cutoff) == []
        assert _presence(app, entity, cutoff) == []
        with pytest.raises(psycopg.Error), app.transaction():
            app.execute("UPDATE ingestion_run SET publicado_em = %s WHERE id = %s", (FORGED, run))
        published = _publish(app, run)
        assert published > cutoff >= started
    assert _at(app, JAN, cutoff) == []
    assert _one(app, JAN, published)["valor"] == "Loja A"
    assert _presence(app, entity, cutoff) == []
    assert _presence(app, entity, published) == [(JAN, "ausente")]
    with pytest.raises(psycopg.Error):
        _record(app, entity, "ativa", JAN, attr="situacao", run=run)
    with pytest.raises(psycopg.Error):
        _snapshot(app, FEB, run=run)
    with pytest.raises(psycopg.Error):
        app.execute(
            """INSERT INTO verification
               (observation_id, verificado_em, fonte, protocolo_versao, resultado, ingestion_run_id)
               VALUES (%s, %s, %s, 'p1', 'confirmado', %s)""",
            (observation, MAR, RECEITA, run),
        )
    with pytest.raises(psycopg.Error):
        _seen(app, entity, snapshot)
    with pytest.raises(psycopg.Error):
        app.execute("UPDATE ingestion_run SET bytes = 200 WHERE id = %s", (run,))
    assert _count(app, "observation") == 1
    assert _count(app, "snapshot") == 1
    assert _count(app, "verification") == 1
    assert _count(app, "establishment_seen") == 0


def test_17_saida_do_recorte_continua_presente(db):
    from ics.temporal import pertence_ao_recorte

    app, *_ = db
    cnpj = "AB12CD34000199"
    other = "AB12CD34000288"
    assert pertence_ao_recorte("7079", other, {cnpj})
    assert pertence_ao_recorte("1234", cnpj, {cnpj})
    assert not pertence_ao_recorte("1234", other, {cnpj})
    entity = _entity(app, cnpj)
    for ref, municipality, street in [(JAN, "7079", "Rua A"), (FEB, "1234", "Rua B")]:
        run = _run(app, RECEITA)
        _snapshot(app, ref, run=run, seen=entity)
        _record(app, entity, _address(street, municipality), ref, attr="endereco", run=run)
        _publish(app, run)
    assert _presence(app, entity) == [(JAN, "presente"), (FEB, "presente")]
    assert _one(app, JAN)["valor"] == _address("Rua A")
    assert _one(app, FEB)["valor"] == _address("Rua B", "1234")
    assert _count(app, "observation") == 2


def test_18_cnaes_secundarios_como_conjunto(db):
    app, *_ = db
    entity = _entity(app)
    attr = "cnaes_secundarios"
    first = _record(app, entity, ["4711302", "4711301", "4711302"], JAN, attr=attr)["observation_id"]
    _snapshot(app, FEB, seen=entity)
    repeat = _record(app, entity, ["4711301", "4711302"], FEB, attr=attr)
    assert repeat == {"observation_id": None, "verification_id": None}
    second = _record(app, entity, ["4721102", "4711301"], MAR, attr=attr)["observation_id"]
    assert first != second
    assert _one(app, FEB)["valor"] == ["4711301", "4711302"]
    assert _one(app, MAR)["valor"] == ["4711301", "4721102"]
    assert _count(app, "observation") == 2
    assert _count(app, "verification") == 0


def test_19_tabelas_imutaveis_com_linhas_existentes(db):
    app, owner, *_ = db
    entity = _entity(app)
    observation = _record(app, entity, "Preservada", JAN, source=WEB)["observation_id"]
    assert _record(app, entity, "Preservada", FEB, source=WEB)["verification_id"] is not None
    _snapshot(app, JAN, seen=entity)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        app.execute("TRUNCATE observation")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        app.execute("TRUNCATE consolidated_attribute")
    valid = _authorize(owner)
    with pytest.raises(psycopg.Error), owner.transaction():
        _session_authorization(owner, valid)
        owner.execute("TRUNCATE observation")
    assert _count(app, "observation") == 1
    assert _audit(app) == []

    with owner.transaction():
        _session_authorization(owner, valid)
        owner.execute("UPDATE observation SET valor = %s WHERE id = %s", (Jsonb("Autorizada"), observation))
    assert len(_audit(app)) == 1

    # CASCADE evita que a FK masque um trigger de TRUNCATE ausente na tabela testada.
    for table, column in [
        ("entity", "chave_natural"),
        ("observation", "valor"),
        ("verification", "resultado"),
        ("snapshot", "cobertura"),
        ("establishment_seen", "entity_id"),
        ("resolution_config", "regras"),
        ("admin_audit", "motivo"),
        ("admin_authorization", "motivo"),
    ]:
        target = sql.Identifier(table)
        field = sql.Identifier(column)
        select = sql.SQL("SELECT to_jsonb(t) AS linha FROM {} t ORDER BY to_jsonb(t)::text").format(target)
        before = owner.execute(select).fetchall()
        assert before, table
        for statement in [
            sql.SQL("UPDATE {} SET {} = {}").format(target, field, field),
            sql.SQL("DELETE FROM {}").format(target),
            sql.SQL("TRUNCATE {} CASCADE").format(target),
        ]:
            with pytest.raises(psycopg.Error, match=table) as error, owner.transaction():
                owner.execute(statement)
            assert not isinstance(error.value, psycopg.errors.ForeignKeyViolation)
            assert owner.execute(select).fetchall() == before


def test_20_privacidade_audita_e_exporta_sem_conteudo(db, override):
    app, *_ = db
    invoke, storage = override
    entity = _entity(app)
    secret = "CANARIO_PRIVACIDADE_SINTETICO_5861"
    observation = _record(app, entity, secret, JAN, evidence_ref=f"origem:{secret}")["observation_id"]
    assert invoke(observation, category="privacidade", action="apagar") in (None, 0)
    assert _count(app, "observation") == 0
    audit, = _audit(app)
    assert audit["antes"] is None
    assert re.fullmatch(r"[0-9a-f]{64}", audit["antes_sha256"])
    assert secret not in json.dumps(audit, default=str)
    (data, group, reproducible), = storage.exports
    assert (group, reproducible) == ("auditoria", False)
    assert secret.encode() not in data
    exported, = [json.loads(line) for line in data.splitlines()]
    assert exported["antes"] is None
    assert exported["antes_sha256"] == audit["antes_sha256"]


def test_21_pessoa_juridica_confirmada_por_estabelecimento_do_mesmo_cnpj_basico(db):
    app, *_ = db
    company = _entity(app, "AB12CD34", kind="pessoa_juridica")
    branch_one = _entity(app, "AB12CD34000199")
    branch_two = _entity(app, "AB12CD34000288")
    unrelated = _entity(app, "XY12CD34000199")
    old = _record(app, company, "Razão A", JAN, attr="razao_social")["observation_id"]

    for month, branch in [(FEB, branch_one), (MAR, branch_two), (APR, unrelated)]:
        _snapshot(app, month, seen=branch)
        row = _one(app, month)
        expected_confirmation = MAR if month == APR else month
        assert (row["entity_id"], row["observation_id"], row["valor"], row["ultima_confirmacao"]) == (
            company, old, "Razão A", expected_confirmation,
        )

    may = date(2026, 5, 1)
    new = _record(app, company, "Razão B", may, attr="razao_social")["observation_id"]
    assert _window(app, new) == {
        "valido_desde_min": MAR, "valido_desde_max": may, "data_efetiva_conhecida": False,
    }
    assert _one(app, APR)["incerto"] is True
    assert _one(app, may)["valor"] == "Razão B"
    assert _count(app, "observation") == 2
    assert _count(app, "verification") == 0


def test_22_lote_falho_permite_reimportacao_mas_nao_publicacao_duplicada(db):
    app, *_ = db
    entity = _entity(app)
    observation = _record(app, entity, "Loja A", JAN)["observation_id"]

    def import_month(run):
        _snapshot(app, FEB, run=run, seen=entity)
        app.execute(
            """INSERT INTO verification
               (observation_id, verificado_em, fonte, protocolo_versao, resultado, ingestion_run_id)
               VALUES (%s, %s, %s, 'p1', 'confirmado', %s)""",
            (observation, FEB, RECEITA, run),
        )

    failed = _run(app, RECEITA)
    import_month(failed)
    app.execute(
        "UPDATE ingestion_run SET estado = 'falhou', erro = 'falha sintética' WHERE id = %s",
        (failed,),
    )
    assert _presence(app, entity) == []
    assert _one(app, FEB)["ultima_confirmacao"] == JAN

    retry = _run(app, RECEITA)
    import_month(retry)
    _publish(app, retry)
    assert _presence(app, entity) == [(FEB, "presente")]
    assert _one(app, FEB)["ultima_confirmacao"] == FEB
    assert _count(app, "verification") == 2

    duplicate = _run(app, RECEITA)
    _snapshot(app, FEB, run=duplicate)
    with pytest.raises(psycopg.Error):
        _publish(app, duplicate)
    published = app.execute(
        """SELECT s.ingestion_run_id FROM snapshot s
           JOIN ingestion_run r ON r.id = s.ingestion_run_id
           WHERE s.fonte = %s AND s.referencia = %s
             AND s.cobertura <> 'lacuna' AND r.publicado_em IS NOT NULL""",
        (RECEITA, FEB),
    ).fetchall()
    assert published == [{"ingestion_run_id": retry}]
    assert _presence(app, entity) == [(FEB, "presente")]


def test_23_publicacao_atualiza_estatisticas_sem_ampliar_privilegios(db):
    app, owner, *_ = db
    tables = ("observation", "establishment_seen", "snapshot", "entity")
    for table in tables:
        owner.execute(sql.SQL("ALTER TABLE {} SET (autovacuum_enabled = false)").format(
            sql.Identifier(table),
        ))

    def stats():
        return {
            row["relname"]: (row["reltuples"], row["has_stats"])
            for row in app.execute(
                """SELECT c.relname, c.reltuples, EXISTS (
                       SELECT 1 FROM pg_stats s
                       WHERE s.schemaname = n.nspname AND s.tablename = c.relname
                   ) AS has_stats
                   FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                   WHERE n.nspname = 'public' AND c.relname = ANY(%s::name[])""",
                (list(tables),),
            )
        }

    run = _run(app, RECEITA)
    entity = _entity(app)
    _record(app, entity, "Loja A", JAN, run=run)
    _snapshot(app, JAN, run=run, seen=entity)
    before = stats()
    assert set(before) == set(tables)
    assert all(tuples <= 0 and not has_stats for tuples, has_stats in before.values()), before

    assert _publish(app, run) is not None
    after = stats()
    assert set(after) == set(tables)
    assert all(tuples > 0 and has_stats for tuples, has_stats in after.values()), after
    assert app.execute("SELECT current_user AS role").fetchone()["role"] == "dev_app"

    for table in tables:
        for operation in ("UPDATE", "DELETE", "TRUNCATE"):
            assert not app.execute(
                "SELECT has_table_privilege(%s, %s) AS allowed", (f"public.{table}", operation),
            ).fetchone()["allowed"], (table, operation)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        app.execute("UPDATE observation SET valor = %s", (Jsonb("Alteração indevida"),))
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        app.execute("DELETE FROM establishment_seen")
    assert _one(app, JAN)["valor"] == "Loja A"
    assert _presence(app, entity) == [(JAN, "presente")]


def test_24_r12_a_publicacao_retroativa_muda_so_o_recorte_conhecido(db):
    app, *_ = db
    entity = _entity(app)
    may, july = date(2023, 5, 14), date(2023, 7, 14)
    world = date(2023, 2, 1)
    old = _record(app, entity, "A", may, effective=date(2023, 1, 1))["observation_id"]
    june_knowledge = _cutoff(app)
    new = _record(app, entity, "B", july, effective=date(2022, 12, 1))["observation_id"]
    before = _one(app, world, june_knowledge)
    current = _one(app, world)
    assert (before["observation_id"], before["valor"]) == (old, "A")
    assert (current["observation_id"], current["valor"]) == (new, "B")
    assert app.execute("SELECT count(*) AS n FROM observation WHERE corrige_id IS NOT NULL").fetchone()["n"] == 0


def test_25_r12_b_mudanca_normal_preserva_valor_anterior_a_data_efetiva(db):
    app, *_ = db
    entity = _entity(app)
    old = _record(app, entity, "A", JAN, effective=JAN)["observation_id"]
    new = _record(app, entity, "B", APR, effective=MAR)["observation_id"]
    for world, expected in [(FEB, (old, "A", False)), (MAR, (new, "B", False))]:
        row = _one(app, world)
        assert (row["observation_id"], row["valor"], row["incerto"]) == expected


def test_26_r12_c_reversao_para_valor_anterior_e_novo_fato(db):
    app, *_ = db
    entity = _entity(app)
    expected = []
    for month, value in [(JAN, "A"), (FEB, "B"), (MAR, "A")]:
        obs = _record(app, entity, value, month, effective=month)["observation_id"]
        expected.append((month, obs, value))
    assert _count(app, "observation") == 3
    for world, obs, value in expected:
        row = _one(app, world)
        assert (row["observation_id"], row["valor"]) == (obs, value)


def test_27_r12_d_incerteza_retroativa_usa_vencedora_anterior_por_publicacao(db):
    app, *_ = db
    entity = _entity(app)
    may = date(2026, 5, 1)
    _record(app, entity, "A", MAR, effective=MAR)
    prior = _record(app, entity, "B", APR, effective=JAN)["observation_id"]
    run = _run(app, RECEITA)
    uncertain = app.execute(
        """INSERT INTO observation
           (entity_id, atributo, valor, fonte, referencia, valido_desde_min, valido_desde_max,
            data_efetiva_conhecida, ingestion_run_id, estado, protocolo_versao, extrator_versao)
           VALUES (%s, 'nome', %s, %s, %s, %s, %s, false, %s, 'confirmado', 'p1', 'e1')
           RETURNING id""",
        (entity, Jsonb("C"), RECEITA, may, FEB, APR, run),
    ).fetchone()["id"]
    _publish(app, run)
    row = _one(app, MAR)
    assert (row["incerto"], row["valor"], row["observation_id"]) == (True, None, None)
    assert len(row["candidatos"]) == 2
    assert {(item["observation_id"], item["valor"]) for item in row["candidatos"]} == {
        (prior, "B"), (uncertain, "C"),
    }
    assert _one(app, APR)["valor"] == "C"


def test_28_r12_e_dedup_com_efeito_retroativo_e_futuro(db):
    app, *_ = db
    retro, future = _entity(app), _entity(app, "AB12CD34000288")
    _record(app, retro, "A", FEB, effective=FEB)
    _record(app, retro, "B", MAR, effective=JAN)
    _record(app, future, "F", JAN, effective=APR)
    repeated = [
        _record(app, retro, "B", APR, effective=JAN),
        _record(app, future, "F", FEB, effective=APR),
    ]
    assert repeated == [{"observation_id": None, "verification_id": None}] * 2
    assert _count(app, "observation") == 3


def test_29_r12_f_precedencia_entre_fontes_permanece(db):
    app, *_ = db
    entity = _entity(app)
    chosen = _record(app, entity, "Receita", JAN, effective=JAN)["observation_id"]
    _record(app, entity, "Site antigo", FEB, source=WEB, effective=FEB)
    _record(app, entity, "Site novo", APR, source=WEB, effective=JAN)
    row = _one(app, MAR)
    assert (row["observation_id"], row["valor"], row["motivo"], row["conflito"]) == (
        chosen, "Receita", "precedencia", True,
    )


def test_30_r12_g_presenca_confirma_observacao_vista_na_referencia(db):
    app, *_ = db
    entity = _entity(app)
    may = date(2026, 5, 1)
    old_run = _run(app, RECEITA)
    _snapshot(app, JAN, run=old_run, seen=entity)
    old = _record(app, entity, "A", JAN, effective=JAN, run=old_run)["observation_id"]
    _publish(app, old_run)
    _snapshot(app, FEB, seen=entity)
    _snapshot(app, MAR, seen=entity)
    before = _cutoff(app)
    new_run = _run(app, RECEITA)
    _snapshot(app, APR, run=new_run, seen=entity)
    new = _record(app, entity, "B", APR, effective=MAR, run=new_run)["observation_id"]
    _publish(app, new_run)
    _snapshot(app, may, seen=entity)
    old_row = _one(app, FEB)
    new_row = _one(app, may)
    assert old_row["observation_id"] == old
    assert old_row["ultima_confirmacao"] == MAR
    assert (new_row["observation_id"], new_row["ultima_confirmacao"]) == (new, may)
    assert _one(app, MAR, before)["ultima_confirmacao"] == MAR


def test_f108_geo_ponto_casamento_e_ausencia_sao_visiveis_no_estado_em(db, tmp_path):
    from ics.temporal import load_config

    app, owner, *_ = db
    _config(app, tmp_path, load_config, authority=(RECEITA, WEB, "geocode_cnefe"))
    migration = (ROOT / "db" / "migrations" / "0202_cnefe_endereco.sql").read_text(encoding="utf-8")
    owner.execute(migration, prepare=False)

    cases = [
        ("numero_exato", (-47.89, -22.01), 1, 0, None),
        ("logradouro_cep", (-47.90, -22.02), 2, 12, None),
        ("nao_localizado", None, None, None, "desconhecido"),
    ]
    observations = []
    for index, (level, point, nv, distance, absence) in enumerate(cases, start=1):
        entity = _entity(app, f"AB12CD34{index:04d}99")
        address_id = _record(app, entity, _address(f"Rua Teste {index}"), JAN,
                             attr="endereco")["observation_id"]
        run = _run(app, "geocode_cnefe")
        metadata = {
            "nivel": level, "nv_geo_coord": nv,
            "cnefe_ref": {"sha256": DIGEST, "source_rows": [index]},
            "distancia_numeros": distance,
        }
        evidence_ref = json.dumps({"object_sha256": DIGEST, "match_level": level})
        app.execute(
            """SELECT * FROM registrar_observacao(
                   %s, 'geo', NULL, 'geocode_cnefe', %s, %s, 'p1', 'e1',
                   p_estado => %s, p_precisao => %s, p_evidence_sha256 => %s,
                   p_evidence_ref => %s,
                   p_valor_geom => CASE WHEN %s::double precision IS NULL THEN NULL
                       ELSE ST_SetSRID(ST_MakePoint(%s, %s), 4326) END,
                   p_origem_observation_id => %s, p_ausencia => %s)""",
            (entity, JAN, run, "nao_localizado" if absence else "provavel", nv,
             DIGEST, evidence_ref, point[0] if point else None,
             point[0] if point else None, point[1] if point else None, address_id, absence),
        )
        app.execute(
            """SELECT * FROM registrar_observacao(
                   %s, 'geo_casamento', %s, 'geocode_cnefe', %s, %s, 'p1', 'e1',
                   p_estado => %s, p_precisao => %s, p_evidence_sha256 => %s,
                   p_evidence_ref => %s)""",
            (entity, Jsonb(metadata), JAN, run, "nao_localizado" if absence else "confirmado",
             nv, DIGEST, evidence_ref),
        )
        published = _publish(app, run)
        state = app.execute(
            """SELECT * FROM estado_em(%s, %s)
               WHERE entity_id = %s AND atributo IN ('geo', 'geo_casamento')""",
            (date.today(), published, entity),
        ).fetchall()
        by_attribute = {row["atributo"]: row for row in state}
        assert set(by_attribute) == {"geo", "geo_casamento"}
        geo = by_attribute["geo"]
        assert geo["fonte"] == "geocode_cnefe"
        assert geo["ausencia"] == absence
        assert geo["estado"] == ("nao_localizado" if absence else "provavel")
        if point:
            assert geo["valor"] == {"type": "Point", "coordinates": list(point)}
            assert app.execute("SELECT origem_observation_id FROM observation WHERE id = %s",
                               (geo["observation_id"],)).fetchone()["origem_observation_id"] == address_id
        else:
            assert geo["valor"] is None
        assert by_attribute["geo_casamento"]["valor"] == metadata
        observations.append((entity, level, geo["observation_id"]))

    assert [entry[1] for entry in observations] == ["numero_exato", "logradouro_cep", "nao_localizado"]
