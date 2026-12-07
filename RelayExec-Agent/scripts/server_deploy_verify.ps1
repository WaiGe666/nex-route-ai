param(
    [Parameter(Mandatory = $true)][string]$ZipPath,
    [string]$DestDir = 'D:\TIS\Project\RelayExec_verify',
    [switch]$KeepRunning
)

$ErrorActionPreference = 'Stop'
$py = 'D:\TIS\Software\Python\python.exe'
if (-not (Test-Path $py)) { $py = 'python' }
Write-Output "python: $py"

New-Item -ItemType Directory -Path $DestDir -Force | Out-Null
Expand-Archive -LiteralPath $ZipPath -DestinationPath $DestDir -Force
Write-Output "extracted: $DestDir"

$deps = Join-Path $DestDir '.deps'
if (-not (Test-Path (Join-Path $deps 'fastapi'))) {
    Write-Output 'installing dependencies ...'
    & $py -m pip install --disable-pip-version-check --target $deps -i https://pypi.tuna.tsinghua.edu.cn/simple -r (Join-Path $DestDir 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }
}
Write-Output 'dependencies ready'

$relay = Start-Process -FilePath $py -ArgumentList "`"$DestDir\scripts\run_server.py`"" -WorkingDirectory $DestDir -WindowStyle Hidden -PassThru
$healthy = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    try {
        $r = Invoke-WebRequest -Uri 'http://127.0.0.1:10100/healthz' -UseBasicParsing -TimeoutSec 2
        if ($r.StatusCode -eq 200) { $healthy = $true; break }
    } catch { }
}
if (-not $healthy) {
    Stop-Process -Id $relay.Id -Force -ErrorAction SilentlyContinue
    throw 'relay health check failed'
}
Write-Output 'relay healthz ok'

$agent = Start-Process -FilePath $py -ArgumentList "`"$DestDir\scripts\run_agent.py`"" -WorkingDirectory $DestDir -WindowStyle Hidden -PassThru
Start-Sleep -Seconds 6

& $py (Join-Path $DestDir 'tools\e2e\verify_existing.py')
$code = $LASTEXITCODE

if (-not $KeepRunning) {
    Stop-Process -Id $agent.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $relay.Id -Force -ErrorAction SilentlyContinue
    Write-Output 'processes stopped'
} else {
    Write-Output "kept running: relay=$($relay.Id) agent=$($agent.Id)"
}
exit $code
