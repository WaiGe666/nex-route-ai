"""首次安装的配置窗口（tkinter）。"""
import tkinter as tk
from tkinter import ttk

DEFAULT_PORT = "10100"
DEFAULT_PATHS = r"D:\TIS,D:\Relay"


def ask_config(exe_title: str = "RelayExec 中继平台", auto_close_ms: int = 0) -> dict | None:
    """弹出配置窗口，返回 {port,password,enroll,pathAllow}；取消返回 None。"""
    result: dict = {}

    root = tk.Tk()
    root.title(f"{exe_title} - 安装")
    root.resizable(False, False)
    root.geometry("460x300")
    if auto_close_ms:
        root.after(auto_close_ms, root.destroy)

    frame = ttk.Frame(root, padding=18)
    frame.pack(fill="both", expand=True)

    ttk.Label(frame, text=exe_title, font=("Microsoft YaHei", 14, "bold")).grid(
        row=0, column=0, columnspan=2, sticky="w", pady=(0, 4)
    )
    ttk.Label(frame, text="首次安装：填写下面的参数，点“开始安装”。", foreground="#666").grid(
        row=1, column=0, columnspan=2, sticky="w", pady=(0, 12)
    )

    port_var = tk.StringVar(value=DEFAULT_PORT)
    pw_var = tk.StringVar()
    enroll_var = tk.StringVar()
    path_var = tk.StringVar(value=DEFAULT_PATHS)

    rows = [
        ("监听端口", port_var, "默认 10100"),
        ("管理员密码", pw_var, "留空则随机生成"),
        ("注册密钥", enroll_var, "留空则随机生成"),
        ("允许目录", path_var, "逗号分隔"),
    ]
    for i, (label, var, hint) in enumerate(rows, start=2):
        ttk.Label(frame, text=label).grid(row=i, column=0, sticky="w", pady=4)
        entry = ttk.Entry(frame, textvariable=var, width=32)
        entry.grid(row=i, column=1, sticky="we", pady=4)
        ttk.Label(frame, text=hint, foreground="#999", font=("Microsoft YaHei", 8)).grid(
            row=i, column=2, sticky="w", padx=(8, 0)
        )
        if label == "管理员密码":
            entry.focus_set()

    btn_row = ttk.Frame(frame)
    btn_row.grid(row=6, column=0, columnspan=3, sticky="e", pady=(16, 0))

    def on_ok() -> None:
        port_text = port_var.get().strip()
        if not port_text.isdigit() or not (1 <= int(port_text) <= 65535):
            from tkinter import messagebox

            messagebox.showerror("参数错误", "端口必须是 1-65535 的数字")
            return
        result.update(
            port=int(port_text),
            password=pw_var.get(),
            enroll=enroll_var.get(),
            pathAllow=[p.strip() for p in path_var.get().split(",") if p.strip()],
        )
        root.destroy()

    def on_cancel() -> None:
        root.destroy()

    ttk.Button(btn_row, text="开始安装", command=on_ok).pack(side="left", padx=(0, 8))
    ttk.Button(btn_row, text="取消", command=on_cancel).pack(side="left")
    root.protocol("WM_DELETE_WINDOW", on_cancel)
    root.mainloop()
    return result or None
