# -*- mode: python ; coding: utf-8 -*-
"""RelayExec Agent exe（onedir，含 playwright driver）。

从仓库根执行：
  python -m PyInstaller --noconfirm --clean --distpath dist/exe --workpath build/tmp/pyinstaller build/relay-agent.spec
"""
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

SRC = Path(SPECPATH).parent / "src"
DEPS = Path(SPECPATH).parent / "dist" / "RelayExec-Agent" / ".deps"

hiddenimports = collect_submodules("uvicorn") + collect_submodules("playwright") + [
    "shared.paths",
    "relay_agent.agent_core.main",
    "relay_agent.gui.app_window",
    "typing_extensions",
    "yaml",
    "websockets",
]

datas = collect_data_files("playwright") + [
    (str(SRC / "relay_agent" / "web"), "relay_agent/web"),
    (str(DEPS / "typing_extensions.py"), "."),
]

a = Analysis(
    [str(SRC / "scripts" / "run_agent.py")],
    pathex=[str(SRC), str(DEPS)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PyQt5", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="RelayAgent",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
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
    name="RelayAgent",
)
