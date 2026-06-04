from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class ResearchReport(BaseModel):
    title: str
    institution: Optional[str] = None
    analyst: Optional[str] = None
    published_at: Optional[str] = None
    rating: Optional[str] = None
    eps: Optional[float] = None
    target_price: Optional[float] = None
    url: Optional[str] = None
