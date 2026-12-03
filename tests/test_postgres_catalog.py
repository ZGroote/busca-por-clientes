"""Contrato F1-06b: paridade _Catalog (SQLite) x PostgresCatalog, grants DML e fila agent_task."""

from __future__ import annotations

import inspect
import time
import uuid
from pathlib import Path
from typing import Any

import psycopg
import pytest
from psycopg import sql

from ics.postgres_catalog import PostgresCatalog
from ics.storage import _Catalog
from tests.test_schema_temporal import ROOT, cluster  # noqa: F401 (fixture importada sem editar origem)


SHA_A = "a" * 64
SHA_B = "b" * 64
SHA_C = "c" * 64


def _f106b_migrations() -> list[Path]:
    return sorted((ROOT / "db" / "migrations").glob("02[0-9][0-9]_*.sql"))


@pytest.fixture
def f106b_db(request: pytest.FixtureRequest):
    migrations = _f106b_migrations()
    if not migrations:
        pytest.skip("Migrações F1-06b (0200–0299) ainda ausentes em db/migrations/")

    port, connect = request.getfixturevalue("cluster")
    dbname = f"f106b_{uuid.uuid4().hex[:10]}"
    with connect("postgres", "test_admin") as admin:
        admin.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE temporal_template OWNER dev_owner").format(
                sql.Identifier(dbname)
            )
        )
    try:
        with connect(dbname, "test_admin") as admin:
            admin.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
            admin.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

        with connect(dbname, "dev_owner") as owner:
            for migration in migrations:
                content = migration.read_text(encoding="utf-8")
                with owner.transaction():
                    owner.execute(content)

        dsn_app = f"host=127.0.0.1 hostaddr=127.0.0.1 port={port} dbname={dbname} user=dev_app"
        with connect(dbname, "dev_app") as app, connect(dbname, "dev_owner") as owner:
            yield app, owner, dbname, port, dsn_app, connect
    finally:
        with connect("postgres", "test_admin") as admin:
            admin.execute(
                """
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE datname = %s AND pid <> pg_backend_pid()
                """,
                (dbname,),
            )
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(dbname)))


@pytest.fixture(params=["sqlite", "postgres"])
def catalog(request: pytest.FixtureRequest, tmp_path: Path):
    if request.param == "sqlite":
        return _Catalog(tmp_path / "catalog.sqlite")
    _app, _owner, _dbname, _port, dsn_app, _connect = request.getfixturevalue("f106b_db")
    return PostgresCatalog(dsn_app)


def test_upsert_dedup_and_reproducible_flag(catalog: Any) -> None:
    group = "sao-carlos/clinicas/2026-12/lote-1"
    catalog.upsert_object(
        sha256=SHA_A, size=120, group_name=group, reproducible=True, location="local"
    )
    catalog.upsert_object(
        sha256=SHA_B, size=80, group_name=group, reproducible=False, location="local"
    )

    obj_a = catalog.get_object(SHA_A)
    assert obj_a is not None
    assert obj_a["sha256"] == SHA_A
    assert int(obj_a["size"]) == 120
    assert obj_a["group_name"] == group
    assert obj_a["location"] == "local"
    assert bool(obj_a["reproducible"]) is True
    assert catalog.list_group_hashes(group) == [SHA_A, SHA_B]

    # Dedup: re-upsert com reproducible=False rebaixa flag; não sobe de volta para True.
    catalog.upsert_object(
        sha256=SHA_A, size=120, group_name=group, reproducible=False, location="local"
    )
    assert bool(catalog.get_object(SHA_A)["reproducible"]) is False
    catalog.upsert_object(
        sha256=SHA_A, size=120, group_name=group, reproducible=True, location="local"
    )
    assert bool(catalog.get_object(SHA_A)["reproducible"]) is False

    # Objeto somente COLD que volta ao HOT passa para 'both'.
    catalog.mark_object_cold_only(SHA_B)
    assert catalog.get_object(SHA_B)["location"] == "cold"
    catalog.upsert_object(
        sha256=SHA_B, size=80, group_name=group, reproducible=False, location="local"
    )
    assert catalog.get_object(SHA_B)["location"] == "both"


def test_pack_claims_rollback_and_status_transitions(catalog: Any) -> None:
    group = "sao-carlos/farmacias/2026-12/lote-1"
    catalog.upsert_object(
        sha256=SHA_A, size=100, group_name=group, reproducible=False, location="local"
    )
    catalog.upsert_object(
        sha256=SHA_B, size=200, group_name=group, reproducible=True, location="local"
    )

    unpacked = catalog.list_unpacked_objects(group)
    assert [row["sha256"] for row in unpacked] == [SHA_A, SHA_B]

    pack = catalog.insert_pack(
        pack_id="pack-001",
        group_name=group,
        local_path="/tmp/pack-001.zip",
        remote_path="cold:ics/pack-001.zip",
        sha256=SHA_C,
        size=250,
        object_hashes=[SHA_A],
    )
    assert pack["id"] == "pack-001"
    assert pack["status"] == "pending"
    assert catalog.get_object(SHA_A)["pack_id"] == "pack-001"
    assert [row["sha256"] for row in catalog.list_unpacked_objects(group)] == [SHA_B]

    # Claim inválido (SHA_A já empacotado) deve falhar e fazer rollback sem criar pack-bad.
    with pytest.raises(ValueError):
        catalog.insert_pack(
            pack_id="pack-bad",
            group_name=group,
            local_path="/tmp/pack-bad.zip",
            remote_path="cold:ics/pack-bad.zip",
            sha256=SHA_C,
            size=300,
            object_hashes=[SHA_A, SHA_B],
        )
    assert catalog.get_pack("pack-bad") is None
    assert catalog.get_object(SHA_B)["pack_id"] is None

    # Transições pending -> uploaded -> verified; evictable só após verified.
    assert [p["id"] for p in catalog.list_pending_packs()] == ["pack-001"]
    assert catalog.list_evictable_objects() == []

    catalog.mark_pack_uploaded("pack-001")
    uploaded = catalog.get_pack("pack-001")
    assert uploaded is not None and uploaded["status"] == "uploaded"
    assert uploaded["uploaded_at"] is not None
    assert catalog.list_evictable_objects() == []

    catalog.mark_pack_verified("pack-001")
    verified = catalog.get_pack("pack-001")
    assert verified is not None and verified["status"] == "verified"
    assert verified["verified_at"] is not None
    assert catalog.list_pending_packs() == []

    # mark_pack_uploaded após verified não pode rebaixar o status.
    catalog.mark_pack_uploaded("pack-001")
    assert catalog.get_pack("pack-001")["status"] == "verified"

    evictable = catalog.list_evictable_objects()
    assert [row["sha256"] for row in evictable] == [SHA_A]
    assert catalog.get_object(SHA_A)["location"] == "both"

    catalog.mark_object_cold_only(SHA_A)
    assert catalog.get_object(SHA_A)["location"] == "cold"
    assert catalog.list_evictable_objects() == []


def test_cache_lru_stats_and_removal(catalog: Any) -> None:
    group = "sao-carlos/padarias/2026-12/lote-1"
    catalog.upsert_object(
        sha256=SHA_A, size=100, group_name=group, reproducible=False, location="local"
    )
    catalog.upsert_object(
        sha256=SHA_B, size=50, group_name=group, reproducible=True, location="local"
    )

    catalog.touch_cache("p1", 500)
    time.sleep(0.01)
    catalog.touch_cache("p2", 700)
    time.sleep(0.01)
    catalog.touch_cache("p1", 500)  # p1 passa a ser mais recente que p2

    lru = catalog.list_cache_lru()
    assert [entry["pack_id"] for entry in lru] == ["p2", "p1"]

    stats = catalog.summary_stats()
    assert stats["hot_bytes"] == 150
    assert stats["cache_bytes"] == 1200
    assert stats["cold_bytes"] == 0
    assert stats["packs"] == {"pending": 0, "uploaded": 0, "verified": 0}
    assert stats["irreproducible_without_redundancy_count"] == 1
    assert stats["irreproducible_without_redundancy_bytes"] == 100

    catalog.delete_cache_entry("p2")
    assert [entry["pack_id"] for entry in catalog.list_cache_lru()] == ["p1"]
    assert catalog.summary_stats()["cache_bytes"] == 500

    # Remoção de objeto exclusivamente local sem pacote.
    removed: list[str] = []
    catalog.remove_local_object(SHA_B, lambda row: removed.append(row["sha256"]))
    assert removed == [SHA_B]
    assert catalog.get_object(SHA_B) is None

    with pytest.raises(KeyError):
        catalog.remove_local_object(SHA_B, lambda _row: None)

    # Objeto empacotado não pode ser removido via remove_local_object.
    catalog.insert_pack(
        pack_id="pack-lock",
        group_name=group,
        local_path="/tmp/pack-lock.zip",
        remote_path="cold:ics/pack-lock.zip",
        sha256=SHA_C,
        size=100,
        object_hashes=[SHA_A],
    )
    called = False

    def _should_not_run(_row: dict[str, Any]) -> None:
        nonlocal called
        called = True

    with pytest.raises(ValueError):
        catalog.remove_local_object(SHA_A, _should_not_run)
    assert called is False


def test_postgres_grants_dml_only_for_app_role(f106b_db) -> None:
    app, _owner, _dbname, _port, _dsn_app, _connect = f106b_db
    for table in ("storage_pack", "storage_object", "cache_entry", "agent_task", "telemetry_event"):
        exists = app.execute("SELECT to_regclass(%s) AS reg", (f"public.{table}",)).fetchone()["reg"]
        if exists is None:
            continue
        for priv in ("SELECT", "INSERT", "UPDATE", "DELETE"):
            allowed = app.execute(
                "SELECT has_table_privilege('dev_app', %s, %s) AS ok",
                (f"public.{table}", priv),
            ).fetchone()["ok"]
            assert allowed is True, (table, priv)
        assert (
            app.execute(
                "SELECT has_table_privilege('dev_app', %s, 'TRUNCATE') AS ok",
                (f"public.{table}",),
            ).fetchone()["ok"]
            is False
        ), (table, "TRUNCATE")

    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        app.execute("ALTER TABLE storage_pack ADD COLUMN _forbidden text")


def test_name_search_extensions_and_trigram_index(f106b_db) -> None:
    app, _owner, _dbname, _port, _dsn_app, _connect = f106b_db
    extensions = {
        row["extname"]
        for row in app.execute(
            "SELECT extname FROM pg_extension WHERE extname IN ('unaccent', 'pg_trgm')"
        ).fetchall()
    }
    assert extensions == {"unaccent", "pg_trgm"}
    index = app.execute(
        """SELECT am.amname, pg_get_indexdef(i.indexrelid) AS definition
           FROM pg_index i JOIN pg_class idx ON idx.oid = i.indexrelid
           JOIN pg_am am ON am.oid = idx.relam
           WHERE idx.relname = 'observation_nome_trgm_idx'"""
    ).fetchone()
    assert index is not None
    assert index["amname"] == "gin"
    assert "gin_trgm_ops" in index["definition"]
    assert "razao_social" in index["definition"]
    assert "nome_fantasia" in index["definition"]


def test_telemetry_event_typed_metrics_and_jsonb(f106b_db) -> None:
    app, _owner, _dbname, _port, _dsn_app, _connect = f106b_db
    task_id = app.execute(
        "INSERT INTO agent_task (tipo, alvo) VALUES ('investigar', 'empresa-1') RETURNING id"
    ).fetchone()["id"]
    event = app.execute(
        """INSERT INTO telemetry_event
           (tipo, tarefa_id, agente, execucao_id, tokens_entrada, tokens_saida,
            cpu_ms, duracao_ms, dados)
           VALUES ('concluida', %s, 'worker', 'run-1', 12, 8, 100, 250, %s::jsonb)
           RETURNING ts, tarefa_id, tokens_entrada, tokens_saida, cpu_ms, duracao_ms, dados""",
        (task_id, '{"origem":"teste"}'),
    ).fetchone()
    assert event["ts"] is not None
    assert event["tarefa_id"] == task_id
    assert event["tokens_entrada"] == 12
    assert event["tokens_saida"] == 8
    assert event["cpu_ms"] == 100
    assert event["duracao_ms"] == 250
    assert event["dados"] == {"origem": "teste"}


def test_agent_task_concurrent_skip_locked(f106b_db) -> None:
    app, _owner, dbname, _port, _dsn_app, connect = f106b_db

    t1 = app.execute(
        """
        INSERT INTO agent_task (tipo, alvo, prioridade, estado, idempotency_key, limite_tentativas)
        VALUES ('investigar', 'entidade-1', 10, 'pendente', 'key-1', 3)
        RETURNING id
        """
    ).fetchone()["id"]
    t2 = app.execute(
        """
        INSERT INTO agent_task (tipo, alvo, prioridade, estado, idempotency_key, limite_tentativas)
        VALUES ('investigar', 'entidade-2', 5, 'disponivel', 'key-2', 3)
        RETURNING id
        """
    ).fetchone()["id"]

    with connect(dbname, "dev_app") as w1, connect(dbname, "dev_app") as w2:
        w1.autocommit = False
        w2.autocommit = False

        # Worker 1 segura lock na primeira tarefa sem dar commit ainda.
        row1 = w1.execute(
            "SELECT * FROM claim_next_agent_task(%s::text, %s::integer)",
            ("worker-1", 120),
        ).fetchone()
        assert row1 is not None and row1["id"] == t1
        assert row1["estado"] == "em_execucao"
        assert row1["agente"] == "worker-1"

        # Worker 2 executa concorrentemente: SKIP LOCKED deve entregar t2 sem travar.
        row2 = w2.execute(
            "SELECT * FROM claim_next_agent_task(%s::text, %s::integer)",
            ("worker-2", 120),
        ).fetchone()
        assert row2 is not None and row2["id"] == t2
        assert row2["estado"] == "em_execucao"
        assert row2["agente"] == "worker-2"

        w1.commit()
        w2.commit()

        # Sem tarefas livres restantes.
        row3 = app.execute(
            "SELECT * FROM claim_next_agent_task(%s::text, %s::integer)",
            ("worker-3", 120),
        ).fetchone()
        assert row3 is None


def test_agent_task_expired_lease_recovery_and_retry(f106b_db) -> None:
    app, _owner, _dbname, _port, _dsn_app, _connect = f106b_db

    task_id = app.execute(
        """
        INSERT INTO agent_task (tipo, alvo, prioridade, estado, idempotency_key, limite_tentativas)
        VALUES ('enriquecer', 'entidade-lease', 1, 'disponivel', 'key-lease', 2)
        RETURNING id
        """
    ).fetchone()["id"]

    first = app.execute(
        "SELECT * FROM claim_next_agent_task(%s::text, %s::integer)",
        ("worker-a", 60),
    ).fetchone()
    assert first is not None and first["id"] == task_id
    assert first["tentativas"] == 1
    assert first["agente"] == "worker-a"

    # Força expiração da lease no passado para simular worker travado.
    app.execute(
        "UPDATE agent_task SET lease_until = now() - interval '5 minutes' WHERE id = %s",
        (task_id,),
    )

    # 2ª tentativa: recupera tarefa expirada e incrementa tentativas.
    recovered = app.execute(
        "SELECT * FROM claim_next_agent_task(%s::text, %s::integer)",
        ("worker-b", 60),
    ).fetchone()
    assert recovered is not None and recovered["id"] == task_id
    assert recovered["tentativas"] == 2
    assert recovered["agente"] == "worker-b"
    assert recovered["estado"] == "em_execucao"
    assert recovered["lease_until"] is not None

    # Expiração ao atingir limite_tentativas: marca 'falhou' e não reentrega.
    app.execute(
        "UPDATE agent_task SET lease_until = now() - interval '5 minutes' WHERE id = %s",
        (task_id,),
    )
    exhausted = app.execute(
        "SELECT * FROM claim_next_agent_task(%s::text, %s::integer)",
        ("worker-c", 60),
    ).fetchone()
    assert exhausted is None
    final_state = app.execute(
        "SELECT estado, lease_until FROM agent_task WHERE id = %s", (task_id,)
    ).fetchone()
    assert final_state == {"estado": "falhou", "lease_until": None}


def test_agent_task_finish_protected_by_agent_attempt_and_lease(f106b_db) -> None:
    app, _owner, _dbname, _port, _dsn_app, _connect = f106b_db

    task_id = app.execute(
        """
        INSERT INTO agent_task (tipo, alvo, prioridade, estado, idempotency_key, limite_tentativas)
        VALUES ('validar', 'entidade-finish', 1, 'pendente', 'key-finish', 3)
        RETURNING id
        """
    ).fetchone()["id"]

    claimed = app.execute(
        "SELECT * FROM claim_next_agent_task(%s::text, %s::integer)",
        ("worker-a", 60),
    ).fetchone()
    assert claimed is not None and claimed["id"] == task_id
    assert claimed["tentativas"] == 1

    # Agente errado não consegue finalizar.
    assert (
        app.execute(
            "SELECT finish_agent_task(%s::bigint, %s::text, %s::integer, %s::text, %s::jsonb) AS ok",
            (task_id, "worker-b", 1, "aprovada", '{"ok": false}'),
        ).fetchone()["ok"]
        is False
    )
    # Tentativa errada não consegue finalizar.
    assert (
        app.execute(
            "SELECT finish_agent_task(%s::bigint, %s::text, %s::integer, %s::text, %s::jsonb) AS ok",
            (task_id, "worker-a", 2, "aprovada", '{"ok": false}'),
        ).fetchone()["ok"]
        is False
    )

    # Lease expirada impede finalização do worker antigo.
    app.execute(
        "UPDATE agent_task SET lease_until = now() - interval '1 minute' WHERE id = %s",
        (task_id,),
    )
    assert (
        app.execute(
            "SELECT finish_agent_task(%s::bigint, %s::text, %s::integer, %s::text, %s::jsonb) AS ok",
            (task_id, "worker-a", 1, "aprovada", '{"ok": false}'),
        ).fetchone()["ok"]
        is False
    )

    # Outro worker recupera a tarefa (tentativa 2); worker antigo segue barrado, novo finaliza.
    reclaimed = app.execute(
        "SELECT * FROM claim_next_agent_task(%s::text, %s::integer)",
        ("worker-b", 60),
    ).fetchone()
    assert reclaimed is not None and reclaimed["tentativas"] == 2
    assert (
        app.execute(
            "SELECT finish_agent_task(%s::bigint, %s::text, %s::integer, %s::text, %s::jsonb) AS ok",
            (task_id, "worker-a", 1, "aprovada", '{"ok": false}'),
        ).fetchone()["ok"]
        is False
    )
    assert (
        app.execute(
            "SELECT finish_agent_task(%s::bigint, %s::text, %s::integer, %s::text, %s::jsonb) AS ok",
            (task_id, "worker-b", 2, "aprovada", '{"ok": true}'),
        ).fetchone()["ok"]
        is True
    )

    row = app.execute(
        "SELECT estado, lease_until, concluido_em, resultado FROM agent_task WHERE id = %s",
        (task_id,),
    ).fetchone()
    assert row["estado"] == "aprovada"
    assert row["lease_until"] is None
    assert row["concluido_em"] is not None
    assert row["resultado"] == {"ok": True}


def test_finish_agent_task_invalid_state_message_is_utf8(f106b_db) -> None:
    app, _owner, _dbname, _port, _dsn_app, _connect = f106b_db
    with pytest.raises(psycopg.errors.InvalidParameterValue, match="Estado final inválido para tarefa"):
        with app.transaction():
            app.execute(
                "SELECT finish_agent_task(1, 'worker', 1, 'estado_invalido', NULL)"
            )
