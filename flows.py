"""종목별 투자자 수급(외국인·기관·개인 순매수, 금액 기준)을 받아서 저장.
pykrx(한국거래소 공개 데이터) 사용, API 키 없음. 지수(group=지수)는 제외.
결과: data/flows/<코드>.csv (최근 약 6개월, 단위 원), flows.json (요약, 단위 억원)"""
import csv, json, time, datetime as dt
from pathlib import Path
from pykrx import stock

ROOT = Path(__file__).parent
OUT = ROOT / "data" / "flows"
OUT.mkdir(parents=True, exist_ok=True)
KST = dt.timezone(dt.timedelta(hours=9))
today = dt.datetime.now(KST).date()
fromdate = (today - dt.timedelta(days=190)).strftime("%Y%m%d")
todate = today.strftime("%Y%m%d")

def streak(s):
    """마지막 날부터 거꾸로 같은 부호(순매수 +, 순매도 -)가 며칠 이어졌는지. +면 연속 순매수, -면 연속 순매도."""
    n, sign = 0, 0
    for v in reversed(list(s)):
        sg = 1 if v > 0 else -1 if v < 0 else 0
        if sg == 0 or (sign and sg != sign):
            break
        sign = sg
        n += 1
    return n * sign

res = {"updated": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), "unit": "억원", "stocks": []}
for row in csv.DictReader(open(ROOT / "tickers.csv", encoding="utf-8")):
    if row["group"] == "지수":
        continue
    code, name = row["code"], row["name"]
    item = {"code": code, "name": name, "group": row["group"]}
    try:
        df = stock.get_market_trading_value_by_date(fromdate, todate, code)
        if df is None or df.empty:
            raise ValueError("데이터 없음")
        df.index.name = "Date"
        df.to_csv(OUT / f"{code}.csv")
        eok = lambda x: round(float(x) / 1e8, 1)
        item["date"] = df.index[-1].strftime("%Y-%m-%d")
        for col, key in (("외국인합계", "foreign"), ("기관합계", "inst"), ("개인", "indiv")):
            if col in df.columns:
                s = df[col]
                item[key] = {"today": eok(s.iloc[-1]), "sum5": eok(s.tail(5).sum()),
                             "sum20": eok(s.tail(20).sum()), "streak": streak(s)}
    except Exception as e:
        item["error"] = str(e)[:200]
    res["stocks"].append(item)
    time.sleep(0.5)  # 거래소 서버에 부담 주지 않게

json.dump(res, open(ROOT / "flows.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False)[:1500])
