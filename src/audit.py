"""Append-only audit log: what was run, on which exact input, with what result."""
from __future__ import annotations

import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def write_entry(log_path: Path, input_path: Path, n_rows: int, flags: pd.DataFrame) -> dict:
    entry = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input_file": str(input_path),
        "input_sha256": sha256(input_path),
        "n_rows": int(n_rows),
        "n_flags": int(len(flags)),
        "flags_by_check": {k: int(v) for k, v in flags["check"].value_counts().items()},
        "python": platform.python_version(),
        "pandas": pd.__version__,
        "numpy": np.__version__,
    }
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return entry
