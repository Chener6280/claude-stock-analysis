from __future__ import annotations

from astock_pipeline.collectors.base import make_result, skipped_result
from astock_pipeline.schemas.base import SourceResult

SOURCE = "kronos"


def summarize_kronos(code: str, name: str, skip_kronos: bool = False) -> SourceResult:
    if skip_kronos:
        return skipped_result(SOURCE, code, name, "skip_kronos enabled")
    return make_result(
        SOURCE,
        code,
        name,
        "skipped",
        data={"mode": None},
        warnings=["Kronos is optional; install requirements-kronos.txt and configure KRONOS_MODEL_PATH"],
    )
