from __future__ import annotations

from pydantic import BaseModel, Field


class QualityReport(BaseModel):
    code: str
    name: str
    generated_at: str
    overall_status: str
    source_status: dict[str, str]
    critical_warnings: list[str] = Field(default_factory=list)
    missing_sections: list[str] = Field(default_factory=list)
    allowed_confidence: dict[str, str] = Field(default_factory=dict)
