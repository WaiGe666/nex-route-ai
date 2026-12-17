"""首次安装窗口：填参数 -> 窗口内逐行显示安装进度。"""
import threading

DEFAULT_PORT = "10100"


def run_install_window(install_fn, title: str = "RelayExec 中继平台") -> dict | None:
    """install_fn(values, log) -> dict；返回 {ok, error, info}。

    tkinter 在函数内导入：即使运行环境缺 Tcl/Tk，也只影响弹窗，不影响服务启动。
    """
    import tkinter as tk
    from tkinter import ttk

    state: dict = {"ok": False, "error": "", "info": None}
    root = tk.Tk()
    root.title(f"{title} - 首次安装")
    root.resizable(False, False)
    root.geometry("560x430")

    frame = ttk.Frame(root, padding=16)
    frame.pack(fill="both", expand=True)

    ttk.Label(frame, text=title, font=("Microsoft YaHei", 15, "bold")).pack(anchor="w")
    ttk.Label(frame, text="首次安装：填端口和密码，点“开始安装”。", foreground="#666").pack(
        anchor="w", pady=(2, 12)
    )

    form = ttk.Frame(frame)
    form.pack(fill="x")

    port_var = tk.StringVar(value=DEFAULT_PORT)
    user_var = tk.StringVar(value="admin")
    pw_var = tk.StringVar()
    enroll_var = tk.StringVar()

    ttk.Label(form, text="管理员账号").grid(row=0, column=0, sticky="w", pady=5)
    user_entry = ttk.Entry(form, textvariable=user_var, width=28)
    user_entry.grid(row=0, column=1, columnspan=2, sticky="w", pady=5)
    ttk.Label(form, text="默认 admin", foreground="#999", font=("Microsoft YaHei", 8)).grid(
        row=0, column=3, sticky="w", padx=8
    )

    ttk.Label(form, text="管理员密码").grid(row=1, column=0, sticky="w", pady=5)
    pw_entry = ttk.Entry(form, textvariable=pw_var, width=28)
    pw_entry.grid(row=1, column=1, columnspan=2, sticky="w", pady=5)
    ttk.Label(form, text="至少 6 位（明文显示，便于核对）", foreground="#999", font=("Microsoft YaHei", 8)).grid(
        row=1, column=3, sticky="w", padx=8
    )
    pw_entry.focus_set()

    ttk.Label(form, text="监听端口").grid(row=2, column=0, sticky="w", pady=5)
    port_entry = ttk.Entry(form, textvariable=port_var, width=18)
    port_entry.grid(row=2, column=1, sticky="w", pady=5)
    ttk.Label(form, text="默认 10100", foreground="#999", font=("Microsoft YaHei", 8)).grid(
        row=2, column=2, sticky="w", padx=8
    )

    ttk.Label(form, text="注册密钥").grid(row=3, column=0, sticky="w", pady=5)
    enroll_entry = ttk.Entry(form, textvariable=enroll_var, width=28)
    enroll_entry.grid(row=3, column=1, columnspan=2, sticky="w", pady=5)
    ttk.Label(form, text="留空自动生成", foreground="#999", font=("Microsoft YaHei", 8)).grid(
        row=3, column=3, sticky="w", padx=8
    )

    btns = ttk.Frame(frame)
    btns.pack(fill="x", pady=(10, 8))
    start_btn = ttk.Button(btns, text="开始安装", width=14)
    start_btn.pack(side="left")

    log_box = tk.Text(frame, height=12, font=("Consolas", 9), bg="#0f172a", fg="#d1e7ff", relief="flat")
    log_box.pack(fill="both", expand=True, pady=(6, 0))
    log_box.configure(state="disabled")

    def log(msg: str) -> None:
        def append() -> None:
            log_box.configure(state="normal")
            log_box.insert("end", f"{msg}\n")
            log_box.see("end")
            log_box.configure(state="disabled")

        root.after(0, append)

    def set_busy(busy: bool) -> None:
        state_flag = "disabled" if busy else "normal"
        user_entry.configure(state=state_flag)
        port_entry.configure(state=state_flag)
        pw_entry.configure(state=state_flag)
        enroll_entry.configure(state=state_flag)
        start_btn.configure(state=state_flag)

    def finish() -> None:
        set_busy(False)
        if state["ok"]:
            info = state["info"] or {}
            port = info.get("port", DEFAULT_PORT)
            password = info.get("password", "")
            start_btn.configure(text="打开面板", command=lambda: _open_panel(port))
            log("")
            log("=" * 46)
            log("安装成功")
            log(f"面板：http://127.0.0.1:{port}/admin/")
            log("账号：admin")
            log(f"密码：{password}")
            log("（也写入了安装目录的 首次安装.txt）")
            log("=" * 46)
            _open_panel(port)
        else:
            log("")
            log(f"[失败] 已回滚到安装前状态：{state['error']}")
            log("详见 logs\\install.log")
            start_btn.configure(text="重试", command=on_start)

    def _open_panel(port: int) -> None:
        try:
            import os

            os.startfile(f"http://127.0.0.1:{port}/admin/")
        except Exception:  # noqa: BLE001
            pass

    def worker(values: dict) -> None:
        try:
            info = install_fn(values, log)
            state.update(ok=True, info=info or {})
        except Exception as exc:  # noqa: BLE001
            state.update(ok=False, error=str(exc))
        finally:
            root.after(0, finish)

    def on_start() -> None:
        port_text = port_var.get().strip()
        if not port_text.isdigit() or not (1 <= int(port_text) <= 65535):
            log("[错误] 端口必须是 1-65535 的数字")
            return
        user = user_var.get().strip()
        if not user:
            log("[错误] 管理员账号不能为空")
            return
        password = pw_var.get().strip()
        if not password:
            log("[错误] 请填写管理员密码")
            return
        if len(password) < 6:
            log("[错误] 密码至少 6 位")
            return
        start_btn.configure(text="安装中...")
        set_busy(True)
        log(f"开始安装（账号 {user}，端口 {port_text}）...")
        values = {
            "user": user,
            "port": int(port_text),
            "password": password,
            "enroll": enroll_var.get().strip(),
            "pathAllow": [],
        }
        threading.Thread(target=worker, args=(values,), daemon=True).start()

    start_btn.configure(command=on_start)
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()
    return state


def run_progress_window(install_fn, title: str = "RelayExec Agent") -> dict:
    """只显示进度的安装窗口：自动开始，install_fn(log) -> info。"""
    import tkinter as tk
    from tkinter import ttk

    state: dict = {"ok": False, "error": "", "info": None}
    root = tk.Tk()
    root.title(f"{title} - 安装")
    root.resizable(False, False)
    root.geometry("560x400")

    frame = ttk.Frame(root, padding=16)
    frame.pack(fill="both", expand=True)

    ttk.Label(frame, text=title, font=("Microsoft YaHei", 15, "bold")).pack(anchor="w")
    ttk.Label(frame, text="正在安装，请稍候...", foreground="#666").pack(anchor="w", pady=(2, 10))

    log_box = tk.Text(frame, height=13, font=("Consolas", 9), bg="#0f172a", fg="#d1e7ff", relief="flat")
    log_box.pack(fill="both", expand=True)
    log_box.configure(state="disabled")

    close_btn = ttk.Button(frame, text="关闭", state="disabled", command=root.destroy)
    close_btn.pack(anchor="e", pady=(8, 0))

    def log(msg: str) -> None:
        def append() -> None:
            log_box.configure(state="normal")
            log_box.insert("end", f"{msg}\n")
            log_box.see("end")
            log_box.configure(state="disabled")

        root.after(0, append)

    def finish() -> None:
        if state["ok"]:
            log("")
            log("=" * 46)
            log("安装成功，Agent 已在后台运行")
            log("回中转机面板「服务器」页确认是否在线。")
            log("=" * 46)
        else:
            log("")
            log(f"[失败] {state['error']}")
            log("详见 logs\\install.log")
        close_btn.configure(state="normal")

    def worker() -> None:
        try:
            state.update(ok=True, info=install_fn(log) or {})
        except Exception as exc:  # noqa: BLE001
            state.update(ok=False, error=str(exc))
        finally:
            root.after(0, finish)

    threading.Thread(target=worker, daemon=True).start()
    root.protocol("WM_DELETE_WINDOW", lambda: None)
    root.mainloop()
    return state


def run_agent_install_window(
    install_fn,
    relay_url: str,
    title: str = "RelayExec Agent",
    default_port: int = 10101,
) -> dict:
    """Agent 安装窗口：显示中继地址，设置本机管理员账号密码和本地端口，再显示进度。"""
    import tkinter as tk
    from tkinter import ttk

    state: dict = {"ok": False, "error": "", "info": None}
    root = tk.Tk()
    root.title(f"{title} - 安装")
    root.resizable(False, False)
    root.geometry("600x520")

    frame = ttk.Frame(root, padding=16)
    frame.pack(fill="both", expand=True)

    ttk.Label(frame, text=title, font=("Microsoft YaHei", 15, "bold")).pack(anchor="w")
    ttk.Label(
        frame,
        text=f"设置本机管理账号（安装后用它在 127.0.0.1:{default_port}/admin/ 查看执行记录和改权限）",
        foreground="#666",
    ).pack(anchor="w", pady=(2, 10))

    form = ttk.Frame(frame)
    form.pack(fill="x")

    ttk.Label(form, text="中继地址").grid(row=0, column=0, sticky="w", pady=4)
    ttk.Label(form, text=relay_url or "(未找到接入包)", foreground="#999").grid(
        row=0, column=1, columnspan=2, sticky="w", padx=8
    )

    user_var = tk.StringVar(value="admin")
    pw_var = tk.StringVar()
    port_var = tk.StringVar(value=str(default_port))
    ttk.Label(form, text="管理员账号").grid(row=1, column=0, sticky="w", pady=4)
    ttk.Entry(form, textvariable=user_var, width=24).grid(row=1, column=1, sticky="w", padx=8)

    ttk.Label(form, text="管理员密码").grid(row=2, column=0, sticky="w", pady=4)
    pw_entry = ttk.Entry(form, textvariable=pw_var, width=24)
    pw_entry.grid(row=2, column=1, sticky="w", padx=8)
    ttk.Label(form, text="至少 6 位（明文显示，便于核对）", foreground="#999", font=("Microsoft YaHei", 8)).grid(
        row=2, column=2, sticky="w"
    )
    pw_entry.focus_set()

    ttk.Label(form, text="本地端口").grid(row=3, column=0, sticky="w", pady=4)
    port_entry = ttk.Entry(form, textvariable=port_var, width=12)
    port_entry.grid(row=3, column=1, sticky="w", padx=8)
    ttk.Label(
        form,
        text=f"默认 {default_port}，被占用可改成别的端口",
        foreground="#999",
        font=("Microsoft YaHei", 8),
    ).grid(row=3, column=2, sticky="w")

    btns = ttk.Frame(frame)
    btns.pack(fill="x", pady=(10, 8))
    start_btn = ttk.Button(btns, text="开始安装", width=14)
    start_btn.pack(side="left")

    log_box = tk.Text(frame, height=11, font=("Consolas", 9), bg="#0f172a", fg="#d1e7ff", relief="flat")
    log_box.pack(fill="both", expand=True)
    log_box.configure(state="disabled")

    def log(msg: str) -> None:
        def append() -> None:
            log_box.configure(state="normal")
            log_box.insert("end", f"{msg}\n")
            log_box.see("end")
            log_box.configure(state="disabled")

        root.after(0, append)

    def set_busy(busy: bool) -> None:
        start_btn.configure(state="disabled" if busy else "normal")

    def finish() -> None:
        start_btn.configure(state="normal")
        if state["ok"]:
            info = state["info"] or {}
            port = info.get("port", default_port)
            log("")
            log("=" * 46)
            log("安装成功，Agent 已在后台运行")
            log(f"面板：http://127.0.0.1:{port}/admin/")
            log("用刚设置的账号密码登录")
            log("=" * 46)
            start_btn.configure(text="关闭", command=root.destroy)
        else:
            log("")
            log(f"[失败] {state['error']}")
            log("详见 _app\\logs\\install.log")
            start_btn.configure(text="重试", command=on_start)

    def worker(values: dict) -> None:
        try:
            state.update(ok=True, info=install_fn(values, log) or {})
        except Exception as exc:  # noqa: BLE001
            state.update(ok=False, error=str(exc))
        finally:
            root.after(0, finish)

    def on_start() -> None:
        user = user_var.get().strip()
        password = pw_var.get().strip()
        port_text = port_var.get().strip()
        if not user:
            log("[错误] 管理员账号不能为空")
            return
        if len(password) < 6:
            log("[错误] 密码至少 6 位")
            return
        if not port_text.isdigit() or not (1 <= int(port_text) <= 65535):
            log("[错误] 端口必须是 1-65535 的数字")
            return
        start_btn.configure(text="安装中...", state="disabled")
        log(f"开始安装（端口 {port_text}）...")
        values = {"user": user, "password": password, "port": int(port_text)}
        threading.Thread(target=worker, args=(values,), daemon=True).start()

    start_btn.configure(command=on_start)
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()
    return state


def selftest() -> None:
    """验证 tkinter 在 exe 里可用：开窗口，1.5 秒自动关。"""
    import tkinter as tk

    root = tk.Tk()
    root.title("tk selftest")
    root.geometry("240x120")
    tk.Label(root, text="tkinter ok").pack(expand=True)
    root.after(1500, root.destroy)
    root.mainloop()
