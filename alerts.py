"""차트 조건 알림. data/<코드>.csv(일봉)로 계산해서 alerts.json 에 저장. 주문 기능 없음.

기본 조건 (지수 제외 모든 종목, 강의 기준):
  224선 돌파 / 224선 이탈   : 어제는 224일선 아래(위)였는데 오늘 종가가 위(아래)
  224선 근처               : 종가가 224일선 ±3% 안
  골든크로스 / 데드크로스    : 20일선이 60일선을 오늘 위로(아래로) 뚫음
  거래량 급증              : 오늘 거래량이 직전 20일 평균의 2.5배 이상
  52주 신고가 근처          : 종가가 52주 최고가의 99% 이상
  RSI 과매도 / RSI 과열     : RSI(14) 30 이하 / 75 이상

내 조건: watch.csv (code,조건,값,메모)
  조건 = 가격이하 | 가격이상 | 고점대비이하 | RSI이하 | 224선근처
  예) 000660,가격이하,1100000,하이닉스 110만 이하면 다시 보기
      000660,고점대비이하,-20,고점 대비 -20% 이하
      277810,224선근처,3,224일선 ±3%
"""
import csv, json, datetime as dt
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).parent
KST = dt.timezone(dt.timedelta(hours=9))

def rsi(close, n=14):
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)

watch = {}
wf = ROOT / "watch.csv"
if wf.exists():
    for w in csv.DictReader(open(wf, encoding="utf-8")):
        if w.get("code"):
            watch.setdefault(w["code"].strip(), []).append(w)

res = {"updated": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), "alerts": [], "errors": []}

def add(code, name, group, date, kind, detail, mine=False, memo=""):
    res["alerts"].append({"code": code, "name": name, "group": group, "date": date,
                          "kind": kind, "detail": detail, "mine": mine, "memo": memo})

for row in csv.DictReader(open(ROOT / "tickers.csv", encoding="utf-8")):
    code, name, group = row["code"], row["name"], row["group"]
    if group == "지수":
        continue
    try:
        df = pd.read_csv(ROOT / "data" / f"{code}.csv", parse_dates=["Date"]).dropna(subset=["Close"])
        if len(df) < 2:
            raise ValueError("데이터 부족")
        c, v = df["Close"], df.get("Volume")
        date = df["Date"].iloc[-1].strftime("%Y-%m-%d")
        last, prev = float(c.iloc[-1]), float(c.iloc[-2])
        ma20, ma60, ma224 = c.rolling(20).mean(), c.rolling(60).mean(), c.rolling(224).mean()
        r = float(rsi(c).iloc[-1])
        hi52 = float((df["High"] if "High" in df else c).tail(250).max())
        volx = None
        if v is not None and v.fillna(0).tail(21).head(20).mean() > 0:
            volx = float(v.iloc[-1] / v.tail(21).head(20).mean())

        m224, p224 = ma224.iloc[-1], ma224.iloc[-2]
        if pd.notna(m224) and pd.notna(p224):
            gap = (last / m224 - 1) * 100
            if prev <= p224 and last > m224:
                add(code, name, group, date, "224선 돌파", f"종가 {last:,.0f} / 224일선 {m224:,.0f} ({gap:+.1f}%), 거래량 {volx or 0:.1f}배")
            elif prev >= p224 and last < m224:
                add(code, name, group, date, "224선 이탈", f"종가 {last:,.0f} / 224일선 {m224:,.0f} ({gap:+.1f}%), 거래량 {volx or 0:.1f}배")
            elif abs(gap) <= 3:
                add(code, name, group, date, "224선 근처", f"224일선 대비 {gap:+.1f}%")
        a20, a60, b20, b60 = ma20.iloc[-1], ma60.iloc[-1], ma20.iloc[-2], ma60.iloc[-2]
        if pd.notna(a60) and pd.notna(b60):
            if b20 <= b60 and a20 > a60:
                add(code, name, group, date, "골든크로스", f"20일선 {a20:,.0f}이 60일선 {a60:,.0f} 위로")
            elif b20 >= b60 and a20 < a60:
                add(code, name, group, date, "데드크로스", f"20일선 {a20:,.0f}이 60일선 {a60:,.0f} 아래로")
        if volx is not None and volx >= 2.5:
            add(code, name, group, date, "거래량 급증", f"20일 평균의 {volx:.1f}배, 등락 {(last / prev - 1) * 100:+.1f}%")
        if last >= hi52 * 0.99:
            add(code, name, group, date, "52주 신고가 근처", f"52주 최고 {hi52:,.0f}, 종가 {last:,.0f}")
        if r <= 30:
            add(code, name, group, date, "RSI 과매도", f"RSI {r:.1f}")
        elif r >= 75:
            add(code, name, group, date, "RSI 과열", f"RSI {r:.1f}")

        for w in watch.get(code, []):
            kind, memo = (w.get("조건") or "").strip(), (w.get("메모") or "").strip()
            try:
                val = float(w.get("값") or 0)
            except ValueError:
                res["errors"].append(f"watch.csv 값 오류: {code} {w}")
                continue
            hit, detail = False, ""
            if kind == "가격이하":
                hit, detail = last <= val, f"종가 {last:,.0f} ≤ {val:,.0f}"
            elif kind == "가격이상":
                hit, detail = last >= val, f"종가 {last:,.0f} ≥ {val:,.0f}"
            elif kind == "고점대비이하":
                g = (last / hi52 - 1) * 100
                hit, detail = g <= val, f"52주 고점 대비 {g:.1f}% (기준 {val:.0f}%)"
            elif kind == "RSI이하":
                hit, detail = r <= val, f"RSI {r:.1f} ≤ {val:.0f}"
            elif kind == "224선근처" and pd.notna(m224):
                g = (last / m224 - 1) * 100
                hit, detail = abs(g) <= val, f"224일선 대비 {g:+.1f}% (기준 ±{val:.0f}%)"
            else:
                res["errors"].append(f"watch.csv 모르는 조건: {code} {kind}")
                continue
            if hit:
                add(code, name, group, date, f"내 조건: {kind}", detail, True, memo)
    except Exception as e:
        res["errors"].append(f"{code} {name}: {str(e)[:150]}")

json.dump(res, open(ROOT / "alerts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False)[:2000])
