from __future__ import annotations

from pathlib import Path
from typing import Optional

from astock_pipeline.backtest.runner import generate_backtest_summary
from astock_pipeline.config import PipelineOptions
from astock_pipeline.quality.quality_report import generate_quality_report
from astock_pipeline.report.evidence_pack import generate_evidence_pack
from astock_pipeline.signals.signal_summary import generate_signal_summary
from astock_pipeline.storage.paths import ensure_output_tree


def analyze_all(
    code: str,
    name: str,
    output_dir: Path,
    options: Optional[PipelineOptions] = None,
) -> list[Path]:
    options = options or PipelineOptions()
    ensure_output_tree(output_dir)
    quality_path = generate_quality_report(code, name, output_dir)
    evidence_path = generate_evidence_pack(code, name, output_dir)
    signal_path = generate_signal_summary(code, name, output_dir)
    backtest_path = generate_backtest_summary(
        code,
        name,
        output_dir,
        skip_backtest=options.skip_backtest,
    )
    return [quality_path, evidence_path, signal_path, backtest_path]
