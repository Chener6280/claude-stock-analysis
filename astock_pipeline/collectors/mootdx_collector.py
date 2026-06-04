from __future__ import annotations

from typing import Optional

from astock_pipeline.collectors.base import skipped_result
from astock_pipeline.schemas.base import SourceResult

SOURCE = "mootdx_klines"


def collect(code: str, name: Optional[str] = None, **_: object) -> SourceResult:
    return skipped_result(
        SOURCE,
        code,
        name,
        "mootdx collection is reserved for the legacy integration path in v0.2",
    )
