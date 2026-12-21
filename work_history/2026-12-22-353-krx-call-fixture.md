# [#353] 28a. KRX 호출 수 세기를 테스트 fixture 하나로

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/353
- PR: https://github.com/timonPark/TradingAgents-KR/pull/354
- 브랜치: refactor/353-krx-call-fixture
- 작업 기간: 2026-12-22

## 진행 이력

- 2026-12-22 선행 없음 (에픽 #352 의 유일한 하위 이슈). `origin/main`(573492d) 에서 worktree 생성.
- 브레인스토밍: 호출 수 테스트 두 곳(시장 국면 블록·업종 상대강도)이 로그인 건너뛰기·`IndexTicker` 캐시 비우기·웹 조회 층 5곳 모의를 각자 하고, 시장 폭 테스트는 공개 함수 `pykrx.stock.get_market_ohlcv_by_ticker` 를 셈. pykrx 공개 함수는 `krx.get_market_ohlcv_by_ticker(date, market)` 를 같은 인자로 부르므로(휴장일·`alternative` 일 때만 한 번 더) 시장 폭 테스트는 웹 조회 층의 `side_effect` 로 바꾸면 `calls` 단언을 그대로 둘 수 있음.
- 구현 방식: fixture `krx_web` 이 MagicMock 5개를 dict 로 돌려준다 (키 `index_ohlcv`·`tickers`·`classifications`·`index_list`·`portfolio`). 시장 국면 테스트가 이미 같은 dict 모양으로 `calls == {...}` 를 단언하므로 그대로 이어진다. 버린 대안: 호출 수 합계를 내주는 helper 클래스 (한 곳에서만 쓰는 추상화).
- 만들 것: `tests/conftest.py` 의 `krx_web`, 세 호출 수 테스트의 사용, `real-check.md` 한 줄. 만들지 않을 것: 로그인만 건너뛰는 테스트의 `nullcontext` 정리, 시장 폭 파일의 호출 수 외 테스트(휴장일·실패 표시)의 공개 함수 모의 변경, 제품 코드 변경.
- 검증 수단: 세 파일 pytest, grep, fixture 누락 실험, 전체 pytest 통과 수 비교. 빠진 수단 없음.
- 지난 기록: `2026-12-21-233-sector-relative-strength.md`, `2026-12-22-349-http-call-count.md` (웹 조회 층을 세는 규칙과 근거).
- 계획: 1. fixture → 검증: 세 파일 통과 2. 두 테스트 전환 → 검증: 단언 그대로 통과 3. 시장 폭 전환 → 검증: 2회 통과 4. 누락 실험 → 검증: 실패 출력 5. real-check.md → 검증: grep 6. ruff·전체 pytest. 판정: 적당 (완료 조건마다 단계가 있고 요구 밖 추상화 없음).
- 2026-12-22 사용자 계획 확인 ("네") 후 구현. 기록 파일은 구현 뒤에 만듦 (실수 25).
- 2026-12-22 코드 리뷰 지적 2건 반영 (업종 상대강도 합계를 모의 전체로, fixture docstring·real-check.md 보강).

| 멈춤 시각 | 이유 | 다시 시작 시각 |
|---|---|---|

## 수행한 변경

- `tests/conftest.py` — `krx_web` fixture 추가: KRX 로그인 건너뛰기, `IndexTicker._instance` 비우기, pykrx 웹 조회 층 5곳을 MagicMock 으로 바꿔 dict 로 돌려줌.
- `tests/test_market_regime_block.py` — 호출 수 테스트가 `krx_web` 사용. 직접 하던 준비와 `nullcontext` import 제거.
- `tests/test_sector_strength.py` — 호출 수 테스트가 `krx_web` 사용, 호출 수 합계를 fixture 모의 전체로 셈 (값 3 그대로).
- `tests/test_market_breadth.py` — 호출 수 테스트가 공개 함수 대신 `krx_web["tickers"]` 에서 셈, 웹 조회 층 전체 호출 2회 단언 추가.
- `docs/workflow/real-check.md` — "호출 수 테스트" 예시를 `krx_web` fixture 로, 모의 전체를 더해 세고 새 웹 조회 함수는 fixture 목록에 더한다는 안내.
- `work_history/mistakes.md` — 24·25번 추가.

## 설계 결정 변경 사항

없음

## 검증 결과

- 시작 전 전체: `../../../.venv/bin/pytest tests` → 1541 passed, 26 deselected. 작업 뒤 같은 명령 → 1541 passed, 26 deselected.
- `../../../.venv/bin/pytest tests/test_market_regime_block.py tests/test_sector_strength.py tests/test_market_breadth.py` → 35 passed.
- `../../../.venv/bin/ruff check tradingagents cli tests` → All checks passed.
- `grep -rn "pykrx.website.krx\|IndexTicker" tests/` → `tests/conftest.py` 만 (작업 전: 두 테스트 파일에 `pykrx.website.krx` 11곳·`IndexTicker` 5줄 — 이슈 본문의 "2곳" 은 import·setattr 쌍 기준).
- fixture 누락 실험: `krx_web` 의 모의 루프에서 `index_list`(`전체지수기본정보.fetch`)만 빼고 `pytest tests/test_market_regime_block.py -k seven` → 1 failed. 실패 줄 `assert '조회 실패' not in ...`, 내용 `[업종 상대강도 조회 실패: No market data for 'KOSPI 지수 목록': ConnectionError: ... test tried to reach the network: ('data.krx.co.kr', 80, ...)]`. scratchpad 사본으로 원복 → 1 passed. (첫 시도는 dict 키까지 지워 `KeyError: 'index_list'` 로 실패해 의미 없는 실험이라 다시 함.)
- 리뷰 반영 뒤 같은 명령: 전체 1541 passed, 26 deselected / ruff All checks passed.
- 외부 의존 없음 (테스트만, KRX 호출 0회).

**리뷰 실행**

| 리뷰 도구 | 모델 | 걸린 시간 |
|---|---|---|
| 서브에이전트 (general-purpose) | Claude Opus 5.5 | 약 1분 10초 |

**지적 검증**

| 지적한 도구 | 파일:줄 | 내용 | 판정 | 확인한 것 / 부적합 이유 |
|---|---|---|---|---|
| 서브에이전트 | `tests/test_sector_strength.py:170` | 합계가 모의 4개만 더해 fixture 가 새로 모의한 `tickers` 요청을 세지 않음 | 적합 | 코드에서 확인. `sum(... krx_web.values()) == 3` 으로 바꿈. `sector_strength.py` 에 `get_market_ohlcv_by_ticker` 호출 한 줄을 잠시 넣자 `assert 4 == 3` (`test_sector_strength.py:174`) 로 실패, scratchpad 사본으로 원복·`cmp` 동일 확인 후 통과 |
| 서브에이전트 | `tests/conftest.py:152` | docstring 이 "목록에 있는 함수는 MagicMock 이 받아 줌" 을 말하지 않음 | 적합 | docstring 에 모의 전체를 더해 센다는 줄 추가 |
| 서브에이전트 | `docs/workflow/real-check.md:31` | 새 웹 조회 함수를 어디에 더하는지·합계 세는 법 안내 없음 | 적합 | 한 문장 추가 (이슈가 요구한 "fixture 를 쓴다" 줄의 보강) |
| 서브에이전트 | `tests/conftest.py:162` | `StockTicker` 싱글턴은 비우지 않음 | 부적합 | 지금 호출 수 테스트 경로가 쓰지 않아 범위 밖. 핸드오프에 적음 |
| 서브에이전트 | `work_history/...:8` | 진행 이력 절이 파일 앞에 있음 | 부적합 | `docs/workflow/issue-start.md` "기록 위치" 가 "수행한 변경 앞" 에 두라고 정함 |

## 다음 작업 핸드오프

- 범위 밖: `test_market_breadth.py` 의 휴장일·실패 표시 테스트는 여전히 공개 함수 `pykrx.stock.get_market_ohlcv_by_ticker` 를 모의 (호출 수 테스트가 아님). 로그인만 건너뛰는 `nullcontext` 는 여러 파일에 남음 (이슈 범위 밖).
- 범위 밖: pykrx `StockTicker` 싱글턴(`상장종목검색`·`상폐종목검색`)은 `krx_web` 이 비우지도 모의하지도 않음. 이를 쓰는 KRX 기능의 호출 수 테스트가 생기면 fixture 에 더한다.

## 회고

없음

제기하지 않음:
- 업종 상대강도 합계를 모의 일부로 센 일 (실수 24) — 이 PR 의 fixture docstring·`real-check.md` 보강으로 이미 막힘.
- 기록 파일을 구현 뒤에 만든 일 (실수 25) — 문서(`issue-start.md` 2단계)대로 했으면 피할 수 있던 내 실수. 2번과 되풀이되지만 규칙은 이미 있다.
