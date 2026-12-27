<# Stops only what start.ps1 started. -KeepDatabase leaves the private PostgreSQL running. #>
param([switch]$KeepDatabase)
. (Join-Path $PSScriptRoot 'common.ps1')

foreach ($name in 'web', 'api') {
    $file = Join-Path $RunDir "$name.pid"
    if (-not (Test-Path $file)) { continue }
    $id = Get-ServerId $file
    if ($id) { Stop-Tree $id; Write-Host "Stopped $name." }
    Remove-Item $file -Force
}
# A published copy (scripts\live-start.ps1) uses the same PostgreSQL.
$live = @(Get-ChildItem (Join-Path $Var '*\run\api.pid') -ErrorAction SilentlyContinue | Where-Object { Get-ServerId $_.FullName })
if ($live) { Write-Host 'PostgreSQL stays on: a live copy is running (scripts\live-stop.ps1).' }
if (-not $KeepDatabase -and -not $live -and (Test-Path (Join-Path $PgData 'PG_VERSION'))) {
    $pgCtl = Join-Path (Read-EnvFile)['LOCAL_PG_BIN'] 'pg_ctl.exe'
    & $pgCtl status -D $PgData | Out-Null
    if ($LASTEXITCODE -eq 0) { & $pgCtl stop -D $PgData -m fast | Out-Null; Write-Host 'Stopped PostgreSQL.' }
}
