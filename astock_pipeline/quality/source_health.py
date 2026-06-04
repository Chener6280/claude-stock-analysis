from __future__ import annotations

from pathlib import Path

from astock_pipeline.storage.json_store import load_json


def read_source_status(raw_dir: Path) -> dict[str, str]:
    statuses: dict[str, str] = {}
    for path in sorted(raw_dir.glob("*.json")):
        payload = load_json(path)
        meta = payload.get("meta", {})
        source = meta.get("source", path.stem)
        statuses[source] = meta.get("status", "unknown")
    return statuses
