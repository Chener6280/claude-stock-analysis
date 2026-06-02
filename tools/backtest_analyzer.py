#!/usr/bin/env python3
"""
回测绩效分析器 (Analyzer)
借鉴 Lean 的 BacktestingResultHandler 设计
输出：收益率曲线、夏普比率、最大回撤、胜率等
"""
import os
os.environ["MPLBACKEND"] = "Agg"
os.environ["DISPLAY"] = ""

import json
import numpy as np
import pandas as pd
from typing import Dict, List
from datetime import datetime


class PerformanceAnalyzer:
    """绩效分析器"""

    @staticmethod
    def analyze(portfolio_history: pd.DataFrame, benchmark_returns: pd.Series = None) -> Dict:
        """
        分析回测绩效
        """
        if portfolio_history.empty:
            return {"error": "无回测数据"}

        total_value = portfolio_history["total_value"]
        initial = total_value.iloc[0]
        final = total_value.iloc[-1]
        returns = total_value.pct_change().dropna()

        # 基础指标
        total_return = final / initial - 1
        days = len(total_value)
        annual_return = (1 + total_return) ** (252 / days) - 1 if days > 0 else 0

        # 风险指标
        volatility = returns.std() * np.sqrt(252) if len(returns) > 1 else 0
        sharpe = annual_return / volatility if volatility > 0 else 0

        # 最大回撤
        cummax = total_value.cummax()
        drawdown = (total_value - cummax) / cummax
        max_drawdown = drawdown.min()
        max_dd_end = drawdown.idxmin()
        max_dd_start = total_value.loc[:max_dd_end].idxmax()
        dd_duration = (max_dd_end - max_dd_start).days

        # 胜率/交易统计
        # 从 portfolio.trades 获取（在 runner 中传入）

        # 对比基准
        alpha = 0
        beta = 0
        info_ratio = 0
        if benchmark_returns is not None and len(benchmark_returns) > 1:
            aligned = pd.concat([returns, benchmark_returns.reindex(returns.index)], axis=1).dropna()
            if len(aligned) > 1:
                cov = aligned.cov().iloc[0, 1]
                bench_var = aligned.iloc[:, 1].var()
                beta = cov / bench_var if bench_var > 0 else 0
                alpha = (aligned.iloc[:, 0].mean() - beta * aligned.iloc[:, 1].mean()) * 252
                tracking_error = (aligned.iloc[:, 0] - aligned.iloc[:, 1]).std() * np.sqrt(252)
                info_ratio = alpha / tracking_error if tracking_error > 0 else 0

        return {
            "total_return_pct": round(total_return * 100, 4),
            "annual_return_pct": round(annual_return * 100, 4),
            "volatility_annual_pct": round(volatility * 100, 4),
            "sharpe_ratio": round(sharpe, 4),
            "max_drawdown_pct": round(max_drawdown * 100, 4),
            "max_drawdown_start": str(max_dd_start.date()) if hasattr(max_dd_start, 'date') else str(max_dd_start),
            "max_drawdown_end": str(max_dd_end.date()) if hasattr(max_dd_end, 'date') else str(max_dd_end),
            "max_drawdown_duration_days": int(dd_duration),
            "alpha": round(alpha * 100, 4),
            "beta": round(beta, 4),
            "info_ratio": round(info_ratio, 4),
            "trading_days": days,
        }

    @staticmethod
    def calc_trade_stats(trades_df: pd.DataFrame) -> Dict:
        """
        计算交易统计
        """
        if trades_df.empty:
            return {"total_trades": 0}

        buys = trades_df[trades_df["action"] == "BUY"]
        sells = trades_df[trades_df["action"] == "SELL"]

        # 匹配买卖对，计算单笔盈亏
        profits = []
        buy_queue = []
        for _, row in trades_df.sort_values("date").iterrows():
            if row["action"] == "BUY":
                buy_queue.append((row["quantity"], row["price"]))
            elif row["action"] == "SELL" and buy_queue:
                qty = row["quantity"]
                sell_price = row["price"]
                while qty > 0 and buy_queue:
                    b_qty, b_price = buy_queue.pop(0)
                    trade_qty = min(qty, b_qty)
                    profit = trade_qty * (sell_price - b_price)
                    profits.append(profit)
                    qty -= trade_qty
                    if b_qty > trade_qty:
                        buy_queue.insert(0, (b_qty - trade_qty, b_price))

        win_count = sum(1 for p in profits if p > 0)
        loss_count = sum(1 for p in profits if p <= 0)
        total_trades = len(profits)
        win_rate = win_count / total_trades if total_trades > 0 else 0
        avg_profit = np.mean(profits) if profits else 0
        avg_win = np.mean([p for p in profits if p > 0]) if win_count > 0 else 0
        avg_loss = np.mean([p for p in profits if p <= 0]) if loss_count > 0 else 0
        profit_loss_ratio = abs(avg_win / avg_loss) if avg_loss != 0 else float('inf')

        return {
            "total_trades": total_trades,
            "win_count": win_count,
            "loss_count": loss_count,
            "win_rate_pct": round(win_rate * 100, 2),
            "avg_profit": round(avg_profit, 2),
            "avg_win": round(avg_win, 2),
            "avg_loss": round(avg_loss, 2),
            "profit_loss_ratio": round(profit_loss_ratio, 4),
        }

    @staticmethod
    def plot_equity_curve(portfolio_history: pd.DataFrame, benchmark_series: pd.Series = None,
                          output_path: str = "equity_curve.png"):
        """
        绘制收益率曲线并保存
        """
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(12, 6))
        dates = portfolio_history.index
        returns = portfolio_history["return_pct"]

        ax.plot(dates, returns, label="Strategy", linewidth=1.5)

        if benchmark_series is not None:
            bench_aligned = benchmark_series.reindex(portfolio_history.index).fillna(0)
            bench_cum = (1 + bench_aligned).cumprod()
            bench_cum_pct = (bench_cum - 1) * 100
            ax.plot(dates, bench_cum_pct, label="Benchmark (HS300)", linewidth=1.5, linestyle="--")

        ax.axhline(y=0, color="gray", linestyle="-", linewidth=0.5)
        ax.set_title("Backtest Equity Curve")
        ax.set_xlabel("Date")
        ax.set_ylabel("Cumulative Return (%)")
        ax.legend()
        ax.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(output_path, dpi=150)
        plt.close()
        return output_path
