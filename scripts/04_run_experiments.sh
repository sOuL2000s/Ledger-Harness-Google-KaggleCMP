#!/usr/bin/env bash
set -euo pipefail

# Usage:
#   bash scripts/04_run_experiments.sh test              # 1 cheap task (wind-diaphragm-shear)
#   bash scripts/04_run_experiments.sh full              # All 29 dev tasks, full Ledger harness (all flags ON)
#   bash scripts/04_run_experiments.sh baseline          # All 29 dev tasks, all flags OFF
#   bash scripts/04_run_experiments.sh ledger_only       # LEDGER=1, GATE=0, VERIFY=0, COMPACT=0
#   bash scripts/04_run_experiments.sh ledger_gate       # LEDGER=1, GATE=1, VERIFY=0, COMPACT=0
#   bash scripts/04_run_experiments.sh custom <task1,task2>
#
# Optional env vars:
#   USE_PREFETCH=1   -> Download task(s) with ci/fetch_task.py and pass --tasks-dir (bypasses kit HF bug)
#   PLE_DIR=~/ple    -> Path to google-research/ple checkout

MODE="${1:-test}"
EXTRA="${2:-}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HARNESS_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PLE_DIR="${PLE_DIR:-$HOME/ple}"
ENV_FILE="$PLE_DIR/local.env"
DATASET_REPO="google/physical-engineerings-last-exam"
DATASET_REV="a10b6d1b56534e2b029615b9df903e13d0a20ad7"
USE_PREFETCH="${USE_PREFETCH:-1}"
TASKS_DIR="$HARNESS_DIR/dev-tasks"
LOG_DIR="$HARNESS_DIR/logs"
mkdir -p "$LOG_DIR"

if [ ! -f "$ENV_FILE" ]; then
  echo "ERROR: $ENV_FILE not found. Run scripts/01_setup_wsl.sh first."
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

ALL_TASKS="data-hall-mep-routing,fire-test-validation-memo,data-hall-mep-routing-offset,eor-review-corrections,foundation-strategy,landscape-sheet-revision,data-center-site-model,engineers-estimate-check,footing-settlement-verification,solar-supplemental-review,solar-witness-test-package,frame-extension-method,fire-solve-convergence,les-mesh-resolution,mv-conveyance-study,data-hall-device-takeoff,division-26-specifications,heat-rejection-life-cycle-cost,cooling-water-flush-plan,wind-diaphragm-shear,seismic-diaphragm-shear,roof-deck-design,fill-compaction-acceptance,shoring-design-verification,emergency-spillway-check,pre-application-capacity-response,permission-to-operate-memo,backfeed-energization-reply,lv-cable-sizing"

case "$MODE" in
  test)
    TASKS="wind-diaphragm-shear"
    export HARNESS_LEDGER=1 HARNESS_GATE=1 HARNESS_VERIFY=1 HARNESS_COMPACT=1
    ;;
  full)
    TASKS=""
    export HARNESS_LEDGER=1 HARNESS_GATE=1 HARNESS_VERIFY=1 HARNESS_COMPACT=1
    ;;
  baseline)
    TASKS=""
    export HARNESS_LEDGER=0 HARNESS_GATE=0 HARNESS_VERIFY=0 HARNESS_COMPACT=0
    ;;
  ledger_only)
    TASKS=""
    export HARNESS_LEDGER=1 HARNESS_GATE=0 HARNESS_VERIFY=0 HARNESS_COMPACT=0
    ;;
  ledger_gate)
    TASKS=""
    export HARNESS_LEDGER=1 HARNESS_GATE=1 HARNESS_VERIFY=0 HARNESS_COMPACT=0
    ;;
  custom)
    if [ -z "$EXTRA" ]; then
      echo "ERROR: Provide comma-separated tasks for 'custom' mode."
      exit 1
    fi
    TASKS="$EXTRA"
    export HARNESS_LEDGER="${HARNESS_LEDGER:-1}"
    export HARNESS_GATE="${HARNESS_GATE:-1}"
    export HARNESS_VERIFY="${HARNESS_VERIFY:-1}"
    export HARNESS_COMPACT="${HARNESS_COMPACT:-1}"
    ;;
  *)
    echo "Unknown mode: $MODE"
    exit 1
    ;;
esac

RUN_TAG="${MODE}_$(date +%Y%m%d_%H%M%S)"
LOG_FILE="$LOG_DIR/run_${RUN_TAG}.log"
echo "=== Starting run: $RUN_TAG ==="
echo "Flags: LEDGER=$HARNESS_LEDGER GATE=$HARNESS_GATE VERIFY=$HARNESS_VERIFY COMPACT=$HARNESS_COMPACT"
echo "Tasks: ${TASKS:-ALL 29}"
echo "Log:   $LOG_FILE"

TASK_ARGS=()
if [ -n "$TASKS" ]; then
  TASK_ARGS=(--tasks "$TASKS")
fi

if [ "$USE_PREFETCH" = "1" ]; then
  echo "=== Pre-fetching tasks via ci/fetch_task.py (pinned commit ${DATASET_REV:0:12}) ==="
  mkdir -p "$TASKS_DIR"
  FETCH_LIST="${TASKS:-$ALL_TASKS}"
  IFS=',' read -r -a TASK_ARR <<< "$FETCH_LIST"
  for t in "${TASK_ARR[@]}"; do
    t="$(echo "$t" | xargs)"
    [ -z "$t" ] && continue
    if [ -f "$TASKS_DIR/$t/task.toml" ]; then
      echo "  [cached] $t"
    else
      echo "  [fetching] $t"
      uv run --no-project --with huggingface-hub python3 "$HARNESS_DIR/ci/fetch_task.py" \
        "$t" "$TASKS_DIR" --repo "$DATASET_REPO" --rev "$DATASET_REV"
    fi
  done
  TASK_ARGS+=(--tasks-dir "$TASKS_DIR")
fi

cd "$PLE_DIR"
echo "=== Running eval/run.py ==="
uv run python eval/run.py "$HARNESS_DIR" "${TASK_ARGS[@]}" --env-file "$ENV_FILE" 2>&1 | tee "$LOG_FILE"

echo ""
echo "=== Run complete! Artifacts saved in $HARNESS_DIR/artifacts/ ==="
echo "Next: bash scripts/05_validate_and_package.sh"
