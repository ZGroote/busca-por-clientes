param([string]$Root = 'C:\ics', [string]$SecretsDir = '')
$ErrorActionPreference = 'Stop'
if (!$SecretsDir) { $SecretsDir = if ($env:ICS_SECRETS_DIR) { $env:ICS_SECRETS_DIR } else { Join-Path $Root 'secrets' } }
New-Item -ItemType Directory -Force -Path $SecretsDir | Out-Null
$bin = Join-Path $Root 'pgsql\bin'
foreach ($p in @('data\ops','data\labdev','evidence\lab','evidence\dev','evidence\ops','backups\lab','backups\dev','backups\ops')) { New-Item -ItemType Directory -Force -Path (Join-Path $Root $p) | Out-Null }
if (!(Test-Path (Join-Path $bin 'initdb.exe'))) { throw "PostgreSQL não encontrado em $bin. Extraia o zip oficial primeiro." }
if (!(Test-Path (Join-Path $bin 'pg_ctl.exe'))) { throw 'pg_ctl.exe ausente.' }
if (!(Test-Path (Join-Path $Root 'pgsql\share\extension\postgis.control'))) { throw "PostGIS para PG17 não encontrado em $Root\pgsql. Extraia o bundle oficial." }

function New-Secret { $b = New-Object byte[] 32; $rng=[Security.Cryptography.RandomNumberGenerator]::Create(); try{$rng.GetBytes($b)}finally{$rng.Dispose()}; [Convert]::ToBase64String($b).TrimEnd('=').Replace('+','A').Replace('/','B') }
function Get-EnvValue([string]$Path,[string]$Key,[string]$Default) {
  if (Test-Path $Path) { $line = Get-Content $Path | Where-Object { $_ -match "^$Key=" } | Select-Object -First 1; if ($line) { return $line.Substring($Key.Length+1) } }
  return $Default
}
function Write-Env([string]$Path,[string]$Content) { Set-Content -Path $Path -Value $Content -Encoding ascii -NoNewline }
$adminEnv = Join-Path $SecretsDir '.env.admin'
$adminPass = Get-EnvValue $adminEnv 'PGPASSWORD' (New-Secret)
Write-Env $adminEnv "PGHOST=127.0.0.1`nPGUSER=ics_admin`nPGPASSWORD=$adminPass`n"
$pwfile = Join-Path $env:TEMP ('.ics-pg-' + [guid]::NewGuid().ToString('N'))
try {
  Set-Content -Path $pwfile -Value $adminPass -Encoding ascii
  foreach ($cluster in @(@{Name='ops';Port=5433},@{Name='labdev';Port=5434})) {
    $data = Join-Path $Root "data\$($cluster.Name)"
    if (!(Test-Path (Join-Path $data 'PG_VERSION'))) { & (Join-Path $bin 'initdb.exe') -D $data -U ics_admin --pwfile=$pwfile --auth-local=scram-sha-256 --auth-host=scram-sha-256; if ($LASTEXITCODE) { throw "initdb falhou: $($cluster.Name)" } }
    $conf = Join-Path $data 'postgresql.conf'
    $settings = @("listen_addresses = '127.0.0.1'", "port = $($cluster.Port)", "password_encryption = 'scram-sha-256'", "shared_buffers = '256MB'")
    foreach ($setting in $settings) { $key = ($setting -split '=')[0].Trim(); $lines = @(Get-Content $conf | Where-Object { $_ -notmatch "^\s*#?\s*$([regex]::Escape($key))\s*=" }); $lines += $setting; Set-Content -Path $conf -Value $lines -Encoding ascii }
    $hba = Join-Path $data 'pg_hba.conf'; $hbaLines = @(Get-Content $hba | Where-Object { $_ -notmatch '^host\s+all\s+all\s+127\.0\.0\.1/32' }); $hbaLines += 'host all all 127.0.0.1/32 scram-sha-256'; Set-Content -Path $hba -Value $hbaLines -Encoding ascii
  }
  & (Join-Path $PSScriptRoot 'start.ps1') -Root $Root
  $env:PGPASSWORD = $adminPass
  foreach ($spec in @(@{Db='ics_ops';Role='ics_ops';Port=5433;Env='.env.ops'},@{Db='ics_dev';Role='ics_dev';Port=5434;Env='.env.dev'},@{Db='ics_lab';Role='ics_lab';Port=5434;Env='.env.lab'})) {
    $envPath = Join-Path $SecretsDir $spec.Env; $pass = Get-EnvValue $envPath 'PGPASSWORD' (New-Secret); Write-Env $envPath "PGHOST=127.0.0.1`nPGPORT=$($spec.Port)`nPGDATABASE=$($spec.Db)`nPGUSER=$($spec.Role)`nPGPASSWORD=$pass`n"
    $sql = "DO `$`$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='$($spec.Role)') THEN CREATE ROLE $($spec.Role) LOGIN PASSWORD '$pass'; ELSE ALTER ROLE $($spec.Role) WITH LOGIN PASSWORD '$pass'; END IF; END `$`$;"
    $roleSql = Join-Path $env:TEMP ('.ics-role-' + [guid]::NewGuid().ToString('N') + '.sql'); Set-Content -Path $roleSql -Value $sql -Encoding ascii
    try { & (Join-Path $bin 'psql.exe') -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d postgres -f $roleSql } finally { Remove-Item $roleSql -Force -ErrorAction SilentlyContinue }
    if ($LASTEXITCODE) { throw "Falha ao criar role $($spec.Role)" }
    $exists = & (Join-Path $bin 'psql.exe') -X -At -h 127.0.0.1 -p $spec.Port -U ics_admin -d postgres -c "SELECT 1 FROM pg_database WHERE datname='$($spec.Db)'"
    if ($LASTEXITCODE) { throw "Falha ao verificar banco $($spec.Db)" }
    if (!$exists) { & (Join-Path $bin 'createdb.exe') -h 127.0.0.1 -p $spec.Port -U ics_admin -O ics_admin $spec.Db; if ($LASTEXITCODE) { throw "Falha ao criar banco $($spec.Db)" } }
    & (Join-Path $bin 'psql.exe') -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d postgres -c "REVOKE CONNECT ON DATABASE $($spec.Db) FROM PUBLIC" -c "GRANT CONNECT ON DATABASE $($spec.Db) TO $($spec.Role)"
    if ($LASTEXITCODE) { throw "Falha ao configurar banco $($spec.Db)" }
    & (Join-Path $bin 'psql.exe') -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d $spec.Db -c 'CREATE EXTENSION IF NOT EXISTS postgis'
    if ($LASTEXITCODE) { throw "Falha ao criar PostGIS em $($spec.Db)" }
  }
} finally { Remove-Item $pwfile -Force -ErrorAction SilentlyContinue; Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue }
