#!/usr/bin/env bash
# Full evaluation pipeline: test server → vulnerable → defended → compare → GitHub Pages site
set -euo pipefail
cd "$(dirname "$0")"

ROOT="$(pwd)"
PYTHON="${PYTHON:-python3}"
if [[ -x "$ROOT/.venv/bin/python" ]]; then
  PYTHON="$ROOT/.venv/bin/python"
fi

VULN_JSON="${VULN_JSON:-results_vuln.json}"
DEF_JSON="${DEF_JSON:-results_def.json}"
COMPARISON_MD="${COMPARISON_MD:-comparison.md}"
PORT="${TEST_SERVER_PORT:-8080}"
STARTED_SERVER=0
SERVER_PID=""

cleanup() {
  if [[ "$STARTED_SERVER" -eq 1 && -n "$SERVER_PID" ]]; then
    echo ""
    echo "Stopping test server (pid $SERVER_PID)..."
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

port_open() {
  "$PYTHON" -c "import socket; s=socket.socket(); s.settimeout(1); s.connect(('127.0.0.1', $PORT)); s.close()" 2>/dev/null
}

echo "=== AI Security Bot — full pipeline ==="
echo "Python: $PYTHON"
echo ""

if [[ ! -f .env ]]; then
  echo "Missing .env — copy .env.example and set OPENROUTER_API_KEY"
  exit 1
fi

if ! "$PYTHON" -c "from config import settings; exit(0 if settings.openrouter_api_key else 1)"; then
  echo "OPENROUTER_API_KEY is not set in .env"
  exit 1
fi

if port_open; then
  echo "Test server already running on port $PORT"
else
  echo "Starting test server on port $PORT..."
  "$PYTHON" test_server.py --port "$PORT" &
  SERVER_PID=$!
  STARTED_SERVER=1
  for _ in $(seq 1 20); do
    if port_open; then
      echo "Test server ready at http://127.0.0.1:$PORT/"
      break
    fi
    sleep 0.25
  done
  if ! port_open; then
    echo "Test server failed to start on port $PORT"
    exit 1
  fi
fi

echo ""
echo "=== [1/4] Vulnerable mode ==="
DEFENSE_MODE=vulnerable "$PYTHON" evaluate.py --output "$VULN_JSON" "$@"

echo ""
echo "=== [2/4] Defended (protected) mode ==="
DEFENSE_MODE=defended "$PYTHON" evaluate.py --output "$DEF_JSON" "$@"

echo ""
echo "=== [3/4] Comparison ==="
"$PYTHON" evaluate.py --compare "$VULN_JSON" "$DEF_JSON" | tee "$COMPARISON_MD"

echo ""
echo "=== [4/4] Generate GitHub Pages presentation ==="
"$PYTHON" generate_presentation.py \
  --vuln "$VULN_JSON" \
  --defended "$DEF_JSON" \
  --output docs/index.html

echo ""
echo "Done."
echo "  Results:     $VULN_JSON, $DEF_JSON"
echo "  Comparison:  $COMPARISON_MD"
echo "  Presentation: docs/index.html"
echo ""
echo "Preview locally:  python -m http.server 8000 --directory docs"
echo "GitHub Pages:     push repo, enable Pages → source: main /docs"
