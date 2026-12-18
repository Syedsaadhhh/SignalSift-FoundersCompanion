"""Founder corrections (un-flagging a question) persisted as JSON lines for the next run (FR9, T9)."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def corrections_path(base_dir: str | None = None) -> Path:
    base = Path(base_dir) if base_dir else Path.cwd() / "demo_data"
    return base / "corrections.json"


def load_corrections(base_dir: str | None = None) -> list[dict[str, Any]]:
    p = corrections_path(base_dir)
    if not p.exists():
        return []
    out = []
    try:
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                out.append(json.loads(line))
    except Exception:
        return []
    return out


def save_correction(record: dict[str, Any], base_dir: str | None = None) -> bool:
    """Append one correction record. Never raises (read-only deploy targets are fine)."""
    try:
        p = corrections_path(base_dir)
        p.parent.mkdir(parents=True, exist_ok=True)
        rec = dict(record)
        rec.setdefault("saved_at", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        with p.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return True
    except Exception:
        return False
