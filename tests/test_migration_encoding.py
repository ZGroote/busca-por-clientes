"""Verifica a proteção contra mojibake no executor PowerShell de migrações."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def _normalized_sha256(path: Path) -> str:
    body = path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def test_migration_guard_rejects_mojibake_and_allows_exact_legacy_hash() -> None:
    if os.name != "nt":
        pytest.skip("Assert-NoMojibake é uma função do executor PowerShell")
    powershell = shutil.which("powershell.exe")
    if not powershell:
        pytest.skip("Windows PowerShell não encontrado")

    legacy = ROOT / "db" / "migrations" / "0200_storage_queue_telemetry.sql"
    env = os.environ.copy()
    env["ICS_MIGRATION_SCRIPT"] = str(ROOT / "scripts" / "infra" / "migrate.ps1")
    env["ICS_LEGACY_MIGRATION"] = str(legacy)
    env["ICS_LEGACY_SHA256"] = _normalized_sha256(legacy)
    command = r"""
$ErrorActionPreference = 'Stop'
$tokens = $null
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    $env:ICS_MIGRATION_SCRIPT, [ref]$tokens, [ref]$errors
)
if ($errors.Count) { throw 'Erro de sintaxe em migrate.ps1' }
$function = $ast.Find({
    param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
        $node.Name -eq 'Assert-NoMojibake'
}, $true)
if (!$function) { throw 'Assert-NoMojibake ausente' }
Invoke-Expression $function.Extent.Text

function Assert-Rejected([string]$Body, [string]$Name, [string]$Sha256) {
    $rejected = $false
    try { Assert-NoMojibake $Body $Name $Sha256 }
    catch {
        if ($_.Exception.Message -match 'mojibake') { $rejected = $true }
        else { throw }
    }
    if (!$rejected) { throw "Mojibake aceito em $Name" }
}

$badA = ([char]0x00C3).ToString() + ([char]0x00A1).ToString()
$badB = ([char]0x00C2).ToString() + ([char]0x00B0).ToString()
$badC = ([char]0x00E2).ToString() + ([char]0x20AC).ToString() + ([char]0x2122).ToString()
Assert-Rejected $badA '0202_bad_a.sql' ('a' * 64)
Assert-Rejected $badB '0202_bad_b.sql' ('b' * 64)
Assert-Rejected $badC '0202_bad_c.sql' ('d' * 64)
Assert-NoMojibake (([char]0x00C3).ToString() + 'o') '0202_valid.sql' ('c' * 64)

$legacy = [IO.File]::ReadAllText($env:ICS_LEGACY_MIGRATION, [Text.Encoding]::UTF8)
Assert-NoMojibake $legacy '0200_storage_queue_telemetry.sql' $env:ICS_LEGACY_SHA256
Assert-Rejected $legacy '0200_storage_queue_telemetry.sql' ('0' * 64)
Write-Output 'MIGRATION_ENCODING_GUARD_OK'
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
    assert "MIGRATION_ENCODING_GUARD_OK" in result.stdout
