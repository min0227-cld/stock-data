"""진단용(임시): 코스피 전체 투자자 수급이 기사 확정치와 다른 원인 찾기.
같은 날짜(기본 2026-12-18)를 여러 방식으로 받아 diag_flows.json 에 저장. 주문 기능 없음, 키·비밀번호 출력 없음."""
import json, time, datetime as dt
from pathlib import Path
from pykrx import stock

ROOT = Path(__file__).parent
EOK = 1e8
days = ["20261217", "20261218"]
out = {"run": dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M KST"), "cases": {}}

def pick(df, day):
    df.index = [str(i)[:10].replace("-", "") for i in df.index]
    r = df.loc[day] if day in df.index else None
    if r is None:
        return "no row"
    return {c: round(float(r[c]) / EOK) for c in df.columns if c in ("외국인합계", "기관합계", "개인", "기타법인", "전체")}

variants = {
    "기본(주식만)": {},
    "+ETF": {"etf": True},
    "+ETF+ETN+ELW": {"etf": True, "etn": True, "elw": True},
}
for name, kw in variants.items():
    for d in days:
        try:
            df = stock.get_market_trading_value_by_date("20261201", d, "KOSPI", **kw)
            out["cases"][f"by_date {name} {d}"] = pick(df, d)
        except Exception as e:
            out["cases"][f"by_date {name} {d}"] = "error: " + str(e)[:150]
        time.sleep(0.7)

for d in days:
    try:
        df = stock.get_market_trading_value_by_investor(d, d, "KOSPI")
        out["cases"][f"by_investor {d}"] = {str(i): round(float(r["순매수"]) / EOK) for i, r in df.iterrows()}
    except Exception as e:
        out["cases"][f"by_investor {d}"] = "error: " + str(e)[:150]
    time.sleep(0.7)

json.dump(out, open(ROOT / "diag_flows.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False)[:3000])
