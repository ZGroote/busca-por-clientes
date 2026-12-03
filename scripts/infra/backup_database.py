"""Dump PostgreSQL and record row counts from its exported MVCC snapshot."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg import sql


def create_backup(*, pg_dump: Path, database: str, port: int, output: Path) -> Path:
    manifest_path = Path(f"{output}.manifest.json")
    if output.exists() or manifest_path.exists():
        raise FileExistsError(f"Backup já existe: {output}")

    output.parent.mkdir(parents=True, exist_ok=True)
    connection = psycopg.connect(
        host="127.0.0.1",
        port=port,
        dbname=database,
        user="ics_admin",
        password=os.environ.get("PGPASSWORD"),
        autocommit=True,
    )
    try:
        connection.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
        snapshot = connection.execute("SELECT pg_export_snapshot()").fetchone()[0]
        created_at = datetime.now(timezone.utc).isoformat()
        tables = connection.execute(
            """SELECT table_schema, table_name
               FROM information_schema.tables
               WHERE table_type = 'BASE TABLE'
                 AND table_schema NOT IN ('pg_catalog', 'information_schema')
               ORDER BY table_schema, table_name"""
        ).fetchall()
        counts = {}
        for schema, name in tables:
            count = connection.execute(
                sql.SQL("SELECT count(*) FROM {}.{}").format(
                    sql.Identifier(schema), sql.Identifier(name)
                )
            ).fetchone()[0]
            counts[f"{schema}.{name}"] = count

        subprocess.run(
            [
                str(pg_dump), "-Fc", f"--snapshot={snapshot}", "-h", "127.0.0.1",
                "-p", str(port), "-U", "ics_admin", "-d", database, "-f", str(output),
            ],
            check=True,
            env=os.environ.copy(),
        )
        connection.execute("COMMIT")
        manifest = {
            "version": 1,
            "database": database,
            "dump": output.name,
            "created_at": created_at,
            "table_counts": counts,
        }
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"{database}: snapshot {snapshot}; {len(counts)} table counts")
        return manifest_path
    except Exception:
        output.unlink(missing_ok=True)
        manifest_path.unlink(missing_ok=True)
        try:
            connection.execute("ROLLBACK")
        except psycopg.Error:
            pass
        raise
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pg-dump", required=True, type=Path)
    parser.add_argument("--database", required=True)
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    create_backup(pg_dump=args.pg_dump, database=args.database, port=args.port, output=args.output)


if __name__ == "__main__":
    main()
