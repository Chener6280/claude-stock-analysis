from __future__ import annotations


def confidence_from_trade_count(trades: int) -> str:
    return "low" if trades < 10 else "medium"
