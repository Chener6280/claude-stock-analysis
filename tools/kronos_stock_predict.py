#!/usr/bin/env python3
"""
Kronos 股票技术分析脚本
用于 /stock-analysis 技能中的 "基于Kronos的技术分析和预测" 章节

功能：
1. 从 mootdx 获取股票K线数据
2. 转换为 Kronos 模型输入格式（OHLCV + amount + timestamps）
3. 使用 Kronos 模型进行多步价格预测
4. 输出预测结果和可视化图表（保存为PNG，无弹窗）

依赖：
- Kronos 项目路径：~/proj/Kronos（请根据实际路径修改）
- Python >= 3.9
- torch, pandas, numpy, matplotlib

用法：
    MPLBACKEND=Agg DISPLAY="" python3 ~/.claude/stock-tools/kronos_stock_predict.py --code 002463 --market sz --lookback 400 --pred-len 120 --model NeoQuasar/Kronos-base --output ~/stock/沪电股份/kronos_prediction.png
"""

import os
os.environ["MPLBACKEND"] = "Agg"
os.environ["DISPLAY"] = ""

import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "proj" / "Kronos"))  # 请根据实际 Kronos 项目路径修改

import argparse
import json
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from model import Kronos, KronosTokenizer, KronosPredictor


def fetch_klines_mootdx(code: str, market: str = "sz", offset: int = 600):
    """从 mootdx 获取K线数据"""
    from mootdx.quotes import Quotes
    client = Quotes.factory(market="std")
    # market: 0=深圳, 1=上海
    mkt = 1 if market == "sh" else 0
    klines = client.bars(symbol=code, category=4, offset=offset)
    df = klines.copy()
    # mootdx 返回的数据中 datetime 既是索引名又是列名，先彻底 reset_index
    df = df.reset_index(drop=True)
    df["datetime"] = pd.to_datetime(df["datetime"])
    df = df.sort_values("datetime").reset_index(drop=True)
    # mootdx 已经有 volume 列，不需要重命名 vol
    df = df.rename(columns={
        "datetime": "timestamps",
    })
    # amount 单位转换：mootdx amount 是元，保持原样即可
    # volume 是手数，转换为股数（Kronos 示例用原始值，我们保持一致）
    return df


def run_kronos_prediction(
    code: str,
    market: str = "sz",
    model_name: str = "NeoQuasar/Kronos-mini",
    tokenizer_name: str = "NeoQuasar/Kronos-Tokenizer-base",
    lookback: int = 400,
    pred_len: int = 120,
    temperature: float = 1.0,
    top_p: float = 0.9,
    sample_count: int = 1,
    output_path: str = None,
    stock_name: str = "",
):
    """执行 Kronos 预测并输出结果"""
    print(f"[Kronos] 正在获取 {stock_name or code} 的K线数据...")
    df = fetch_klines_mootdx(code, market, offset=lookback + pred_len + 50)
    if len(df) < lookback + pred_len:
        raise ValueError(f"数据不足: 需要 {lookback + pred_len} 条，实际只有 {len(df)} 条")

    # 截取最新 lookback + pred_len 条
    df = df.tail(lookback + pred_len).reset_index(drop=True)

    print(f"[Kronos] 加载模型: {model_name}")
    tokenizer = KronosTokenizer.from_pretrained(tokenizer_name)
    model = Kronos.from_pretrained(model_name)
    predictor = KronosPredictor(model, tokenizer, max_context=512)

    x_df = df.loc[:lookback - 1, ["open", "high", "low", "close", "volume", "amount"]]
    x_timestamp = df.loc[:lookback - 1, "timestamps"]
    y_timestamp = df.loc[lookback:lookback + pred_len - 1, "timestamps"]

    print(f"[Kronos] 运行预测 (lookback={lookback}, pred_len={pred_len})...")
    pred_df = predictor.predict(
        df=x_df,
        x_timestamp=x_timestamp,
        y_timestamp=y_timestamp,
        pred_len=pred_len,
        T=temperature,
        top_p=top_p,
        sample_count=sample_count,
        verbose=False,
    )

    # 计算预测精度指标
    actual = df.loc[lookback:lookback + pred_len - 1, "close"].reset_index(drop=True)
    pred_close = pred_df["close"].reset_index(drop=True)

    mae = np.mean(np.abs(actual - pred_close))
    rmse = np.sqrt(np.mean((actual - pred_close) ** 2))
    mape = np.mean(np.abs((actual - pred_close) / actual)) * 100

    # 方向准确率
    actual_direction = np.sign(actual.diff().dropna().values)
    pred_direction = np.sign(pred_close.diff().dropna().values)
    direction_acc = np.mean(actual_direction == pred_direction) * 100

    result = {
        "code": code,
        "stock_name": stock_name,
        "model": model_name,
        "lookback": lookback,
        "pred_len": pred_len,
        "mae": float(mae),
        "rmse": float(rmse),
        "mape": float(mape),
        "direction_accuracy": float(direction_acc),
        "last_actual_close": float(df.loc[lookback - 1, "close"]),
        "last_pred_close": float(pred_close.iloc[-1]),
        "actual_next_close": float(actual.iloc[-1]),
    }

    print(f"[Kronos] 预测完成:")
    print(f"  MAE: {mae:.4f}")
    print(f"  RMSE: {rmse:.4f}")
    print(f"  MAPE: {mape:.2f}%")
    print(f"  方向准确率: {direction_acc:.1f}%")

    # 绘图
    if output_path:
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True)

        # 收盘价预测
        full_close = df["close"]
        pred_index = range(lookback, lookback + pred_len)
        ax1.plot(range(len(full_close)), full_close.values, label="Actual", color="blue", linewidth=1.2)
        ax1.plot(pred_index, pred_close.values, label="Kronos Prediction", color="red", linewidth=1.5, linestyle="--")
        ax1.axvline(x=lookback - 1, color="gray", linestyle=":", alpha=0.7)
        ax1.set_ylabel("Close Price", fontsize=12)
        ax1.set_title(f"{stock_name or code} - Kronos Prediction ({model_name.split('/')[-1]})", fontsize=14)
        ax1.legend(loc="lower left", fontsize=10)
        ax1.grid(True, alpha=0.3)

        # 成交量
        full_vol = df["volume"]
        pred_vol = pred_df["volume"].reset_index(drop=True)
        ax2.plot(range(len(full_vol)), full_vol.values, label="Actual", color="blue", linewidth=1.2)
        ax2.plot(pred_index, pred_vol.values, label="Kronos Prediction", color="red", linewidth=1.5, linestyle="--")
        ax2.axvline(x=lookback - 1, color="gray", linestyle=":", alpha=0.7)
        ax2.set_ylabel("Volume", fontsize=12)
        ax2.set_xlabel("Time Step", fontsize=12)
        ax2.legend(loc="upper left", fontsize=10)
        ax2.grid(True, alpha=0.3)

        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"[Kronos] 图表已保存: {output_path}")

    return result, pred_df, df


def main():
    parser = argparse.ArgumentParser(description="Kronos Stock Prediction")
    parser.add_argument("--code", required=True, help="股票代码，如 002463")
    parser.add_argument("--market", default="sz", help="市场: sz 或 sh")
    parser.add_argument("--name", default="", help="股票名称")
    parser.add_argument("--model", default="NeoQuasar/Kronos-base", help="Kronos 模型名称")
    parser.add_argument("--tokenizer", default="NeoQuasar/Kronos-Tokenizer-base", help="Tokenizer 名称")
    parser.add_argument("--lookback", type=int, default=400, help="回看历史长度")
    parser.add_argument("--pred-len", type=int, default=120, help="预测未来长度")
    parser.add_argument("--output", default=None, help="输出图表路径")
    parser.add_argument("--json", default=None, help="输出JSON结果路径")
    args = parser.parse_args()

    result, pred_df, df = run_kronos_prediction(
        code=args.code,
        market=args.market,
        model_name=args.model,
        tokenizer_name=args.tokenizer,
        lookback=args.lookback,
        pred_len=args.pred_len,
        output_path=args.output,
        stock_name=args.name,
    )

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"[Kronos] JSON结果已保存: {args.json}")

    return result


if __name__ == "__main__":
    main()
