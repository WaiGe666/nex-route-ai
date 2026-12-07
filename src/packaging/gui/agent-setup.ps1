param([switch]$SelfTest)

$here = Split-Path -Parent $PSCommandPath
. (Join-Path $here "common.ps1")

if (-not $SelfTest -and -not (Test-IsAdmin)) {
    Restart-Elevated $PSCommandPath
    exit
}

$form = New-SetupForm "安装目标机（Agent）" "从面板复制接入包内容点粘贴（或选择 json 文件），地址和注册密钥自动带入。装完自动测试是否连上。"

New-FieldLabel $form "接入包（relay-access.json）" 30 104
$inAccess = New-Box $form 230 100 330
$btnAccess = New-PlainButton $form "选择..." 570 98 85
$btnAccess.Add_Click({
    $dlg = New-Object Windows.Forms.OpenFileDialog
    $dlg.Filter = "接入包 (*.json)|*.json|所有文件 (*.*)|*.*"
    if ($dlg.ShowDialog() -eq "OK") {
        $inAccess.Text = $dlg.FileName
        Apply-AccessPackage (Get-Content $dlg.FileName -Raw)
    }
})

$btnPaste = New-PlainButton $form "粘贴" 662 98 85
$btnPaste.Add_Click({
    try {
        $text = [Windows.Forms.Clipboard]::GetText()
        if (-not $text -or $text.Trim() -eq "") { throw "剪贴板是空的" }
        Apply-AccessPackage $text
        $inAccess.Text = "（来自剪贴板）"
    } catch {
        $lblStatus.Text = "粘贴失败：" + $_.Exception.Message
        $lblStatus.ForeColor = [Drawing.Color]::FromArgb(220, 38, 38)
    }
})

$lblStatus = New-Object Windows.Forms.Label
$lblStatus.Text = "可以点粘贴读取剪贴板里的接入包，或点选择导入 json 文件；也可以手动填下面两项。"
$lblStatus.ForeColor = [Drawing.Color]::FromArgb(95, 111, 133)
$lblStatus.SetBounds(230, 130, 500, 40)
$form.Controls.Add($lblStatus)

function Apply-AccessPackage([string]$text) {
    try {
        $pkg = $text | ConvertFrom-Json
        if (-not $pkg.relayUrl) { throw "不是有效的接入包（缺少 relayUrl）" }
        $inRelay.Text = $pkg.relayUrl
        if ($pkg.enrollSecret) { $inSecret.Text = $pkg.enrollSecret }
        $lblStatus.Text = "已读取接入包：" + $pkg.relayUrl
        $lblStatus.ForeColor = [Drawing.Color]::FromArgb(22, 163, 74)
    } catch {
        $lblStatus.Text = "接入包读取失败：" + $_.Exception.Message
        $lblStatus.ForeColor = [Drawing.Color]::FromArgb(220, 38, 38)
    }
}

New-FieldLabel $form "中继地址" 30 166
$inRelay = New-Box $form 230 162 380
$inRelay.Text = "ws://127.0.0.1:10100/ws/agent"

New-FieldLabel $form "注册密钥" 30 208
$inSecret = New-Box $form 230 204 380

New-FieldLabel $form "安装目录（当前目录）" 30 250
$inDir = New-Box $form 230 246 380
$inDir.Text = (Get-Location).Path
$inDir.Enabled = $false
$btnDir = New-PlainButton $form "浏览..." 622 244 100
$btnDir.Enabled = $false
$btnDir.Add_Click({
    $dlg = New-Object Windows.Forms.FolderBrowserDialog
    $dlg.SelectedPath = $inDir.Text
    if ($dlg.ShowDialog() -eq "OK") { $inDir.Text = $dlg.SelectedPath }
})

New-FieldLabel $form "允许操作的目录（逗号分隔）" 30 292
$inPath = New-Box $form 230 288 380
$inPath.Text = "D:\TIS,D:\Relay"

New-FieldLabel $form "本地管理端口" 30 334
$inLocalPort = New-Box $form 230 330 120
$inLocalPort.Text = "10101"

New-FieldLabel $form "离线依赖目录（可选）" 30 376
$inDeps = New-Box $form 230 372 380
$btnDeps = New-PlainButton $form "浏览..." 622 370 100
$btnDeps.Add_Click({
    $dlg = New-Object Windows.Forms.FolderBrowserDialog
    $dlg.SelectedPath = $inDeps.Text
    if ($dlg.ShowDialog() -eq "OK") { $inDeps.Text = $dlg.SelectedPath }
})

$chkNoService = New-Object Windows.Forms.CheckBox
$chkNoService.Text = "只测试，不注册服务（前台运行）"
$chkNoService.SetBounds(230, 410, 380, 24)
$form.Controls.Add($chkNoService)

$btnStart = New-PrimaryButton $form "开始安装" 230 444 130
$btnLogDir = New-PlainButton $form "打开日志目录" 370 444 120
$btnClose = New-PlainButton $form "关闭" 500 444 100

$log = New-LogBox $form 30 496 692 190

$btnLogDir.Add_Click({
    $dir = Join-Path $inDir.Text.Trim() "logs"
    if (Test-Path $dir) { Start-Process explorer.exe $dir } else { [Windows.Forms.MessageBox]::Show("日志目录还不存在，先安装一次。", "提示") | Out-Null }
})

$btnStart.Add_Click({
    $installArgs = @(
        "-RelayUrl", $inRelay.Text.Trim(),
        "-EnrollSecret", $inSecret.Text.Trim(),
        "-PathAllow", $inPath.Text.Trim(),
        "-LocalApiPort", $inLocalPort.Text.Trim(),
        "-Unattended",
        "-Portable"
    )
    if ($inDeps.Text) { $installArgs += @("-DepsSource", $inDeps.Text.Trim()) }
    if ($chkNoService.Checked) { $installArgs += "-NoService" }

    Start-Installer (Join-Path $here "..\install-agent.ps1") $installArgs $log $btnStart "目标机安装结束"
})

$btnClose.Add_Click({ $form.Close() })

if ($SelfTest) {
    Invoke-SelfTestCapture $form (Join-Path $here "..\..\.tmp\agent-setup.png")
    exit
}

[Windows.Forms.Application]::Run($form)
