param([string]$Root='C:\ics',[string]$SecretsDir='')

$ErrorActionPreference = 'Stop'
if (!$SecretsDir) { $SecretsDir = if ($env:ICS_SECRETS_DIR) { $env:ICS_SECRETS_DIR } else { Join-Path $Root 'secrets' } }
$rclone = Join-Path $Root 'bin\rclone.exe'
$config = Join-Path $SecretsDir 'rclone.conf'
$statusPath = Join-Path $Root 'backups\remote-status.json'
$status = if (Test-Path -LiteralPath $statusPath) { Get-Content -LiteralPath $statusPath -Raw | ConvertFrom-Json } else { [pscustomobject]@{last_success=$null;last_failure=$null} }
$started = [DateTimeOffset]::UtcNow.ToString('o')

function Get-SnapshotDate([string]$Path) {
    if ($Path -match '^(?:ops|dev|lab)/ics_(?:ops|dev|lab)-(?<date>\d{8})-\d{6}\.dump(?:\.manifest\.json)?(?:\.sha256)?$' -or
        $Path -match '^globals/globals-(?:ops|labdev)-(?<date>\d{8})-\d{6}\.sql(?:\.sha256)?$' -or
        $Path -match '^manifests/(?<date>\d{8})\.json(?:\.sha256)?$' -or
        $Path -match '^state/(?<date>\d{8})-\d{6}-\d{6}/[A-Za-z0-9._/-]+$') {
        return [DateTime]::ParseExact($Matches.date, 'yyyyMMdd', [Globalization.CultureInfo]::InvariantCulture)
    }
    return $null
}

function Prune-RemoteBackups {
    $settings = @{}
    $retentionFile = Join-Path $SecretsDir '.env.backup'
    if (Test-Path -LiteralPath $retentionFile) {
        Get-Content -LiteralPath $retentionFile | ForEach-Object { if ($_ -match '^([A-Z_]+)=(\d+)$') { $settings[$Matches[1]] = [int]$Matches[2] } }
    }
    $daily = if ($settings.REMOTE_DAILY) { $settings.REMOTE_DAILY } else { 30 }
    $monthly = if ($settings.REMOTE_MONTHLY) { $settings.REMOTE_MONTHLY } else { 12 }
    $annual = if ($settings.REMOTE_ANNUAL) { $settings.REMOTE_ANNUAL } else { 1 }
    $listing = & $rclone --config $config lsjson crypt:backups -R --files-only
    if ($LASTEXITCODE) { throw 'Não foi possível listar os backups remotos para retenção' }
    $listingText = $listing -join "`n"
    $entries = ConvertFrom-Json -InputObject $listingText
    $dated = @(foreach ($entry in $entries) {
        $date = Get-SnapshotDate ([string]$entry.Path)
        if ($null -ne $date) { [pscustomobject]@{Path=[string]$entry.Path;Date=$date} }
    })
    $dailyDates = @($dated | ForEach-Object { $_.Date.ToString('yyyyMMdd') } | Sort-Object -Unique -Descending | Select-Object -First $daily)
    $monthlyDates = @($dated | Group-Object { $_.Date.ToString('yyyyMM') } | Sort-Object Name -Descending | Select-Object -First $monthly | ForEach-Object { ($_.Group | Sort-Object Date -Descending | Select-Object -First 1).Date.ToString('yyyyMMdd') })
    $monthlyMonths = @($dated | ForEach-Object { $_.Date.ToString('yyyyMM') } | Sort-Object -Unique -Descending | Select-Object -First $monthly)
    $annualDates = @($dated | Where-Object { $_.Date.ToString('yyyyMMdd') -notin $dailyDates -and $_.Date.ToString('yyyyMM') -notin $monthlyMonths } | Group-Object { $_.Date.ToString('yyyy') } | Sort-Object Name -Descending | Select-Object -First $annual | ForEach-Object { ($_.Group | Sort-Object Date -Descending | Select-Object -First 1).Date.ToString('yyyyMMdd') })
    $keep = @($dailyDates + $monthlyDates + $annualDates | Select-Object -Unique)
    Write-Output ("Remote retention files with dates={0}; retained dates={1}" -f $dated.Count, ($keep -join ','))
    foreach ($entry in $dated) {
        if ($entry.Date.ToString('yyyyMMdd') -notin $keep) {
            & $rclone --config $config deletefile "crypt:backups/$($entry.Path)"
            if ($LASTEXITCODE) { throw "Falha removendo backup expirado: $($entry.Path)" }
        }
    }
}

try {
    if (!(Test-Path -LiteralPath $rclone) -or !(Test-Path -LiteralPath $config)) { throw 'rclone ou configuração remota ausente' }
    $configText = [IO.File]::ReadAllText($config)
    $driveSection = [regex]::Match($configText, '(?ms)^\[drive\]\s*\r?\n(?<body>.*?)(?=^\[|\z)').Groups['body'].Value
    $tokenLine = [regex]::Match($driveSection, '(?m)^token\s*=\s*(?<json>\{.*\})\s*$')
    if (!$tokenLine.Success) { throw 'OAuth Drive pendente; o operador precisa executar config reconnect drive:' }
    $token = $tokenLine.Groups['json'].Value | ConvertFrom-Json
    if (!$token.access_token -or !$token.refresh_token) { throw 'OAuth Drive pendente; o operador precisa executar config reconnect drive:' }
    foreach ($copy in @(@{source=(Join-Path $Root 'backups');dest='crypt:backups'},@{source=(Join-Path $Root 'evidence');dest='crypt:evidence'})) {
        & $rclone --config $config copy $copy.source $copy.dest --checkers 2 --transfers 1 --timeout 30s --retries 3
        if ($LASTEXITCODE) { throw "rclone copy falhou para $($copy.dest)" }
        & $rclone --config $config cryptcheck $copy.source $copy.dest --one-way
        if ($LASTEXITCODE) { throw "rclone cryptcheck falhou para $($copy.dest)" }
    }
    Prune-RemoteBackups
    $status = [ordered]@{last_success=[DateTimeOffset]::UtcNow.ToString('o');last_failure=$null}
    $statusDir = Split-Path -Parent $statusPath
    New-Item -ItemType Directory -Force -Path $statusDir | Out-Null
    [IO.File]::WriteAllText($statusPath, (ConvertTo-Json $status -Compress) + "`n", [Text.UTF8Encoding]::new($false))
    Write-Output "Envio remoto verificado em $started"
}
catch {
    $status = [ordered]@{last_success=$status.last_success;last_failure=[ordered]@{at=$started;message=$_.Exception.Message}}
    $statusDir = Split-Path -Parent $statusPath
    New-Item -ItemType Directory -Force -Path $statusDir | Out-Null
    [IO.File]::WriteAllText($statusPath, (ConvertTo-Json $status -Compress) + "`n", [Text.UTF8Encoding]::new($false))
    Write-Error $_
    exit 1
}
