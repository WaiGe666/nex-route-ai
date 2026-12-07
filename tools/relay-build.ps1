#Requires -Version 5.1
<#
RelayExec 构建脚本（阶段 1：源码 -> 三个发布包目录）

用法：
  .\tools\relay-build.ps1 check                 只校验，不产出
  .\tools\relay-build.ps1 build                 产出到 dist\RelayExec-*
  .\tools\relay-build.ps1 build -Version 1.2.0  指定版本
  .\tools\relay-build.ps1 clean                 清空 dist\ 和 build\tmp\

后续阶段会补：exe（PyInstaller）、pack（zip）、release（全流程）。
#>
param(
    [Parameter(Position = 0)]
    [ValidateSet("check", "build", "clean")]
    [string]$Command = "build",

    [string]$Version = "",

    [string]$Platform = "all"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ManifestPath = Join-Path $RepoRoot "build\platforms.json"
$SrcRoot = Join-Path $RepoRoot "src"
$DistRoot = Join-Path $RepoRoot "dist"
$TmpRoot = Join-Path $RepoRoot "build\tmp"

$SkipDirs = @("__pycache__", "data", "logs", "tmp", ".deps", "chrome-profile")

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
    if (-not (Test-Path -LiteralPath $batDir)) { $errors += "missing bats dir: $($cfg.bats)" }
    else {
        $bats = @(Get-ChildItem -LiteralPath $batDir -Filter *.bat -File)
        if ($bats.Count -eq 0) { $errors += "no .bat files in: $($cfg.bats)" }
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
            # 保留 .deps（依赖缓存），其余清空，避免旧文件残留
            Get-ChildItem -LiteralPath $pkgDir -Force |
                Where-Object { $_.Name -ne ".deps" } |
                ForEach-Object { Remove-Item -LiteralPath $_.FullName -Recurse -Force }
        }
        New-Item -ItemType Directory -Force -Path $pkgDir | Out-Null

        foreach ($item in $cfg.include) {
            $from = if ($item -is [string]) { $item } else { $item.from }
            $to = if ($item -is [string]) { "" } else { $item.to }
            if (-not $to) { $to = $from }
            $src = Join-Path $SrcRoot $from
            $dst = Join-Path $pkgDir $to
            if (Test-Path -LiteralPath $src -PathType Container) {
                Copy-TreeFiltered $src $dst
            }
            else {
                New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dst) | Out-Null
                Copy-Item -LiteralPath $src -Destination $dst -Force
            }
        }

        foreach ($item in $cfg.extra) {
            $src = Join-Path $SrcRoot $item.from
            $dst = Join-Path $pkgDir $item.to
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dst) | Out-Null
            Copy-Item -LiteralPath $src -Destination $dst -Force
        }

        Get-ChildItem -LiteralPath (Join-Path $SrcRoot $cfg.bats) -Filter *.bat -File |
            ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $pkgDir $_.Name) -Force }

        Copy-Item -LiteralPath (Join-Path $SrcRoot $cfg.readme) -Destination (Join-Path $pkgDir "先看我.md") -Force

        Set-Content -LiteralPath (Join-Path $pkgDir "version.txt") -Value "$($cfg.package) $ver" -Encoding ASCII

        # 统计与哈希只看包内声明文件，跳过 .deps 依赖缓存和 __pycache__
        $top = @(Get-ChildItem -LiteralPath $pkgDir -Force | Where-Object { $_.Name -ne ".deps" })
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
    foreach ($p in @($DistRoot, $TmpRoot)) {
        if (Test-Path $p) { Remove-Item -LiteralPath $p -Recurse -Force; Write-Ok "removed $p" }
    }
    Get-ChildItem -LiteralPath $RepoRoot -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch '\\\.git\\' } |
        ForEach-Object { Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue }
    Write-Ok "done"
}

$manifest = Get-Manifest
switch ($Command) {
    "check" { Invoke-Check $manifest $Platform }
    "build" { Invoke-Build $manifest $Platform }
    "clean" { Invoke-Clean }
}
