#!/usr/bin/env bash
set -euo pipefail

# Pinned commits matching the verified GitHub Actions workflow
PLE_COMMIT="40357c967e22240509792623c54ffd4a61e044d3"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HARNESS_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PLE_DIR="${PLE_DIR:-$HOME/ple}"

echo "=== [1/6] Checking WSL2 / Linux System Resources ==="
echo "Host: $(uname -a)"
echo "CPUs: $(nproc)"
echo "Memory:"
free -h
echo "Disk space (current dir):"
df -h "$HARNESS_DIR"

if command -v nvidia-smi >/dev/null 2>&1; then
  echo "GPU detected:"
  nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader || true
else
  echo "GPU: nvidia-smi not found (fine for API-based runs; required only for local GPU models)."
fi

echo ""
echo "=== [2/6] Checking Docker ==="
if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: docker CLI not found inside WSL."
  echo "Install Docker Desktop for Windows, enable Settings -> Resources -> WSL Integration for this distro,"
  echo "OR install Docker Engine directly inside WSL, then re-run this script."
  exit 1
fi
docker --version
if ! docker info >/dev/null 2>&1; then
  echo "ERROR: Docker daemon is not reachable."
  echo "Make sure Docker Desktop is running on Windows (or 'sudo service docker start' inside WSL)."
  exit 1
fi
docker run --rm hello-world >/dev/null && echo "Docker hello-world OK."

echo ""
echo "=== [3/6] Checking System Tools (git, curl, jq, tmux, unzip, python3) ==="
MISSING=()
for tool in git curl jq tmux unzip python3; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    MISSING+=("$tool")
  fi
done
if [ ${#MISSING[@]} -gt 0 ]; then
  echo "Installing missing tools: ${MISSING[*]}"
  sudo apt-get update && sudo apt-get install -y "${MISSING[@]}"
else
  echo "All required system tools are installed."
fi

echo ""
echo "=== [4/6] Installing uv and Harbor (0.20.0 + websockets) ==="
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
uv --version
uv tool install harbor==0.20.0 --with websockets --force

echo ""
echo "=== [5/6] Cloning / Updating google-research/ple (pinned commit) ==="
if [ ! -d "$PLE_DIR/.git" ]; then
  git clone https://github.com/google-research/ple.git "$PLE_DIR"
fi
git -C "$PLE_DIR" fetch --all --quiet || true
git -C "$PLE_DIR" checkout "$PLE_COMMIT"
echo "PLE kit ready at $PLE_DIR (commit $(git -C "$PLE_DIR" rev-parse --short HEAD))."

echo ""
echo "=== [6/6] Preparing local.env & Git repo ==="
if [ ! -f "$PLE_DIR/local.env" ]; then
  cp "$HARNESS_DIR/local.env.example" "$PLE_DIR/local.env"
  echo "Created $PLE_DIR/local.env from template."
  echo ">>> ACTION REQUIRED: Edit $PLE_DIR/local.env and paste your real GEMINI_API_KEY and HF_TOKEN."
else
  echo "$PLE_DIR/local.env already exists (leaving untouched)."
fi

if [ ! -d "$HARNESS_DIR/.git" ]; then
  git -C "$HARNESS_DIR" init -b main
  git -C "$HARNESS_DIR" add -A
  git -C "$HARNESS_DIR" commit -m "Ledger harness initial WSL setup"
  echo "Initialized git repository in $HARNESS_DIR."
fi

echo ""
echo "Setup complete! Next steps:"
echo "  1. nano $PLE_DIR/local.env"
echo "  2. bash scripts/02_check_keys.sh"
