from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class MarketSnapshot(BaseModel):
    code: str
    name: Optional[str] = None
    last_price: Optional[float] = None
    change_pct: Optional[float] = None
    turnover_rate: Optional[float] = None
    pe_ttm: Optional[float] = None
    pb: Optional[float] = None
    market_cap: Optional[float] = None
    currency: str = "CNY"


class KLineBar(BaseModel):
    date: str
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    close: Optional[float] = None
    volume: Optional[float] = None
