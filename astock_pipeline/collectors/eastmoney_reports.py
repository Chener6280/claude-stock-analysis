from __future__ import annotations

from typing import Optional

from astock_pipeline.collectors.base import failed_result, make_result, skipped_result
from astock_pipeline.http_client import get
from astock_pipeline.schemas.base import SourceResult

SOURCE = "eastmoney_reports"


def collect(
    code: str,
    name: Optional[str] = None,
    timeout: int = 10,
    offline: bool = False,
    use_system_proxy: Optional[bool] = None,
    **_: object,
) -> SourceResult:
    if offline:
        return skipped_result(SOURCE, code, name, "offline mode enabled")
    try:
        params = {
            "reportName": "RPT_RESEARCH_REPORT",
            "columns": "ALL",
            "pageNumber": 1,
            "pageSize": 10,
            "sortColumns": "PUBLISH_DATE",
            "sortTypes": -1,
            "filter": f'(SECURITY_CODE="{code}")',
        }
        response = get(
            "https://datacenter-web.eastmoney.com/api/data/v1/get",
            params=params,
            timeout=timeout,
            use_system_proxy=use_system_proxy,
        )
        payload = response.json()
        result = payload.get("result") or {}
        rows = result.get("data", []) or []
        status = "success" if rows else "partial"
        warnings = [] if rows else ["eastmoney returned an empty result"]
        return make_result(SOURCE, code, name, status, data={"items": rows}, warnings=warnings)
    except Exception as exc:
        return failed_result(SOURCE, code, name, exc)
