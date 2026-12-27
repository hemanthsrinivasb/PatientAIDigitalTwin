# Shared helpers. Works in Windows PowerShell 5.1 and PowerShell 7.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Var = Join-Path $Root 'var'
$PgData = Join-Path $Var 'pgdata'
$RunDir = Join-Path $Var 'run'
$LogDir = Join-Path $Var 'logs'
$EnvFile = Join-Path $Root 'backend\.env'
$Python = Join-Path $Root '.venv\Scripts\python.exe'
$Frontend = Join-Path $Root 'frontend'

function Write-Step($Text) { Write-Host "`n==> $Text" -ForegroundColor Cyan }

function Invoke-Checked([string]$Exe, [string[]]$Arguments) {
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Exe failed with exit code $LASTEXITCODE" }
}

function Read-EnvFile([string]$Path = $EnvFile) {
    $values = @{}
    if (Test-Path $Path) {
        foreach ($line in Get-Content $Path -Encoding UTF8) {
            if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') { $values[$Matches[1]] = $Matches[2] }
        }
    }
    return $values
}

function New-Secret([int]$Bytes = 32) {
    $buffer = New-Object byte[] $Bytes
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($buffer); $rng.Dispose()
    return [Convert]::ToBase64String($buffer).Replace('+', '-').Replace('/', '_')
}

# PostgreSQL programs: -PgBin, PATH, an installed service, then Program Files.
function Find-PgBin([string]$Hint) {
    $candidates = @((Join-Path $Var 'pgsql\bin'))
    if ($Hint) { $candidates = @($Hint) + $candidates }
    $command = Get-Command pg_ctl.exe -ErrorAction SilentlyContinue
    if ($command) { $candidates += (Split-Path $command.Source) }
    foreach ($service in @(Get-CimInstance Win32_Service -Filter "Name like 'postgres%'" -ErrorAction SilentlyContinue)) {
        if ($service.PathName -match '^"?(.+?)\\pg_ctl\.exe') { $candidates += $Matches[1] }
    }
    $candidates += @(Get-ChildItem 'C:\Program Files\PostgreSQL\*\bin' -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
    foreach ($candidate in $candidates) {
        # An uninstalled or damaged copy can keep its programs but lose its share files.
        if ((Test-Path (Join-Path $candidate 'initdb.exe')) -and (Test-Path (Join-Path $candidate 'psql.exe')) -and
            (Test-Path (Join-Path $candidate '..\share\postgres.bki'))) { return $candidate }
    }
    return $null
}

function Test-Port([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try { $client.Connect('127.0.0.1', $Port); return $true } catch { return $false } finally { $client.Close() }
}

function Wait-Port([int]$Port, [string]$Name, [int]$Seconds = 90) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-Port $Port) { return }
        Start-Sleep -Milliseconds 400
    }
    throw "$Name did not start on port $Port within $Seconds seconds. See $LogDir."
}

function Start-LocalPostgres {
    if (-not (Test-Path (Join-Path $PgData 'PG_VERSION'))) { return }   # external database
    $settings = Read-EnvFile
    $port = [int]$settings['LOCAL_PG_PORT']
    $bin = $settings['LOCAL_PG_BIN']
    & (Join-Path $bin 'pg_ctl.exe') status -D $PgData | Out-Null
    if ($LASTEXITCODE -eq 0) { return }
    if (Test-Port $port) { throw "Port $port is used by another program. Change LOCAL_PG_PORT in backend\.env." }
    New-Item -ItemType Directory -Force $LogDir | Out-Null
    # Start-Process: pg_ctl would otherwise keep this console's handles open.
    Start-Process -FilePath (Join-Path $bin 'pg_ctl.exe') -WindowStyle Hidden -ArgumentList @(
        'start', '-D', "`"$PgData`"", '-l', "`"$(Join-Path $LogDir 'postgres.log')`"", '-o', "`"-p $port -c listen_addresses=127.0.0.1`"")
    Wait-Port $port 'PostgreSQL' 60
    Start-Sleep -Seconds 1
}

# Ends a process and everything it started.
function Stop-Tree([int]$Id) {
    foreach ($child in @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$Id" -ErrorAction SilentlyContinue)) { Stop-Tree $child.ProcessId }
    Stop-Process -Id $Id -Force -ErrorAction SilentlyContinue
}

# The id in a pid file, but only while it still belongs to this app: a stale one may
# by now belong to an unrelated program.
function Get-ServerId([string]$PidFile) {
    if (-not (Test-Path $PidFile)) { return $null }
    $id = [int](Get-Content $PidFile)
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$id" -ErrorAction SilentlyContinue
    if ($process -and $process.CommandLine -match 'uvicorn app\.main:app|next\\dist\\bin\\next') { return $id }
    return $null
}

# Official portable build, kept inside the project. Installs nothing on the system.
function Get-PortablePostgres {
    $zip = Join-Path $Var 'pgsql.zip'
    $url = 'https://get.enterprisedb.com/postgresql/postgresql-17.6-1-windows-x64-binaries.zip'
    Invoke-Checked 'curl.exe' @('-fL', '--retry', '3', '-o', $zip, $url)
    if ((Get-FileHash $zip -Algorithm MD5).Hash -ne '7B8779539B83FF8F3F5A777448435EE1') { Remove-Item $zip; throw 'The PostgreSQL download is damaged. Try again.' }
    Invoke-Checked "$env:SystemRoot\System32\tar.exe" @('-xf', $zip, '-C', $Var, 'pgsql/bin', 'pgsql/lib', 'pgsql/share')
    Remove-Item $zip
    return (Join-Path $Var 'pgsql\bin')
}
