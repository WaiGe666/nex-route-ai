$root = Split-Path -Parent $PSScriptRoot
python (Join-Path $root 'scripts\run_tests.py')
exit $LASTEXITCODE
