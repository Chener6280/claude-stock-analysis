from __future__ import annotations

from pathlib import Path

from astock_pipeline.storage.paths import ensure_output_tree


def normalize_existing(output_dir: Path) -> Path:
    paths = ensure_output_tree(output_dir)
    return paths["normalized"]
