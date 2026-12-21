# [#304] 커밋·PR 본문 양식과 이슈 닫기 규칙

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/304 (에픽 #297)
- PR: https://github.com/timonPark/TradingAgents-KR/pull/321
- 브랜치: docs/304-commit-pr-format
- 작업 기간: 2026-12-21 ~ 2026-12-21

## 수행한 변경

- `CLAUDE.md` §2: "PR 설명 템플릿" 5줄을 2줄로 교체. 하위 이슈만 닫고 에픽은 참조, `## 변경`(첫 줄 화면 변화 / "화면 변화 없음") · `## 근거` · `## 지금 머지하면 생기는 위험`(§4.8 근거) · `code_artifact.md` 와 달라진 지점, 묶음 PR 은 close 계열 키워드 금지(백틱 안도), 리뷰 서버 명령과 화면 변화 보고
- `CLAUDE.md` §4.2: 커밋 본문 "왜" 줄을 세 부분(변경·근거·위험) 구성으로 교체, 기록 파일만 바꾸는 커밋은 제목만
- `docs/workflow/commit-pr.md` 신규: 커밋 예시, PR 본문 양식, 이슈 닫기 규칙(#295·#87 사례), 화면 변화 보고, 리뷰 서버 사용법
- `scripts/review-server.sh` 신규: `start` / `stop`. API 는 원래 폴더 `.venv` 의 `python -m uvicorn api.main:app --port 8000` 을 실행 트리에서 띄우고 PID 를 그 트리의 git 디렉터리(`.git/worktrees/<이름>/review-server/`)에 적어 그 PID 만 끈다. 웹은 `astro dev --background --port 4321` / `astro dev stop`

## 설계 결정 변경 사항

- 이슈 완료 조건 3 "PR 템플릿과 커밋 규칙에 세 부분 구성과 '화면 변화 없음' 줄" 을 두 곳 모두에 넣는 것으로 읽어, 커밋 본문 "변경" 에도 화면 변화 / "화면 변화 없음" 을 넣었다. 이슈 "내용" 의 커밋 항목에는 화면 언급이 없다.
- 웹 서버를 PID 로 추적하려 했으나 Astro 7 은 터미널이 아닌 곳에서 `astro dev` 를 실행하면 스스로 백그라운드로 떨어져(처음 PID 78020 은 바로 사라지고 PID 78027 이 `--json` 으로 다시 뜸) PID 파일로 끌 수 없었다. 그래서 웹은 Astro 자체 백그라운드 모드와 `astro dev stop`(프로젝트 `web/.astro/` 잠금 파일 기반, worktree 마다 따로)으로 켜고 끈다. 이름·포트로 찾아 죽이지 않는다는 이슈 조건은 지킨다.
- `code_artifact.md` 와 달라진 지점: 없음 (작업 규칙 문서만 바꿈).

## 검증 결과

외부 의존 없음 (문서와 로컬 서버 스크립트). 아래는 이 worktree 에서 2026-12-21 실제로 돌린 결과.

- 완료 조건 1: `grep -n "상위 이슈 번호" CLAUDE.md` → 출력 없음, 종료 코드 1
- 완료 조건 2·3: `grep -n "하위 이슈만 닫고\|백틱 안도\|화면 변화 없음\|세 부분\|review-server" CLAUDE.md` → 39행(PR 본문: 하위 이슈만 닫고 에픽 참조, 세 절, "화면 변화 없음", 묶음 PR close 키워드 금지), 40행(리뷰 서버 명령, "화면 변화 없음" 보고), 100행(커밋 본문 세 부분, "화면 변화 없음")
- 완료 조건 4: 리뷰 서버 명령으로 실제로 켜고 끔
  - `web/node_modules` 없을 때 `scripts/review-server.sh start` → "web/node_modules 가 없습니다. 먼저 '(cd web && npm ci)' 를 실행하세요 (worktree 마다 한 번)." 종료 코드 1. 이어서 worktree 안에서 `(cd web && npm ci)` 실행
  - `scripts/review-server.sh start` → "리뷰 서버를 켰습니다 (…/.claude/worktrees/304-commit-pr-format)", 종료 코드 0
  - `curl http://127.0.0.1:8000/api/health` → `{"status":"ok"}`, `curl http://localhost:4321/` → HTTP 200, `astro dev status` → "Dev server running at http://localhost:4321 (pid 78878, uptime 1s, background)"
  - 켜진 상태에서 다시 `start` → "이미 켜져 있습니다…" 종료 코드 1
  - `scripts/review-server.sh stop` → "API 를 껐습니다 (PID 78875)", "Stopped dev server (pid 78878).", 종료 코드 0
  - 끈 뒤 `curl` 두 개 모두 "Couldn't connect to server" (종료 코드 7). 다시 `stop` → 종료 코드 0 (할 일 없음)
  - API 가 worktree 코드로 도는지: `../../../.venv/bin/python -c "import api,tradingagents; …"` 를 worktree 에서 실행 → 두 경로 모두 `.claude/worktrees/304-commit-pr-format/` 아래
- `wc -l CLAUDE.md` → 188 (변경 전 191, `@` 가져오기·`.claude/rules/` 없음)
- 옛 문구 grep: `grep -rn --include='*.md' -e "상위 이슈 번호" -e "PR 설명 템플릿" -e '본문에 "왜"' .` (work_history·node_modules 제외) → `docs/workflow/commit-pr.md` 의 커밋 예시 한 줄만 (완료 조건 grep 을 예로 든 것)
- `../../../.venv/bin/ruff check tradingagents cli tests` — All checks passed!
- `../../../.venv/bin/pytest tests -q -p no:cacheprovider` — 1480 passed, 26 deselected (pyproject `-m "not integration"`, 문서·스크립트만 바꾼 이슈라 해당 없음), skipped 0

## 위험도

risk:low — ① 파급 범위: 이후 모든 커밋·PR 본문 작성 방식. ②·③ 해당 없음 (실행 코드·자격증명·vendor 미변경). 문서와 새 스크립트라 `git revert` 로 되돌릴 수 있다.

## 다음 작업 핸드오프

- PID 추적 방식으로 시험할 때 Astro 가 스스로 띄운 프로세스(PID 78027)와 그때의 API(PID 78019)는 각각 `astro dev stop` 과 스크립트 `stop`(PID 파일)으로 껐다. 남은 서버 없음.
- 에픽 #297 의 다른 하위 이슈와 `CLAUDE.md` §2 가 겹칠 수 있다(26e 의 "다음 이슈로 넘어갑니다" 줄, 26k 의 에픽 마지막 줄). 이 이슈는 39·40행과 §4.2 한 줄만 바꿨다.

## 회고

- 제안: `docs/workflow/worktree.md` "검사와 실행" 에 worktree 의 `web/node_modules` 가 없다는 점과 리뷰 서버 문서 링크를 더하면, 웹을 만지는 이슈가 worktree 에서 처음 막히는 지점을 줄일 수 있다. 제기하지 않음 (#298 문서 범위라 이 이슈에서 고치지 않음).

## 머지 충돌 해결 (2026-12-21)

- #320·#313 머지 뒤 `CLAUDE.md` §2 에서 충돌. 이 PR 은 PR 템플릿 5줄을 새 양식 1줄과 리뷰 서버 1줄로 바꿨고, main 은 그 아래 두 줄을 "PR 을 올리면 멈춤"(#320) 과 에픽 닫기 규칙(#313) 으로 바꿨다
- 해결: `git merge origin/main`. 이 PR 의 PR 양식·리뷰 서버 두 줄과 main 의 "PR 을 올리면 멈춤"·에픽 닫기 두 줄을 모두 살리고, 옛 템플릿 5줄과 옛 두 줄은 뺐다
- 해결 뒤 검사: `ruff` 통과, `pytest tests` 1480 passed, 26 deselected (`-m "not integration"`). `CLAUDE.md` 193줄
