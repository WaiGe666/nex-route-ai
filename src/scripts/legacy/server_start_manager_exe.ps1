$root = 'D:\TIS\Project\RelayAgent'
$cfgDir = Join-Path $root 'config'
New-Item -ItemType Directory -Path $cfgDir -Force | Out-Null
$srcCfg = Join-Path $root 'relay_agent\config\agent_config.json'
if (Test-Path $srcCfg) {
    Copy-Item -Path $srcCfg -Destination (Join-Path $cfgDir 'agent_config.json') -Force
    Write-Output 'config copied'
}
$exe = Join-Path $root 'RelayAgentManager.exe'
try { Unregister-ScheduledTask -TaskName 'RelayExecAgentGUI' -Confirm:$false -ErrorAction Stop } catch { }
$action = New-ScheduledTaskAction -Execute $exe
$principal = New-ScheduledTaskPrincipal -UserId 'Administrator' -LogonType Interactive
Register-ScheduledTask -TaskName 'RelayExecAgentGUI' -Action $action -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName 'RelayExecAgentGUI'
Start-Sleep -Seconds 12
Get-Process RelayAgentManager -ErrorAction SilentlyContinue |
    Select-Object Id, SessionId, MainWindowHandle, MainWindowTitle | Format-List
