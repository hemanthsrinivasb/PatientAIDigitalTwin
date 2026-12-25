<# Stops only what start.ps1 started. -KeepDatabase leaves the private PostgreSQL running. #>
param([switch]$KeepDatabase)
. (Join-Path $PSScriptRoot 'common.ps1')

function Stop-Tree([int]$Id) {
    foreach ($child in @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$Id" -ErrorAction SilentlyContinue)) { Stop-Tree $child.ProcessId }
    Stop-Process -Id $Id -Force -ErrorAction SilentlyContinue
}

foreach ($name in 'web', 'api') {
    $file = Join-Path $RunDir "$name.pid"
    if (-not (Test-Path $file)) { continue }
    $id = [int](Get-Content $file)
    # A stale pid may now belong to an unrelated program, so check its command line.
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$id" -ErrorAction SilentlyContinue
    if ($process -and $process.CommandLine -match 'uvicorn app\.main:app|next\\dist\\bin\\next') { Stop-Tree $id; Write-Host "Stopped $name." }
    Remove-Item $file -Force
}
if (-not $KeepDatabase -and (Test-Path (Join-Path $PgData 'PG_VERSION'))) {
    $pgCtl = Join-Path (Read-EnvFile)['LOCAL_PG_BIN'] 'pg_ctl.exe'
    & $pgCtl status -D $PgData | Out-Null
    if ($LASTEXITCODE -eq 0) { & $pgCtl stop -D $PgData -m fast | Out-Null; Write-Host 'Stopped PostgreSQL.' }
}
