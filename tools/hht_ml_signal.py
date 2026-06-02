#!/usr/bin/env python3
"""
HHT 完整版择时信号计算工具（EMD + 机器学习分类）
来源: QuantsPlaybook (hugo2046) — 招商证券《技术择时系列研究：结合改进HHT模型和分类算法的交易策略》

核心流程:
    1. EMD 分解价格序列 → 提取 IMF3（中高频成分）
    2. Hilbert 变换 IMF3 → 提取瞬时相位
    3. 滚动训练：用过去 M 日相位作为 X，未来1日涨跌方向作为 Y，训练二分类器
    4. 预测当日相位 → 输出看多/看空信号

用法:
    python3 hht_ml_signal.py --symbol sh000001 --output ./hht_ml.json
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
from scipy.signal import hilbert
from PyEMD.EMD import EMD
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.naive_bayes import GaussianNB


def get_kline(symbol: str, start: str) -> pd.DataFrame:
    """获取指数/个股日线数据"""
    import akshare as ak
    end = datetime.now().strftime("%Y%m%d")
    adjust = "" if symbol.startswith("sh0") or symbol.startswith("sz0") else "qfq"
    df = ak.stock_zh_a_daily(symbol=symbol, start_date=start, end_date=end, adjust=adjust)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").set_index("date")
    return df


def calc_instantaneous_phase(signal: np.ndarray) -> np.ndarray:
    """计算瞬时相位"""
    analytic_signal = hilbert(signal)
    return np.angle(analytic_signal)


def get_hht_phase(close: pd.Series, hht_period: int = 60, imf_index: int = 2, max_imf: int = 9) -> pd.Series:
    """
    滚动计算 HHT 相位
    对每个窗口做 EMD 分解 → 取 IMF(imf_index) → Hilbert 变换 → 取最后一个相位值
    """
    emd = EMD()
    phases = []
    idx = []
    values = close.values
    for i in range(hht_period, len(values) + 1):
        window = values[i - hht_period:i]
        try:
            imfs = emd.emd(window, max_imf=max_imf)
            if len(imfs) <= imf_index:
                phases.append(np.nan)
            else:
                target_imf = imfs[imf_index]
                phase = calc_instantaneous_phase(target_imf)
                phases.append(phase[-1])
        except Exception:
            phases.append(np.nan)
        idx.append(close.index[i - 1])
    return pd.Series(phases, index=idx)


def train_and_predict(phase_series: pd.Series, close_series: pd.Series,
                      train_window: int = 252, retrain_freq: int = 5) -> pd.DataFrame:
    """
    滚动训练分类器并预测
    :param phase_series: HHT 相位序列
    :param close_series: 收盘价序列
    :param train_window: 训练窗口长度
    :param retrain_freq: 每隔多少天重新训练
    :return: DataFrame 包含预测信号
    """
    df = pd.DataFrame({"phase": phase_series, "close": close_series}).dropna()
    df["return_next"] = df["close"].shift(-1) / df["close"] - 1
    df["label"] = (df["return_next"] > 0).astype(int)
    df = df.dropna()

    signals = []
    models = {
        "LogisticRegression": LogisticRegression(max_iter=1000),
        "SVM": SVC(probability=True),
        "NaiveBayes": GaussianNB(),
    }

    for i in range(train_window, len(df)):
        if (i - train_window) % retrain_freq != 0 and i > train_window:
            continue
        train_df = df.iloc[i - train_window:i]
        test_x = df.iloc[[i]][["phase"]].values

        row_signals = {}
        for name, model in models.items():
            model.fit(train_df[["phase"]].values, train_df["label"].values)
            pred = model.predict(test_x)[0]
            prob = model.predict_proba(test_x)[0]
            row_signals[f"{name}_signal"] = int(pred)
            row_signals[f"{name}_prob_up"] = round(float(prob[1]), 4)
        row_signals["date"] = str(df.index[i])
        row_signals["phase"] = round(float(df.iloc[i]["phase"]), 4)
        row_signals["actual_return"] = round(float(df.iloc[i]["return_next"]), 4)
        signals.append(row_signals)

    return pd.DataFrame(signals)


def run(symbol: str, start: str = "20200101", hht_period: int = 60,
        train_window: int = 252, retrain_freq: int = 5) -> dict:
    """完整运行 HHT+ML 信号计算"""
    df = get_kline(symbol, start)
    print(f"[HHT] 计算相位序列 ({symbol}, 数据量={len(df)})...")
    phase = get_hht_phase(df["close"], hht_period=hht_period, imf_index=2, max_imf=9)

    print(f"[HHT] 训练分类器 (窗口={train_window}, 重训练频率={retrain_freq})...")
    pred_df = train_and_predict(phase, df["close"], train_window=train_window, retrain_freq=retrain_freq)

    if pred_df.empty:
        return {"symbol": symbol, "error": "训练数据不足"}

    latest = pred_df.iloc[-1]
    # 三分类器投票
    votes = [latest["LogisticRegression_signal"], latest["SVM_signal"], latest["NaiveBayes_signal"]]
    bullish_votes = sum(votes)
    if bullish_votes >= 2:
        consensus = "看多"
    elif bullish_votes <= 1:
        consensus = "看空"
    else:
        consensus = "分歧"

    return {
        "symbol": symbol,
        "data_points": len(df),
        "params": {"hht_period": hht_period, "train_window": train_window, "retrain_freq": retrain_freq},
        "latest": {
            "date": latest["date"],
            "close": round(float(df["close"].iloc[-1]), 4),
            "phase": latest["phase"],
            "LogisticRegression": "看多" if latest["LogisticRegression_signal"] == 1 else "看空",
            "SVM": "看多" if latest["SVM_signal"] == 1 else "看空",
            "NaiveBayes": "看多" if latest["NaiveBayes_signal"] == 1 else "看空",
            "consensus": consensus,
            "bullish_votes": int(bullish_votes),
        },
        "history": pred_df.tail(30).to_dict(orient="records"),
    }


def main():
    parser = argparse.ArgumentParser(description="HHT+ML 择时信号计算")
    parser.add_argument("--symbol", default="sh000001", help="标的代码")
    parser.add_argument("--start", default="20200101", help="起始日期")
    parser.add_argument("--output", default="", help="输出JSON路径")
    parser.add_argument("--period", type=int, default=60, help="HHT滚动窗口")
    parser.add_argument("--train", type=int, default=252, help="ML训练窗口")
    parser.add_argument("--freq", type=int, default=5, help="重训练频率(天)")
    args = parser.parse_args()

    result = run(args.symbol, args.start, args.period, args.train, args.freq)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, default=str)
        print(f"[OK] 结果已保存: {args.output}")


if __name__ == "__main__":
    main()
