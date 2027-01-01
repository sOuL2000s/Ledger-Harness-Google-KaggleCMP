#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HARNESS_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PLE_DIR="${PLE_DIR:-$HOME/ple}"
OUT_DIR="$HARNESS_DIR/outputs_to_send"
mkdir -p "$OUT_DIR"

echo "=== [1/3] Running kit artifacts check ==="
if [ ! -d "$HARNESS_DIR/artifacts" ]; then
  echo "ERROR: $HARNESS_DIR/artifacts/ does not exist yet. Run scripts/04_run_experiments.sh first."
  exit 1
fi

cd "$PLE_DIR"
uv run python -m kit artifacts "$HARNESS_DIR" 2>&1 | tee "$OUT_DIR/kit_artifacts_check.log"

echo ""
echo "=== [2/3] Checking artifact size and file count limits (max 512 MiB, max 10,000 files) ==="
du -sh "$HARNESS_DIR/artifacts"
find "$HARNESS_DIR/artifacts" -type f | wc -l | awk '{print "Total files in artifacts/: " $1}'

echo ""
echo "=== [3/3] Packaging artifacts + logs into a zip to send back ==="
STAMP="$(date +%Y%m%d_%H%M%S)"
ZIP_PATH="$OUT_DIR/ple_results_${STAMP}.zip"
cd "$HARNESS_DIR"
zip -r "$ZIP_PATH" artifacts logs smoke_check.log results submission.yaml -x "*.env*" >/dev/null 2>&1 || \
  zip -r "$ZIP_PATH" artifacts results submission.yaml -x "*.env*"

echo "Created: $ZIP_PATH"
ls -lh "$ZIP_PATH"
echo "Current git commit SHA: $(git -C "$HARNESS_DIR" rev-parse HEAD 2>/dev/null || echo 'not committed yet')"
echo ""
echo "Send $ZIP_PATH back so we can generate the final charts and fill every [MEASURE] in WRITEUP_DRAFT.md!"
