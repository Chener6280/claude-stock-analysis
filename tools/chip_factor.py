#!/usr/bin/env python3
"""
筹码分布因子计算工具
来源: QuantsPlaybook (hugo2046) — 广发证券金工研报复现
数据层: akshare sina 源 (stock_zh_a_daily)

用法:
    python3 chip_factor.py --symbol sz000001 --N 60 --output ./chip_result.json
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


# ======================== 核心算法 (内嵌自 QuantsPlaybook) ========================

def _calc_triang_pdf(close, high, low, vol, min_p=None, max_p=None, step=0.01):
    """三角分布概率密度"""
    if min_p is None or max_p is None:
        min_p, max_p = low, high
    c = (close - low) / (high - low) if high != low else 0.5
    x = np.arange(min_p, max_p + step, step)
    pdf = np.empty_like(x, dtype=float)
    peak = low + (high - low) * c
    upper = high
    square_scale = (high - low) ** 2
    for i in range(len(x)):
        if low <= x[i] <= peak:
            pdf[i] = 2 * (x[i] - low) / (c * square_scale) if c != 0 else np.nan
        elif peak < x[i] <= upper:
            pdf[i] = 2 * (upper - x[i]) / (square_scale * (1 - c))
        else:
            pdf[i] = 0.0
    return pdf / np.sum(pdf) * vol


def _calc_cumpdf(curpdf: np.ndarray, turnover: np.ndarray, A: float = 1.0) -> np.ndarray:
    """计算N日累计的cumpdf"""
    decay = turnover * A
    diff = 1 - decay
    mul_array = (curpdf.T * decay).T
    size = len(turnover)
    cumpdf = np.empty(size)
    for i in range(size):
        cumpdf = cumpdf * diff[i] + mul_array[i] if i else curpdf[i] * decay[i]
    return cumpdf


def _calc_dist_chips(arr: pd.DataFrame, method: str = "triang", step: float = 0.01) -> pd.Series:
    """计算筹码分布"""
    arr = arr[["close", "high", "low", "vol", "turnover_rate"]].values.astype(float)
    max_p = np.nanmax(arr[:, 1])
    min_p = np.nanmin(arr[:, 2])
    xs = np.arange(min_p, max_p + step, step)
    curpdf = np.array([
        _calc_triang_pdf(row[0], row[1], row[2], row[3], min_p, max_p, step)
        for row in arr
    ])
    cum_vol = _calc_cumpdf(curpdf, arr[:, 4])
    return pd.Series(cum_vol, index=xs)


class _ChipFactor:
    """筹码分布因子计算类"""
    def __init__(self, close: float, cumpdf: pd.Series):
        self.close = close
        self.cumpdf = cumpdf
        self.cumpdf.index.names = ["price"]
        self.cumpdf.name = "cumpdf"

    def get_asr(self, lower=0.9, upper=1.1) -> float:
        return self.get_winner(upper * self.close) - self.get_winner(lower * self.close)

    def get_cyqk_c(self) -> float:
        return self.get_winner(self.close)

    def get_ckdw(self, scale=3) -> float:
        winsorize = self.cumpdf.clip(
            self.cumpdf.mean() - scale * self.cumpdf.std(),
            self.cumpdf.mean() + scale * self.cumpdf.std()
        )
        mean = self.get_cost(0.5)
        min_p = winsorize.idxmin()
        max_p = winsorize.idxmax()
        return (mean - min_p) / (max_p - min_p)

    def get_prp(self) -> float:
        avg = self.get_cost(0.5)
        return self.close / avg - 1

    def get_winner(self, price: float) -> float:
        tot_cnt = self.cumpdf.sum()
        acc_cum = self.cumpdf / tot_cnt
        return acc_cum[acc_cum.index <= price].sum()

    def get_cost(self, winner_ratio: float):
        if winner_ratio < 0 or winner_ratio > 1:
            raise ValueError("winner_ratio must be in [0,1]")
        tot_cnt = self.cumpdf.sum()
        acc_cum = (self.cumpdf / tot_cnt).cumsum()
        threshold_ser = acc_cum[acc_cum < winner_ratio]
        return np.nan if threshold_ser.empty else threshold_ser.index[-1]


# ======================== 对外接口 ========================

def get_kline(symbol: str, start: str = "20230101") -> pd.DataFrame:
    """获取个股日线数据 (akshare sina源)"""
    import akshare as ak
    end = datetime.now().strftime("%Y%m%d")
    adjust = "" if symbol.startswith("sh0") or symbol.startswith("sz0") else "qfq"
    df = ak.stock_zh_a_daily(symbol=symbol, start_date=start, end_date=end, adjust=adjust)
    df = df.rename(columns={"turnover": "turnover_rate"})
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    return df


def calc_chip_factors(df: pd.DataFrame, N: int = 60, step: float = 0.01) -> dict:
    """计算筹码分布衍生因子"""
    arr = df[["close", "high", "low", "volume", "turnover_rate"]].tail(N).copy()
    # sina源 turnover_rate 已是小数(如0.002=0.2%)
    if arr["turnover_rate"].max() > 0.5:
        arr["turnover_rate"] = arr["turnover_rate"] / 100.0
    arr = arr.rename(columns={"volume": "vol"})

    cumpdf = _calc_dist_chips(arr, method="triang", step=step)
    close_price = float(arr["close"].iloc[-1])
    factor = _ChipFactor(close=close_price, cumpdf=cumpdf)

    return {
        "date": str(df["date"].iloc[-1]),
        "close": close_price,
        "ASR": round(factor.get_asr(lower=0.9, upper=1.1), 4),
        "CYQK_C": round(factor.get_cyqk_c(), 4),
        "CKDW": round(factor.get_ckdw(scale=3), 4),
        "PRP": round(factor.get_prp(), 4),
        "avg_cost": round(factor.get_cost(0.5), 4) if pd.notna(factor.get_cost(0.5)) else None,
        "N": N,
        "step": step,
    }


def run(symbol: str, start: str = "20230101", N: int = 60, step: float = 0.01) -> dict:
    """完整运行筹码因子计算"""
    df = get_kline(symbol, start)
    chip = calc_chip_factors(df, N=N, step=step)
    return {
        "symbol": symbol,
        "data_points": len(df),
        "latest": chip,
    }


def main():
    parser = argparse.ArgumentParser(description="筹码分布因子计算")
    parser.add_argument("--symbol", default="sz000001", help="标的代码, e.g. sz000001, sh600519")
    parser.add_argument("--start", default="20230101", help="起始日期 YYYYMMDD")
    parser.add_argument("--output", default="", help="输出JSON路径")
    parser.add_argument("--N", type=int, default=60, help="筹码计算窗口")
    parser.add_argument("--step", type=float, default=0.01, help="价格步长")
    args = parser.parse_args()

    result = run(args.symbol, args.start, args.N, args.step)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, default=str)
        print(f"[OK] 结果已保存: {args.output}")


if __name__ == "__main__":
    main()
