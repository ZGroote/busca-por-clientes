import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path


def main(root: Path) -> None:
    state = root / "state"
    target = root / "backups" / "state" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    state.mkdir(parents=True, exist_ok=True)
    databases = sorted(p for p in state.rglob("*") if not p.is_symlink() and p.is_file() and p.suffix.lower() in {".db", ".sqlite", ".sqlite3"})
    if not databases:
        print(f"Nenhum banco SQLite em {state}; nada para copiar.")
        return

    target.mkdir(parents=True, exist_ok=False)
    manifest = {"created_at": datetime.now(timezone.utc).isoformat(), "files": []}
    try:
        for source in databases:
            relative = source.relative_to(state)
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            temporary = destination.with_name(destination.name + ".tmp")
            try:
                src = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True)
                dst = sqlite3.connect(temporary)
                try:
                    src.backup(dst)
                finally:
                    dst.close()
                    src.close()
                checksum = hashlib.sha256()
                with temporary.open("rb") as backup_file:
                    for block in iter(lambda: backup_file.read(1024 * 1024), b""):
                        checksum.update(block)
                digest = checksum.hexdigest()
                temporary.replace(destination)
            finally:
                temporary.unlink(missing_ok=True)
            manifest["files"].append({"path": relative.as_posix(), "sha256": digest, "bytes": destination.stat().st_size})

        (target / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        checksum = hashlib.sha256()
        with (target / "manifest.json").open("rb") as manifest_file:
            for block in iter(lambda: manifest_file.read(1024 * 1024), b""):
                checksum.update(block)
        (target / "manifest.json.sha256").write_text(checksum.hexdigest() + "  manifest.json\n", encoding="ascii")
        print(f"SQLite backup OK: {len(manifest['files'])} banco(s) em {target}")
    except Exception:
        for path in sorted(target.rglob("*"), reverse=True):
            if path.is_file():
                path.unlink()
            elif path.is_dir():
                path.rmdir()
        target.rmdir()
        raise


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:\ics"))
