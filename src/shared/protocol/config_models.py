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
    enableShellExec: bool = True
    enablePythonExec: bool = True
    enableFileUpload: bool = True
    enableFileDownload: bool = True
    enableFileDelete: bool = False
    enableSystemOp: bool = False


class WhitelistEntry(BaseModel):
    clientId: str
    name: str = ""
    enable: bool = True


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
