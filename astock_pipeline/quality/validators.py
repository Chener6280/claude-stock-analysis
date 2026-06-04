from __future__ import annotations


def status_to_confidence(status: str) -> str:
    if status == "success":
        return "medium"
    if status == "partial":
        return "low"
    return "low"


def missing_sections_from_sources(source_status: dict[str, str]) -> list[str]:
    mapping = {
        "mootdx_klines": "market_klines",
        "eastmoney_reports": "research_reports",
        "cninfo_announcements": "announcements",
        "baidu_concepts": "sector_and_fund_flow",
    }
    return [section for source, section in mapping.items() if source_status.get(source) != "success"]
