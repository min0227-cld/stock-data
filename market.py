"""시장 전체 데이터 → market.json (한국거래소, pykrx, KRX_ID/KRX_PW 로그인). 주문 기능 없음.
- flows: 코스피·코스닥 투자자별 순매수(외국인·기관·개인·연기금, 억원) 오늘 / 5일 합 / 연속 일수
- top_buys: 코스피 외국인·기관 순매수 상위·하위 5종목 (억원)
- sectors: 코스피 업종지수와 KRX 테마지수 오늘 등락률 (어제 종가 대비 %)
"""
import json, re, time, datetime as dt
from pathlib import Path
from pykrx import stock

ROOT = Path(__file__).parent
KST = dt.timezone(dt.timedelta(hours=9))
today = dt.datetime.now(KST).date()
EOK = 1e8
res = {"updated": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), "unit": "억원", "errors": []}

def ymd(d):
    return d.strftime("%Y%m%d")

def streak(vals):
    n, sign = 0, 0
    for v in reversed(vals):
        sg = 1 if v > 0 else -1 if v < 0 else 0
        if sg == 0 or (sign and sg != sign):
            break
        sign, n = sg, n + 1
    return n * sign

# ---- 1. 시장 수급 ----
res["flows"] = {}
frm = ymd(today - dt.timedelta(days=45))
for mkt, label in (("KOSPI", "코스피"), ("KOSDAQ", "코스닥")):
    try:
        base = stock.get_market_trading_value_by_date(frm, ymd(today), mkt)
        time.sleep(0.5)
        det = stock.get_market_trading_value_by_date(frm, ymd(today), mkt, detail=True)
        if base is None or base.empty:
            raise ValueError("데이터 없음")
        base = base[(base != 0).any(axis=1)]  # 휴장일 0 줄 제거
        item = {"date": base.index[-1].strftime("%Y-%m-%d")}
        series = {"외국인": base.get("외국인합계"), "기관": base.get("기관합계"), "개인": base.get("개인")}
        if det is not None and not det.empty and "연기금" in det.columns:
            series["연기금"] = det["연기금"].reindex(base.index)
        for key, col in series.items():
            if col is None:
                continue
            v = [float(x) for x in col.fillna(0)]
            item[key] = {"today": round(v[-1] / EOK), "sum5": round(sum(v[-5:]) / EOK),
                         "sum20": round(sum(v[-20:]) / EOK), "streak": streak(v)}
        res["flows"][label] = item
    except Exception as e:
        res["errors"].append(f"수급 {label}: {str(e)[:150]}")
    time.sleep(0.5)

# ---- 2. 외국인·기관 순매수 상위 (코스피, 오늘) ----
day = res["flows"].get("코스피", {}).get("date", today.isoformat()).replace("-", "")
res["top_buys"] = {}
for inv in ("외국인", "기관합계"):
    try:
        df = stock.get_market_net_purchases_of_equities(day, day, "KOSPI", inv)
        col = "순매수거래대금"
        df = df.sort_values(col, ascending=False)
        pick = lambda d: [{"code": str(c), "name": r["종목명"], "net": round(float(r[col]) / EOK)} for c, r in d.iterrows()]
        res["top_buys"][inv.replace("합계", "")] = {"buy": pick(df.head(5)), "sell": pick(df.tail(5).iloc[::-1])}
    except Exception as e:
        res["errors"].append(f"순매수 상위 {inv}: {str(e)[:150]}")
    time.sleep(0.5)

# ---- 3. 업종·테마 지수 등락률 ----
SKIP = re.compile(r"^코스피$|^코스닥$|코스피 ?\d+$|코스닥 ?\d+$|대형주|중형주|소형주|중소형|레버리지|인버스|선물|배당|가치|성장|동일가중|TR$|커버드콜|ESG|변동성|채권|달러|\(.*\)")

import csv as _csv
days = [r["Date"][:10] for r in _csv.DictReader(open(ROOT / "data" / "KS11.csv", encoding="utf-8"))]
ks_chg = next((x.get("chg_pct") for x in json.load(open(ROOT / "summary.json", encoding="utf-8"))["stocks"] if x["code"] == "KS11"), None)
d_now, d_prev = days[-1].replace("-", ""), days[-2].replace("-", "")
res["sectors"] = {"check": {"date": days[-1], "kospi_chg_from_summary": ks_chg}}

def pct_table(market):
    """후보 기간을 시도해 '코스피' 행 등락률이 summary 의 코스피 등락률과 맞는 쪽을 씀"""
    tried = []
    for frm_, to_ in ((d_now, d_now), (d_prev, d_now)):
        try:
            df = stock.get_index_price_change(frm_, to_, market)
        except Exception as e:
            tried.append(f"{frm_}-{to_}: {str(e)[:80]}")
            continue
        if df is None or df.empty:
            tried.append(f"{frm_}-{to_}: 빈 결과")
            continue
        if market == "KOSPI" and ks_chg is not None and "코스피" in df.index:
            got = float(df.loc["코스피", "등락률"])
            tried.append(f"{frm_}-{to_}: 코스피 {got:.2f} vs {ks_chg}")
            if abs(got - ks_chg) > 0.1:
                continue
        return df, f"{frm_}-{to_}", tried
    raise ValueError("; ".join(tried))

window = None
for market, label in (("KOSPI", "코스피 업종"), ("테마", "KRX 테마")):
    try:
        if window and market != "KOSPI":
            f_, t_ = window.split("-")
            df = stock.get_index_price_change(f_, t_, market)
            used, tried = window, []
        else:
            df, used, tried = pct_table(market)
            window = used
        rows = [{"name": str(n), "chg_pct": round(float(r["등락률"]), 2)}
                for n, r in df.iterrows() if not SKIP.search(str(n))]
        rows.sort(key=lambda x: x["chg_pct"], reverse=True)
        res["sectors"][label] = {"date": days[-1], "window": used, "all": rows}
        res["sectors"]["check"]["tried"] = tried or res["sectors"]["check"].get("tried")
    except Exception as e:
        res["errors"].append(f"{label}: {str(e)[:300]}")
    time.sleep(0.5)

json.dump(res, open(ROOT / "market.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "sectors"}, ensure_ascii=False)[:1500])
for k, v in res.get("sectors", {}).items():
    print(k, v if k == "check" else (v["window"], v["all"][:3], v["all"][-3:]))
