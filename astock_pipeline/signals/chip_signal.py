from __future__ import annotations

from astock_pipeline.schemas.signals import SignalResult


def default_chip_signal(code: str) -> SignalResult:
    return SignalResult(
        signal_name="chip_placeholder",
        scope="experimental",
        target=code,
        direction="unknown",
        confidence="low",
        category="experimental",
        limitations=["chip signal requires validated chip distribution input"],
    )
