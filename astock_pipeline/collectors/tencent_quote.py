from __future__ import annotations

import re
from typing import Optional, Union

from astock_pipeline.collectors.base import failed_result, make_result, skipped_result
from astock_pipeline.http_client import get
from astock_pipeline.schemas.base import SourceResult

SOURCE = "tencent_quote"


def _market_prefix(code: str) -> str:
    if code.startswith("6"):
        return "sh"
    if code.startswith(("0", "3")):
        return "sz"
    if code.startswith(("4", "8", "9")):
        return "bj"
    return "sh"


def _parse_payload(text: str, code: str) -> dict[str, Optional[Union[str, float]]]:
    match = re.search(r'="(?P<body>.*)";?$', text.strip())
    body = match.group("body") if match else text
    parts = body.split("~")
    return {
        "code": code,
        "name": parts[1] if len(parts) > 1 else None,
        "last_price": _float_at(parts, 3),
        "previous_close": _float_at(parts, 4),
        "open": _float_at(parts, 5),
        "volume": _float_at(parts, 6),
        "turnover": _float_at(parts, 37),
        "pe_ttm": _float_at(parts, 39),
        "pb": _float_at(parts, 46),
        "market_cap": _float_at(parts, 45),
        "raw_field_count": len(parts),
    }


def _float_at(parts: list[str], idx: int) -> Optional[float]:
    try:
        return float(parts[idx])
    except (IndexError, TypeError, ValueError):
        return None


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
        secid = f"{_market_prefix(code)}{code}"
        response = get(
            f"https://qt.gtimg.cn/q={secid}",
            timeout=timeout,
            use_system_proxy=use_system_proxy,
        )
        text = response.content.decode("gbk", errors="replace")
        data = _parse_payload(text, code)
        if not data.get("last_price"):
            return make_result(SOURCE, code, name, "partial", data=data, warnings=["missing last_price"])
        return make_result(SOURCE, code, name, "success", data=data)
    except Exception as exc:
        return failed_result(SOURCE, code, name, exc)
