"""금감원 OpenDART 공시 목록을 받아 disclosures.json 으로 저장 (최근 3일, tickers.csv 종목만).
키는 GitHub Secrets 의 DART_API_KEY 에서 읽음. 키가 없으면 안내만 남기고 끝. 주문 기능 없음.
API: https://opendart.fss.or.kr/api/list.json  (회사 지정 없이 날짜로 전체 공시를 받고 종목코드로 거름)"""
import csv, json, os, time, datetime as dt
import urllib.request, urllib.parse
from pathlib import Path

ROOT = Path(__file__).parent
KST = dt.timezone(dt.timedelta(hours=9))
now = dt.datetime.now(KST)
KEY = os.getenv("DART_API_KEY", "").strip()
DAYS = 3

codes = {}
for row in csv.DictReader(open(ROOT / "tickers.csv", encoding="utf-8")):
    if row["group"] != "지수":
        codes[row["code"]] = (row["name"], row["group"])

res = {"updated": now.strftime("%Y-%m-%d %H:%M KST"), "days": DAYS, "items": []}

def fetch(params):
    url = "https://opendart.fss.or.kr/api/list.json?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (stock-data personal collector)"})
    last = None
    for attempt in range(3):  # 해외 서버에서 느릴 수 있어 3번까지 재시도
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            last = e
            print(f"재시도 {attempt + 1}: {e}")
            time.sleep(5)
    raise last

if not KEY:
    res["error"] = "DART_API_KEY 없음 (GitHub Secrets에 추가 필요)"
else:
    try:
        bgn = (now.date() - dt.timedelta(days=DAYS)).strftime("%Y%m%d")
        end = now.date().strftime("%Y%m%d")
        page, total_page = 1, 1
        while page <= total_page and page <= 80:
            d = fetch({"crtfc_key": KEY, "bgn_de": bgn, "end_de": end,
                       "page_no": page, "page_count": 100})
            status = d.get("status")
            if status == "013":  # 조회된 데이터 없음
                break
            if status != "000":
                raise RuntimeError(f"DART 오류 {status}: {d.get('message')}")
            total_page = int(d.get("total_page", 1))
            for it in d.get("list", []):
                sc = (it.get("stock_code") or "").strip()
                if sc in codes:
                    name, group = codes[sc]
                    res["items"].append({
                        "code": sc, "name": name, "group": group,
                        "date": f"{it['rcept_dt'][:4]}-{it['rcept_dt'][4:6]}-{it['rcept_dt'][6:]}",
                        "title": " ".join((it.get("report_nm") or "").split()),
                        "filer": it.get("flr_nm"),
                        "remark": it.get("rm"),
                        "url": f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={it['rcept_no']}",
                    })
            page += 1
            time.sleep(0.3)
        res["items"].sort(key=lambda x: (x["date"], x["code"]), reverse=True)
    except Exception as e:
        res["error"] = str(e)[:200]

json.dump(res, open(ROOT / "disclosures.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "items"}, ensure_ascii=False), len(res["items"]), "건")
