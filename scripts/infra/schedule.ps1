param([string]$Root='C:\ics',[string]$SecretsDir='')
$ErrorActionPreference='Stop'; $backup=Join-Path $PSScriptRoot 'backup.ps1'; $restore=Join-Path $PSScriptRoot 'restore-test.ps1'; $startup=Join-Path $PSScriptRoot 'startup-check.ps1'; $remote=Join-Path $PSScriptRoot 'remote-backup.ps1'
if(!$SecretsDir){$SecretsDir=if($env:ICS_SECRETS_DIR){$env:ICS_SECRETS_DIR}else{Join-Path $Root 'secrets'}}
$powershell=Join-Path $PSHOME 'powershell.exe'
$backupCmd=Join-Path $Root 'run-backup.cmd'; $restoreCmd=Join-Path $Root 'run-restore-test.cmd'; $startupCmd=Join-Path $Root 'run-startup-check.cmd'; $remoteCmd=Join-Path $Root 'run-remote-backup.cmd'; $remoteRestoreCmd=Join-Path $Root 'run-remote-restore-test.cmd'
Set-Content -Path $backupCmd -Encoding ascii -Value @('@echo off',('set "ICS_SECRETS_DIR={0}"' -f $SecretsDir),('"{0}" -NoProfile -ExecutionPolicy Bypass -File "{1}"' -f $powershell,$backup))
Set-Content -Path $restoreCmd -Encoding ascii -Value @('@echo off',('set "ICS_SECRETS_DIR={0}"' -f $SecretsDir),('"{0}" -NoProfile -ExecutionPolicy Bypass -File "{1}"' -f $powershell,$restore))
Set-Content -Path $startupCmd -Encoding ascii -Value @('@echo off',('set "ICS_SECRETS_DIR={0}"' -f $SecretsDir),('"{0}" -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "{1}" -Root "{2}"' -f $powershell,$startup,$Root))
Set-Content -Path $remoteCmd -Encoding ascii -Value @('@echo off',('set "ICS_SECRETS_DIR={0}"' -f $SecretsDir),('"{0}" -NoProfile -ExecutionPolicy Bypass -File "{1}" -Root "{2}"' -f $powershell,$remote,$Root))
Set-Content -Path $remoteRestoreCmd -Encoding ascii -Value @('@echo off',('set "ICS_SECRETS_DIR={0}"' -f $SecretsDir),('"{0}" -NoProfile -ExecutionPolicy Bypass -File "{1}" -Root "{2}" -Remote' -f $powershell,$restore,$Root))
& schtasks.exe /Create /F /SC DAILY /ST 03:00 /RL LIMITED /TN 'ICS PostgreSQL Backup' /TR $backupCmd
if($LASTEXITCODE){throw 'Não foi possível registrar backup diário'}
& schtasks.exe /Create /F /SC DAILY /ST 05:00 /RL LIMITED /TN 'ICS Remote Backup' /TR $remoteCmd
if($LASTEXITCODE){throw 'Remote backup task registration failed'}
& schtasks.exe /Create /F /SC MONTHLY /D 1 /ST 06:00 /RL LIMITED /TN 'ICS Remote Restore Test' /TR $remoteRestoreCmd
if($LASTEXITCODE){throw 'Remote restore-test task registration failed'}
$runAs="$env:USERDOMAIN\$env:USERNAME"
$action=New-ScheduledTaskAction -Execute $startupCmd
$trigger=New-ScheduledTaskTrigger -AtLogOn -User $runAs
$principal=New-ScheduledTaskPrincipal -UserId $runAs -LogonType Interactive -RunLevel Limited
$settings=New-ScheduledTaskSettingsSet -StartWhenAvailable
Register-ScheduledTask -TaskName 'ICS Startup Check' -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
& schtasks.exe /Create /F /SC WEEKLY /D SUN /ST 04:00 /RL LIMITED /TN 'ICS PostgreSQL Restore Test' /TR $restoreCmd
if($LASTEXITCODE){throw 'Não foi possível registrar restore-test semanal'}
