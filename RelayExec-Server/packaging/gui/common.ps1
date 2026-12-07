# Shared helpers for the RelayExec GUI installers.
# Requires: Windows PowerShell 5.1 (STA), System.Windows.Forms

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

function Test-IsAdmin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    return ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Restart-Elevated([string]$ScriptPath) {
    $argLine = "-NoProfile -ExecutionPolicy Bypass -STA -File `"$ScriptPath`""
    Start-Process powershell -Verb RunAs -ArgumentList $argLine
}

function New-SetupForm([string]$Title, [string]$Subtitle, [int]$Width = 760, [int]$Height = 640) {
    $form = New-Object Windows.Forms.Form
    $form.Text = $Title
    $form.ClientSize = New-Object Drawing.Size($Width, $Height)
    $form.StartPosition = "CenterScreen"
    $form.BackColor = [Drawing.Color]::White
    $form.Font = New-Object Drawing.Font("Microsoft YaHei", 9)
    $form.AutoScaleMode = [Windows.Forms.AutoScaleMode]::None
    $form.FormBorderStyle = "FixedSingle"
    $form.MaximizeBox = $false

    $head = New-Object Windows.Forms.Label
    $head.Text = $Title
    $head.Font = New-Object Drawing.Font("Microsoft YaHei", 15, [Drawing.FontStyle]::Bold)
    $head.ForeColor = [Drawing.Color]::FromArgb(23, 36, 58)
    $head.SetBounds(24, 16, $Width - 48, 34)
    $form.Controls.Add($head)

    if ($Subtitle) {
        $sub = New-Object Windows.Forms.Label
        $sub.Text = $Subtitle
        $sub.ForeColor = [Drawing.Color]::FromArgb(95, 111, 133)
        $sub.SetBounds(26, 52, $Width - 52, 40)
        $form.Controls.Add($sub)
    }
    return $form
}

function New-FieldLabel([Windows.Forms.Form]$Form, [string]$Text, [int]$X, [int]$Y) {
    $label = New-Object Windows.Forms.Label
    $label.Text = $Text
    $label.ForeColor = [Drawing.Color]::FromArgb(95, 111, 133)
    $label.SetBounds($X, $Y, 190, 20)
    $Form.Controls.Add($label)
}

function New-Box([Windows.Forms.Form]$Form, [int]$X, [int]$Y, [int]$Width = 360) {
    $box = New-Object Windows.Forms.TextBox
    $box.SetBounds($X, $Y, $Width, 26)
    $Form.Controls.Add($box)
    return $box
}

function New-LogBox([Windows.Forms.Form]$Form, [int]$X, [int]$Y, [int]$Width, [int]$Height) {
    $box = New-Object Windows.Forms.TextBox
    $box.Multiline = $true
    $box.ReadOnly = $true
    $box.ScrollBars = "Vertical"
    $box.Font = New-Object Drawing.Font("Consolas", 9)
    $box.BackColor = [Drawing.Color]::FromArgb(30, 30, 30)
    $box.ForeColor = [Drawing.Color]::FromArgb(212, 212, 212)
    $box.SetBounds($X, $Y, $Width, $Height)
    $Form.Controls.Add($box)
    return $box
}

function New-PrimaryButton([Windows.Forms.Form]$Form, [string]$Text, [int]$X, [int]$Y, [int]$Width = 130) {
    $btn = New-Object Windows.Forms.Button
    $btn.Text = $Text
    $btn.SetBounds($X, $Y, $Width, 34)
    $btn.BackColor = [Drawing.Color]::FromArgb(59, 130, 246)
    $btn.ForeColor = [Drawing.Color]::White
    $btn.FlatStyle = "Flat"
    $btn.FlatAppearance.BorderSize = 0
    $Form.Controls.Add($btn)
    return $btn
}

function New-PlainButton([Windows.Forms.Form]$Form, [string]$Text, [int]$X, [int]$Y, [int]$Width = 100) {
    $btn = New-Object Windows.Forms.Button
    $btn.Text = $Text
    $btn.SetBounds($X, $Y, $Width, 34)
    $btn.FlatStyle = "Flat"
    $btn.BackColor = [Drawing.Color]::FromArgb(245, 247, 251)
    $Form.Controls.Add($btn)
    return $btn
}

# ---- background installer runner with live log ----
$script:InstallState = $null

function Start-Installer([string]$ScriptPath, [string[]]$Arguments, $LogBox, $Button, [string]$DoneText = "安装结束") {
    if (-not (Test-Path $ScriptPath)) {
        [Windows.Forms.MessageBox]::Show("找不到安装脚本：`n$ScriptPath", "错误", "OK", "Error") | Out-Null
        return
    }
    $out = [IO.Path]::GetTempFileName()
    $argsFile = [IO.Path]::GetTempFileName()

    # 把 "-Name value ... -Switch" 解析成哈希表，再交给 runner（避免引号转义问题）
    $map = @{}
    for ($i = 0; $i -lt $Arguments.Count; $i++) {
        $a = $Arguments[$i]
        if ($a -like "-*") {
            $key = $a.Substring(1)
            $next = if ($i + 1 -lt $Arguments.Count) { $Arguments[$i + 1] } else { $null }
            if ($next -and -not ($next -like "-*")) {
                $map[$key] = $next
                $i++
            } else {
                $map[$key] = $true
            }
        }
    }
    $map | ConvertTo-Json | Set-Content -Path $argsFile -Encoding UTF8

    $runner = Join-Path $PSScriptRoot "run-installer.ps1"
    $argLine = "-NoProfile -ExecutionPolicy Bypass -File `"$runner`" -Script `"$ScriptPath`" -OutFile `"$out`" -ArgsFile `"$argsFile`""
    $proc = Start-Process powershell -ArgumentList $argLine -PassThru -WindowStyle Hidden

    $Button.Enabled = $false
    $Button.Text = "安装中..."
    $LogBox.AppendText("开始执行：$ScriptPath`r`n`r`n")

    $script:InstallState = @{
        Proc   = $proc
        Out    = $out
        Offset = 0
        Log    = $LogBox
        Btn    = $Button
        Done   = $DoneText
    }
    $timer = New-Object Windows.Forms.Timer
    $timer.Interval = 400
    $timer.Add_Tick({ Update-InstallState })
    $script:InstallState.Timer = $timer
    $timer.Start()
}

function Update-InstallState {
    $s = $script:InstallState
    if (-not $s) { return }
    try {
        $text = [IO.File]::ReadAllText($s.Out, [Text.Encoding]::UTF8)
        if ($text.Length -gt $s.Offset) {
            $s.Log.AppendText($text.Substring($s.Offset))
            $s.Offset = $text.Length
            $s.Log.SelectionStart = $s.Log.TextLength
            $s.Log.ScrollToCaret()
        }
    } catch { }
    if ($s.Proc.HasExited) {
        $s.Timer.Stop()
        try {
            $text = [IO.File]::ReadAllText($s.Out, [Text.Encoding]::UTF8)
            if ($text.Length -gt $s.Offset) {
                $s.Log.AppendText($text.Substring($s.Offset))
                $s.Offset = $text.Length
            }
        } catch { }
        $code = $s.Proc.ExitCode
        $s.Log.AppendText("`r`n$($s.Done)，退出码 $code`r`n")
        $s.Btn.Enabled = $true
        $s.Btn.Text = "开始安装"
        if ($code -eq 0) {
            [Windows.Forms.MessageBox]::Show("安装完成。`n`n下一步请看日志最后几行的提示。", "成功", "OK", "Information") | Out-Null
        } else {
            [Windows.Forms.MessageBox]::Show("安装过程中有错误，请查看日志。", "失败", "OK", "Warning") | Out-Null
        }
        $script:InstallState = $null
    }
}

function Invoke-SelfTestCapture($Form, [string]$Path) {
    $Form.Show()
    [Windows.Forms.Application]::DoEvents()
    Start-Sleep -Milliseconds 600
    [Windows.Forms.Application]::DoEvents()
    try {
        $bmp = New-Object Drawing.Bitmap($Form.Width, $Form.Height)
        $rect = New-Object Drawing.Rectangle(0, 0, $Form.Width, $Form.Height)
        $Form.DrawToBitmap($bmp, $rect)
        $bmp.Save($Path, [Drawing.Imaging.ImageFormat]::Png)
        Write-Output "selftest ok: $Path"
    } catch {
        Write-Output "selftest window ok, capture failed: $($_.Exception.Message)"
    }
    $Form.Close()
}
