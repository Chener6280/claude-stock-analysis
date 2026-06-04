#!/usr/bin/env python3
"""
增强版结构化数据采集模板
新增: RSRS择时信号 + 筹码分布因子 (QuantsPlaybook集成)
用法: 复制到目标股票目录, 修改 CODE 和 OUTPUT_DIR 后运行
"""
import os
os.environ["MPLBACKEND"] = "Agg"
os.environ["DISPLAY"] = ""

import sys
import json
import urllib.request
import requests
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
import time

# ========== 配置 ==========
CODE = "000001"  # 修改为目标股票代码
OUTPUT_DIR = Path.home() / "stock" / "平安银行"  # 修改为目标目录
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def save_json(name, data):
    with open(OUTPUT_DIR / f"{name}.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    print(f"[OK] {name}.json saved")


# ============================================================
# 1. 腾讯财经实时行情
# ============================================================
def tencent_quote(codes):
    prefixed = []
    for c in codes:
        if c.startswith(("6", "9")):
            prefixed.append(f"sh{c}")
        elif c.startswith("8"):
            prefixed.append(f"bj{c}")
        else:
            prefixed.append(f"sz{c}")
    url = "https://qt.gtimg.cn/q=" + ",".join(prefixed)
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "Mozilla/5.0")
    resp = urllib.request.urlopen(req, timeout=10)
    data = resp.read().decode("gbk")
    result = {}
    for line in data.strip().split(";"):
        if not line.strip() or "=" not in line or '"' not in line:
            continue
        key = line.split("=")[0].split("_")[-1]
        vals = line.split('"')[1].split("~")
        if len(vals) < 53:
            continue
        code = key[2:]
        result[code] = {
            "name": vals[1],
            "price": float(vals[3]) if vals[3] else 0,
            "last_close": float(vals[4]) if vals[4] else 0,
            "open": float(vals[5]) if vals[5] else 0,
            "change_amt": float(vals[31]) if vals[31] else 0,
            "change_pct": float(vals[32]) if vals[32] else 0,
            "high": float(vals[33]) if vals[33] else 0,
            "low": float(vals[34]) if vals[34] else 0,
            "amount_wan": float(vals[37]) if vals[37] else 0,
            "turnover_pct": float(vals[38]) if vals[38] else 0,
            "pe_ttm": float(vals[39]) if vals[39] else 0,
            "amplitude_pct": float(vals[43]) if vals[43] else 0,
            "mcap_yi": float(vals[44]) if vals[44] else 0,
            "float_mcap_yi": float(vals[45]) if vals[45] else 0,
            "pb": float(vals[46]) if vals[46] else 0,
            "limit_up": float(vals[47]) if vals[47] else 0,
            "limit_down": float(vals[48]) if vals[48] else 0,
            "vol_ratio": float(vals[49]) if vals[49] else 0,
            "pe_static": float(vals[52]) if vals[52] else 0,
        }
    return result


print("=" * 60)
print("1. 腾讯财经实时行情")
try:
    tencent_data = tencent_quote([CODE])
    save_json("tencent_quote", tencent_data)
except Exception as e:
    print(f"[ERR] 腾讯行情: {e}")

# ============================================================
# 2. mootdx: K线 + 财务 + F10
# ============================================================
print("=" * 60)
print("2. mootdx K线 + 财务 + F10")
try:
    from mootdx.quotes import Quotes
    client = Quotes.factory(market='std')

    klines = client.bars(symbol=CODE, category=4, offset=120)
    klines_list = []
    for _, row in klines.iterrows():
        klines_list.append({
            "datetime": str(row.get("datetime", "")),
            "open": float(row.get("open", 0)),
            "close": float(row.get("close", 0)),
            "high": float(row.get("high", 0)),
            "low": float(row.get("low", 0)),
            "vol": float(row.get("vol", 0)),
            "amount": float(row.get("amount", 0)),
        })
    save_json("mootdx_klines", {"count": len(klines_list), "data": klines_list})

    fin = client.finance(symbol=CODE)
    fin_dict = {}
    for col in fin.columns:
        val = fin.iloc[0].get(col)
        try:
            fin_dict[col] = float(val) if val is not None else None
        except (ValueError, TypeError):
            fin_dict[col] = str(val) if val is not None else None
    save_json("mootdx_finance", fin_dict)

    f10_categories = ["最新提示", "公司概况", "财务分析", "股东研究", "股本结构",
                      "资本运作", "业内点评", "行业分析", "公司大事"]
    f10_data = {}
    for cat in f10_categories:
        text = client.F10(symbol=CODE, name=cat)
        f10_data[cat] = text[:5000] if text else ""
    save_json("mootdx_f10", f10_data)

except Exception as e:
    print(f"[ERR] mootdx: {e}")
    import traceback
    traceback.print_exc()

# ============================================================
# 3. 东财研报 API
# ============================================================
print("=" * 60)
print("3. 东财研报 API")
try:
    REPORT_API = "https://reportapi.eastmoney.com/report/list"
    UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    session = requests.Session()
    session.headers.update({"User-Agent": UA, "Referer": "https://data.eastmoney.com/"})
    all_records = []
    for page in range(1, 6):
        params = {
            "industryCode": "*", "pageSize": "100", "industry": "*",
            "rating": "*", "ratingChange": "*",
            "beginTime": "2024-01-01", "endTime": "2030-01-01",
            "pageNo": str(page), "fields": "", "qType": "0",
            "orgCode": "", "code": CODE, "rcode": "",
            "p": str(page), "pageNum": str(page), "pageNumber": str(page),
        }
        r = session.get(REPORT_API, params=params, timeout=30)
        d = r.json()
        rows = d.get("data") or []
        if not rows:
            break
        all_records.extend(rows)
        if page >= (d.get("TotalPage", 1) or 1):
            break
        time.sleep(0.3)

    reports_clean = []
    for r in all_records:
        reports_clean.append({
            "title": r.get("title", ""),
            "publishDate": r.get("publishDate", "")[:10] if r.get("publishDate") else "",
            "orgSName": r.get("orgSName", ""),
            "emRatingName": r.get("emRatingName", ""),
            "predictThisYearEps": r.get("predictThisYearEps"),
            "predictNextYearEps": r.get("predictNextYearEps"),
            "predictNextTwoYearEps": r.get("predictNextTwoYearEps"),
            "indvInduName": r.get("indvInduName", ""),
        })
    save_json("eastmoney_reports", {"total": len(reports_clean), "reports": reports_clean})
except Exception as e:
    print(f"[ERR] 东财研报: {e}")

# ============================================================
# 4. akshare: 一致预期 + 新闻 + 公告 + 龙虎榜 + 解禁 + 行业
# ============================================================
print("=" * 60)
print("4. akshare 数据")

try:
    import akshare as ak
except ImportError:
    print("[ERR] akshare not installed")
    ak = None

if ak:
    try:
        df = ak.stock_profit_forecast_ths(symbol=CODE, indicator="预测年报每股收益")
        save_json("akshare_eps_forecast", df.to_dict(orient="records"))
    except Exception as e:
        print(f"[ERR] 一致预期: {e}")

    try:
        df = ak.stock_news_em(symbol=CODE)
        news_list = []
        for _, row in df.head(30).iterrows():
            news_list.append({
                "title": row.get("新闻标题", ""),
                "content": str(row.get("新闻内容", ""))[:300],
                "time": str(row.get("发布时间", "")),
                "source": row.get("文章来源", ""),
            })
        save_json("akshare_news", {"total": len(news_list), "news": news_list})
    except Exception as e:
        print(f"[ERR] 个股新闻: {e}")

    try:
        df = ak.stock_zh_a_disclosure_report_cninfo(symbol=CODE, market="深市")
        disclosure_list = []
        for _, row in df.head(20).iterrows():
            disclosure_list.append({
                "title": row.get("公告标题", ""),
                "type": row.get("公告类型", ""),
                "date": str(row.get("公告日期", "")),
            })
        save_json("akshare_disclosure", {"total": len(disclosure_list), "data": disclosure_list})
    except Exception as e:
        print(f"[ERR] 公告: {e}")

    try:
        start = (datetime.now() - timedelta(days=30)).strftime("%Y%m%d")
        end = datetime.now().strftime("%Y%m%d")
        df_lhb = ak.stock_lhb_detail_em(start_date=start, end_date=end)
        lhb_records = []
        if not df_lhb.empty:
            df_stock = df_lhb[df_lhb["代码"] == CODE]
            for _, row in df_stock.iterrows():
                lhb_records.append({
                    "date": str(row.get("日期", "")),
                    "reason": row.get("解读", ""),
                    "net_buy": float(row.get("龙虎榜净买额", 0) or 0),
                    "turnover": float(row.get("换手率", 0) or 0),
                })
        save_json("akshare_lhb", {"total": len(lhb_records), "records": lhb_records})
    except Exception as e:
        print(f"[ERR] 龙虎榜: {e}")

    try:
        df_lock = ak.stock_restricted_release_queue_em(symbol=CODE)
        lock_history = []
        if not df_lock.empty:
            for _, row in df_lock.head(15).iterrows():
                lock_history.append({
                    "date": str(row.get("解禁时间", "")),
                    "type": row.get("限售股类型", ""),
                    "shares": str(row.get("解禁数量", "")),
                    "ratio": str(row.get("实际解禁市值占总市值比例", "")),
                })
        save_json("akshare_lockup_history", lock_history)
    except Exception as e:
        print(f"[ERR] 解禁历史: {e}")

    try:
        today_str = datetime.now().strftime("%Y%m%d")
        df_lock_up = ak.stock_restricted_release_detail_em(date=today_str)
        lock_upcoming = []
        if not df_lock_up.empty:
            df_stock = df_lock_up[df_lock_up["股票代码"] == CODE]
            for _, row in df_stock.iterrows():
                lock_upcoming.append({
                    "date": str(row.get("解禁日期", "")),
                    "type": row.get("限售股类型", ""),
                    "shares": str(row.get("解禁数量", "")),
                    "float_ratio": str(row.get("占流通股比例", "")),
                })
        save_json("akshare_lockup_upcoming", lock_upcoming)
    except Exception as e:
        print(f"[ERR] 未来解禁: {e}")

    try:
        df_basic = ak.stock_individual_info_em(symbol=CODE)
        basic_dict = {}
        for _, row in df_basic.iterrows():
            basic_dict[row.get("item", "")] = str(row.get("value", ""))
        save_json("akshare_individual_info", basic_dict)
    except Exception as e:
        print(f"[ERR] 个股基本面: {e}")

    try:
        df_ind = ak.stock_board_industry_summary_ths()
        industry_rows = []
        for _, row in df_ind.iterrows():
            industry_rows.append({
                "name": row.get("板块", ""),
                "change_pct": str(row.get("涨跌幅", "")),
                "turnover_yi": str(row.get("总成交额", "")),
                "up_count": str(row.get("上涨家数", "")),
                "down_count": str(row.get("下跌家数", "")),
                "leader": row.get("领涨股", ""),
            })
        save_json("akshare_industry", {"total": len(industry_rows), "data": industry_rows})
    except Exception as e:
        print(f"[ERR] 行业对比: {e}")

# ============================================================
# 5. 百度股市通: 概念板块 + 资金流向
# ============================================================
print("=" * 60)
print("5. 百度股市通")

_BAIDU_PAE_HEADERS = {
    "Host": "finance.pae.baidu.com",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/117.0.0.0",
    "Accept": "application/vnd.finance-web.v1+json",
    "Origin": "https://gushitong.baidu.com",
    "Referer": "https://gushitong.baidu.com/",
}

try:
    url = f"https://finance.pae.baidu.com/api/getrelatedblock?code={CODE}&market=ab&typeCode=all&finClientType=pc"
    r = requests.get(url, headers=_BAIDU_PAE_HEADERS, timeout=10)
    d = r.json()
    if str(d.get("ResultCode", -1)) == "0":
        result = {"industry": [], "concept": [], "region": []}
        for block in d.get("Result", []):
            block_type = block.get("type", "")
            for item in block.get("list", []):
                entry = {"name": item.get("name", ""), "change_pct": item.get("increase", ""), "desc": item.get("desc", "")}
                if "行业" in block_type:
                    result["industry"].append(entry)
                elif "概念" in block_type:
                    result["concept"].append(entry)
                elif "地域" in block_type:
                    result["region"].append(entry)
        save_json("baidu_concept", result)
except Exception as e:
    print(f"[ERR] 百度概念: {e}")

try:
    url = f"https://finance.pae.baidu.com/vapi/v1/fundsortlist?code={CODE}&market=ab&pn=0&rn=20&finClientType=pc"
    r = requests.get(url, headers=_BAIDU_PAE_HEADERS, timeout=10)
    d = r.json()
    if str(d.get("ResultCode", -1)) == "0":
        rows = []
        for item in d.get("Result", {}).get("list", []):
            rows.append({
                "date": item.get("showtime", ""),
                "close": item.get("closepx", ""),
                "change_pct": item.get("ratio", ""),
                "superNetIn": item.get("superNetIn", ""),
                "largeNetIn": item.get("largeNetIn", ""),
                "mediumNetIn": item.get("mediumNetIn", ""),
                "littleNetIn": item.get("littleNetIn", ""),
                "mainIn": item.get("extMainIn", ""),
            })
        save_json("baidu_fund_flow", rows)
except Exception as e:
    print(f"[ERR] 百度资金流向: {e}")

# ============================================================
# 6. 同花顺北向资金 (当日实时)
# ============================================================
print("=" * 60)
print("6. 同花顺北向资金")
try:
    HSGT_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/117.0.0.0 Safari/537.36",
        "Host": "data.hexin.cn",
        "Referer": "https://data.hexin.cn/",
    }
    url = "https://data.hexin.cn/market/hsgtApi/method/dayChart/"
    r = requests.get(url, headers=HSGT_HEADERS, timeout=10)
    d = r.json()
    times = d.get("time", [])
    hgt = d.get("hgt", [])
    sgt = d.get("sgt", [])
    n = len(times)
    df_nb = pd.DataFrame({
        "time": times,
        "hgt_yi": hgt[:n] + [None] * (n - len(hgt)),
        "sgt_yi": sgt[:n] + [None] * (n - len(sgt)),
    })
    save_json("hsgt_realtime", df_nb.dropna().to_dict(orient="records"))
except Exception as e:
    print(f"[ERR] 北向资金: {e}")

# ============================================================
# 7. RSRS 择时信号 (QuantsPlaybook 集成)
# ============================================================
print("=" * 60)
print("7. RSRS 择时信号")
try:
    sys.path.insert(0, str(Path.home() / ".claude" / "stock-tools"))
    from rsrs_signal import run as rsrs_run
    # 个股也支持 RSRS; 大盘用 sh000001
    rsrs_result = rsrs_run(symbol="sh000001", start="20220101")
    save_json("rsrs_signal", rsrs_result)
except Exception as e:
    print(f"[ERR] RSRS信号: {e}")
    import traceback
    traceback.print_exc()

# ============================================================
# 8. QRS 择时信号 (QuantsPlaybook 集成)
# ============================================================
print("=" * 60)
print("8. QRS 择时信号")
try:
    from qrs_signal import run as qrs_run
    qrs_result = qrs_run(symbol="sh000001", start="20220101", N=18, M=600, n=2)
    save_json("qrs_signal", qrs_result)
except Exception as e:
    print(f"[ERR] QRS信号: {e}")
    import traceback
    traceback.print_exc()

# ============================================================
# 9. HT 希尔伯特变换信号 (QuantsPlaybook 集成)
# ============================================================
print("=" * 60)
print("9. HT 希尔伯特变换信号")
try:
    from ht_signal import run as ht_run
    ht_result = ht_run(symbol="sh000001", start="20220101", ma_period=60, ht_period=30)
    save_json("ht_signal", ht_result)
except Exception as e:
    print(f"[ERR] HT信号: {e}")
    import traceback
    traceback.print_exc()

# ============================================================
# 10. HHT+ML 择时信号 (QuantsPlaybook 集成)
# 注: EMD分解+ML训练计算量较大，如需快速采集可注释掉此段
# ============================================================
print("=" * 60)
print("10. HHT+ML 择时信号 (计算较慢，约1-3分钟)")
try:
    from hht_ml_signal import run as hht_run
    hht_result = hht_run(symbol="sh000001", start="20200101", hht_period=60, train_window=252, retrain_freq=5)
    save_json("hht_ml_signal", hht_result)
except Exception as e:
    print(f"[ERR] HHT_ML信号: {e}")
    import traceback
    traceback.print_exc()

# ============================================================
# 11. 筹码分布因子 (QuantsPlaybook 集成)
# ============================================================
print("=" * 60)
print("11. 筹码分布因子")
try:
    from chip_factor import run as chip_run
    prefix = "sh" if CODE.startswith(("6", "9")) else ("bj" if CODE.startswith("8") else "sz")
    chip_result = chip_run(symbol=f"{prefix}{CODE}", start="20230101", N=60)
    save_json("chip_factor", chip_result)
except Exception as e:
    print(f"[ERR] 筹码因子: {e}")
    import traceback
    traceback.print_exc()

# ============================================================
# 12. 行为金融因子 (QuantsPlaybook 集成)
# ============================================================
print("=" * 60)
print("12. 行为金融因子")
try:
    from behavior_factors import run as behavior_run
    prefix = "sh" if CODE.startswith(("6", "9")) else ("bj" if CODE.startswith("8") else "sz")
    behavior_result = behavior_run(symbol=f"{prefix}{CODE}", start="20230101", market_symbol="sh000001")
    save_json("behavior_factors", behavior_result)
except Exception as e:
    print(f"[ERR] 行为金融因子: {e}")
    import traceback
    traceback.print_exc()

# ============================================================
# 13. 择时信号汇总
# ============================================================
print("=" * 60)
print("13. 择时信号汇总")
try:
    from timing_signals_summary import run as summary_run
    summary_result = summary_run(symbol="sh000001")
    save_json("timing_summary", summary_result)
except Exception as e:
    print(f"[ERR] 择时信号汇总: {e}")
    import traceback
    traceback.print_exc()

print("=" * 60)
print("数据采集完成")
