# -*- mode: python ; coding: utf-8 -*-
"""RelayExec Server exe（onedir）。

从仓库根执行：
  python -m PyInstaller --noconfirm --clean --distpath dist/exe --workpath build/tmp/pyinstaller build/relay-server.spec
"""
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

SRC = Path(SPECPATH).parent / "src"
# 构建机的依赖目录（安装脚本装到包内 .deps）
DEPS = Path(SPECPATH).parent / "dist" / "RelayExec-Server" / ".deps"

hiddenimports = collect_submodules("uvicorn") + [
    "shared.paths",
    "relay_server.app.main",
    "typing_extensions",
    "yaml",
]

a = Analysis(
    [str(SRC / "scripts" / "run_server.py")],
    pathex=[str(SRC), str(DEPS)],
    binaries=[],
    datas=[
        (str(SRC / "relay_server" / "web"), "relay_server/web"),
        # PyInstaller 在中文/非标准路径下偶尔漏收单文件模块，这里显式带上
        (str(DEPS / "typing_extensions.py"), "."),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["playwright", "PyQt5", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="RelayServer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="RelayServer",
)
