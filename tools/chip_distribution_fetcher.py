#!/usr/bin/env python3
"""
筹码分布数据采集脚本
用于 stock-analysis 技能的"筹码分析"章节

数据源择优策略（按优先级）：
1. akshare stock_cyq_em() — 数据最全面（获利比例/平均成本/90%和70%集中度）
2. 东方财富网页抓取 — 备用方案
3. 同花顺/新浪财经 — 补充验证

注意：akshare stock_cyq_em 依赖 py_mini_racer 执行 JavaScript。
如果运行时遇到 "dlsym(0x..., mr_eval_context): symbol not found" 错误，
通常是 py_mini_racer 包缺少 __init__.py 导致的 importlib.resources 异常。
修复方法：在 py_mini_racer 目录下创建 __init__.py：
  echo "from py_mini_racer._mini_racer import MiniRacer" > \
    $(python3 -c "import py_mini_racer; print(py_mini_racer.__path__[0])")/__init__.py

用法：
    MPLBACKEND=Agg DISPLAY="" python3 chip_distribution_fetcher.py --code 002463 --output chip.json
"""

import os
os.environ["MPLBACKEND"] = "Agg"
os.environ["DISPLAY"] = ""

import argparse
import json
import sys
from datetime import datetime
from typing import Optional, Dict, Any

import requests


def fetch_chip_akshare(code: str) -> Optional[Dict[str, Any]]:
    """通过 akshare 获取筹码分布（首选数据源）"""
    try:
        import akshare as ak
        df = ak.stock_cyq_em(symbol=code)
        if df.empty:
            return None
        latest = df.iloc[-1]
        return {
            "source": "akshare",
            "date": str(latest.get("日期", "")),
            "profit_ratio": float(latest.get("获利比例", 0)) if latest.get("获利比例") else None,
            "avg_cost": float(latest.get("平均成本", 0)) if latest.get("平均成本") else None,
            "cost_90_low": float(latest.get("90成本-低", 0)) if latest.get("90成本-低") else None,
            "cost_90_high": float(latest.get("90成本-高", 0)) if latest.get("90成本-高") else None,
            "concentration_90": float(latest.get("90集中度", 0)) if latest.get("90集中度") else None,
            "cost_70_low": float(latest.get("70成本-低", 0)) if latest.get("70成本-低") else None,
            "cost_70_high": float(latest.get("70成本-高", 0)) if latest.get("70成本-高") else None,
            "concentration_70": float(latest.get("70集中度", 0)) if latest.get("70集中度") else None,
        }
    except Exception as e:
        print(f"[chip] akshare 获取失败: {e}")
        return None


def fetch_chip_eastmoney_api(code: str, market: str = "0") -> Optional[Dict[str, Any]]:
    """通过东方财富 ulist API 获取实时行情中的筹码相关指标（备用数据源）"""
    try:
        url = (
            f"https://push2.eastmoney.com/api/qt/ulist.np/get?"
            f"fltt=2&invt=2&"
            f"fields=f12,f14,f162,f163,f164,f165,f166,f167,f168,f169,f170,f171,f172,f173,f174,f175,f176,f177"
            f"&secids={market}.{code}"
        )
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        data = resp.json()
        if data.get("rc") != 0:
            return None
        diff = data.get("data", {}).get("diff", [])
        if not diff:
            return None
        item = diff[0]
        # f162-f177 中部分字段与筹码相关，但东财未完整暴露所有筹码字段
        # 此接口主要提供估值指标，筹码分布字段有限
        return {
            "source": "eastmoney_ulist",
            "date": datetime.now().strftime("%Y-%m-%d"),
            "note": "东财 ulist 接口仅提供部分估值指标，完整筹码分布需 akshare stock_cyq_em",
            "pe_ratio": float(item.get("f162", 0)) / 100 if item.get("f162") else None,
            "pb_ratio": float(item.get("f163", 0)) / 100 if item.get("f163") else None,
        }
    except Exception as e:
        print(f"[chip] 东财 API 获取失败: {e}")
        return None


def analyze_chip_status(chip: Dict[str, Any], current_price: float) -> Dict[str, Any]:
    """分析筹码状态（参考 ZhuLinsen/daily_stock_analysis 的 ChipDistribution.get_chip_status）"""
    result = {}

    profit_ratio = chip.get("profit_ratio")
    avg_cost = chip.get("avg_cost")
    conc_90 = chip.get("concentration_90")

    # 获利比例分析
    if profit_ratio is not None:
        if profit_ratio >= 0.9:
            result["profit_status"] = "获利盘极高(>90%)"
        elif profit_ratio >= 0.7:
            result["profit_status"] = "获利盘较高(70-90%)"
        elif profit_ratio >= 0.5:
            result["profit_status"] = "获利盘中等(50-70%)"
        elif profit_ratio >= 0.3:
            result["profit_status"] = "套牢盘中等(50-70%)"
        elif profit_ratio >= 0.1:
            result["profit_status"] = "套牢盘较高(70-90%)"
        else:
            result["profit_status"] = "套牢盘极高(>90%)"

    # 筹码集中度分析
    if conc_90 is not None:
        if conc_90 < 0.08:
            result["concentration_status"] = "筹码高度集中"
        elif conc_90 < 0.15:
            result["concentration_status"] = "筹码较集中"
        elif conc_90 < 0.25:
            result["concentration_status"] = "筹码分散度中等"
        else:
            result["concentration_status"] = "筹码较分散"

    # 成本与现价关系
    if current_price > 0 and avg_cost and avg_cost > 0:
        cost_diff = (current_price - avg_cost) / avg_cost * 100
        result["cost_diff_pct"] = round(cost_diff, 2)
        if cost_diff > 20:
            result["cost_position"] = f"现价高于平均成本{cost_diff:.1f}%"
        elif cost_diff > 5:
            result["cost_position"] = f"现价略高于成本{cost_diff:.1f}%"
        elif cost_diff > -5:
            result["cost_position"] = "现价接近平均成本"
        else:
            result["cost_position"] = f"现价低于平均成本{abs(cost_diff):.1f}%"

    return result


def main():
    parser = argparse.ArgumentParser(description="筹码分布数据采集")
    parser.add_argument("--code", required=True, help="股票代码")
    parser.add_argument("--market", default="0", help="市场: 0=深圳, 1=上海")
    parser.add_argument("--price", type=float, default=0, help="当前股价（用于筹码状态分析）")
    parser.add_argument("--output", required=True, help="输出JSON路径")
    args = parser.parse_args()

    print(f"[chip] 正在获取 {args.code} 筹码分布...")

    chip = None
    source_used = None

    # 优先尝试 akshare
    chip = fetch_chip_akshare(args.code)
    if chip:
        source_used = "akshare"
        print(f"[chip] akshare 获取成功")
    else:
        # 回退到东财 API
        print(f"[chip] akshare 不可用，回退到东财 API...")
        chip = fetch_chip_eastmoney_api(args.code, args.market)
        if chip:
            source_used = "eastmoney"
            print(f"[chip] 东财 API 获取成功（数据有限）")

    if not chip:
        print(f"[chip] 所有数据源均失败")
        sys.exit(1)

    result = {
        "code": args.code,
        "fetch_time": datetime.now().isoformat(),
        "source": source_used,
        "chip_data": chip,
    }

    if args.price > 0:
        result["analysis"] = analyze_chip_status(chip, args.price)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"[chip] 结果已保存: {args.output}")


if __name__ == "__main__":
    main()
