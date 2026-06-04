from __future__ import annotations

from datetime import datetime
from pathlib import Path

from astock_pipeline.quality.source_health import read_source_status
from astock_pipeline.quality.validators import missing_sections_from_sources
from astock_pipeline.storage.json_store import save_json


def generate_quality_report(code: str, name: str, output_dir: Path) -> Path:
    raw_dir = output_dir / "data" / "raw"
    source_status = read_source_status(raw_dir)
    statuses = set(source_status.values())
    if not source_status or "failed" in statuses or "partial" in statuses or "skipped" in statuses:
        overall_status = "partial"
    else:
        overall_status = "success"

    critical_warnings = [
        f"{source} status={status}; related conclusions must be downgraded"
        for source, status in source_status.items()
        if status != "success"
    ]
    missing_sections = missing_sections_from_sources(source_status)
    payload = {
        "code": code,
        "name": name,
        "generated_at": datetime.now().astimezone().isoformat(),
        "overall_status": overall_status,
        "source_status": source_status,
        "critical_warnings": critical_warnings,
        "missing_sections": missing_sections,
        "allowed_confidence": {
            "valuation": "low" if "research_reports" in missing_sections else "medium",
            "technical": "low",
            "fundamental": "low",
            "event": "low" if "announcements" in missing_sections else "medium",
        },
    }
    return save_json(payload, output_dir / "quality" / "source_health.json")
