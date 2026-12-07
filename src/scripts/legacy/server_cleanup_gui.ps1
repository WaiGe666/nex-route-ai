Get-Process -Id 14156 -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
try { Unregister-ScheduledTask -TaskName 'RelayExecAgentGUI' -Confirm:$false -ErrorAction Stop } catch { }
Write-Output '--- sessions ---'
query session
Write-Output '--- shortcut ---'
$lnk = 'C:\Users\Administrator\Desktop\RelayExec Agent.lnk'
if (Test-Path $lnk) { Write-Output "OK $lnk" } else { Write-Output "MISSING $lnk" }
Write-Output '--- gui processes ---'
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like '*run_gui.py*' } | Select-Object ProcessId, SessionId
