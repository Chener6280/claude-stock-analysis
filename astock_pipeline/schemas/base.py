from __future__ import annotations

from datetime import datetime
import json
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

SourceStatus = Literal["success", "partial", "failed", "skipped"]


class SourceMeta(BaseModel):
    source: str
    code: str
    name: Optional[str] = None
    fetched_at: datetime
    status: SourceStatus
    schema_version: str = "1.0"
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class SourceResult(BaseModel):
    meta: SourceMeta
    data: Any = None


def model_to_jsonable(model: BaseModel) -> dict[str, Any]:
    if hasattr(model, "model_dump"):
        return model.model_dump(mode="json")
    return json.loads(model.json())
