from __future__ import annotations

from astock_pipeline.schemas.signals import SignalResult


def default_sector_signal(name: str) -> SignalResult:
    return SignalResult(
        signal_name="sector_placeholder",
        scope="sector",
        target=name,
        direction="unknown",
        confidence="low",
        category="fund_flow",
        limitations=["sector data source is not yet confirmed"],
    )
