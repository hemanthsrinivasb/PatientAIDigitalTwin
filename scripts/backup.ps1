<# Copies the live database and files to backups\<name>\<time>.
     scripts\backup.ps1                       make a backup
     scripts\backup.ps1 -Verify               also restore it into a temporary database to prove it works
     scripts\backup.ps1 -CopyTo E:\Meridian   also copy it to another drive
   The keys in backend\.env.<name> are NOT included. Keep a copy of that file somewhere else:
   without it the stored files cannot be opened. #>
param([string]$Name = 'live', [switch]$Verify, [string]$CopyTo)
. (Join-Path $PSScriptRoot 'live-common.ps1')

$live = Get-Live $Name
Read-LiveSettings $live | Out-Null
$settings = Read-EnvFile
Start-LocalPostgres
$bin = $settings['LOCAL_PG_BIN']
$connect = @('-h', '127.0.0.1', '-p', $settings['LOCAL_PG_PORT'], '-U', 'healthcare')
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$target = Join-Path $Root "backups\$Name\$stamp"
New-Item -ItemType Directory -Force $target | Out-Null
$dump = Join-Path $target 'database.dump'
$archive = Join-Path $target 'files.tar'
$tar = "$env:SystemRoot\System32\tar.exe"

Write-Step 'Database'
Invoke-WithEnv @{ PGPASSWORD = $settings['LOCAL_PG_PASSWORD'] } {
    Invoke-Checked (Join-Path $bin 'pg_dump.exe') ($connect + @('-Fc', '-f', $dump, $live.Database))
}
Write-Step 'Files'
$folders = @('data', 'vector_db' | Where-Object { Test-Path (Join-Path $live.Folder $_) })
if ($folders) { Invoke-Checked $tar (@('-cf', $archive, '-C', $live.Folder) + $folders) }
else { Write-Host 'No files have been stored yet.' }

if ($Verify) {
    Write-Step 'Restoring into a temporary database'
    $check = "restore_check_$($stamp.Replace('-', '_'))"
    Invoke-Sql $settings 'postgres' "CREATE DATABASE $check" | Out-Null
    try {
        Invoke-WithEnv @{ PGPASSWORD = $settings['LOCAL_PG_PASSWORD'] } {
            Invoke-Checked (Join-Path $bin 'pg_restore.exe') ($connect + @('--exit-on-error', '--no-owner', '-d', $check, $dump))
        }
        $count = 'SELECT (SELECT count(*) FROM users)::text || '' accounts, '' || (SELECT count(*) FROM healthcare_documents) || '' documents'''
        $before = Invoke-Sql $settings $live.Database $count
        $after = Invoke-Sql $settings $check $count
        if ($before -ne $after) { throw "The restored copy differs: $after instead of $before." }
        Write-Host "Restored: $after."
        if (Test-Path $archive) { Invoke-Checked $tar @('-tf', $archive) | Out-Null; Write-Host 'The file archive opens.' }
    } finally { Invoke-Sql $settings 'postgres' "DROP DATABASE $check" | Out-Null }
}
if ($CopyTo) {
    $copy = Join-Path $CopyTo "$Name-$stamp"
    New-Item -ItemType Directory -Force $copy | Out-Null
    Copy-Item (Join-Path $target '*') $copy
    Write-Host "Copied to $copy"
}
Write-Host "`nBackup in $target" -ForegroundColor Green
