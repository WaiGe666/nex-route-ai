Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Select-Object ProcessId, SessionId, CommandLine | Format-List
Write-Output '--- task state ---'
try { Get-ScheduledTask -TaskName 'RelayExecAgentGUI' | Select-Object State | Format-List } catch { 'no task' }
Write-Output '--- gui.log ---'
$log = 'D:\TIS\Project\RelayAgent\logs\gui.log'
if (Test-Path $log) { Get-Content $log -Tail 30 } else { Write-Output 'no gui.log' }
