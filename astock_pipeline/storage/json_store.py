from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from astock_pipeline.schemas.base import SourceResult, model_to_jsonable


def save_json(payload: dict[str, Any], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def save_source_result(result: SourceResult, output_dir: Path, filename: str) -> Path:
    if not filename.endswith(".json"):
        filename = f"{filename}.json"
    return save_json(model_to_jsonable(result), output_dir / filename)
