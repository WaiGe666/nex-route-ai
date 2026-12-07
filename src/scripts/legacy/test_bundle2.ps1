$root = 'C:\Users\wangjiaxu\Desktop\新建文件夹\中继'
$dst = Join-Path $env:TEMP 'RelayExecBuild2\dist\RelayAgent'
$cfgDir = Join-Path $dst 'config'
New-Item -ItemType Directory -Path $cfgDir -Force | Out-Null
$cfg = [ordered]@{
    relayUrl = 'ws://127.0.0.1:10100/ws/agent'
    serverId = ''
    agentSecret = 'enroll-2026'
    localApiHost = '127.0.0.1'
    localApiPort = 10101
    localToken = 'bundle-token'
    pythonPath = ''
    maxConcurrency = 4
    perClientConcurrency = 2
    queueSize = 20
    pathAllow = @('D:\TIS', 'D:\Relay')
    switches = [ordered]@{
        enableAgent = $true; enableShellExec = $true; enablePythonExec = $true
        enableFileUpload = $true; enableFileDownload = $true
        enableFileDelete = $false; enableSystemOp = $false
    }
    whitelistEnabled = $false
    whitelist = @()
}
[IO.File]::WriteAllText((Join-Path $cfgDir 'agent_config.json'), ($cfg | ConvertTo-Json -Depth 6), (New-Object System.Text.UTF8Encoding($false)))

$relay = Start-Process python -ArgumentList "`"$root\scripts\run_server.py`"" -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 3
$svc = Start-Process (Join-Path $dst 'RelayAgentService.exe') -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 12
try {
    $st = Invoke-RestMethod -Uri 'http://127.0.0.1:10101/status' -Headers @{ 'X-Local-Token' = 'bundle-token' } -TimeoutSec 5
    Write-Output ("service connected=" + $st.connected + " serverId=" + $st.serverId)
} catch {
    Write-Output ("service failed: " + $_.Exception.Message)
}
$gui = Start-Process (Join-Path $dst 'RelayAgentManager.exe') -PassThru
Start-Sleep -Seconds 8
Get-Process RelayAgentManager -ErrorAction SilentlyContinue | Select-Object Id, MainWindowTitle
$cfgAfter = Get-Content (Join-Path $cfgDir 'agent_config.json') -Raw | ConvertFrom-Json
Write-Output ("config serverId=" + $cfgAfter.serverId + " secretLen=" + $cfgAfter.agentSecret.Length)
Stop-Process -Id $gui.Id -Force -ErrorAction SilentlyContinue
Stop-Process -Id $svc.Id -Force -ErrorAction SilentlyContinue
Stop-Process -Id $relay.Id -Force -ErrorAction SilentlyContinue
