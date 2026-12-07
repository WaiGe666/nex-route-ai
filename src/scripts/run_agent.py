import sys
from pathlib import Path

# 源码模式：把 src 和 .deps 放进 sys.path；exe 模式由 PyInstaller 处理
if not getattr(sys, "frozen", False):
    _src = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(_src), str(_src / ".deps")]

from relay_agent.agent_core.main import main  # noqa: E402

if __name__ == "__main__":
    main()
