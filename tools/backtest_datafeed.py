#!/usr/bin/env python3
"""
回测数据接入层 (DataFeed)
借鉴 Lean 的 SubscriptionDataReader + Synchronizer 设计
复用现有 akshare sina 源，统一获取日线数据
"""
import os
os.environ["MPLBACKEND"] = "Agg"
os.environ["DISPLAY"] = ""

from typing import Dict, List, Optional
import pandas as pd
from datetime import datetime


class DataFeed:
    """统一数据接入层"""

    @staticmethod
    def get_daily(symbol: str, start: str, end: Optional[str] = None) -> pd.DataFrame:
        """
        获取日线数据
        symbol: sh000001 / sz000001 / sh600519
        start/end: YYYYMMDD
        返回: index=date, columns=[open,high,low,close,volume,amount,turnover_rate]
        """
        import akshare as ak
        end = end or datetime.now().strftime("%Y%m%d")

        # 统一使用 sina 源，指数和个股都走 stock_zh_a_daily
        # 尝试多种数据源
        last_err = None
        # 1. sina 源
        try:
            df = ak.stock_zh_a_daily(symbol=symbol, start_date=start, end_date=end, adjust="")
        except Exception as e1:
            last_err = e1
            # 2. 东财源
            try:
                code = symbol.replace("sh", "").replace("sz", "").replace("bj", "")
                df = ak.stock_zh_a_hist(symbol=code, period="daily", start_date=start, end_date=end, adjust="")
                df = df.rename(columns={
                    "日期": "date", "开盘": "open", "收盘": "close",
                    "最高": "high", "最低": "low", "成交量": "volume",
                    "成交额": "amount", "换手率": "turnover_rate"
                })
            except Exception as e2:
                last_err = e2
                # 3. mootdx 源（指数和个股都支持）
                try:
                    from mootdx.quotes import Quotes
                    client = Quotes.factory(market='std')
                    market_code = 1 if symbol.startswith("sh") or symbol.startswith("0") else 0
                    raw_code = symbol.replace("sh", "").replace("sz", "").replace("bj", "")
                    df = client.bars(symbol=raw_code, category=4, offset=500, market=market_code)
                    df = df.rename(columns={"datetime": "date"})
                except Exception as e3:
                    last_err = e3
                    raise RuntimeError(f"无法获取 {symbol} 数据: {last_err}")

        df = df.rename(columns={"turnover": "turnover_rate"})
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").set_index("date")
        # 确保列名统一
        for col in ["open", "high", "low", "close", "volume", "amount", "turnover_rate"]:
            if col not in df.columns:
                df[col] = 0.0
        return df

    @staticmethod
    def get_benchmark(start: str, end: Optional[str] = None) -> pd.Series:
        """获取沪深300基准收益率序列"""
        df = DataFeed.get_daily("sh000300", start, end)
        return df["close"].pct_change(fill_method=None)


class TimeSlice:
    """
    借鉴 Lean 的 TimeSlice 设计
    某一时刻的所有数据聚合
    """

    def __init__(self, date: pd.Timestamp, ohlcv: Dict, signals: Optional[Dict] = None,
                 factors: Optional[Dict] = None):
        self.date = date
        self.ohlcv = ohlcv  # {open, high, low, close, volume, amount, turnover_rate}
        self.signals = signals or {}  # 策略信号
        self.factors = factors or {}  # 因子值

    @property
    def close(self) -> float:
        return float(self.ohlcv.get("close", 0))

    @property
    def open(self) -> float:
        return float(self.ohlcv.get("open", 0))

    @property
    def high(self) -> float:
        return float(self.ohlcv.get("high", 0))

    @property
    def low(self) -> float:
        return float(self.ohlcv.get("low", 0))

    @property
    def volume(self) -> float:
        return float(self.ohlcv.get("volume", 0))

    @property
    def turnover_rate(self) -> float:
        return float(self.ohlcv.get("turnover_rate", 0))

    def __repr__(self):
        return f"TimeSlice({self.date.strftime('%Y-%m-%d')}, close={self.close})"
