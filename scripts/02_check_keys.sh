#!/usr/bin/env bash
set -euo pipefail

PLE_DIR="${PLE_DIR:-$HOME/ple}"
ENV_FILE="$PLE_DIR/local.env"
DATASET_REPO="google/physical-engineerings-last-exam"
DATASET_REV="a10b6d1b56534e2b029615b9df903e13d0a20ad7"

if [ ! -f "$ENV_FILE" ]; then
  echo "ERROR: $ENV_FILE not found. Run scripts/01_setup_wsl.sh first."
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

echo "=== [1/2] Checking Hugging Face Token (never prints token value) ==="
HF_TOKEN="${HF_TOKEN:-}"
echo "token length: ${#HF_TOKEN}"
case "$HF_TOKEN" in hf_*) echo "starts with hf_: yes";; *) echo "starts with hf_: NO";; esac
case "$HF_TOKEN" in *[[:space:]]*) echo "contains whitespace: YES (fix local.env!)";; *) echo "contains whitespace: no";; esac

if [ -n "$HF_TOKEN" ] && [ "$HF_TOKEN" != "PASTE_HF_READ_TOKEN" ]; then
  FP=$(printf '%s' "$HF_TOKEN" | sha256sum | cut -c1-12)
  echo "token fingerprint (sha256, first 12 hex): $FP"
  WHOAMI_CODE=$(curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $HF_TOKEN" https://huggingface.co/api/whoami-v2)
  echo "whoami HTTP: $WHOAMI_CODE (expected: 200)"
  # IMPORTANT: Use GET on a real gated file (task.toml), NOT HEAD or public README
  GATED_CODE=$(curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $HF_TOKEN" \
    "https://huggingface.co/datasets/$DATASET_REPO/resolve/$DATASET_REV/tasks/wind-diaphragm-shear/task.toml")
  echo "gated file GET (task.toml) HTTP: $GATED_CODE (200 = ACCESS GRANTED, 403 = NOT AUTHORIZED)"
  if [ "$GATED_CODE" != "200" ]; then
    echo ">>> FIX: Open https://huggingface.co/datasets/$DATASET_REPO while signed in as the token's account and accept the terms."
  fi
else
  echo "WARNING: HF_TOKEN still has placeholder value in $ENV_FILE"
fi

echo ""
echo "=== [2/2] Checking Gemini API Key & Listing Available Models ==="
GEMINI_API_KEY="${GEMINI_API_KEY:-}"
if [ -n "$GEMINI_API_KEY" ] && [ "$GEMINI_API_KEY" != "PASTE_AI_STUDIO_KEY" ]; then
  echo "gemini key length: ${#GEMINI_API_KEY}"
  MODELS_JSON=$(curl -sS "https://generativelanguage.googleapis.com/v1beta/models?key=$GEMINI_API_KEY" || true)
  if echo "$MODELS_JSON" | grep -q '"name"'; then
    echo "Available Gemini models (matching flash / pro / gemini-):"
    echo "$MODELS_JSON" | grep '"name"' | sed 's/.*"models\/\([^"]*\)".*/  - \1/' | grep -E 'gemini' | head -n 30
  else
    echo "ERROR: Could not list models. Response snippet:"
    echo "$MODELS_JSON" | head -c 400
    echo ""
  fi

  # Extract model id from submission.yaml if it starts with gemini/
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  HARNESS_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
  MODEL_API=$(grep -E '^model_api:' "$HARNESS_DIR/submission.yaml" | awk '{print $2}')
  echo "submission.yaml model_api: $MODEL_API"
  if [[ "$MODEL_API" == gemini/* ]]; then
    MODEL_ID="${MODEL_API#gemini/}"
    echo "Testing OpenAI-compatible chat endpoint for $MODEL_ID ..."
    PING=$(curl -sS -w "\nHTTP_CODE:%{http_code}" https://generativelanguage.googleapis.com/v1beta/openai/chat/completions \
      -H "Authorization: Bearer $GEMINI_API_KEY" \
      -H "Content-Type: application/json" \
      -d "{\"model\":\"$MODEL_ID\",\"messages\":[{\"role\":\"user\",\"content\":\"say ok\"}]}" || true)
    echo "$PING" | tail -c 400
    echo ""
  fi
else
  echo "WARNING: GEMINI_API_KEY still has placeholder value in $ENV_FILE"
fi
