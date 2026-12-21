# 결과 보고와 PR 전 검사

검사 결과를 말할 때 이번에 돌린 것과 기록에 있던 예전 결과가 섞이면, 사용자는 지금 코드가 통과하는지 알 수 없습니다. 이 문서는 결과를 보고하는 규칙과 PR 전에 돌리는 검사를 정합니다. 공통 하네스(`timonPark/issue-harness`)의 결과 보고 규칙을 이 저장소에 맞춰 옮겼습니다 (#300).

## 지금 돌린 것만 말한다

- 사용자에게 결과를 말할 때는 이번에 돌린 것만 말합니다.
- `work_history/`·PR·이슈 같은 기록에서 가져온 결과는 "기록에 따르면 (날짜)" 로 구분합니다.
- 다시 돌리지 않은 것은 "다시 돌리지 않음" 이라고 말합니다. 통과했다고 짐작해 쓰지 않습니다.
- PR 본문과 `work_history/` "검증 결과" 의 근거에는 이번에 실제로 얻은 결과만 넣습니다. 돌린 명령과 출력의 요약 줄(예: `N passed, M deselected`)을 그대로 적습니다.

## PR 전 전체 검사

커밋 전에는 바꾼 영역의 테스트만 돌려도 되지만(`CLAUDE.md` §4.3), PR 을 올리기 전에는 아래 둘을 전체로 돌립니다. 전체 `pytest tests` 는 약 20초입니다.

```bash
.venv/bin/ruff check tradingagents cli tests
.venv/bin/pytest tests
```

worktree 안에서는 `../../../.venv/bin/` 을 붙입니다 ([`worktree.md`](worktree.md)).

## 출력이 있는지 확인한다

이슈 본문에 "입력과 출력" 절이 있으면, PR 을 올리기 전에 거기 적힌 출력이 하나하나 실제로 있는지 확인합니다. 뒤 이슈가 그 이름과 형태에 기대기 때문입니다 ([`registration.md`](registration.md) 하위 이슈 양식, #307).

- 출력마다 있는지 보여 주는 명령(`grep -n`, `ls`, 호출 한 번)을 돌리고, 명령과 결과를 `work_history/` "검증 결과" 에 적습니다.
- 이름이나 형태가 이슈에 쓴 것과 다르면 이슈에 맞춰 고치거나, 바꾼 이유를 PR 본문과 기록에 쓰고 뒤 이슈에 댓글로 알립니다.
- 그 절이 없는 이슈는 "입력과 출력 절 없음" 으로 적고 넘어갑니다.

## skipped·deselected 는 통과가 아니다

pytest 가 `skipped` 나 `deselected` 로 빼 둔 테스트는 돌지 않았으므로 통과가 아닙니다.

- 개수와 이유를 기록합니다. 예: `26 deselected` — `pyproject.toml` 의 `addopts = -m "not integration"` 이 외부 서비스가 필요한 `integration` 테스트를 뺀다. skip 이유는 `-ra` 출력의 `SKIPPED [...]` 줄에 나옵니다.
- 이번 변경에 걸린 테스트가 빠졌으면, 필요한 것(자격증명, `-m integration` 등)을 갖춰 다시 돌리거나 "확인 안 함" 으로 적습니다.
- 빠진 테스트가 외부 의존 기능을 다루면, 실제 실행 확인 규칙([`real-check.md`](real-check.md))도 따릅니다.

## 지우거나 이름을 바꿨으면 옛 이름을 찾는다

파일·함수·용어를 지우거나 이름을 바꿨으면 문서에 남은 옛 이름을 찾아 고칩니다.

```bash
grep -rn "<옛 이름>" CLAUDE.md docs/ GLOSSARY.md
```

- 결과가 지금도 있는 것을 가리키게 고칩니다. `work_history/` 의 지난 기록은 당시 사실이므로 고치지 않습니다.
