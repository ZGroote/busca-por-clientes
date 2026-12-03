param(
    [ValidateSet('dev','lab','ops')][string]$Env = 'dev',
    [string]$Root = 'C:\ics'
)

$ErrorActionPreference = 'Stop'
$secretsDir = if ($env:ICS_SECRETS_DIR) { $env:ICS_SECRETS_DIR } else { 'C:\ics\secrets' }
$psql = Join-Path $Root 'pgsql\bin\psql.exe'
$migrationsDir = Join-Path $PSScriptRoot '..\..\db\migrations'
$migrations = @(Get-ChildItem -LiteralPath $migrationsDir -File -Filter '*.sql' | Sort-Object Name)
if (!$migrations.Count) { throw "Nenhuma migração SQL encontrada em $migrationsDir." }

function Assert-NoMojibake([string]$Body, [string]$Name, [string]$Sha256) {
    # 0200 já está aplicada: só seu hash histórico exato pode manter o defeito.
    if ($Name -ceq '0200_storage_queue_telemetry.sql' -and
        $Sha256 -ceq '737ede22314b8e0b966f8eadf0c0dd5dd669275e0ba1a1d754cb9e9fab55ebd9') { return }
    if ($Body -match '(?:\u00C3[\u0080-\u00BF]|\u00C2[\u0080-\u00BF]|\u00E2\u20AC[\u2000-\u2122])') {
        throw "Sequência de mojibake em ${Name}."
    }
}

# Migrações versionadas são transacionais e usam SQL puro. Uma operação não
# transacional futura exige um procedimento de infra separado, revisado pelo
# gerente e executado explicitamente, com verificação e registro próprios.
function Assert-TransactionalSql([string]$Body, [string]$Name) {
    # Ignore comentários (inclusive aninhados) e literais conforme a sintaxe do PostgreSQL.
    $tokens = @'
(?xn)
    (?<comment> -- [^\n]* | /\* (?: (?<depth>/\*) | (?<-depth>\*/) | [^*/]+ | /(?!\*) | \*(?!/) )* (?(depth)(?!)) \*/ )
  | (?<![\w$]) [Ee] ' (?: \\[\s\S] | '' | [^'\\] )* '
  | ' (?: '' | [^'] )* '
  | " (?: "" | [^"] )* "
  | (?<![\w$]) (?<tag>\$(?:[^\W\d]\w*)?\$) [\s\S]*? \k<tag>
'@
    $withoutComments = [regex]::Replace($Body, $tokens, {
        param($token)
        if ($token.Groups['comment'].Success) { ' ' } else { $token.Value }
    })
    $absolutePath = '(?:\A|[\s''"$(,=])(?:[a-z]:[\\/]|\\{2,}(?=[^\s''"])|\\[^\s''"\\]+\\)|(?:[''"]|\$(?:\w+)?\$)/(?=[^\s*])'
    if ($withoutComments -match $absolutePath) { throw "Caminho absoluto local não permitido em ${Name}." }

    $statements = [regex]::Replace($Body, $tokens, {
        param($token)
        if ($token.Groups['comment'].Success) { ' ' } else { 'sql_literal' }
    })
    if ($statements -match '\\') { throw "Comando psql não permitido em ${Name}." }
    if ($statements -match '(?:\A|;)\s*(?:(?:CREATE|ALTER|DROP)\s+(?:ROLE|USER|DATABASE)\b|ALTER\s+SYSTEM\b|COPY\b[^;]*\b(?:FROM|TO)\s+PROGRAM\b)|\bOWNER\s+TO\b') {
        throw "Comando de infraestrutura não permitido em ${Name}. Use scripts/infra."
    }
    if ($statements -match '(?i)(?:\A|;)\s*(?:BEGIN|END|COMMIT|ABORT|ROLLBACK|VACUUM|START\s+TRANSACTION|PREPARE\s+TRANSACTION|CREATE\s+(?:UNIQUE\s+)?INDEX\s+CONCURRENTLY|DROP\s+INDEX\s+CONCURRENTLY)\b') {
        throw "Comando não transacional ou de controle de transação em ${Name}."
    }
}

# Normalize o texto uma vez e use a mesma representação no hash e no lote SQL.
$utf8 = [Text.UTF8Encoding]::new($false, $true)
$versions = @{}
$sql = [Collections.Generic.List[string]]::new()
$sql.Add(@'
SELECT pg_advisory_lock(486245, 1);
SET standard_conforming_strings = on;
CREATE TABLE IF NOT EXISTS public.schema_migrations (
    version text PRIMARY KEY,
    name text NOT NULL,
    sha256 text NOT NULL,
    applied_at timestamptz NOT NULL DEFAULT now()
);
'@)

$pending = [Collections.Generic.List[string]]::new()
$checks = [Collections.Generic.List[string]]::new()
$guard = '$migration_guard$'
foreach ($file in $migrations) {
    if ($file.Name -cnotmatch '^(?<version>[0-9]{4})_[a-z0-9_]+\.sql$') {
        throw "Nome de migração inválido: $($file.Name)"
    }
    $version = $Matches.version
    if ($versions.ContainsKey($version)) { throw "Versão de migração duplicada: $version" }
    $versions[$version] = $true

    $body = $utf8.GetString([IO.File]::ReadAllBytes($file.FullName))
    if ($body.StartsWith([string][char]0xFEFF, [StringComparison]::Ordinal)) { $body = $body.Substring(1) }
    $body = $body.Replace("`r`n", "`n").Replace("`r", "`n")
    $name = $file.Name
    $hasher = [Security.Cryptography.SHA256]::Create()
    try { $hash = [BitConverter]::ToString($hasher.ComputeHash($utf8.GetBytes($body))).Replace('-', '').ToLowerInvariant() }
    finally { $hasher.Dispose() }
    Assert-NoMojibake $body $name $hash
    Assert-TransactionalSql $body $name

    $checks.Add(@"
DO $guard
BEGIN
    IF EXISTS (
        SELECT FROM public.schema_migrations
        WHERE version = '$version' AND (sha256 <> '$hash' OR name <> '$name')
    ) THEN
        RAISE EXCEPTION 'Migração % tem nome ou SHA-256 divergente', '$version';
    END IF;
END;
$guard;
"@)

    $pending.Add(@"
SELECT NOT EXISTS (
    SELECT FROM public.schema_migrations WHERE version = '$version'
) AS pending \gset
\if :pending
BEGIN;
$body
;
INSERT INTO public.schema_migrations (version, name, sha256)
VALUES ('$version', '$name', '$hash');
COMMIT;
\echo Aplicada $name
\else
\echo Ja aplicada $name
\endif
"@)
}
$expected = ($versions.Keys | ForEach-Object { "'$_'" }) -join ', '
$sql.Add(@"
DO $guard
DECLARE
    missing_versions text;
BEGIN
    SELECT string_agg(version, ', ' ORDER BY version) INTO missing_versions
    FROM public.schema_migrations
    WHERE version <> ALL (ARRAY[$expected]::text[]);
    IF missing_versions IS NOT NULL THEN
        RAISE EXCEPTION 'Arquivos ausentes para versões já aplicadas em %: %', current_database(), missing_versions;
    END IF;
END;
$guard;
"@)
$sql.AddRange($checks)
$sql.AddRange($pending)

$connections = foreach ($connectionEnv in @($Env)) {
    $path = Join-Path $secretsDir ".env.$connectionEnv"
    $settings = @{}
    foreach ($line in Get-Content -LiteralPath $path -Encoding UTF8) {
        if ($line -match '^\s*(PGHOST|PGPORT|PGDATABASE|PGUSER|PGPASSWORD)\s*=(.*)$') {
            $key, $value = $Matches[1], $Matches[2]
            if ($settings.ContainsKey($key)) { throw "Chave duplicada em .env.${connectionEnv}: $key" }
            $settings[$key] = $value
        }
    }
    $port = if ($connectionEnv -eq 'ops') { '5433' } else { '5434' }
    if ($settings.PGHOST -ne '127.0.0.1' -or $settings.PGPORT -ne $port -or
        $settings.PGDATABASE -cne "ics_$connectionEnv" -or $settings.PGUSER -cne "${connectionEnv}_owner" -or
        [string]::IsNullOrEmpty($settings.PGPASSWORD)) {
        throw "Conexão local ou credenciais de ${connectionEnv}_owner inválidas em .env.$connectionEnv"
    }
    $settings
}

$batch = [IO.Path]::GetTempFileName()
try {
    $batchText = (($sql -join "`n") + "`n").Replace("`r`n", "`n").Replace("`r", "`n")
    [IO.File]::WriteAllText($batch, $batchText, $utf8)
    foreach ($connection in $connections) {
        $startInfo = [Diagnostics.ProcessStartInfo]::new($psql)
        $startInfo.UseShellExecute = $false
        # Host, porta, banco e role já foram validados; só o caminho pode ter espaços.
        $startInfo.Arguments = '-X -w -v ON_ERROR_STOP=1 -h {0} -p {1} -U {2} -d {3} -f "{4}"' -f
            $connection.PGHOST, $connection.PGPORT, $connection.PGUSER, $connection.PGDATABASE, $batch
        $startInfo.EnvironmentVariables['PGPASSWORD'] = $connection.PGPASSWORD
        $startInfo.EnvironmentVariables['PGCLIENTENCODING'] = 'UTF8'
        Write-Output "Migrando $($connection.PGDATABASE) como $($connection.PGUSER)"
        $process = [Diagnostics.Process]::Start($startInfo)
        try {
            $process.WaitForExit()
            if ($process.ExitCode -ne 0) {
                throw "Migração falhou em $($connection.PGDATABASE) (psql $($process.ExitCode))."
            }
        }
        finally { $process.Dispose() }
    }
}
finally {
    [IO.File]::Delete($batch)
}
