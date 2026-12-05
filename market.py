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
        df = stock.get_market_trading_value_by_date(frm, ymd(today), mkt, detail=True)
        if df is None or df.empty:
            raise ValueError("데이터 없음")
        df = df[(df != 0).any(axis=1)]  # 휴장일 0 줄 제거
        item = {"date": df.index[-1].strftime("%Y-%m-%d")}
        cols = {"외국인": ["외국인", "외국인합계"], "기관": ["기관합계"], "개인": ["개인"], "연기금": ["연기금", "연기금 등"]}
        for key, cands in cols.items():
            col = next((c for c in cands if c in df.columns), None)
            if col is None:
                continue
            s = [float(x) for x in df[col]]
            item[key] = {"today": round(s[-1] / EOK), "sum5": round(sum(s[-5:]) / EOK),
                         "sum20": round(sum(s[-20:]) / EOK), "streak": streak(s)}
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

def closes(market, d):
    df = stock.get_index_price_change(d, d, market)
    if df is None or df.empty or float(df["종가"].abs().sum()) == 0:
        return None
    return {str(k): float(v) for k, v in df["종가"].items()}

def last_two(market):
    got, d = [], today
    for _ in range(12):
        c = closes(market, ymd(d))
        if c:
            got.append((d, c))
            if len(got) == 2:
                break
        d -= dt.timedelta(days=1)
        time.sleep(0.3)
    return got

res["sectors"] = {}
for market, label in (("KOSPI", "코스피 업종"), ("테마", "KRX 테마")):
    try:
        two = last_two(market)
        if len(two) < 2:
            raise ValueError("이틀치 데이터 없음")
        (d1, now), (_, prev) = two
        rows = []
        for name, close in now.items():
            if SKIP.search(name) or name not in prev or not prev[name]:
                continue
            rows.append({"name": name, "chg_pct": round((close / prev[name] - 1) * 100, 2)})
        rows.sort(key=lambda x: x["chg_pct"], reverse=True)
        res["sectors"][label] = {"date": d1.isoformat(), "all": rows}
    except Exception as e:
        res["errors"].append(f"{label}: {str(e)[:150]}")

json.dump(res, open(ROOT / "market.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "sectors"}, ensure_ascii=False)[:1500])
for k, v in res.get("sectors", {}).items():
    print(k, v["date"], v["all"][:3], v["all"][-3:])
