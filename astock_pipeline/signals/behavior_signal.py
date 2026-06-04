from __future__ import annotations

from astock_pipeline.schemas.signals import SignalResult


def default_behavior_signal(code: str) -> SignalResult:
    return SignalResult(
        signal_name="behavior_placeholder",
        scope="experimental",
        target=code,
        direction="unknown",
        confidence="low",
        category="experimental",
        limitations=["behavior factors are auxiliary diagnostics only"],
    )
