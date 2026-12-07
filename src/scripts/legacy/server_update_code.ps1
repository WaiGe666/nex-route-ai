param(
    [string]$SrcDir = 'D:\TIS\Project\RelayExec_verify',
    [string]$RelayDir = 'D:\TIS\Project\Relay',
    [string]$AgentDir = 'D:\TIS\Project\RelayAgent',
    [string]$PythonExe = 'D:\TIS\Software\Python\python.exe'
)

$ErrorActionPreference = 'Stop'
$utf8 = New-Object System.Text.UTF8Encoding($false)

function Write-Utf8([string]$path, [string]$content) {
    [IO.File]::WriteAllText($path, $content, $utf8)
}

function Update-Code([string]$dest) {
    foreach ($d in @('relay_server\app', 'relay_server\security', 'relay_server\audit', 'relay_server\web',
                     'shared', 'relay_agent\agent_core', 'relay_agent\agent_gui', 'tools')) {
        $src = Join-Path $SrcDir $d
        if (-not (Test-Path $src)) { continue }
        $target = Join-Path $dest $d
        New-Item -ItemType Directory -Path $target -Force | Out-Null
        Copy-Item -Path (Join-Path $src '*') -Destination $target -Recurse -Force
    }
    Copy-Item -Path (Join-Path $SrcDir 'relay_server\config\loader.py') -Destination (Join-Path $dest 'relay_server\config\loader.py') -Force
    foreach ($f in @('run_server.py', 'run_agent.py', 'set_admin_password.py')) {
        $src = Join-Path $SrcDir "scripts\$f"
        if (Test-Path $src) { Copy-Item -Path $src -Destination (Join-Path $dest "scripts\$f") -Force }
    }
    foreach ($f in @('requirements.txt', 'requirements-gui.txt')) {
        $src = Join-Path $SrcDir $f
        if (Test-Path $src) { Copy-Item -Path $src -Destination (Join-Path $dest $f) -Force }
    }
}

Write-Output '=== update code ==='
Update-Code $RelayDir
Update-Code $AgentDir
$relayRunner = Join-Path $RelayDir 'scripts\run_server.py'
Write-Utf8 $relayRunner ([IO.File]::ReadAllText($relayRunner).Replace('"127.0.0.1"', '"0.0.0.0"'))
Write-Output 'code updated'

$adminPw = [guid]::NewGuid().ToString('N').Substring(0, 16)
$env:PYTHONPATH = "$RelayDir;$RelayDir\.deps"
& $PythonExe (Join-Path $RelayDir 'scripts\set_admin_password.py') (Join-Path $RelayDir 'relay_server\data\relay.yaml') $adminPw | Out-Null
Write-Output "ADMIN_PASSWORD=$adminPw"

foreach ($pair in @(@($RelayDir, 'RelayService.exe'), @($AgentDir, 'RelayAgentService.exe'))) {
    Push-Location $pair[0]
    try {
        cmd /c ".\$($pair[1]) stop >nul 2>&1"
        Start-Sleep -Seconds 2
        cmd /c ".\$($pair[1]) start >nul 2>&1"
    } finally { Pop-Location }
}
Start-Sleep -Seconds 8

$healthy = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $r = Invoke-WebRequest -Uri 'http://127.0.0.1:10100/healthz' -UseBasicParsing -TimeoutSec 2
        if ($r.StatusCode -eq 200) { $healthy = $true; break }
    } catch { }
    Start-Sleep -Seconds 1
}
Write-Output "relay healthz: $healthy"
$headers = @{ 'X-Local-Token' = (Get-Content -Raw (Join-Path $AgentDir 'relay_agent\config\agent_config.json') | ConvertFrom-Json).localToken }
try {
    $st = Invoke-RestMethod -Uri 'http://127.0.0.1:10101/status' -Headers $headers -TimeoutSec 5
    Write-Output "agent connected: $($st.connected)"
} catch {
    Write-Output "agent status check failed: $($_.Exception.Message)"
}
if ($healthy) { exit 0 } else { exit 1 }
