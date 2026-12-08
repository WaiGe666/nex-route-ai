#Requires -Version 5.1
<#
RelayExec exe 安装脚本（Server / Agent 通用）

用法（在解压目录里执行，安装目录就是当前目录）：
  powershell -ExecutionPolicy Bypass -File packaging\install-exe.ps1 -Platform server
  powershell -ExecutionPolicy Bypass -File packaging\install-exe.ps1 -Platform agent -RelayUrl ws://1.2.3.4:10100/ws/agent -EnrollSecret xxx

参数：
  -Platform        server | agent
  -Port            监听端口（server 默认 10100；agent 默认 10101）
  -AdminPassword   面板管理员密码（server 用；空 = 随机生成并打印）
  -EnrollSecret    注册密钥（server 用；空 = 随机生成）
  -RelayUrl        agent 的中继地址（ws://<ip>:10100/ws/agent）
  -PathAllow       允许操作的目录，逗号分隔（默认 D:\TIS,D:\Relay）
  -Mode            task（计划任务，默认）| service（需要 WinSW.exe 在安装目录）
  -NoStart         只安装，不启动
  -Unattended      无交互
#>
param(
    [ValidateSet("server", "agent")]
    [string]$Platform = "server",
    [int]$Port = 0,
    [string]$AdminPassword = "",
    [string]$EnrollSecret = "",
    [string]$RelayUrl = "",
    [string]$PathAllow = "",
    [ValidateSet("task", "service")]
    [string]$Mode = "task",
    [switch]$NoRegister,
    [switch]$NoStart,
    [switch]$Unattended
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $PSCommandPath      # packaging
$installDir = Split-Path -Parent $scriptDir         # 安装目录（解压目录）

function Write-Step([string]$t) { Write-Host ""; Write-Host "== $t" -ForegroundColor Cyan }
function Write-Ok([string]$t) { Write-Host "   OK   $t" -ForegroundColor Green }
function Write-Warn([string]$t) { Write-Host "   WARN $t" -ForegroundColor Yellow }
function Write-Fail([string]$t) { Write-Host "   FAIL $t" -ForegroundColor Red }

function New-Secret([int]$length = 24) {
    $chars = "abcdefghijkmnpqrstuvwxyz23456789"
    -join (1..$length | ForEach-Object { $chars[(Get-Random -Maximum $chars.Length)] })
}

function Get-Sha256([string]$text) {
    $bytes = [Text.Encoding]::UTF8.GetBytes($text)
    $hash = [Security.Cryptography.SHA256]::Create().ComputeHash($bytes)
    ([BitConverter]::ToString($hash)).Replace("-", "").ToLowerInvariant()
}

function Write-Utf8([string]$path, [string]$text) {
    [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding($false)))
}

$isServer = $Platform -eq "server"
$exeName = if ($isServer) { "RelayServer.exe" } else { "RelayAgent.exe" }
$exePath = Join-Path $installDir $exeName
$taskName = if ($isServer) { "RelayExecServer" } else { "RelayExecAgent" }
$serviceName = $taskName
if ($Port -le 0) { $Port = if ($isServer) { 10100 } else { 10101 } }

Write-Host "RelayExec exe installer" -ForegroundColor White
Write-Host "platform : $Platform"
Write-Host "dir      : $installDir"
Write-Host "exe      : $exeName"

# ---------- 1. 检查 ----------
Write-Step "1/6 checking"
if (-not (Test-Path -LiteralPath $exePath)) {
    Write-Fail "$exeName not found in $installDir"
    exit 1
}
Write-Ok "$exeName"
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    if ($NoRegister) {
        Write-Warn "not running as administrator; registration skipped (portable mode)"
    }
    else {
        Write-Fail "please run as Administrator (needed for scheduled task / service), or add -NoRegister"
        exit 1
    }
}
else {
    Write-Ok "administrator"
}

# ---------- 2. 交互 ----------
Write-Step "2/6 configuration"
if (-not $Unattended) {
    if ($isServer) {
        if (-not $AdminPassword) { $AdminPassword = Read-Host "panel admin password (empty = random)" }
        if (-not $EnrollSecret) { $EnrollSecret = Read-Host "agent enrollment secret (empty = random)" }
    }
    else {
        if (-not $RelayUrl) { $RelayUrl = Read-Host "relay url (ws://<ip>:10100/ws/agent)" }
        if (-not $EnrollSecret) { $EnrollSecret = Read-Host "enrollment secret (from relay panel)" }
    }
}
if ($isServer) {
    if (-not $AdminPassword) { $AdminPassword = New-Secret 16 }
    if (-not $EnrollSecret) { $EnrollSecret = New-Secret 24 }
}
else {
    if (-not $RelayUrl) { Write-Fail "-RelayUrl is required"; exit 1 }
    if (-not $EnrollSecret) { Write-Fail "-EnrollSecret is required"; exit 1 }
}

$allowList = @($PathAllow.Split(",") | ForEach-Object { $_.Trim() } | Where-Object { $_ })

if ($isServer) {
    $dataDir = Join-Path $installDir "relay_server\data"
    New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
    $relayYaml = Join-Path $dataDir "relay.yaml"
    if ((Test-Path $relayYaml) -and -not $Unattended) {
        $overwrite = Read-Host "relay.yaml exists; overwrite? (y/N)"
        if ($overwrite -ne "y") { Write-Warn "kept existing relay.yaml" }
        else { Remove-Item $relayYaml -Force }
    }
    if (-not (Test-Path $relayYaml)) {
        $hash = Get-Sha256 $AdminPassword
        if ($allowList.Count -eq 0) {
            $pathBlock = "pathAllow: []"
        } else {
            $pathBlock = "pathAllow:" + "`n" + (($allowList | ForEach-Object { "  - '$_'" }) -join "`n")
        }
        $yaml = @"
host: 0.0.0.0
port: $Port
syncWaitSeconds: 20
enrollEnabled: true
enrollSecret: "$EnrollSecret"
adminUser: admin
adminPasswordSha256: "$hash"
ipAllow: []
$pathBlock
limits:
  perClientQps: 5
  perServerConcurrency: 2
  queueSize: 20
"@
        Write-Utf8 $relayYaml $yaml
        Write-Ok "relay.yaml written"
        Write-Host "   admin user     : admin"
        Write-Host "   admin password : $AdminPassword"
        Write-Host "   enroll secret  : $EnrollSecret"
    }
    # 空配置（首次安装）
    foreach ($f in "servers.yaml", "clients.yaml") {
        $p = Join-Path $dataDir $f
        if (-not (Test-Path $p)) { Write-Utf8 $p ($(if ($f -eq "servers.yaml") { "servers: {}" } else { "clients: {}" })) }
    }
}
else {
    $cfgDir = Join-Path $installDir "relay_agent\config"
    New-Item -ItemType Directory -Force -Path $cfgDir | Out-Null
    $cfgPath = Join-Path $cfgDir "agent_config.json"
    $localToken = New-Secret 32
    $cfg = [ordered]@{
        relayUrl             = $RelayUrl
        serverId             = ""
        agentSecret          = $EnrollSecret
        localApiHost         = "127.0.0.1"
        localApiPort         = $Port
        localToken           = $localToken
        pythonPath           = ""
        maxConcurrency       = 4
        perClientConcurrency = 2
        queueSize            = 20
        pathAllow            = $allowList
        switches             = [ordered]@{
            enableAgent        = $true
            enableShellExec    = $true
            enablePythonExec   = $true
            enableFileUpload   = $true
            enableFileDownload = $true
            enableFileDelete   = $false
            enableSystemOp     = $false
        }
        whitelistEnabled     = $false
        whitelist            = @()
    }
    Write-Utf8 $cfgPath ($cfg | ConvertTo-Json -Depth 8)
    Write-Ok "agent_config.json written"
}

Write-Utf8 (Join-Path $installDir "pythonpath.txt") ""

# ---------- 3. 停旧实例 ----------
Write-Step "3/6 stopping old instance"
# 顺序很重要：先停服务（WinSW 会自动拉起被杀的进程），再删计划任务，最后杀残留进程

# 3.1 旧 Windows 服务（WinSW 托管）
$svc = Get-Service $serviceName -ErrorAction SilentlyContinue
if ($svc) {
    Write-Warn "stopping old service $serviceName"
    Stop-Service $serviceName -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2
    sc.exe delete $serviceName 2>&1 | Out-Null
    Start-Sleep -Seconds 1
}
# 兼容旧版本服务名
foreach ($legacy in @("TIS_Relay", "TIS_RelayAgent")) {
    $lsvc = Get-Service $legacy -ErrorAction SilentlyContinue
    if ($lsvc) {
        Write-Warn "stopping legacy service $legacy"
        Stop-Service $legacy -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
        sc.exe delete $legacy 2>&1 | Out-Null
    }
}

# 3.2 计划任务（新名 + 旧名）
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
foreach ($legacyTask in @("TIS_Relay", "TIS_RelayAgent")) {
    Unregister-ScheduledTask -TaskName $legacyTask -Confirm:$false -ErrorAction SilentlyContinue
}

# 3.3 端口占用进程（旧目录启动的实例）
$owner = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($owner) {
    Write-Warn "port $Port in use by pid $($owner.OwningProcess); stopping"
    Stop-Process -Id $owner.OwningProcess -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2
}

# ---------- 4. 注册 ----------
Write-Step "4/6 registering ($Mode)"
if ($NoRegister) {
    Write-Warn "registration skipped (-NoRegister); run manually or re-run as administrator"
}
elseif ($Mode -eq "service") {
    $winsw = Join-Path $installDir "WinSW.exe"
    if (-not (Test-Path $winsw)) {
        Write-Fail "WinSW.exe not found in install dir; use -Mode task or put WinSW.exe here"
        exit 1
    }
    $xmlPath = Join-Path $installDir "$taskName.xml"
    $xml = @"
<service>
  <id>$taskName</id>
  <name>$taskName</name>
  <description>RelayExec $Platform</description>
  <executable>%BASE%\$exeName</executable>
  <workingdirectory>%BASE%</workingdirectory>
  <logpath>%BASE%\logs</logpath>
  <logmode>rotate</logmode>
  <startmode>Automatic</startmode>
  <onfailure action="restart" delay="10 sec"/>
</service>
"@
    Write-Utf8 $xmlPath $xml
    & $winsw install $xmlPath
    if ($LASTEXITCODE -ne 0) { Write-Fail "WinSW install failed"; exit 1 }
    Write-Ok "service $taskName installed"
}
else {
    $action = New-ScheduledTaskAction -Execute $exePath -WorkingDirectory $installDir
    $trigger = New-ScheduledTaskTrigger -AtStartup
    $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartInterval (New-TimeSpan -Minutes 1) -RestartCount 3
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
    Write-Ok "scheduled task $taskName installed (runs at boot as SYSTEM)"
}

# ---------- 5. 启动 ----------
if (-not $NoStart) {
    Write-Step "5/6 starting"
    if ($NoRegister) {
        $logDir = Join-Path $installDir "logs"
        New-Item -ItemType Directory -Force -Path $logDir | Out-Null
        Start-Process -FilePath $exePath -WorkingDirectory $installDir -WindowStyle Hidden `
            -RedirectStandardOutput (Join-Path $logDir "stdout.log") `
            -RedirectStandardError (Join-Path $logDir "stderr.log") | Out-Null
    }
    elseif ($Mode -eq "service") {
        & (Join-Path $installDir "WinSW.exe") start
    }
    else {
        Start-ScheduledTask -TaskName $taskName
    }
    Write-Ok "started"
}

# ---------- 6. 验证 ----------
Write-Step "6/6 verifying"
if ($isServer) {
    $healthy = $false
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 1
        try { $r = Invoke-WebRequest "http://127.0.0.1:$Port/healthz" -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { $healthy = $true; break } } catch { }
    }
    if ($healthy) {
        Write-Ok "healthz ok"
        Write-Host ""
        Write-Host "== install finished ==" -ForegroundColor Green
        Write-Host "panel : http://127.0.0.1:$Port/admin/"
    }
    else {
        Write-Fail "healthz failed; check logs under $installDir\relay_server\logs"
        exit 1
    }
}
else {
    $running = $false
    for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Seconds 1
        if (Get-Process RelayAgent -ErrorAction SilentlyContinue) { $running = $true; break }
    }
    if ($running) {
        Write-Ok "agent process running"
        Write-Host ""
        Write-Host "== install finished ==" -ForegroundColor Green
        Write-Host "next: open the relay panel - Servers page should show Online"
        Write-Host "log : $installDir\relay_agent\logs\agent.log"
    }
    else {
        Write-Fail "agent process not running; check $installDir\logs\stderr.log"
        exit 1
    }
}
