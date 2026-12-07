Write-Output '--- active sessions ---'
query user
$action = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c D:\TIS\Project\RelayAgent\AgentManager.bat'
$principal = New-ScheduledTaskPrincipal -UserId 'Administrator' -LogonType Interactive
Register-ScheduledTask -TaskName 'RelayExecAgentGUI' -Action $action -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName 'RelayExecAgentGUI'
Start-Sleep -Seconds 4
$w = Get-Process python -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle }
if ($w) {
    $w | Select-Object Id, MainWindowTitle
} else {
    Write-Output 'NO_WINDOW: 请在远程桌面中双击桌面的 RelayExec Agent 快捷方式'
}
