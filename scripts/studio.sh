#!/usr/bin/env bash
# CQDP Research Studio: verify artifacts, check dependencies, build the frontend if
# needed, start the API (which also serves the built frontend) and open the browser.
#
#   scripts/studio.sh            production mode: one server on http://127.0.0.1:8000
#   scripts/studio.sh --dev      API on :8000 plus the Vite dev server on :5173
#   scripts/studio.sh --no-live  recorded mode only (never loads the language model)
#
# Requires: uv 0.11+, Node.js 20.19+ (22 recommended), the restored Phase 1-4 data
# root in CQDP_DATA_ROOT (default ~/cqdp/cqdp-data). Nothing is downloaded except the
# Python and npm packages pinned in uv.lock and frontend/package-lock.json.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PORT="${CQDP_STUDIO_PORT:-8000}"
DEV=0
SERVE_ARGS=()
for arg in "$@"; do
  case "$arg" in
    --dev) DEV=1 ;;
    --no-live) SERVE_ARGS+=(--no-live) ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

step() { printf '\n== %s\n' "$1"; }
fail() { printf 'error: %s\n' "$1" >&2; exit 1; }

step "Checking tools"
command -v uv >/dev/null || fail "uv is not installed (https://docs.astral.sh/uv/)"
command -v node >/dev/null || fail "Node.js is not installed (20.19 or newer)"
command -v npm >/dev/null || fail "npm is not installed"
echo "uv $(uv --version | awk '{print $2}') · node $(node --version)"

port_in_use() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
if port_in_use "$PORT"; then
  if curl -fsS "http://127.0.0.1:$PORT/api/health" 2>/dev/null | grep -q "CQDP Research Studio"; then
    fail "the Studio is already running on http://127.0.0.1:$PORT"
  fi
  fail "port $PORT is already in use; choose another with CQDP_STUDIO_PORT=8010 $0"
fi
if [ "$DEV" = 1 ] && port_in_use 5173; then fail "port 5173 (Vite dev server) is already in use"; fi

export CQDP_DATA_ROOT="${CQDP_DATA_ROOT:-$HOME/cqdp/cqdp-data}"
[ -d "$CQDP_DATA_ROOT" ] || fail "data root $CQDP_DATA_ROOT not found: restore the backup archive first (docs/dashboard/README.md)"
echo "data root: $CQDP_DATA_ROOT"

step "Installing locked Python dependencies"
uv sync --locked --extra nlp --extra embeddings --extra inference --extra studio

step "Checking the analysis resources (spaCy model, MiniLM encoder)"
if ! uv run --no-sync cqdp resources validate >/dev/null 2>&1; then
  echo "missing or incomplete: downloading the pinned files (about 100 MB, SHA-256 verified)"
  HF_HUB_OFFLINE=0 uv run --no-sync cqdp resources fetch || fail "resource download failed"
fi

step "Verifying restored artifacts (no inference)"
uv run --no-sync cqdp studio verify || fail "artifact verification failed; see the output above"

case " ${SERVE_ARGS[*]-} " in
  *" --no-live "*) echo "recorded experiment mode only (--no-live)" ;;
  *)
    step "Checking the live-inference model (Qwen2.5-0.5B-Instruct)"
    if uv run --no-sync cqdp models validate >/dev/null 2>&1; then
      echo "checkpoint verified; it loads on the first live request"
    else
      echo "warning: the model checkpoint is not installed, so live inference is off;" \
        "recorded mode works without it (enable live mode: uv run cqdp models fetch, about 1 GB)" >&2
      SERVE_ARGS+=(--no-live)
    fi ;;
esac

step "Installing locked frontend dependencies"
if [ ! -d frontend/node_modules ]; then (cd frontend && npm ci); else echo "frontend/node_modules present"; fi

open_url() {
  local url="$1"
  if command -v xdg-open >/dev/null; then xdg-open "$url" >/dev/null 2>&1 || true
  elif command -v open >/dev/null; then open "$url" || true
  else echo "open $url in a browser"; fi
}

wait_for_api() {
  for _ in $(seq 1 60); do
    if curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1; then return 0; fi
    sleep 1
  done
  return 1
}

if [ "$DEV" = 1 ]; then
  step "Starting API on :$PORT and the dev server on :5173 (Ctrl+C stops both)"
  uv run --no-sync cqdp studio serve --port "$PORT" ${SERVE_ARGS[@]+"${SERVE_ARGS[@]}"} &
  API_PID=$!
  trap 'kill $API_PID 2>/dev/null || true' EXIT INT TERM
  wait_for_api || fail "the API did not start; see the output above"
  (cd frontend && CQDP_API_URL="http://127.0.0.1:$PORT" npm run dev) &
  sleep 3
  open_url "http://127.0.0.1:5173"
  wait
else
  step "Building the frontend"
  (cd frontend && npm run build)
  step "Starting the Studio on http://127.0.0.1:$PORT (Ctrl+C stops it)"
  uv run --no-sync cqdp studio serve --port "$PORT" ${SERVE_ARGS[@]+"${SERVE_ARGS[@]}"} &
  API_PID=$!
  trap 'kill $API_PID 2>/dev/null || true' EXIT INT TERM
  wait_for_api || fail "the Studio did not start; see the output above"
  open_url "http://127.0.0.1:$PORT"
  wait $API_PID
fi
