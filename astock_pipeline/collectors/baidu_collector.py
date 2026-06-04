from __future__ import annotations

from typing import Optional

from astock_pipeline.collectors.base import skipped_result
from astock_pipeline.schemas.base import SourceResult

SOURCE = "baidu_concepts"


def collect(code: str, name: Optional[str] = None, **_: object) -> SourceResult:
    return skipped_result(SOURCE, code, name, "baidu concept and fund-flow endpoint pending adapter")
