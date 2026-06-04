from __future__ import annotations

from pathlib import Path

from astock_pipeline.report.render_markdown import render_report_markdown
from astock_pipeline.storage.paths import ensure_output_tree


def render_all(code: str, name: str, output_dir: Path) -> Path:
    ensure_output_tree(output_dir)
    return render_report_markdown(code, name, output_dir)
