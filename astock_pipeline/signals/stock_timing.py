from __future__ import annotations

from astock_pipeline.schemas.signals import SignalResult


def default_stock_signal(code: str) -> SignalResult:
    return SignalResult(
        signal_name="stock_placeholder",
        scope="stock",
        target=code,
        direction="unknown",
        confidence="low",
        category="trend",
        limitations=["stock K-line data is unavailable or insufficient"],
    )
