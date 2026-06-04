from __future__ import annotations

from pathlib import Path

from astock_pipeline.storage.json_store import save_json


def generate_backtest_summary(code: str, name: str, output_dir: Path, skip_backtest: bool = False) -> Path:
    windows = ["short_window_90d", "medium_window_1y", "long_window_3y"]
    if skip_backtest:
        results = [
            {
                "strategy": "all",
                "window": window,
                "return": None,
                "max_drawdown": None,
                "trades": 0,
                "confidence": "low",
                "limitations": ["skip_backtest enabled; no strategy effectiveness conclusion allowed"],
            }
            for window in windows
        ]
    else:
        results = [
            {
                "strategy": "not_run",
                "window": window,
                "return": None,
                "max_drawdown": None,
                "trades": 0,
                "confidence": "low",
                "limitations": [
                    "K-line data is unavailable or insufficient",
                    "trades < 10; no strong conclusion allowed",
                ],
            }
            for window in windows
        ]
    payload = {"code": code, "name": name, "results": results}
    return save_json(payload, output_dir / "analysis" / "backtest_summary.json")
