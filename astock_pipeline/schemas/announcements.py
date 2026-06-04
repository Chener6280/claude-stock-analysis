from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class Announcement(BaseModel):
    title: str
    category: Optional[str] = None
    published_at: Optional[str] = None
    url: Optional[str] = None
