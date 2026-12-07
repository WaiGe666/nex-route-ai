$action = New-ScheduledTaskAction -Execute 'D:\TIS\Software\Python\python.exe' -Argument '"D:\TIS\Project\RelayAgent\scripts\run_gui.py"'
$principal = New-ScheduledTaskPrincipal -UserId 'Administrator' -LogonType Interactive
Register-ScheduledTask -TaskName 'RelayExecAgentGUI' -Action $action -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName 'RelayExecAgentGUI'
Start-Sleep -Seconds 5
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -like '*run_gui.py*' } |
    Select-Object ProcessId, SessionId | Format-List
