"""Write small JSON files so that two people (or the dashboard and Claude) saving at the
same moment can never leave a half-written or missing file."""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from pathlib import Path

LOCK = threading.RLock()   # one writer at a time inside this process; use `with LOCK:` around read-modify-write


def write_json(path: Path, data, indent: int = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(json.dumps(data, indent=indent, ensure_ascii=False), encoding="utf-8")
    for attempt in range(20):          # Windows refuses to replace a file another program has open for a moment
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.05 * (attempt + 1))
    tmp.unlink(missing_ok=True)
    raise PermissionError(f"Could not save {path.name}: another program keeps it open.")
