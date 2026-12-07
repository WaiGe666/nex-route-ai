$root = 'C:\Users\wangjiaxu\Desktop\新建文件夹\中继'
$dst = Join-Path $env:TEMP 'RelayExecBuild2\dist\RelayAgent'
$out = Join-Path $env:TEMP 'svc2_out.txt'
$err = Join-Path $env:TEMP 'svc2_err.txt'
$relay = Start-Process python -ArgumentList "`"$root\scripts\run_server.py`"" -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 4
try { Write-Output ("relay health: " + (Invoke-WebRequest -Uri 'http://127.0.0.1:10100/healthz' -UseBasicParsing -TimeoutSec 3).Content) } catch { Write-Output 'relay health failed' }
$svc = Start-Process (Join-Path $dst 'RelayAgentService.exe') -PassThru -NoNewWindow -RedirectStandardOutput $out -RedirectStandardError $err
Start-Sleep -Seconds 12
Write-Output '--- stdout ---'
if (Test-Path $out) { Get-Content $out -Tail 20 }
Write-Output '--- stderr ---'
if (Test-Path $err) { Get-Content $err -Tail 30 }
Write-Output '--- agent.log ---'
$log = Join-Path $dst 'logs\agent.log'
if (Test-Path $log) { Get-Content $log -Tail 30 } else { Write-Output 'no agent.log' }
Write-Output '--- config ---'
Get-Content (Join-Path $dst 'config\agent_config.json') -Raw
Write-Output '--- relay audit tail ---'
$audit = Join-Path $root 'relay_server\logs\audit\audit.log'
if (Test-Path $audit) { Get-Content $audit -Tail 5 }
Stop-Process -Id $svc.Id -Force -ErrorAction SilentlyContinue
Stop-Process -Id $relay.Id -Force -ErrorAction SilentlyContinue
