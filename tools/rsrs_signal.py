#!/usr/bin/env python3
"""
RSRS 择时信号计算工具
来源: QuantsPlaybook (hugo2046) — 光大证券金工研报复现
数据层: akshare sina 源 (stock_zh_a_daily)

用法:
    python3 rsrs_signal.py --symbol sh000001 --start 20220101 --output ./rsrs_result.json
    python3 rsrs_signal.py --symbol sz000001 --start 20230101 --output ./rsrs_result.json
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


def get_kline(symbol: str, start: str) -> pd.DataFrame:
    """获取指数/个股日线数据 (akshare sina源)"""
    import akshare as ak
    end = datetime.now().strftime("%Y%m%d")
    # 指数不需要复权
    adjust = "" if symbol.startswith("sh0") or symbol.startswith("sz0") else "qfq"
    df = ak.stock_zh_a_daily(symbol=symbol, start_date=start, end_date=end, adjust=adjust)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    return df


def calc_rsrs_slope(df: pd.DataFrame, N: int = 18) -> pd.DataFrame:
    """计算RSRS斜率: high = alpha + beta * low 的 beta"""
    df = df.copy()
    temp = [np.nan] * N
    for row in range(len(df) - N):
        y = df["high"].iloc[row:row + N].values
        x = df["low"].iloc[row:row + N].values
        beta = np.polyfit(x, y, 1)[0]
        temp.append(beta)
    df["RSRS"] = temp
    return df


def calc_rsrs_zscore(df: pd.DataFrame, M: int = 600) -> pd.DataFrame:
    """计算RSRS标准分: 前M日斜率序列的z-score"""
    df = df.copy()
    rsrs = df["RSRS"]
    rolling_mean = rsrs.rolling(M, min_periods=M)
    mean = rolling_mean.mean()
    std = rolling_mean.std()
    df["RSRS_Z"] = (rsrs - mean) / std
    return df


def timing_signal(df: pd.DataFrame, upper: float = 0.7, lower: float = -0.7) -> dict:
    """RSRS标准分择时信号"""
    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else latest
    z = latest["RSRS_Z"]
    z_prev = prev["RSRS_Z"]
    signal = "观望"
    if pd.notna(z):
        if z > upper and (pd.isna(z_prev) or z_prev <= upper):
            signal = "买入"
        elif z < lower and (pd.isna(z_prev) or z_prev >= lower):
            signal = "卖出"
        elif z > upper:
            signal = "持仓"
        elif z < lower:
            signal = "空仓"
    return {
        "date": str(latest["date"]),
        "close": round(float(latest["close"]), 4),
        "RSRS_slope": round(float(latest["RSRS"]), 4) if pd.notna(latest["RSRS"]) else None,
        "RSRS_zscore": round(float(z), 4) if pd.notna(z) else None,
        "threshold_upper": upper,
        "threshold_lower": lower,
        "signal": signal,
        "N": 18,
        "M": 600,
    }


def run(symbol: str, start: str = "20220101", N: int = 18, M: int = 600,
        upper: float = 0.7, lower: float = -0.7) -> dict:
    """完整运行RSRS计算"""
    df = get_kline(symbol, start)
    df = calc_rsrs_slope(df, N=N)
    df = calc_rsrs_zscore(df, M=M)
    sig = timing_signal(df, upper=upper, lower=lower)
    return {
        "symbol": symbol,
        "data_points": len(df),
        "latest": sig,
        "history": df[["date", "close", "RSRS", "RSRS_Z"]].tail(30).to_dict(orient="records"),
    }


def main():
    parser = argparse.ArgumentParser(description="RSRS 择时信号计算")
    parser.add_argument("--symbol", default="sh000001", help="标的代码, e.g. sh000001, sz000001")
    parser.add_argument("--start", default="20220101", help="起始日期 YYYYMMDD")
    parser.add_argument("--output", default="", help="输出JSON路径")
    parser.add_argument("--N", type=int, default=18, help="斜率计算窗口")
    parser.add_argument("--M", type=int, default=600, help="标准分计算窗口")
    parser.add_argument("--upper", type=float, default=0.7, help="买入阈值")
    parser.add_argument("--lower", type=float, default=-0.7, help="卖出阈值")
    args = parser.parse_args()

    result = run(args.symbol, args.start, args.N, args.M, args.upper, args.lower)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, default=str)
        print(f"[OK] 结果已保存: {args.output}")


if __name__ == "__main__":
    main()
