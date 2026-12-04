"""Testes do Storage Manager HOT/COLD (ics/storage.py)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import zipfile
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from ics.storage import RcloneBackend, StorageConfig, StorageManager


class LocalFolderRemote:
    """Backend COLD em pasta local para testes (substitui rclone quando ausente)."""

    def __init__(self, *, fail_copy_once: bool = False, fail_verify_once: bool = False) -> None:
        self.fail_copy_once = fail_copy_once
        self.fail_verify_once = fail_verify_once
        self.copy_to_calls: list[str] = []
        self.copy_from_calls: list[str] = []

    def copy_to_remote(self, local_path: Path, remote_dir: str) -> None:
        self.copy_to_calls.append(local_path.name)
        if self.fail_copy_once:
            self.fail_copy_once = False
            raise RuntimeError("upload interrompido simulado")
        dest_dir = Path(remote_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local_path, dest_dir / local_path.name)

    def verify_remote(self, local_path: Path, remote_dir: str) -> bool:
        if self.fail_verify_once:
            self.fail_verify_once = False
            return False
        remote_file = Path(remote_dir) / local_path.name
        if not remote_file.exists():
            return False
        local_hash = hashlib.sha256(local_path.read_bytes()).hexdigest()
        remote_hash = hashlib.sha256(remote_file.read_bytes()).hexdigest()
        return local_hash == remote_hash

    def copy_from_remote(self, remote_file: str, local_dir: Path) -> None:
        src = Path(remote_file)
        self.copy_from_calls.append(src.name)
        local_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, local_dir / src.name)

    def delete_file(self, remote_file: str) -> None:
        Path(remote_file).unlink(missing_ok=True)


def _make_manager(
    tmp_path: Path,
    *,
    remote: LocalFolderRemote | None = None,
    pack_target_mb: int = 1,
    hot_budget_bytes: int = 1024 * 1024,
    cache_budget_bytes: int = 1024 * 1024,
    min_free_disk_bytes: int = 0,
) -> StorageManager:
    cfg = StorageConfig(
        root=tmp_path / "storage",
        cold_remote=str(tmp_path / "cold"),
        pack_target_mb=pack_target_mb,
        hot_budget_bytes=hot_budget_bytes,
        cache_budget_bytes=cache_budget_bytes,
        min_free_disk_bytes=min_free_disk_bytes,
    )
    return StorageManager(cfg, remote=remote or LocalFolderRemote())


def test_put_dedup(tmp_path: Path) -> None:
    sm = _make_manager(tmp_path)
    payload = b"evidencia bruta sao carlos"

    h1 = sm.put(payload, group="sao-carlos/clinicas/2026-12/lote-1", reproducible=False)
    obj_path = sm.object_path(h1)
    assert obj_path.exists()
    assert obj_path == sm.root / "objects" / h1[:2] / h1[2:4] / h1

    # Marca um mtime antigo para confirmar que o segundo put não regrava o arquivo.
    os.utime(obj_path, (1_700_000_000, 1_700_000_000))
    mtime_before = obj_path.stat().st_mtime_ns

    h2 = sm.put(payload, group="sao-carlos/clinicas/2026-12/lote-1", reproducible=False)
    assert h2 == h1
    assert obj_path.stat().st_mtime_ns == mtime_before
    assert sm.get(h1) == payload


def test_expire_site_html_group_removes_verified_hot_and_cold_objects(tmp_path):
    remote = LocalFolderRemote()
    sm = _make_manager(tmp_path, remote=remote)
    group = "evidencia/site_html/20261203T100000-a1b2c3d4"
    digest = sm.put(b"compressed html", group=group, reproducible=False)
    pack, = sm.pack(group)
    assert sm.upload_pending(group_name=group)["verified"] == [pack["id"]]
    cold_files = list((tmp_path / "cold" / group).iterdir())
    assert len(cold_files) == 2

    assert sm.expire_group(group, motivo="retenção HTML de 90 dias concluída") == [digest]
    assert not sm.object_path(digest).exists()
    assert not list((tmp_path / "cold" / group).glob("*"))
    with pytest.raises(KeyError):
        sm.get(digest)


def test_expire_group_refuses_anything_outside_site_html(tmp_path):
    sm = _make_manager(tmp_path)
    with pytest.raises(ValueError, match="restrita"):
        sm.expire_group("receita/cnpj", motivo="teste")


def test_remove_objeto_local_apenda_auditoria_e_libera_catalogo(tmp_path):
    sm = _make_manager(tmp_path)
    group = "receita/sao-carlos/2026-11"
    first = sm.put(b"primeiro recorte", group=group, reproducible=True)
    second = sm.put(b"segundo recorte", group=group, reproducible=True)
    assert list(sm.objects(group)) == [first, second]
    audit = sm.root / "audit.jsonl"
    for sha, payload in [(first, b"primeiro recorte"), (second, b"segundo recorte")]:
        old = audit.read_bytes() if audit.exists() else b""
        sm.remove(sha, motivo="saneamento ADR-008")
        data = audit.read_bytes()
        assert data.startswith(old)
        entry, = [json.loads(line) for line in data[len(old):].splitlines()]
        assert entry["sha256"] == sha
        assert entry.get("grupo", entry.get("group")) == group
        assert entry.get("tamanho", entry.get("size")) == len(payload)
        assert entry.get("quando", entry.get("ts"))
        assert entry.get("motivo", entry.get("reason")) == "saneamento ADR-008"
        assert not sm.object_path(sha).exists()
        with pytest.raises(KeyError):
            sm.get(sha)
    assert list(sm.objects(group)) == []


def test_remove_preserva_objeto_se_auditoria_falhar(tmp_path):
    sm = _make_manager(tmp_path)
    sha = sm.put(b"preservar", group="g", reproducible=False)
    (sm.root / "audit.jsonl").mkdir()
    with pytest.raises((OSError, RuntimeError)):
        sm.remove(sha, motivo="saneamento")
    assert sm.get(sha) == b"preservar"
    assert list(sm.objects("g")) == [sha]


def test_remove_recusa_motivo_vazio_hash_desconhecido_e_objeto_empacotado(tmp_path):
    sm = _make_manager(tmp_path)
    loose = sm.put(b"solto", group="a", reproducible=False)
    packed = sm.put(b"em pacote", group="b", reproducible=False)
    assert sm.pack("b")
    with pytest.raises((ValueError, RuntimeError)):
        sm.remove(loose, motivo="  ")
    with pytest.raises((KeyError, ValueError, RuntimeError)):
        sm.remove("0" * 64, motivo="desconhecido")
    with pytest.raises((ValueError, RuntimeError)):
        sm.remove(packed, motivo="empacotado")
    assert sm.get(loose) == b"solto"
    assert sm.get(packed) == b"em pacote"
    audit = sm.root / "audit.jsonl"
    assert not audit.exists() or not audit.read_bytes()


def test_rclone_requires_a_matching_download(tmp_path, monkeypatch):
    local = tmp_path / "pack.zip"
    local.write_bytes(b"zip")
    backend = RcloneBackend()

    def run(argv, **kwargs):
        assert argv[:4] == ["rclone", "check", "--download", "--one-way"]
        assert argv[-2:] == [str(local), "crypt:group"]
        return subprocess.CompletedProcess(argv, returncode, stdout=matched)

    monkeypatch.setattr(subprocess, "run", run)
    for returncode, matched, expected in [(0, "pack.zip\n", True), (1, "pack.zip\n", False), (0, "", False)]:
        assert backend.verify_remote(local, "crypt:group") is expected


def test_corrupt_hot_is_never_returned(tmp_path):
    sm = _make_manager(tmp_path)
    sha = sm.put(b"original", group="g", reproducible=True)
    sm.object_path(sha).write_bytes(b"alterado")
    with pytest.raises(ValueError, match="Integridade"):
        sm.get(sha)


def test_duplicate_can_become_irreproducible(tmp_path):
    sm = _make_manager(tmp_path)
    for reproducible in (True, False, True):
        sm.put(b"original", group="g", reproducible=reproducible)
    assert sm.status()["irreproducible_without_redundancy_count"] == 1


def test_catalog_can_be_injected_without_sqlite(tmp_path):
    class MemoryCatalog:
        def __init__(self):
            self.objects = {}

        def upsert_object(self, **record):
            self.objects[record["sha256"]] = record

        def get_object(self, sha256):
            return self.objects.get(sha256)

    catalog = MemoryCatalog()
    sm = StorageManager(StorageConfig(root=tmp_path), catalog=catalog)
    sha = sm.put(b"dado", group="g", reproducible=False)
    assert catalog.objects[sha]["size"] == 4
    assert sm.get(sha) == b"dado"
    assert not (tmp_path / "catalog.sqlite").exists()


def test_sqlite_connections_are_closed(tmp_path, monkeypatch):
    connect = sqlite3.connect
    opened = []

    def track(*args, **kwargs):
        conn = connect(*args, **kwargs)
        opened.append(conn)
        return conn

    monkeypatch.setattr(sqlite3, "connect", track)
    sm = _make_manager(tmp_path)
    sm.put(b"dado", group="g", reproducible=True)
    sm.status()
    assert opened
    for conn in opened:
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            conn.execute("SELECT 1")


@pytest.mark.parametrize("missing_remote", ["", "  "])
def test_pack_without_remote_leaves_hot_object_available_for_retry(tmp_path, missing_remote):
    sm = _make_manager(tmp_path)
    configured = sm.config
    sm.config = replace(configured, cold_remote=missing_remote)
    sha = sm.put(b"dado", group="g", reproducible=False)

    with pytest.raises(ValueError, match="ICS_COLD_REMOTE"):
        sm.pack("g")

    assert not list(sm.packs_dir.iterdir())
    assert sm.status()["packs"] == {"pending": 0, "uploaded": 0, "verified": 0}
    assert sm.get(sha) == b"dado"
    sm.config = configured
    pack = sm.pack("g")[0]
    assert sm.upload_pending()["verified"] == [pack["id"]]


def test_upload_uses_recorded_destination_and_counts_staging(tmp_path):
    sm = _make_manager(tmp_path, hot_budget_bytes=100)
    sm.put(b"dado", group="g", reproducible=True)
    pack = sm.pack("g")[0]
    assert sm.status()["staging_bytes"] >= pack["size"]
    assert sm.should_pause()
    sm.config = replace(sm.config, cold_remote=str(tmp_path / "outro-cold"))
    assert sm.upload_pending()["verified"] == [pack["id"]]
    assert Path(pack["remote_path"]).is_file()
    assert not Path(sm.config.cold_remote).exists()


@pytest.mark.parametrize("group", ["../fora", "cidade/../fora", "drive:fora", r"cidade\fora", "/fora"])
def test_rejects_unsafe_group(tmp_path, group):
    sm = _make_manager(tmp_path)
    with pytest.raises(ValueError):
        sm.put(b"evidencia", group=group, reproducible=False)
    with pytest.raises(ValueError):
        sm.pack(group)


def test_pack_creates_zip_manifest_and_sha256(tmp_path: Path) -> None:
    sm = _make_manager(tmp_path, pack_target_mb=1)
    group = "sao-carlos/restaurantes/2026-12/lote-1"
    h1 = sm.put(b"a" * 100, group=group, reproducible=True)
    h2 = sm.put(b"b" * 200, group=group, reproducible=False)

    packs = sm.pack(group)
    assert len(packs) == 1
    pack = packs[0]
    zip_path = Path(pack["local_path"])
    manifest_path = zip_path.with_name(f"{pack['id']}.manifest.json")
    sha_path = zip_path.with_name(f"{pack['id']}.sha256")

    assert zip_path.exists()
    assert manifest_path.exists()
    assert sha_path.exists()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["pack_sha256"] == pack["sha256"]
    assert set(manifest["objects"].keys()) == {h1, h2}
    assert manifest["objects"][h1]["size"] == 100
    assert manifest["objects"][h2]["size"] == 200

    with zipfile.ZipFile(zip_path, "r") as zf:
        assert zf.read(h1) == b"a" * 100
        assert zf.read(h2) == b"b" * 200

    # Chamar pack novamente no mesmo grupo não cria pacote duplicado.
    assert sm.pack(group) == []


def test_upload_pending_interrupted_and_resumed(tmp_path: Path) -> None:
    remote = LocalFolderRemote(fail_copy_once=True)
    sm = _make_manager(tmp_path, remote=remote)
    group = "sao-carlos/farmacias/2026-12/lote-1"
    sm.put(b"dados-1", group=group, reproducible=False)
    packs = sm.pack(group)
    pack_id = packs[0]["id"]

    # 1ª tentativa falha no meio do upload.
    r1 = sm.upload_pending()
    assert r1["verified"] == []
    assert r1["failed"] == [pack_id]
    assert "upload interrompido simulado" in r1["errors"][pack_id]
    assert sm.status()["packs"]["pending"] == 1
    assert sm.status()["packs"]["verified"] == 0

    # 2ª tentativa retoma de forma idempotente e verifica.
    r2 = sm.upload_pending()
    assert r2["verified"] == [pack_id]
    assert r2["failed"] == []
    assert sm.status()["packs"]["verified"] == 1
    assert not Path(packs[0]["local_path"]).exists()


def test_evict_only_after_verified(tmp_path: Path) -> None:
    remote = LocalFolderRemote(fail_verify_once=True)
    sm = _make_manager(tmp_path, remote=remote, hot_budget_bytes=50)
    group = "sao-carlos/padarias/2026-12/lote-1"

    h_unpacked = sm.put(b"u" * 60, group="outro/grupo", reproducible=False)
    h_packed = sm.put(b"p" * 80, group=group, reproducible=False)
    sm.pack(group)

    # Ainda pendente: evict não pode apagar nada.
    res0 = sm.evict()
    assert res0["evicted"] == []
    assert sm.object_path(h_packed).exists()
    assert sm.object_path(h_unpacked).exists()

    sm.upload_pending()
    assert sm.status()["packs"]["uploaded"] == 1
    assert sm.evict()["evicted"] == []
    assert sm.object_path(h_packed).exists()

    sm.upload_pending()
    assert sm.status()["packs"]["verified"] == 1
    assert sm.evict()["evicted"] == [h_packed]
    assert not sm.object_path(h_packed).exists()
    assert sm.object_path(h_unpacked).exists()


@pytest.mark.parametrize("damage", ["manifest", "entry", "cold"])
def test_evict_refuses_inconsistent_proof(tmp_path, damage):
    sm = _make_manager(tmp_path, hot_budget_bytes=0)
    sha = sm.put(b"original", group="g", reproducible=False)
    if damage == "entry":
        sm.object_path(sha).write_bytes(b"alterado")
    pack = sm.pack("g")[0]
    assert sm.upload_pending()["verified"] == [pack["id"]]
    if damage == "entry":
        sm.put(b"original", group="g", reproducible=False)
    elif damage == "manifest":
        manifest = sm.packs_dir / f"{pack['id']}.manifest.json"
        record = json.loads(manifest.read_text(encoding="utf-8"))
        record["objects"].pop(sha)
        manifest.write_text(json.dumps(record), encoding="utf-8")
    else:
        remote = Path(pack["remote_path"])
        remote.write_bytes(b"x" * remote.stat().st_size)
    assert sm.evict()["evicted"] == []
    assert sm.get(sha) == b"original"

def test_get_with_cold_download_and_lru_cache(tmp_path: Path, monkeypatch) -> None:
    moments = iter([10.0, 20.0, 30.0, 40.0])
    monkeypatch.setattr("ics.storage.time", SimpleNamespace(time=lambda: next(moments)))
    remote = LocalFolderRemote()
    # Primeiro criamos 3 pacotes pequenos em grupos distintos, subimos e despejamos do HOT.
    sm = _make_manager(
        tmp_path,
        remote=remote,
        hot_budget_bytes=0,
        cache_budget_bytes=10_000,  # ajustaremos abaixo após medir tamanho real dos zips
    )
    h1 = sm.put(b"1" * 400 + b"uniq1", group="g1", reproducible=True)
    h2 = sm.put(b"2" * 400 + b"uniq2", group="g2", reproducible=True)
    h3 = sm.put(b"3" * 400 + b"uniq3", group="g3", reproducible=True)

    p1 = sm.pack("g1")[0]
    p2 = sm.pack("g2")[0]
    p3 = sm.pack("g3")[0]
    sm.upload_pending()
    sm.evict()

    # Confirma que os 3 saíram do HOT.
    assert not sm.object_path(h1).exists()
    assert not sm.object_path(h2).exists()
    assert not sm.object_path(h3).exists()

    # Define orçamento de cache para caber exatamente 2 pacotes, mas não 3.
    two_packs_budget = p1["size"] + p2["size"]
    sm.config = StorageConfig(
        root=sm.config.root,
        cold_remote=sm.config.cold_remote,
        pack_target_mb=sm.config.pack_target_mb,
        hot_budget_bytes=0,
        cache_budget_bytes=two_packs_budget,
        min_free_disk_bytes=0,
    )

    # Baixa p1 e p2 para o cache.
    assert sm.get(h1) == b"1" * 400 + b"uniq1"
    assert sm.get(h2) == b"2" * 400 + b"uniq2"
    # Reabre o catálogo e reacessa p1 sem download: p2 vira o LRU.
    sm = StorageManager(sm.config, remote=remote)
    downloads_before = len(remote.copy_from_calls)
    assert sm.get(h1) == b"1" * 400 + b"uniq1"
    assert len(remote.copy_from_calls) == downloads_before

    # Baixa p3 → deve despejar p2 (LRU) e manter p1 e p3 no cache.
    assert sm.get(h3) == b"3" * 400 + b"uniq3"
    assert (sm.cache_dir / f"{p1['id']}.zip").exists()
    assert (sm.cache_dir / f"{p3['id']}.zip").exists()
    assert not (sm.cache_dir / f"{p2['id']}.zip").exists()


def test_invalid_cache_is_replaced_and_bad_cold_is_rejected(tmp_path):
    sm = _make_manager(tmp_path, hot_budget_bytes=0)
    sha = sm.put(b"original", group="g", reproducible=False)
    pack = sm.pack("g")[0]
    sm.upload_pending()
    assert sm.evict()["evicted"] == [sha]
    assert sm.get(sha) == b"original"
    cached = sm.cache_dir / f"{pack['id']}.zip"
    sm.config = replace(sm.config, cache_budget_bytes=0)
    assert sm.status()["cache_bytes"] == cached.stat().st_size
    assert sm.should_pause()
    assert sm.get(sha) == b"original"
    assert not cached.exists()
    sm.config = replace(sm.config, cache_budget_bytes=1024 * 1024)
    assert sm.get(sha) == b"original"

    def corrupt_cache():
        with zipfile.ZipFile(cached, mode="w") as archive:
            archive.writestr(sha, b"alterado")

    corrupt_cache()
    assert sm.get(sha) == b"original"
    corrupt_cache()
    Path(pack["remote_path"]).write_bytes(cached.read_bytes())
    with pytest.raises(ValueError, match="Integridade"):
        sm.get(sha)
    assert not cached.exists()


def test_status_and_should_pause(tmp_path: Path) -> None:
    sm = _make_manager(tmp_path, hot_budget_bytes=100, min_free_disk_bytes=0)
    sm.put(b"x" * 60, group="g", reproducible=False)
    st = sm.status()
    assert st["hot_bytes"] == 60
    assert st["irreproducible_without_redundancy_count"] == 1
    assert st["irreproducible_without_redundancy_bytes"] == 60
    assert st["should_pause"] is False
    assert sm.should_pause() is False

    # Estoura orçamento HOT.
    sm.put(b"y" * 60, group="g", reproducible=True)
    assert sm.should_pause() is True

    # Testa limiar de disco livre impossível.
    sm_disk = _make_manager(tmp_path / "disk", hot_budget_bytes=10_000, min_free_disk_bytes=10**18)
    assert sm_disk.should_pause() is True


def test_config_from_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ICS_STORAGE_ROOT", str(tmp_path / "env_root"))
    monkeypatch.setenv("ICS_COLD_REMOTE", "drive_crypt:ics")
    monkeypatch.setenv("PACK_TARGET_MB", "128")
    monkeypatch.setenv("HOT_BUDGET_BYTES", "5000")
    monkeypatch.setenv("CACHE_BUDGET_BYTES", "8000")
    monkeypatch.setenv("MIN_FREE_DISK_BYTES", "9000")

    cfg = StorageConfig.from_env()
    assert cfg.root == tmp_path / "env_root"
    assert cfg.cold_remote == "drive_crypt:ics"
    assert cfg.pack_target_mb == 128
    assert cfg.hot_budget_bytes == 5000
    assert cfg.cache_budget_bytes == 8000
    assert cfg.min_free_disk_bytes == 9000
