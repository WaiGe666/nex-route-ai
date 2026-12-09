from pydantic import BaseModel, Field


class ServerEntry(BaseModel):
    name: str = ""
    agentSecret: str
    projectTag: str = ""
    enable: bool = True
    agentVersion: str = ""
    note: str = ""
    lastIp: str = ""
    lastSeenAt: float = 0


class ClientEntry(BaseModel):
    name: str = ""
    enable: bool = True
    allowServerIds: list[str] = Field(default_factory=list)
    allowTools: list[str] = Field(default_factory=list)


class Limits(BaseModel):
    perClientQps: int = 5
    perServerConcurrency: int = 2
    queueSize: int = 20


class TlsConfig(BaseModel):
    enabled: bool = False
    cert: str = ""
    key: str = ""


class RelayConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 10100
    # 对外访问地址（生成接入包用），例如 http://120.55.95.176:10100
    # 为空时按访问面板的 Host 自动推断
    publicUrl: str = ""
    globalEnabled: bool = True
    adminUser: str = "admin"
    adminPasswordSha256: str = ""
    enrollEnabled: bool = True
    enrollSecret: str = "enroll-2026"
    ipAllow: list[str] = Field(default_factory=list)
    tls: TlsConfig = Field(default_factory=TlsConfig)
    syncWaitSeconds: int = 20
    limits: Limits = Field(default_factory=Limits)
    pathAllow: list[str] = Field(default_factory=list)
    auditRetainMonths: int = 6


class Switches(BaseModel):
    enableAgent: bool = True
    enableShellExec: bool = False
    enablePythonExec: bool = False
    enableFileUpload: bool = True
    enableFileDownload: bool = True
    enableFileDelete: bool = False
    enableSystemOp: bool = False


class WhitelistEntry(BaseModel):
    clientId: str
    name: str = ""
    enable: bool = True


class DbPermissions(BaseModel):
    select: bool = True
    insert: bool = True
    update: bool = True
    delete: bool = False
    merge: bool = True
    create: bool = True
    alter: bool = True
    drop: bool = False
    truncate: bool = False
    exec: bool = True
    comment: bool = True


class FilePermissions(BaseModel):
    read: bool = True
    write: bool = True
    delete: bool = False
    download: bool = True


class ExecPermissions(BaseModel):
    shell: bool = False
    python: bool = False


class SystemPermissions(BaseModel):
    service: bool = True


class BrowserPermissions(BaseModel):
    read: bool = True  # tabs/snapshot/get_text/screenshot/bookmarks/history
    control: bool = True  # open/navigate/close


class Permissions(BaseModel):
    db: DbPermissions = Field(default_factory=DbPermissions)
    files: FilePermissions = Field(default_factory=FilePermissions)
    exec: ExecPermissions = Field(default_factory=ExecPermissions)
    system: SystemPermissions = Field(default_factory=SystemPermissions)
    browser: BrowserPermissions = Field(default_factory=BrowserPermissions)


class DatabaseConfig(BaseModel):
    connectionString: str = (
        "Server=localhost,1433;Database=TIS_HF_CAIJI;User Id=sa;Password=;TrustServerCertificate=True"
    )
    commandTimeout: int = 30
    maxRows: int = 200
    readOnly: bool = False


class AgentConfig(BaseModel):
    relayUrl: str = "ws://127.0.0.1:10100/ws/agent"
    serverId: str = ""
    agentSecret: str = "enroll-2026"
    localApiHost: str = "127.0.0.1"
    localApiPort: int = 10101
    localToken: str = "change-me-local"
    pythonPath: str = r"D:\TIS\Software\Python\python.exe"
    maxConcurrency: int = 4
    perClientConcurrency: int = 2
    queueSize: int = 20
    pathAllow: list[str] = Field(default_factory=list)
    switches: Switches = Field(default_factory=Switches)
    whitelistEnabled: bool = False
    whitelist: list[WhitelistEntry] = Field(default_factory=list)
    adminUser: str = "admin"
    adminPasswordSha256: str = ""
    permissions: Permissions = Field(default_factory=Permissions)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    historyLimit: int = 2000
