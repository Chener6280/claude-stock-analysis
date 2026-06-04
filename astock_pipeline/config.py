from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PipelineOptions:
    market: str = "auto"
    skip_kronos: bool = False
    skip_backtest: bool = False
    offline: bool = False
    force_refresh: bool = False
    use_system_proxy: bool = False
    http_timeout: int = 10


@dataclass(frozen=True)
class StockTarget:
    code: str
    name: str
    output_dir: Path
    market: str = "auto"


def default_output_dir(name: str) -> Path:
    return Path("~/stock").expanduser() / name
