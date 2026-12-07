param(
    [string]$InstallDir = "D:\TIS\Project\RelayAgent"
)

$ErrorActionPreference = 'Continue'

Write-Host 'Stopping and removing TIS_RelayAgent ...'

$winsw = Join-Path $InstallDir 'WinSW.exe'
$xml = Join-Path $InstallDir 'TIS_RelayAgent.xml'
if ((Test-Path $winsw) -and (Test-Path $xml)) {
    Push-Location $InstallDir
    try {
        & .\WinSW.exe stop TIS_RelayAgent.xml 2>$null
        & .\WinSW.exe uninstall TIS_RelayAgent.xml 2>$null
    } finally {
        Pop-Location
    }
    Write-Host 'WinSW service removed.'
}

$task = schtasks /query /tn 'TIS_RelayAgent' 2>$null
if ($LASTEXITCODE -eq 0) {
    schtasks /delete /tn 'TIS_RelayAgent' /f | Out-Null
    Write-Host 'Scheduled task removed.'
}

Write-Host 'Done. Program files are kept on disk for manual review:'
Write-Host "  $InstallDir"
