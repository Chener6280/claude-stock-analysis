#!/usr/bin/env python3
"""
QRS 择时信号计算工具
来源: QuantsPlaybook (hugo2046) — 中金公司《量化择时系列（1）》
核心改进: 在 RSRS 基础上引入相关系数惩罚项 (corr^n)，增强信号稳定性

用法:
    python3 qrs_signal.py --symbol sh000001 --output ./qrs.json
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


# ======================== 核心算法 (内嵌自 SignalMaker/qrs.py) ========================

def _sliding_window(arr: np.ndarray, window: int, step: int = 1):
    """生成滑动窗口"""
    n_samples = arr.shape[0]
    if n_samples < window:
        raise ValueError(f"输入数据长度{n_samples}小于窗口长度{window}")
    num_windows = (n_samples - window) // step + 1
    new_shape = (num_windows, window) + arr.shape[1:]
    new_strides = (arr.strides[0] * step, arr.strides[0]) + arr.strides[1:]
    sliding_view = np.lib.stride_tricks.as_strided(
        arr, shape=new_shape, strides=new_strides, writeable=False
    )
    yield from sliding_view


def _calc_corrcoef(low: np.ndarray, high: np.ndarray) -> np.ndarray:
    """计算相关系数"""
    if low.shape != high.shape:
        raise ValueError("low and high must have the same shape")
    if low.ndim == 2:
        corr_matrix = np.corrcoef(high, low, rowvar=False)
        return np.diagonal(corr_matrix, offset=low.shape[1])
    elif low.ndim == 1:
        return np.corrcoef(high, low)[0, 1]


def _calc_beta(low: np.ndarray, high: np.ndarray) -> np.ndarray:
    """计算 beta = std(high)/std(low) * corr"""
    corr = _calc_corrcoef(low, high)
    return np.std(high, axis=0) / np.std(low, axis=0) * corr


def _calc_zscore(data: np.ndarray) -> np.ndarray:
    """计算z-score"""
    return (data - np.nanmean(data, axis=0)) / np.nanstd(data, axis=0)


class QRSCreator:
    """QRS信号生成器"""

    def __init__(self, low_series: pd.Series, high_series: pd.Series):
        if low_series.shape != high_series.shape:
            raise ValueError("low and high must have the same shape")
        low_series, high_series = low_series.align(high_series)
        self.low_arr = low_series.values
        self.high_arr = high_series.values
        self.index = low_series.index

    def _get_index(self, regression_window: int, zscore_window: int = 0) -> pd.DatetimeIndex:
        offset = 2 if zscore_window else 1
        return self.index[regression_window + zscore_window - offset:]

    def fit(self, regression_window: int = 18, zscore_window: int = 600,
            n: int = 2, adjust_regulation: bool = False) -> pd.DataFrame:
        """
        计算QRS信号
        :param regression_window: 回归窗口N (默认18)
        :param zscore_window: zscore窗口M (默认600)
        :param n: 相关系数幂指数 (默认2)
        :param adjust_regulation: 是否调整regulation (默认False)
        :return: DataFrame(index=date, columns=['Signal'])
        """
        # 拼接low/high用于滑动窗口
        data = np.stack([self.low_arr, self.high_arr], axis=1)

        # 1. 计算beta矩阵
        beta_matrix = np.array([
            _calc_beta(window[:, 0], window[:, 1])
            for window in _sliding_window(data, regression_window)
        ])

        # 2. 计算zscore
        zscore_beta = np.array([
            _calc_zscore(arr)[-1]
            for arr in _sliding_window(beta_matrix, zscore_window)
        ])

        # 3. 计算regulation (corr^n)
        corr_matrix = np.array([
            _calc_corrcoef(window[:, 0], window[:, 1])
            for window in _sliding_window(data, regression_window)
        ])
        regulation = np.power(corr_matrix, n)[zscore_window - 1:]

        if adjust_regulation:
            regulation_ser = pd.Series(regulation, index=self._get_index(regression_window))
            regulation_mean = regulation_ser.rolling(regression_window).mean()
            regulation = (regulation_ser / regulation_mean).values

        idx = self._get_index(regression_window, zscore_window)
        signal = pd.DataFrame(zscore_beta * regulation, index=idx, columns=["Signal"])
        return signal


# ======================== 对外接口 ========================

def get_kline(symbol: str, start: str) -> pd.DataFrame:
    """获取指数/个股日线数据"""
    import akshare as ak
    end = datetime.now().strftime("%Y%m%d")
    adjust = "" if symbol.startswith("sh0") or symbol.startswith("sz0") else "qfq"
    df = ak.stock_zh_a_daily(symbol=symbol, start_date=start, end_date=end, adjust=adjust)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").set_index("date")
    return df


def run(symbol: str, start: str = "20220101", N: int = 18, M: int = 600,
        n: int = 2, adjust_regulation: bool = False) -> dict:
    """完整运行QRS计算"""
    df = get_kline(symbol, start)
    qrs = QRSCreator(df["low"], df["high"])
    signal_df = qrs.fit(regression_window=N, zscore_window=M, n=n,
                        adjust_regulation=adjust_regulation)
    latest = signal_df.iloc[-1]
    z = latest["Signal"]
    signal = "观望"
    if z > 0.7:
        signal = "买入"
    elif z < -0.7:
        signal = "卖出"

    return {
        "symbol": symbol,
        "data_points": len(df),
        "params": {"N": N, "M": M, "n": n, "adjust_regulation": adjust_regulation},
        "latest": {
            "date": str(signal_df.index[-1]),
            "close": round(float(df["close"].iloc[-1]), 4),
            "QRS_signal": round(float(z), 4),
            "signal": signal,
        },
        "history": signal_df.tail(30).reset_index().rename(
            columns={"index": "date"}
        ).to_dict(orient="records"),
    }


def main():
    parser = argparse.ArgumentParser(description="QRS 择时信号计算")
    parser.add_argument("--symbol", default="sh000001", help="标的代码")
    parser.add_argument("--start", default="20220101", help="起始日期")
    parser.add_argument("--output", default="", help="输出JSON路径")
    parser.add_argument("--N", type=int, default=18, help="回归窗口")
    parser.add_argument("--M", type=int, default=600, help="zscore窗口")
    parser.add_argument("--n", type=int, default=2, help="相关系数幂指数")
    parser.add_argument("--adjust", action="store_true", help="启用regulation调整")
    args = parser.parse_args()

    result = run(args.symbol, args.start, args.N, args.M, args.n, args.adjust)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, default=str)
        print(f"[OK] 结果已保存: {args.output}")


if __name__ == "__main__":
    main()
