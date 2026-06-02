#!/usr/bin/env python3
"""
择时信号汇总工具
汇总 RSRS / QRS / HT / HHT 四大择时信号，输出综合判断

规则:
    - 将各信号标准化: +1=看多, -1=看空, 0=观望
    - 看多票数 >= 2 且 >= 看空票数 + 1 → "强看多"
    - 看空票数 >= 2 且 >= 看多票数 + 1 → "强看空"
    - 否则 → "观望/分歧"

用法:
    # 实时计算前三者 + 读取预计算的 HHT
    python3 timing_signals_summary.py --symbol sh000001 --hht ./hht_ml.json --output ./timing_summary.json

    # 仅实时计算前三者 (HHT 计算较慢，可单独运行后传入)
    python3 timing_signals_summary.py --symbol sh000001 --output ./timing_summary.json
"""
import os
os.environ["MPLBACKEND"] = "Agg"
os.environ["DISPLAY"] = ""

import argparse
import json
from datetime import datetime
from pathlib import Path

# 导入各信号模块
import sys
sys.path.insert(0, str(Path.home() / ".claude" / "stock-tools"))
from rsrs_signal import run as rsrs_run
from qrs_signal import run as qrs_run
from ht_signal import run as ht_run


def normalize_signal(name: str, result: dict) -> dict:
    """将各信号输出标准化为统一格式"""
    sig = result.get("latest", {})
    if name == "RSRS":
        raw = sig.get("signal", "观望")
        score = 1 if raw == "买入" or raw == "持仓" else (-1 if raw == "卖出" or raw == "空仓" else 0)
    elif name == "QRS":
        raw = sig.get("signal", "观望")
        score = 1 if raw == "买入" else (-1 if raw == "卖出" else 0)
    elif name == "HT":
        raw = sig.get("signal", "无信号")
        score = 1 if raw == "看多" else (-1 if raw == "看空" else 0)
    elif name == "HHT_ML":
        raw = sig.get("consensus", "分歧")
        score = 1 if raw == "看多" else (-1 if raw == "看空" else 0)
    else:
        score = 0
    return {
        "name": name,
        "raw_signal": raw,
        "score": score,
        "detail": sig,
    }


def summarize(signals: list) -> dict:
    """汇总信号并给出综合判断"""
    bullish = sum(1 for s in signals if s["score"] == 1)
    bearish = sum(1 for s in signals if s["score"] == -1)
    neutral = sum(1 for s in signals if s["score"] == 0)
    total = len(signals)

    if bullish >= 2 and bullish >= bearish + 1:
        consensus = "强看多"
    elif bearish >= 2 and bearish >= bullish + 1:
        consensus = "强看空"
    elif bullish > bearish:
        consensus = "偏多"
    elif bearish > bullish:
        consensus = "偏空"
    else:
        consensus = "观望/分歧"

    return {
        "signals": signals,
        "summary": {
            "total": total,
            "bullish_votes": bullish,
            "bearish_votes": bearish,
            "neutral_votes": neutral,
            "consensus": consensus,
        },
    }


def run(symbol: str, hht_path: str = None) -> dict:
    """完整运行汇总"""
    print(f"[SUMMARY] 计算择时信号汇总 ({symbol})...")

    # 1. RSRS
    print("  → RSRS...")
    rsrs = normalize_signal("RSRS", rsrs_run(symbol, "20220101"))

    # 2. QRS
    print("  → QRS...")
    qrs = normalize_signal("QRS", qrs_run(symbol, "20220101"))

    # 3. HT
    print("  → HT...")
    ht = normalize_signal("HT", ht_run(symbol, "20220101"))

    signals = [rsrs, qrs, ht]

    # 4. HHT (可选，从文件读取)
    if hht_path and Path(hht_path).exists():
        print("  → HHT_ML (from file)...")
        with open(hht_path, "r", encoding="utf-8") as f:
            hht_data = json.load(f)
        hht = normalize_signal("HHT_ML", hht_data)
        signals.append(hht)

    return summarize(signals)


def main():
    parser = argparse.ArgumentParser(description="择时信号汇总")
    parser.add_argument("--symbol", default="sh000001", help="标的代码")
    parser.add_argument("--hht", default="", help="HHT_ML预计算结果JSON路径")
    parser.add_argument("--output", default="", help="输出JSON路径")
    args = parser.parse_args()

    result = run(args.symbol, args.hht if args.hht else None)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, default=str)
        print(f"[OK] 结果已保存: {args.output}")


if __name__ == "__main__":
    main()
