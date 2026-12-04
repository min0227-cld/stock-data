"""종목별 PER·PBR·BPS·EPS·배당수익률을 받아 fundamentals.json 으로 저장.
pykrx(한국거래소 공개 데이터). KRX_ID / KRX_PW 환경 변수로 로그인 (GitHub Secrets). 주문 기능 없음.
- BPS·EPS는 거래소가 쓰는 '최근 결산 연도' 기준이라 분기 실적이 반영되기 전 값일 수 있음.
- roe_trailing = EPS ÷ BPS (참고용 근사치, 증권사 예상 ROE 아님)."""
import csv, json, datetime as dt
from pathlib import Path
from pykrx import stock

ROOT = Path(__file__).parent
KST = dt.timezone(dt.timedelta(hours=9))
today = dt.datetime.now(KST).date()

codes = {}
for row in csv.DictReader(open(ROOT / "tickers.csv", encoding="utf-8")):
    if row["group"] != "지수":
        codes[row["code"]] = (row["name"], row["group"])

res = {"updated": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), "stocks": []}
df, used = None, None
for back in range(0, 8):  # 휴일이면 하루씩 뒤로 (최대 일주일)
    d = (today - dt.timedelta(days=back)).strftime("%Y%m%d")
    try:
        x = stock.get_market_fundamental_by_ticker(d, market="ALL")
    except Exception as e:
        res["error"] = str(e)[:200]
        continue
    if x is not None and not x.empty and not (x[["BPS", "PER", "PBR", "EPS"]] == 0).all(axis=None):
        df, used = x, d
        res.pop("error", None)
        break

if df is None:
    res.setdefault("error", "데이터 없음")
else:
    res["date"] = f"{used[:4]}-{used[4:6]}-{used[6:]}"
    for code, (name, group) in codes.items():
        item = {"code": code, "name": name, "group": group}
        if code in df.index:
            r = df.loc[code]
            bps, eps = float(r["BPS"]), float(r["EPS"])
            item.update({
                "bps": bps, "eps": eps,
                "per": round(float(r["PER"]), 2) if r["PER"] else None,
                "pbr": round(float(r["PBR"]), 2) if r["PBR"] else None,
                "div_pct": round(float(r["DIV"]), 2),
                "roe_trailing_pct": round(eps / bps * 100, 1) if bps else None,
            })
        else:
            item["error"] = "거래소 목록에 없음"
        res["stocks"].append(item)

json.dump(res, open(ROOT / "fundamentals.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False)[:1500])
