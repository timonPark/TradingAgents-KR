# [#233] 17e. 종목의 업종 지수 대비 상대강도

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/233
- PR: https://github.com/timonPark/TradingAgents-KR/pull/346
- 브랜치: feat/233-sector-relative-strength
- 작업 기간: 2026-12-21

## 진행 이력

- 2026-12-21 처리 시작. 선행 관계 없음(blockedBy 비어 있음), 에픽 #221 의 하위 이슈.
- 브레인스토밍: 종목의 KRX 업종명(업종 분류 1회)과 같은 이름의 업종 지수를 그 시장의 지수 목록(1회)에서 찾고, 업종 지수 일봉 1회 + 종목 일봉 1회로 20·60거래일 수익률과 차이(%p)를 낸다. 블록 주입은 #228 몫이라 이번엔 문자열을 돌려주는 함수까지.
  - 어긋나는 곳 1: 업종 분류는 시장(KOSPI/KOSDAQ)을 정해야 1회로 끝난다. → 사용자 결정: DART `corp_cls` 로 시장 판별, 모르면 "조회 불가".
  - 어긋나는 곳 2: pykrx `get_index_ohlcv_by_date` 기본값(`name_display=True`)이 지수 이름을 붙이려 `IndexTicker` 를 만들고, 이것이 지수 목록 4회(KRX·KOSPI·KOSDAQ·테마)를 프로세스당 처음 한 번 더 부른다. #226 지수 국면도 실제로는 2회가 아니라 6회. → 사용자 결정: `load_index_ohlcv` 에서 `name_display=False` 로 이번에 함께 막는다.
  - 구현 방식: #227 이 `market_regime.py` 를 동시에 고칠 수 있어 새 모듈 `tradingagents/dataflows/sector_strength.py` 로 분리. 지수 목록은 `IndexTicker`(4회) 대신 pykrx 내부 `전체지수기본정보().fetch(시장)` 1회. 버린 대안: KOSPI 먼저·없으면 KOSDAQ 순서 조회(KOSDAQ 종목은 5회로 예산 초과).
- 만들 것: 업종 → 지수 매핑 함수, 20·60일 수익률 비교 계산·렌더, 실패 시 "조회 불가" 를 돌려주는 조회 함수, 호출 수 테스트, 분석일 이후 데이터 미사용 테스트, GLOSSARY "업종 상대강도".
- 만들지 않을 것: 프롬프트 주입(#228), 업종 지수별 구성종목 조회, 이름이 다른 업종의 수동 대응표.
- 완료 조건·검증 수단: 매핑(유닛 테스트) / KRX 호출 4회 이하(모의 pykrx 호출 수 테스트) / 분석일 이후 미사용(미래 행을 넣은 테스트) / 자격증명 없음·실패 시 "조회 불가"(테스트) / 이름 매칭률(실제 조회 한 번).
- 지난 기록: `2026-12-07-226-index-regime.md` (지수 일봉 로더·실패 문구 패턴·실데이터 확인 방법을 따른다).
- 계획: 1. 매핑 → 검증: 테스트 2. 수익률 비교 → 검증: 테스트 3. 조회 함수·실패 표시 → 검증: 테스트 4. 호출 수 → 검증: 테스트 5. 실제 확인 한 번 → 검증: 출력 기록. 판정: 적당 (완료 조건마다 단계와 확인 수단이 있고, 이슈 밖 기능 없음).
- 2026-12-21 계획 확정 (사용자 답: DART 시장 판별, name_display 함께 막기)

| 멈춤 시각 | 이유 | 다시 시작 시각 |
|---|---|---|

## 수행한 변경

- `tradingagents/dataflows/sector_strength.py` 신규 — `match_sector_index`(업종명 ↔ 지수명, 공백·가운뎃점 무시), `compute_sector_strength`(20·60거래일 수익률, 분석일 이후 행 버림, 두 일봉 중 먼저 끝나는 날에 맞춤), `render_sector_strength`(한국어 블록), `get_sector_relative_strength(ticker, trade_date)`(예외 없이 "조회 불가" 문구).
- `tradingagents/dataflows/vendors/pykrx.py` — `load_index_names(market)`(지수 목록 1회), `load_sector_classifications(date, market)`(업종 분류 1회) 추가. `load_index_ohlcv` 가 `name_display=False` 로 pykrx 를 불러 지수 목록 4회 숨은 조회를 막음(#226 지수 국면에도 적용).
- `tests/test_sector_strength.py` 신규 — 20개.
- `GLOSSARY.md` — "업종 상대강도" 추가.

## 설계 결정 변경 사항

- 시장 판별은 DART `corp_cls`(사용자 결정). KONEX·기타·DART 실패면 "조회 불가".
- 종목 일봉(`load_ohlcv`)은 pykrx 안에서 네이버(`fchart.stock.naver.com`)로 간다. 그래서 새로 더하는 KRX 호출은 3회(업종 분류·지수 목록·업종 지수 일봉), 예산 4회 안.
- 업종 분류는 휴장일엔 비어 오므로 분석일이 휴장일이면 그 전 영업일로 조회.
- 이름이 같은 지수가 여럿이면 목록 순서상 첫 지수. 실제 매칭에서 중복은 보지 못함.

## 검증 결과

- `../../../.venv/bin/pytest tests/test_sector_strength.py` — 20 passed (리뷰 반영 후)
- `../../../.venv/bin/pytest tests` — 1526 passed, 26 deselected (`integration` 마커 기본 제외) (리뷰 반영 후)
- `../../../.venv/bin/ruff check tradingagents cli tests` — 통과
- 새 테스트가 실패할 수 있는지: `pykrx.py` 를 origin/main 판으로 되돌려 `name_display` 두 테스트를 돌리면 2 failed (`assert None is False`), 되돌린 뒤 통과.
- 실제 확인 (2026-12-21, 한 번 실행, 스크립트 scratchpad `real_check_233.py`, `.env` 의 KRX·DART 계정, 분석일 2026-12-18):
  - 005930: 업종 '전기·전자' → 업종 지수 '전기전자' (1013). 20일 종목 -1.7% / 업종 +5.7% (7.4%p 약함), 60일 종목 -35.3% / 업종 -32.8% (2.6%p 약함). 소요 5.4초 (KRX 로그인 포함).
  - 이름 매칭률: KOSPI 업종 26개 중 22개, 종목 934개 중 823개(88%). 안 맞는 업종: 기타금융(97)·기타제조(8)·은행(4)·농업 임업 및 어업(2). KOSDAQ 업종 24개 중 21개, 종목 1838개 중 1830개(100%). 안 맞는 업종: 전기·가스·수도(3)·부동산(3)·농업 임업 및 어업(2).
  - HTTP 요청 수: KRX `getJsonData` 5회 (005930 경로 3 + 매칭률용 KOSDAQ 표 2), KRX 로그인 3회(프로세스당 한 번), DART 2회, 네이버 1회. 지수 목록 4회 숨은 조회는 나오지 않음.
  - 원본과 대조: 수익률 값을 다른 출처와 대조하지는 않음 (확인 안 함). 추가 KRX 호출을 피했다.
  - 리뷰 반영(거래정지 날짜 맞춤·빈 분류 문구·"비슷함" 표기) 뒤에는 실제 조회를 다시 하지 않음 (KRX 반복 조회 금지). 바뀐 부분은 유닛 테스트로만 확인.

**리뷰 실행**

| 리뷰 도구 | 모델 | 걸린 시간 |
|---|---|---|
| 서브에이전트 | Claude Opus | 2분 |

**지적 검증**

| 지적한 도구 | 파일:줄 | 내용 | 판정 | 확인한 것 / 부적합 이유 |
|---|---|---|---|---|
| 서브에이전트 | `tests/test_sector_strength.py` 호출 수 테스트 | pykrx 공개 함수만 모의해 안쪽 숨은 조회를 못 셈 | 적합 | KRX 웹 조회 층(`pykrx.website.krx.*`, `전체지수기본정보.fetch`)을 모의하고 `IndexTicker` 싱글턴을 비움. `name_display` 기본값으로 되돌리면 이 테스트가 실패함 확인(숨은 `IndexTicker` 가 돌아 조회 불가 문구) |
| 서브에이전트 | `sector_strength.py` 분류 조회 | 장 시작 전 빈 표가 "종목 없음" 으로 잘못 표시 | 적합 | pykrx `stock_api.py:1684` 확인. `test_an_empty_classification_is_reported_as_empty` 구현 전 실패 확인 |
| 서브에이전트 | `tests/test_sector_strength.py` | 휴장일 분류 날짜 테스트 없음 | 적합 | `test_a_holiday_is_classified_on_the_previous_trading_day` 추가, 호출 수 테스트에 분류 날짜 단언 추가. 동작은 이미 있어 처음부터 통과 (기존 동작 고정) |
| 서브에이전트 | `sector_strength.py` 수익률 | 기간 중간 거래정지면 비교 기간이 어긋남 | 적합 | 두 일봉을 날짜로 맞춰 공통 날만 씀. `test_a_halt_inside_the_window_does_not_stretch_the_stock_period` 구현 전 실패 확인 |
| 서브에이전트 | `sector_strength.py` 시장 판별 | DART 를 따로 한 번 더 부름 | 부적합 | DART 는 KRX 예산 밖이고, `context._identity` 캐시를 쓰려면 `dataflows` 가 `agents` 를 가져와 계층이 거꾸로 됨 |
| 서브에이전트 | `sector_strength.py` 실패 문구 | #226 "조회 실패" 와 표기가 다름 | 부적합 | 이슈 완료 조건이 "조회 불가" 를 요구. `failures.py` 는 둘 다 판정하지 않음. #228 이 합칠 때 정할 일로 핸드오프 |
| 서브에이전트 | `sector_strength.py` 반환 모양 | #228 이 상위 제목 수준만 정하면 됨 | 부적합 | 이 브랜치에서 고칠 것 없음 (리뷰어도 같은 결론) |
| 서브에이전트 | `sector_strength.py` 렌더 | 차이 0 이 "0.0%p 강함" | 적합 | 반올림 0.0 이면 "업종과 비슷함". `test_an_even_return_reads_as_similar` 구현 전 실패 확인 |
| 서브에이전트 | `vendors/pykrx.py` 지수 목록 | pykrx 내부 클래스·열 이름 의존 | 적합 | docstring 에 의존과 기준 버전(1.0.51) 기록. 코드 동작 변경 없음 |
| 서브에이전트 | `sector_strength.py:6` | docstring 이 종목 일봉을 KRX 로 셈 | 적합 | 네이버로 간다고 고침 |

## 다음 작업 핸드오프

- #228: `get_sector_relative_strength(ticker, trade_date) -> str` 를 `get_index_regimes` 와 함께 붙인다. 둘 다 `### ` 소제목으로 시작하므로 "시장 국면" 상위 제목 수준을 #228 에서 정한다. 실패 표기가 #226 `[… 조회 실패: …]`, #233 `[… 조회 불가: …]` 로 다르다. 합칠 때 통일할지 정한다.
- #226 지수 국면도 이번 `name_display=False` 로 실제 KRX 호출이 6회에서 2회로 준다 (같은 프로세스에서 처음 한 번 나가던 지수 목록 4회).
- 이름 매칭이 안 되는 업종: KOSPI 기타금융(97종목)·기타제조·은행·농업 임업 및 어업, KOSDAQ 전기·가스·수도·부동산·농업 임업 및 어업. 지수 목록은 현재 이름이라 KRX 가 업종명을 바꾸기 전 날짜로 백테스트하면 매칭이 줄 수 있다 (누수는 아님).
- 분석 1회에 DART 기업정보 1회가 늘어난다 (identity 해석과 별도).

## 회고

- 작업 환경 제안: 에픽 본문의 "KRX 호출 예산" 은 pykrx 공개 함수 수로 세기 쉬운데, 공개 함수 안에서 숨은 조회가 나가는 경우(`name_display` 의 지수 목록 4회)를 놓친다. `real-check.md` 에 "외부 호출 수는 HTTP 요청 수로 잰다" 한 줄을 더하는 것을 제안한다.
- 제기하지 않음: 없음.
