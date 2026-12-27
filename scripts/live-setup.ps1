<# Prepares a copy of the app that others can reach. Safe to run again: secrets and data are kept.
     scripts\live-setup.ps1                                  address taken from Tailscale
     scripts\live-setup.ps1 -Url https://pc.tailnet.ts.net   address given
     scripts\live-setup.ps1 -Contact "you@example.com"       shown on the privacy page
   -Name keeps several copies apart, for example -Name rehearsal -Url http://localhost:8200 #>
param([string]$Url, [string]$Contact, [string]$Name = 'live', [int]$ApiPort = 8100, [int]$WebPort = 3100)
. (Join-Path $PSScriptRoot 'live-common.ps1')

$live = Get-Live $Name
$settings = Read-EnvFile
if (-not $settings['LOCAL_PG_BIN']) { throw 'Run scripts\setup.ps1 first. The live copy uses the private PostgreSQL it creates.' }
$old = Read-EnvFile $live.EnvFile

if (-not $Url) { $Url = $old['FRONTEND_ORIGIN'] }
if (-not $Url) {
    $tailscale = Find-Tailscale
    if ($tailscale) {
        $dns = (& $tailscale status --json | Out-String | ConvertFrom-Json).Self.DNSName
        if ($dns) { $Url = 'https://' + $dns.TrimEnd('.') }
    }
}
if (-not $Url) { throw 'No address. Install Tailscale and sign in, or pass -Url.' }
$Url = $Url.TrimEnd('/').ToLower()
if ($Url -notmatch '^(https://[a-z0-9.-]+|http://localhost:\d+)$') { throw "Use an address like https://pc.tailnet.ts.net, without a path: $Url" }

Write-Step "Configuration ($($live.EnvFile))"
New-Item -ItemType Directory -Force $live.Folder, $live.Run, $live.Logs | Out-Null
if (-not $old['JWT_SECRET']) {
    $old = @{ JWT_SECRET = New-Secret 48; HEALTHCARE_FILE_KEY = New-Secret 32; FIELD_KEY = New-Secret 32 }
}
# Anything added by hand (email, speech) is kept.
$values = [ordered]@{
    HEALTHCARE_DATABASE_URL = "postgresql+psycopg://healthcare:$($settings['LOCAL_PG_PASSWORD'])@127.0.0.1:$($settings['LOCAL_PG_PORT'])/$($live.Database)"
    JWT_SECRET = $old['JWT_SECRET']; HEALTHCARE_FILE_KEY = $old['HEALTHCARE_FILE_KEY']; FIELD_KEY = $old['FIELD_KEY']
    APP_ENV = 'production'; FRONTEND_ORIGIN = $Url
    HEALTHCARE_DATA_ROOT = Join-Path $live.Folder 'data'
    HEALTHCARE_VECTOR_PATH = Join-Path $live.Folder 'vector_db'
    LLM_DISABLED = '1'; ALLOW_INSECURE_LLM_TLS = 'false'; ALLOW_LANGSMITH = 'false'
    RATE_LIMITS = 'true'; RUN_WORKER = 'true'
    LIVE_API_PORT = "$ApiPort"; LIVE_WEB_PORT = "$WebPort"; LIVE_CONTACT = $Contact
}
if (-not $Contact) { $values['LIVE_CONTACT'] = $old['LIVE_CONTACT'] }
# Choices made earlier, or by hand, win over the defaults.
if ($old['LLM_DISABLED']) { $values['LLM_DISABLED'] = $old['LLM_DISABLED'] }
if ($old['LIVE_API_PORT'] -and -not $PSBoundParameters.ContainsKey('ApiPort')) { $values['LIVE_API_PORT'] = $old['LIVE_API_PORT'] }
if ($old['LIVE_WEB_PORT'] -and -not $PSBoundParameters.ContainsKey('WebPort')) { $values['LIVE_WEB_PORT'] = $old['LIVE_WEB_PORT'] }
$lines = @('# Created by scripts\live-setup.ps1. Holds secrets: never commit or share it.')
$lines += $values.Keys | ForEach-Object { "$_=$($values[$_])" }
$lines += $old.Keys | Where-Object { -not $values.Contains($_) } | Sort-Object | ForEach-Object { "$_=$($old[$_])" }
[IO.File]::WriteAllLines($live.EnvFile, [string[]]$lines)

Write-Step "Database $($live.Database)"
Start-LocalPostgres
if ((Invoke-Sql $settings 'postgres' "SELECT 1 FROM pg_database WHERE datname='$($live.Database)'") -ne '1') {
    Invoke-Sql $settings 'postgres' "CREATE DATABASE $($live.Database)" | Out-Null
}
Invoke-WithEnv (Get-LiveEnv $live) {
    Push-Location (Join-Path $Root 'backend')
    try { Invoke-Checked $Python @('-m', 'alembic', 'upgrade', 'head') } finally { Pop-Location }
}

$suffix = if ($Name -eq 'live') { '' } else { " -Name $Name" }
Write-Host "`nReady for $Url" -ForegroundColor Green
Write-Host "1. Create your administrator:  scripts\live-admin.ps1$suffix"
Write-Host "2. Start and publish:          scripts\live-start.ps1$suffix"
