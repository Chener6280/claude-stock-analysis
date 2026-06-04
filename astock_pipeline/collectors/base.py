from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from astock_pipeline.schemas.base import SourceMeta, SourceResult, SourceStatus


def make_result(
    source: str,
    code: str,
    name: Optional[str],
    status: SourceStatus,
    data: Any = None,
    warnings: Optional[list[str]] = None,
    errors: Optional[list[str]] = None,
) -> SourceResult:
    return SourceResult(
        meta=SourceMeta(
            source=source,
            code=code,
            name=name,
            fetched_at=datetime.now().astimezone(),
            status=status,
            warnings=warnings or [],
            errors=errors or [],
        ),
        data=data,
    )


def failed_result(source: str, code: str, name: Optional[str], exc: Exception) -> SourceResult:
    return make_result(source, code, name, "failed", data=None, errors=[str(exc)])


def skipped_result(source: str, code: str, name: Optional[str], reason: str) -> SourceResult:
    return make_result(source, code, name, "skipped", data=None, warnings=[reason])
