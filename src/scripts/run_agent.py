import json
import secrets
import sys
from pathlib import Path

# 源码模式：把 src 和 .deps 放进 sys.path；exe 模式由 PyInstaller 处理
if not getattr(sys, "frozen", False):
    _src = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(_src), str(_src / ".deps")]

from shared import service  # noqa: E402
from shared.paths import app_root  # noqa: E402
from shared.protocol.config_models import AgentConfig  # noqa: E402

ROOT = app_root()
SERVICE_NAME = service.AGENT_SERVICE_NAME
EXE_NAME = "RelayAgent.exe"


def _message(title: str, text: str) -> None:
    import ctypes

    try:
        ctypes.windll.user32.MessageBoxW(0, text, title, 0x40)
    except Exception:  # noqa: BLE001
        print(f"{title}: {text}")


def _access_package() -> dict:
    for name in ("relay-access.json", "接入包.json"):
        path = ROOT / name
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8-sig"))
            except Exception:  # noqa: BLE001
                return {}
    return {}


def _config_path() -> Path:
    return ROOT / "relay_agent" / "config" / "agent_config.json"


def _ensure_config() -> bool:
    pkg = _access_package()
    cfg_path = _config_path()
    cfg: AgentConfig | None = None
    if cfg_path.exists():
        try:
            cfg = AgentConfig(**json.loads(cfg_path.read_text(encoding="utf-8-sig")))
        except Exception:  # noqa: BLE001
            cfg = None

    # 有接入包就以它为准（覆盖地址/密钥，并重新注册）
    if pkg.get("relayUrl") and pkg.get("enrollSecret"):
        if cfg is None:
            cfg = AgentConfig(
                localToken=secrets.token_hex(16),
                pythonPath="",
                pathAllow=[],
            )
        cfg.relayUrl = pkg["relayUrl"]
        cfg.agentSecret = pkg["enrollSecret"]
        cfg.serverId = ""
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        cfg_path.write_text(
            json.dumps(cfg.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return True

    if cfg is not None:
        return True

    _message(
        "RelayExec Agent",
        "未找到接入包。\n\n"
        "请在中转机面板点「生成接入包」，把内容保存为 relay-access.json，"
        "放到本程序所在目录，然后重新双击 RelayAgent.exe。",
    )
    return False


def _run_foreground() -> None:
    from relay_agent.agent_core.main import main as agent_main

    agent_main()


def _install() -> None:
    if not service.is_admin():
        if service.elevate(["--install"]):
            return
        _message("RelayExec Agent", "需要管理员权限才能注册服务。请右键“以管理员身份运行”。")
        return
    if not _ensure_config():
        return
    if not service.has_winsw():
        _message("RelayExec Agent", "缺少 WinSW.exe，无法注册为 Windows 服务。")
        return
    print("正在注册服务 RelayExecAgent ...")
    try:
        service.install_service(SERVICE_NAME, EXE_NAME)
    except Exception as exc:  # noqa: BLE001
        _message("RelayExec Agent", f"注册服务失败：\n{exc}\n\n详见 logs\\install.log")
        return
    _message("RelayExec Agent", "已注册为 Windows 服务并在后台运行。\n\n看中转机面板「服务器」页确认是否在线。")


def main() -> None:
    args = sys.argv[1:]
    if "--service" in args or "--run" in args:
        _run_foreground()
        return
    if "--uninstall" in args:
        service.uninstall_service(SERVICE_NAME)
        print("服务已卸载")
        return
    if "--install" in args or not args:
        _install()
        return
    print("用法: RelayAgent.exe [--install|--uninstall|--run]")


if __name__ == "__main__":
    main()
