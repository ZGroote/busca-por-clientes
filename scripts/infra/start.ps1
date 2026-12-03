param([ValidateSet('all','ops','labdev')][string]$Cluster='all',[string]$Root='C:\ics')
$ErrorActionPreference='Stop'; $bin=Join-Path $Root 'pgsql\bin'
$oldPath=$env:PATH
try {
  $env:PATH="$bin;$oldPath"
  foreach($c in @(@{n='ops';p=5433},@{n='labdev';p=5434}) | Where-Object { $Cluster -eq 'all' -or $_.n -eq $Cluster }) {
    $data=Join-Path $Root "data\$($c.n)"; if(!(Test-Path (Join-Path $data 'PG_VERSION'))){throw "Cluster $($c.n) não inicializado"}
    & (Join-Path $bin 'pg_ctl.exe') status -D $data 2>$null; if($LASTEXITCODE -eq 0){continue}
    & (Join-Path $bin 'pg_ctl.exe') -D $data -l (Join-Path $data 'server.log') -w start
    if($LASTEXITCODE){throw "Falha ao iniciar $($c.n)"}
  }
} finally { $env:PATH=$oldPath }
