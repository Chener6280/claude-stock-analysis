#!/usr/bin/env python3
"""
HT (Hilbert Transform) 简化版择时信号计算工具
来源: QuantsPlaybook (hugo2046) — 招商证券《技术择时系列研究：结合改进HHT模型和分类算法的交易策略》

说明: 本版本为"HT基础版"，仅做平滑+差分+希尔伯特变换，不涉及EMD分解和机器学习分类。
完整HHT版本需要PyEMD+sklearn，依赖较重，后续如环境就绪可进一步集成。

核心逻辑:
    1. 对收盘价做MA平滑（去噪）
    2. 对平滑后的序列做差分（去趋势）
    3. 对差分序列做希尔伯特变换，提取瞬时相位
    4. 相位在 [-pi/2, pi/2] 范围内 → 看多信号(1)，否则看空(0)

用法:
    python3 ht_signal.py --symbol sh000001 --output ./ht.json
"""
import os
os.environ["MPLBACKEND"] = "Agg"
os.environ["DISPLAY"] = ""

import argparse
import json
import numpy as np
import pandas as pd
from datetime import datetime
from pathlib import Path
from scipy.signal import hilbert


def get_kline(symbol: str, start: str) -> pd.DataFrame:
    """获取指数/个股日线数据"""
    import akshare as ak
    end = datetime.now().strftime("%Y%m%d")
    adjust = "" if symbol.startswith("sh0") or symbol.startswith("sz0") else "qfq"
    df = ak.stock_zh_a_daily(symbol=symbol, start_date=start, end_date=end, adjust=adjust)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").set_index("date")
    return df


def calc_instantaneous_phase(signal: np.ndarray) -> np.ndarray:
    """计算希尔伯特变换后的瞬时相位"""
    analytic_signal = hilbert(signal)
    return np.angle(analytic_signal)


def get_ht_signal(df: pd.DataFrame, ma_period: int = 60, ht_period: int = 30) -> pd.DataFrame:
    """
    获取HT择时信号
    :param df: 包含close列的DataFrame
    :param ma_period: 移动平均平滑周期 (默认60)
    :param ht_period: 希尔伯特变换滚动窗口 (默认30)
    :return: 新增binary_signal列的DataFrame (1=看多, 0=看空)
    """
    df = df.copy()
    # 平滑 + 差分
    smoothed = df["close"].rolling(ma_period).mean()
    differenced = smoothed.diff().dropna()
    # 滚动HT: 对每个窗口做hilbert变换，取最后一个值的相位判断
    binary_signal = differenced.rolling(ht_period).apply(
        lambda x: 1 if calc_instantaneous_phase(x)[-1] >= -np.pi / 2
                  and calc_instantaneous_phase(x)[-1] <= np.pi / 2 else 0,
        raw=True,
    )
    df["binary_signal"] = binary_signal
    return df


def run(symbol: str, start: str = "20220101", ma_period: int = 60, ht_period: int = 30) -> dict:
    """完整运行HT信号计算"""
    df = get_kline(symbol, start)
    df = get_ht_signal(df, ma_period=ma_period, ht_period=ht_period)
    latest = df.iloc[-1]
    signal_val = latest["binary_signal"]
    signal_str = "看多" if signal_val == 1 else "看空" if signal_val == 0 else "无信号"

    # 计算近期信号占比（过去20个交易日）
    recent = df["binary_signal"].dropna().tail(20)
    bullish_ratio = recent.mean() if not recent.empty else None

    return {
        "symbol": symbol,
        "data_points": len(df),
        "params": {"ma_period": ma_period, "ht_period": ht_period},
        "latest": {
            "date": str(df.index[-1]),
            "close": round(float(latest["close"]), 4),
            "ht_signal": int(signal_val) if pd.notna(signal_val) else None,
            "signal": signal_str,
            "recent_20d_bullish_ratio": round(float(bullish_ratio), 4) if bullish_ratio is not None else None,
        },
        "history": df[["close", "binary_signal"]].tail(30).reset_index().rename(
            columns={"index": "date"}
        ).to_dict(orient="records"),
    }


def main():
    parser = argparse.ArgumentParser(description="HT 希尔伯特变换择时信号计算")
    parser.add_argument("--symbol", default="sh000001", help="标的代码")
    parser.add_argument("--start", default="20220101", help="起始日期")
    parser.add_argument("--output", default="", help="输出JSON路径")
    parser.add_argument("--ma", type=int, default=60, help="平滑MA周期")
    parser.add_argument("--ht", type=int, default=30, help="HT滚动窗口")
    args = parser.parse_args()

    result = run(args.symbol, args.start, args.ma, args.ht)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, default=str)
        print(f"[OK] 结果已保存: {args.output}")


if __name__ == "__main__":
    main()
