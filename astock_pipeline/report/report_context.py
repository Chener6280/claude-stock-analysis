from __future__ import annotations

from pathlib import Path


def required_context_files(output_dir: Path) -> list[Path]:
    return [
        output_dir / "analysis" / "evidence_pack.md",
        output_dir / "quality" / "source_health.json",
        output_dir / "analysis" / "signal_summary.json",
        output_dir / "analysis" / "backtest_summary.json",
    ]
