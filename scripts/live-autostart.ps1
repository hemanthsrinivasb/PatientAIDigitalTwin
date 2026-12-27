<# Starts the live copy each time you sign in to Windows. -Remove undoes it. #>
param([string]$Name = 'live', [switch]$Remove)
. (Join-Path $PSScriptRoot 'live-common.ps1')
$live = Get-Live $Name
$task = "Meridian $Name"
if ($Remove) {
    Unregister-ScheduledTask -TaskName $task -Confirm:$false
    Write-Host "Removed the '$task' task."
    return
}
Read-LiveSettings $live | Out-Null
$user = "$env:USERDOMAIN\$env:USERNAME"
$script = Join-Path $PSScriptRoot 'live-start.ps1'
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`" -Name $Name -SkipBuild"
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
# No time limit, and laptops keep it on battery.
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit 0 -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
Register-ScheduledTask -TaskName $task -Action $action -Trigger $trigger -Settings $settings -User $user -Force | Out-Null
Write-Host "'$task' will start at sign-in. It reuses the last build: run scripts\live-start.ps1 once after changes."
