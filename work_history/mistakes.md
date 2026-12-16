# 실수 문제집

## 1. zsh 에서 따옴표 없는 글롭 인자를 그대로 넘겼다

- 상황: #227 착수 중 관련 코드 조사 (2026-12-16). 에이전트의 셸은 zsh
- 한 일: `grep -rn "run_cache" tradingagents --include=*.py` 를 따옴표 없이 실행. zsh 가 `*.py` 를 먼저 펼치려다 "no matches found" 로 명령 전체가 실패했다
- 했어야 할 일: 글롭이 든 인자는 따옴표로 감싼다 (`--include='*.py'`)
- 출처: 2026-12-16-242-retrospective.md 회고 (#227 착수 대화)
- 막는 규칙: 없음
