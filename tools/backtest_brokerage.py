#!/usr/bin/env python3
"""
回测交易规则模型 (Brokerage)
借鉴 Lean 的 IBrokerageModel 策略模式
适配 A 股规则：T+1、涨跌停、手数限制、佣金/印花税/过户费
"""
import os
os.environ["MPLBACKEND"] = "Agg"
os.environ["DISPLAY"] = ""

from typing import Optional, Tuple
from datetime import datetime


class FeeModel:
    """A股交易成本模型"""

    @staticmethod
    def calc_fee(quantity: int, price: float, action: str) -> float:
        """
        计算交易费用
        action: BUY / SELL
        佣金: 万2.5, 最低5元
        印花税: 卖出千0.5
        过户费: 成交金额的0.001% (双向, 沪市收取)
        """
        amount = quantity * price
        commission = max(amount * 0.00025, 5.0)
        stamp_tax = amount * 0.0005 if action == "SELL" else 0.0
        transfer_fee = amount * 0.00001  # 简化处理
        return commission + stamp_tax + transfer_fee


class SlippageModel:
    """滑点模型"""

    @staticmethod
    def calc_slippage(price: float, quantity: int, volume: float) -> float:
        """
        基于成交量的滑点估计
        成交量越大，滑点越小
        """
        if volume <= 0:
            return price * 0.001  # 默认 0.1%
        impact = min(quantity / volume * 0.01, 0.005)  # 最大 0.5%
        return price * impact


class Brokerage:
    """
    A股虚拟券商
    处理：T+1、涨跌停、手数限制、费用、滑点
    """

    def __init__(self, enable_t1: bool = True, enable_limit: bool = True):
        self.enable_t1 = enable_t1
        self.enable_limit = enable_limit
        self.fee_model = FeeModel()
        self.slippage_model = SlippageModel()

    def can_buy(self, portfolio, symbol: str, quantity: int, price: float,
                limit_up: float = float('inf')) -> Tuple[bool, str]:
        """
        检查是否可以买入
        """
        # 手数限制：买入必须是100股整数倍
        if quantity <= 0:
            return False, "买入数量必须大于0"
        if quantity % 100 != 0:
            return False, f"买入数量必须是100的整数倍，当前{quantity}"

        # 涨跌停限制：涨停不可买入
        if self.enable_limit and price >= limit_up:
            return False, f"涨停价({limit_up:.2f})不可买入"

        # 资金检查
        fee = self.fee_model.calc_fee(quantity, price, "BUY")
        cost = quantity * price + fee
        if cost > portfolio.cash:
            return False, f"资金不足: 需要{cost:.2f}, 可用{portfolio.cash:.2f}"

        return True, "OK"

    def can_sell(self, portfolio, symbol: str, quantity: int, price: float,
                 limit_down: float = 0) -> Tuple[bool, str]:
        """
        检查是否可以卖出
        """
        if quantity <= 0:
            return False, "卖出数量必须大于0"

        pos = portfolio.get_position(symbol)

        # T+1 限制：当日买入不可卖出
        available = pos.available if self.enable_t1 else pos.quantity
        if quantity > available:
            return False, f"T+1限制: 可用持仓{available}, 尝试卖出{quantity}"

        # 涨跌停限制：跌停不可卖出
        if self.enable_limit and price <= limit_down:
            return False, f"跌停价({limit_down:.2f})不可卖出"

        return True, "OK"

    def execute_buy(self, portfolio, symbol: str, quantity: int, price: float,
                    volume: float, date: Optional[datetime] = None) -> bool:
        """
        执行买入
        包含滑点和费用
        """
        slippage = self.slippage_model.calc_slippage(price, quantity, volume)
        executed_price = price + slippage
        fee = self.fee_model.calc_fee(quantity, executed_price, "BUY")

        ok = portfolio.buy(symbol, quantity, executed_price, fee, date)
        return ok

    def execute_sell(self, portfolio, symbol: str, quantity: int, price: float,
                     volume: float, date: Optional[datetime] = None) -> bool:
        """
        执行卖出
        卖出资金进入 frozen_cash（T+1 到账）
        """
        slippage = self.slippage_model.calc_slippage(price, quantity, volume)
        executed_price = price - slippage
        fee = self.fee_model.calc_fee(quantity, executed_price, "SELL")

        ok = portfolio.sell(symbol, quantity, executed_price, fee, date)
        if ok and self.enable_t1:
            # T+1: 卖出资金冻结
            revenue = quantity * executed_price - fee
            portfolio.cash -= revenue
            portfolio.frozen_cash += revenue
        return ok
