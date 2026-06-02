#!/usr/bin/env python3
"""
回测持仓与现金管理 (Portfolio)
借鉴 Lean 的 SecurityPortfolioManager 设计
支持 T+1 资金冻结、持仓冻结、每日净值记录
"""
import os
os.environ["MPLBACKEND"] = "Agg"
os.environ["DISPLAY"] = ""

from typing import Dict, List, Optional
import pandas as pd
from datetime import datetime


class Position:
    """单只股票持仓"""

    def __init__(self, symbol: str):
        self.symbol = symbol
        self.quantity = 0          # 总持仓
        self.available = 0         # 可用持仓（T+1 冻结后）
        self.frozen = 0            # 冻结持仓（当日买入）
        self.avg_cost = 0.0        # 平均成本

    @property
    def market_value(self, price: float = 0) -> float:
        return self.quantity * price

    def __repr__(self):
        return f"Position({self.symbol}, qty={self.quantity}, avail={self.available}, cost={self.avg_cost:.2f})"


class Portfolio:
    """
    投资组合管理
    - cash: 可用现金
    - frozen_cash: 冻结现金（T+1 卖出资金未到账）
    - positions: 持仓字典
    - history: 每日净值历史
    """

    def __init__(self, initial_cash: float = 1_000_000.0):
        self.initial_cash = initial_cash
        self.cash = initial_cash
        self.frozen_cash = 0.0
        self.positions: Dict[str, Position] = {}
        self.history: List[Dict] = []
        self.trades: List[Dict] = []
        self._last_price: Dict[str, float] = {}

    @property
    def total_value(self) -> float:
        """总资产 = 可用现金 + 冻结现金 + 持仓市值"""
        pos_value = sum(
            p.quantity * self._last_price.get(p.symbol, 0)
            for p in self.positions.values()
        )
        return self.cash + self.frozen_cash + pos_value

    def update_price(self, symbol: str, price: float):
        """更新最新价格"""
        self._last_price[symbol] = price

    def get_position(self, symbol: str) -> Position:
        if symbol not in self.positions:
            self.positions[symbol] = Position(symbol)
        return self.positions[symbol]

    def buy(self, symbol: str, quantity: int, price: float, fee: float = 0.0,
            date: Optional[datetime] = None) -> bool:
        """
        买入
        :return: 是否成功
        """
        cost = quantity * price + fee
        if cost > self.cash:
            return False

        self.cash -= cost
        pos = self.get_position(symbol)
        # 更新平均成本
        total_cost = pos.avg_cost * pos.quantity + quantity * price
        pos.quantity += quantity
        pos.frozen += quantity  # 当日买入冻结
        pos.avg_cost = total_cost / pos.quantity if pos.quantity > 0 else 0

        self.trades.append({
            "date": date,
            "symbol": symbol,
            "action": "BUY",
            "quantity": quantity,
            "price": price,
            "fee": fee,
        })
        return True

    def sell(self, symbol: str, quantity: int, price: float, fee: float = 0.0,
             date: Optional[datetime] = None) -> bool:
        """
        卖出
        :return: 是否成功
        """
        pos = self.get_position(symbol)
        if quantity > pos.available:
            return False

        revenue = quantity * price - fee
        self.cash += revenue
        pos.quantity -= quantity
        pos.available -= quantity

        if pos.quantity <= 0:
            pos.avg_cost = 0.0

        self.trades.append({
            "date": date,
            "symbol": symbol,
            "action": "SELL",
            "quantity": quantity,
            "price": price,
            "fee": fee,
        })
        return True

    def settle_t1(self, date: Optional[datetime] = None):
        """
        T+1 结算：将前一日冻结的持仓转为可用，将前一日卖出资金解冻
        在每日开盘前调用
        """
        # 持仓解冻：frozen -> available
        for pos in self.positions.values():
            pos.available += pos.frozen
            pos.frozen = 0

        # 资金解冻：frozen_cash -> cash
        self.cash += self.frozen_cash
        self.frozen_cash = 0.0

    def record(self, date: datetime):
        """记录当日净值"""
        pos_value = sum(
            pos.quantity * self._last_price.get(pos.symbol, 0)
            for pos in self.positions.values()
        )
        total = self.cash + self.frozen_cash + pos_value
        self.history.append({
            "date": date,
            "cash": round(self.cash, 2),
            "frozen_cash": round(self.frozen_cash, 2),
            "position_value": round(pos_value, 2),
            "total_value": round(total, 2),
            "return_pct": round((total / self.initial_cash - 1) * 100, 4),
        })

    def get_history_df(self) -> pd.DataFrame:
        if not self.history:
            return pd.DataFrame()
        df = pd.DataFrame(self.history)
        df["date"] = pd.to_datetime(df["date"])
        return df.set_index("date")

    def get_trades_df(self) -> pd.DataFrame:
        if not self.trades:
            return pd.DataFrame()
        return pd.DataFrame(self.trades)
