param([string]$Root='C:\ics',[string]$SecretsDir='')
if(!$SecretsDir){$SecretsDir=if($env:ICS_SECRETS_DIR){$env:ICS_SECRETS_DIR}else{Join-Path $Root 'secrets'}}
$ErrorActionPreference='Stop'; $bin=Join-Path $Root 'pgsql\bin'; $admin=@{}; Get-Content (Join-Path $SecretsDir '.env.admin')|ForEach-Object{if($_ -match '^([^#=]+)=(.*)$'){$admin[$matches[1]]=$matches[2]}}; $env:PGPASSWORD=$admin.PGPASSWORD
$dbs=@(); foreach($s in @(@{db='ics_ops';port=5433},@{db='ics_dev';port=5434},@{db='ics_lab';port=5434})){$n=& (Join-Path $bin 'psql.exe') -X -At -h 127.0.0.1 -p $s.port -U ics_admin -d postgres -c "SELECT pg_database_size('$($s.db)')"; if($LASTEXITCODE){throw "Stats indisponível para $($s.db)"}; $dbs+=@{database=$s.db;bytes=[long]$n}}
$dirSizes=@{}; foreach($kind in 'evidence','backups'){foreach($envName in 'lab','dev','ops'){$p=Join-Path $Root "$kind\$envName";$sum=(Get-ChildItem $p -File -Recurse -ErrorAction SilentlyContinue|Measure-Object Length -Sum).Sum;if($null -eq $sum){$sum=0};$dirSizes["$kind`_$envName"]=[long]$sum}}
$drive=Get-PSDrive C; [ordered]@{databases=$dbs;directories=$dirSizes;c_free_bytes=[long]$drive.Free;captured_at=(Get-Date).ToUniversalTime().ToString('o')}|ConvertTo-Json -Compress -Depth 5
Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
