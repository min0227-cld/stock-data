"""관심 종목 일봉을 받아서 data/ 에 CSV로, 요약을 summary.json 으로 저장.
API 키 없이 FinanceDataReader(한국거래소·네이버 공개 데이터)만 씀. 주문 기능 없음."""
import csv, json, datetime as dt
from pathlib import Path
import FinanceDataReader as fdr

ROOT = Path(__file__).parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
KST = dt.timezone(dt.timedelta(hours=9))
start = (dt.date.today() - dt.timedelta(days=365 * 3)).isoformat()

try:
    listing = fdr.StockListing("KRX")
    names = dict(zip(listing["Code"].astype(str), listing["Name"]))
except Exception:
    names = {}

def rsi(close, n=14):
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)

summary = {"updated": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), "stocks": []}
for row in csv.DictReader(open(ROOT / "tickers.csv", encoding="utf-8")):
    code, name = row["code"], row["name"]
    item = {"code": code, "name": name, "group": row["group"]}
    if names and names.get(code) and names[code].replace(" ", "") != name.replace(" ", ""):
        item["warn"] = f"코드 이름 불일치: 거래소 이름은 {names[code]}"
    try:
        df = fdr.DataReader(code, start)
        cols = [x for x in ["Open", "High", "Low", "Close", "Volume"] if x in df.columns]
        df = df[cols].dropna(subset=["Close"])
        fname = code.replace("/", "")  # USD/KRW -> USDKRW
        item["file"] = f"data/{fname}.csv"
        df.to_csv(DATA / f"{fname}.csv", index_label="Date")
        c = df["Close"]
        v = df["Volume"] if "Volume" in df.columns and df["Volume"].fillna(0).sum() > 0 else None
        last = float(c.iloc[-1])
        def ma(n):
            return round(float(c.rolling(n).mean().iloc[-1]), 1) if len(c) >= n else None
        hi52 = float((df["High"] if "High" in df.columns else c).tail(250).max())
        item.update({
            "date": df.index[-1].strftime("%Y-%m-%d"),
            "close": last,
            "chg_pct": round((last / float(c.iloc[-2]) - 1) * 100, 2),
            "ma20": ma(20), "ma60": ma(60), "ma224": ma(224),
            "hi52": hi52, "from_hi52_pct": round((last / hi52 - 1) * 100, 1),
            "rsi14": round(float(rsi(c).iloc[-1]), 1),
            "vol_x20": round(float(v.iloc[-1] / v.tail(21).head(20).mean()), 2) if v is not None else None,
        })
    except Exception as e:
        item["error"] = str(e)[:200]
    summary["stocks"].append(item)

json.dump(summary, open(ROOT / "summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(summary, ensure_ascii=False)[:2000])
