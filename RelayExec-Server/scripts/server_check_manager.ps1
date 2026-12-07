Get-Process RelayAgentManager -ErrorAction SilentlyContinue |
    Select-Object Id, SessionId, StartTime | Format-List
Write-Output '--- task ---'
try { Get-ScheduledTask -TaskName 'RelayExecAgentGUI' | Select-Object State | Format-List } catch { 'no task' }
