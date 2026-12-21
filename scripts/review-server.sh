#!/usr/bin/env bash
# 리뷰 서버(웹 UI 확인용)를 켜고 끈다. 사용: scripts/review-server.sh start|stop
# - API(uvicorn, 8000)와 웹(Astro dev, 4321)을 지금 작업 트리(원래 폴더 또는 worktree)의 코드로 띄운다.
# - API 는 띄운 PID 를 git 디렉터리(worktree 마다 따로)에 적고, stop 은 그 PID 만 끈다.
# - 웹은 Astro 자체 백그라운드 모드(astro dev --background / astro dev stop)로 켜고 끈다.
#   Astro 7 은 터미널이 아닌 곳에서 실행하면 스스로 백그라운드로 떨어져 PID 가 바뀌고,
#   프로젝트 폴더(web/.astro/)의 잠금 파일로 자기 프로세스를 관리한다.
# - 프로세스를 이름·포트로 찾아 죽이지 않는다 (docs/workflow/commit-pr.md).
set -euo pipefail

API_PORT=8000
WEB_PORT=4321

root="$(git rev-parse --show-toplevel)"
main_root="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
state="$(git rev-parse --path-format=absolute --git-dir)/review-server"
python="$main_root/.venv/bin/python"

alive() { [ -f "$state/$1.pid" ] && kill -0 "$(cat "$state/$1.pid")" 2>/dev/null; }

astro() { (cd "$root/web" && node_modules/.bin/astro dev "$@"); }

web_alive() {
  [ -d "$root/web/node_modules" ] || return 1
  local out
  out="$(astro status 2>&1 || true)"
  [[ "$out" != *"No dev server"* ]]
}

port_busy() { lsof -nP -iTCP:"$1" -sTCP:LISTEN -t >/dev/null 2>&1; }

wait_http() {
  for _ in $(seq 1 60); do
    curl -fsS -o /dev/null "$1" 2>/dev/null && return 0
    sleep 0.5
  done
  return 1
}

start() {
  if alive api || web_alive; then
    echo "이미 켜져 있습니다. 먼저 'scripts/review-server.sh stop' 을 실행하세요."
    exit 1
  fi
  for port in "$API_PORT" "$WEB_PORT"; do
    if port_busy "$port"; then
      echo "포트 $port 를 다른 프로세스가 쓰고 있습니다. 그 프로세스를 띄운 쪽에서 끈 뒤 다시 실행하세요."
      exit 1
    fi
  done
  if [ ! -x "$python" ]; then
    echo "가상환경이 없습니다: $python"
    exit 1
  fi
  if [ ! -d "$root/web/node_modules" ]; then
    echo "web/node_modules 가 없습니다. 먼저 '(cd web && npm ci)' 를 실행하세요 (worktree 마다 한 번)."
    exit 1
  fi
  mkdir -p "$state"

  (cd "$root" && exec "$python" -m uvicorn api.main:app --port "$API_PORT") >"$state/api.log" 2>&1 &
  echo $! >"$state/api.pid"
  astro --background --port "$WEB_PORT" >"$state/web.log" 2>&1

  if wait_http "http://127.0.0.1:$API_PORT/api/health" && wait_http "http://localhost:$WEB_PORT/"; then
    echo "리뷰 서버를 켰습니다 ($root)"
    echo "  웹: http://localhost:$WEB_PORT  (리포트: http://localhost:$WEB_PORT/report)"
    echo "  API: http://127.0.0.1:$API_PORT/api/health"
    echo "  로그: $state/api.log, 웹은 '(cd web && node_modules/.bin/astro dev logs)'"
  else
    echo "응답이 없습니다. 로그를 확인하세요: $state/api.log, $state/web.log"
    stop
    exit 1
  fi
}

stop() {
  if alive api; then
    pid="$(cat "$state/api.pid")"
    kill "$pid"
    for _ in $(seq 1 20); do
      kill -0 "$pid" 2>/dev/null || break
      sleep 0.5
    done
    if kill -0 "$pid" 2>/dev/null; then kill -9 "$pid"; fi
    echo "API 를 껐습니다 (PID $pid)"
  fi
  rm -f "$state/api.pid"
  if web_alive; then
    astro stop
  fi
}

case "${1:-}" in
  start) start ;;
  stop) stop ;;
  *) echo "사용: scripts/review-server.sh start|stop"; exit 2 ;;
esac
