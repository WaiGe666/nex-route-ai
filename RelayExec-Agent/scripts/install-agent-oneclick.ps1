param(
    [string]$RelayUrl = "ws://127.0.0.1:10100/ws/agent",
    [string]$ServerId = "srv-001",
    [string]$AgentSecret = "test-secret",
    [string]$InstallDir = "D:\TIS\Project\RelayAgent",
    [string]$PythonDir = "D:\TIS\Software\Python",
    [switch]$AutoInstallPython,
    [switch]$ForceDeps,
    [switch]$WithGui,
    [switch]$NoService,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$logFile = Join-Path $env:TEMP 'relay-agent-install.log'

function Write-Log([string]$msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg
    Write-Host $line
    Add-Content -Path $logFile -Value $line -Encoding UTF8
}

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = New-Object Security.Principal.WindowsPrincipal($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Test-PythonVersion([string]$version) {
    $parts = $version.Split('.')
    if ([int]$parts[0] -gt 3) { return $true }
    return ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 10)
}

function Get-PythonExe {
    $candidates = @()
    $local = Join-Path $PythonDir 'python.exe'
    if (Test-Path $local) { $candidates += $local }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { $candidates += $cmd.Source }
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) { $candidates += $py.Source }
    foreach ($exe in $candidates) {
        try {
            $cmdArgs = @('-c', 'import sys;print(sys.version_info.major,sys.version_info.minor)')
            $out = (& $exe @cmdArgs 2>$null) | Select-Object -First 1
            if ($LASTEXITCODE -eq 0 -and $out) {
                $parts = ($out -split '\s+') | Where-Object { $_ }
                if ($parts.Count -ge 2) {
                    return [pscustomobject]@{ Path = $exe; Version = ("{0}.{1}" -f $parts[0], $parts[1]) }
                }
            }
        } catch { }
    }
    return $null
}

function Install-Python {
    $url = 'https://registry.npmmirror.com/-/binary/python/3.12.10/python-3.12.10-amd64.exe'
    $out = Join-Path $env:TEMP 'python-3.12.10-amd64.exe'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Write-Log "downloading python from $url"
    Invoke-WebRequest -Uri $url -OutFile $out -UseBasicParsing
    Write-Log "installing python to $PythonDir"
    $args = "/quiet InstallAllUsers=1 PrependPath=1 Include_pip=1 TargetDir=`"$PythonDir`""
    Start-Process -FilePath $out -ArgumentList $args -Wait
}

function New-AgentConfig([string]$path) {
    $cfg = [ordered]@{
        relayUrl           = $RelayUrl
        serverId           = $ServerId
        agentSecret        = $AgentSecret
        localApiHost       = '127.0.0.1'
        localApiPort       = 10101
        localToken         = ([guid]::NewGuid().ToString('N'))
        pythonPath         = ''
        maxConcurrency     = 4
        perClientConcurrency = 2
        queueSize          = 20
        pathAllow          = @('D:\TIS', 'D:\Relay')
        switches           = [ordered]@{
            enableAgent        = $true
            enableShellExec    = $true
            enablePythonExec   = $true
            enableFileUpload   = $true
            enableFileDownload = $true
            enableFileDelete   = $false
            enableSystemOp     = $false
        }
        whitelistEnabled   = $false
        whitelist          = @()
    }
    $cfg | ConvertTo-Json -Depth 8 | Set-Content -Path $path -Encoding UTF8
    return $cfg
}

Write-Log '=== RelayExec Agent one-click installer ==='
Write-Log "install dir: $InstallDir"
Write-Log "relay url : $RelayUrl"

# 1. OS check
$build = [Environment]::OSVersion.Version.Build
Write-Log "os build: $build"
if ($build -lt 14393) { throw 'Windows Server 2016 or later is required.' }

# 2. Admin check
$isAdmin = Test-Admin
Write-Log "administrator: $isAdmin"
if (-not $isAdmin -and -not $DryRun -and -not $NoService) {
    throw 'Please run PowerShell as Administrator, or use -NoService.'
}

# 3. Python check
$py = Get-PythonExe
if (-not $py) {
    Write-Log 'python not found.'
    if ($AutoInstallPython -and -not $DryRun) {
        Install-Python
        $py = Get-PythonExe
    } else {
        Write-Log 'Use -AutoInstallPython, or install Python 3.12 manually to the path above.'
        if ($DryRun) { Write-Log 'dry-run: skip python installation.' }
        else { throw 'Python 3.12 is required.' }
    }
}
if ($py -and -not (Test-PythonVersion $py.Version)) {
    throw "Python $($py.Version) is too old, 3.10+ required."
}
if ($py) { Write-Log "python: $($py.Path) ($($py.Version))" }

if ($DryRun) {
    Write-Log 'dry-run: environment check finished, no file changed.'
    exit 0
}

# 4. Copy files
$source = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path (Join-Path $source 'relay_agent'))) {
    throw "package root not found: $source"
}
New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
foreach ($item in @('relay_agent', 'shared', 'scripts', 'requirements.txt')) {
    Copy-Item -Path (Join-Path $source $item) -Destination $InstallDir -Recurse -Force
}
Write-Log "files copied to $InstallDir"

# 5. Dependencies
$pythonExe = $py.Path
$deps = Join-Path $InstallDir '.deps'
if ($ForceDeps -or -not (Test-Path (Join-Path $deps 'fastapi'))) {
    Write-Log 'installing python dependencies'
    $req = Join-Path $InstallDir 'requirements.txt'
    & $pythonExe -m pip install --disable-pip-version-check --target $deps -i https://pypi.tuna.tsinghua.edu.cn/simple -r $req
    if ($LASTEXITCODE -ne 0) { throw 'pip install failed.' }
    if ($WithGui) {
        $guiReq = Join-Path $InstallDir 'requirements-gui.txt'
        & $pythonExe -m pip install --disable-pip-version-check --target $deps -i https://pypi.tuna.tsinghua.edu.cn/simple -r $guiReq
        if ($LASTEXITCODE -ne 0) { throw 'PyQt5 install failed.' }
    }
} else {
    Write-Log 'dependencies already present.'
}

# 6. Config
$cfgPath = Join-Path $InstallDir 'relay_agent\config\agent_config.json'
if (Test-Path $cfgPath) {
    $cfg = Get-Content -Path $cfgPath -Raw | ConvertFrom-Json
    $cfg.relayUrl = $RelayUrl
    if ($ServerId) { $cfg.serverId = $ServerId }
    if ($AgentSecret) { $cfg.agentSecret = $AgentSecret }
    if (-not $cfg.pythonPath) { $cfg.pythonPath = $pythonExe }
    $cfg | ConvertTo-Json -Depth 8 | Set-Content -Path $cfgPath -Encoding UTF8
    Write-Log 'existing config updated.'
} else {
    $cfg = New-AgentConfig $cfgPath
    Write-Log 'new config created.'
}
$cfg.pythonPath = $pythonExe
$cfg | ConvertTo-Json -Depth 8 | Set-Content -Path $cfgPath -Encoding UTF8
$token = $cfg.localToken

# 7. Service or scheduled task
if (-not $NoService) {
    $winsw = Get-ChildItem -Path $source, $InstallDir -Filter 'WinSW.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($winsw) {
        Copy-Item -Path $winsw.FullName -Destination (Join-Path $InstallDir 'WinSW.exe') -Force
        $xml = Join-Path $InstallDir 'TIS_RelayAgent.xml'
        & (Join-Path $InstallDir 'scripts\new-service-xml.ps1') -ServiceName 'TIS_RelayAgent' -PythonExe $pythonExe -Script (Join-Path $InstallDir 'scripts\run_agent.py') -WorkDir $InstallDir -LogDir (Join-Path $InstallDir 'logs') -OutFile $xml
        Push-Location $InstallDir
        try {
            & .\WinSW.exe stop TIS_RelayAgent.xml 2>$null
            & .\WinSW.exe install TIS_RelayAgent.xml
            & .\WinSW.exe start TIS_RelayAgent.xml
        } finally {
            Pop-Location
        }
        Write-Log 'windows service TIS_RelayAgent installed and started.'
    } else {
        $bat = Join-Path $InstallDir 'start-agent.bat'
        $content = "@echo off`r`n`"$pythonExe`" `"$InstallDir\scripts\run_agent.py`""
        Set-Content -Path $bat -Value $content -Encoding ASCII
        schtasks /create /tn 'TIS_RelayAgent' /tr "`"$bat`"" /sc onstart /ru SYSTEM /rl HIGHEST /f | Out-Null
        schtasks /run /tn 'TIS_RelayAgent' | Out-Null
        Write-Log 'WinSW.exe not found, scheduled task TIS_RelayAgent created instead.'
    }
} else {
    Write-Log 'service installation skipped by -NoService.'
}

# 8. Verify local api
Start-Sleep -Seconds 4
try {
    $headers = @{ 'X-Local-Token' = $token }
    $status = Invoke-RestMethod -Uri 'http://127.0.0.1:10101/status' -Headers $headers -TimeoutSec 5
    Write-Log ("agent local api ok: connected={0} serverId={1}" -f $status.connected, $status.serverId)
} catch {
    Write-Log "warn: local api not reachable yet: $($_.Exception.Message)"
}

Write-Log 'install finished.'
Write-Log "log file: $logFile"
Write-Host ''
Write-Host 'Next: check relay list_servers for online status.'
