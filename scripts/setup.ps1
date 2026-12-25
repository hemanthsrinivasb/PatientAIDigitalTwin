<#
Prepares everything for native Windows use. Safe to run again.
  scripts\setup.ps1                     install, create database, migrate
  scripts\setup.ps1 -Demo               also add synthetic demo accounts and records
  scripts\setup.ps1 -ImportLegacy       also copy the console app's healthcare.db (read only)
  scripts\setup.ps1 -DownloadPostgres   fetch a portable PostgreSQL if none is installed
  scripts\setup.ps1 -PgBin D:\pg\bin    use a specific PostgreSQL installation
  scripts\setup.ps1 -DatabaseUrl postgresql+psycopg://user:pw@host:5432/db   use your own database
#>
param([string]$PgBin, [int]$PgPort = 5433, [string]$DatabaseUrl, [switch]$Demo, [switch]$ImportLegacy, [switch]$SkipFrontend, [switch]$DownloadPostgres)
. (Join-Path $PSScriptRoot 'common.ps1')

Write-Step 'Python environment'
if (-not (Test-Path $Python)) {
    if (Get-Command py.exe -ErrorAction SilentlyContinue) { Invoke-Checked 'py.exe' @('-3', '-m', 'venv', (Join-Path $Root '.venv')) }
    else { Invoke-Checked 'python.exe' @('-m', 'venv', (Join-Path $Root '.venv')) }
}
& $Python -c "import torch" 2>$null
if ($LASTEXITCODE -ne 0) {
    Invoke-Checked $Python @('-m', 'pip', 'install', 'torch', 'torchvision', '--index-url', 'https://download.pytorch.org/whl/cpu')
}
Invoke-Checked $Python @('-m', 'pip', 'install', '-q', '-r', (Join-Path $Root 'backend\requirements.txt'))

Write-Step 'Configuration (backend\.env)'
New-Item -ItemType Directory -Force $Var, $RunDir, $LogDir | Out-Null
if (Test-Path $EnvFile) {
    Write-Host 'Keeping the existing backend\.env.'
} else {
    $password = (New-Secret 24).TrimEnd('=')
    $bin = ''
    if (-not $DatabaseUrl) {
        $bin = Find-PgBin $PgBin
        if (-not $bin -and $DownloadPostgres) { $bin = Get-PortablePostgres | Select-Object -Last 1 }
        if (-not $bin) { throw 'No complete PostgreSQL was found. Run again with -DownloadPostgres (330 MB, stays in var\), -PgBin or -DatabaseUrl.' }
        $DatabaseUrl = "postgresql+psycopg://healthcare:$password@127.0.0.1:$PgPort/healthcare"
    }
    @(
        '# Created by scripts\setup.ps1. Holds secrets: never commit or share it.',
        "HEALTHCARE_DATABASE_URL=$DatabaseUrl",
        "LOCAL_PG_BIN=$bin", "LOCAL_PG_PORT=$PgPort", "LOCAL_PG_PASSWORD=$password",
        "JWT_SECRET=$(New-Secret 48)", "HEALTHCARE_FILE_KEY=$(New-Secret 32)", "FIELD_KEY=$(New-Secret 32)"
    ) | Out-File $EnvFile -Encoding ascii
}
$settings = Read-EnvFile

if ($settings['LOCAL_PG_BIN'] -and -not (Test-Path (Join-Path $PgData 'PG_VERSION'))) {
    Write-Step "Private PostgreSQL in var\pgdata, port $($settings['LOCAL_PG_PORT'])"
    $pwFile = Join-Path $RunDir 'pw.tmp'
    [IO.File]::WriteAllText($pwFile, $settings['LOCAL_PG_PASSWORD'])
    try {
        Invoke-Checked (Join-Path $settings['LOCAL_PG_BIN'] 'initdb.exe') @('-D', $PgData, '-U', 'healthcare', '-A', 'scram-sha-256', "--pwfile=$pwFile", '-E', 'UTF8', '--locale=C')
    } finally { Remove-Item $pwFile -Force -ErrorAction SilentlyContinue }
}
Start-LocalPostgres
if ($settings['LOCAL_PG_BIN']) {
    $env:PGPASSWORD = $settings['LOCAL_PG_PASSWORD']
    $psql = Join-Path $settings['LOCAL_PG_BIN'] 'psql.exe'
    $common = @('-h', '127.0.0.1', '-p', $settings['LOCAL_PG_PORT'], '-U', 'healthcare', '-d', 'postgres')
    foreach ($name in 'healthcare', 'healthcare_test') {
        $found = & $psql @common -tAc "SELECT 1 FROM pg_database WHERE datname='$name'"
        if ($found -ne '1') { Invoke-Checked $psql ($common + @('-qc', "CREATE DATABASE $name")) }
    }
    Remove-Item Env:PGPASSWORD
}

Write-Step 'Database migrations'
Push-Location (Join-Path $Root 'backend')
try {
    Invoke-Checked $Python @('-m', 'alembic', 'upgrade', 'head')
    if ($ImportLegacy) { Write-Step 'Copying healthcare.db'; Invoke-Checked $Python @('scripts/import_sqlite.py') }
    if ($Demo) { Write-Step 'Synthetic demo data'; Invoke-Checked $Python @('scripts/seed_demo.py') }
} finally { Pop-Location }

if (-not $SkipFrontend) {
    Write-Step 'Frontend packages'
    Push-Location $Frontend
    try { Invoke-Checked 'npm.cmd' @('ci', '--no-fund', '--no-audit') } finally { Pop-Location }
}
Write-Host "`nReady. Start with: powershell -ExecutionPolicy Bypass -File scripts\start.ps1" -ForegroundColor Green
if (-not $Demo) { Write-Host 'Create the first administrator with: .venv\Scripts\python backend\scripts\create_admin.py' }
