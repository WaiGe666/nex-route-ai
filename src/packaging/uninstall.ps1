<#
RelayExec uninstall helper.
Called by the Setup uninstaller (and can be run by hand) to stop and remove
the scheduled task / Windows service and any running process before files
are deleted.

Usage:
  powershell -ExecutionPolicy Bypass -File uninstall.ps1 -Mode relay
  powershell -ExecutionPolicy Bypass -File uninstall.ps1 -Mode agent
#>
param(
    [ValidateSet("relay", "agent")]
    [string]$Mode = "relay",
    [switch]$KeepData
)

$ErrorActionPreference = "Continue"
$packagingDir = Split-Path -Parent $PSCommandPath
$installDir = Split-Path -Parent $packagingDir

if ($Mode -eq "relay") {
    $taskName = "TIS_Relay"
    $serviceName = "TIS_Relay"
    $serviceBin = "RelayService.exe"
    $processHint = "run_server.py"
} else {
    $taskName = "TIS_RelayAgent"
    $serviceName = "TIS_RelayAgent"
    $serviceBin = "RelayAgentService.exe"
    $processHint = "run_agent.py"
}

Write-Host "[uninstall] mode=$Mode dir=$installDir"

# 1) scheduled task (fallback install path)
schtasks /end /tn $taskName 2>$null | Out-Null
schtasks /delete /tn $taskName /f 2>$null | Out-Null

# 2) Windows service via WinSW (preferred install path)
$svc = Get-Service $serviceName -ErrorAction SilentlyContinue
$bin = Join-Path $installDir $serviceBin
if ($svc) {
    Stop-Service $serviceName -Force -ErrorAction SilentlyContinue
    if (Test-Path $bin) {
        & $bin stop 2>$null | Out-Null
        & $bin uninstall 2>$null | Out-Null
    } else {
        sc.exe delete $serviceName 2>$null | Out-Null
    }
}

# 3) any process still running from this install directory
Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -and $_.CommandLine -like "*$processHint*" -and $_.CommandLine -like "*$installDir*" } |
    ForEach-Object {
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        Write-Host "[uninstall] stopped pid $($_.ProcessId)"
    }

# 4) logs and temp files
Remove-Item (Join-Path $installDir "logs") -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $installDir "tmp") -Recurse -Force -ErrorAction SilentlyContinue

# 5) runtime config is kept on purpose (so a reinstall keeps keys/permissions)
$dataDir = if ($Mode -eq "relay") { Join-Path $installDir "relay_server\data" } else { Join-Path $installDir "relay_agent\config" }
if (Test-Path $dataDir) {
    Write-Host "[uninstall] runtime config kept at $dataDir"
    Write-Host "[uninstall] delete that folder manually if you want a fully clean uninstall"
}

Write-Host "[uninstall] done"
