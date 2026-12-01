# stock-data (비공개)
관심 종목 일봉을 GitHub Actions가 자동으로 모으는 저장소. API 키 없음, 주문 기능 없음.
- 종목 추가·삭제: `tickers.csv` 수정
- 결과: `data/<종목코드>.csv` (3년치 일봉), `summary.json` (현재가, 20·60·224일선, 52주 고점, RSI, 거래량 배수)
- 실행: 평일 장중 30분마다 + 장 마감 뒤 1번, Actions 탭에서 수동 실행도 가능
