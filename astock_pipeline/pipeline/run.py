from __future__ import annotations

from pathlib import Path
from typing import Optional

from astock_pipeline.config import PipelineOptions
from astock_pipeline.pipeline.analyze import analyze_all
from astock_pipeline.pipeline.collect import collect_all
from astock_pipeline.pipeline.render import render_all


def run_pipeline(code: str, name: str, output_dir: Path, options: Optional[PipelineOptions] = None) -> Path:
    options = options or PipelineOptions()
    collect_all(code, name, output_dir, options)
    analyze_all(code, name, output_dir, options)
    return render_all(code, name, output_dir)
