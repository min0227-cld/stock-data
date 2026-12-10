"""형제(섹터 대장주 vs 따라가는 종목) 비교 → family.json. 주문 기능 없음.
families.csv 의 섹터별 형/동생을 묶어서 오늘·5일·20일 등락, 224일선 거리를 비교하고
라운지 '형제 특강'의 규칙을 신호로 붙인다. 데이터는 collect.py 가 만든 data/*.csv, summary.json 만 씀.
신호 (5일 수익률 기준, 그룹 평균):
  동생 시차   : 형 +5% 이상, 동생 +1% 미만        → 형이 길을 열었는데 동생이 아직
  형 없는 아우 : 동생 +8% 이상, 형 0% 이하          → 단발성일 수 있음 (규칙 2·3)
  동생 먼저 꺾임: 동생 -8% 이하, 형 -2% 초과         → 섹터 경고등 (형 보유자용)
  형 급락      : 형 중 하나가 오늘 -3% 이하 + 거래량 1.5배 이상 → 동생 비중 축소 신호 (규칙 2)
  동반 상승/하락: 형·동생 모두 같은 방향 ±3% 이상     → 섹터 움직임
"""
import csv, json, datetime as dt
from pathlib import Path

ROOT = Path(__file__).parent
KST = dt.timezone(dt.timedelta(hours=9))
mine = {r["code"] for r in csv.DictReader(open(ROOT / "tickers.csv", encoding="utf-8")) if r["group"] == "핵심"}
summ = {x["code"]: x for x in json.load(open(ROOT / "summary.json", encoding="utf-8"))["stocks"]}

def closes(code):
    p = ROOT / "data" / f"{code}.csv"
    if not p.exists():
        return []
    return [float(r["Close"]) for r in csv.DictReader(open(p, encoding="utf-8")) if r.get("Close")]

def ret(c, n):
    return round((c[-1] / c[-1 - n] - 1) * 100, 2) if len(c) > n and c[-1 - n] else None

def avg(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 2) if xs else None

fams = {}
for r in csv.DictReader(open(ROOT / "families.csv", encoding="utf-8")):
    fams.setdefault(r["family"], []).append(r)

res = {"updated": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), "families": [], "missing": []}
for fam, members in fams.items():
    rows = []
    for m in members:
        s, c = summ.get(m["code"]), closes(m["code"])
        if not s or not c:
            res["missing"].append(f"{fam} {m['name']}")
            continue
        m224 = s.get("ma224")
        rows.append({"role": m["role"], "code": m["code"], "name": m["name"], "mine": m["code"] in mine,
                     "close": s.get("close"), "chg_pct": s.get("chg_pct"), "r5": ret(c, 5), "r20": ret(c, 20),
                     "gap224_pct": round((s["close"] / m224 - 1) * 100, 1) if m224 else None,
                     "vol_x20": s.get("vol_x20")})
    hy = [x for x in rows if x["role"] == "형"]
    dy = [x for x in rows if x["role"] == "동생"]
    h5, d5 = avg([x["r5"] for x in hy]), avg([x["r5"] for x in dy])
    sig = []
    if h5 is not None and d5 is not None:
        if h5 >= 5 and d5 < 1: sig.append("동생 시차: 형이 먼저 오름, 동생 아직")
        if d5 >= 8 and h5 <= 0: sig.append("형 없는 아우: 동생만 오름 → 단발성 가능")
        if d5 <= -8 and h5 > -2: sig.append("동생 먼저 꺾임: 섹터 경고등")
        if h5 >= 3 and d5 >= 3: sig.append("동반 상승: 섹터 움직임")
        if h5 <= -3 and d5 <= -3: sig.append("동반 하락: 섹터 약세")
    for x in hy:
        if (x["chg_pct"] or 0) <= -3 and (x["vol_x20"] or 0) >= 1.5:
            sig.append(f"형 급락: {x['name']} {x['chg_pct']}% (거래량 {x['vol_x20']}배) → 동생 비중 축소 신호")
    res["families"].append({"family": fam, "has_mine": any(x["mine"] for x in rows),
                            "hyung_r5": h5, "dongsaeng_r5": d5,
                            "hyung_today": avg([x["chg_pct"] for x in hy]), "dongsaeng_today": avg([x["chg_pct"] for x in dy]),
                            "above224": f"{sum(1 for x in rows if (x['gap224_pct'] or -1) > 0)}/{len(rows)}",
                            "signals": sig, "members": rows})

json.dump(res, open(ROOT / "family.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for f in res["families"]:
    print(f["family"], "형5일", f["hyung_r5"], "동생5일", f["dongsaeng_r5"], "224위", f["above224"], f["signals"])
print("missing", res["missing"])
