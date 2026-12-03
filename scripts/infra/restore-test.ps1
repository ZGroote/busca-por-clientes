param([string]$Root='C:\ics',[string]$SecretsDir='',[switch]$Remote)

if (!$SecretsDir) { $SecretsDir = if ($env:ICS_SECRETS_DIR) { $env:ICS_SECRETS_DIR } else { Join-Path $Root 'secrets' } }
$ErrorActionPreference = 'Stop'
$bin = Join-Path $Root 'pgsql\bin'
$admin = @{}
Get-Content (Join-Path $SecretsDir '.env.admin') | ForEach-Object { if ($_ -match '^([^#=]+)=(.*)$') { $admin[$Matches[1]] = $Matches[2] } }
if ([string]::IsNullOrEmpty($admin.PGPASSWORD)) { throw 'PGPASSWORD ausente em .env.admin' }
$env:PGPASSWORD = $admin.PGPASSWORD
$failed = $false
$backupRoot = Join-Path $Root 'backups'
$remoteStage = $null

function Get-TableNames([string]$Database, [int]$Port) {
    $sql = "SELECT format('%I.%I', table_schema, table_name) FROM information_schema.tables WHERE table_type='BASE TABLE' AND table_schema NOT IN ('pg_catalog','information_schema') ORDER BY table_schema, table_name"
    $names = @(& (Join-Path $bin 'psql.exe') -X -At -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $Port -U ics_admin -d $Database -c $sql)
    if ($LASTEXITCODE) { throw "Não foi possível listar tabelas de $Database" }
    return $names
}

function Assert-RestoreManifest([object]$Manifest, [string]$Database, [string]$DumpName, [hashtable]$RestoredCounts) {
    if ($Manifest.version -ne 1 -or $Manifest.database -cne $Database -or $Manifest.dump -cne $DumpName -or !$Manifest.table_counts) {
        throw "Manifesto inválido para $Database/$DumpName"
    }
    $expected = @($Manifest.table_counts.PSObject.Properties | ForEach-Object { $_.Name } | Sort-Object)
    $actual = @($RestoredCounts.Keys | Sort-Object)
    if (($expected -join "`n") -cne ($actual -join "`n")) { throw "Tabelas restauradas divergem do manifesto de $Database" }
    foreach ($name in $expected) {
        $entry = $Manifest.table_counts.PSObject.Properties | Where-Object { $_.Name -ceq $name } | Select-Object -First 1
        if ([long]$entry.Value -ne [long]$RestoredCounts[$name]) {
            throw "Contagem divergente em $name (manifesto=$($entry.Value), restore=$($RestoredCounts[$name]))"
        }
    }
}

function Assert-Checksum([string]$Path) {
    $sidecar = Get-Content -LiteralPath "$Path.sha256" -Raw
    if ($sidecar -notmatch '^([0-9a-fA-F]{64})\s+(.+?)\s*$' -or $Matches[2] -cne [IO.Path]::GetFileName($Path)) {
        throw "Checksum inválido: $Path"
    }
    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Matches[1].ToLowerInvariant()) {
        throw "SHA-256 divergente: $Path"
    }
}

function Invoke-Rclone([string]$Arguments) {
    $startInfo = [Diagnostics.ProcessStartInfo]::new($rclone)
    $startInfo.UseShellExecute = $false
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $startInfo.Arguments = $Arguments
    $process = [Diagnostics.Process]::Start($startInfo)
    try {
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        $process.WaitForExit()
        [pscustomobject]@{ ExitCode=$process.ExitCode; Output=$stdout.Result; Error=$stderr.Result }
    }
    finally { $process.Dispose() }
}

try {
    if ($Remote) {
        $rclone = Join-Path $Root 'bin\rclone.exe'
        $config = Join-Path $SecretsDir 'rclone.conf'
        if (!(Test-Path -LiteralPath $rclone) -or !(Test-Path -LiteralPath $config)) { throw 'rclone ou rclone.conf ausente' }
        $remoteStatusPath = Join-Path $Root 'backups\remote-status.json'
        if (!(Test-Path -LiteralPath $remoteStatusPath)) { throw 'Nenhum envio remoto verificado.' }
        $remoteStatus = Get-Content -LiteralPath $remoteStatusPath -Raw | ConvertFrom-Json
        if (!$remoteStatus.last_success -or $remoteStatus.last_failure) { throw 'O envio remoto mais recente nao esta verificado.' }
        $verifiedAt = [DateTimeOffset]::Parse($remoteStatus.last_success).ToUniversalTime()
        $remoteStage = Join-Path $Root ('restore\remote-test-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $remoteStage | Out-Null
        $backupRoot = $remoteStage
        foreach ($folder in 'ops','dev','lab') {
            $listArguments = '--config "{0}" --timeout 30s lsjson "crypt:backups/{1}" --files-only' -f $config,$folder
            $listing = Invoke-Rclone $listArguments
            if ($listing.ExitCode) { throw "Falha ao listar backups remotos de $folder (rclone $($listing.ExitCode)): $($listing.Error.Trim())" }
            $entries = @((ConvertFrom-Json -InputObject $listing.Output) | Where-Object {
                $_.Name -like '*.dump' -and $_.ModTime -and ([DateTimeOffset]::Parse([string]$_.ModTime).ToUniversalTime() -le $verifiedAt)
            } | Sort-Object ModTime -Descending)
            if (!$entries.Count) { throw "Nenhum dump remoto encontrado para $folder" }
            $name = [string]$entries[0].Name
            $destination = Join-Path (Join-Path $remoteStage $folder) $name
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null
            $copyArgs = '--config "{0}" --timeout 30s copyto "crypt:backups/{1}/{2}" "{3}"' -f $config,$folder,$name,$destination
            $copy = Invoke-Rclone $copyArgs
            if ($copy.ExitCode) { throw "Falha baixando dump remoto de $folder (rclone $($copy.ExitCode)): $($copy.Error.Trim())" }
            $sidecarArgs = '--config "{0}" --timeout 30s copyto "crypt:backups/{1}/{2}.sha256" "{3}.sha256"' -f $config,$folder,$name,$destination
            $sidecar = Invoke-Rclone $sidecarArgs
            if ($sidecar.ExitCode) { throw "Checksum remoto ausente para $folder/$name (rclone $($sidecar.ExitCode)): $($sidecar.Error.Trim())" }
            Assert-Checksum $destination
            $manifestPath = "$destination.manifest.json"
            $manifestArgs = '--config "{0}" --timeout 30s copyto "crypt:backups/{1}/{2}.manifest.json" "{3}"' -f $config,$folder,$name,$manifestPath
            $manifestCopy = Invoke-Rclone $manifestArgs
            if ($manifestCopy.ExitCode) { throw "Manifesto remoto ausente para $folder/$name (rclone $($manifestCopy.ExitCode)): $($manifestCopy.Error.Trim())" }
            $manifestSidecarArgs = '--config "{0}" --timeout 30s copyto "crypt:backups/{1}/{2}.manifest.json.sha256" "{3}.sha256"' -f $config,$folder,$name,$manifestPath
            $manifestSidecar = Invoke-Rclone $manifestSidecarArgs
            if ($manifestSidecar.ExitCode) { throw "Checksum remoto do manifesto ausente para $folder/$name" }
            Assert-Checksum $manifestPath
            Write-Output "Drive restore source: $folder/$name; SHA-256 OK"
        }
    }
    foreach ($s in @(@{db='ics_ops';port=5433;folder='ops'},@{db='ics_dev';port=5434;folder='dev'},@{db='ics_lab';port=5434;folder='lab'})) {
        Write-Output "Restore-test iniciando: $($s.db)"
        $file = Get-ChildItem (Join-Path $backupRoot $s.folder) -Filter '*.dump' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if (!$file) { Write-Error "Sem dump para $($s.db)"; $failed = $true; continue }
        $temp = 'ics_restore_' + [guid]::NewGuid().ToString('N').Substring(0,12)
        try {
            & (Join-Path $bin 'createdb.exe') -h 127.0.0.1 -p $s.port -U ics_admin $temp
            if ($LASTEXITCODE) { throw 'createdb falhou' }
            & (Join-Path $bin 'pg_restore.exe') --exit-on-error -h 127.0.0.1 -p $s.port -U ics_admin -d $temp $file.FullName
            if ($LASTEXITCODE) { throw 'pg_restore falhou' }
            $manifestPath = "$($file.FullName).manifest.json"
            Assert-Checksum $manifestPath
            $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
            if ($manifest.database -cne $s.db -or $manifest.dump -cne $file.Name) { throw "Manifesto não corresponde ao dump de $($s.db)" }
            $extension = & (Join-Path $bin 'psql.exe') -X -At -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $s.port -U ics_admin -d $temp -c "SELECT count(*) FROM pg_extension WHERE extname='postgis'"
            if ($LASTEXITCODE -or $extension -ne '1') { throw "PostGIS ausente no restore ($extension)" }
            $restoredTables = @(Get-TableNames $temp $s.port)
            $restoredCounts = @{}
            foreach ($table in $restoredTables) {
                $restoredRows = & (Join-Path $bin 'psql.exe') -X -At -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $s.port -U ics_admin -d $temp -c "SELECT count(*) FROM $table"
                if ($LASTEXITCODE) { throw "Contagem falhou no restore: $table" }
                $restoredCounts[$table] = [long]$restoredRows
            }
            Assert-RestoreManifest $manifest $s.db $file.Name $restoredCounts
            Write-Output "$($s.db): restore OK; $($restoredTables.Count) tabelas comparadas com manifesto do dump; PostGIS=$extension"
        }
        catch { Write-Output "$($s.db): restore FAILED: $_"; $failed = $true }
        finally {
            & (Join-Path $bin 'dropdb.exe') -h 127.0.0.1 -p $s.port -U ics_admin --if-exists $temp
            if ($LASTEXITCODE) { $failed = $true }
        }
    }
}
finally {
    Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
    if ($remoteStage -and (Test-Path -LiteralPath $remoteStage)) {
        $restoreRoot = [IO.Path]::GetFullPath((Join-Path $Root 'restore') + [IO.Path]::DirectorySeparatorChar)
        $stagePath = [IO.Path]::GetFullPath($remoteStage)
        if (!$stagePath.StartsWith($restoreRoot, [StringComparison]::OrdinalIgnoreCase)) { throw 'Pasta temporaria remota fora de C:\ics\restore' }
        Remove-Item -LiteralPath $stagePath -Recurse -Force
    }
}
if ($failed) { exit 1 }
