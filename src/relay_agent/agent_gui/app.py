import json
import os
import sys
import time
from pathlib import Path

import PyQt5

FROZEN = bool(getattr(sys, "frozen", False))


def app_base_dir() -> Path:
    if FROZEN:
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


if not FROZEN:
    _qt_plugins = Path(PyQt5.__file__).resolve().parent / "Qt5" / "plugins"
    os.environ.setdefault("QT_PLUGIN_PATH", str(_qt_plugins))
    os.environ.setdefault("QT_QPA_PLATFORM_PLUGIN_PATH", str(_qt_plugins / "platforms"))

from PyQt5.QtCore import Qt, QTimer, QUrl
from PyQt5.QtGui import QDesktopServices, QFont
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStyle,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from relay_agent.agent_gui.api_client import LocalApi

SWITCHES = [
    ("enableAgent", "总控开关", "关闭后中继无法向本机下发任何任务", "high"),
    ("enableShellExec", "允许 Shell 命令", "允许执行 PowerShell / CMD 命令", "high"),
    ("enablePythonExec", "允许 Python 脚本", "允许下发并执行 Python 脚本", "mid"),
    ("enableFileUpload", "允许文件上传", "允许把文件写入本机指定目录", "mid"),
    ("enableFileDownload", "允许文件下载", "允许读取本机指定目录的文件", "mid"),
    ("enableFileDelete", "允许删除文件", "允许删除单个文件，默认关闭", "high"),
    ("enableSystemOp", "允许系统级操作", "允许启停 Windows 服务，默认关闭", "high"),
]

RISK_TEXT = {"high": "高危", "mid": "中危", "low": "低危"}
SWITCH_TITLES = {key: title for key, title, _, _ in SWITCHES}

QSS = """
QWidget { font-family: "Microsoft YaHei"; font-size: 13px; color: #303133; }
QMainWindow, #Root { background: #f2f4f8; }
#Header { background: #1f2d3d; }
#AppTitle { color: #ffffff; font-size: 17px; font-weight: 600; }
#AppSub { color: #9fb0c0; font-size: 12px; }
#StatusPill { border-radius: 10px; padding: 2px 12px; font-size: 12px; color: #fff; background: #909399; }
#StatusPill[state="online"] { background: #67C23A; }
#StatusPill[state="offline"] { background: #F56C6C; }
#HeaderInfo { color: #c8d3de; font-size: 12px; }
QTabWidget::pane { border: 0; background: transparent; }
QTabBar::tab { background: transparent; padding: 9px 18px; margin-right: 4px; color: #606266; border-radius: 6px; }
QTabBar::tab:selected { background: #ffffff; color: #409EFF; font-weight: 600; }
QTabBar::tab:hover { color: #409EFF; }
QFrame#Card { background: #ffffff; border: 1px solid #e4e7ed; border-radius: 10px; }
QLabel#CardLabel { color: #909399; font-size: 12px; }
QLabel#StatValue { font-size: 18px; font-weight: 700; color: #1f2d3d; }
QLabel#SectionTitle { font-size: 14px; font-weight: 600; color: #1f2d3d; }
QLabel#Hint { color: #909399; font-size: 12px; }
QLabel[risk="high"] { background: #fef0f0; color: #F56C6C; border-radius: 8px; padding: 1px 8px; font-size: 11px; }
QLabel[risk="mid"] { background: #fdf6ec; color: #E6A23C; border-radius: 8px; padding: 1px 8px; font-size: 11px; }
QFrame#SwitchRow { background: #ffffff; border: 1px solid #e4e7ed; border-radius: 8px; }
QPushButton { background: #ffffff; border: 1px solid #dcdfe6; border-radius: 6px; padding: 6px 14px; }
QPushButton:hover { border-color: #409EFF; color: #409EFF; }
QPushButton#Primary { background: #409EFF; border-color: #409EFF; color: #ffffff; }
QPushButton#Primary:hover { background: #66b1ff; }
QPushButton#Danger { background: #F56C6C; border-color: #F56C6C; color: #ffffff; }
QPushButton#Danger:hover { background: #f78989; }
QPushButton#Ghost { background: transparent; border-color: transparent; color: #909399; }
QPushButton#Ghost:hover { color: #409EFF; }
QLineEdit, QComboBox, QSpinBox { background: #ffffff; border: 1px solid #dcdfe6; border-radius: 6px; padding: 6px 10px; }
QLineEdit:focus, QComboBox:focus { border-color: #409EFF; }
QTableWidget { background: #ffffff; border: 1px solid #e4e7ed; border-radius: 8px; gridline-color: #f0f2f5; }
QTableWidget::item { padding: 6px; }
QTableWidget::item:selected { background: #ecf5ff; color: #303133; }
QHeaderView::section { background: #fafbfc; border: 0; border-bottom: 1px solid #e4e7ed; padding: 8px; color: #909399; font-weight: 600; }
QPlainTextEdit { background: #1e1e1e; color: #d4d4d4; border-radius: 8px; font-family: Consolas, "Courier New"; font-size: 12px; padding: 8px; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 18px; height: 18px; border: 1px solid #dcdfe6; border-radius: 4px; background: #fff; }
QCheckBox::indicator:checked { background: #409EFF; border-color: #409EFF; }
QScrollArea { border: 0; background: transparent; }
QStatusBar { background: #ffffff; color: #909399; border-top: 1px solid #e4e7ed; }
"""


class MainWindow(QMainWindow):
    def __init__(self, api: LocalApi) -> None:
        super().__init__()
        self.api = api
        self._loading = False
        self.switch_dirty = False
        self._settings_loaded = False
        self._log_raw = ""
        self.switch_boxes: dict[str, QCheckBox] = {}
        self.setWindowTitle("RelayExec Agent 管理端")
        self.resize(1080, 720)
        self.setMinimumSize(960, 640)
        self.setStyleSheet(QSS)
        self._build_ui()
        self._build_tray()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_all)
        self.timer.start(3000)

    # ------------- layout -------------
    def _build_ui(self) -> None:
        root = QWidget(objectName="Root")
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._header())

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.addTab(self._page_overview(), "概览")
        self.tabs.addTab(self._page_switches(), "开关管理")
        self.tabs.addTab(self._page_whitelist(), "ClientId 白名单")
        self.tabs.addTab(self._page_tasks(), "任务监控")
        self.tabs.addTab(self._page_logs(), "日志")
        self.tabs.addTab(self._page_settings(), "设置")
        self.tabs.currentChanged.connect(self._on_tab)
        layout.addWidget(self.tabs, 1)

        self.setCentralWidget(root)
        self.statusBar().showMessage("正在连接本地服务…")
        self.setStatusBar(self.statusBar())

    def _header(self) -> QWidget:
        bar = QWidget(objectName="Header")
        bar.setFixedHeight(64)
        row = QHBoxLayout(bar)
        row.setContentsMargins(20, 10, 20, 10)
        left = QVBoxLayout()
        left.setSpacing(2)
        title = QLabel("RelayExec Agent", objectName="AppTitle")
        sub = QLabel("反向远程执行 · 本机管理端", objectName="AppSub")
        left.addWidget(title)
        left.addWidget(sub)
        row.addLayout(left)
        row.addStretch(1)
        self.lb_state = QLabel("离线", objectName="StatusPill")
        self.lb_state.setProperty("state", "offline")
        self.lb_header = QLabel("serverId：-", objectName="HeaderInfo")
        row.addWidget(self.lb_header)
        row.addSpacing(10)
        row.addWidget(self.lb_state)
        return bar

    def _card(self, label: str, value: str) -> tuple[QFrame, QLabel]:
        card = QFrame(objectName="Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(4)
        cap = QLabel(label, objectName="CardLabel")
        val = QLabel(value, objectName="StatValue")
        val.setWordWrap(True)
        lay.addWidget(cap)
        lay.addWidget(val)
        return card, val

    def _page_overview(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(12)

        grid = QGridLayout()
        grid.setSpacing(12)
        c1, self.ov_state = self._card("连接状态", "离线")
        c2, self.ov_server = self._card("serverId", "-")
        c3, self.ov_tasks = self._card("运行任务", "0")
        c4, self.ov_relay = self._card("中继地址", "-")
        grid.addWidget(c1, 0, 0)
        grid.addWidget(c2, 0, 1)
        grid.addWidget(c3, 0, 2)
        grid.addWidget(c4, 0, 3)
        outer.addLayout(grid)

        master = QFrame(objectName="Card")
        ml = QHBoxLayout(master)
        ml.setContentsMargins(18, 14, 18, 14)
        text = QVBoxLayout()
        text.setSpacing(2)
        text.addWidget(QLabel("总控开关", objectName="SectionTitle"))
        text.addWidget(QLabel("关闭后仅保留心跳，中继无法下发任何任务", objectName="Hint"))
        ml.addLayout(text)
        ml.addStretch(1)
        self.ov_master = QCheckBox("启用")
        self.ov_master.stateChanged.connect(self._toggle_master)
        ml.addWidget(self.ov_master)
        outer.addWidget(master)

        tip = QFrame(objectName="Card")
        tl = QVBoxLayout(tip)
        tl.setContentsMargins(18, 14, 18, 14)
        tl.setSpacing(4)
        tl.addWidget(QLabel("操作提示", objectName="SectionTitle"))
        tl.addWidget(QLabel("· 开关保存后 2 秒内生效，无需重启服务", objectName="Hint"))
        tl.addWidget(QLabel("· 关闭窗口会最小化到托盘，核心服务继续运行", objectName="Hint"))
        tl.addWidget(QLabel("· 高风险开关建议按需临时开启，用完即关", objectName="Hint"))
        outer.addWidget(tip)
        outer.addStretch(1)
        return page

    def _switch_row(self, key: str, title: str, desc: str, risk: str) -> QFrame:
        row = QFrame(objectName="SwitchRow")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(16, 10, 16, 10)
        text = QVBoxLayout()
        text.setSpacing(2)
        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(QLabel(title, objectName="SectionTitle"))
        badge = QLabel(RISK_TEXT[risk])
        badge.setProperty("risk", risk)
        head.addWidget(badge)
        head.addStretch(1)
        text.addLayout(head)
        text.addWidget(QLabel(desc, objectName="Hint"))
        lay.addLayout(text, 1)
        box = QCheckBox()
        self.switch_boxes[key] = box
        box.stateChanged.connect(self._mark_dirty)
        lay.addWidget(box)
        return row

    def _page_switches(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        for key, title, desc, risk in SWITCHES:
            lay.addWidget(self._switch_row(key, title, desc, risk))
        lay.addStretch(1)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        bar = QHBoxLayout()
        self.lb_dirty = QLabel("", objectName="Hint")
        bar.addWidget(self.lb_dirty)
        bar.addStretch(1)
        revert = QPushButton("撤销更改", objectName="Ghost")
        revert.clicked.connect(self.revert_switches)
        save = QPushButton("保存开关", objectName="Primary")
        save.clicked.connect(self.save_switches)
        bar.addWidget(revert)
        bar.addWidget(save)
        outer.addLayout(bar)
        return page

    def _page_whitelist(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(10)

        self.wl_table = QTableWidget(0, 3)
        self.wl_table.setHorizontalHeaderLabels(["ClientId", "备注", "启用"])
        self.wl_table.verticalHeader().setVisible(False)
        self.wl_table.setAlternatingRowColors(True)
        self.wl_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.wl_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.wl_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        outer.addWidget(self.wl_table, 1)

        row = QHBoxLayout()
        self.wl_id = QLineEdit()
        self.wl_id.setPlaceholderText("ClientId，例如 cli-001")
        self.wl_name = QLineEdit()
        self.wl_name.setPlaceholderText("备注（可选）")
        add = QPushButton("新增", objectName="Primary")
        add.clicked.connect(self.add_whitelist)
        remove = QPushButton("删除选中", objectName="Danger")
        remove.clicked.connect(self.del_whitelist)
        row.addWidget(self.wl_id, 2)
        row.addWidget(self.wl_name, 2)
        row.addWidget(add)
        row.addWidget(remove)
        outer.addLayout(row)

        hint = QLabel("白名单开启后，只有列表内且启用的 ClientId 才能下发任务", objectName="Hint")
        outer.addWidget(hint)
        return page

    def _page_tasks(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(10)
        bar = QHBoxLayout()
        bar.addWidget(QLabel("最近任务", objectName="SectionTitle"))
        bar.addStretch(1)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.refresh_tasks)
        bar.addWidget(refresh)
        outer.addLayout(bar)

        self.task_table = QTableWidget(0, 3)
        self.task_table.setHorizontalHeaderLabels(["任务 ID", "状态", "操作"])
        self.task_table.verticalHeader().setVisible(False)
        self.task_table.setAlternatingRowColors(True)
        self.task_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.task_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.task_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.task_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.task_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        outer.addWidget(self.task_table, 1)
        return page

    def _page_logs(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(10)
        bar = QHBoxLayout()
        self.log_level = QComboBox()
        self.log_level.addItems(["全部", "INFO", "WARNING", "ERROR"])
        self.log_level.currentTextChanged.connect(self._apply_log_filter)
        self.log_kw = QLineEdit()
        self.log_kw.setPlaceholderText("关键字过滤")
        self.log_kw.textChanged.connect(self._apply_log_filter)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.load_logs)
        export = QPushButton("导出")
        export.clicked.connect(self.export_logs)
        bar.addWidget(self.log_level)
        bar.addWidget(self.log_kw, 1)
        bar.addWidget(refresh)
        bar.addWidget(export)
        outer.addLayout(bar)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setFont(QFont("Consolas", 10))
        outer.addWidget(self.log_view, 1)
        return page

    def _page_settings(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(12)

        card = QFrame(objectName="Card")
        form = QFormLayout(card)
        form.setContentsMargins(18, 16, 18, 16)
        form.setSpacing(10)
        form.addRow(QLabel("连接设置", objectName="SectionTitle"))
        self.in_relay = QLineEdit()
        self.in_relay.setPlaceholderText("ws://127.0.0.1:10100/ws/agent")
        self.in_secret = QLineEdit()
        self.in_secret.setEchoMode(QLineEdit.Password)
        self.in_python = QLineEdit()
        self.in_python.setPlaceholderText(r"D:\TIS\Software\Python\python.exe")
        form.addRow("中继地址", self.in_relay)
        form.addRow("Agent 密钥", self.in_secret)
        form.addRow("Python 路径", self.in_python)
        outer.addWidget(card)

        actions = QHBoxLayout()
        save = QPushButton("保存配置", objectName="Primary")
        save.clicked.connect(self.save_settings)
        check = QPushButton("环境自检")
        check.clicked.connect(self.selfcheck)
        open_dir = QPushButton("打开配置目录", objectName="Ghost")
        open_dir.clicked.connect(self.open_config_dir)
        actions.addWidget(save)
        actions.addWidget(check)
        actions.addWidget(open_dir)
        actions.addStretch(1)
        outer.addLayout(actions)

        self.check_box = QPlainTextEdit()
        self.check_box.setReadOnly(True)
        self.check_box.setMaximumHeight(160)
        self.check_box.setPlaceholderText("点击「环境自检」查看 Python、中继连通性与配置状态")
        outer.addWidget(self.check_box)
        outer.addStretch(1)
        return page

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(self)
        self.tray.setIcon(self.style().standardIcon(QStyle.SP_ComputerIcon))
        self.tray.setToolTip("RelayExec Agent")
        menu = QMenu()
        menu.addAction("显示窗口", self.showNormal)
        menu.addAction("退出", QApplication.instance().quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: self.showNormal() if reason == QSystemTrayIcon.DoubleClick else None
        )
        self.tray.show()

    def closeEvent(self, event) -> None:
        event.ignore()
        self.hide()
        self.tray.showMessage("RelayExec", "已最小化到托盘，核心服务继续运行", QSystemTrayIcon.Information, 3000)

    # ------------- data -------------
    def _safe(self, fn) -> None:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "操作失败", f"{exc}\n\n请检查本地 Agent 服务是否运行。")

    def _on_tab(self, index: int) -> None:
        if index == 2:
            self.refresh_whitelist()
        elif index == 3:
            self.refresh_tasks()
        elif index == 4:
            self.load_logs()

    def refresh_all(self) -> None:
        self._safe(self.refresh_status)

    def refresh_status(self) -> None:
        st = self.api.status()
        online = bool(st.get("connected"))
        self.lb_state.setText("在线" if online else "离线")
        self.lb_state.setProperty("state", "online" if online else "offline")
        self.lb_state.style().unpolish(self.lb_state)
        self.lb_state.style().polish(self.lb_state)
        self.lb_header.setText(f"serverId：{st.get('serverId', '-')}")
        self.ov_state.setText("在线" if online else "离线")
        self.ov_server.setText(str(st.get("serverId", "-")))
        self.ov_tasks.setText(str(st.get("tasks", 0)))
        self.ov_relay.setText(str(st.get("relayUrl", "-")))

        cfg = self.api.config()
        if not self._settings_loaded:
            self.in_relay.setText(str(cfg.get("relayUrl", "")))
            self.in_secret.setText(str(cfg.get("agentSecret", "")))
            self.in_python.setText(str(cfg.get("pythonPath", "")))
            self._settings_loaded = True
        switches = cfg.get("switches", {})
        self._loading = True
        for key, box in self.switch_boxes.items():
            if not self.switch_dirty:
                box.setChecked(bool(switches.get(key)))
        self.ov_master.setChecked(bool(switches.get("enableAgent")))
        self._loading = False
        self.statusBar().showMessage(
            f"本地服务 127.0.0.1:10101 · 最后刷新 {time.strftime('%H:%M:%S')}"
        )

    def refresh_whitelist(self) -> None:
        data = self.api.whitelist()
        items = data.get("items", [])
        self.wl_table.clearSpans()
        self.wl_table.setRowCount(len(items))
        for r, item in enumerate(items):
            self.wl_table.setItem(r, 0, QTableWidgetItem(item.get("clientId", "")))
            self.wl_table.setItem(r, 1, QTableWidgetItem(item.get("name", "")))
            self.wl_table.setItem(r, 2, QTableWidgetItem("是" if item.get("enable") else "否"))
        if not items:
            self.wl_table.setRowCount(1)
            self.wl_table.setSpan(0, 0, 1, 3)
            self.wl_table.setItem(0, 0, QTableWidgetItem("暂无白名单，添加后需开启白名单开关"))

    def refresh_tasks(self) -> None:
        items = self.api.tasks().get("items", [])
        self.task_table.clearSpans()
        self.task_table.setRowCount(len(items))
        for r, item in enumerate(items):
            tid = item.get("taskId", "")
            self.task_table.setItem(r, 0, QTableWidgetItem(tid))
            state = "已完成" if item.get("done") else "运行中"
            cell = QTableWidgetItem(state)
            cell.setForeground(Qt.darkGreen if item.get("done") else Qt.blue)
            self.task_table.setItem(r, 1, cell)
            if not item.get("done"):
                btn = QPushButton("终止")
                btn.setObjectName("Danger")
                btn.clicked.connect(lambda _, t=tid: self._safe(lambda: self.api.kill(t)))
                self.task_table.setCellWidget(r, 2, btn)
        if not items:
            self.task_table.setRowCount(1)
            self.task_table.setSpan(0, 0, 1, 3)
            self.task_table.setItem(0, 0, QTableWidgetItem("暂无任务"))

    def load_logs(self) -> None:
        self._log_raw = self.api.logs().get("content", "")
        self._apply_log_filter()

    def _apply_log_filter(self) -> None:
        level = self.log_level.currentText() if hasattr(self, "log_level") else "全部"
        kw = self.log_kw.text().strip().lower() if hasattr(self, "log_kw") else ""
        lines = self._log_raw.splitlines()
        if level != "全部":
            lines = [ln for ln in lines if level in ln]
        if kw:
            lines = [ln for ln in lines if kw in ln.lower()]
        self.log_view.setPlainText("\n".join(lines[-500:]))

    def export_logs(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "导出日志", "agent.log", "Log (*.log *.txt)")
        if not path:
            return
        Path(path).write_text(self.log_view.toPlainText(), encoding="utf-8")
        QMessageBox.information(self, "提示", "日志已导出")

    def _mark_dirty(self) -> None:
        if self._loading:
            return
        self.switch_dirty = True
        self.lb_dirty.setText("有未保存的更改")

    def revert_switches(self) -> None:
        self.switch_dirty = False
        self.lb_dirty.setText("")
        self.refresh_status()
        QMessageBox.information(self, "提示", "已恢复为当前配置")

    def save_switches(self) -> None:
        def run() -> None:
            cfg = self.api.config()
            risky = []
            for key, box in self.switch_boxes.items():
                new = box.isChecked()
                old = bool(cfg.get("switches", {}).get(key))
                if new != old:
                    if key == "enableAgent" and not new:
                        risky.append("关闭总控开关")
                    if key in ("enableFileDelete", "enableSystemOp") and new:
                        risky.append(f"开启「{SWITCH_TITLES[key]}」")
                cfg["switches"][key] = new
            if risky and QMessageBox.question(self, "高风险操作确认", "\n".join(risky) + "\n\n确定继续？") != QMessageBox.Yes:
                return
            self.api.save_config(cfg)
            self.switch_dirty = False
            self.lb_dirty.setText("")
            QMessageBox.information(self, "提示", "开关已保存，2 秒内生效")

        self._safe(run)

    def _toggle_master(self, state: int) -> None:
        if self._loading:
            return
        enabled = state == Qt.Checked
        if not enabled and QMessageBox.question(self, "确认", "关闭总控后中继无法下发任何任务，确定？") != QMessageBox.Yes:
            self._loading = True
            self.ov_master.setChecked(True)
            self._loading = False
            return

        def run() -> None:
            cfg = self.api.config()
            cfg["switches"]["enableAgent"] = enabled
            self.api.save_config(cfg)
            self._loading = True
            self.switch_boxes["enableAgent"].setChecked(enabled)
            self._loading = False
            QMessageBox.information(self, "提示", "总控开关已更新")

        self._safe(run)

    def save_settings(self) -> None:
        def run() -> None:
            cfg = self.api.config()
            cfg["relayUrl"] = self.in_relay.text().strip()
            cfg["agentSecret"] = self.in_secret.text().strip()
            cfg["pythonPath"] = self.in_python.text().strip()
            self.api.save_config(cfg)
            QMessageBox.information(self, "提示", "配置已保存，重连后生效")

        self._safe(run)

    def add_whitelist(self) -> None:
        cid = self.wl_id.text().strip()
        if not cid:
            QMessageBox.information(self, "提示", "请填写 ClientId")
            return
        self._safe(lambda: self.api.add_whitelist(cid, self.wl_name.text().strip()))
        self.wl_id.clear()
        self.wl_name.clear()
        self.refresh_whitelist()

    def del_whitelist(self) -> None:
        rows = self.wl_table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.information(self, "提示", "请先选中一行")
            return
        cid = self.wl_table.item(rows[0].row(), 0).text()
        if QMessageBox.question(self, "确认", f"删除 ClientId {cid}？") != QMessageBox.Yes:
            return
        self._safe(lambda: self.api.del_whitelist(cid))
        self.refresh_whitelist()

    def selfcheck(self) -> None:
        def run() -> None:
            data = self.api.selfcheck()
            self.check_box.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))

        self._safe(run)

    def open_config_dir(self) -> None:
        path = app_base_dir() / ("config" if FROZEN else "relay_agent/config")
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def main() -> None:
    base = app_base_dir()
    config_path = base / ("config/agent_config.json" if FROZEN else "relay_agent/config/agent_config.json")
    token = ""
    if config_path.exists():
        token = json.loads(config_path.read_text(encoding="utf-8")).get("localToken", "")
    app = QApplication(sys.argv)
    window = MainWindow(LocalApi(token=token))
    window.show()
    QTimer.singleShot(300, window.refresh_all)
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
