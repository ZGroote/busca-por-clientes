param([string]$Root='C:\ics',[string]$SecretsDir='')

$ErrorActionPreference = 'Stop'
if (!$SecretsDir) { $SecretsDir = if ($env:ICS_SECRETS_DIR) { $env:ICS_SECRETS_DIR } else { Join-Path $Root 'secrets' } }
$rclone = Join-Path $Root 'bin\rclone.exe'
$config = Join-Path $SecretsDir 'rclone.conf'
if (!(Test-Path -LiteralPath $rclone)) { throw "rclone.exe ausente em $rclone" }
New-Item -ItemType Directory -Force -Path $SecretsDir | Out-Null

$configText = if (Test-Path -LiteralPath $config) { [IO.File]::ReadAllText($config) } else { '' }
$hasDrive = $configText -match '(?im)^\[drive\]\s*$'
$hasCrypt = $configText -match '(?im)^\[crypt\]\s*$'
if ($hasDrive) {
    $driveSection = [regex]::Match($configText, '(?ms)^\[drive\]\s*\r?\n(?<body>.*?)(?=^\[|\z)').Groups['body'].Value
    if ($driveSection -notmatch '(?im)^scope\s*=\s*drive\.file\s*$') { throw 'O remote drive existente precisa usar scope = drive.file; rclone.conf não foi alterado.' }
}
$cryptEnv = Join-Path $SecretsDir '.env.crypt'
if (!$hasCrypt) {
    $values = @{}
    if (Test-Path -LiteralPath $cryptEnv) {
        Get-Content -LiteralPath $cryptEnv | ForEach-Object { if ($_ -match '^([^#=]+)=(.*)$') { $values[$Matches[1]] = $Matches[2] } }
    }
    if (!$values.CRYPT_PASSWORD -or !$values.CRYPT_PASSWORD2) {
        foreach ($key in 'CRYPT_PASSWORD','CRYPT_PASSWORD2') {
            $random = New-Object byte[] 48
            $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
            try { $rng.GetBytes($random) } finally { $rng.Dispose() }
            $values[$key] = [Convert]::ToBase64String($random).TrimEnd('=').Replace('+','A').Replace('/','B')
        }
        Set-Content -LiteralPath $cryptEnv -Encoding ascii -Value "CRYPT_PASSWORD=$($values.CRYPT_PASSWORD)`nCRYPT_PASSWORD2=$($values.CRYPT_PASSWORD2)"
    }
    $password = ($values.CRYPT_PASSWORD | & $rclone obscure -)
    if ($LASTEXITCODE) { throw 'Falha ao proteger senha crypt para rclone.conf' }
    $password2 = ($values.CRYPT_PASSWORD2 | & $rclone obscure -)
    if ($LASTEXITCODE) { throw 'Falha ao proteger salt crypt para rclone.conf' }
    $configText += "`n[crypt]`ntype = crypt`nremote = drive:ics-cold`nfilename_encryption = standard`ndirectory_name_encryption = true`npassword = $password`npassword2 = $password2`n"
}
if (!$hasDrive) { $configText += "`n[drive]`ntype = drive`nscope = drive.file`ntoken = {}`n" }
[IO.File]::WriteAllText($config, $configText, [Text.UTF8Encoding]::new($false))
$remotes = @(& $rclone --config $config listremotes 2>$null)
if ($LASTEXITCODE -ne 0 -or $remotes -notcontains 'drive:' -or $remotes -notcontains 'crypt:') { throw 'Remotes drive/crypt não foram carregados de rclone.conf' }

$backupEnv = Join-Path $SecretsDir '.env.backup'
if (!(Test-Path -LiteralPath $backupEnv)) {
    Set-Content -LiteralPath $backupEnv -Encoding ascii -Value "LOCAL_DAILY=3`nLOCAL_WEEKLY=2`nREMOTE_DAILY=30`nREMOTE_MONTHLY=12`nREMOTE_ANNUAL=1"
}
$driveSection = [regex]::Match($configText, '(?ms)^\[drive\]\s*\r?\n(?<body>.*?)(?=^\[|\z)').Groups['body'].Value
$tokenLine = [regex]::Match($driveSection, '(?m)^token\s*=\s*(?<json>\{.*\})\s*$')
$oauthReady = $false
if ($tokenLine.Success) {
    $token = $tokenLine.Groups['json'].Value | ConvertFrom-Json
    $oauthReady = !!($token.access_token -and $token.refresh_token)
}
if ($oauthReady) {
    Write-Output 'Drive/crypt remotes preparados; token OAuth configurado.'
} else {
    $operatorCommand = '"{0}" --config "{1}" config reconnect drive:' -f $rclone,$config
    Write-Output 'Drive/crypt remotes preparados. OAuth ainda pendente.'
    Write-Output "Comando do operador para autorizar OAuth: $operatorCommand"
}
