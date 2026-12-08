"""统一的程序目录定位。

- 源码运行：返回包根（src/ 或解压后的包目录）
- PyInstaller exe：返回 exe 所在目录（安装目录）

这样 exe 模式下 data/logs/tmp 都落在安装目录，不会写进 %TEMP% 的临时解包目录。
"""
import sys
from pathlib import Path


def app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def app_data_dir() -> Path:
    """运行时数据目录：<程序根>/_app（配置、日志、WinSW、安装信息都在这）。"""
    return app_root() / "_app"


def resource_path(relative: str) -> Path:
    """只读资源（如 web 页面）：exe 模式从 PyInstaller 解包目录取。"""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", ""))
        return base / relative
    return app_root() / relative
