from __future__ import annotations

from pathlib import Path


def ensure_output_tree(output_dir: Path) -> dict[str, Path]:
    paths = {
        "root": output_dir,
        "data": output_dir / "data",
        "raw": output_dir / "data" / "raw",
        "normalized": output_dir / "data" / "normalized",
        "quality": output_dir / "quality",
        "analysis": output_dir / "analysis",
        "report": output_dir / "report",
    }
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    return paths
