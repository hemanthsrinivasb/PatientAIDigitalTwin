<# Runs every check. -E2E also runs the browser tests (needs the app started with demo data: scripts\start.ps1 -ForTests). #>
param([switch]$E2E, [switch]$SkipLegacy)
. (Join-Path $PSScriptRoot 'common.ps1')
$env:PYTHONUTF8 = '1'
$failed = @()
function Invoke-Suite([string]$Name, [string]$Folder, [string]$Exe, [string[]]$Arguments) {
    Write-Step $Name
    Push-Location $Folder
    try { & $Exe @Arguments; if ($LASTEXITCODE -ne 0) { $script:failed += $Name } } finally { Pop-Location }
}
Start-LocalPostgres
if (-not $SkipLegacy) { Invoke-Suite 'Pipeline and console tests' $Root $Python @('-m', 'pytest', 'tests', '-q', '-n', '4', '--dist', 'loadfile') }
Invoke-Suite 'API tests' (Join-Path $Root 'backend') $Python @('-m', 'pytest', 'tests', '-q', '-n', '4', '--dist', 'loadfile')
Invoke-Suite 'Frontend lint' $Frontend 'npm.cmd' @('run', 'lint')
Invoke-Suite 'Frontend types' $Frontend 'npm.cmd' @('run', 'typecheck')
if ($E2E) { Invoke-Suite 'Browser tests' $Frontend 'npx.cmd' @('playwright', 'test') }
if ($failed) { Write-Host "`nFAILED: $($failed -join ', ')" -ForegroundColor Red; exit 1 }
Write-Host "`nAll checks passed." -ForegroundColor Green
