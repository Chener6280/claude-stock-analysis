from __future__ import annotations

from dataclasses import dataclass


@dataclass
class StrategySummary:
    name: str
    category: str
    description: str
