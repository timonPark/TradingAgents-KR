#!/usr/bin/env bash
# PreToolUse(Bash) 훅: 원래 폴더(저장소 루트, linked worktree 가 아닌 곳)에서
# 브랜치를 바꾸거나 만드는 git checkout / git switch 를 막는다 (#329).
# 막으면 종료 코드 2 + stderr 메시지 (Claude 에게 거부 이유로 보인다).
# 근거: https://code.claude.com/docs/en/hooks "Exit code 2"
set -u

input=$(cat)
cmd=$(jq -r '.tool_input.command // empty' <<<"$input")
dir=$(jq -r '.cwd // empty' <<<"$input")
[ -n "$cmd" ] || exit 0
[ -n "$dir" ] || dir=$PWD

# 상대 경로·~ 를 현재 dir 기준 절대 경로로 바꾼다. 없는 경로면 그대로 둔다.
resolve() {
  local base=$1 target=$2
  case $target in "~") target=$HOME ;; "~/"*) target=$HOME/${target#\~/} ;; esac
  (cd "$base" 2>/dev/null && cd "$target" 2>/dev/null && pwd) || echo "$target"
}

# 원래 폴더 = git-dir 과 common-dir 이 같은 곳 (linked worktree 는 둘이 다르다).
is_root() {
  local d=$1 gd cd
  gd=$(git -C "$d" rev-parse --path-format=absolute --git-dir 2>/dev/null) || return 1
  cd=$(git -C "$d" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || return 1
  [ "$gd" = "$cd" ]
}

# &&, ||, ;, |, 줄바꿈으로 나눠 한 조각씩 본다 (따옴표 안은 고려하지 않는다).
# (macOS BSD sed 는 치환문의 \n 을 줄바꿈으로 읽지 않아 bash 치환을 쓴다.)
nl=$'\n'
segments=${cmd//&&/$nl}
segments=${segments//|/$nl}
segments=${segments//;/$nl}

while IFS= read -r seg; do
  read -ra w <<<"$seg"
  [ ${#w[@]} -gt 0 ] || continue
  case ${w[0]} in
    cd)
      dir=$(resolve "$dir" "${w[1]:-$HOME}")
      ;;
    git)
      gdir=$dir sub="" i=1
      while [ $i -lt ${#w[@]} ]; do
        case ${w[$i]} in
          -C) i=$((i + 1)); gdir=$(resolve "$gdir" "${w[$i]:-.}") ;;
          -c) i=$((i + 1)) ;;
          -*) ;;
          *) sub=${w[$i]}; break ;;
        esac
        i=$((i + 1))
      done
      case $sub in
        checkout | switch)
          if is_root "$gdir"; then
            top=$(git -C "$gdir" rev-parse --show-toplevel 2>/dev/null || echo "$gdir")
            cat >&2 <<EOF
원래 폴더($top)에서는 브랜치를 바꾸거나 만들지 않습니다 (git $sub 차단, #329).
이슈는 docs/workflow/worktree.md 대로 .claude/worktrees/ 아래 worktree 에서 처리하세요.
원래 폴더를 main 으로 돌리는 것은 사용자가 프롬프트에서 직접 실행합니다: ! git -C $top switch main
EOF
            exit 2
          fi
          ;;
      esac
      ;;
  esac
done <<<"$segments"

exit 0
