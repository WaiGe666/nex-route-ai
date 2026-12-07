$root = Split-Path -Parent $PSScriptRoot
python (Join-Path $root 'tools\e2e\run_e2e.py')
exit $LASTEXITCODE
