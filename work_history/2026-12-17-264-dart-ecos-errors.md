# [#264] DART·ECOS 가 수집 실패를 예외로 올리기

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/264
- PR: https://github.com/timonPark/TradingAgents-KR/pull/271
- 브랜치: refactor/264-dart-ecos-errors
- 작업 기간: 2026-12-17

## 수행한 변경

- `tradingagents/dataflows/vendors/dart.py`
  - `_dart()` 초기화 실패(키 없음·OpenDartReader 미설치)를 `RuntimeError` → `VendorNotConfiguredError`
  - 9개 함수의 `_dart()` 를 감싸던 `[DART 조회 실패: …]` 반환 삭제 (예외가 그대로 올라감)
  - `[지분변동 조회 실패]`·`[지분변동 포맷 실패]`·`[공시 목록 조회 실패]`(2)·`[CB 공시 포맷 실패]`·`[DART 공시 목록 조회 실패]`·`[사업의 개요 조회 실패]` 반환 → 같은 문구(괄호 없이)의 `VendorUnavailableError`
  - 정상 빈 결과("…없습니다"), `get_fundamentals` 의 부분 실패 줄, `get_company_profile` 의 fail-open 은 그대로
  - 모듈·함수 docstring 의 실패 설명 갱신
- `tradingagents/dataflows/vendors/ecos.py` — 키 없음 `EcosNotConfiguredError` 는 그대로 올리고, 조회·응답 형식·ECOS 에러 코드 실패 → `VendorUnavailableError("ECOS 조회 실패: …")`, 날짜 형식·모르는 지표 → `ValueError`. docstring 에 Raises
- `tests/test_dart_vendor.py`, `tests/test_ecos_vendor.py` — 옛 실패 문구를 검사하던 11개 단언을 예외 검사로 (이슈가 허용한 변경)
- `tests/test_dart_ecos_failure_paths.py` 신규 (5개) — 사전조회(`safe_invoke`) → 툴 → 라우터 → vendor 경로
- `GLOSSARY.md` — 우선주 DART 조회 결과 표기 갱신

## 설계 결정 변경 사항

- **완료 조건 2 의 문구와 실제가 다르다.** 이슈는 "DART 가 실패하면 `[prefetch failed`" 라고 적었지만, 라우터 규칙(바꾸지 않음)상 `VendorUnavailableError` 는 필수 카테고리여도 `DATA_UNAVAILABLE: …` 이 된다. `[prefetch failed: VendorNotConfiguredError …]` 는 DART **키 없음** 일 때만. 분석이 멈추지 않는 것은 같다. 이슈 등록 때 라우터의 `VendorUnavailableError` 처리를 잘못 읽고 쓴 문구.
- ECOS 의 날짜 형식·모르는 지표는 `VendorUnavailableError` 가 아니라 `ValueError` (입력 오류라서). 라우터의 일반 예외 분기가 선택 카테고리 `DATA_UNAVAILABLE` 로 바꾼다. 뉴스 분석가는 고정 지표 목록만 쓴다.
- 분석가·차트에 가는 DART 조회 실패 문구가 한국어 `[… 조회 실패 …]` 에서 영어 머리말 `DATA_UNAVAILABLE: no configured vendor could serve …` 로 바뀐다. 차트 빈칸 사유에 첫 줄이 보인다 (§4.1). 차트가 실패를 읽는 방식은 #265 범위.

## 검증 결과

- 완료 조건 대조
  - DART·ECOS 가 조회·포맷 실패 문자열을 돌려주지 않고 예외, 정상 빈 결과는 그대로 — vendor 테스트, `test_dart_empty_result_is_still_normal_text`
  - ECOS 키 없음·조회 실패 → 거시 지표에 `DATA_UNAVAILABLE` / DART 키 없음 → `[prefetch failed`, DART 조회 실패 → `DATA_UNAVAILABLE` (위 설계 결정), 분석 멈추지 않음 — `test_dart_ecos_failure_paths.py`
  - 실제 DART·ECOS 정상·키 없음 — 아래
- **실제 DART·ECOS 전후 비교 (같은 스크립트, main 은 별도 worktree):** 005930 · 2026-11-04, 분석가 사전조회와 같은 `safe_invoke` 로 재무상태표·최근 공시·회사 개요·기준금리
  - 키 있음: 넷 다 main 과 **동일**
  - 키 없음: DART 3개 `[DART 조회 실패: DART_API_KEY …]` → `[prefetch failed: VendorNotConfiguredError: DART_API_KEY …]`, 기준금리 `[ECOS 조회 실패: ECOS_API_KEY …]` → `DATA_UNAVAILABLE: optional macro_data could not be retrieved (ECOS_API_KEY …)`. 멈추지 않음
- 일부러 깨기: `ecos.py` 를 main 판으로 → ECOS 실패 경로 테스트 2개 실패, `dart.py` 를 main 판으로 → DART 실패 경로 테스트 2개 실패 (복원·`cmp` 동일)
- `.venv/bin/pytest -q tests` — 1406 passed, 26 deselected
- `.venv/bin/ruff check tradingagents cli tests api` — 통과
- 코드 리뷰 (대화 맥락 없는 서브에이전트, 실제 호출 금지 지시)

  | 지적한 도구 | 파일:줄 | 내용 | 판정 | 확인한 것 / 부적합 이유 |
  |---|---|---|---|---|
  | 서브에이전트 | `tests/test_dart_ecos_failure_paths.py:7-13` | ruff I001 실패 | 적합 | 새 테스트 파일을 만든 뒤 ruff 를 다시 돌리지 않았다. `--fix` 로 고치고 통과 확인 |
  | 서브에이전트 | 이슈 완료 조건 2 | DART 조회 실패는 `[prefetch failed` 가 아니라 `DATA_UNAVAILABLE` | 적합 (기록) | 코드는 라우터 규칙대로 맞고 조건 문구가 틀림. 설계 결정·PR 에 기록, 사용자 확인 필요 |
  | 서브에이전트 | `ecos.py:223-228` | 입력 오류가 `ValueError` | 적합 (기록) | 동작상 차이 없음 (라우터가 `DATA_UNAVAILABLE`). 설계 결정에 기록 |
  | 서브에이전트 | `GLOSSARY.md:14` | 우선주 "조회 실패" 표기가 낡음 | 적합 | 공시는 `DATA_UNAVAILABLE`, 재무는 "조회된 … 없습니다" 로 |
  | 서브에이전트 | `charts.py:962-966` | 영어 `DATA_UNAVAILABLE` 문구가 차트 빈칸 사유로 | 부적합 (범위 밖) | 차트의 실패 읽기는 #265. 설계 결정에 기록 |
  | 서브에이전트 | 그 밖 | 라우터를 거치지 않는 호출처·남은 실패 문자열·빈 결과 오분류·하류 문구 의존·캐시 | 지적 없음 | 리뷰어가 grep 으로 확인 |

## 위험도

`risk:high` — ① 파급 범위: 재무·뉴스 분석가 프롬프트와 리포트 차트가 받는 실패 문구 ② 변경 주기: Task 5·7 이후 오래 안정적이던 vendor 코드 ③ 민감도: DART·ECOS 자격증명(키 없음 경로)을 다루는 데이터 vendor 연동.

## 다음 작업 핸드오프

- #265 (21e) — 판정 함수. 이제 DART·ECOS 실패는 `DATA_UNAVAILABLE`/`[prefetch failed` 로만 온다. 영어 `DATA_UNAVAILABLE` 문구가 차트 빈칸 사유에 그대로 보이는 점을 함께 볼 것.
- 범위 밖 발견: `dart._fetch_finstate` 가 호출 실패를 삼켜 재무제표 실패가 "조회된 … 없습니다" 로 보인다 (원래부터).

## 회고

- 새 테스트 파일을 더한 뒤 ruff 를 다시 돌리지 않고 커밋했다. 리뷰가 잡았다. 커밋 직전 검사는 마지막 파일 변경 뒤에 돌린다 — 새 규칙 제안은 하지 않음 (§4.3 이 이미 "커밋 전 ruff").
- 이슈 등록 때 라우터 동작을 확인하지 않고 완료 조건 문구를 썼다.

제기하지 않음:
- 둘 다 이미 있는 규칙(§4.3 커밋 전 ruff, 등록 절차의 조사 단계)로 막히는 일.
