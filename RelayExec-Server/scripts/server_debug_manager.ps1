$dst = 'D:\TIS\Project\RelayAgent'
$out = Join-Path $env:TEMP 'mgr_out.txt'
$err = Join-Path $env:TEMP 'mgr_err.txt'
$p = Start-Process (Join-Path $dst 'RelayAgentManagerDebug.exe') -PassThru -NoNewWindow -RedirectStandardOutput $out -RedirectStandardError $err
Start-Sleep -Seconds 10
Write-Output '--- stdout ---'
if (Test-Path $out) { Get-Content $out -Tail 40 }
Write-Output '--- stderr ---'
if (Test-Path $err) { Get-Content $err -Tail 60 }
Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
