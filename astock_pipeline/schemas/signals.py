from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SignalScope = Literal["market", "sector", "stock", "experimental"]
SignalDirection = Literal["bullish", "bearish", "neutral", "unknown"]
SignalConfidence = Literal["high", "medium", "low", "unknown"]


class SignalResult(BaseModel):
    signal_name: str
    scope: SignalScope
    target: str
    direction: SignalDirection = "unknown"
    confidence: SignalConfidence = "unknown"
    category: str
    limitations: list[str] = Field(default_factory=list)
