<# Takes the live copy off the internet and stops it. PostgreSQL is left running. #>
param([string]$Name = 'live')
. (Join-Path $PSScriptRoot 'live-common.ps1')
$live = Get-Live $Name
$settings = Read-LiveSettings $live
$tailscale = Find-Tailscale
# Unpublish first, so visitors never reach a half-stopped copy.
if ($tailscale -and $settings['FRONTEND_ORIGIN'].StartsWith('https://')) {
    & $tailscale funnel --https=443 off
    if ($LASTEXITCODE -eq 0) { Write-Host 'Unpublished.' }
}
foreach ($server in 'web', 'api') {
    $file = Join-Path $live.Run "$server.pid"
    $id = Get-ServerId $file
    if ($id) { Stop-Tree $id; Write-Host "Stopped $server." }
    Remove-Item $file -Force -ErrorAction SilentlyContinue
}
