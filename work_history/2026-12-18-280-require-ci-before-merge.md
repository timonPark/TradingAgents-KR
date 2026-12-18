# [#280] 머지 전 CI 통과를 브랜치 보호로 강제

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/280
- PR: https://github.com/timonPark/TradingAgents-KR/pull/281
- 브랜치: chore/280-require-ci-before-merge
- 작업 기간: 2026-12-18

## 수행한 변경

- GitHub 저장소 설정 (파일 아님): main 브랜치 보호 — 필수 CI `ruff (strict, full repo)`, `tests (py3.11)`, `tests (py3.12, Asia/Seoul)`, `tests (py3.13)`, `tests (py3.14)`, `clean-install smoke`. strict·리뷰 필수·관리자 강제는 끔
- `CLAUDE.md` §2 — 머지 전 `gh pr checks <n> --watch` 로 CI 확인, 보호 규칙이 거부한다는 한 줄
- `work_history/mistakes.md` — 9번(CI 끝나기 전 머지)과 "9 막힘" 줄

## 설계 결정 변경 사항

없음 (글 규칙 대신 자동으로 막는 방식은 #279 회고에서 사용자 결정)

## 검증 결과

- 보호 규칙: `gh api repos/timonPark/TradingAgents-KR/branches/main/protection` 이 필수 항목 6개를 돌려줌
- CI 도는 중 머지 상태: PR #281 에서 ruff 만 끝나고 테스트 5개가 도는 동안 `mergeStateStatus` = `BLOCKED` (보호 전 #279 는 같은 상황에서 `UNSTABLE` 이었고 머지됐다). 실제 `gh pr merge` 시도는 승인 없는 머지가 될 수 있어 하지 않았다
- 채점

  | 항목 | 실수 | 바뀐 것 | 판정 | 이유 |
  |---|---|---|---|---|
  | 9 | CI 끝나기 전 머지 (#277, #279) | main 브랜치 보호 필수 CI 6개, CLAUDE.md §2 | 막힘 | CI 가 끝나기 전에는 GitHub 가 `gh pr merge` 를 거부한다 |

- `.venv/bin/ruff check tradingagents cli tests` — 통과 (코드 변경 없음)
- 외부 의존 없음

## 다음 작업 핸드오프

- 에픽 #274 의 마지막 하위 이슈. 머지되면 #274 를 닫을 수 있다.
- 보호 규칙은 main 직접 푸시도 CI 없이는 막는다 (CLAUDE.md §4.6 와 일치).

## 회고

- 제안: 없음
