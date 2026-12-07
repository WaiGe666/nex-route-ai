$exe = 'D:\TIS\Project\RelayAgent\RelayAgentManager.exe'
$ws = New-Object -ComObject WScript.Shell
$lnk = 'C:\Users\Administrator\Desktop\RelayExec Agent.lnk'
$sc = $ws.CreateShortcut($lnk)
$sc.TargetPath = $exe
$sc.WorkingDirectory = 'D:\TIS\Project\RelayAgent'
$sc.Description = 'RelayExec Agent Manager'
$sc.Save()
Write-Output "shortcut -> $exe"

try { Unregister-ScheduledTask -TaskName 'RelayExecAgentGUI' -Confirm:$false -ErrorAction Stop } catch { }
$action = New-ScheduledTaskAction -Execute $exe
$principal = New-ScheduledTaskPrincipal -UserId 'Administrator' -LogonType Interactive
Register-ScheduledTask -TaskName 'RelayExecAgentGUI' -Action $action -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName 'RelayExecAgentGUI'
Start-Sleep -Seconds 6
Get-Process RelayAgentManager -ErrorAction SilentlyContinue | Select-Object Id, SessionId, MainWindowTitle
