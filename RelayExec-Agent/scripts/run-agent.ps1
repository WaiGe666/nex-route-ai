$root = Split-Path -Parent $PSScriptRoot
python (Join-Path $root 'scripts\run_agent.py')
