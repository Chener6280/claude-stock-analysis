from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from astock_pipeline.config import PipelineOptions, default_output_dir
from astock_pipeline.pipeline.analyze import analyze_all
from astock_pipeline.pipeline.collect import collect_all
from astock_pipeline.pipeline.render import render_all
from astock_pipeline.pipeline.run import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="astock_pipeline")
    subparsers = parser.add_subparsers(dest="command")
    for command in ("collect", "analyze", "render", "run"):
        sub = subparsers.add_parser(command)
        sub.add_argument("--code", required=True)
        sub.add_argument("--name", required=True)
        sub.add_argument("--output", type=Path)
        sub.add_argument("--market", default="auto", choices=["auto", "sh", "sz", "bj"])
        sub.add_argument("--skip-kronos", action="store_true")
        sub.add_argument("--skip-backtest", action="store_true")
        sub.add_argument("--offline", action="store_true")
        sub.add_argument("--force-refresh", action="store_true")
        sub.add_argument("--use-system-proxy", action="store_true")
        sub.add_argument("--http-timeout", type=int, default=10)
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    output_dir = (args.output or default_output_dir(args.name)).expanduser()
    options = PipelineOptions(
        market=args.market,
        skip_kronos=args.skip_kronos,
        skip_backtest=args.skip_backtest,
        offline=args.offline,
        force_refresh=args.force_refresh,
        use_system_proxy=args.use_system_proxy,
        http_timeout=args.http_timeout,
    )
    if args.command == "collect":
        summary = collect_all(args.code, args.name, output_dir, options)
        print(f"collect complete: {summary.output_dir}")
        print(f"quality: {summary.quality_file}")
        return 0
    if args.command == "analyze":
        paths = analyze_all(args.code, args.name, output_dir, options)
        print("analyze complete:")
        for path in paths:
            print(path)
        return 0
    if args.command == "render":
        path = render_all(args.code, args.name, output_dir)
        print(f"report: {path}")
        return 0
    if args.command == "run":
        path = run_pipeline(args.code, args.name, output_dir, options)
        print(f"run complete: {output_dir}")
        print(f"report: {path}")
        return 0
    parser.error(f"unknown command: {args.command}")
    return 2
