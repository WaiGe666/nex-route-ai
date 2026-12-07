<#
RelayExec console helper (MVP)
Writes the MCP client config and verifies the whole chain.

Usage:
  powershell -ExecutionPolicy Bypass -File install-console.ps1
  powershell -ExecutionPolicy Bypass -File install-console.ps1 -McpUrl http://1.2.3.4:10100/mcp -ClientId cli-001 -ClientSecret "xxx"
  powershell -ExecutionPolicy Bypass -File install-console.ps1 -Client claude
  powershell -ExecutionPolicy Bypass -File install-console.ps1 -NoWrite    # only print JSON and test

Parameters:
  -McpUrl       http://<relay>:10100/mcp
  -ClientId     client id created in the relay panel
  -ClientSecret the server agentSecret bound to that client
  -Name         server name in the client config (default relay)
  -Client       cursor | claude | none (default: auto detect)
  -NoWrite      do not modify client config files
#>
param(
    [string]$McpUrl = "",
    [string]$ClientId = "",
    [string]$ClientSecret = "",
    [string]$Name = "relay",
    [string]$Client = "",
    [switch]$NoWrite
)

$ErrorActionPreference = "Stop"

function Write-Step([string]$text) { Write-Host ""; Write-Host "== $text" -ForegroundColor Cyan }
function Write-Ok([string]$text) { Write-Host "   OK   $text" -ForegroundColor Green }
function Write-Warn([string]$text) { Write-Host "   WARN $text" -ForegroundColor Yellow }
function Write-Fail([string]$text) { Write-Host "   FAIL $text" -ForegroundColor Red }

function Write-Utf8NoBom([string]$path, [string]$text) {
    [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding($false)))
}

function Invoke-Mcp([string]$method, $params) {
    $body = @{ jsonrpc = "2.0"; id = 1; method = $method }
    if ($params) { $body.params = $params }
    $json = $body | ConvertTo-Json -Depth 8 -Compress
    $bytes = [Text.Encoding]::UTF8.GetBytes($json)
    $headers = @{
        "X-Client-Id"     = $ClientId
        "X-Client-Secret" = $ClientSecret
    }
    $r = Invoke-RestMethod -Uri $McpUrl -Method Post -Headers $headers -Body $bytes -ContentType "application/json; charset=utf-8"
    if ($r.error) { throw "$($r.error.code): $($r.error.message)" }
    return $r.result
}

Write-Host "RelayExec console helper" -ForegroundColor White

# ---------- 1. input ----------
Write-Step "1/4 connection info"
if (-not $McpUrl) { $McpUrl = Read-Host "relay MCP url (http://<ip>:10100/mcp)" }
if (-not $ClientId) { $ClientId = Read-Host "client id (from the relay panel, e.g. cli-001)" }
if (-not $ClientSecret) {
    $secure = Read-Host "client secret (the server agentSecret)" -AsSecureString
    $ClientSecret = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
        [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
}
Write-Ok "mcp: $McpUrl"

# ---------- 2. connectivity test ----------
Write-Step "2/4 testing MCP chain"
$protocol = ""
$toolCount = 0
try {
    $init = Invoke-Mcp "initialize" $null
    $protocol = $init.protocolVersion
    Write-Ok "initialize ok, protocol $protocol"
    $tools = Invoke-Mcp "tools/list" $null
    $toolCount = @($tools.tools).Count
    Write-Ok "tools/list ok, $toolCount tools"
} catch {
    Write-Fail "MCP test failed: $($_.Exception.Message)"
    Write-Host "   check: relay running? client id enabled? secret correct?" -ForegroundColor Yellow
    exit 1
}

# ---------- 3. client config ----------
Write-Step "3/4 writing AI client config"
$serverEntry = @{
    url     = $McpUrl
    headers = @{
        "X-Client-Id"     = $ClientId
        "X-Client-Secret" = $ClientSecret
    }
}
$json = @{ mcpServers = @{ $Name = $serverEntry } } | ConvertTo-Json -Depth 10

# DSH (DeepSeek Harness): write a local plugin bundle instead of mcpServers JSON
if ($Client -eq "dsh") {
    $dshDir = Join-Path $env:USERPROFILE ".dsh\local-plugins\relay-mcp"
    New-Item -ItemType Directory -Force -Path $dshDir | Out-Null
    $pkg = @'
{
  "name": "@local/relay-mcp",
  "version": "1.0.0",
  "private": true,
  "type": "module",
  "dsh": { "bundle": { "patch": "./cordis.patch.yml" } }
}
'@
    $patch = @"
- insert:
    - id: relay-mcp
      name: '@deepseek-ai/dsh-mcp-client'
      config:
        serverName: $Name
        transport: streamable-http
        url: $McpUrl
        headers:
          X-Client-Id: $ClientId
          X-Client-Secret: $ClientSecret
        failOnStartupError: false
"@
    Write-Utf8NoBom (Join-Path $dshDir "package.json") $pkg
    Write-Utf8NoBom (Join-Path $dshDir "cordis.patch.yml") $patch
    Write-Ok "DSH config written: $dshDir"
    Write-Host "   next step in DSH: Settings -> Plugins -> install local plugin from that directory, then restart DSH" -ForegroundColor Yellow
    Write-Host "   after it is enabled, ask the AI to run list_servers" -ForegroundColor Yellow
    return
}

if ($NoWrite) {
    Write-Warn "-NoWrite: here is the JSON to paste into your client"
    Write-Host $json
} else {
    $targets = @()
    $claudePath = Join-Path $env:APPDATA "Claude\claude_desktop_config.json"
    $cursorPath = Join-Path $env:USERPROFILE ".cursor\mcp.json"
    if ($Client -eq "claude") { $targets += $claudePath }
    elseif ($Client -eq "cursor") { $targets += $cursorPath }
    elseif ($Client) { Write-Warn "unknown -Client '$Client'; printing only"; $targets = @() }
    else {
        if (Test-Path (Split-Path -Parent $claudePath)) { $targets += $claudePath }
        if (Test-Path (Split-Path -Parent $cursorPath)) { $targets += $cursorPath }
    }

    if ($targets.Count -eq 0) {
        Write-Warn "no supported AI client detected; paste this JSON manually:"
        Write-Host $json
    }
    foreach ($path in $targets) {
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $path) | Out-Null
        $cfg = $null
        if (Test-Path $path) {
            Copy-Item $path "$path.bak-$(Get-Date -Format 'yyyyMMddHHmmss')" -Force
            try { $cfg = Get-Content $path -Raw | ConvertFrom-Json } catch { $cfg = $null }
        }
        if (-not $cfg) { $cfg = [pscustomobject]@{} }
        if (-not $cfg.PSObject.Properties["mcpServers"]) {
            $cfg | Add-Member -NotePropertyName mcpServers -NotePropertyValue ([pscustomobject]@{})
        }
        $cfg.mcpServers | Add-Member -NotePropertyName $Name -NotePropertyValue ([pscustomobject]$serverEntry) -Force
        Write-Utf8NoBom $path (($cfg | ConvertTo-Json -Depth 10))
        Write-Ok "updated $path"
    }
    Write-Host "   restart the AI client for the change to take effect" -ForegroundColor Yellow
}

# ---------- 4. final ----------
Write-Step "4/4 done"
Write-Host "   mcp url : $McpUrl"
Write-Host "   client  : $ClientId"
Write-Host "   tools   : $toolCount"
Write-Host "   panel   : $(([uri]$McpUrl).Scheme)://$(([uri]$McpUrl).Host):$(([uri]$McpUrl).Port)/admin/"
