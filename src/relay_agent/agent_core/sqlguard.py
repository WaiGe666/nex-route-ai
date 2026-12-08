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
        return "exec"
    if word in _KEYWORDS:
        return word
    raise RelayError(ErrorCode.E_BAD_REQUEST, f"unsupported statement: {word or text[:30]}")
