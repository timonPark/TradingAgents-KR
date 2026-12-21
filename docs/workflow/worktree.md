# 이슈 worktree

이슈 하나는 저장소 안 `.claude/worktrees/` 아래의 그 이슈만의 git worktree 에서 처리합니다. Claude 세션 여러 개가 동시에 이슈를 처리해도 서로의 브랜치를 바꾸거나 파일이 섞이지 않게 하기 위해서입니다. 공통 하네스(`timonPark/issue-harness`)의 worktree 규칙을 이 저장소에 맞춰 옮겼습니다 (#298). 저장소 옆 폴더가 아니라 저장소 안에 두는 것은, 옆 폴더가 세션 작업 폴더 밖이라 파일을 고칠 때마다 권한 확인이 뜨기 때문입니다 (사용자 결정, 2026-12-21).

## 만들기

```bash
git fetch origin
git worktree add -b {type}/{이슈 번호}-{slug} .claude/worktrees/{이슈 번호}-{slug} origin/main
cd .claude/worktrees/{이슈 번호}-{slug}
```

- 브랜치 이름은 `CLAUDE.md` §2 규칙 그대로이고, 폴더 이름은 브랜치에서 type 을 뺀 것입니다.
- 이 이슈의 worktree 가 이미 있으면(`git worktree list`) 새로 만들지 않고 그 안에서 이어서 합니다. 같은 이름의 폴더가 다른 브랜치를 가리키면 멈추고 알립니다.
- 원래 폴더(저장소 루트)는 건드리지 않습니다. 원래 폴더에 미커밋 변경이 있어도 작업을 막지 않습니다.
- 원래 폴더에서 에이전트가 브랜치를 바꾸거나 만드는 `git checkout`·`git switch` 를 실행하면 훅(`.claude/hooks/block-root-branch-switch.sh`, `.claude/settings.json` 에 등록)이 막습니다. worktree 안의 브랜치 명령과 원래 폴더의 `git worktree add`·`git fetch`·`git pull`·`git status`·`git branch -D` 는 막지 않습니다. 원래 폴더를 `main` 으로 돌리는 것은 사용자가 프롬프트에서 `! git -C <원래 폴더> switch main` 처럼 직접 실행하거나 자기 터미널에서 실행합니다 (#329).
- `work_history/` 기록도 worktree 안에서 만들고 커밋합니다.

## 검사와 실행

`.venv`·`.env` 는 git 에 없어서 worktree 에 없습니다. 원래 폴더의 가상환경을 상대 경로로 씁니다.

```bash
../../../.venv/bin/ruff check tradingagents cli tests
../../../.venv/bin/pytest tests
../../../.venv/bin/python -m cli.main ...   # CLI 실행
```

- 가상환경은 원래 폴더를 가리키는 editable 설치입니다. `ruff`, `pytest`, `python -m` 은 worktree 코드를 쓰지만, **`tradingagents` 명령은 원래 폴더의 코드를 돌립니다.** worktree 에서 CLI·API 를 실행할 때는 명령 대신 `python -m` 으로 실행합니다 (#298 에서 확인).
- 의심되면 확인합니다. 출력 경로가 worktree 안이어야 합니다.

  ```bash
  ../../../.venv/bin/python -c "import tradingagents; print(tradingagents.__file__)"
  ```

  `-c` 로는 스크립트 파일 실행을 확인하지 못합니다. `-c` 가 worktree 경로를 찍어도 같은 셸에서 파일로 실행한 스크립트는 원래 폴더 코드를 부릅니다.

- 확인 스크립트는 worktree 맨 위 폴더에서 stdin 으로 넘깁니다. **스크립트를 파일로 만들어 그 경로로 실행하지 않습니다.** 파이썬은 스크립트 파일이 있는 폴더를 import 경로 앞에 둡니다. 그런데 editable 설치는 원래 폴더를 가리킵니다. 그래서 worktree 밖(scratchpad 등)이든 worktree 의 하위 폴더든, 파일로 실행하면 원래 폴더 코드를 부릅니다. `-c` 와 stdin 은 현재 폴더를 앞에 두므로 worktree 코드를 부릅니다 (#347 에서 확인).

  ```bash
  ../../../.venv/bin/python - <<'EOF'
  import tradingagents
  print(tradingagents.__file__)
  EOF
  ```

- 실제 확인에 `.env` 가 필요하면 원래 폴더의 것을 링크합니다: `ln -s ../../../.env .env` (gitignore 대상이라 커밋되지 않습니다).

## 머지 전

1. CI 통과: `gh pr checks <n> --watch`
2. 머지 가능 확인: `gh pr view <n> --json mergeable` 이 `MERGEABLE`. 푸시 직후 `UNKNOWN` 이면 잠시 뒤 다시 봅니다. `CONFLICTING` 이면 아래 "충돌" 로 갑니다.
3. 사용자 승인 뒤 머지: `gh pr merge <n> --squash`

확인과 머지, 머지와 정리를 `&&` 로 한 줄에 잇지 않습니다. 머지가 실패해도 다음 명령이 돌아 이슈가 닫히거나 브랜치가 지워질 수 있습니다.

## 충돌

PR 이 `CONFLICTING` 이면 다른 이슈가 같은 줄을 먼저 바꾼 것입니다. worktree 안에서 풉니다.

1. rebase 가 아니라 merge 로 따라잡습니다: `git fetch origin && git merge origin/main`. 강제 푸시가 필요 없고 리뷰받은 커밋이 그대로 남습니다.
2. 두 이슈가 의도한 변경을 모두 살려 풉니다. 둘 다 살리는 데 이슈와 문서가 정하지 않은 선택이 필요하면 사용자에게 묻습니다.
3. 머지를 커밋하고 검사를 다시 돌린 뒤 푸시합니다.
4. 무엇이 충돌했고 어떻게 풀었는지 PR 본문과 `work_history/` 에 적습니다.
5. 사용자가 본 내용이 바뀌었으므로 리뷰를 다시 요청합니다.

## 머지 뒤 정리

`gh pr view <n> --json state` 가 `MERGED` 인 것을 확인한 뒤, 원래 폴더로 돌아가 정리합니다.

```bash
cd <원래 폴더>
git worktree remove .claude/worktrees/{이슈 번호}-{slug}
git branch -D {type}/{이슈 번호}-{slug}            # squash 머지라 -d 는 거부된다
git push origin --delete {type}/{이슈 번호}-{slug}
```

원래 폴더가 `main` 이고 미커밋 변경이 없으면 `git pull` 로 머지를 받습니다.
