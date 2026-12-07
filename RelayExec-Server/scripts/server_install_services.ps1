param(
    [string]$SrcDir = 'D:\TIS\Project\RelayExec_verify',
    [string]$RelayDir = 'D:\TIS\Project\Relay',
    [string]$AgentDir = 'D:\TIS\Project\RelayAgent',
    [string]$PythonExe = 'D:\TIS\Software\Python\python.exe',
    [string]$WinswTemplate = 'D:\TIS\Software\Nginx\nginx-service.exe'
)

$ErrorActionPreference = 'Stop'
$utf8 = New-Object System.Text.UTF8Encoding($false)

function Write-Utf8([string]$path, [string]$content) {
    New-Item -ItemType Directory -Path (Split-Path -Parent $path) -Force | Out-Null
    [IO.File]::WriteAllText($path, $content, $utf8)
}

function Ensure-Dir([string]$path) {
    New-Item -ItemType Directory -Path $path -Force | Out-Null
}

Write-Output '=== RelayExec service install ==='
if (-not (Test-Path $SrcDir)) { throw "source not found: $SrcDir" }
if (-not (Test-Path $PythonExe)) { throw "python not found: $PythonExe" }
if (-not (Test-Path $WinswTemplate)) { throw "winsw template not found: $WinswTemplate" }

foreach ($dir in @($RelayDir, $AgentDir)) {
    Ensure-Dir $dir
    Copy-Item -Path (Join-Path $SrcDir '*') -Destination $dir -Recurse -Force
    Write-Output "copied -> $dir"
}

$agentSecret = ''
$localToken = ''
$serverYaml = Join-Path $RelayDir 'relay_server\data\servers.yaml'
if (Test-Path $serverYaml) {
    $m = [regex]::Match([IO.File]::ReadAllText($serverYaml), 'agentSecret:\s*(\S+)')
    if ($m.Success) { $agentSecret = $m.Groups[1].Value }
}
$agentCfg = Join-Path $RelayDir 'relay_agent\config\agent_config.json'
if (Test-Path $agentCfg) {
    $m = [regex]::Match([IO.File]::ReadAllText($agentCfg), '"localToken"\s*:\s*"([^"]+)"')
    if ($m.Success) { $localToken = $m.Groups[1].Value }
}
if (-not $agentSecret -or $agentSecret -eq 'test-secret') {
    $agentSecret = [guid]::NewGuid().ToString('N')
}
if (-not $localToken -or $localToken -eq 'change-me-local') {
    $localToken = [guid]::NewGuid().ToString('N')
}

foreach ($dir in @($RelayDir, $AgentDir)) {
    foreach ($name in @('servers.yaml', 'clients.yaml')) {
        $p = Join-Path $dir "relay_server\data\$name"
        if (Test-Path $p) {
            $c = [IO.File]::ReadAllText($p).Replace('test-secret', $agentSecret)
            Write-Utf8 $p $c
        }
    }
    $cfg = Join-Path $dir 'relay_agent\config\agent_config.json'
    if (Test-Path $cfg) {
        $c = [IO.File]::ReadAllText($cfg).Replace('test-secret', $agentSecret).Replace('change-me-local', $localToken)
        Write-Utf8 $cfg $c
    }
}

$relayCfg = Join-Path $RelayDir 'relay_server\data\relay.yaml'
$c = [IO.File]::ReadAllText($relayCfg).Replace('host: 127.0.0.1', 'host: 0.0.0.0')
Write-Utf8 $relayCfg $c

$relayRunner = Join-Path $RelayDir 'scripts\run_server.py'
$c = [IO.File]::ReadAllText($relayRunner).Replace('"127.0.0.1"', '"0.0.0.0"')
Write-Utf8 $relayRunner $c

Copy-Item -Path $WinswTemplate -Destination (Join-Path $RelayDir 'RelayService.exe') -Force
Copy-Item -Path $WinswTemplate -Destination (Join-Path $AgentDir 'RelayAgentService.exe') -Force

& (Join-Path $RelayDir 'scripts\new-service-xml.ps1') -ServiceName 'TIS_Relay' -PythonExe $PythonExe -Script (Join-Path $RelayDir 'scripts\run_server.py') -WorkDir $RelayDir -LogDir (Join-Path $RelayDir 'logs') -OutFile (Join-Path $RelayDir 'RelayService.xml')
& (Join-Path $AgentDir 'scripts\new-service-xml.ps1') -ServiceName 'TIS_RelayAgent' -PythonExe $PythonExe -Script (Join-Path $AgentDir 'scripts\run_agent.py') -WorkDir $AgentDir -LogDir (Join-Path $AgentDir 'logs') -OutFile (Join-Path $AgentDir 'RelayAgentService.xml')

$ErrorActionPreference = 'Continue'
Push-Location $RelayDir
try {
    cmd /c ".\RelayService.exe stop >nul 2>&1"
    cmd /c "sc query TIS_Relay >nul 2>&1"
    if ($LASTEXITCODE -eq 0) { cmd /c ".\RelayService.exe uninstall >nul 2>&1" }
    cmd /c ".\RelayService.exe install"
    if ($LASTEXITCODE -ne 0) { throw 'relay service install failed' }
    cmd /c ".\RelayService.exe start"
} finally { Pop-Location }

Push-Location $AgentDir
try {
    cmd /c ".\RelayAgentService.exe stop >nul 2>&1"
    cmd /c "sc query TIS_RelayAgent >nul 2>&1"
    if ($LASTEXITCODE -eq 0) { cmd /c ".\RelayAgentService.exe uninstall >nul 2>&1" }
    cmd /c ".\RelayAgentService.exe install"
    if ($LASTEXITCODE -ne 0) { throw 'agent service install failed' }
    cmd /c ".\RelayAgentService.exe start"
} finally { Pop-Location }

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
sc.exe query TIS_Relay | Out-Null
sc.exe query TIS_RelayAgent | Out-Null
Write-Output "AGENT_SECRET=$agentSecret"
Write-Output "LOCAL_TOKEN=$localToken"
if ($healthy) { exit 0 } else { exit 1 }
