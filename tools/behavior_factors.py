#!/usr/bin/env python3
"""
行为金融因子计算工具 (QuantsPlaybook 集成)
包含:
  1. 球队硬币因子 (SportBettingsFactor) — 方正证券
  2. 凸显性因子 STR (Salience Theory) — 招商/方正/广发

用法:
    python3 behavior_factors.py --symbol sz000001 --output ./behavior.json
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


def get_kline(symbol: str, start: str = "20230101") -> pd.DataFrame:
    """获取个股/指数日线数据 (akshare sina源)"""
    import akshare as ak
    end = datetime.now().strftime("%Y%m%d")
    adjust = "" if symbol.startswith("sh0") or symbol.startswith("sz0") else "qfq"
    df = ak.stock_zh_a_daily(symbol=symbol, start_date=start, end_date=end, adjust=adjust)
    df = df.rename(columns={"turnover": "turnover_rate"})
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").set_index("date")
    return df


# ======================== 1. 球队硬币因子 ========================

def calc_coin_team_factor(df: pd.DataFrame, window: int = 20) -> dict:
    """
    球队硬币因子简化版 (个股适用)
    核心思想: 低波动率 + 正收益动量 = "硬币型"(延续); 高波动率 + 负收益 = "球队型"(反转)
    来源: 方正证券《个股动量效应的识别及球队硬币因子构建》

    需要列: close
    """
    ret = df["close"].pct_change(fill_method=None)
    avg_ret = ret.rolling(window).mean()
    std_df = ret.rolling(window).std()

    # 截面均值的替代: 使用个股自身历史波动率中位数作为"平静水平"
    median_vol = std_df.median()
    cross_avg = pd.Series(median_vol, index=std_df.index)

    # 硬币标记: 波动率 < 历史中位数 → 硬币型(低波动), sign=+1
    coins = std_df.lt(cross_avg, axis=0).apply(lambda x: np.where(x, 1, -1))
    factor_df = avg_ret * coins

    latest_factor = factor_df.iloc[-1]
    latest_std = std_df.iloc[-1]
    latest_ret = avg_ret.iloc[-1]

    coin_type = "硬币型" if latest_factor > 0 else "球队型"
    signal = "动量延续" if latest_factor > 0 else "反转"

    return {
        "window": window,
        "coin_team_score": round(float(latest_factor), 6),
        "volatility_20d": round(float(latest_std), 6),
        "return_20d": round(float(latest_ret), 6),
        "median_vol": round(float(median_vol), 6),
        "type": coin_type,
        "signal": signal,
    }


# ======================== 2. 凸显性因子 STR ========================

def calc_str_factor(df: pd.DataFrame, market_df: pd.DataFrame = None,
                    window: int = 20, delta: float = 0.7, theta: float = 0.1) -> dict:
    """
    凸显性因子 STR 简化版 (个股适用)
    核心思想: 用"惊恐度"加权收益率, 高惊恐度股票被过度关注 → 未来回落
    来源: 招商证券《"青出于蓝"系列研究之四：行为金融新视角，"凸显性收益"因子STR》
           方正证券《显著效应、极端收益扭曲决策权重和"草木皆兵"因子》
           广发证券《多因子Alpha系列报告之（二十七）——基于筹码分布的选股策略》

    需要列: close, turnover_rate (小数)
    market_df: 市场指数日线数据(含close), 如None则用个股自身收益率均值代替市场收益
    """
    ret = df["close"].pct_change(fill_method=None)

    if market_df is not None:
        market_ret = market_df["close"].pct_change(fill_method=None)
        market_ret = market_ret.reindex(ret.index).fillna(0)
    else:
        # 无市场数据时, 用个股自身收益率的0代替市场均值(简化)
        market_ret = pd.Series(0, index=ret.index)

    # Step1: 计算惊恐度 sigma = |r_i - r_m| / (|r_i| + |r_m| + theta)
    sigma = ret.sub(market_ret).abs().div(
        ret.abs().add(market_ret.abs()).add(theta)
    )

    # Step2: 对过去window日的sigma排序, 计算权重 omega = delta^k / sum(delta^k)
    # 简化版: 直接用 sigma 作为权重(排序权重与sigma单调相关)
    # 完整版需要截面排序, 这里做个股时间序列版
    weighted_ret = sigma * ret

    # Step3: STR = 加权决策分的均值和标准差
    str_mean = weighted_ret.rolling(window).mean()
    str_std = weighted_ret.rolling(window).std()

    latest_str_mean = str_mean.iloc[-1]
    latest_str_std = str_std.iloc[-1]
    latest_sigma = sigma.iloc[-1]

    # 解释: STR 均值高 → 近期极端收益多且被过度加权 → 投资者过度关注 → 未来可能回落(看空)
    signal = "看空" if latest_str_mean > 0 else "看多"

    return {
        "window": window,
        "delta": delta,
        "str_mean": round(float(latest_str_mean), 6),
        "str_std": round(float(latest_str_std), 6),
        "latest_sigma": round(float(latest_sigma), 6),
        "signal": signal,
    }


# ======================== 3. 广发 STV 因子 (量+价) ========================

def calc_stv_factor(df: pd.DataFrame, threshold: float = 0.1, window: int = 20) -> dict:
    """
    凸显因子 STV — 广发证券版本 (加入换手率维度)
    核心思想: A股涨跌停制度下, 接近阈值的收益率最凸显; 未达阈值时按换手率排序
    来源: 广发证券《多因子Alpha系列报告之（二十七）——基于筹码分布的选股策略》

    需要列: close, turnover_rate (小数)
    """
    ret = df["close"].pct_change(fill_method=None)
    turnover = df["turnover_rate"]

    # 凸显性函数: |r| >= threshold → |r|*1000; 否则 → turnover
    salience = pd.Series(np.where(
        ret.abs() >= threshold,
        ret.abs() * 1000,
        turnover
    ), index=ret.index)

    # 加权收益率
    weighted_ret = salience * ret
    stv_mean = weighted_ret.rolling(window).mean()
    stv_std = weighted_ret.rolling(window).std()

    latest_stv = stv_mean.iloc[-1]
    signal = "看空" if latest_stv > 0 else "看多"

    return {
        "window": window,
        "threshold": threshold,
        "stv_mean": round(float(latest_stv), 6),
        "stv_std": round(float(stv_std.iloc[-1]), 6),
        "signal": signal,
    }


# ======================== 对外接口 ========================

def run(symbol: str, start: str = "20230101", market_symbol: str = "sh000001") -> dict:
    """完整运行行为金融因子计算"""
    df = get_kline(symbol, start)
    market_df = get_kline(market_symbol, start)

    coin = calc_coin_team_factor(df, window=20)
    str_factor = calc_str_factor(df, market_df=market_df, window=20, delta=0.7)
    stv = calc_stv_factor(df, threshold=0.1, window=20)

    return {
        "symbol": symbol,
        "market": market_symbol,
        "data_points": len(df),
        "latest_date": str(df.index[-1]),
        "close": round(float(df["close"].iloc[-1]), 4),
        "coin_team": coin,
        "str": str_factor,
        "stv": stv,
    }


def main():
    parser = argparse.ArgumentParser(description="行为金融因子计算")
    parser.add_argument("--symbol", default="sz000001", help="个股代码")
    parser.add_argument("--market", default="sh000001", help="市场指数代码")
    parser.add_argument("--start", default="20230101", help="起始日期")
    parser.add_argument("--output", default="", help="输出JSON路径")
    args = parser.parse_args()

    result = run(args.symbol, args.start, args.market)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, default=str)
        print(f"[OK] 结果已保存: {args.output}")


if __name__ == "__main__":
    main()
