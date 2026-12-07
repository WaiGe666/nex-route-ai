$ErrorActionPreference = 'Continue'
$logDir = 'D:\TIS\Project\RelayAgent\logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$bat = 'D:\TIS\Project\RelayAgent\AgentManager.bat'
$lines = @(
    '@echo off',
    'cd /d D:\TIS\Project\RelayAgent',
    'set QT_QPA_PLATFORM=windows',
    '"D:\TIS\Software\Python\python.exe" "D:\TIS\Project\RelayAgent\scripts\run_gui.py" >> "D:\TIS\Project\RelayAgent\logs\gui.log" 2>&1'
)
Set-Content -Path $bat -Value $lines -Encoding ASCII

$action = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c D:\TIS\Project\RelayAgent\AgentManager.bat'
$principal = New-ScheduledTaskPrincipal -UserId 'Administrator' -LogonType Interactive
Register-ScheduledTask -TaskName 'RelayExecAgentGUI' -Action $action -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName 'RelayExecAgentGUI'
Start-Sleep -Seconds 6

Write-Output '--- task info ---'
schtasks /query /tn RelayExecAgentGUI /v /fo list | Select-String -Pattern '状态|结果|运行'
Write-Output '--- windows ---'
Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle } | Select-Object Id, MainWindowTitle
Write-Output '--- gui.log ---'
if (Test-Path (Join-Path $logDir 'gui.log')) { Get-Content (Join-Path $logDir 'gui.log') -Tail 20 } else { 'no gui.log' }
