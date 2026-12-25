<# Starts PostgreSQL (if private), the API and the website. -Dev reloads on code changes.
   -ForTests turns off the API rate limits, so the parallel browser tests are not refused (HTTP 429). Never use it in production. #>
param([int]$ApiPort = 8000, [int]$WebPort = 3000, [switch]$Dev, [switch]$ForTests)
. (Join-Path $PSScriptRoot 'common.ps1')
if (-not (Test-Path $EnvFile)) { throw 'Run scripts\setup.ps1 first.' }
New-Item -ItemType Directory -Force $RunDir, $LogDir | Out-Null

Write-Step 'PostgreSQL'
Start-LocalPostgres

foreach ($port in $ApiPort, $WebPort) {
    if (Test-Port $port) { throw "Port $port is already in use. Run scripts\stop.ps1, or pass -ApiPort / -WebPort." }
}

Write-Step "API on http://localhost:$ApiPort"
$env:PYTHONUTF8 = '1'
$env:FRONTEND_ORIGIN = "http://localhost:$WebPort"
if ($ForTests) { $env:RATE_LIMITS = 'false'; Write-Host 'Rate limits are off (-ForTests).' -ForegroundColor Yellow }
$apiArgs = @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$ApiPort", '--no-server-header')
if ($Dev) { $apiArgs += '--reload' }
$api = Start-Process $Python -ArgumentList $apiArgs -WorkingDirectory (Join-Path $Root 'backend') -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $LogDir 'api.out.log') -RedirectStandardError (Join-Path $LogDir 'api.log')
$api.Id | Out-File (Join-Path $RunDir 'api.pid') -Encoding ascii
Wait-Port $ApiPort 'The API' 120

Write-Step "Website on http://localhost:$WebPort"
$env:NEXT_PUBLIC_API_URL = "http://localhost:$ApiPort"
Push-Location $Frontend
try {
    $next = Join-Path $Frontend 'node_modules\next\dist\bin\next'
    if (-not $Dev) { Invoke-Checked 'node.exe' @($next, 'build') }
    $mode = if ($Dev) { 'dev' } else { 'start' }
    $web = Start-Process 'node.exe' -ArgumentList @("`"$next`"", $mode, '-H', '127.0.0.1', '-p', "$WebPort") -WorkingDirectory $Frontend -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $LogDir 'web.log') -RedirectStandardError (Join-Path $LogDir 'web.err.log')
    $web.Id | Out-File (Join-Path $RunDir 'web.pid') -Encoding ascii
} finally { Pop-Location }
Wait-Port $WebPort 'The website' 120

Write-Host "`nWebsite   http://localhost:$WebPort" -ForegroundColor Green
Write-Host "API docs  http://localhost:$ApiPort/docs"
Write-Host "Logs      $LogDir"
