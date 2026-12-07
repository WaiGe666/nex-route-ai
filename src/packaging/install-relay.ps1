<#
RelayExec relay installer (MVP)
Installs the relay service on a Windows server.

Usage:
  powershell -ExecutionPolicy Bypass -File install-relay.ps1
  powershell -ExecutionPolicy Bypass -File install-relay.ps1 -InstallDir D:\TIS\Project\Relay -Port 10100
  powershell -ExecutionPolicy Bypass -File install-relay.ps1 -Unattended -AdminPassword "xxx" -EnrollSecret "yyy"

Parameters:
  -InstallDir     where to install (default D:\TIS\Project\Relay)
  -Port           listen port (default 10100)
  -AdminPassword  panel admin password (random if empty)
  -EnrollSecret   agent enrollment secret (random if empty)
  -PythonExe      python.exe path (auto-detect if empty)
  -WinswSource    WinSW.exe to copy (auto-detect if empty)
  -OpenFirewall   add a Windows Firewall rule for the port
  -NoService      do not register a Windows service; run in foreground
  -Unattended     no prompts; use defaults / parameters
#>
param(
    [string]$InstallDir = "D:\TIS\Project\Relay",
    [int]$Port = 10100,
    [string]$AdminPassword = "",
    [string]$EnrollSecret = "",
    [string]$PythonExe = "",
    [string]$WinswSource = "",
    [string]$DepsSource = "",
    [switch]$ReseedConfig,
    [switch]$Portable,
    [switch]$OpenFirewall,
    [switch]$NoService,
    [switch]$Unattended
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $PSCommandPath
$sourceDir = Split-Path -Parent $scriptDir

# 便携模式：包目录就是安装目录，所有临时文件也留在包内，不碰 C 盘
if ($Portable) {
    $InstallDir = $sourceDir
    $NoService = $true
    $env:TEMP = Join-Path $InstallDir ".temp"
    $env:TMP = $env:TEMP
    New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
}

function Write-Step([string]$text) { Write-Host ""; Write-Host "== $text" -ForegroundColor Cyan }
function Write-Ok([string]$text) { Write-Host "   OK   $text" -ForegroundColor Green }
function Write-Warn([string]$text) { Write-Host "   WARN $text" -ForegroundColor Yellow }
function Write-Fail([string]$text) { Write-Host "   FAIL $text" -ForegroundColor Red }

function New-Secret([int]$length = 24) {
    $chars = "abcdefghijkmnpqrstuvwxyz23456789"
    -join (1..$length | ForEach-Object { $chars[(Get-Random -Maximum $chars.Length)] })
}

function Get-Sha256([string]$text) {
    $bytes = [Text.Encoding]::UTF8.GetBytes($text)
    $hash = [Security.Cryptography.SHA256]::Create().ComputeHash($bytes)
    ([BitConverter]::ToString($hash)).Replace("-", "").ToLowerInvariant()
}

function Write-Utf8NoBom([string]$path, [string]$text) {
    [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding($false)))
}

function Copy-Project([string]$Source, [string]$Target, [string[]]$ExcludeDirs) {
    $rcArgs = @($Source, $Target, "/E", "/NFL", "/NDL", "/NJH", "/NJS", "/NP")
    foreach ($d in $ExcludeDirs) { $rcArgs += @("/XD", $d) }
    & robocopy @rcArgs
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed ($LASTEXITCODE): $Source" }
}

function Find-Python {
    if ($PythonExe -and (Test-Path $PythonExe)) { return $PythonExe }
    foreach ($candidate in @("D:\TIS\Software\Python\python.exe", "C:\Program Files\Python312\python.exe")) {
        if (Test-Path $candidate) { return $candidate }
    }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return ""
}

function Find-Winsw {
    if ($WinswSource -and (Test-Path $WinswSource)) { return $WinswSource }
    foreach ($candidate in @(
        (Join-Path $InstallDir "WinSW.exe"),
        "D:\TIS\Software\Nginx\nginx-service.exe",
        "C:\TIS\Software\Nginx\nginx-service.exe"
    )) {
        if (Test-Path $candidate) { return $candidate }
    }
    return ""
}

Write-Host "RelayExec relay installer" -ForegroundColor White
Write-Host "source: $sourceDir"
Write-Host "target: $InstallDir"

# ---------- 1. admin check ----------
Write-Step "1/7 checking permissions"
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    if ($NoService -and -not $OpenFirewall) {
        Write-Warn "not running as administrator; continuing because -NoService is set"
    } else {
        Write-Fail "please run PowerShell as Administrator (or add -NoService)"
        exit 1
    }
} else {
    Write-Ok "administrator"
}

# ---------- 2. python ----------
Write-Step "2/7 checking python"
$py = Find-Python
if (-not $py) {
    Write-Fail "python not found. Install Python 3.10+ or pass -PythonExe"
    exit 1
}
$ver = & $py -c "import sys;print('%d.%d' % sys.version_info[:2])"
Write-Ok "python $ver at $py"

# ---------- 3. prepare files ----------
Write-Step "3/7 preparing files"
if ($Portable) {
    Write-Ok "portable mode: files used in place, nothing is copied"
} else {
    New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
    foreach ($item in @("relay_server", "shared", "scripts")) {
        $src = Join-Path $sourceDir $item
        if (-not (Test-Path $src)) { Write-Fail "missing in package: $item"; exit 1 }
    }
    # 包内已剔除 data/logs/tests；用 Python copytree 合并复制，稳定且不覆盖线上配置
    $copyHelper = Join-Path $scriptDir "copy_tree.py"
    & $py $copyHelper (Join-Path $sourceDir "relay_server") (Join-Path $InstallDir "relay_server")
    if ($LASTEXITCODE -ne 0) { Write-Fail "copy relay_server failed"; exit 1 }
    & $py $copyHelper (Join-Path $sourceDir "shared") (Join-Path $InstallDir "shared")
    if ($LASTEXITCODE -ne 0) { Write-Fail "copy shared failed"; exit 1 }
    & $py $copyHelper (Join-Path $sourceDir "scripts") (Join-Path $InstallDir "scripts")
    if ($LASTEXITCODE -ne 0) { Write-Fail "copy scripts failed"; exit 1 }
    Copy-Item -Path (Join-Path $sourceDir "requirements.txt") -Destination (Join-Path $InstallDir "requirements.txt") -Force
    Write-Ok "files copied (runtime data preserved)"
}

# ---------- 4. dependencies ----------
Write-Step "4/7 installing dependencies"
$deps = Join-Path $InstallDir ".deps"
New-Item -ItemType Directory -Force -Path $deps | Out-Null
if ($DepsSource -and (Test-Path $DepsSource)) {
    Copy-Item (Join-Path $DepsSource "*") $deps -Recurse -Force
    Write-Ok "dependencies copied from $DepsSource"
} elseif (-not (Test-Path (Join-Path $deps "fastapi"))) {
    & $py -m pip install --disable-pip-version-check --no-cache-dir --target $deps `
        -i https://pypi.tuna.tsinghua.edu.cn/simple -r (Join-Path $InstallDir "requirements.txt")
    if ($LASTEXITCODE -ne 0) { Write-Fail "pip install failed"; exit 1 }
    Write-Ok "dependencies installed"
} else {
    Write-Ok "dependencies already present"
}

# ---------- 5. config ----------
Write-Step "5/7 writing configuration"
$dataDir = Join-Path $InstallDir "relay_server\data"
New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
$relayYaml = Join-Path $dataDir "relay.yaml"

if ((Test-Path $relayYaml) -and -not $ReseedConfig) {
    Write-Warn "existing relay.yaml kept (use -ReseedConfig to regenerate)"
} else {
    if (Test-Path $relayYaml) {
        Copy-Item $relayYaml "$relayYaml.bak-$(Get-Date -Format 'yyyyMMddHHmmss')" -Force
        Write-Warn "old relay.yaml backed up"
    }
    if (-not $Unattended) {
        if (-not $AdminPassword) {
            $AdminPassword = Read-Host "panel admin password (empty = random)"
        }
        if (-not $EnrollSecret) {
            $EnrollSecret = Read-Host "agent enrollment secret (empty = random)"
        }
    }
    if (-not $AdminPassword) { $AdminPassword = New-Secret 16 }
    if (-not $EnrollSecret) { $EnrollSecret = New-Secret 24 }
    $hash = Get-Sha256 $AdminPassword
    $yaml = @"
host: 0.0.0.0
port: $Port
syncWaitSeconds: 20
enrollEnabled: true
enrollSecret: "$EnrollSecret"
adminUser: admin
adminPasswordSha256: "$hash"
ipAllow: []
pathAllow:
- D:\TIS
- D:\Relay
limits:
  perClientQps: 5
  perServerConcurrency: 2
  queueSize: 20
"@
    Write-Utf8NoBom $relayYaml $yaml
    Write-Utf8NoBom (Join-Path $dataDir "servers.yaml") "servers: {}"
    Write-Utf8NoBom (Join-Path $dataDir "clients.yaml") "clients: {}"    Write-Ok "relay.yaml created"
    Set-Content -Path (Join-Path $InstallDir "pythonpath.txt") -Value $py -Encoding ASCII
    Write-Host "   admin user     : admin"
    Write-Host "   admin password : $AdminPassword"
    Write-Host "   enroll secret  : $EnrollSecret"
    Write-Host "   (keep these; they are also needed for the access package)"
}

# ---------- 6. service ----------
Write-Step "6/7 registering service"
$exe = $py
$runArgs = "scripts\run_server.py"
$serviceBin = Join-Path $InstallDir "RelayService.exe"
if ($NoService) {
    Write-Warn "skipped (-NoService); use scripts\run_server.py manually"
    $started = Start-Process -FilePath $exe -ArgumentList $runArgs -WorkingDirectory $InstallDir -PassThru -WindowStyle Hidden
    Write-Ok "relay started, pid=$($started.Id)"
} else {
    $winsw = Find-Winsw
    if (-not $winsw) {
        Write-Warn "WinSW not found; falling back to a scheduled task (TIS_Relay)"
        $bat = Join-Path $InstallDir "start-relay.bat"
        Set-Content -Path $bat -Value "@echo off`r`n`"$exe`" `"$InstallDir\scripts\run_server.py`"" -Encoding ASCII
        schtasks /create /tn "TIS_Relay" /tr "`"$bat`"" /sc onstart /ru SYSTEM /rl HIGHEST /f | Out-Null
        schtasks /run /tn "TIS_Relay" | Out-Null
        Write-Ok "scheduled task TIS_Relay created (start on boot, run as SYSTEM)"
    } else {
        Copy-Item $winsw $serviceBin -Force
        & (Join-Path $InstallDir "scripts\new-service-xml.ps1") `
            -ServiceName "TIS_Relay" `
            -PythonExe $exe `
            -Script (Join-Path $InstallDir "scripts\run_server.py") `
            -WorkDir $InstallDir `
            -LogDir (Join-Path $InstallDir "logs") `
            -OutFile (Join-Path $InstallDir "RelayService.xml")
        Push-Location $InstallDir
        try {
            & .\RelayService.exe stop 2>$null | Out-Null
            & .\RelayService.exe install | Out-Null
            & .\RelayService.exe start | Out-Null
        } finally { Pop-Location }
        Write-Ok "service TIS_Relay installed"
    }
}

if ($OpenFirewall) {
    $rule = Get-NetFirewallRule -DisplayName "RelayExec $Port" -ErrorAction SilentlyContinue
    if (-not $rule) {
        New-NetFirewallRule -DisplayName "RelayExec $Port" -Direction Inbound -Protocol TCP -LocalPort $Port -Action Allow | Out-Null
        Write-Ok "firewall rule added for port $Port"
    } else {
        Write-Ok "firewall rule already exists"
    }
}

# ---------- 7. verify ----------
Write-Step "7/7 verifying"
$healthy = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/healthz" -UseBasicParsing -TimeoutSec 2
        if ($r.StatusCode -eq 200) { $healthy = $true; break }
    } catch { }
    Start-Sleep -Seconds 1
}
if ($healthy) {
    Write-Ok "healthz ok: $($r.Content)"
    Write-Host ""
    Write-Host "== install finished ==" -ForegroundColor Green
    Write-Host "panel    : http://127.0.0.1:$Port/admin/" -ForegroundColor White
    Write-Host "next     : 1) open panel  2) click 'Generate access package'  3) install agent with that file" -ForegroundColor White
} else {
    Write-Fail "healthz failed; check $InstallDir\logs"
    $logFile = Join-Path $InstallDir "relay_server\logs\relay\relay.log"
    if (Test-Path $logFile) {
        Write-Host "--- last log lines ---" -ForegroundColor Yellow
        Get-Content $logFile -Tail 15
    }
    exit 1
}
