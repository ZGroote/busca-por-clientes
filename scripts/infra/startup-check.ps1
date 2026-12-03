param([string]$Root='C:\ics')

$ErrorActionPreference = 'Stop'
$alert = Join-Path $Root 'ALERTA.txt'
try {
    & (Join-Path $PSScriptRoot 'start.ps1') -Cluster all -Root $Root
    if ($LASTEXITCODE) { throw 'Falha ao iniciar os clusters PostgreSQL.' }
    $lastGoodPath = Join-Path $Root 'backups\last-good.txt'
    if (!(Test-Path -LiteralPath $lastGoodPath)) { throw 'Ainda não há backup local validado.' }
    $lastGood = [DateTimeOffset]::Parse((Get-Content -LiteralPath $lastGoodPath -Raw).Trim())
    if (([DateTimeOffset]::UtcNow - $lastGood.ToUniversalTime()).TotalHours -gt 26) {
        throw "O último backup local bom tem mais de 26 horas ($($lastGood.ToString('o')))."
    }
    $secretsDir = if ($env:ICS_SECRETS_DIR) { $env:ICS_SECRETS_DIR } else { Join-Path $Root 'secrets' }
    $rclone = Join-Path $Root 'bin\rclone.exe'
    $config = Join-Path $secretsDir 'rclone.conf'
    if (!(Test-Path -LiteralPath $rclone) -or !(Test-Path -LiteralPath $config)) {
        throw 'rclone ou rclone.conf ausente; autenticacao Drive nao verificada.'
    }
    $remoteIssues = [Collections.Generic.List[string]]::new()
    $startInfo = [Diagnostics.ProcessStartInfo]::new($rclone)
    $startInfo.UseShellExecute = $false
    $startInfo.RedirectStandardOutput = $true
    $startInfo.RedirectStandardError = $true
    $startInfo.Arguments = '--config "{0}" --timeout 20s about drive:' -f $config
    $process = [Diagnostics.Process]::Start($startInfo)
    try {
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        $process.WaitForExit()
        $remoteOutput = $stdout.Result + "`n" + $stderr.Result
        $remoteExit = $process.ExitCode
    }
    finally { $process.Dispose() }
    if ($remoteExit -ne 0) { $remoteIssues.Add("Falha ao verificar autenticacao do Drive (rclone about exit $remoteExit).") }
    if ($remoteOutput -match '(?i)shared Google Drive client_id.*retir|client_id.*stop working during 2026') {
        $remoteIssues.Add('Aviso rclone: client_id compartilhado do Google Drive sera desativado em 2026; configure client_id proprio.')
    }
    $remoteStatusPath = Join-Path $Root 'backups\remote-status.json'
    if (!(Test-Path -LiteralPath $remoteStatusPath)) {
        $remoteIssues.Add('Ainda nao ha envio remoto verificado.')
    } else {
        $remoteStatus = Get-Content -LiteralPath $remoteStatusPath -Raw | ConvertFrom-Json
        if ($remoteStatus.last_failure) { $remoteIssues.Add("Ultimo envio remoto falhou: $($remoteStatus.last_failure.message)") }
        if (!$remoteStatus.last_success) { $remoteIssues.Add('Ainda nao ha envio remoto verificado.') }
        elseif (([DateTimeOffset]::UtcNow - [DateTimeOffset]::Parse($remoteStatus.last_success).ToUniversalTime()).TotalHours -gt 48) {
            $remoteIssues.Add("O ultimo envio remoto bom tem mais de 48 horas ($($remoteStatus.last_success)).")
        }
    }
    if ($remoteIssues.Count) { throw ($remoteIssues -join ' ') }
    Remove-Item -LiteralPath $alert -Force -ErrorAction SilentlyContinue
    exit 0
}
catch {
    Set-Content -LiteralPath $alert -Encoding utf8 -Value ("$(Get-Date -Format o) $_")
    Write-Error $_
    exit 1
}
