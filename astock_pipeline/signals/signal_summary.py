from __future__ import annotations

from pathlib import Path

from astock_pipeline.schemas.base import model_to_jsonable
from astock_pipeline.signals.behavior_signal import default_behavior_signal
from astock_pipeline.signals.chip_signal import default_chip_signal
from astock_pipeline.signals.market_timing import default_market_signal
from astock_pipeline.signals.sector_timing import default_sector_signal
from astock_pipeline.signals.stock_timing import default_stock_signal
from astock_pipeline.storage.json_store import save_json


def generate_signal_summary(code: str, name: str, output_dir: Path) -> Path:
    signals = [
        default_market_signal(),
        default_sector_signal(name),
        default_stock_signal(code),
        default_chip_signal(code),
        default_behavior_signal(code),
    ]
    grouped: dict[str, list[dict[str, object]]] = {
        "market_signal": [],
        "sector_signal": [],
        "stock_signal": [],
        "experimental_signal": [],
    }
    for signal in signals:
        key = f"{signal.scope}_signal"
        grouped[key].append(model_to_jsonable(signal))

    payload = {
        "code": code,
        "name": name,
        **grouped,
        "summary_method": "category_weighted_not_signal_count_voting",
        "limitations": [
            "Signals are grouped by scope and category; repeated indicators in one category are not counted as multiple votes.",
            "Market and sector signals must not be written as stock-level buy/sell advice.",
        ],
    }
    return save_json(payload, output_dir / "analysis" / "signal_summary.json")
