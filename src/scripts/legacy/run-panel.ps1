$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$relay = Start-Process python -ArgumentList "scripts\run_server.py" -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 3
$agent = Start-Process python -ArgumentList "scripts\run_agent.py" -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 3
Start-Process "http://127.0.0.1:10100/admin/"
Write-Output "panel: http://127.0.0.1:10100/admin/"
Write-Output "login: admin / relay-admin-2026"
Write-Output ("relay=" + $relay.Id + " agent=" + $agent.Id)

Wait-Process -Id $relay.Id, $agent.Id
