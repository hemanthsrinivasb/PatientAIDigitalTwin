<# Starts the live copy and publishes it through Tailscale Funnel.
   -SkipBuild reuses the last website build. -NoPublish keeps it on this computer only. #>
param([string]$Name = 'live', [switch]$SkipBuild, [switch]$NoPublish)
. (Join-Path $PSScriptRoot 'live-common.ps1')

$live = Get-Live $Name
$settings = Get-LiveEnv $live
$url = $settings['FRONTEND_ORIGIN']
$apiPort = [int]$settings['LIVE_API_PORT']
$webPort = [int]$settings['LIVE_WEB_PORT']
$publish = -not $NoPublish -and $url.StartsWith('https://')
$tailscale = Find-Tailscale
if ($publish -and -not $tailscale) { throw 'Tailscale is not installed. Install it from https://tailscale.com/download and sign in, or pass -NoPublish.' }

New-Item -ItemType Directory -Force $live.Run, $live.Logs | Out-Null
Start-LocalPostgres
$next = Join-Path $Frontend 'node_modules\next\dist\bin\next'
$webEnv = @{
    NEXT_PUBLIC_API_URL = $url; NEXT_DIST = $live.Build; NEXT_TELEMETRY_DISABLED = '1'
    NEXT_PUBLIC_EXTERNAL_AI = $(if ($settings['LLM_DISABLED'] -eq '1' -and -not $settings['STT_BASE_URL']) { 'off' } else { 'on' })
    NEXT_PUBLIC_CONTACT = "$($settings['LIVE_CONTACT'])"
}

foreach ($port in $apiPort, $webPort) {
    if (Test-Port $port) { throw "Port $port is already in use. Is it running already? scripts\live-stop.ps1 stops it." }
}
if (-not $SkipBuild) {
    Write-Step "Building the website for $url"
    # A build in another folder also rewrites these two files; put them back.
    $kept = @{}
    foreach ($file in 'tsconfig.json', 'next-env.d.ts') {
        $path = Join-Path $Frontend $file
        $kept[$path] = [IO.File]::ReadAllBytes($path)
    }
    Push-Location $Frontend
    try { Invoke-WithEnv $webEnv { Invoke-Checked 'node.exe' @($next, 'build') } }
    finally {
        Pop-Location
        foreach ($path in $kept.Keys) { [IO.File]::WriteAllBytes($path, $kept[$path]) }
    }
}
if (-not (Test-Path (Join-Path $Frontend "$($live.Build)\BUILD_ID"))) { throw 'There is no website build yet. Run without -SkipBuild.' }

Write-Step "API on 127.0.0.1:$apiPort"
Invoke-WithEnv $settings {
    # Forwarded addresses are believed only from this computer, where the tunnel runs.
    $api = Start-Process $Python -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$apiPort", '--no-server-header', '--proxy-headers', '--forwarded-allow-ips', '127.0.0.1') `
        -WorkingDirectory (Join-Path $Root 'backend') -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $live.Logs 'api.out.log') -RedirectStandardError (Join-Path $live.Logs 'api.log')
    $api.Id | Out-File (Join-Path $live.Run 'api.pid') -Encoding ascii
}
Wait-Port $apiPort 'The API' 180

Write-Step "Website on 127.0.0.1:$webPort"
Invoke-WithEnv $webEnv {
    $web = Start-Process 'node.exe' -ArgumentList @("`"$next`"", 'start', '-H', '127.0.0.1', '-p', "$webPort") -WorkingDirectory $Frontend -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $live.Logs 'web.log') -RedirectStandardError (Join-Path $live.Logs 'web.err.log')
    $web.Id | Out-File (Join-Path $live.Run 'web.pid') -Encoding ascii
}
Wait-Port $webPort 'The website' 120

if ($publish) {
    Write-Step 'Publishing with Tailscale Funnel'
    # One address for both, so the sign-in cookie stays same-site.
    Invoke-Checked $tailscale @('funnel', '--bg', "http://127.0.0.1:$webPort")
    Invoke-Checked $tailscale @('funnel', '--bg', '--set-path', '/api', "http://127.0.0.1:$apiPort/api")
    Write-Host "`nLive at $url" -ForegroundColor Green
} else {
    Write-Host "`nRunning on this computer only (not published)." -ForegroundColor Yellow
}
Write-Host "Logs  $($live.Logs)"
