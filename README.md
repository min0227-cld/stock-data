# stock-data (비공개)
관심 종목 일봉을 GitHub Actions가 자동으로 모으는 저장소. API 키 없음, 주문 기능 없음.
- 종목 추가·삭제: `tickers.csv` 수정
- group: 핵심 / 놓친종목 / 라운지(라운지 언급 종목) / 지수(코스피·코스닥·환율, 파일명은 KS11·KQ11·USDKRW)
- 결과: `data/<종목코드>.csv` (3년치 일봉), `summary.json` (현재가, 20·60·224일선, 52주 고점, RSI, 거래량 배수)
- 실행: 평일 장중 30분마다 + 장 마감 뒤 15:40·17:40, Actions 탭에서 수동 실행도 가능
- 수급: `flows.json` (외국인·기관·개인 순매수, 억원: 오늘, 5일 합, 20일 합, 연속 일수 — 양수=연속 순매수, 음수=연속 순매도), 원본 `data/flows/<코드>.csv`. 장 마감 뒤 실행과 수동 실행 때만 갱신

## 추가 데이터 (2026-12-05)
- `alerts.json` — 차트 조건 알림 (224선 돌파·이탈·근처, 20/60 골든·데드크로스, 거래량 급증, 52주 신고가 근처, RSI). 매번 갱신.
- `watch.csv` — 내가 정하는 알림 조건. `code,조건,값,메모` / 조건: 가격이하, 가격이상, 고점대비이하, RSI이하, 224선근처. 설명은 `alerts.py` 맨 위.
- `fundamentals.json` — PER·PBR·BPS·EPS·배당수익률 (장 마감 뒤, 한국거래소, KRX_ID/KRX_PW 필요). `roe_trailing_pct`는 EPS÷BPS 근사치.
- `disclosures.json` — 최근 3일 DART 공시 (장 마감 뒤, GitHub Secrets `DART_API_KEY` 필요).
- `market.json` — 코스피·코스닥 투자자별 순매수(외국인·기관·개인·연기금), 외국인·기관 순매수 상위 5, 코스피 업종·KRX 테마 지수 등락률 (장 마감 뒤, KRX 로그인).
