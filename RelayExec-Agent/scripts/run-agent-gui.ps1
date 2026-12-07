$root = Split-Path -Parent $PSScriptRoot
$env:PYTHONPATH = "$root;$root\.deps"
python -c "from relay_agent.agent_gui.app import main; main()"
