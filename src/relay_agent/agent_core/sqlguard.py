"""SQL 类型识别：只允许单条语句，按首关键字归类。"""
import re

from shared.protocol.errors import ErrorCode, RelayError

_COMMENT_HINTS = (
    "ms_description",
    "sp_addextendedproperty",
    "sp_updateextendedproperty",
    "sp_dropextendedproperty",
)
_KEYWORDS = (
    "select",
    "insert",
    "update",
    "delete",
    "merge",
    "create",
    "alter",
    "drop",
    "truncate",
    "exec",
    "execute",
)

# EXEC sp_executesql N'...' / EXEC('...')：提取里面的 SQL 再分类，防止用 EXEC 绕过类型权限
_DYNAMIC_RE = re.compile(
    r"(?:sp_executesql|exec(?:ute)?\s*\()\s*N?'((?:[^']|'')*)'", re.IGNORECASE
)
# EXEC @sql：变量拼的 SQL 无法静态解析，直接拒绝
_VAR_EXEC_RE = re.compile(r"\bexec(?:ute)?\s+@", re.IGNORECASE)
# 系统扩展存储过程：能执行系统命令/改服务器配置，一律拒绝
_DANGEROUS_EXEC = re.compile(
    r"\bxp_\w+|\bsp_oacreate\b|\bsp_oamethod\b|\bsp_configure\b|\breconfigure\b",
    re.IGNORECASE,
)


def strip_sql(sql: str) -> str:
    text = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    text = re.sub(r"--[^\n]*", " ", text)
    return text


def classify(sql: str) -> str:
    """返回 select/insert/update/delete/merge/create/alter/drop/truncate/exec/comment。"""
    text = strip_sql(sql or "").strip().rstrip(";").strip()
    if not text:
        raise RelayError(ErrorCode.E_BAD_REQUEST, "empty sql")
    if ";" in text:
        raise RelayError(ErrorCode.E_BAD_REQUEST, "only single statement is allowed")
    lowered = text.lower()
    if any(h in lowered for h in _COMMENT_HINTS):
        return "comment"
    match = re.match(r"[a-z]+", lowered)
    word = match.group(0) if match else ""
    if word == "with":
        return "select"
    if word in ("exec", "execute"):
        dynamic = _DYNAMIC_RE.search(text)
        if dynamic:
            # 动态 SQL：解析内层语句，按内层类型判定权限
            return classify(dynamic.group(1).replace("''", "'"))
        if _VAR_EXEC_RE.search(text):
            raise RelayError(ErrorCode.E_BAD_REQUEST, "dynamic sql with variable is not allowed")
        if _DANGEROUS_EXEC.search(text):
            raise RelayError(ErrorCode.E_BAD_REQUEST, "system stored procedure is not allowed")
        return "exec"
    if word in _KEYWORDS:
        return word
    raise RelayError(ErrorCode.E_BAD_REQUEST, f"unsupported statement: {word or text[:30]}")
