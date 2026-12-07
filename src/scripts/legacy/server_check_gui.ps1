Start-Sleep -Seconds 8
Get-Process RelayAgentManager -ErrorAction SilentlyContinue |
    Select-Object Id, SessionId, MainWindowHandle, MainWindowTitle | Format-List
Write-Output '--- local api ---'
$cfg = 'D:\TIS\Project\RelayAgent\config\agent_config.json'
if (Test-Path $cfg) {
    $token = (Get-Content $cfg -Raw | ConvertFrom-Json).localToken
    try {
        $st = Invoke-RestMethod -Uri 'http://127.0.0.1:10101/status' -Headers @{ 'X-Local-Token' = $token } -TimeoutSec 5
        Write-Output ("agent connected=" + $st.connected + " serverId=" + $st.serverId)
    } catch { Write-Output ("local api failed: " + $_.Exception.Message) }
}
