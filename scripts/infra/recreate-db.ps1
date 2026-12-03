[CmdletBinding(SupportsShouldProcess=$true, ConfirmImpact='High')]
param(
    [Parameter(Mandatory=$true)][ValidateSet('ops','lab','dev')][string]$Env,
    [string]$Root='C:\ics',
    [string]$SecretsDir=''
)

$ErrorActionPreference = 'Stop'
if (!$SecretsDir) { $SecretsDir = if ($env:ICS_SECRETS_DIR) { $env:ICS_SECRETS_DIR } else { Join-Path $Root 'secrets' } }
$spec = switch ($Env) {
    'ops' { @{ Db='ics_ops'; Port=5433; Role='ops_owner'; App='ops_app'; Folder='ops' } }
    'lab' { @{ Db='ics_lab'; Port=5434; Role='lab_owner'; App='lab_app'; Folder='lab' } }
    'dev' { @{ Db='ics_dev'; Port=5434; Role='dev_owner'; App='dev_app'; Folder='dev' } }
}
$bin = Join-Path $Root 'pgsql\bin'
$psql = Join-Path $bin 'psql.exe'
$dropDb = Join-Path $bin 'dropdb.exe'
if (!(Test-Path -LiteralPath $psql) -or !(Test-Path -LiteralPath $dropDb)) { throw "Binários PostgreSQL ausentes em $bin" }

$backupDir = Join-Path $Root "backups\$($spec.Folder)"
$backup = Get-ChildItem -LiteralPath $backupDir -File -Filter "$($spec.Db)-*.dump" |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (!$backup -or ((Get-Date) - $backup.LastWriteTime).TotalHours -gt 24) { throw "Backup prévio recente ausente para $($spec.Db)" }
$sidecar = Get-Content -LiteralPath "$($backup.FullName).sha256" -Raw
if ($sidecar -notmatch '^([0-9a-fA-F]{64})\s+(.+?)\s*$' -or $Matches[2] -cne $backup.Name) {
    throw "Sidecar SHA-256 inválido para $($backup.Name)"
}
if ((Get-FileHash -LiteralPath $backup.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Matches[1].ToLowerInvariant()) {
    throw "SHA-256 divergente no backup $($backup.Name)"
}

$admin = @{}
Get-Content -LiteralPath (Join-Path $SecretsDir '.env.admin') | ForEach-Object {
    if ($_ -match '^([^#=]+)=(.*)$') { $admin[$Matches[1]] = $Matches[2] }
}
if ([string]::IsNullOrEmpty($admin.PGPASSWORD)) { throw 'PGPASSWORD ausente em .env.admin' }

function Read-Credential([string]$Path, [string]$ExpectedUser) {
    if (!(Test-Path -LiteralPath $Path)) { throw "Arquivo de credencial ausente: $Path" }
    $values = @{}
    Get-Content -LiteralPath $Path | ForEach-Object {
        if ($_ -match '^([^#=]+)=(.*)$') { $values[$Matches[1]] = $Matches[2] }
    }
    if ($values.PGUSER -cne $ExpectedUser -or [string]::IsNullOrEmpty($values.PGPASSWORD)) {
        throw "Credencial inválida para $ExpectedUser"
    }
    return $values.PGPASSWORD
}

function Assert-NoApplicationRows([object[]]$TableCounts, [string]$Database) {
    $nonempty = @($TableCounts | Where-Object { $_.Table -ne 'public.schema_migrations' -and [long]$_.Rows -gt 0 })
    if ($nonempty.Count -gt 0) {
        $names = ($nonempty | ForEach-Object { $_.Table }) -join ', '
        throw "$Database contém linhas em tabelas de aplicação ($names); banco preservado"
    }
}

$previousPassword = $env:PGPASSWORD
$previousClientEncoding = $env:PGCLIENTENCODING
$env:PGPASSWORD = $admin.PGPASSWORD
try {
    $inspect = @"
SELECT 'encoding=' || current_setting('server_encoding');
SELECT 'migration_rows=' || CASE WHEN to_regclass('public.schema_migrations') IS NULL THEN 'absent' ELSE (SELECT count(*)::text FROM public.schema_migrations) END;
SELECT 'locale=' || datlocprovider::text || '|' || COALESCE(datlocale,'') || '|' || datcollate FROM pg_database WHERE datname=current_database();
SELECT 'application_relations=' || count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname NOT IN ('information_schema') AND n.nspname NOT LIKE 'pg_%'
   AND c.relkind IN ('r','p','v','m','S','c') AND c.relname <> 'schema_migrations'
   AND NOT EXISTS (SELECT FROM pg_depend d WHERE d.classid='pg_class'::regclass AND d.objid=c.oid AND d.deptype='e')
   AND NOT EXISTS (SELECT FROM pg_type t JOIN pg_depend d ON d.classid='pg_type'::regclass AND d.objid=t.oid AND d.deptype='e' WHERE t.typrelid=c.oid);
SELECT 'application_routines=' || count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname NOT IN ('information_schema') AND n.nspname NOT LIKE 'pg_%'
   AND NOT EXISTS (SELECT FROM pg_depend d WHERE d.classid='pg_proc'::regclass AND d.objid=p.oid AND d.deptype='e');
SELECT 'extension_owned_relations=' || count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
 WHERE n.nspname NOT IN ('information_schema') AND n.nspname NOT LIKE 'pg_%' AND c.relkind IN ('r','p','v','m','S')
   AND EXISTS (SELECT FROM pg_depend d WHERE d.classid='pg_class'::regclass AND d.objid=c.oid AND d.deptype='e');
SELECT 'extension_names=' || COALESCE(string_agg(extname,',' ORDER BY extname),'none') FROM pg_extension;
SELECT 'sessions=' || count(*) FROM pg_stat_activity WHERE datname=current_database() AND pid <> pg_backend_pid();
"@
    $inventory = @(& $psql -X -At -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d $spec.Db -c $inspect)
    if ($LASTEXITCODE) { throw "Falha no preflight de $($spec.Db)" }
    $inventory | ForEach-Object { Write-Output "$($spec.Db): $_" }
    $values = @{}
    foreach ($line in $inventory) {
        if ($line -match '^([^=]+)=(.*)$') { $values[$Matches[1]] = $Matches[2] }
    }
    if ($values.encoding -ne 'WIN1252') { throw "Encoding inesperado em $($spec.Db): $($values.encoding)" }
    $tableQuery = "SELECT format('%I.%I',n.nspname,c.relname) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname NOT IN ('information_schema') AND n.nspname NOT LIKE 'pg_%' AND c.relkind IN ('r','p') AND NOT EXISTS (SELECT FROM pg_depend d WHERE d.classid='pg_class'::regclass AND d.objid=c.oid AND d.deptype='e') ORDER BY 1"
    $applicationTables = @(& $psql -X -At -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d $spec.Db -c $tableQuery)
    if ($LASTEXITCODE) { throw "Falha ao enumerar tabelas em $($spec.Db)" }
    $tableCounts = @()
    foreach ($tableName in $applicationTables) {
        $rows = & $psql -X -At -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d $spec.Db -c "SELECT count(*) FROM $tableName"
        if ($LASTEXITCODE) { throw "Falha ao contar linhas em $tableName" }
        Write-Output "$($spec.Db): application_rows $tableName=$rows"
        $tableCounts += [pscustomobject]@{ Table=$tableName; Rows=[long]$rows }
    }
    Assert-NoApplicationRows $tableCounts $spec.Db
    if ($values.sessions -ne '0') { throw "$($spec.Db) tem conexões ativas; banco preservado" }

    $activity = & $psql -X -At -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d postgres `
        -c "SELECT count(*) FROM pg_stat_activity WHERE datname='$($spec.Db)'"
    if ($LASTEXITCODE -or $activity -ne '0') { throw "$($spec.Db) ainda tem conexões; banco preservado" }

    if ($PSCmdlet.ShouldProcess($spec.Db, 'DROP DATABASE e recriar UTF8 / ICU pt-BR')) {
        & $dropDb -h 127.0.0.1 -p $spec.Port -U ics_admin $spec.Db
        if ($LASTEXITCODE) { throw "DROP DATABASE falhou para $($spec.Db)" }
        $create = "CREATE DATABASE $($spec.Db) OWNER $($spec.Role) ENCODING 'UTF8' LOCALE_PROVIDER icu ICU_LOCALE 'pt-BR' LOCALE 'C' TEMPLATE template0"
        & $psql -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d postgres -c $create
        if ($LASTEXITCODE) { throw "CREATE DATABASE UTF8/ICU falhou para $($spec.Db)" }
        $crossRole = "ics_$Env"
        $acl = "REVOKE CONNECT ON DATABASE $($spec.Db) FROM PUBLIC, $crossRole; GRANT CONNECT ON DATABASE $($spec.Db) TO $($spec.Role), $($spec.App)"
        & $psql -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d postgres -c $acl
        if ($LASTEXITCODE) { throw "ACL do banco falhou para $($spec.Db)" }
        $schema = "ALTER SCHEMA public OWNER TO $($spec.Role); REVOKE CREATE ON SCHEMA public FROM PUBLIC; GRANT USAGE ON SCHEMA public TO $($spec.App); CREATE EXTENSION postgis; CREATE EXTENSION pgcrypto; CREATE EXTENSION unaccent; CREATE EXTENSION pg_trgm; GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO $($spec.App); GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO $($spec.App); ALTER DEFAULT PRIVILEGES FOR ROLE $($spec.Role) IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO $($spec.App); ALTER DEFAULT PRIVILEGES FOR ROLE $($spec.Role) IN SCHEMA public GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO $($spec.App)"
        & $psql -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d $spec.Db -c $schema
        if ($LASTEXITCODE) { throw "Schema, grants ou extensões falharam para $($spec.Db)" }

        $env:PGCLIENTENCODING = 'UTF8'
        $probe = "CREATE TEMP TABLE utf8_probe (v text); INSERT INTO utf8_probe SELECT convert_from(decode('61c3a7c3a36f20c3b120c3bc20e697a5e69cac20f09f9982','hex'),'UTF8'); SELECT current_setting('server_encoding') || '|' || CASE WHEN convert_to((SELECT v FROM utf8_probe),'UTF8') = decode('61c3a7c3a36f20c3b120c3bc20e697a5e69cac20f09f9982','hex') THEN 'roundtrip-ok' ELSE 'roundtrip-failed' END"
        $ownerPassword = Read-Credential (Join-Path $SecretsDir ".env.$Env") $spec.Role
        $env:PGPASSWORD = $ownerPassword
        $result = @(& $psql -X -At -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U $spec.Role -d $spec.Db -c $probe)
        if ($LASTEXITCODE -or $result[-1] -ne 'UTF8|roundtrip-ok') { throw "Verificação UTF-8 falhou para $($spec.Db): $($result -join ' ')" }
        $appPassword = Read-Credential (Join-Path $SecretsDir ".env.$Env.app") $spec.App
        $env:PGPASSWORD = $appPassword
        $appResult = & $psql -X -At -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U $spec.App -d $spec.Db -c "SELECT current_user || '|' || has_schema_privilege(current_user,'public','USAGE')"
        if ($LASTEXITCODE -or $appResult -ne "$($spec.App)|true") { throw "Login/grant da role app falhou em $($spec.Db): $appResult" }
        $env:PGPASSWORD = $admin.PGPASSWORD
        $settings = & $psql -X -At -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $spec.Port -U ics_admin -d $spec.Db `
            -c "SELECT current_setting('server_encoding') || '|' || datlocprovider::text || '|' || datlocale || '|' || datcollate FROM pg_database WHERE datname=current_database()"
        if ($LASTEXITCODE -or $settings -ne 'UTF8|i|pt-BR|C') { throw "Locale divergente em $($spec.Db): $settings" }
        Write-Output "$($spec.Db): recriado; $settings; extensões PostGIS/pgcrypto/unaccent/pg_trgm instaladas; grants owner/app OK"
    }
}
finally {
    [Environment]::SetEnvironmentVariable('PGPASSWORD', $previousPassword, 'Process')
    [Environment]::SetEnvironmentVariable('PGCLIENTENCODING', $previousClientEncoding, 'Process')
}
