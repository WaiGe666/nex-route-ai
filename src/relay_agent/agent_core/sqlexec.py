"""在目标机执行单条 SQL（PowerShell + System.Data.SqlClient，无需装驱动）。"""
import asyncio
import base64
import json
import os

from shared.protocol.errors import ErrorCode, RelayError

_PS = r"""
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'
$conn = New-Object System.Data.SqlClient.SqlConnection $env:RELAY_DB_CONN
try {
  $conn.Open()
  $cmd = $conn.CreateCommand()
  $cmd.CommandText = $env:RELAY_DB_SQL
  $cmd.CommandTimeout = [int]$env:RELAY_DB_TIMEOUT
  $reader = $cmd.ExecuteReader()
  $cols = @()
  $rows = @()
  $truncated = $false
  $affected = 0
  if ($reader.FieldCount -gt 0) {
    for ($i = 0; $i -lt $reader.FieldCount; $i++) { $cols += $reader.GetName($i) }
    $limit = [int]$env:RELAY_DB_MAXROWS
    while ($reader.Read()) {
      if ($rows.Count -ge $limit) { $truncated = $true; break }
      $row = @()
      for ($i = 0; $i -lt $reader.FieldCount; $i++) {
        $v = $reader.GetValue($i)
        if ($v -is [DBNull]) { $row += $null } else { $row += [string]$v }
      }
      $rows += ,$row
    }
  } else {
    $affected = $reader.RecordsAffected
  }
  $reader.Close()
  [pscustomobject]@{ ok = $true; columns = $cols; rows = $rows; truncated = $truncated; affected = $affected } |
    ConvertTo-Json -Depth 6 -Compress
} catch {
  [pscustomobject]@{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress
} finally {
  if ($conn.State -ne 'Closed') { $conn.Close() }
}
"""


async def run_sql(sql: str, connection_string: str, timeout: int = 30, max_rows: int = 200) -> dict:
    if not connection_string:
        raise RelayError(ErrorCode.E_TOOL_DENIED, "database not configured on this agent")
    env = dict(os.environ)
    env.update(
        RELAY_DB_CONN=connection_string,
        RELAY_DB_SQL=sql,
        RELAY_DB_TIMEOUT=str(max(1, min(int(timeout), 300))),
        RELAY_DB_MAXROWS=str(max(1, min(int(max_rows), 2000))),
    )
    encoded = base64.b64encode(_PS.encode("utf-16-le")).decode("ascii")
    proc = await asyncio.create_subprocess_exec(
        "powershell",
        "-NoProfile",
        "-NonInteractive",
        "-EncodedCommand",
        encoded,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
        creationflags=0x08000000,
    )
    out, err = await proc.communicate()
    text = out.decode("utf-8", "replace").strip()
    try:
        data = json.loads(text) if text else {"ok": False, "error": "empty output"}
    except json.JSONDecodeError:
        data = {"ok": False, "error": text or err.decode("utf-8", "replace").strip() or "sql failed"}
    if not data.get("ok"):
        return {"success": False, "stderr": str(data.get("error") or "sql failed")}
    return {
        "success": True,
        "columns": data.get("columns") or [],
        "rows": data.get("rows") or [],
        "rowsCount": len(data.get("rows") or []),
        "truncated": bool(data.get("truncated")),
        "affected": int(data.get("affected") or 0),
    }
