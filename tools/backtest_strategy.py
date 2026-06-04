#!/usr/bin/env python3
"""
回测策略基类与适配器
借鉴 Lean 的 QCAlgorithm 基类设计
支持已有 6 大策略模块的直接接入
"""
import os
os.environ["MPLBACKEND"] = "Agg"
os.environ["DISPLAY"] = ""

from typing import Dict, Optional
import pandas as pd
import numpy as np


class StrategyBase:
    """
    策略基类
    用户策略需继承此类，实现 initialize 和 on_data 方法
    """

    def __init__(self):
        self.params = {}
        self.context = None

    def initialize(self, context):
        """初始化参数"""
        self.context = context

    def on_data(self, context, slice):
        """
        主交易逻辑
        context: 回测上下文（含 portfolio, broker, symbol 等）
        slice: TimeSlice 当前时刻数据
        """
        raise NotImplementedError

    def buy(self, context, slice, quantity: int):
        """买入指令"""
        symbol = context.symbol
        price = slice.close
        ok, msg = context.broker.can_buy(
            context.portfolio, symbol, quantity, price,
            limit_up=slice.high * 1.1 if hasattr(slice, 'high') else float('inf')
        )
        if ok:
            return context.broker.execute_buy(
                context.portfolio, symbol, quantity, price, slice.volume, slice.date
            )
        return False

    def sell(self, context, slice, quantity: int):
        """卖出指令"""
        symbol = context.symbol
        price = slice.close
        ok, msg = context.broker.can_sell(
            context.portfolio, symbol, quantity, price,
            limit_down=slice.low * 0.9 if hasattr(slice, 'low') else 0
        )
        if ok:
            return context.broker.execute_sell(
                context.portfolio, symbol, quantity, price, slice.volume, slice.date
            )
        return False

    def sell_all(self, context, slice):
        """清仓"""
        symbol = context.symbol
        pos = context.portfolio.get_position(symbol)
        if pos.available > 0:
            return self.sell(context, slice, pos.available)
        return False


class RSRS_Strategy(StrategyBase):
    """RSRS 择时策略适配器"""

    def __init__(self, N: int = 18, M: int = 600, upper: float = 0.7, lower: float = -0.7):
        super().__init__()
        self.N = N
        self.M = M
        self.upper = upper
        self.lower = lower
        self.name = "RSRS"

    def on_data(self, context, slice):
        from rsrs_signal import calc_rsrs_slope, calc_rsrs_zscore
        symbol = context.symbol
        # 需要访问历史数据
        hist = context.get_history(symbol, max(self.N, self.M) + 10)
        if len(hist) < self.M:
            return

        df = hist.copy()
        df = calc_rsrs_slope(df, N=self.N)
        df = calc_rsrs_zscore(df, M=self.M)
        latest = df.iloc[-1]
        z = latest.get("RSRS_Z")
        if pd.isna(z):
            return

        pos = context.portfolio.get_position(symbol)
        if z > self.upper and pos.available <= 0:
            # 买入信号
            target_qty = self._calc_position(context, 0.95)
            self.buy(context, slice, target_qty)
        elif z < self.lower and pos.available > 0:
            # 卖出信号
            self.sell_all(context, slice)

    def _calc_position(self, context, pct: float) -> int:
        """按资金比例计算买入股数（100整数倍）"""
        price = context.get_price(context.symbol)
        cash = context.portfolio.cash * pct
        qty = int(cash / price / 100) * 100
        return max(qty, 0)


class QRS_Strategy(StrategyBase):
    """QRS 择时策略适配器"""

    def __init__(self, N: int = 18, M: int = 600, n: int = 2):
        super().__init__()
        self.N = N
        self.M = M
        self.n = n
        self.name = "QRS"

    def on_data(self, context, slice):
        from qrs_signal import QRSCreator
        symbol = context.symbol
        hist = context.get_history(symbol, self.M + 20)
        if len(hist) < self.M:
            return

        qrs = QRSCreator(hist["low"], hist["high"])
        signal_df = qrs.fit(regression_window=self.N, zscore_window=self.M, n=self.n)
        if signal_df.empty:
            return
        latest_signal = signal_df["Signal"].iloc[-1]

        pos = context.portfolio.get_position(symbol)
        if latest_signal > 0.7 and pos.available <= 0:
            target_qty = self._calc_position(context, 0.95)
            self.buy(context, slice, target_qty)
        elif latest_signal < -0.7 and pos.available > 0:
            self.sell_all(context, slice)

    def _calc_position(self, context, pct: float) -> int:
        price = context.get_price(context.symbol)
        cash = context.portfolio.cash * pct
        qty = int(cash / price / 100) * 100
        return max(qty, 0)


class HT_Strategy(StrategyBase):
    """HT 希尔伯特变换策略适配器"""

    def __init__(self, ma_period: int = 60, ht_period: int = 30):
        super().__init__()
        self.ma_period = ma_period
        self.ht_period = ht_period
        self.name = "HT"

    def on_data(self, context, slice):
        from ht_signal import get_ht_signal
        symbol = context.symbol
        hist = context.get_history(symbol, self.ma_period + self.ht_period + 10)
        if len(hist) < self.ma_period + self.ht_period:
            return

        df = get_ht_signal(hist.copy(), ma_period=self.ma_period, ht_period=self.ht_period)
        latest = df.iloc[-1]
        signal = latest.get("binary_signal")
        if pd.isna(signal):
            return

        pos = context.portfolio.get_position(symbol)
        if signal == 1 and pos.available <= 0:
            target_qty = self._calc_position(context, 0.95)
            self.buy(context, slice, target_qty)
        elif signal == 0 and pos.available > 0:
            self.sell_all(context, slice)

    def _calc_position(self, context, pct: float) -> int:
        price = context.get_price(context.symbol)
        cash = context.portfolio.cash * pct
        qty = int(cash / price / 100) * 100
        return max(qty, 0)


class Chip_Strategy(StrategyBase):
    """筹码分布因子策略适配器"""

    def __init__(self, N: int = 60):
        super().__init__()
        self.N = N
        self.name = "Chip"

    def on_data(self, context, slice):
        from chip_factor import calc_chip_factors
        symbol = context.symbol
        hist = context.get_history(symbol, self.N + 10)
        if len(hist) < self.N:
            return

        chip = calc_chip_factors(hist, N=self.N, step=0.01)
        prp = chip.get("PRP", 0)
        cyqk_c = chip.get("CYQK_C", 0)

        pos = context.portfolio.get_position(symbol)
        # 低位密集 + 获利盘低 -> 买入
        if prp < -0.05 and cyqk_c < 0.3 and pos.available <= 0:
            target_qty = self._calc_position(context, 0.95)
            self.buy(context, slice, target_qty)
        # 高位密集 + 获利盘高 -> 卖出
        elif prp > 0.05 and cyqk_c > 0.8 and pos.available > 0:
            self.sell_all(context, slice)

    def _calc_position(self, context, pct: float) -> int:
        price = context.get_price(context.symbol)
        cash = context.portfolio.cash * pct
        qty = int(cash / price / 100) * 100
        return max(qty, 0)


class Composite_Strategy(StrategyBase):
    """
    综合策略：四择时信号投票 + 筹码/行为因子过滤
    """

    def __init__(self):
        super().__init__()
        self.name = "Composite"

    def on_data(self, context, slice):
        from chip_factor import calc_chip_factors
        from behavior_factors import calc_coin_team_factor, calc_str_factor

        symbol = context.symbol
        hist = context.get_history(symbol, 600 + 20)
        if len(hist) < 600:
            return

        # 1. 择时信号
        timing_score = self._calc_timing_score(hist)

        # 2. 筹码因子过滤
        chip = calc_chip_factors(hist, N=60)
        prp = chip.get("PRP", 0)

        # 3. 行为因子过滤
        coin = calc_coin_team_factor(hist)
        coin_type = coin.get("type", "")

        pos = context.portfolio.get_position(symbol)

        # 综合判断
        if timing_score >= 2 and prp < 0.05 and coin_type == "硬币型" and pos.available <= 0:
            target_qty = self._calc_position(context, 0.95)
            self.buy(context, slice, target_qty)
        elif timing_score <= -2 and pos.available > 0:
            self.sell_all(context, slice)

    def _calc_timing_score(self, hist: pd.DataFrame) -> int:
        """计算择时信号综合得分"""
        from rsrs_signal import calc_rsrs_slope, calc_rsrs_zscore
        from ht_signal import get_ht_signal
        from qrs_signal import QRSCreator

        score = 0
        # RSRS
        try:
            df = calc_rsrs_slope(hist.copy(), N=18)
            df = calc_rsrs_zscore(df, M=600)
            z = df["RSRS_Z"].iloc[-1]
            if z > 0.7:
                score += 1
            elif z < -0.7:
                score -= 1
        except Exception:
            pass

        # QRS
        try:
            qrs = QRSCreator(hist["low"], hist["high"])
            qrs_df = qrs.fit(18, 600, n=2)
            if not qrs_df.empty:
                s = qrs_df["Signal"].iloc[-1]
                if s > 0.7:
                    score += 1
                elif s < -0.7:
                    score -= 1
        except Exception:
            pass

        # HT
        try:
            ht_df = get_ht_signal(hist.copy(), ma_period=60, ht_period=30)
            sig = ht_df["binary_signal"].iloc[-1]
            if sig == 1:
                score += 1
            elif sig == 0:
                score -= 1
        except Exception:
            pass

        return score

    def _calc_position(self, context, pct: float) -> int:
        price = context.get_price(context.symbol)
        cash = context.portfolio.cash * pct
        qty = int(cash / price / 100) * 100
        return max(qty, 0)


STRATEGY_REGISTRY = {
    "RSRS": RSRS_Strategy,
    "QRS": QRS_Strategy,
    "HT": HT_Strategy,
    "Chip": Chip_Strategy,
    "Composite": Composite_Strategy,
}
