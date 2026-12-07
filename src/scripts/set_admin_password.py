import hashlib
import sys
from pathlib import Path

import yaml

if len(sys.argv) < 3:
    raise SystemExit("usage: set_admin_password.py <relay.yaml> <new-password>")

path = Path(sys.argv[1])
password = sys.argv[2]
data = yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}
data["adminPasswordSha256"] = hashlib.sha256(password.encode("utf-8")).hexdigest()
path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
print("admin password updated")
