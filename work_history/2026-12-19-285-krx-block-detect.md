# [#285] KRX 차단 리다이렉트 감지 후 프로세스 안 KRX 호출 중단

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/285 (에픽 #284)
- PR: https://github.com/timonPark/TradingAgents-KR/pull/286
- 브랜치: fix/285-krx-block-detect
- 작업 기간: 2026-12-19 ~ 2026-12-19

## 수행한 변경

- `tradingagents/dataflows/vendors/krx_session.py`
  - `KrxBlockedError` 추가 (`VendorUnavailableError` 하위, 한국어 안내 문구)
  - `_check_blocked`: 응답 URL 에 `blockError` 가 있으면 차단을 프로세스 전역 `_blocked` 에 기억하고 예외
  - 로그인 GET 2회·POST, pykrx shim 의 get/post 응답을 모두 검사
  - `get_session()` 이 `_blocked` 가 있으면 네트워크 없이 바로 예외. `reset()` 이 `_blocked` 도 지움
- `tests/test_krx_session.py`: 로그인 중 차단, 조회 중 차단, 오류 문구 테스트 3개
- `tests/test_pykrx_vendor.py`: `krx_query` 실패 문구에 차단 안내가 실리는지 테스트 1개
- `work_history/mistakes.md`: 10번 항목

## 설계 결정 변경 사항

- 호출 간격 지연·프로세스당 호출 상한은 넣지 않았다 (에픽 #284 범위 밖). KRX 차단 기준이 공개돼 있지 않아 숫자가 임의가 된다. 오늘 102회(37초)는 통과, 약 3분 300회에서 차단.
- 같은 날 Task 17 이슈(#221·#227·#228·#229·#233)에 "KRX 호출 예산: 시장 국면 블록 8회 이내" 를 넣고 50일선 위 종목 비율을 범위에서 뺐다 (이슈 본문 수정).

## 검증 결과

- 새 테스트 4개: 구현 전 실패 확인 → 구현 후 통과
- `pytest -m "not integration"` — 1481 passed
- `ruff check tradingagents cli tests` — 통과
- 실제 확인 (차단 중, 1회만 실행): `get_index_regimes("2026-12-18")` → KOSPI·KOSDAQ 두 블록 모두 차단 안내 문구. 실제 나간 HTTP 요청 2건 = 로그인 페이지 GET 1건 + 자동으로 따라간 차단 안내 페이지 1건. KOSDAQ 조회는 요청 없이 실패.

## 위험도

- 파급 범위: KRX 를 쓰는 모든 조회(시세·수급·지수) 경로 → 해당
- 변경 주기: 로그인 세션은 #139 이후 안정적 → 해당 없음
- 민감도: 데이터 vendor 연동·자격증명 처리 모듈 → 해당
- → `risk:medium`

## 다음 작업 핸드오프

- #227 은 바뀐 범위(분석일 하루치 상승·하락·보합 종목 수, KRX 2회)로 진행. 실제 확인은 차단이 풀린 뒤 1회.
- FinanceDataReader 의 `StockListing('KRX')`(종목 검색)는 이 세션을 거치지 않아 차단 감지 대상이 아니다.

## 회고

- 제안: `docs/workflow/real-check.md` 에 "외부 vendor 를 여러 번 부르는 측정·스크립트는 실행 전에 호출 수를 적고 한 번만 돈다" 를 넣는다. 지금 KRX 호출 예산은 #221 에픽에만 있어 다른 에픽에는 적용되지 않는다 (mistakes.md 10).
- 바로잡음 (2026-12-19): 위 제안은 실행 단계만 다뤄 부족했다. 원인은 이슈 등록 단계라 #288 (registration.md 초안 점검 11) 로 대체했다.
