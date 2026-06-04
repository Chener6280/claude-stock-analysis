from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class NewsItem(BaseModel):
    title: str
    source: Optional[str] = None
    published_at: Optional[str] = None
    url: Optional[str] = None
    sentiment: Optional[str] = None
