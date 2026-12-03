from __future__ import annotations

import json
from pathlib import Path

from scripts.infra import backup_database


class _Cursor:
    def __init__(self, rows=()):
        self.rows = list(rows)

    def fetchone(self):
        return self.rows.pop(0)

    def fetchall(self):
        return list(self.rows)


class _Connection:
    def __init__(self):
        self.calls = []
        self.counts = iter((9, 1_867_203))

    def execute(self, query):
        self.calls.append(str(query))
        if query == "SELECT pg_export_snapshot()":
            return _Cursor([("00000004-0000000A-1",)])
        if "information_schema.tables" in str(query):
            return _Cursor([("public", "ingestion_run"), ("public", "observation")])
        if "count(*)" in str(query):
            return _Cursor([(next(self.counts),)])
        return _Cursor()

    def close(self):
        self.closed = True


def test_backup_manifest_and_dump_share_exported_snapshot(monkeypatch, tmp_path: Path) -> None:
    connection = _Connection()
    command = []
    monkeypatch.setattr(backup_database.psycopg, "connect", lambda **_: connection)

    def fake_run(args, *, check, env):
        command.extend(args)
        Path(args[-1]).write_bytes(b"synthetic dump")

    monkeypatch.setattr(backup_database.subprocess, "run", fake_run)
    output = tmp_path / "ics_dev.dump"
    manifest_path = backup_database.create_backup(
        pg_dump=Path("pg_dump.exe"), database="ics_dev", port=5434, output=output
    )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["table_counts"] == {
        "public.ingestion_run": 9,
        "public.observation": 1_867_203,
    }
    assert "--snapshot=00000004-0000000A-1" in command
    assert connection.calls[0] == "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY"
    assert connection.calls[-1] == "COMMIT"
    assert connection.closed
