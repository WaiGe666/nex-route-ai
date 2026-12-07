$root = Split-Path -Parent $PSScriptRoot
$python = 'D:\TIS\Software\Python\python.exe'
$serviceDir = 'D:\TIS\Project\RelayAgent'
$logDir = 'D:\TIS\Logs\RelayAgent'
$xml = Join-Path $root 'scripts\TIS_RelayAgent.xml'
& (Join-Path $root 'scripts\new-service-xml.ps1') -ServiceName 'TIS_RelayAgent' -PythonExe $python -Script (Join-Path $serviceDir 'scripts\run_agent.py') -WorkDir $serviceDir -LogDir $logDir -OutFile $xml
Write-Host 'Next: copy workspace to D:\TIS\Project\RelayAgent, put WinSW.exe beside the XML, then run:'
Write-Host '  WinSW.exe install TIS_RelayAgent.xml'
Write-Host '  WinSW.exe start TIS_RelayAgent'
