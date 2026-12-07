# Install dependencies into local .deps (venv module is unavailable in pyenv build)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$deps = Join-Path $root '.deps'
if (-not (Test-Path $deps)) { New-Item -ItemType Directory -Path $deps | Out-Null }
python -m pip install --target $deps -i https://pypi.tuna.tsinghua.edu.cn/simple -r (Join-Path $root 'requirements.txt')
python -m pip install --target $deps -i https://pypi.tuna.tsinghua.edu.cn/simple -r (Join-Path $root 'requirements-dev.txt')
Write-Host 'bootstrap done -> .deps'
