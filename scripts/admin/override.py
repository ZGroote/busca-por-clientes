"""Override administrativo executado por operador, com auditoria no PostgreSQL."""

import argparse
import json
from pathlib import Path

import psycopg
from psycopg import sql

from ics.storage import StorageManager


TABLES = ("entity", "observation", "verification", "snapshot", "ingestion_run")
CATEGORIES = ("privacidade", "seguranca", "retencao", "restauracao", "migracao")
ENV_KEYS = {
    "PGHOST": "host",
    "PGPORT": "port",
    "PGDATABASE": "dbname",
    "PGUSER": "user",
    "PGPASSWORD": "password",
}


def connection_options(path):
    options = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        name = ENV_KEYS.get(key.strip())
        if sep and name is not None:
            if name in options:
                raise ValueError("Chave de conexão duplicada")
            options[name] = value
    if options.keys() < set(ENV_KEYS.values()) or not options["user"].endswith("_owner"):
        raise ValueError("Informe um arquivo PG completo da role _owner")
    return options


def main(argv=None, *, storage=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--motivo", required=True)
    parser.add_argument("--autorizado-por", required=True)
    parser.add_argument("--categoria", choices=CATEGORIES, required=True)
    parser.add_argument("--tabela", choices=TABLES, required=True)
    parser.add_argument("--ids", required=True)
    parser.add_argument("--acao", choices=("apagar", "redigir"), required=True)
    args = parser.parse_args(argv)
    motivo, autorizado = args.motivo.strip(), args.autorizado_por.strip()
    if not motivo or not autorizado:
        parser.error("Motivo e autorização são obrigatórios")
    if args.acao == "redigir" and args.tabela != "observation":
        parser.error("Redação disponível somente para observation")
    try:
        ids = sorted({int(item) for item in args.ids.split(",")})
        if not all(0 < item <= 2**63 - 1 for item in ids):
            raise ValueError
    except ValueError:
        parser.error("IDs devem ser inteiros positivos separados por vírgulas")
    try:
        options = connection_options(args.env_file)
    except (OSError, ValueError):
        parser.error("Arquivo de conexão inválido ou indisponível")

    table = sql.Identifier("public", args.tabela)
    try:
        with psycopg.connect(**options) as conn:
            existing = conn.execute(
                sql.SQL("SELECT id FROM {} WHERE id = ANY(%s) ORDER BY id FOR UPDATE").format(table),
                (ids,),
            ).fetchall()
            if len(existing) != len(ids):
                parser.error("Há ID inexistente na tabela solicitada")
            authorization_id, = conn.execute(
                """INSERT INTO public.admin_authorization
                   (categoria, motivo, autorizado_por, escopo, expira_em)
                   VALUES (%s, %s, %s, %s, clock_timestamp() + interval '15 minutes') RETURNING id""",
                (args.categoria, motivo, autorizado, args.tabela),
            ).fetchone()
            conn.execute("SELECT set_config('ics.admin_authorization_id', %s, true)", (str(authorization_id),))
            if args.acao == "redigir":
                conn.execute(sql.SQL("""UPDATE {} SET valor = NULL, valor_geom = NULL,
                    valor_entity_id = NULL, evidence_ref = NULL, ausencia = 'removido'
                    WHERE id = ANY(%s)""").format(table), (ids,))
            else:
                conn.execute(sql.SQL("DELETE FROM {} WHERE id = ANY(%s)").format(table), (ids,))
            rows = conn.execute(
                "SELECT to_jsonb(a) FROM public.admin_audit a WHERE authorization_id = %s ORDER BY id",
                (authorization_id,),
            ).fetchall()
    except psycopg.Error as error:
        parser.error(f"Override revertido pelo PostgreSQL (SQLSTATE {error.sqlstate or 'indisponível'})")

    if rows:
        body = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row, in rows).encode("utf-8")
        try:
            (storage if storage is not None else StorageManager()).put(
                body, group="auditoria", reproducible=False
            )
        except Exception:
            parser.error(f"Alteração confirmada. Exportação da auditoria {authorization_id} falhou")


if __name__ == "__main__":
    main()
