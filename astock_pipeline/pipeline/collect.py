from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from astock_pipeline.collectors import (
    akshare_collector,
    baidu_collector,
    cninfo_collector,
    eastmoney_reports,
    mootdx_collector,
    tencent_quote,
)
from astock_pipeline.collectors.base import make_result
from astock_pipeline.config import PipelineOptions
from astock_pipeline.quality.quality_report import generate_quality_report
from astock_pipeline.storage.json_store import load_json, save_source_result
from astock_pipeline.storage.paths import ensure_output_tree


@dataclass
class CollectSummary:
    output_dir: Path
    raw_files: list[Path]
    quality_file: Path


COLLECTORS = [
    tencent_quote,
    mootdx_collector,
    eastmoney_reports,
    akshare_collector,
    baidu_collector,
    cninfo_collector,
]


def collect_all(
    code: str,
    name: str,
    output_dir: Path,
    options: Optional[PipelineOptions] = None,
) -> CollectSummary:
    options = options or PipelineOptions()
    paths = ensure_output_tree(output_dir)
    raw_files: list[Path] = []
    for collector in COLLECTORS:
        result = collector.collect(
            code=code,
            name=name,
            market=options.market,
            offline=options.offline,
            force_refresh=options.force_refresh,
            timeout=options.http_timeout,
            use_system_proxy=options.use_system_proxy,
        )
        raw_files.append(save_source_result(result, paths["raw"], result.meta.source))

    _write_normalized_market_snapshot(code, name, paths["raw"], paths["normalized"])
    quality_file = generate_quality_report(code, name, output_dir)
    return CollectSummary(output_dir=output_dir, raw_files=raw_files, quality_file=quality_file)


def _write_normalized_market_snapshot(code: str, name: str, raw_dir: Path, normalized_dir: Path) -> None:
    path = raw_dir / "tencent_quote.json"
    if not path.exists():
        return
    payload = load_json(path)
    data = payload.get("data") or {}
    status = payload.get("meta", {}).get("status", "failed")
    snapshot = {
        "code": code,
        "name": data.get("name") or name,
        "last_price": data.get("last_price"),
        "pe_ttm": data.get("pe_ttm"),
        "pb": data.get("pb"),
        "market_cap": data.get("market_cap"),
    }
    result = make_result(
        "market_snapshot",
        code,
        name,
        "success" if status == "success" else "partial",
        data=snapshot,
        warnings=[] if status == "success" else ["market snapshot derived from incomplete raw quote"],
    )
    save_source_result(result, normalized_dir, "market_snapshot")
