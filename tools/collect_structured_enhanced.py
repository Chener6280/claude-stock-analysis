#!/usr/bin/env python3
"""Legacy compatibility wrapper for structured data collection."""

from __future__ import annotations


def main() -> None:
    print(
        "This script is legacy. Please use: "
        "python3 -m astock_pipeline collect --code 600519 --name 贵州茅台"
    )


if __name__ == "__main__":
    main()
