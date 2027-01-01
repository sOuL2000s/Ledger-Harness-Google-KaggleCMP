#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HARNESS_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PLE_DIR="${PLE_DIR:-$HOME/ple}"
ENV_FILE="$PLE_DIR/local.env"

if [ ! -f "$ENV_FILE" ]; then
  echo "ERROR: $ENV_FILE not found. Run scripts/01_setup_wsl.sh first."
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

echo "=== Running PLE kit check on $HARNESS_DIR ==="
echo "(Note: First run builds container images and can take 10-20 minutes.)"
echo "(Note: For a gemini/<id> dev model, ending with 'not ready to submit' is expected until you switch to google-cloud/<id> for Stage 2.)"
echo ""

cd "$PLE_DIR"
uv run python -m kit check "$HARNESS_DIR" --env-file "$ENV_FILE" 2>&1 | tee "$HARNESS_DIR/smoke_check.log"
