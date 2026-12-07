param([switch]$SelfTest)

$here = Split-Path -Parent $PSCommandPath
. (Join-Path $here "common.ps1")

if (-not $SelfTest -and -not (Test-IsAdmin)) {
    Restart-Elevated $PSCommandPath
    exit
}

$form = New-SetupForm "安装中转机（中继服务器）" "装好后会注册 Windows 服务 TIS_Relay，并自动做一次健康检查。已有配置不会被覆盖。"

New-FieldLabel $form "安装目录（当前目录）" 30 104
$inDir = New-Box $form 230 100 380
$inDir.Text = (Get-Location).Path
$inDir.Enabled = $false
$btnDir = New-PlainButton $form "浏览..." 622 98 100
$btnDir.Enabled = $false
$btnDir.Add_Click({
    $dlg = New-Object Windows.Forms.FolderBrowserDialog
    $dlg.SelectedPath = $inDir.Text
    if ($dlg.ShowDialog() -eq "OK") { $inDir.Text = $dlg.SelectedPath }
})

New-FieldLabel $form "监听端口" 30 146
$inPort = New-Box $form 230 142 120
$inPort.Text = "10100"

New-FieldLabel $form "管理员密码（留空=自动生成）" 30 188
$inPwd = New-Box $form 230 184 380
$inPwd.UseSystemPasswordChar = $true

New-FieldLabel $form "注册密钥（留空=自动生成）" 30 230
$inSecret = New-Box $form 230 226 380

New-FieldLabel $form "离线依赖目录（可选）" 30 272
$inDeps = New-Box $form 230 268 380
$btnDeps = New-PlainButton $form "浏览..." 622 266 100
$btnDeps.Add_Click({
    $dlg = New-Object Windows.Forms.FolderBrowserDialog
    $dlg.SelectedPath = $inDeps.Text
    if ($dlg.ShowDialog() -eq "OK") { $inDeps.Text = $dlg.SelectedPath }
})

$chkFw = New-Object Windows.Forms.CheckBox
$chkFw.Text = "放行 Windows 防火墙端口（推荐）"
$chkFw.SetBounds(230, 306, 380, 24)
$chkFw.Checked = $true
$form.Controls.Add($chkFw)

$chkNoSvc = New-Object Windows.Forms.CheckBox
$chkNoSvc.Text = "只测试，不注册服务（关闭窗口后进程继续跑）"
$chkNoSvc.SetBounds(230, 330, 440, 24)
$form.Controls.Add($chkNoSvc)

$btnStart = New-PrimaryButton $form "开始安装" 230 362 130
$btnPanel = New-PlainButton $form "打开面板" 370 362 100
$btnClose = New-PlainButton $form "关闭" 480 362 100
$btnPanel.Enabled = $false

$log = New-LogBox $form 30 406 692 190

$btnPanel.Add_Click({ Start-Process "http://127.0.0.1:$($inPort.Text)/admin/" })

$btnStart.Add_Click({
    $installArgs = @(
        "-Port", $inPort.Text.Trim(),
        "-Unattended",
        "-Portable"
    )
    if ($inPwd.Text) { $installArgs += @("-AdminPassword", $inPwd.Text) }
    if ($inSecret.Text) { $installArgs += @("-EnrollSecret", $inSecret.Text) }
    if ($inDeps.Text) { $installArgs += @("-DepsSource", $inDeps.Text.Trim()) }
    if ($chkFw.Checked) { $installArgs += "-OpenFirewall" }
    if ($chkNoSvc.Checked) { $installArgs += "-NoService" }

    Start-Installer (Join-Path $here "..\install-relay.ps1") $installArgs $log $btnStart "中转机安装结束"
    $btnPanel.Enabled = $true
})

$btnClose.Add_Click({ $form.Close() })

if ($SelfTest) {
    Invoke-SelfTestCapture $form (Join-Path $here "..\..\.tmp\relay-setup.png")
    exit
}

[Windows.Forms.Application]::Run($form)
