$ErrorActionPreference = 'Stop'
$batPath = 'D:\TIS\Project\RelayAgent\AgentManager.bat'
$lines = @(
    '@echo off',
    'cd /d D:\TIS\Project\RelayAgent',
    'set QT_QPA_PLATFORM=windows',
    '"D:\TIS\Software\Python\python.exe" "D:\TIS\Project\RelayAgent\scripts\run_gui.py"',
    'if errorlevel 1 pause'
)
Set-Content -Path $batPath -Value $lines -Encoding ASCII
Write-Output "bat: $batPath"

$ws = New-Object -ComObject WScript.Shell
foreach ($dir in @('C:\Users\Administrator\Desktop', 'C:\Users\Administrator\AppData\Roaming\Microsoft\Windows\Start Menu\Programs')) {
    if (Test-Path $dir) {
        $lnk = Join-Path $dir 'RelayExec Agent.lnk'
        $sc = $ws.CreateShortcut($lnk)
        $sc.TargetPath = $batPath
        $sc.WorkingDirectory = 'D:\TIS\Project\RelayAgent'
        $sc.Description = 'RelayExec Agent Manager'
        $sc.IconLocation = 'D:\TIS\Software\Python\python.exe,0'
        $sc.Save()
        Write-Output "shortcut: $lnk"
    }
}

& 'D:\TIS\Software\Python\python.exe' -c "import sys; sys.path.insert(0, r'D:\TIS\Project\RelayAgent\.deps'); import PyQt5; print('PyQt5 ok:', PyQt5.__file__)"
