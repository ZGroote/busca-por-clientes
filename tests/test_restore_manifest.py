"""Compara restores com as contagens congeladas no manifesto do dump."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def test_restore_manifest_checks_the_dump_snapshot_counts() -> None:
    if os.name != "nt":
        pytest.skip("Assert-RestoreManifest é uma função PowerShell")
    powershell = shutil.which("powershell.exe")
    if not powershell:
        pytest.skip("Windows PowerShell não encontrado")

    env = os.environ.copy()
    env["ICS_RESTORE_SCRIPT"] = str(ROOT / "scripts" / "infra" / "restore-test.ps1")
    command = r"""
$ErrorActionPreference = 'Stop'
$tokens = $null
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($env:ICS_RESTORE_SCRIPT, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw 'Erro de sintaxe em restore-test.ps1' }
$function = $ast.Find({ param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Assert-RestoreManifest' }, $true)
if (!$function) { throw 'Assert-RestoreManifest ausente' }
Invoke-Expression $function.Extent.Text
$manifest = [pscustomobject]@{
    version=1
    database='ics_dev'
    dump='ics_dev-20261203-144330.dump'
    table_counts=[pscustomobject]@{'public.ingestion_run'=9;'public.observation'=1867203}
}
Assert-RestoreManifest $manifest 'ics_dev' $manifest.dump @{'public.ingestion_run'=9;'public.observation'=1867203}
$rejected = $false
try { Assert-RestoreManifest $manifest 'ics_dev' $manifest.dump @{'public.ingestion_run'=10;'public.observation'=1869757} }
catch { if ($_.Exception.Message -match 'Contagem divergente') { $rejected = $true } else { throw } }
if (!$rejected) { throw 'Contagem diferente do snapshot foi aceita' }
Write-Output 'RESTORE_MANIFEST_OK'
"""
    result = subprocess.run(
        [powershell, "-NoProfile", "-Command", command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        timeout=20,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "RESTORE_MANIFEST_OK" in result.stdout
