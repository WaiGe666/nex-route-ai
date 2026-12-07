$ErrorActionPreference = 'Continue'
$log = 'D:\TIS\Project\RelayAgent\logs\gui.log'
if (Test-Path $log) { Remove-Item -LiteralPath $log -Force }

Write-Output '--- task ---'
try {
    Get-ScheduledTask -TaskName 'RelayExecAgentGUI' | Select-Object TaskName, State | Format-List
    Get-ScheduledTaskInfo -TaskName 'RelayExecAgentGUI' | Select-Object LastRunTime, LastTaskResult | Format-List
} catch { Write-Output "task query failed: $($_.Exception.Message)" }

Write-Output '--- direct run (session 0, window invisible) ---'
$p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c D:\TIS\Project\RelayAgent\AgentManager.bat' -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 7
Write-Output '--- gui.log ---'
if (Test-Path $log) { Get-Content $log -Tail 30 } else { Write-Output 'no gui.log' }
Write-Output '--- python windows ---'
Get-Process python -ErrorAction SilentlyContinue | Select-Object Id, MainWindowTitle
cmd /c "taskkill /F /T /PID $($p.Id) >nul 2>&1"
