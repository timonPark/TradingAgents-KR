# [#307] 등록 양식 보강과 GitHub 하위 이슈·의존 관계

- 이슈: https://github.com/timonPark/TradingAgents-KR/issues/307 (에픽 #297)
- PR: https://github.com/timonPark/TradingAgents-KR/pull/323
- 브랜치: docs/307-registration-template
- 작업 기간: 2026-12-21 ~ 2026-12-21

## 진행 이력

- 2026-12-21 13:11 이슈 #307·에픽 #297 읽음. 선행 #301 CLOSED 확인 (본문 `선행:` 줄 기준, 당시 GitHub 관계 없음). 이전 시도 PR #322 는 #307·#309 동시 처리로 바꾸려고 닫힘. worktree `.claude/worktrees/307-registration-template` 만듦
- 2026-12-21 13:11 브레인스토밍: 등록 양식에 이슈 사이 이름을 적을 절이 없고 선행이 본문 글뿐이라 자동 확인이 안 됨. 어긋나는 곳: 초안 점검 5·7 이 적을 자리 없는 것을 요구함 → 양식 절과 연결. 구현 방식: 선행 이유는 새 본문 줄을 두지 않고 "입력과 출력"(산출물 선행)이나 에픽(충돌 선행)에 쓴다. 버린 대안: 본문 `선행:` 줄과 GitHub 관계를 둘 다 유지 (두 곳이 어긋날 수 있음)
- 2026-12-21 13:11 결과 기록. 만들 것: 에픽 양식 두 절, 하위 이슈 양식 두 절, 발행 절차의 관계 명령·확인, 출력 확인 규칙(`result-report.md`), 선행 확인의 `blockedBy` 우선 읽기(`issue-start.md`), 에픽 #297 남은 하위 이슈 관계 걸기. 만들지 않을 것: 이미 등록된 이슈 본문 고치기, #307·#309 사이 선행(의도적 동시 처리), 테스트용 이슈, `CLAUDE.md` 수정. 완료 조건·검증 수단: 조건 1·2 는 `grep -n` 으로 절 제목 확인, 조건 3 은 `gh issue edit 297 --add-sub-issue` 뒤 `gh issue view --json parent,blockedBy` 출력
- 2026-12-21 13:11 지난 기록: `2026-12-16-241-registration.md`(등록 절차 이식), `2026-12-21-301-issue-start.md`(선행 확인 단계), `2026-12-21-312-blocker-rule.md`(자르기 규칙 5). 312 의 "같은 파일만으로 선행 걸지 않음" 을 유지
- 2026-12-21 13:11 계획: 1. registration.md 양식·발행 → 검증: grep 절 제목 / 2. issue-start.md 선행 확인 → 검증: jq 명령을 #307 에 돌려 오류 없음 / 3. result-report.md 출력 확인 → 검증: grep / 4. 에픽 관계 걸기 → 검증: gh issue view 읽기 / 5. ruff·pytest 전체. 판정: 적당 — 완료 조건 셋이 모두 계획 단계와 검증에 대응하고 요구 밖 기능 없음
- 2026-12-21 13:12 `gh issue edit 297 --add-sub-issue 307,309` 실행, 읽어 확인
- 2026-12-21 13:12 문서 세 개 수정 끝, ruff·pytest 전체 통과
- 2026-12-21 13:13 PR #323 올림, 멈춤

| 멈춤 시각 | 이유 | 다시 시작 시각 |
|---|---|---|
| 2026-12-21 13:13 | PR 올리면 멈춤: PR #323 리뷰·머지 승인 대기. PR "사용자 확인 필요" 에 완료 조건 3 해석을 물음 | |

## 수행한 변경

- `docs/workflow/registration.md`
  - 에픽 양식에 "놓치기 쉬운 경우"(다섯 개까지, 각각 맡는 하위 이슈)와 "이러면 실패" 절 추가
  - 하위 이슈 양식에 "입력과 출력"(앞 이슈에서 받는 것, 뒤 이슈가 기대는 것의 이름과 형태)과 "확인 방법"(코드를 읽지 않고 확인하는 법) 절 추가
  - 초안 점검 5(이름 대조)를 "입력과 출력" 절에, 7(놓치기 쉬운 경우)을 에픽 절에 연결
  - 발행: 하위 이슈를 `gh issue create --parent <에픽> --blocked-by A,B` 로 만들고, 6단계로 `gh issue view --json parent,blockedBy`·`--json subIssues` 읽어 확인. 선행을 본문 글(`(#NN 선행)`, `선행:` 줄)로 적지 않음. 이미 만든 이슈의 관계를 바꾸는 `--add-sub-issue`·`--remove-sub-issue`·`--add-blocked-by`·`--remove-blocked-by` 명령 추가
- `docs/workflow/issue-start.md` "선행 확인": `blockedBy` 를 먼저 읽고, 비어 있으면 본문 `선행:` 줄로 대체 (관계를 걸기 전에 등록된 이슈용)
- `docs/workflow/result-report.md`: "출력이 있는지 확인한다" 절 추가 — PR 전에 "입력과 출력" 의 출력을 하나하나 확인하고 기록, 절이 없는 이슈는 "입력과 출력 절 없음"
- GitHub: 에픽 #297 에 #307·#309 를 하위 이슈로 붙임. 선행 관계는 걸지 않음 (#307·#309 는 동시 처리, 에픽 "동시 처리 조건")
- `CLAUDE.md` 는 고치지 않음 (193줄 그대로)

## 설계 결정 변경 사항

- 이슈 본문 "26d 의 선행 확인이 이 값을 읽도록 맞춘다": 관계 없이 등록된 옛 이슈가 있어 본문 `선행:` 줄을 대체 수단으로 남김
- 완료 조건 3 "부모·선행 관계를 실제로 건다": 에픽 #297 의 남은 열린 하위 이슈는 #307·#309 뿐이고 둘은 의도적으로 동시 처리라 선행은 걸 것이 없다. 부모 관계만 걸었다. 이슈 본문의 선행 #301 은 이미 닫혀 있고, "이미 등록된 이슈 고치기" 는 범위 밖이라 #301 을 선행으로 걸지 않음

## 검증 결과

- 완료 조건 1·2: `grep -n "## 놓치기 쉬운 경우\|## 이러면 실패\|## 입력과 출력\|## 확인 방법\|--parent\|--add-sub-issue\|--add-blocked-by" docs/workflow/registration.md` → 90·98·100·123·127·155·164행. 같은 grep 을 `origin/main` 판에 돌리면 0건
- 완료 조건 3: 변경 전 `gh issue view 307 --json parent,blockedBy` → `{"blockedBy":{"nodes":[],"totalCount":0},"parent":null}`, #309 도 같음, `gh issue view 297 --json subIssues` → `{"nodes":[],"totalCount":0}`
  - `gh issue edit 297 --add-sub-issue 307,309` 실행 (2026-12-21 13:12)
  - `gh issue view 307 --json parent,blockedBy` → `blockedBy` totalCount 0, `parent` = `{"number":297,"state":"OPEN","title":"[Epic] Task 26: 공통 하네스 작업 규칙 적용",...}`
  - `gh issue view 309 --json parent,blockedBy` → 같음 (blockedBy 0, parent #297)
  - `gh issue view 297 --json subIssues --jq '.subIssues.nodes[] | "#\(.number) \(.state)"'` → `#307 OPEN`, `#309 OPEN`
- `issue-start.md` 의 jq 명령: `gh issue view 307 --json blockedBy --jq '.blockedBy.nodes[] | "#\(.number) \(.state)"'` → 출력 없음, exit 0. 실제 선행이 걸린 이슈가 없어 `blockedBy` 노드에 `number`·`state` 가 있는지는 직접 보지 못함. 같은 명령 형태를 `subIssues`·`parent` 노드에 돌려 두 필드가 있는 것은 확인함
- 출력 확인 (`result-report.md`): 입력과 출력 절 없음 (이 이슈는 새 양식 전에 등록됨)
- `../../../.venv/bin/ruff check tradingagents cli tests` — All checks passed!
- `../../../.venv/bin/pytest tests -q -p no:cacheprovider` — 1480 passed, 26 deselected (`pyproject.toml` 의 `addopts = -m "not integration"` 이 외부 서비스가 필요한 integration 테스트를 뺌. 문서만 바꾼 이슈라 해당 없음)
- `wc -l CLAUDE.md` — 193 (변경 없음, 상한 200)

## 위험도

risk:low — ① 파급 범위: 이후 이슈 등록과 처리 시작의 선행 확인 방식. ②·③ 해당 없음. 문서만 바뀌어 `git revert` 로 되돌릴 수 있다

## 다음 작업 핸드오프

- #309 는 다른 세션이 동시에 처리 중. 두 PR 이 `docs/workflow/` 같은 파일을 고치면 머지 때 `worktree.md` "충돌" 대로 푼다
- `blockedBy` 노드 필드는 다음에 선행을 실제로 건 이슈를 처리할 때 처음 확인된다

## 회고

없음

제기하지 않음:
- `blockedBy` 필드 모양을 테스트용 이슈 없이 미리 확인할 수단이 없었다: 이슈가 테스트용 이슈를 만들지 않기로 정했고, 다음 선행 이슈에서 바로 드러나므로 따로 제안하지 않음
