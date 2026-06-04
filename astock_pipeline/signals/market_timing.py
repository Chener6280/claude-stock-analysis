from __future__ import annotations

from astock_pipeline.schemas.signals import SignalResult


def default_market_signal() -> SignalResult:
    return SignalResult(
        signal_name="market_placeholder",
        scope="market",
        target="sh000001",
        direction="unknown",
        confidence="low",
        category="trend",
        limitations=["market timing is not a stock-level buy/sell signal"],
    )
