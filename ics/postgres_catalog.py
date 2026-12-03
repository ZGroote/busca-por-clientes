"""Catálogo PostgreSQL compatível com ``StorageCatalog`` de ``ics.storage``."""

from __future__ import annotations

import time
from collections.abc import Callable
from contextlib import contextmanager
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row


class PostgresCatalog:
    """Persistência HOT/COLD em PostgreSQL; o schema é criado pelas migrações."""

    def __init__(self, conninfo: str) -> None:
        if not conninfo.strip():
            raise ValueError("conninfo PostgreSQL vazio")
        self.conninfo = conninfo

    @contextmanager
    def _connect(self) -> Iterator[psycopg.Connection[dict[str, Any]]]:
        with psycopg.connect(self.conninfo, row_factory=dict_row) as conn:
            yield conn

    def get_object(self, sha256: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            return conn.execute(
                "SELECT * FROM public.storage_object WHERE sha256 = %s", (sha256,)
            ).fetchone()

    def list_group_hashes(self, group_name: str) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT sha256 FROM public.storage_object WHERE group_name = %s "
                "ORDER BY created_at, sha256",
                (group_name,),
            ).fetchall()
            return [row["sha256"] for row in rows]

    def remove_local_object(
        self, sha256: str, remove: Callable[[dict[str, Any]], None]
    ) -> None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM public.storage_object WHERE sha256 = %s FOR UPDATE",
                (sha256,),
            ).fetchone()
            if row is None:
                raise KeyError(f"Objeto não encontrado no catálogo: {sha256}")
            if row["pack_id"] is not None or row["location"] != "local":
                raise ValueError("Somente objetos locais sem pacote podem ser removidos")
            remove(row)
            conn.execute("DELETE FROM public.storage_object WHERE sha256 = %s", (sha256,))

    def upsert_object(
        self,
        *,
        sha256: str,
        size: int,
        group_name: str,
        reproducible: bool,
        location: str,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO public.storage_object
                   (sha256, size, group_name, pack_id, location, reproducible)
                   VALUES (%s, %s, %s, NULL, %s, %s)
                   ON CONFLICT (sha256) DO UPDATE SET
                     location = CASE
                       WHEN storage_object.location = 'cold' AND EXCLUDED.location = 'local'
                         THEN 'both' ELSE storage_object.location END,
                     reproducible = storage_object.reproducible AND EXCLUDED.reproducible""",
                (sha256, size, group_name, location, reproducible),
            )

    def list_unpacked_objects(self, group_name: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return conn.execute(
                """SELECT * FROM public.storage_object
                   WHERE group_name = %s AND pack_id IS NULL
                     AND location IN ('local', 'both')
                   ORDER BY created_at, sha256""",
                (group_name,),
            ).fetchall()

    def insert_pack(
        self,
        *,
        pack_id: str,
        group_name: str,
        local_path: str,
        remote_path: str,
        sha256: str,
        size: int,
        object_hashes: list[str],
    ) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO public.storage_pack
                   (id, group_name, local_path, remote_path, sha256, size, status)
                   VALUES (%s, %s, %s, %s, %s, %s, 'pending')""",
                (pack_id, group_name, local_path, remote_path, sha256, size),
            )
            if object_hashes:
                claimed = conn.execute(
                    """UPDATE public.storage_object SET pack_id = %s
                       WHERE sha256 = ANY(%s) AND pack_id IS NULL
                         AND location IN ('local', 'both')
                       RETURNING sha256""",
                    (pack_id, object_hashes),
                ).fetchall()
                if len(claimed) != len(object_hashes):
                    raise ValueError("Os objetos do pacote mudaram durante a preparação")
            return conn.execute(
                "SELECT * FROM public.storage_pack WHERE id = %s", (pack_id,)
            ).fetchone()

    def get_pack(self, pack_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            return conn.execute(
                "SELECT * FROM public.storage_pack WHERE id = %s", (pack_id,)
            ).fetchone()

    def list_pending_packs(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return conn.execute(
                """SELECT * FROM public.storage_pack
                   WHERE status IN ('pending', 'uploaded')
                   ORDER BY created_at, id"""
            ).fetchall()

    def mark_pack_uploaded(self, pack_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """UPDATE public.storage_pack SET status = 'uploaded',
                   uploaded_at = clock_timestamp()
                   WHERE id = %s AND status <> 'verified'""",
                (pack_id,),
            )

    def mark_pack_verified(self, pack_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """UPDATE public.storage_pack SET status = 'verified',
                   uploaded_at = COALESCE(uploaded_at, clock_timestamp()),
                   verified_at = clock_timestamp() WHERE id = %s""",
                (pack_id,),
            )
            conn.execute(
                """UPDATE public.storage_object SET
                   location = CASE WHEN location = 'local' THEN 'both' ELSE location END,
                   verified_at = clock_timestamp() WHERE pack_id = %s""",
                (pack_id,),
            )

    def list_evictable_objects(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return conn.execute(
                """SELECT o.* FROM public.storage_object o
                   JOIN public.storage_pack p ON p.id = o.pack_id
                   WHERE o.location IN ('local', 'both') AND p.status = 'verified'
                     AND o.verified_at IS NOT NULL
                   ORDER BY o.created_at, o.sha256"""
            ).fetchall()

    def mark_object_cold_only(self, sha256: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE public.storage_object SET location = 'cold' WHERE sha256 = %s",
                (sha256,),
            )

    def touch_cache(self, pack_id: str, size: int) -> None:
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO public.cache_entry (pack_id, size, last_accessed)
                   VALUES (%s, %s, %s)
                   ON CONFLICT (pack_id) DO UPDATE SET
                     size = EXCLUDED.size, last_accessed = EXCLUDED.last_accessed""",
                (pack_id, size, time.time()),
            )

    def list_cache_lru(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return conn.execute(
                "SELECT * FROM public.cache_entry ORDER BY last_accessed, pack_id"
            ).fetchall()

    def delete_cache_entry(self, pack_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM public.cache_entry WHERE pack_id = %s", (pack_id,))

    def summary_stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            totals = conn.execute(
                """SELECT
                     COALESCE((SELECT sum(size) FROM public.storage_object
                               WHERE location IN ('local', 'both')), 0) AS hot_bytes,
                     COALESCE((SELECT sum(size) FROM public.storage_pack
                               WHERE status = 'verified'), 0) AS pack_cold_bytes,
                     COALESCE((SELECT sum(size) FROM public.cache_entry), 0) AS cache_bytes,
                     (SELECT count(*) FROM public.storage_object
                      WHERE reproducible = false AND location IN ('local', 'cold')) AS irrep_count,
                     COALESCE((SELECT sum(size) FROM public.storage_object
                      WHERE reproducible = false AND location IN ('local', 'cold')), 0) AS irrep_bytes"""
            ).fetchone()
            packs = {"pending": 0, "uploaded": 0, "verified": 0}
            for row in conn.execute(
                "SELECT status, count(*) AS cnt FROM public.storage_pack GROUP BY status"
            ).fetchall():
                packs[row["status"]] = int(row["cnt"])
            return {
                "hot_bytes": int(totals["hot_bytes"]),
                "cache_bytes": int(totals["cache_bytes"]),
                "cold_bytes": int(totals["pack_cold_bytes"]),
                "packs": packs,
                "irreproducible_without_redundancy_count": int(totals["irrep_count"]),
                "irreproducible_without_redundancy_bytes": int(totals["irrep_bytes"]),
            }
