param([string]$Root='C:\ics',[string]$SecretsDir='')

if (!$SecretsDir) { $SecretsDir = if ($env:ICS_SECRETS_DIR) { $env:ICS_SECRETS_DIR } else { Join-Path $Root 'secrets' } }
$ErrorActionPreference = 'Stop'
$started = Get-Date
$bin = Join-Path $Root 'pgsql\bin'
$dump = Join-Path $bin 'pg_dump.exe'
$dumpAll = Join-Path $bin 'pg_dumpall.exe'
$admin = @{}
Get-Content (Join-Path $SecretsDir '.env.admin') | ForEach-Object { if ($_ -match '^([^#=]+)=(.*)$') { $admin[$Matches[1]] = $Matches[2] } }
if ([string]::IsNullOrEmpty($admin.PGPASSWORD)) { throw 'PGPASSWORD ausente em .env.admin' }

function Write-Checksum([string]$Path) {
    $hash = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -LiteralPath "$Path.sha256" -Encoding ascii -Value "$hash  $(Split-Path -Leaf $Path)"
}

function New-DatabaseSnapshot([string]$Database, [int]$Port, [string]$DumpPath) {
    $helper = Join-Path $PSScriptRoot 'backup_database.py'
    $projectRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
    $python = Join-Path $projectRoot '.venv\Scripts\python.exe'
    if (!(Test-Path -LiteralPath $python)) { throw "Python do projeto não encontrado: $python" }
    & $python $helper --pg-dump $dump --database $Database --port $Port --output $DumpPath
    if ($LASTEXITCODE) { throw "Backup com manifesto falhou para $Database" }
    Write-Checksum $DumpPath
    Write-Checksum "$DumpPath.manifest.json"
}

function Prune-Backups([string]$Path, [string]$Filter, [int]$Daily, [int]$Weekly) {
    $files = @(Get-ChildItem -LiteralPath $Path -File -Filter $Filter | Sort-Object LastWriteTime -Descending)
    $dailyDates = @($files | ForEach-Object { $_.LastWriteTime.Date } | Select-Object -Unique | Select-Object -First $Daily)
    $weeklyDates = @($files | Where-Object { $_.LastWriteTime.DayOfWeek -eq [DayOfWeek]::Sunday } | ForEach-Object { $_.LastWriteTime.Date } | Select-Object -Unique | Select-Object -First $Weekly)
    $keep = @($dailyDates + $weeklyDates | ForEach-Object { $_.ToString('yyyyMMdd') } | Select-Object -Unique)
    foreach ($file in $files) {
        if ($file.LastWriteTime.ToString('yyyyMMdd') -notin $keep) {
            Remove-Item -LiteralPath $file.FullName -Force
            Remove-Item -LiteralPath "$($file.FullName).sha256" -Force -ErrorAction SilentlyContinue
            Remove-Item -LiteralPath "$($file.FullName).manifest.json" -Force -ErrorAction SilentlyContinue
            Remove-Item -LiteralPath "$($file.FullName).manifest.json.sha256" -Force -ErrorAction SilentlyContinue
        }
    }
}

function Prune-StateSnapshots([string]$Path, [int]$Daily, [int]$Weekly) {
    if (!(Test-Path -LiteralPath $Path)) { return }
    $folders = @(Get-ChildItem -LiteralPath $Path -Directory | Sort-Object CreationTime -Descending)
    $dailyDates = @($folders | ForEach-Object { $_.CreationTime.Date } | Select-Object -Unique | Select-Object -First $Daily)
    $weeklyDates = @($folders | Where-Object { $_.CreationTime.DayOfWeek -eq [DayOfWeek]::Sunday } | ForEach-Object { $_.CreationTime.Date } | Select-Object -Unique | Select-Object -First $Weekly)
    $keep = @($dailyDates + $weeklyDates | ForEach-Object { $_.ToString('yyyyMMdd') } | Select-Object -Unique)
    foreach ($folder in $folders) {
        if ($folder.CreationTime.ToString('yyyyMMdd') -notin $keep) { Remove-Item -LiteralPath $folder.FullName -Recurse -Force }
    }
}

$retention = @{}
$retentionFile = Join-Path $SecretsDir '.env.backup'
if (Test-Path -LiteralPath $retentionFile) {
    Get-Content -LiteralPath $retentionFile | ForEach-Object { if ($_ -match '^([A-Z_]+)=(\d+)$') { $retention[$Matches[1]] = [int]$Matches[2] } }
}
$daily = if ($retention.LOCAL_DAILY) { $retention.LOCAL_DAILY } else { 3 }
$weekly = if ($retention.LOCAL_WEEKLY) { $retention.LOCAL_WEEKLY } else { 2 }
$env:PGPASSWORD = $admin.PGPASSWORD
try {
    $stateBackup = Join-Path $PSScriptRoot 'backup_state.py'
    & python $stateBackup $Root
    if ($LASTEXITCODE) { throw 'Backup consistente de SQLite falhou' }

    foreach ($cluster in @(@{Name='ops';Port=5433},@{Name='labdev';Port=5434})) {
        $globalDir = Join-Path $Root 'backups\globals'
        New-Item -ItemType Directory -Force -Path $globalDir | Out-Null
        $globalFile = Join-Path $globalDir ("globals-$($cluster.Name)-$(Get-Date -Format yyyyMMdd-HHmmss).sql")
        & $dumpAll --globals-only -h 127.0.0.1 -p $cluster.Port -U ics_admin -f $globalFile
        if ($LASTEXITCODE) { throw "pg_dumpall falhou para $($cluster.Name)" }
        Write-Checksum $globalFile
    }

    foreach ($s in @(@{db='ics_ops';port=5433;folder='ops'},@{db='ics_dev';port=5434;folder='dev'},@{db='ics_lab';port=5434;folder='lab'})) {
        $dest = Join-Path $Root "backups\$($s.folder)"
        New-Item -ItemType Directory -Force -Path $dest | Out-Null
        $file = Join-Path $dest ("$($s.db)-$(Get-Date -Format yyyyMMdd-HHmmss).dump")
        New-DatabaseSnapshot $s.db $s.port $file
    }

    $evidence = Join-Path $Root 'evidence'
    $evidenceBackup = Join-Path $Root 'backups\evidence'
    New-Item -ItemType Directory -Force -Path $evidenceBackup | Out-Null
    & robocopy.exe $evidence $evidenceBackup /E /COPY:DAT /R:2 /W:2 /XJ
    if ($LASTEXITCODE -ge 8) { throw "Espelho incremental de evidências falhou (robocopy $LASTEXITCODE)" }

    $manifestDir = Join-Path $Root 'backups\manifests'
    New-Item -ItemType Directory -Force -Path $manifestDir | Out-Null
    $manifest = Join-Path $manifestDir ((Get-Date -Format yyyyMMdd) + '.json')
    $entries = @(Get-ChildItem (Join-Path $Root 'backups') -File -Recurse | Where-Object { $_.LastWriteTime -ge $started } | ForEach-Object {
        [ordered]@{ path=$_.FullName.Substring((Join-Path $Root 'backups').Length + 1); bytes=$_.Length; sha256=(Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant() }
    })
    $json = ConvertTo-Json -InputObject ([ordered]@{ created_at=$started.ToUniversalTime().ToString('o'); files=$entries }) -Depth 5
    [IO.File]::WriteAllText($manifest, $json + "`n", [Text.UTF8Encoding]::new($false))
    Write-Checksum $manifest
    foreach ($folder in 'ops','dev','lab') { Prune-Backups (Join-Path $Root "backups\$folder") '*.dump' $daily $weekly }
    Prune-Backups (Join-Path $Root 'backups\globals') '*.sql' $daily $weekly
    Prune-Backups $manifestDir '*.json' $daily $weekly
    Prune-StateSnapshots (Join-Path $Root 'backups\state') $daily $weekly
    Set-Content -LiteralPath (Join-Path $Root 'backups\last-good.txt') -Encoding ascii -Value $started.ToUniversalTime().ToString('o')
    Write-Output "Backup local completo: $($entries.Count) arquivos no manifesto."
}
finally { Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue }
exit 0
