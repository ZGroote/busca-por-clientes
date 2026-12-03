param([string]$Root='C:\ics',[string]$SecretsDir='')
$ErrorActionPreference='Stop'; $backup=Join-Path $PSScriptRoot 'backup.ps1'; $restore=Join-Path $PSScriptRoot 'restore-test.ps1'
if(!$SecretsDir){$SecretsDir=if($env:ICS_SECRETS_DIR){$env:ICS_SECRETS_DIR}else{Join-Path $Root 'secrets'}}
$powershell=Join-Path $PSHOME 'powershell.exe'
$backupCmd=Join-Path $Root 'run-backup.cmd'; $restoreCmd=Join-Path $Root 'run-restore-test.cmd'
Set-Content -Path $backupCmd -Encoding ascii -Value @('@echo off',('set "ICS_SECRETS_DIR={0}"' -f $SecretsDir),('"{0}" -NoProfile -ExecutionPolicy Bypass -File "{1}"' -f $powershell,$backup))
Set-Content -Path $restoreCmd -Encoding ascii -Value @('@echo off',('set "ICS_SECRETS_DIR={0}"' -f $SecretsDir),('"{0}" -NoProfile -ExecutionPolicy Bypass -File "{1}"' -f $powershell,$restore))
& schtasks.exe /Create /F /SC DAILY /ST 03:00 /RL LIMITED /TN 'ICS PostgreSQL Backup' /TR $backupCmd
if($LASTEXITCODE){throw 'Não foi possível registrar backup diário'}
& schtasks.exe /Create /F /SC WEEKLY /D SUN /ST 04:00 /RL LIMITED /TN 'ICS PostgreSQL Restore Test' /TR $restoreCmd
if($LASTEXITCODE){throw 'Não foi possível registrar restore-test semanal'}
