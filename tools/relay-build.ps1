#Requires -Version 5.1
<#
RelayExec 构建脚本（阶段 1：源码 -> 三个发布包目录）

用法：
  .\tools\relay-build.ps1 check                 只校验，不产出
  .\tools\relay-build.ps1 build                 产出到 dist\RelayExec-*
  .\tools\relay-build.ps1 build -Version 1.2.0  指定版本
  .\tools\relay-build.ps1 pack                  把 dist\ 压成 zip（带版本号和 SHA256）
  .\tools\relay-build.ps1 exe                   用 PyInstaller 打 Server/Agent exe
  .\tools\relay-build.ps1 release                check + build + pack 全流程
  .\tools\relay-build.ps1 clean                 清空 dist\ 和 build\tmp\

前置：exe 需要 pyinstaller（装在 .build-tools）和包内 .deps。
#>
param(
    [Parameter(Position = 0)]
    [ValidateSet("check", "build", "pack", "exe", "release", "clean")]
    [string]$Command = "build",

    [string]$Version = "",

    [string]$Platform = "all"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ManifestPath = Join-Path $RepoRoot "build\platforms.json"
$SrcRoot = Join-Path $RepoRoot "src"
$DistRoot = Join-Path $RepoRoot "dist"
$PackageRoot = Join-Path $RepoRoot "packages"
$TmpRoot = Join-Path $RepoRoot "build\tmp"

$SkipDirs = @("__pycache__", "data", "logs", "tmp", ".deps", "chrome-profile", "_app")

function Write-Step([string]$text) { Write-Host ""; Write-Host "== $text" -ForegroundColor Cyan }
function Write-Ok([string]$text) { Write-Host "   OK   $text" -ForegroundColor Green }
function Write-Warn([string]$text) { Write-Host "   WARN $text" -ForegroundColor Yellow }
function Write-Fail([string]$text) { Write-Host "   FAIL $text" -ForegroundColor Red }

function Get-Manifest {
    if (-not (Test-Path $ManifestPath)) { throw "manifest not found: $ManifestPath" }
    return Get-Content -LiteralPath $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
}

function Get-BuildVersion($manifest) {
    if ($Version) { return $Version }
    $file = Join-Path $RepoRoot $manifest.meta.versionFile
    if (-not (Test-Path $file)) { throw "version file not found: $file" }
    return (Get-Content -LiteralPath $file -Raw -Encoding UTF8).Trim()
}

function Copy-TreeFiltered([string]$Source, [string]$Target) {
    New-Item -ItemType Directory -Force -Path $Target | Out-Null
    Get-ChildItem -LiteralPath $Source -Force | ForEach-Object {
        $dst = Join-Path $Target $_.Name
        if ($_.PSIsContainer) {
            if ($SkipDirs -contains $_.Name) { return }
            Copy-TreeFiltered $_.FullName $dst
        }
        else {
            Copy-Item -LiteralPath $_.FullName -Destination $dst -Force
        }
    }
}

function Test-Platform($manifest, [string]$Name, $cfg) {
    $errors = @()
    foreach ($item in $cfg.include) {
        $rel = if ($item -is [string]) { $item } else { $item.from }
        $p = Join-Path $SrcRoot $rel
        if (-not (Test-Path -LiteralPath $p)) { $errors += "missing include: $rel" }
    }
    foreach ($item in $cfg.extra) {
        $p = Join-Path $SrcRoot $item.from
        if (-not (Test-Path -LiteralPath $p)) { $errors += "missing extra source: $($item.from)" }
    }
    $batDir = Join-Path $SrcRoot $cfg.bats
    if ($cfg.bats) {
        if (-not (Test-Path -LiteralPath $batDir)) { $errors += "missing bats dir: $($cfg.bats)" }
        else {
            $bats = @(Get-ChildItem -LiteralPath $batDir -Filter *.bat -File)
            if ($bats.Count -eq 0) { $errors += "no .bat files in: $($cfg.bats)" }
        }
    }
    $readme = Join-Path $SrcRoot $cfg.readme
    if (-not (Test-Path -LiteralPath $readme)) { $errors += "missing readme: $($cfg.readme)" }
    return $errors
}

function Invoke-Check($manifest, [string]$only) {
    $ver = Get-BuildVersion $manifest
    if ($ver -notmatch '^\d+\.\d+\.\d+$') { throw "bad version format: $ver (expect x.y.z)" }
    Write-Step "check (version $ver)"

    $failed = 0
    foreach ($prop in $manifest.platforms.PSObject.Properties) {
        $name = $prop.Name
        if ($only -ne "all" -and $only -ne $name) { continue }
        $errors = @(Test-Platform $manifest $name $prop.Value)
        if ($errors.Count -eq 0) {
            Write-Ok "$name"
        }
        else {
            $failed++
            Write-Fail "$name"
            $errors | ForEach-Object { Write-Host "        $_" -ForegroundColor Red }
        }
    }

    # python 语法检查（构建机需要 python；没有就跳过）
    $py = Get-Command python -ErrorAction SilentlyContinue
    if ($py) {
        $pyFiles = Get-ChildItem -LiteralPath (Join-Path $SrcRoot "relay_server"), (Join-Path $SrcRoot "relay_agent"), (Join-Path $SrcRoot "shared"), (Join-Path $SrcRoot "scripts") -Recurse -Filter *.py -File -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -notmatch '\\legacy\\|__pycache__' }
        $bad = 0
        foreach ($f in $pyFiles) {
            & $py.Source -m py_compile $f.FullName 2>$null
            if ($LASTEXITCODE -ne 0) { Write-Fail "syntax: $($f.FullName)"; $bad++ }
        }
        if ($bad -eq 0) { Write-Ok "python syntax: $($pyFiles.Count) files" } else { $failed++ }
    }
    else {
        Write-Warn "python not found; skipped syntax check"
    }

    if ($failed -gt 0) { throw "check failed ($failed platform/group)" }
    Write-Ok "all checks passed"
}

function Invoke-Build($manifest, [string]$only) {
    $ver = Get-BuildVersion $manifest
    if ($ver -notmatch '^\d+\.\d+\.\d+$') { throw "bad version format: $ver" }
    Invoke-Check $manifest $only | Out-Null

    Write-Step "build (version $ver)"
    New-Item -ItemType Directory -Force -Path $DistRoot, $TmpRoot | Out-Null

    $report = [ordered]@{
        version   = $ver
        builtAt   = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
        platforms = [ordered]@{}
    }

    foreach ($prop in $manifest.platforms.PSObject.Properties) {
        $name = $prop.Name
        $cfg = $prop.Value
        if ($only -ne "all" -and $only -ne $name) { continue }

        $pkgDir = Join-Path $DistRoot $cfg.package
        if (Test-Path $pkgDir) {
            # 保留 .deps（依赖缓存），其余清空；占用中的文件（如 chrome-profile）跳过并警告，不中断构建
            Get-ChildItem -LiteralPath $pkgDir -Force |
                Where-Object { $_.Name -ne ".deps" } |
                ForEach-Object {
                    try { Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction Stop }
                    catch { Write-Warn "cannot remove (in use, skipped): $($_.Name)" }
                }
        }
        New-Item -ItemType Directory -Force -Path $pkgDir | Out-Null

        $isExe = [bool]$cfg.exeOnly
        $appDir = Join-Path $pkgDir "_app"
        if ($isExe) {
            $exeSrc = Join-Path (Join-Path $DistRoot "exe") ([IO.Path]::GetFileNameWithoutExtension($cfg.exe))
            if (-not (Test-Path $exeSrc)) { throw "exe not built: $exeSrc (run: .\tools\relay-build.ps1 exe)" }
            Copy-TreeFiltered $exeSrc $pkgDir
            New-Item -ItemType Directory -Force -Path $appDir | Out-Null
            # WinSW 放 _app（服务托管用）
            $winsw = Join-Path $RepoRoot "build\assets\WinSW.exe"
            if (Test-Path $winsw) { Copy-Item -LiteralPath $winsw -Destination (Join-Path $appDir "WinSW.exe") -Force }
            # exe-only 包不带运行时目录（安装时生成）；.deps 保留给 exe 构建用，打包时排除
            foreach ($rt in @("relay_server", "relay_agent", "logs", "tmp")) {
                $d = Join-Path $pkgDir $rt
                if (Test-Path $d) {
                    # 依赖目录可能带特殊 ACL，Remove-Item 会失败，rd 更可靠
                    & cmd /c rd /s /q "`"$d`"" 2>&1 | Out-Null
                }
            }
        }

        foreach ($item in $cfg.include) {
            $from = if ($item -is [string]) { $item } else { $item.from }
            $to = if ($item -is [string]) { "" } else { $item.to }
            if (-not $to) { $to = $from }
            # exe-only 包只带 packaging（脚本/配置模板），不带 Python 源码
            if ($isExe -and $from -notlike "packaging/*") { continue }
            $src = Join-Path $SrcRoot $from
            $dstRoot = if ($isExe) { $appDir } else { $pkgDir }
            $dst = Join-Path $dstRoot $to
            if (Test-Path -LiteralPath $src -PathType Container) {
                Copy-TreeFiltered $src $dst
            }
            else {
                New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dst) | Out-Null
                Copy-Item -LiteralPath $src -Destination $dst -Force
            }
        }

        if (-not $isExe) {
            foreach ($item in $cfg.extra) {
                $src = Join-Path $SrcRoot $item.from
                $dst = Join-Path $pkgDir $item.to
                New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dst) | Out-Null
                Copy-Item -LiteralPath $src -Destination $dst -Force
            }
        }

        # 启动/重启等入口脚本放到包内 bin\
        if ($cfg.bats) {
            $binDir = Join-Path $pkgDir "bin"
            New-Item -ItemType Directory -Force -Path $binDir | Out-Null
            Get-ChildItem -LiteralPath (Join-Path $SrcRoot $cfg.bats) -Filter *.bat -File |
                ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $binDir $_.Name) -Force }
        }

        Copy-Item -LiteralPath (Join-Path $SrcRoot $cfg.readme) -Destination (Join-Path $pkgDir "先看我.md") -Force

        $verDir = if ($isExe) { $appDir } else { $pkgDir }
        Set-Content -LiteralPath (Join-Path $verDir "version.txt") -Value "$($cfg.package) $ver" -Encoding ASCII

        # 统计与哈希只看包内声明文件，跳过 .deps 和运行时目录
        $excludeTop = @(".deps", "chrome-profile", "logs", "tmp", "data")
        $top = @(Get-ChildItem -LiteralPath $pkgDir -Force | Where-Object { $excludeTop -notcontains $_.Name })
        $files = @($top | ForEach-Object {
                if ($_.PSIsContainer) { Get-ChildItem -LiteralPath $_.FullName -Recurse -File }
                else { $_ }
            } | Where-Object { $_.FullName -notmatch '\\__pycache__\\' })
        $bytes = ($files | Measure-Object -Property Length -Sum).Sum
        $hash = ($files | Sort-Object FullName | Get-FileHash -Algorithm SHA256 | ForEach-Object { $_.Hash }) -join ""
        $sha = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash(
                [Text.Encoding]::UTF8.GetBytes($hash))).Replace("-", "").ToLowerInvariant()

        $report.platforms[$name] = [ordered]@{
            package = $cfg.package
            files   = $files.Count
            bytes   = $bytes
            sha256  = $sha
        }
        Write-Ok ("{0,-16} {1,4} files  {2,10:N0} bytes" -f $cfg.package, $files.Count, $bytes)
    }

    $reportPath = Join-Path $TmpRoot "build-report.json"
    $report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $reportPath -Encoding UTF8
    Write-Ok "report: $reportPath"
}

function Invoke-Clean {
    Write-Step "clean"
    foreach ($p in @($DistRoot, $TmpRoot, $PackageRoot)) {
        if (Test-Path $p) { Remove-Item -LiteralPath $p -Recurse -Force; Write-Ok "removed $p" }
    }
    Get-ChildItem -LiteralPath $RepoRoot -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch '\\\.git\\' } |
        ForEach-Object { Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue }
    Write-Ok "done"
}

function Get-PackageFiles([string]$PackageDir) {
    # 注意：_app 不能整体排除 —— 里面的 WinSW.exe / packaging / version.txt 是安装必需的；
    # 运行时数据（relay_agent、logs、window-profile）由上面的 $SkipDirs 在复制 exe 时排除，
    # build 时 _app 是重新创建的，不会带测试残留。
    $excludeDirs = @(".deps", "__pycache__", "logs", "tmp", "data", "chrome-profile")
    $excludeFiles = @("agent_config.json")
    $items = @(Get-ChildItem -LiteralPath $PackageDir -Recurse -File)
    return @($items | Where-Object {
            $rel = $_.FullName.Substring($PackageDir.Length + 1)
            $parts = $rel -split '\\'
            $skip = $false
            if ($parts.Count -gt 1) {
                for ($i = 0; $i -lt $parts.Count - 1; $i++) {
                    if ($excludeDirs -contains $parts[$i]) { $skip = $true; break }
                }
            }
            if (-not $skip -and ($excludeFiles -contains $_.Name)) { $skip = $true }
            if (-not $skip -and $_.Extension -eq ".pyc") { $skip = $true }
            -not $skip
        })
}

function Invoke-Pack($manifest, [string]$only) {
    $ver = Get-BuildVersion $manifest
    $outDir = $PackageRoot
    New-Item -ItemType Directory -Force -Path $outDir | Out-Null
    Add-Type -AssemblyName System.IO.Compression.FileSystem

    Write-Step "pack (version $ver)"
    foreach ($prop in $manifest.platforms.PSObject.Properties) {
        $name = $prop.Name
        $cfg = $prop.Value
        if ($only -ne "all" -and $only -ne $name) { continue }

        $pkgDir = Join-Path $DistRoot $cfg.package
        if (-not (Test-Path $pkgDir)) { throw "not built: $pkgDir (run build first)" }
        $files = @(Get-PackageFiles $pkgDir)
        if ($files.Count -eq 0) { throw "no files to pack: $pkgDir" }

        $zipName = "$($cfg.package)-$ver.zip"
        $zipPath = Join-Path $outDir $zipName
        if (Test-Path $zipPath) { Remove-Item -LiteralPath $zipPath -Force }

        $zip = [System.IO.Compression.ZipFile]::Open($zipPath, "Create")
        try {
            foreach ($f in $files) {
                $rel = $f.FullName.Substring($pkgDir.Length + 1).Replace("\", "/")
                $entry = $zip.CreateEntry("$($cfg.package)/$rel", [System.IO.Compression.CompressionLevel]::Optimal)
                $entryStream = $entry.Open()
                $fileStream = [System.IO.File]::OpenRead($f.FullName)
                try { $fileStream.CopyTo($entryStream) }
                finally { $fileStream.Dispose(); $entryStream.Dispose() }
            }
        }
        finally { $zip.Dispose() }

        $zipSize = (Get-Item $zipPath).Length
        Write-Ok ("{0,-34} {1,4} files  {2,9:N0} bytes" -f $zipName, $files.Count, $zipSize)
    }
}

function Ensure-Deps($cfg) {
    # 确保包的 .deps 存在（dist 被删后自动重装）
    $deps = Join-Path (Join-Path $DistRoot $cfg.package) ".deps"
    if (Test-Path (Join-Path $deps "fastapi")) { return }
    $py = (Get-Command python -ErrorAction SilentlyContinue)
    if (-not $py) { throw "python not found in PATH; cannot install deps" }
    New-Item -ItemType Directory -Force -Path $deps | Out-Null
    Write-Warn "deps missing for $($cfg.package), installing ..."
    foreach ($item in $cfg.extra) {
        $req = Join-Path $SrcRoot $item.from
        if (-not (Test-Path $req)) { continue }
        & $py.Source -m pip install --disable-pip-version-check --no-cache-dir --target $deps `
            -i https://pypi.tuna.tsinghua.edu.cn/simple -r $req
        if ($LASTEXITCODE -ne 0) { throw "pip install failed for $($item.from)" }
    }
}

function Invoke-Exe($manifest, [string]$only) {
    $pyi = Join-Path $RepoRoot ".build-tools"
    if (-not (Test-Path (Join-Path $pyi "PyInstaller"))) {
        throw "pyinstaller not found in .build-tools; run: pip install --target .build-tools pyinstaller"
    }
    $exeOut = Join-Path $DistRoot "exe"
    New-Item -ItemType Directory -Force -Path $exeOut | Out-Null
    $oldPath = $env:PYTHONPATH
    $oldTemp = $env:TEMP
    $env:TEMP = Join-Path $TmpRoot "pyi-temp"
    New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
    $env:TMP = $env:TEMP
    try {
        foreach ($prop in $manifest.platforms.PSObject.Properties) {
            $name = $prop.Name
            $cfg = $prop.Value
            if ($only -ne "all" -and $only -ne $name) { continue }
            if (-not $cfg.exe) { Write-Warn "$name has no exe target; skipped"; continue }

            $spec = Join-Path $RepoRoot "build\relay-$name.spec"
            if (-not (Test-Path $spec)) { throw "missing spec: $spec" }
            Ensure-Deps $cfg
            $deps = Join-Path $DistRoot $cfg.package
            $deps = Join-Path $deps ".deps"

            Write-Step "exe: $($cfg.exe) (onedir)"
            $env:PYTHONPATH = "$pyi;$deps"
            & python -m PyInstaller --noconfirm --clean --distpath $exeOut --workpath (Join-Path $TmpRoot "pyinstaller") $spec
            if ($LASTEXITCODE -ne 0) { throw "pyinstaller failed for $name" }
            $size = (Get-ChildItem (Join-Path $exeOut ([IO.Path]::GetFileNameWithoutExtension($cfg.exe))) -Recurse -File |
                    Measure-Object Length -Sum).Sum
            Write-Ok ("{0,-16} {1,9:N0} bytes" -f $cfg.exe, $size)
        }
    }
    finally {
        $env:PYTHONPATH = $oldPath
        $env:TEMP = $oldTemp
        $env:TMP = $oldTemp
        $global:LASTEXITCODE = 0
    }
}

function Test-ExeStale($manifest, [string]$only) {
    $srcTime = (Get-ChildItem -LiteralPath $SrcRoot -Recurse -File -Filter *.py -ErrorAction SilentlyContinue |
            Measure-Object LastWriteTime -Maximum).Maximum
    if (-not $srcTime) { return $false }
    foreach ($prop in $manifest.platforms.PSObject.Properties) {
        $cfg = $prop.Value
        if (-not $cfg.exe) { continue }
        if ($only -ne "all" -and $only -ne $prop.Name) { continue }
        $exe = Join-Path (Join-Path $DistRoot "exe") ([IO.Path]::GetFileNameWithoutExtension($cfg.exe))
        $exe = Join-Path $exe $cfg.exe
        if (-not (Test-Path $exe)) { return $true }
        if ((Get-Item $exe).LastWriteTime -lt $srcTime) { return $true }
    }
    return $false
}

function Invoke-Release($manifest, [string]$only) {
    $started = Get-Date
    if (Test-ExeStale $manifest $only) {
        Write-Step "source changed, rebuilding exe first"
        Invoke-Exe $manifest $only
    }
    else {
        Write-Step "exe is up to date, skip rebuild"
    }
    Invoke-Build $manifest $only
    Invoke-Pack $manifest $only
    $span = [int]((Get-Date) - $started).TotalSeconds
    Write-Step "release finished in ${span}s"
    Get-ChildItem (Join-Path $PackageRoot "*.zip") -ErrorAction SilentlyContinue | Sort-Object Name | ForEach-Object {
        Write-Host ("   {0,-34} {1,9:N0} bytes" -f $_.Name, $_.Length)
    }
}

$manifest = Get-Manifest
switch ($Command) {
    "check" { Invoke-Check $manifest $Platform }
    "build" { Invoke-Build $manifest $Platform }
    "pack" { Invoke-Pack $manifest $Platform }
    "exe" { Invoke-Exe $manifest $Platform }
    "release" { Invoke-Release $manifest $Platform }
    "clean" { Invoke-Clean }
}
