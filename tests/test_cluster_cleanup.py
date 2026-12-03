"""Verifica teardown de PostgreSQL em um processo pytest separado."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path

import pytest

from test_schema_temporal import CLUSTER_PREFIX, ROOT, _pid_alive


@contextmanager
def _probe_directory():
    temp_root = Path(tempfile.gettempdir()).resolve()
    if os.name == "nt" and temp_root.is_relative_to(Path(r"C:\ics").resolve()):
        pytest.fail(f"Raiz temporária de testes proibida: {temp_root}")
    root = temp_root / f"ics-cluster-cleanup-check-{uuid.uuid4().hex}"
    root.mkdir()
    try:
        yield root
    finally:
        if root.resolve().parent == temp_root and not root.is_symlink() and not root.is_junction():
            for pid_file in root.glob(f"{CLUSTER_PREFIX}*/data/postmaster.pid"):
                try:
                    pid = int(pid_file.read_text().splitlines()[0])
                except FileNotFoundError:
                    continue
                assert not _pid_alive(pid), f"Servidor de teste ainda ativo: {pid_file.parent}"
            shutil.rmtree(root)


@pytest.mark.parametrize("fails", [False, True], ids=["sucesso", "falha"])
def test_pytest_filho_para_servidor_e_remove_diretorio(fails):
    with _probe_directory() as root:
        with subprocess.Popen([sys.executable, "-B", "-c", "pass"]) as ended:
            ended.wait(timeout=10)
            stale = root / f"{CLUSTER_PREFIX}{ended.pid}-stale"
        stale.mkdir()
        active_owner = root / f"{CLUSTER_PREFIX}{os.getpid()}-active"
        active_owner.mkdir()
        receipt = root / "process.json"
        probe = root / "test_probe.py"
        probe.write_text(
            "import json\n"
            "from pathlib import Path\n"
            "from test_schema_temporal import cluster\n"
            "def test_probe(cluster):\n"
            "    _, connect = cluster\n"
            "    with connect('postgres', 'test_admin') as conn:\n"
            "        data = Path(conn.execute('SHOW data_directory').fetchone()['data_directory'])\n"
            "    pid = int((data / 'postmaster.pid').read_text().splitlines()[0])\n"
            f"    Path({str(receipt)!r}).write_text(json.dumps([str(data.parent), pid]), encoding='utf-8')\n"
            f"    assert not {fails!r}, 'falha proposital do teste filho'\n",
            encoding="utf-8",
        )
        env = dict(os.environ)
        env.pop("PYTEST_ADDOPTS", None)
        env.update(
            TMPDIR=str(root), TEMP=str(root), TMP=str(root),
            PYTHONPATH=os.pathsep.join(map(str, (ROOT / "tests", ROOT))),
            PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        )
        result = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider",
             "--basetemp", str(root / "pytest"), str(probe)],
            cwd=ROOT, env=env, capture_output=True, text=True, errors="replace", timeout=180,
        )
        if not receipt.exists() and "Binários PostgreSQL ausentes" in result.stdout:
            pytest.skip("Binários PostgreSQL ausentes no pytest filho")
        assert result.returncode == int(fails), result.stdout + result.stderr
        assert receipt.is_file(), result.stdout + result.stderr
        cluster_dir, pid = json.loads(receipt.read_text(encoding="utf-8"))
        assert not _pid_alive(pid)
        assert not Path(cluster_dir).exists()
        assert not stale.exists()
        assert set(root.glob(f"{CLUSTER_PREFIX}*")) == {active_owner}
