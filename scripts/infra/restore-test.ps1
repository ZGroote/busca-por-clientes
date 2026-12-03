param([string]$Root='C:\ics',[string]$SecretsDir='')
if(!$SecretsDir){$SecretsDir=if($env:ICS_SECRETS_DIR){$env:ICS_SECRETS_DIR}else{Join-Path $Root 'secrets'}}
$ErrorActionPreference='Stop'; $bin=Join-Path $Root 'pgsql\bin'; $failed=$false
$admin=@{}; Get-Content (Join-Path $SecretsDir '.env.admin')|ForEach-Object{if($_ -match '^([^#=]+)=(.*)$'){$admin[$matches[1]]=$matches[2]}}; $env:PGPASSWORD=$admin.PGPASSWORD
foreach($s in @(@{db='ics_ops';port=5433;env='.env.ops';folder='ops'},@{db='ics_dev';port=5434;env='.env.dev';folder='dev'},@{db='ics_lab';port=5434;env='.env.lab';folder='lab'})) {
  $file=Get-ChildItem (Join-Path $Root "backups\$($s.folder)") -Filter '*.dump'|Sort-Object LastWriteTime -Descending|Select-Object -First 1
  if(!$file){Write-Error "Sem dump para $($s.db)"; $failed=$true; continue}
  $temp='ics_restore_'+[guid]::NewGuid().ToString('N').Substring(0,12)
  try {
    & (Join-Path $bin 'createdb.exe') -h 127.0.0.1 -p $s.port -U ics_admin $temp; if($LASTEXITCODE){throw 'createdb falhou'}
    & (Join-Path $bin 'pg_restore.exe') --exit-on-error -h 127.0.0.1 -p $s.port -U ics_admin -d $temp $file.FullName; if($LASTEXITCODE){throw 'pg_restore falhou'}
    $check=& (Join-Path $bin 'psql.exe') -X -At -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $s.port -U ics_admin -d $temp -c "SELECT (SELECT count(*) FROM pg_extension WHERE extname='postgis') || ':' || (SELECT count(*) FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog','information_schema'))"; if($LASTEXITCODE -or $check -notmatch '^1:\d+$'){throw "Validação falhou: $check"}; Write-Output "$($s.db): restore OK, extensão/tabelas=$check"
  } catch { Write-Error "$($s.db): $_"; $failed=$true } finally { & (Join-Path $bin 'dropdb.exe') -h 127.0.0.1 -p $s.port -U ics_admin --if-exists $temp; if($LASTEXITCODE){$failed=$true} }
}
Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue; if($failed){exit 1}
