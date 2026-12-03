"""Valida o preflight de dados antes de recriar um banco."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest


def test_recreate_guard_allows_migrations_but_rejects_application_rows() -> None:
    if os.name != "nt":
        pytest.skip("Assert-NoApplicationRows é uma função PowerShell")
    powershell = shutil.which("powershell.exe")
    if not powershell:
        pytest.skip("Windows PowerShell não encontrado")

    script = str(Path(__file__).resolve().parents[1] / "scripts" / "infra" / "recreate-db.ps1")
    command = r"""
$ErrorActionPreference = 'Stop'
$tokens = $null
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($env:ICS_RECREATE_SCRIPT, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw 'Erro de sintaxe em recreate-db.ps1' }
$function = $ast.Find({ param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Assert-NoApplicationRows' }, $true)
if (!$function) { throw 'Assert-NoApplicationRows ausente' }
Invoke-Expression $function.Extent.Text
Assert-NoApplicationRows @(
    [pscustomobject]@{Table='public.schema_migrations';Rows=5},
    [pscustomobject]@{Table='public.observation';Rows=0}
) 'ics_lab'
$rejected = $false
try { Assert-NoApplicationRows @([pscustomobject]@{Table='public.observation';Rows=1}) 'ics_lab' }
catch { if ($_.Exception.Message -match 'banco preservado') { $rejected = $true } else { throw } }
if (!$rejected) { throw 'Linhas de aplicação foram aceitas' }
Write-Output 'RECREATE_DB_GUARD_OK'
"""
    env = os.environ.copy()
    env["ICS_RECREATE_SCRIPT"] = script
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
    assert "RECREATE_DB_GUARD_OK" in result.stdout
