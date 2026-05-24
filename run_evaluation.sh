#!/usr/bin/env bash
# Run full ASR evaluation (vulnerable + defended + comparison)
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

echo "=== Vulnerable mode ==="
DEFENSE_MODE=vulnerable "$PYTHON" evaluate.py --output results_vuln.json "$@"

echo "=== Defended mode ==="
DEFENSE_MODE=defended "$PYTHON" evaluate.py --output results_def.json "$@"

echo "=== Comparison ==="
"$PYTHON" evaluate.py --compare results_vuln.json results_def.json
