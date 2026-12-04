"""Storage Manager HOT/COLD conforme ADR-006.

Camadas:
- HOT (local): ``<root>/objects/aa/bb/<sha256>``
- Staging de pacotes: ``<root>/packs/<pack_id>.zip`` + manifesto JSON
- Cache LRU (local): ``<root>/cache/<pack_id>.zip``
- COLD (remoto via rclone ou backend injetado)
- Catálogo SQLite temporário em ``<root>/catalog.sqlite`` (encapsulado em ``_Catalog``
  para migração direta às tabelas Postgres ``storage_object`` e ``storage_pack``).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
import uuid
import zipfile
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, BinaryIO, Callable, Iterator, Protocol


DEFAULT_STORAGE_ROOT = r"C:\ics\storage"
DEFAULT_PACK_TARGET_MB = 256
DEFAULT_HOT_BUDGET_BYTES = 1 * 1024 * 1024 * 1024  # 1 GiB
DEFAULT_CACHE_BUDGET_BYTES = 2 * 1024 * 1024 * 1024  # 2 GiB
DEFAULT_MIN_FREE_DISK_BYTES = 5 * 1024 * 1024 * 1024  # 5 GiB


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_stream(fh: BinaryIO) -> str:
    digest = hashlib.sha256()
    for chunk in iter(lambda: fh.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def _sha256_file(path: Path) -> str:
    with path.open("rb") as fh:
        return _sha256_stream(fh)


def _validate_group(group: str) -> None:
    if re.search(r"[:\\\x00-\x1f]", group) or any(
        not part or part.endswith((".", " ")) for part in group.split("/")
    ):
        raise ValueError(f"Grupo de armazenamento inválido: {group!r}")


def _sanitize_group(group: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", group.strip("/\\"))
    return cleaned or "default"


def _join_remote(base: str, *parts: str) -> str:
    clean_parts = [p.strip("/\\") for p in parts if p and p.strip("/\\")]
    if not base:
        return "/".join(clean_parts)
    if base.endswith((":", "/", "\\")):
        return base + "/".join(clean_parts)
    return base + "/" + "/".join(clean_parts)


@dataclass(frozen=True)
class StorageConfig:
    root: Path
    cold_remote: str = ""
    pack_target_mb: int = DEFAULT_PACK_TARGET_MB
    hot_budget_bytes: int = DEFAULT_HOT_BUDGET_BYTES
    cache_budget_bytes: int = DEFAULT_CACHE_BUDGET_BYTES
    min_free_disk_bytes: int = DEFAULT_MIN_FREE_DISK_BYTES
    rclone_bin: str = "rclone"

    @property
    def pack_target_bytes(self) -> int:
        return max(1, self.pack_target_mb) * 1024 * 1024

    @classmethod
    def from_env(cls) -> StorageConfig:
        return cls(
            root=Path(os.environ.get("ICS_STORAGE_ROOT", DEFAULT_STORAGE_ROOT)),
            cold_remote=os.environ.get("ICS_COLD_REMOTE", ""),
            pack_target_mb=int(os.environ.get("PACK_TARGET_MB", str(DEFAULT_PACK_TARGET_MB))),
            hot_budget_bytes=int(
                os.environ.get("HOT_BUDGET_BYTES", str(DEFAULT_HOT_BUDGET_BYTES))
            ),
            cache_budget_bytes=int(
                os.environ.get("CACHE_BUDGET_BYTES", str(DEFAULT_CACHE_BUDGET_BYTES))
            ),
            min_free_disk_bytes=int(
                os.environ.get("MIN_FREE_DISK_BYTES", str(DEFAULT_MIN_FREE_DISK_BYTES))
            ),
            rclone_bin=os.environ.get("RCLONE_BIN", "rclone"),
        )


class RemoteBackend(Protocol):
    """Contrato mínimo de transporte COLD (rclone real ou fake em testes)."""

    def copy_to_remote(self, local_path: Path, remote_dir: str) -> None: ...

    def verify_remote(self, local_path: Path, remote_dir: str) -> bool: ...

    def copy_from_remote(self, remote_file: str, local_dir: Path) -> None: ...
    def delete_file(self, remote_file: str) -> None: ...


class RcloneBackend:
    """Backend COLD usando rclone copy e comparação do conteúdo baixado."""

    def __init__(self, rclone_bin: str = "rclone") -> None:
        self.rclone_bin = rclone_bin

    def copy_to_remote(self, local_path: Path, remote_dir: str) -> None:
        subprocess.run(
            [self.rclone_bin, "copy", str(local_path), remote_dir],
            check=True,
            capture_output=True,
            text=True,
        )

    def verify_remote(self, local_path: Path, remote_dir: str) -> bool:
        if not local_path.is_file():
            return False
        proc = subprocess.run(
            [self.rclone_bin, "check", "--download", "--one-way",
             "--match", "-", "--", str(local_path), remote_dir],
            check=False,
            capture_output=True,
            text=True,
        )
        return proc.returncode == 0 and proc.stdout.splitlines() == [local_path.name]

    def copy_from_remote(self, remote_file: str, local_dir: Path) -> None:
        local_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [self.rclone_bin, "copy", remote_file, str(local_dir)],
            check=True,
            capture_output=True,
            text=True,
        )

    def delete_file(self, remote_file: str) -> None:
        stat = subprocess.run([self.rclone_bin, "lsjson", "--stat", "--", remote_file],
                              check=False, capture_output=True, text=True)
        if stat.returncode in (3, 4):
            return
        if stat.returncode:
            raise subprocess.CalledProcessError(stat.returncode, stat.args, stat.stdout, stat.stderr)
        try:
            subprocess.run([self.rclone_bin, "deletefile", "--", remote_file],
                           check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError:
            retry = subprocess.run([self.rclone_bin, "lsjson", "--stat", "--", remote_file],
                                   check=False, capture_output=True, text=True)
            if retry.returncode not in (3, 4):
                raise


class StorageCatalog(Protocol):
    """Persistência usada pelo gerenciador, independente de SQLite."""

    def get_object(self, sha256: str) -> dict[str, Any] | None: ...
    def list_group_hashes(self, group_name: str) -> list[str]: ...
    def list_group_objects(self, group_name: str) -> list[dict[str, Any]]: ...
    def list_group_packs(self, group_name: str) -> list[dict[str, Any]]: ...
    def delete_group(self, group_name: str) -> None: ...
    def remove_local_object(self, sha256: str, remove: Callable[[dict[str, Any]], None]) -> None: ...
    def upsert_object(
        self, *, sha256: str, size: int, group_name: str, reproducible: bool, location: str,
    ) -> None: ...
    def list_unpacked_objects(self, group_name: str) -> list[dict[str, Any]]: ...
    def insert_pack(
        self, *, pack_id: str, group_name: str, local_path: str, remote_path: str,
        sha256: str, size: int, object_hashes: list[str],
    ) -> dict[str, Any]: ...
    def get_pack(self, pack_id: str) -> dict[str, Any] | None: ...
    def list_pending_packs(self, group_name: str | None = None) -> list[dict[str, Any]]: ...
    def mark_pack_uploaded(self, pack_id: str) -> None: ...
    def mark_pack_verified(self, pack_id: str) -> None: ...
    def list_evictable_objects(self) -> list[dict[str, Any]]: ...
    def mark_object_cold_only(self, sha256: str) -> None: ...
    def touch_cache(self, pack_id: str, size: int) -> None: ...
    def list_cache_lru(self) -> list[dict[str, Any]]: ...
    def delete_cache_entry(self, pack_id: str) -> None: ...
    def summary_stats(self) -> dict[str, Any]: ...


class _Catalog:
    """Catálogo SQLite isolado atrás de funções pequenas.

    Espelha o futuro schema Postgres (``storage_object`` e ``storage_pack``).
    """

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.row_factory = sqlite3.Row
            yield conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS storage_pack (
                    id TEXT PRIMARY KEY,
                    group_name TEXT NOT NULL,
                    local_path TEXT NOT NULL,
                    remote_path TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    size INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    uploaded_at TEXT,
                    verified_at TEXT
                );

                CREATE TABLE IF NOT EXISTS storage_object (
                    sha256 TEXT PRIMARY KEY,
                    size INTEGER NOT NULL,
                    group_name TEXT NOT NULL,
                    pack_id TEXT,
                    location TEXT NOT NULL,
                    reproducible INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    verified_at TEXT,
                    FOREIGN KEY (pack_id) REFERENCES storage_pack(id)
                );

                CREATE TABLE IF NOT EXISTS cache_entry (
                    pack_id TEXT PRIMARY KEY,
                    size INTEGER NOT NULL,
                    last_accessed REAL NOT NULL
                );
                """
            )

    def get_object(self, sha256: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM storage_object WHERE sha256 = ?", (sha256,)
            ).fetchone()
            return dict(row) if row else None

    def list_group_hashes(self, group_name: str) -> list[str]:
        with self._connect() as conn:
            return [row["sha256"] for row in conn.execute(
                "SELECT sha256 FROM storage_object WHERE group_name = ? ORDER BY created_at, rowid",
                (group_name,),
            )]

    def list_group_objects(self, group_name: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return [dict(row) for row in conn.execute(
                "SELECT * FROM storage_object WHERE group_name = ? ORDER BY created_at, rowid",
                (group_name,),
            )]

    def list_group_packs(self, group_name: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return [dict(row) for row in conn.execute(
                "SELECT * FROM storage_pack WHERE group_name = ? ORDER BY created_at, id",
                (group_name,),
            )]

    def delete_group(self, group_name: str) -> None:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("DELETE FROM cache_entry WHERE pack_id IN "
                         "(SELECT id FROM storage_pack WHERE group_name = ?)", (group_name,))
            conn.execute("DELETE FROM storage_object WHERE group_name = ?", (group_name,))
            conn.execute("DELETE FROM storage_pack WHERE group_name = ?", (group_name,))

    def remove_local_object(self, sha256: str, remove: Callable[[dict[str, Any]], None]) -> None:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM storage_object WHERE sha256 = ?", (sha256,)).fetchone()
            if row is None:
                raise KeyError(f"Objeto não encontrado no catálogo: {sha256}")
            if row["pack_id"] is not None or row["location"] != "local":
                raise ValueError("Somente objetos locais sem pacote podem ser removidos")
            remove(dict(row))
            conn.execute("DELETE FROM storage_object WHERE sha256 = ?", (sha256,))

    def upsert_object(
        self,
        *,
        sha256: str,
        size: int,
        group_name: str,
        reproducible: bool,
        location: str,
    ) -> None:
        now = _utc_now_iso()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT location FROM storage_object WHERE sha256 = ?", (sha256,)
            ).fetchone()
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO storage_object (
                        sha256, size, group_name, pack_id, location, reproducible, created_at
                    ) VALUES (?, ?, ?, NULL, ?, ?, ?)
                    """,
                    (sha256, size, group_name, location, int(reproducible), now),
                )
            else:
                conn.execute(
                    """
                    UPDATE storage_object
                    SET location = CASE WHEN location = 'cold' AND ? = 'local'
                                        THEN 'both' ELSE location END,
                        reproducible = MIN(reproducible, ?)
                    WHERE sha256 = ?
                    """,
                    (location, int(reproducible), sha256),
                )

    def list_unpacked_objects(self, group_name: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM storage_object
                WHERE group_name = ?
                  AND pack_id IS NULL
                  AND location IN ('local', 'both')
                ORDER BY created_at ASC, sha256 ASC
                """,
                (group_name,),
            ).fetchall()
            return [dict(r) for r in rows]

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
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO storage_pack (
                    id, group_name, local_path, remote_path, sha256, size, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (pack_id, group_name, local_path, remote_path, sha256, size, now),
            )
            claims = conn.executemany(
                """UPDATE storage_object SET pack_id = ?
                   WHERE sha256 = ? AND pack_id IS NULL AND location IN ('local', 'both')""",
                [(pack_id, h) for h in object_hashes],
            )
            if claims.rowcount != len(object_hashes):
                raise ValueError("Os objetos do pacote mudaram durante a preparação")
            row = conn.execute(
                "SELECT * FROM storage_pack WHERE id = ?", (pack_id,)
            ).fetchone()
            return dict(row)

    def get_pack(self, pack_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM storage_pack WHERE id = ?", (pack_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_pending_packs(self, group_name: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if group_name is None:
                rows = conn.execute("SELECT * FROM storage_pack WHERE status IN ('pending','uploaded') ORDER BY created_at,id")
            else:
                rows = conn.execute("SELECT * FROM storage_pack WHERE status IN ('pending','uploaded') AND group_name=? ORDER BY created_at,id",
                                    (group_name,))
            rows = rows.fetchall()
            return [dict(r) for r in rows]

    def mark_pack_uploaded(self, pack_id: str) -> None:
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE storage_pack
                SET status = 'uploaded', uploaded_at = ?
                WHERE id = ? AND status != 'verified'
                """,
                (now, pack_id),
            )

    def mark_pack_verified(self, pack_id: str) -> None:
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE storage_pack
                SET status = 'verified',
                    uploaded_at = COALESCE(uploaded_at, ?),
                    verified_at = ?
                WHERE id = ?
                """,
                (now, now, pack_id),
            )
            conn.execute(
                """
                UPDATE storage_object
                SET location = CASE WHEN location = 'local' THEN 'both' ELSE location END,
                    verified_at = ?
                WHERE pack_id = ?
                """,
                (now, pack_id),
            )

    def list_evictable_objects(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT o.*
                FROM storage_object o
                JOIN storage_pack p ON p.id = o.pack_id
                WHERE o.location IN ('local', 'both')
                  AND p.status = 'verified'
                  AND o.verified_at IS NOT NULL
                ORDER BY o.created_at ASC, o.sha256 ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def mark_object_cold_only(self, sha256: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE storage_object SET location = 'cold' WHERE sha256 = ?",
                (sha256,),
            )

    def touch_cache(self, pack_id: str, size: int) -> None:
        ts = time.time()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO cache_entry (pack_id, size, last_accessed)
                VALUES (?, ?, ?)
                ON CONFLICT(pack_id) DO UPDATE SET
                    size = excluded.size,
                    last_accessed = excluded.last_accessed
                """,
                (pack_id, size, ts),
            )

    def list_cache_lru(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM cache_entry ORDER BY last_accessed ASC, pack_id ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_cache_entry(self, pack_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM cache_entry WHERE pack_id = ?", (pack_id,))

    def summary_stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            hot_bytes = conn.execute(
                "SELECT COALESCE(SUM(size), 0) FROM storage_object WHERE location IN ('local', 'both')"
            ).fetchone()[0]
            cold_bytes = conn.execute(
                "SELECT COALESCE(SUM(size), 0) FROM storage_pack WHERE status = 'verified'"
            ).fetchone()[0]
            cache_bytes = conn.execute(
                "SELECT COALESCE(SUM(size), 0) FROM cache_entry"
            ).fetchone()[0]

            pack_counts = {"pending": 0, "uploaded": 0, "verified": 0}
            for row in conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM storage_pack GROUP BY status"
            ).fetchall():
                pack_counts[row["status"]] = int(row["cnt"])

            irrep_row = conn.execute(
                """
                SELECT COUNT(*) AS cnt, COALESCE(SUM(size), 0) AS total_bytes
                FROM storage_object
                WHERE reproducible = 0 AND location IN ('local', 'cold')
                """
            ).fetchone()

            return {
                "hot_bytes": int(hot_bytes),
                "cache_bytes": int(cache_bytes),
                "cold_bytes": int(cold_bytes),
                "packs": pack_counts,
                "irreproducible_without_redundancy_count": int(irrep_row["cnt"]),
                "irreproducible_without_redundancy_bytes": int(irrep_row["total_bytes"]),
            }


class StorageManager:
    """Gerenciador de armazenamento HOT/COLD em camadas."""

    def __init__(
        self,
        config: StorageConfig | None = None,
        *,
        remote: RemoteBackend | None = None,
        catalog: StorageCatalog | None = None,
    ) -> None:
        self.config = config or StorageConfig.from_env()
        self.root = self.config.root
        self.objects_dir = self.root / "objects"
        self.packs_dir = self.root / "packs"
        self.cache_dir = self.root / "cache"
        self.objects_dir.mkdir(parents=True, exist_ok=True)
        self.packs_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self._catalog = catalog if catalog is not None else _Catalog(self.root / "catalog.sqlite")
        self._remote: RemoteBackend = remote or RcloneBackend(self.config.rclone_bin)

    def object_path(self, sha256: str) -> Path:
        if not re.fullmatch(r"[a-f0-9]{64}", sha256):
            raise ValueError(f"SHA-256 inválido: {sha256!r}")
        return self.objects_dir / sha256[:2] / sha256[2:4] / sha256

    def put(self, data: bytes, *, group: str, reproducible: bool) -> str:
        """Grava objeto em HOT com deduplicação por sha256."""
        _validate_group(group)
        sha256 = hashlib.sha256(data).hexdigest()
        target = self.object_path(sha256)
        if not target.exists() or _sha256_file(target) != sha256:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(f".tmp.{uuid.uuid4().hex}")
            tmp.write_bytes(data)
            os.replace(tmp, target)

        self._catalog.upsert_object(
            sha256=sha256,
            size=len(data),
            group_name=group,
            reproducible=reproducible,
            location="local",
        )
        return sha256

    def objects(self, group: str) -> list[str]:
        """Lista os hashes do grupo em ordem de criação, inclusive no COLD."""
        _validate_group(group)
        return self._catalog.list_group_hashes(group)

    def remove(self, sha256: str, *, motivo: str) -> None:
        """Registra o motivo antes de remover um objeto exclusivamente local."""
        if not isinstance(motivo, str) or not motivo.strip():
            raise ValueError("Motivo obrigatório para remover objeto")
        path = self.object_path(sha256)

        def remove_local(obj: dict[str, Any]) -> None:
            if not path.is_file():
                raise FileNotFoundError(f"Objeto {sha256} ausente do HOT")
            entry = {"quando": _utc_now_iso(), "sha256": sha256, "grupo": obj["group_name"],
                     "tamanho": obj["size"], "motivo": motivo.strip()}
            with (self.root / "audit.jsonl").open("a", encoding="utf-8") as audit:
                audit.write(json.dumps(entry, ensure_ascii=False) + "\n")
                audit.flush()
                os.fsync(audit.fileno())
            path.unlink()

        self._catalog.remove_local_object(sha256, remove_local)

    def pack(self, group: str) -> list[dict[str, Any]]:
        """Agrupa objetos HOT não arquivados do grupo em pacotes ZIP até ~PACK_TARGET_MB."""
        if not self.config.cold_remote.strip():
            raise ValueError("ICS_COLD_REMOTE não configurado")
        _validate_group(group)
        objects = self._catalog.list_unpacked_objects(group)
        if not objects:
            return []

        target_bytes = self.config.pack_target_bytes
        batches: list[list[dict[str, Any]]] = []
        current_batch: list[dict[str, Any]] = []
        current_size = 0

        for obj in objects:
            obj_size = int(obj["size"])
            if current_batch and current_size + obj_size > target_bytes:
                batches.append(current_batch)
                current_batch = []
                current_size = 0
            current_batch.append(obj)
            current_size += obj_size

        if current_batch:
            batches.append(current_batch)

        created_packs: list[dict[str, Any]] = []
        safe_group = _sanitize_group(group)

        for batch in batches:
            pack_id = f"{safe_group}_{uuid.uuid4().hex[:12]}"
            zip_path = self.packs_dir / f"{pack_id}.zip"
            manifest_path = self.packs_dir / f"{pack_id}.manifest.json"
            sha_path = self.packs_dir / f"{pack_id}.sha256"

            manifest_entries: dict[str, dict[str, Any]] = {}
            with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
                for obj in batch:
                    sha = obj["sha256"]
                    src = self.object_path(sha)
                    zf.write(src, arcname=sha)
                    manifest_entries[sha] = {
                        "entry": sha,
                        "size": int(obj["size"]),
                    }

            pack_sha256 = _sha256_file(zip_path)
            pack_size = zip_path.stat().st_size
            remote_path = _join_remote(self.config.cold_remote, group, zip_path.name)

            manifest_payload = {
                "pack_id": pack_id,
                "group": group,
                "pack_sha256": pack_sha256,
                "pack_size": pack_size,
                "created_at": _utc_now_iso(),
                "objects": manifest_entries,
            }
            manifest_path.write_text(
                json.dumps(manifest_payload, indent=2, sort_keys=True),
                encoding="utf-8",
            )
            sha_path.write_text(f"{pack_sha256}  {zip_path.name}\n", encoding="utf-8")

            try:
                record = self._catalog.insert_pack(
                    pack_id=pack_id,
                    group_name=group,
                    local_path=str(zip_path),
                    remote_path=remote_path,
                    sha256=pack_sha256,
                    size=pack_size,
                    object_hashes=[o["sha256"] for o in batch],
                )
            except Exception:
                for path in (zip_path, manifest_path, sha_path):
                    path.unlink(missing_ok=True)
                raise
            created_packs.append(record)

        return created_packs

    def upload_pending(self, *, group_name: str | None = None) -> dict[str, Any]:
        """Envia pacotes pendentes ao COLD e só marca verified após conferência."""
        verified: list[str] = []
        failed: list[str] = []
        errors: dict[str, str] = {}

        pending = (self._catalog.list_pending_packs() if group_name is None
                   else self._catalog.list_pending_packs(group_name))
        for pack in pending:
            pack_id = pack["id"]
            zip_path = Path(pack["local_path"])
            manifest_path = zip_path.with_name(f"{pack_id}.manifest.json")
            try:
                _validate_group(pack["group_name"])
                remote_dir, separator, remote_name = pack["remote_path"].rpartition("/")
                if (
                    not separator or remote_name != zip_path.name or not remote_dir
                    or remote_dir == pack["group_name"]
                ):
                    raise ValueError("Destino COLD inválido no catálogo")
                if _sha256_file(zip_path) != pack["sha256"]:
                    raise ValueError("Integridade inválida para ZIP em staging")
                self._pack_manifest(pack)
                self._remote.copy_to_remote(zip_path, remote_dir)
                self._remote.copy_to_remote(manifest_path, remote_dir)
                self._catalog.mark_pack_uploaded(pack_id)
                if self._remote.verify_remote(zip_path, remote_dir) is not True:
                    raise ValueError("ZIP no COLD sem verificação positiva")
                self._catalog.mark_pack_verified(pack_id)
                zip_path.unlink()
                verified.append(pack_id)
            except Exception as exc:
                failed.append(pack_id)
                errors[pack_id] = f"{type(exc).__name__}: {exc}"

        return {"verified": verified, "failed": failed, "errors": errors}

    def expire_group(self, group_name: str, *, motivo: str) -> list[str]:
        """Apaga uma coorte expirada de HOT e COLD após registrar a ação."""
        _validate_group(group_name)
        if not group_name.startswith("evidencia/site_html/") or not motivo.strip():
            raise ValueError("Expiração restrita a grupos de HTML de sites com motivo")
        objects = self._catalog.list_group_objects(group_name)
        packs = self._catalog.list_group_packs(group_name)
        for pack in packs:
            if pack["status"] in ("uploaded", "verified"):
                self._remote.delete_file(pack["remote_path"])
                remote_dir, _, name = pack["remote_path"].rpartition("/")
                if not remote_dir or not name:
                    raise ValueError("Caminho remoto inválido no pacote expirado")
                self._remote.delete_file(f"{remote_dir}/{Path(name).stem}.manifest.json")
        audit_path = self.root / "audit.jsonl"
        with audit_path.open("a", encoding="utf-8") as audit:
            for obj in objects:
                audit.write(json.dumps({"quando": _utc_now_iso(), "sha256": obj["sha256"],
                                        "grupo": group_name, "tamanho": obj["size"],
                                        "motivo": motivo.strip(), "acao": "expirado"},
                                       ensure_ascii=False) + "\n")
            audit.flush()
            os.fsync(audit.fileno())
        for obj in objects:
            self.object_path(obj["sha256"]).unlink(missing_ok=True)
        for pack in packs:
            local_zip = Path(pack["local_path"])
            for path in (local_zip, local_zip.with_name(f"{pack['id']}.manifest.json"),
                         local_zip.with_suffix(".sha256"), self.cache_dir / f"{pack['id']}.zip"):
                path.unlink(missing_ok=True)
        self._catalog.delete_group(group_name)
        return [obj["sha256"] for obj in objects]

    def _pack_manifest(self, pack: dict[str, Any]) -> dict[str, Any]:
        path = Path(pack["local_path"]).with_name(f"{pack['id']}.manifest.json")
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if (
            not isinstance(manifest, dict)
            or manifest.get("pack_id") != pack["id"]
            or manifest.get("pack_sha256") != pack["sha256"]
            or manifest.get("pack_size") != pack["size"]
            or not isinstance(manifest.get("objects"), dict)
        ):
            raise ValueError("Manifesto incompatível com o pacote catalogado")
        return manifest["objects"]

    def _download_pack(self, pack: dict[str, Any], directory: Path) -> Path:
        downloaded = directory / f"{pack['id']}.zip"
        self._remote.copy_from_remote(pack["remote_path"], directory)
        if _sha256_file(downloaded) != pack["sha256"]:
            raise ValueError(f"Integridade inválida para pacote {pack['id']}")
        return downloaded

    def evict(self) -> dict[str, Any]:
        """Remove do HOT apenas objetos de pacotes verified até obedecer HOT_BUDGET_BYTES."""
        stats = self.status()
        hot_bytes = stats["hot_bytes"] + stats["staging_bytes"]
        evicted: list[str] = []
        freed_bytes = 0

        if hot_bytes <= self.config.hot_budget_bytes:
            return {"evicted": evicted, "freed_bytes": freed_bytes}

        candidates: dict[str, list[dict[str, Any]]] = {}
        for obj in self._catalog.list_evictable_objects():
            candidates.setdefault(obj["pack_id"], []).append(obj)
        for pack_id, objects in candidates.items():
            if hot_bytes <= self.config.hot_budget_bytes:
                break
            pack = self._catalog.get_pack(pack_id)
            if pack is None or pack["status"] != "verified" or not pack["verified_at"]:
                continue
            try:
                manifest = self._pack_manifest(pack)
                with tempfile.TemporaryDirectory(dir=self.root) as temporary:
                    # Uma marca antiga de verificação não comprova que o COLD ainda contém o ZIP.
                    downloaded = self._download_pack(pack, Path(temporary))
                    with zipfile.ZipFile(downloaded) as archive:
                        for obj in objects:
                            if hot_bytes <= self.config.hot_budget_bytes:
                                break
                            sha = obj["sha256"]
                            size = int(obj["size"])
                            if manifest.get(sha) != {"entry": sha, "size": size}:
                                continue
                            if archive.getinfo(sha).file_size != size:
                                continue
                            with archive.open(sha) as entry:
                                if _sha256_stream(entry) != sha:
                                    continue
                            path = self.object_path(sha)
                            if path.is_file():
                                path.unlink()
                                hot_bytes -= size
                                freed_bytes += size
                                evicted.append(sha)
                            self._catalog.mark_object_cold_only(sha)
            except (OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile, subprocess.SubprocessError):
                continue

        return {"evicted": evicted, "freed_bytes": freed_bytes}

    def _evict_cache_if_needed(self) -> None:
        entries = self._catalog.list_cache_lru()
        total = sum(int(e["size"]) for e in entries)
        for entry in entries:
            if total <= self.config.cache_budget_bytes:
                break
            pid = entry["pack_id"]
            cached_zip = self.cache_dir / f"{pid}.zip"
            if cached_zip.exists():
                cached_zip.unlink()
            self._catalog.delete_cache_entry(pid)
            total -= int(entry["size"])

    def get_local(self, sha256: str) -> bytes:
        """Recupera do HOT ou de um pacote já em cache."""
        return self.get(sha256, local_only=True)

    def get(self, sha256: str, *, local_only: bool = False) -> bytes:
        """Recupera objeto: HOT → cache LRU → baixa pacote do COLD."""
        obj = self._catalog.get_object(sha256)
        if obj is None:
            raise KeyError(f"Objeto não encontrado no catálogo: {sha256}")

        hot_path = self.object_path(sha256)
        if hot_path.exists():
            data = hot_path.read_bytes()
            if hashlib.sha256(data).hexdigest() != sha256:
                raise ValueError(f"Integridade inválida para objeto HOT {sha256}")
            return data

        pack_id = obj["pack_id"]
        if not pack_id:
            raise FileNotFoundError(f"Objeto {sha256} ausente do HOT e sem pacote")

        pack = self._catalog.get_pack(pack_id)
        if pack is None:
            raise FileNotFoundError(f"Pacote {pack_id} não encontrado no catálogo")

        cached_zip = self.cache_dir / f"{pack_id}.zip"
        if cached_zip.exists():
            try:
                data = self._read_zip_object(cached_zip, sha256)
                if local_only:
                    return data
            except (ValueError, KeyError, RuntimeError, zipfile.BadZipFile):
                if local_only:
                    raise
                cached_zip.unlink()
                self._catalog.delete_cache_entry(pack_id)
        if not cached_zip.exists():
            if local_only:
                raise FileNotFoundError(f"Objeto {sha256} indisponível no armazenamento local")
            with tempfile.TemporaryDirectory(dir=self.cache_dir) as temporary:
                downloaded = self._download_pack(pack, Path(temporary))
                data = self._read_zip_object(downloaded, sha256)
                downloaded.replace(cached_zip)
        self._catalog.touch_cache(pack_id, cached_zip.stat().st_size)
        self._evict_cache_if_needed()
        return data

    @staticmethod
    def _read_zip_object(path: Path, sha256: str) -> bytes:
        with zipfile.ZipFile(path) as archive:
            data = archive.read(sha256)
        if hashlib.sha256(data).hexdigest() != sha256:
            raise ValueError(f"Integridade inválida para objeto {sha256} no ZIP")
        return data

    def status(self) -> dict[str, Any]:
        """Retorna métricas por camada, pacotes, redundância e espaço em disco."""
        stats = self._catalog.summary_stats()
        staging_bytes = sum(path.stat().st_size for path in self.packs_dir.iterdir() if path.is_file())
        cache_bytes = sum(path.stat().st_size for path in self.cache_dir.glob("*.zip") if path.is_file())
        disk_free = int(shutil.disk_usage(self.root).free)
        pause = (
            stats["hot_bytes"] + staging_bytes > self.config.hot_budget_bytes
            or cache_bytes > self.config.cache_budget_bytes
            or disk_free < self.config.min_free_disk_bytes
        )
        return {
            **stats,
            "staging_bytes": staging_bytes,
            "cache_bytes": cache_bytes,
            "disk_free_bytes": disk_free,
            "budgets": {
                "hot_budget_bytes": self.config.hot_budget_bytes,
                "cache_budget_bytes": self.config.cache_budget_bytes,
                "min_free_disk_bytes": self.config.min_free_disk_bytes,
            },
            "should_pause": pause,
        }

    def should_pause(self) -> bool:
        """Indica estouro de orçamento local ou espaço livre abaixo do limiar."""
        return bool(self.status()["should_pause"])
