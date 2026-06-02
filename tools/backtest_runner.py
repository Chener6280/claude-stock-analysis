#!/usr/bin/env python3
"""
回测运行入口 (Runner)
借鉴 Lean 的 Engine + AlgorithmManager 设计
支持单策略回测、多策略对比、A股规则适配
"""
import os
os.environ["MPLBACKEND"] = "Agg"
os.environ["DISPLAY"] = ""

import argparse
import json
import sys
import warnings
from pathlib import Path
from datetime import datetime
from typing import List

import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

from backtest_datafeed import DataFeed, TimeSlice
from backtest_portfolio import Portfolio
from backtest_brokerage import Brokerage
from backtest_strategy import STRATEGY_REGISTRY
from backtest_analyzer import PerformanceAnalyzer

warnings.filterwarnings("ignore")


class BacktestContext:
    """
    回测上下文
    提供策略访问 portfolio、broker、历史数据的统一接口
    """

    def __init__(self, symbol: str, portfolio: Portfolio, broker: Brokerage,
                 data: pd.DataFrame):
        self.symbol = symbol
        self.portfolio = portfolio
        self.broker = broker
        self.data = data
        self._history_cache = {}

    def get_price(self, symbol: str) -> float:
        return float(self.data["close"].iloc[-1])

    def get_history(self, symbol: str, bars: int) -> pd.DataFrame:
        """获取最近 bars 根 K 线"""
        key = f"{symbol}_{bars}"
        if key not in self._history_cache:
            # 找到当前日期在 data 中的位置，取前 bars 条
            self._history_cache[key] = self.data.tail(bars).copy()
        return self._history_cache[key]


class BacktestEngine:
    """
    事件驱动回测引擎
    借鉴 Lean 的 AlgorithmManager 事件循环
    """

    def __init__(self, symbol: str, start: str, end: str,
                 initial_cash: float = 1_000_000.0,
                 benchmark: str = "sh000300"):
        self.symbol = symbol
        self.start = start
        self.end = end
        self.initial_cash = initial_cash
        self.benchmark = benchmark
        self.data = None
        self.benchmark_data = None

    def load_data(self):
        """加载数据"""
        self.data = DataFeed.get_daily(self.symbol, self.start, self.end)
        try:
            self.benchmark_data = DataFeed.get_daily(self.benchmark, self.start, self.end)
        except Exception as e:
            print(f"[WARN] 基准数据获取失败: {e}, 回测将继续但无基准对比")
            self.benchmark_data = None

    def run(self, strategy) -> dict:
        """
        运行回测
        """
        if self.data is None or self.data.empty:
            self.load_data()

        portfolio = Portfolio(initial_cash=self.initial_cash)
        broker = Brokerage(enable_t1=True, enable_limit=True)
        context = BacktestContext(self.symbol, portfolio, broker, self.data)

        # 策略初始化
        strategy.initialize(context)

        # 事件循环：逐日推进
        for i, (date, row) in enumerate(self.data.iterrows()):
            # 每日开盘前：T+1 结算
            broker.portfolio = portfolio
            portfolio.settle_t1(date)

            # 构建 TimeSlice
            ohlcv = {
                "open": row["open"], "high": row["high"],
                "low": row["low"], "close": row["close"],
                "volume": row.get("volume", 0),
                "amount": row.get("amount", 0),
                "turnover_rate": row.get("turnover_rate", 0),
            }
            slice = TimeSlice(date, ohlcv)
            context._history_cache = {}  # 清空缓存
            context.data = self.data.iloc[:i + 1]

            # 更新价格
            portfolio.update_price(self.symbol, row["close"])

            # 触发策略
            strategy.on_data(context, slice)

            # 记录净值
            portfolio.record(date)

        # 绩效分析
        history_df = portfolio.get_history_df()
        bench_returns = self.benchmark_data["close"].pct_change().dropna() if self.benchmark_data is not None else None

        perf = PerformanceAnalyzer.analyze(history_df, bench_returns)
        trades_df = portfolio.get_trades_df()
        trade_stats = PerformanceAnalyzer.calc_trade_stats(trades_df)

        # 绘制收益曲线
        output_dir = Path.home() / "stock" / f"backtest_{self.symbol}"
        output_dir.mkdir(parents=True, exist_ok=True)
        chart_path = str(output_dir / f"equity_{strategy.name}_{self.start}_{self.end}.png")
        PerformanceAnalyzer.plot_equity_curve(history_df, bench_returns, chart_path)

        return {
            "symbol": self.symbol,
            "strategy": strategy.name,
            "start": self.start,
            "end": self.end,
            "initial_cash": self.initial_cash,
            "performance": perf,
            "trade_stats": trade_stats,
            "equity_curve": chart_path,
            "final_value": round(portfolio.total_value, 2) if hasattr(portfolio, '_last_price') else None,
        }


def run_single(strategy_name: str, symbol: str, start: str, end: str,
               initial_cash: float = 1_000_000.0) -> dict:
    """单策略回测"""
    StrategyClass = STRATEGY_REGISTRY.get(strategy_name)
    if not StrategyClass:
        raise ValueError(f"未知策略: {strategy_name}, 可用: {list(STRATEGY_REGISTRY.keys())}")

    strategy = StrategyClass()
    engine = BacktestEngine(symbol, start, end, initial_cash)
    return engine.run(strategy)


def run_compare(strategy_names: List[str], symbol: str, start: str, end: str,
                initial_cash: float = 1_000_000.0) -> dict:
    """多策略对比回测"""
    results = []
    for name in strategy_names:
        try:
            result = run_single(name, symbol, start, end, initial_cash)
            results.append(result)
            print(f"[OK] {name}: 总收益={result['performance']['total_return_pct']}% 夏普={result['performance']['sharpe_ratio']}")
        except Exception as e:
            print(f"[ERR] {name}: {e}")

    return {
        "symbol": symbol,
        "start": start,
        "end": end,
        "strategies": results,
    }


def main():
    parser = argparse.ArgumentParser(description="A股事件驱动回测引擎")
    parser.add_argument("--strategy", default="RSRS", help="策略名称 (RSRS/QRS/HT/Chip/Composite)")
    parser.add_argument("--compare", default="", help="多策略对比，逗号分隔，如 RSRS,QRS,HT")
    parser.add_argument("--symbol", default="sh000001", help="标的代码")
    parser.add_argument("--start", default="20220101", help="起始日期")
    parser.add_argument("--end", default="20260528", help="结束日期")
    parser.add_argument("--cash", type=float, default=1_000_000.0, help="初始资金")
    parser.add_argument("--output", default="", help="输出JSON路径")
    args = parser.parse_args()

    if args.compare:
        names = [n.strip() for n in args.compare.split(",")]
        result = run_compare(names, args.symbol, args.start, args.end, args.cash)
    else:
        result = run_single(args.strategy, args.symbol, args.start, args.end, args.cash)
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, default=str)
        print(f"[OK] 结果已保存: {args.output}")


if __name__ == "__main__":
    main()
