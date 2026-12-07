param([switch]$SelfTest)

$here = Split-Path -Parent $PSCommandPath
. (Join-Path $here "common.ps1")

$form = New-SetupForm "连接 AI 客户端" "先体检 MCP 链路（握手 + 工具列表），再把配置写进 Cursor / Claude Desktop / DSH。"

New-FieldLabel $form "MCP 地址" 30 104
$inUrl = New-Box $form 230 100 380
$inUrl.Text = "http://127.0.0.1:10100/mcp"

New-FieldLabel $form "ClientId" 30 146
$inClient = New-Box $form 230 142 380
$inClient.Text = "cli-001"

New-FieldLabel $form "客户端密钥" 30 188
$inSecret = New-Box $form 230 184 380
$inSecret.UseSystemPasswordChar = $true

New-FieldLabel $form "写入到" 30 230
$cmbTarget = New-Object Windows.Forms.ComboBox
$cmbTarget.DropDownStyle = "DropDownList"
$cmbTarget.SetBounds(230, 226, 380, 26)
$cmbTarget.Items.AddRange(@("自动检测", "Cursor", "Claude Desktop", "DSH (DeepSeek Harness)", "只体检，不写配置"))
$cmbTarget.SelectedIndex = 0
$form.Controls.Add($cmbTarget)

$lblHint = New-Object Windows.Forms.Label
$lblHint.Text = "提示：密钥可以在中转机面板的「服务器」页找到（当前版本客户端密钥就是该服务器的 agentSecret）。"
$lblHint.ForeColor = [Drawing.Color]::FromArgb(95, 111, 133)
$lblHint.SetBounds(230, 258, 500, 40)
$form.Controls.Add($lblHint)

$btnStart = New-PrimaryButton $form "体检并写入" 230 300 140
$btnPanel = New-PlainButton $form "打开面板" 380 300 100
$btnClose = New-PlainButton $form "关闭" 490 300 100

$log = New-LogBox $form 30 350 692 200

$btnPanel.Add_Click({
    try {
        $u = [uri]$inUrl.Text.Trim()
        Start-Process ("http://" + $u.Host + ":" + $u.Port + "/admin/")
    } catch {
        [Windows.Forms.MessageBox]::Show("MCP 地址格式不对。", "提示") | Out-Null
    }
})

$btnStart.Add_Click({
    $installArgs = @(
        "-McpUrl", $inUrl.Text.Trim(),
        "-ClientId", $inClient.Text.Trim(),
        "-ClientSecret", $inSecret.Text
    )
    switch ($cmbTarget.SelectedIndex) {
        1 { $installArgs += @("-Client", "cursor") }
        2 { $installArgs += @("-Client", "claude") }
        3 { $installArgs += @("-Client", "dsh") }
        4 { $installArgs += "-NoWrite" }
    }
    Start-Installer (Join-Path $here "..\install-console.ps1") $installArgs $log $btnStart "接入配置结束"
})

$btnClose.Add_Click({ $form.Close() })

if ($SelfTest) {
    Invoke-SelfTestCapture $form (Join-Path $here "..\..\.tmp\console-setup.png")
    exit
}

[Windows.Forms.Application]::Run($form)
