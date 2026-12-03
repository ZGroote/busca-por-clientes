param([string]$Root='C:\ics',[string]$SecretsDir='')
if(!$SecretsDir){$SecretsDir=if($env:ICS_SECRETS_DIR){$env:ICS_SECRETS_DIR}else{Join-Path $Root 'secrets'}}
$ErrorActionPreference='Stop'; $dump=Join-Path $Root 'pgsql\bin\pg_dump.exe'
$admin=@{}; Get-Content (Join-Path $SecretsDir '.env.admin') | ForEach-Object { if($_ -match '^([^#=]+)=(.*)$'){$admin[$matches[1]]=$matches[2]} }; $env:PGPASSWORD=$admin.PGPASSWORD
foreach($s in @(@{db='ics_ops';port=5433;env='.env.ops';folder='ops'},@{db='ics_dev';port=5434;env='.env.dev';folder='dev'},@{db='ics_lab';port=5434;env='.env.lab';folder='lab'})) {
  $dest=Join-Path $Root "backups\$($s.folder)"; New-Item -ItemType Directory -Force $dest|Out-Null
  $now=Get-Date; $file=Join-Path $dest ("$($s.db)-$($now.ToString('yyyyMMdd-HHmmss')).dump"); & $dump -Fc -h 127.0.0.1 -p $s.port -U ics_admin -d $s.db -f $file
  if($LASTEXITCODE){throw "pg_dump falhou para $($s.db)"}
  $all=@(Get-ChildItem $dest -Filter '*.dump'|Sort-Object LastWriteTime -Descending); $keep=@($all|Select-Object -First 7)
  $weekly=@($all|Where-Object {$_.LastWriteTime.DayOfWeek -eq [DayOfWeek]::Sunday}|Select-Object -First 4); $keep += $weekly
  $all|Where-Object {$_.FullName -notin $keep.FullName}|Remove-Item -Force
}
Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
