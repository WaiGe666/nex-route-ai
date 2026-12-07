$root = Split-Path -Parent $PSScriptRoot
$python = 'D:\TIS\Software\Python\python.exe'
$serviceDir = 'D:\TIS\Project\Relay'
$logDir = 'D:\TIS\Logs\Relay'
$xml = Join-Path $root 'scripts\TIS_Relay.xml'
& (Join-Path $root 'scripts\new-service-xml.ps1') -ServiceName 'TIS_Relay' -PythonExe $python -Script (Join-Path $serviceDir 'scripts\run_server.py') -WorkDir $serviceDir -LogDir $logDir -OutFile $xml
Write-Host 'Next: copy workspace to D:\TIS\Project\Relay, put WinSW.exe beside the XML, then run:'
Write-Host '  WinSW.exe install TIS_Relay.xml'
Write-Host '  WinSW.exe start TIS_Relay'
