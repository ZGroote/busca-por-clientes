param([ValidateSet('all','ops','labdev')][string]$Cluster='all',[string]$Root='C:\ics')
$ErrorActionPreference='Stop'; $bin=Join-Path $Root 'pgsql\bin'
foreach($c in @(@{n='labdev'},@{n='ops'}) | Where-Object { $Cluster -eq 'all' -or $_.n -eq $Cluster }) {
  $data=Join-Path $Root "data\$($c.n)"; if(Test-Path (Join-Path $data 'PG_VERSION')) { & (Join-Path $bin 'pg_ctl.exe') status -D $data 2>$null; if($LASTEXITCODE){continue}; & (Join-Path $bin 'pg_ctl.exe') -D $data -m fast -w stop; if($LASTEXITCODE){throw "Falha ao parar $($c.n)"} }
}
