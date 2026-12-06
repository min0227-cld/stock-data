"""시총 대비 수급 스크리너 → screener.json (한국거래소, pykrx, KRX_ID/KRX_PW 로그인). 주문 기능 없음.
대상: 시가총액 3,000억 이상 전 종목 (코스피+코스닥)
계산(외국인·기관 각각):
  net5 / net20     : 최근 5·20거래일 순매수 합 (억원)
  pct5 / pct20     : 순매수 ÷ 시가총액 (%)
  streak           : 연속 순매수(+)/순매도(-) 일수 (최근 20거래일 안에서)
  rising           : 20일 누적 순매수가 플러스이고, 최근 10일 동안 누적선이 올라감 (추이 우상향)
결과:
  top_pct  : 5일 순매수/시총 상위 10 (외국인·기관)
  top_amt  : 5일 순매수 금액 상위 10
  sell_pct : 5일 순매도/시총 상위 5
  strong   : 외국인 또는 기관이 5일 이상 연속 순매수 + 20일 누적 우상향인 종목, pct5 순
"""
import csv, json, time, datetime as dt
from pathlib import Path
import pandas as pd
from pykrx import stock

ROOT = Path(__file__).parent
KST = dt.timezone(dt.timedelta(hours=9))
EOK = 1e8
MIN_CAP = 3000 * EOK
N = 20
INVESTORS = {"외국인": "외국인", "기관": "기관합계"}

res = {"updated": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), "min_cap_eok": 3000, "errors": []}

# 최근 거래일: 코스피 일봉에서
days = [r["Date"][:10].replace("-", "") for r in csv.DictReader(open(ROOT / "data" / "KS11.csv", encoding="utf-8"))]
days = days[-N:]
last = days[-1]
res["date"] = f"{last[:4]}-{last[4:6]}-{last[6:]}"
res["window"] = {"from": days[0], "to": last}

def net_by_day(day, inv):
    """그날 종목별 순매수거래대금(원). ALL이 안 되면 코스피+코스닥."""
    try:
        df = stock.get_market_net_purchases_of_equities(day, day, "ALL", inv)
    except Exception:
        parts = []
        for m in ("KOSPI", "KOSDAQ"):
            parts.append(stock.get_market_net_purchases_of_equities(day, day, m, inv))
            time.sleep(0.3)
        df = pd.concat(parts)
    return df

try:
    cap = stock.get_market_cap(last, market="ALL")
    cap = cap[cap["시가총액"] >= MIN_CAP]
    universe = set(cap.index)
    res["universe"] = len(universe)

    names = {}
    daily = {k: {} for k in INVESTORS}  # inv -> {day: Series(ticker -> 원)}
    for key, inv in INVESTORS.items():
        for d in days:
            try:
                df = net_by_day(d, inv)
                daily[key][d] = df["순매수거래대금"]
                names.update(df["종목명"].to_dict())
            except Exception as e:
                res["errors"].append(f"{key} {d}: {str(e)[:120]}")
            time.sleep(0.4)

    rows = {}
    for key in INVESTORS:
        got = [d for d in days if d in daily[key]]
        if len(got) < 5:
            res["errors"].append(f"{key}: 일별 데이터 부족 ({len(got)}일)")
            continue
        mat = pd.DataFrame({d: daily[key][d] for d in got}).reindex(index=sorted(universe)).fillna(0.0)
        for t, ser in mat.iterrows():
            v = ser.tolist()
            # 연속 일수
            n, sign = 0, 0
            for x in reversed(v):
                sg = 1 if x > 0 else -1 if x < 0 else 0
                if sg == 0 or (sign and sg != sign):
                    break
                sign, n = sg, n + 1
            cum = pd.Series(v).cumsum().tolist()
            c = float(cap.loc[t, "시가총액"])
            r = rows.setdefault(t, {"code": t, "name": names.get(t) or stock.get_market_ticker_name(t),
                                    "cap_eok": round(c / EOK)})
            r[key] = {
                "net5": round(sum(v[-5:]) / EOK), "net20": round(sum(v) / EOK),
                "pct5": round(sum(v[-5:]) / c * 100, 2), "pct20": round(sum(v) / c * 100, 2),
                "streak": n * sign,
                "rising": bool(cum[-1] > 0 and len(cum) > 10 and cum[-1] > cum[-11]),
            }

    def pick(key, field, n, reverse=True):
        lst = [r for r in rows.values() if key in r]
        lst.sort(key=lambda r: r[key][field], reverse=reverse)
        out = []
        for r in lst[:n]:
            out.append({"code": r["code"], "name": r["name"], "cap_eok": r["cap_eok"], **r[key]})
        return out

    res["top_pct"] = {k: pick(k, "pct5", 10) for k in INVESTORS}
    res["top_amt"] = {k: pick(k, "net5", 10) for k in INVESTORS}
    res["sell_pct"] = {k: pick(k, "pct5", 5, reverse=False) for k in INVESTORS}

    strong = []
    for r in rows.values():
        why = [k for k in INVESTORS if k in r and r[k]["streak"] >= 5 and r[k]["rising"]]
        if why:
            best = max(why, key=lambda k: r[k]["pct5"])
            strong.append({"code": r["code"], "name": r["name"], "cap_eok": r["cap_eok"], "by": why,
                           **{k: r[k] for k in INVESTORS if k in r}, "_sort": r[best]["pct5"]})
    strong.sort(key=lambda x: x["_sort"], reverse=True)
    for s in strong:
        s.pop("_sort")
    res["strong"] = strong[:20]
    res["strong_count"] = len(strong)

    # 내 관심 종목(tickers.csv) 수급 요약
    mine = {}
    for row in csv.DictReader(open(ROOT / "tickers.csv", encoding="utf-8")):
        if row["code"] in rows:
            mine[row["code"]] = rows[row["code"]] | {"group": row["group"]}
    res["watchlist"] = mine
except Exception as e:
    res["errors"].append(f"전체 실패: {str(e)[:200]}")

json.dump(res, open(ROOT / "screener.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: res.get(k) for k in ("updated", "date", "universe", "strong_count", "errors")}, ensure_ascii=False))
for k in INVESTORS:
    print(k, [(x["name"], x["pct5"], x["streak"]) for x in res.get("top_pct", {}).get(k, [])])
print("strong", [(x["name"], x["by"]) for x in res.get("strong", [])[:10]])
