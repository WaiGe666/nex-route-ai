import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / ".deps")]

from PyInstaller.__main__ import run  # noqa: E402

raise SystemExit(run(sys.argv[1:]))
