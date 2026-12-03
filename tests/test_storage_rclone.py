"""Integração do backend de produção com rclone crypt sobre disco local."""

import os
import secrets
import subprocess
from pathlib import Path

import pytest

from ics.storage import RcloneBackend, StorageConfig, StorageManager


RCLONE = Path(os.environ.get("RCLONE_BIN") or r"C:\ics\bin\rclone.exe").resolve()
pytestmark = pytest.mark.skipif(
    not RCLONE.is_file(),
    reason=f"rclone ausente em {RCLONE} (sobrescreva o caminho com RCLONE_BIN)",
)


def _rclone(*args: str) -> str:
    return subprocess.run(
        [str(RCLONE), *args], check=True, capture_output=True, text=True, timeout=30,
    ).stdout.strip()


@pytest.fixture
def crypt_storage(tmp_path, monkeypatch):
    for name in tuple(os.environ):
        if name.startswith("RCLONE_"):
            monkeypatch.delenv(name)
    config = tmp_path / "rclone.conf"
    config.touch()
    ciphertext = tmp_path / "ciphertext"
    ciphertext.mkdir()
    monkeypatch.setenv("RCLONE_CONFIG", str(config))
    monkeypatch.setenv("RCLONE_CONFIG_F105CRYPT_TYPE", "crypt")
    monkeypatch.setenv("RCLONE_CONFIG_F105CRYPT_REMOTE", str(ciphertext))
    monkeypatch.setenv("RCLONE_CONFIG_F105CRYPT_PASSWORD", _rclone("obscure", "--", secrets.token_urlsafe(32)))
    # Nomes legíveis permitem localizar o ZIP cifrado sem depender do formato do ciphertext.
    monkeypatch.setenv("RCLONE_CONFIG_F105CRYPT_FILENAME_ENCRYPTION", "off")
    monkeypatch.setenv("RCLONE_CONFIG_F105CRYPT_DIRECTORY_NAME_ENCRYPTION", "false")
    backend = RcloneBackend(str(RCLONE))
    storage = StorageManager(
        StorageConfig(
            root=tmp_path / "storage",
            cold_remote="f105crypt:",
            hot_budget_bytes=0,
            min_free_disk_bytes=0,
        ),
        remote=backend,
    )
    return storage, backend, ciphertext


def _upload(storage, data: bytes):
    sha = storage.put(data, group="sao-carlos/clinicas/lote", reproducible=False)
    pack = storage.pack("sao-carlos/clinicas/lote")[0]
    staging = Path(pack["local_path"])
    zip_bytes = staging.read_bytes()
    result = storage.upload_pending()
    assert result["verified"] == [pack["id"]], result
    assert not staging.exists()
    return sha, pack, zip_bytes


def test_crypt_roundtrip(crypt_storage, tmp_path):
    storage, _, _ = crypt_storage
    payload = b"evidencia de teste\x00\xff"
    sha, pack, zip_bytes = _upload(storage, payload)

    # O staging é removido pelo upload; o cryptcheck recebe a mesma cópia local do ZIP.
    reference = tmp_path / "reference"
    reference.mkdir()
    zip_path = reference / Path(pack["local_path"]).name
    zip_path.write_bytes(zip_bytes)
    remote_dir = pack["remote_path"].rsplit("/", 1)[0]
    _rclone("cryptcheck", "--one-way", str(reference), remote_dir)

    assert storage.evict()["evicted"] == [sha]
    assert not storage.object_path(sha).exists()
    assert storage.get(sha) == payload


@pytest.mark.parametrize("damage", ["deleted", "corrupted"])
def test_crypt_damage_after_verification_preserves_hot(crypt_storage, damage):
    storage, _, ciphertext = crypt_storage
    payload = b"preservar esta evidencia"
    sha, pack, _ = _upload(storage, payload)
    zip_name = Path(pack["local_path"]).name
    (encrypted,) = ciphertext.rglob(f"{zip_name}.*")
    if damage == "deleted":
        encrypted.unlink()
    else:
        with encrypted.open("r+b") as stream:
            stream.seek(-1, os.SEEK_END)
            last = stream.read(1)
            stream.seek(-1, os.SEEK_END)
            stream.write(bytes([last[0] ^ 1]))

    assert storage.evict()["evicted"] == []
    assert storage.object_path(sha).read_bytes() == payload


def test_verify_remote_rejects_same_size_different_content(crypt_storage, tmp_path):
    _, backend, _ = crypt_storage
    local = tmp_path / "same-name.bin"
    local.write_bytes(b"AAAA")
    remote_dir = "f105crypt:verify"
    backend.copy_to_remote(local, remote_dir)

    assert backend.verify_remote(local, remote_dir)
    local.write_bytes(b"BBBB")
    assert backend.verify_remote(local, remote_dir) is False
