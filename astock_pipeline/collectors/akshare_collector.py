from __future__ import annotations

from typing import Optional

from astock_pipeline.collectors.base import failed_result, make_result, skipped_result
from astock_pipeline.http_client import proxy_env
from astock_pipeline.schemas.base import SourceResult

SOURCE = "akshare_collector"


def collect(
    code: str,
    name: Optional[str] = None,
    offline: bool = False,
    use_system_proxy: Optional[bool] = None,
    **_: object,
) -> SourceResult:
    if offline:
        return skipped_result(SOURCE, code, name, "offline mode enabled")
    try:
        with proxy_env(use_system_proxy):
            import akshare as ak

            info = ak.stock_individual_info_em(symbol=code)
        records = info.to_dict(orient="records") if hasattr(info, "to_dict") else []
        status = "success" if records else "partial"
        warnings = [] if records else ["akshare returned no individual info"]
        return make_result(SOURCE, code, name, status, data={"individual_info": records}, warnings=warnings)
    except Exception as exc:
        return failed_result(SOURCE, code, name, exc)
