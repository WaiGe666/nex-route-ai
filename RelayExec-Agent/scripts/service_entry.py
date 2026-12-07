import sys
from pathlib import Path

if not getattr(sys, "frozen", False):
    ROOT = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(ROOT), str(ROOT / ".deps")]

from relay_agent.agent_core.main import main  # noqa: E402

main()
