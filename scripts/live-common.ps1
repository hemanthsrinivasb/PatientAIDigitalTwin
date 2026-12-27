# Shared by the live-*.ps1 and backup scripts. A "live" copy is separate from the
# working copy: its own database, secrets, files, ports and website build.
. (Join-Path $PSScriptRoot 'common.ps1')

function Get-Live([string]$Name) {
    # 'test' is the test suite's database.
    if ($Name -cnotmatch '^[a-z]{2,20}$' -or $Name -eq 'test') { throw 'Use a short name in lower-case letters, such as live.' }
    $folder = Join-Path $Var $Name
    return @{
        Name = $Name; Folder = $folder; Database = "healthcare_$Name"
        EnvFile = Join-Path $Root "backend\.env.$Name"
        Run = Join-Path $folder 'run'; Logs = Join-Path $folder 'logs'
        Build = ".next-$Name"
    }
}

function Read-LiveSettings($Live) {
    if (-not (Test-Path $Live.EnvFile)) { throw "Run scripts\live-setup.ps1 first: $($Live.EnvFile) is missing." }
    return Read-EnvFile $Live.EnvFile
}

# Runs a block with extra environment variables, then puts the terminal back as it
# was, so a later scripts\start.ps1 cannot pick up the live database by accident.
function Invoke-WithEnv([hashtable]$Values, [scriptblock]$Body) {
    $before = @{}
    foreach ($key in $Values.Keys) {
        $before[$key] = [Environment]::GetEnvironmentVariable($key)
        [Environment]::SetEnvironmentVariable($key, [string]$Values[$key])
    }
    try { & $Body }
    finally { foreach ($key in $before.Keys) { [Environment]::SetEnvironmentVariable($key, $before[$key]) } }
}

# The live settings, ready for Invoke-WithEnv.
function Get-LiveEnv($Live) {
    $values = Read-LiveSettings $Live
    $values['BACKEND_ENV_FILE'] = $Live.EnvFile
    $values['PYTHONUTF8'] = '1'
    return $values
}

function Invoke-Sql($Settings, [string]$Database, [string]$Sql) {
    $psql = Join-Path $Settings['LOCAL_PG_BIN'] 'psql.exe'
    Invoke-WithEnv @{ PGPASSWORD = $Settings['LOCAL_PG_PASSWORD'] } {
        Invoke-Checked $psql @('-h', '127.0.0.1', '-p', $Settings['LOCAL_PG_PORT'], '-U', 'healthcare', '-d', $Database, '-v', 'ON_ERROR_STOP=1', '-tAc', $Sql)
    }
}

function Find-Tailscale {
    $command = Get-Command tailscale.exe -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    $installed = Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'
    if (Test-Path $installed) { return $installed }
    return $null
}
