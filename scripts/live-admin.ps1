<# Creates an administrator in the live database. You type the password; it is not stored in any file. #>
param([string]$Name = 'live')
. (Join-Path $PSScriptRoot 'live-common.ps1')
$live = Get-Live $Name
$settings = Get-LiveEnv $live
Start-LocalPostgres
Invoke-WithEnv $settings { Invoke-Checked $Python @((Join-Path $Root 'backend\scripts\create_admin.py')) }
