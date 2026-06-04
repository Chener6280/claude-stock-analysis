from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class FinancialSnapshot(BaseModel):
    report_date: Optional[str] = None
    revenue: Optional[float] = None
    net_profit: Optional[float] = None
    roe: Optional[float] = None
    gross_margin: Optional[float] = None
    net_margin: Optional[float] = None
    operating_cash_flow: Optional[float] = None
