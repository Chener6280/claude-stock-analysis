from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class BacktestWindowResult(BaseModel):
    strategy: str
    window: str
    return_pct: Optional[float] = None
    max_drawdown: Optional[float] = None
    trades: int = 0
    confidence: str = "low"
    limitations: list[str] = Field(default_factory=list)
