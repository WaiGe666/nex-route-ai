$dst = Join-Path $env:TEMP 'RelayExecBuild\dist\RelayAgent'
$out = Join-Path $env:TEMP 'svc_out.txt'
$err = Join-Path $env:TEMP 'svc_err.txt'
$p = Start-Process (Join-Path $dst 'RelayAgentService.exe') -PassThru -NoNewWindow -RedirectStandardOutput $out -RedirectStandardError $err
Start-Sleep -Seconds 8
Write-Output '--- stdout ---'
if (Test-Path $out) { Get-Content $out -Tail 40 }
Write-Output '--- stderr ---'
if (Test-Path $err) { Get-Content $err -Tail 40 }
Write-Output '--- agent.log ---'
$log = Join-Path $dst 'logs\agent.log'
if (Test-Path $log) { Get-Content $log -Tail 30 } else { Write-Output 'no agent.log' }
Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
