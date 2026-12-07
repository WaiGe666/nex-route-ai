param(
    [string]$Python = "python",
    [switch]$NoGui,
    [switch]$KeepRunning
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path (Join-Path $root ".deps\fastapi"))) {
    Write-Warning "dependencies missing: python -m pip install --target .deps -r requirements.txt"
}

function Wait-Health([int]$seconds = 30) {
    for ($i = 0; $i -lt $seconds; $i++) {
        try {
            $r = Invoke-WebRequest "http://127.0.0.1:10100/healthz" -UseBasicParsing -TimeoutSec 2
            if ($r.StatusCode -eq 200) { return $true }
        } catch { }
        Start-Sleep -Seconds 1
    }
    return $false
}

$relay = Start-Process $Python -ArgumentList "scripts\run_server.py" -PassThru -WindowStyle Hidden
if (-not (Wait-Health)) {
    Stop-Process -Id $relay.Id -Force -ErrorAction SilentlyContinue
    throw "relay did not become healthy, check relay_server\logs\relay\relay.log"
}
Write-Host "relay started, pid=$($relay.Id)"

$agent = Start-Process $Python -ArgumentList "scripts\run_agent.py" -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 4
Write-Host "agent started, pid=$($agent.Id)"
Write-Host "panel:  http://127.0.0.1:10100/admin/"
Write-Host "health: $((Invoke-WebRequest 'http://127.0.0.1:10100/healthz' -UseBasicParsing).Content)"

if (-not $NoGui) {
    try {
        $gui = Start-Process $Python -ArgumentList "scripts\run_gui.py" -PassThru
        Write-Host "gui started, pid=$($gui.Id)"
    } catch {
        Write-Warning "gui failed to start (PyQt5 installed?). continuing without gui."
    }
}

if ($KeepRunning) {
    Write-Host "running in background; stop with: Stop-Process -Id $($relay.Id),$($agent.Id) -Force"
    exit 0
}

Write-Host "press Ctrl+C to stop the stack"
try {
    while ($true) { Start-Sleep -Seconds 5 }
} finally {
    Stop-Process -Id $agent.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $relay.Id -Force -ErrorAction SilentlyContinue
    Write-Host "stack stopped"
}
