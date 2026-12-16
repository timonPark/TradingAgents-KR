# [#252] 등급 → 방향 표를 rating.py 한 곳으로

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/252
- PR: https://github.com/timonPark/TradingAgents-KR/pull/256
- 브랜치: refactor/252-rating-direction
- 작업 기간: 2026-12-16

## 수행한 변경

- `tradingagents/agents/rating.py` — `rating_direction(rating) -> int | None` 추가 (5단계 등급이면 +1/0/-1, 아니면 None). 방향 표 `_DIRECTION` 은 여기에만 둔다
- `tradingagents/backtest.py` — 자체 `_DIRECTION` 삭제. `_score` 는 `rating_direction(rating) or 0`, 에이전트 표의 등급 순서는 `RATINGS_5_TIER`
- `tradingagents/charts.py` — `_RATING_DIRECTION` 삭제, 방향 → up/level/down 표 `_DIRECTION_TONE` 으로 바꿈
- `tradingagents/report_html.py` — 등급 키 `_TONE` 삭제, 방향 키 `_DIRECTION_TONE` 으로 바꿈
- `tests/test_signal_processing.py` — `rating_direction` 테스트 (5단계 각 값, 등급이 아닌 값 → None)

## 설계 결정 변경 사항

- 방향 → 표시값(up/level/down) 두 줄 표는 `charts.py`·`report_html.py` 양쪽에 남겼다. 등급 지식이 아니라 화면 어휘이고, 하나로 합치려면 한쪽이 다른 쪽의 private 이름을 가져와야 해서다. 등급 → 방향 지식은 `rating.py` 한 곳.
- 모르는 값일 때의 기본값(backtest 0, charts `"none"`, report_html `"review"`)은 이슈대로 각 호출처에 그대로 둔다.

## 검증 결과

- 완료 조건 대조
  - 등급 → 방향 표가 `rating.py` 한 곳에만 있음 — `grep -rn "_DIRECTION\b\|_RATING_DIRECTION" tradingagents` → `rating.py` 만, 세 파일의 `_DIRECTION`·`_RATING_DIRECTION`·`_TONE` 없음
  - `rating_direction` 테스트 — 추가 (9개)
  - 기존 테스트 단언 불변 — `tests/` diff 는 import 줄과 새 테스트 추가뿐
- `.venv/bin/pytest -q tests` — 1365 passed, 26 deselected
- `.venv/bin/ruff check tradingagents cli tests` — 통과
- 새 테스트 실패 확인 (구현 뒤에 쓴 테스트라 `docs/workflow/code-review.md` 절차로 확인): `rating.py` 를 scratchpad 에 복사 → `"Underweight": -1` 을 `1` 로 바꾸자 `test_rating_direction_of_each_tier[Underweight--1]` 실패, `.get(rating)` 을 `.get(rating, 0)` 으로 바꾸자 `test_rating_direction_of_non_tier_value_is_none[REVIEW]`·`[]` 실패 → 복사본으로 복원, `cmp` 동일
- 실제 실행 확인 — 외부 의존 없음
- 코드 리뷰 (대화 맥락 없는 서브에이전트)

  | 지적한 도구 | 파일:줄 | 내용 | 판정 | 확인한 것 / 부적합 이유 |
  |---|---|---|---|---|
  | 서브에이전트 | `report_html.py:30`, `charts.py:551` | 완료 조건은 `_TONE` 이 사라진다고 했는데 이름이 남음, 같은 방향→표시값 표가 두 이름으로 두 파일에 | 적합 (이름), 일부 | 사실 확인. `_TONE` → `_DIRECTION_TONE` 으로 바꿔 두 파일 이름 일치. 두 줄 표 자체는 화면 어휘라 남김 (위 설계 결정) |
  | 서브에이전트 | `work_history/` | 작업 이력 파일 없음 | 적합 | §3 위반. 이 파일 추가 |

  동작이 바뀌는 지적 없음. 리뷰가 기본값 세 곳과 등급 순서가 리팩터 전과 같음을 확인.

## 위험도

`risk:low` — 파급 범위(백테스트·차트·HTML 리포트의 방향 표시) 1개. 민감 영역(LLM 어댑터·자격증명·vendor) 아님.

## 다음 작업 핸드오프

- #253 (20b) 분석가 사전조회 공통 틀 — 사용자 지시 후 시작.

## 회고

없음

제기하지 않음:
- work_history 파일을 작업 시작 때 만들지 않고 리뷰가 지적함: 내 실수(§3 대로 했으면 피함). 실수 문제집에 기록
