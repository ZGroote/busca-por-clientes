param([string]$Root = 'C:\ics', [string]$SecretsDir = '')
$ErrorActionPreference = 'Stop'
if (!$SecretsDir) { $SecretsDir = if ($env:ICS_SECRETS_DIR) { $env:ICS_SECRETS_DIR } else { Join-Path $Root 'secrets' } }
New-Item -ItemType Directory -Force -Path $SecretsDir | Out-Null
$bin = Join-Path $Root 'pgsql\bin'
foreach ($p in @('data\ops','data\labdev','state','evidence\lab','evidence\dev','evidence\ops','backups\lab','backups\dev','backups\ops','backups\state')) { New-Item -ItemType Directory -Force -Path (Join-Path $Root $p) | Out-Null }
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
    if (!(Test-Path (Join-Path $data 'PG_VERSION'))) { & (Join-Path $bin 'initdb.exe') -D $data -U ics_admin -E UTF8 --locale-provider=icu --icu-locale=pt-BR --locale=C --pwfile=$pwfile --auth-local=scram-sha-256 --auth-host=scram-sha-256; if ($LASTEXITCODE) { throw "initdb falhou: $($cluster.Name)" } }
    $conf = Join-Path $data 'postgresql.conf'
    $settings = @("listen_addresses = '127.0.0.1'", "port = $($cluster.Port)", "password_encryption = 'scram-sha-256'", "shared_buffers = '256MB'")
    foreach ($setting in $settings) { $key = ($setting -split '=')[0].Trim(); $lines = @(Get-Content $conf | Where-Object { $_ -notmatch "^\s*#?\s*$([regex]::Escape($key))\s*=" }); $lines += $setting; Set-Content -Path $conf -Value $lines -Encoding ascii }
    $hba = Join-Path $data 'pg_hba.conf'; $hbaLines = @(Get-Content $hba | Where-Object { $_ -notmatch '^host\s+all\s+all\s+127\.0\.0\.1/32' }); $hbaLines += 'host all all 127.0.0.1/32 scram-sha-256'; Set-Content -Path $hba -Value $hbaLines -Encoding ascii
  }
  & (Join-Path $PSScriptRoot 'start.ps1') -Root $Root
  $env:PGPASSWORD = $adminPass
  foreach ($spec in @(@{Db='ics_ops';Name='ops';Port=5433},@{Db='ics_dev';Name='dev';Port=5434},@{Db='ics_lab';Name='lab';Port=5434})) {
    $owner = '{0}_owner' -f $spec.Name; $app = '{0}_app' -f $spec.Name
    $ownerEnv = Join-Path $SecretsDir ".env.$($spec.Name)"; $appEnv = Join-Path $SecretsDir ".env.$($spec.Name).app"
    $ownerPass = if ((Get-EnvValue $ownerEnv 'PGUSER' '') -ceq $owner) { Get-EnvValue $ownerEnv 'PGPASSWORD' (New-Secret) } else { New-Secret }
    $appPass = if ((Get-EnvValue $appEnv 'PGUSER' '') -ceq $app) { Get-EnvValue $appEnv 'PGPASSWORD' (New-Secret) } else { New-Secret }
    Write-Env $ownerEnv "PGHOST=127.0.0.1`nPGPORT=$($spec.Port)`nPGDATABASE=$($spec.Db)`nPGUSER=$owner`nPGPASSWORD=$ownerPass`n"
    Write-Env $appEnv "PGHOST=127.0.0.1`nPGPORT=$($spec.Port)`nPGDATABASE=$($spec.Db)`nPGUSER=$app`nPGPASSWORD=$appPass`n"
    $sql = "DO `$`$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='$owner') THEN CREATE ROLE $owner LOGIN PASSWORD '$ownerPass'; ELSE ALTER ROLE $owner WITH LOGIN PASSWORD '$ownerPass'; END IF; IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='$app') THEN CREATE ROLE $app LOGIN PASSWORD '$appPass'; ELSE ALTER ROLE $app WITH LOGIN PASSWORD '$appPass'; END IF; END `$`$;"
    $roleSql = Join-Path $env:TEMP ('.ics-role-' + [guid]::NewGuid().ToString('N') + '.sql'); Set-Content -Path $roleSql -Value $sql -Encoding ascii
    try { & (Join-Path $bin 'psql.exe') -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d postgres -f $roleSql } finally { Remove-Item $roleSql -Force -ErrorAction SilentlyContinue }
    if ($LASTEXITCODE) { throw "Falha ao criar role $($spec.Role)" }
    $exists = & (Join-Path $bin 'psql.exe') -X -At -h 127.0.0.1 -p $spec.Port -U ics_admin -d postgres -c "SELECT 1 FROM pg_database WHERE datname='$($spec.Db)'"
    if ($LASTEXITCODE) { throw "Falha ao verificar banco $($spec.Db)" }
    if (!$exists) {
      $createDb = "CREATE DATABASE $($spec.Db) OWNER $owner ENCODING 'UTF8' LOCALE_PROVIDER icu ICU_LOCALE 'pt-BR' LOCALE 'C' TEMPLATE template0"
      & (Join-Path $bin 'psql.exe') -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d postgres -c $createDb
      if ($LASTEXITCODE) { throw "Falha ao criar banco UTF8/ICU $($spec.Db)" }
    }
    & (Join-Path $bin 'psql.exe') -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d postgres -c "ALTER DATABASE $($spec.Db) OWNER TO $owner" -c "REVOKE CONNECT ON DATABASE $($spec.Db) FROM PUBLIC, ics_$($spec.Name)" -c "GRANT CONNECT ON DATABASE $($spec.Db) TO $owner, $app"
    if ($LASTEXITCODE) { throw "Falha ao configurar banco $($spec.Db)" }
    & (Join-Path $bin 'psql.exe') -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d $spec.Db -c "ALTER SCHEMA public OWNER TO $owner" -c 'REVOKE CREATE ON SCHEMA public FROM PUBLIC' -c "GRANT USAGE ON SCHEMA public TO $app" -c "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO $app" -c "GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO $app" -c "ALTER DEFAULT PRIVILEGES FOR ROLE $owner IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO $app" -c "ALTER DEFAULT PRIVILEGES FOR ROLE $owner IN SCHEMA public GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO $app" -c 'CREATE EXTENSION IF NOT EXISTS postgis' -c 'CREATE EXTENSION IF NOT EXISTS pgcrypto' -c 'CREATE EXTENSION IF NOT EXISTS unaccent' -c 'CREATE EXTENSION IF NOT EXISTS pg_trgm'
    if ($LASTEXITCODE) { throw "Falha ao configurar schema/extensões em $($spec.Db)" }
  }
} finally { Remove-Item $pwfile -Force -ErrorAction SilentlyContinue; Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue }
