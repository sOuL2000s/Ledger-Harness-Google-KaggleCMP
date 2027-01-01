# Ledger Harness — Complete WSL2 + Docker Run Package (PLE Kaggle Hackathon)

This package contains the **complete, clean, ready-to-run codebase** for **Google - Agent Harness on Physical-Engineering's Last Exam (PLE)**, assembled from your latest repository (`Ledger-Harness-Google-KaggleCMP-main`), your competition rules (`competition-info-kaggle-latest.md`), and every fix discovered during your debugging runs.

**Target machine:** Windows PC with **32 GB RAM** and **16 GB GPU**, running **WSL2 (Ubuntu 24.04)** + **Docker Desktop**.

> **Why this beats GitHub Actions:** Your 32 GB RAM clears the largest PLE dev task requirement (~16.25 GB RAM / 6 CPUs), removes the 6-hour GitHub Actions job timeout, avoids public log exposure, and lets you use your 16 GB GPU if you want to run a local open-weight model for cross-model comparison.

---

## Competition Snapshot & Rules to Remember

- **Competition:** Google - Agent Harness on Physical-Engineering's Last Exam (PLE)
- **Team:** `INOVIX SOFTWARE LABS`
- **Deadline:** **January 5, 2027 at 11:59 PM UTC** (**Jan 6, 2027 at 5:29 AM IST**)
- **Prize Pool:** $400,000 ($250k / $100k / $50k)
- **Dev runs vs. Final submission:**
  - **Local dev runs:** You **do not** need a Google Cloud billing account or Vertex AI proxy to run experiments and generate `artifacts/`. You can use your personal Google AI Studio key (`gemini/<id>`) or a local OpenAI-compatible model (e.g., Ollama / vLLM on your 16 GB GPU).
  - **Before the final Stage 2 commit:** Switch `model_api` in `submission.yaml` to one of the **14 official `google-cloud/<id>` models** (see the full list in Section 7 below). Document which local/API model and `JUDGE_MODEL` you used in the Writeup.
- **Required repo root files:** `submission.yaml`, `serve.py`, `taskbridge.py`, `LICENSE` (Apache-2.0), and unpacked `artifacts/` (max **512 MiB**, max **10,000 files**, no Git LFS or symlinks).
- **Required checks:** `uv run python -m kit check` and `uv run python -m kit artifacts`.
- **Writeup:** Max **2,000 words**, 40-char commit SHA at the top, 3 figures (`fig_architecture.png`, `fig_score_vs_cost.png`, `fig_failure_breakdown.png`), and `cover_560x280.png`.

---

## What Is Inside This Zip

| Path | Purpose |
| :--- | :--- |
| `serve.py` | **Ledger Harness** WebSocket server. Adds 4 switchable mechanisms: `LEDGER`, `GATE`, `VERIFY`, `COMPACT` (toggled via `HARNESS_<NAME>=0/1`). |
| `taskbridge.py` | Official Google PLE WebSocket protocol helper (unchanged, Apache-2.0). |
| `submission.yaml` | Entry config (`model_api: gemini/gemini-3.8-flash` for dev; switch to `google-cloud/<id>` for final commit). |
| `requirements.txt` | Python deps (`openai==3.26.1`, `websockets==15.0.1`). |
| `local.env.example` | Template for your secrets (copied to `~/ple/local.env`; **git-ignored**). |
| `LICENSE` | Apache-2.0 license. |
| `.gitignore` | Keeps secrets (`*.env`, `local.env`), logs, caches, `runs/`, `dev-tasks/`, and zips out of Git. |
| `scripts/01_setup_wsl.sh` | Checks WSL2/Docker/RAM/disk/GPU, installs `uv` & `harbor==0.20.0`, clones pinned `google-research/ple`, prepares `local.env`. |
| `scripts/02_check_keys.sh` | Verifies `HF_TOKEN` via a real **GET** on gated `task.toml` + SHA-256 fingerprint, lists Gemini models, and pings the OpenAI-compatible endpoint. |
| `scripts/03_smoke_check.sh` | Runs `kit check` on the harness and saves `smoke_check.log`. |
| `scripts/04_run_experiments.sh` | Runs `test` (1 task), `full` (all 29 tasks), `baseline`, `ledger_only`, `ledger_gate`, or `custom` task sets, with resilient HTTP prefetch via `ci/fetch_task.py`. |
| `scripts/05_validate_and_package.sh` | Runs `kit artifacts`, checks size/file-count limits, and zips `artifacts/` + logs (no secrets!) into `outputs_to_send/`. |
| `ci/fetch_task.py` | Two-route Hugging Face downloader (Route 1: `curl` with HTTP status + `X-Error-*` diagnostics; Route 2: `huggingface_hub` fallback). |
| `.github/workflows/dev-run.yml` | Pinned fallback GitHub Actions workflow (`max-parallel: 4`, pinned `PLE_COMMIT` and `DATASET_REV`). |
| `tools/make_figures.py` | Generates `fig_architecture.png`, `fig_score_vs_cost.png`, `fig_failure_breakdown.png`, and `cover_560x280.png`. |
| `tools/hf-token-test.html` | Optional local browser tool to inspect your Hugging Face token. |
| `results/ablation.csv` | Blank template to fill from real dev run results. |
| `results/failures.csv` | Blank template to fill from real failure classifications. |
| `figures/` | Ready `cover_560x280.png` and `fig_architecture.png`. |
| `writeup/` | `WRITEUP_DRAFT.md`, `ple_writeup_figures.ipynb`, and `build_notebook.py`. |
| `docs/` | Original `RUN_GUIDE.md` and `GITHUB_ACTIONS.md` kept for reference. |

*Note:* Your other two uploaded projects (`RawCore.AI` and `OMNI-AGENT-ADVANCED`) are **not** included in the runtime harness because RawCore is a Netlify/Firebase web app and OMNI is a standalone desktop agent app. Only OMNI's context-compaction concept was adapted into `COMPACT` inside `serve.py`.

---

## Step 1: Prepare Windows + WSL2 + Docker Desktop (One Time)

### 1.1 Ensure WSL2 and Ubuntu 24.04 are installed (PowerShell as Admin)
```powershell
wsl --install -d Ubuntu-24.04
wsl --set-default-version 2
```
Restart Windows if prompted, then open **Ubuntu 24.04** and create your Linux username/password.

### 1.2 Allocate RAM properly in `C:\Users\<YOU>\.wslconfig`
With **32 GB total RAM**, give WSL2 up to **24 GB** so heavy PLE tasks (~16.25 GB) have plenty of headroom without starving Windows. Create or edit `C:\Users\<YOU>\.wslconfig`:
```ini
[wsl2]
memory=24GB
processors=8
swap=8GB
```
Then apply it in PowerShell:
```powershell
wsl --shutdown
```

### 1.3 Configure Docker Desktop
1. Install **Docker Desktop for Windows** and enable **Use the WSL 2 based engine**.
2. Go to **Settings -> Resources -> WSL Integration** and toggle **ON** for `Ubuntu-24.04`.
3. Click **Apply & Restart**.

*(Optional alternative: install Docker Engine directly inside Ubuntu WSL2 without Docker Desktop.)*

### 1.4 Check free disk space
Make sure you have at least **60-100 GB free** on the drive hosting WSL2/Docker (`C:` or moved Docker data dir). Some PLE world images are ~17 GB each.

---

## Step 2: Copy & Extract the Codebase Inside WSL2

> **Important:** Put the repo inside the **Linux home directory** (`~/ledger-harness-wsl`), **not** under `/mnt/c/...`. Docker bind mounts and file I/O are dramatically faster and avoid permission issues on native Linux ext4.

From inside **Ubuntu 24.04 (WSL2)**:
```bash
# Example if you downloaded the zip to Windows Downloads (replace <YOU> with your Windows username):
cp "/mnt/c/Users/<YOU>/Downloads/ledger-harness-wsl-complete.zip" ~/
cd ~
unzip ledger-harness-wsl-complete.zip
cd ~/ledger-harness-wsl
chmod +x scripts/*.sh
```

---

## Step 3: Run Automated Setup

```bash
cd ~/ledger-harness-wsl
bash scripts/01_setup_wsl.sh
```
This script:
1. Prints CPUs, RAM, disk, and GPU (`nvidia-smi` if passthrough is active).
2. Verifies Docker works (`docker run --rm hello-world`).
3. Installs any missing Linux tools (`git`, `curl`, `jq`, `tmux`, `unzip`, `python3`).
4. Installs `uv` and `harbor==0.20.0 --with websockets`.
5. Clones `google-research/ple` into `~/ple` and checks out pinned commit `40357c967e22240509792623c54ffd4a61e044d3`.
6. Creates `~/ple/local.env` from `local.env.example` and initializes Git in `~/ledger-harness-wsl`.

---

## Step 4: Add & Verify Your Keys (Never Commit Keys!)

Edit `~/ple/local.env`:
```bash
nano ~/ple/local.env
```
Fill in:
- `GEMINI_API_KEY` — your personal Google AI Studio key.
- `HF_TOKEN` — a Hugging Face **Read** token (fine-grained token must have *"Read access to contents of all public gated repos you can access"*, **and** that account must have accepted terms at `https://huggingface.co/datasets/google/physical-engineerings-last-exam`).
- `JUDGE_API_KEY` — same Gemini key (or another OpenAI-compatible judge key).
- `JUDGE_MODEL` — a Gemini model ID listed by AI Studio (e.g., `gemini-3.8-flash` or whatever Step 4.2 prints).

Save (`Ctrl-O`, `Enter`, `Ctrl-X`), then verify:
```bash
bash scripts/02_check_keys.sh
```
**What "good" looks like:**
- `starts with hf_: yes`, `contains whitespace: no`
- `whoami HTTP: 200`
- **`gated file GET (task.toml) HTTP: 200`** *(must be 200! Earlier README/HEAD checks could return 200 even when unauthorized.)*
- Gemini models list prints valid IDs, and the OpenAI-compatible chat ping returns HTTP 200.

> If the Gemini model ID in `submission.yaml` doesn't match one of the IDs printed by `02_check_keys.sh`, update `model_api: gemini/<actual-id>` in `submission.yaml` and `JUDGE_MODEL=<actual-id>` in `~/ple/local.env`.

---

## Step 5: Smoke Check

```bash
cd ~/ledger-harness-wsl
bash scripts/03_smoke_check.sh
```
- The first run builds container images and can take **10-20 minutes**.
- Because `submission.yaml` starts with `gemini/<id>` for dev runs, the final line saying `"not ready to submit"` is **expected** until you switch to `google-cloud/<id>` before your final commit.
- Everything else (container build, WebSocket server startup, tool call, write file, `done`) should succeed.

---

## Step 6: Run the Experiments (Use `tmux`!)

Run inside `tmux` so closing Windows Terminal doesn't kill a long run:
```bash
tmux new -s ple
cd ~/ledger-harness-wsl
```
*(Detach anytime: `Ctrl-b` then `d`. Reattach later: `tmux attach -t ple`.)*

### 6.1 Single-task sanity test first (fast!)
```bash
bash scripts/04_run_experiments.sh test
```
This downloads `wind-diaphragm-shear` via `ci/fetch_task.py` (pinned commit `a10b6d1b56534e2b029615b9df903e13d0a20ad7`) and runs `eval/run.py` with `--tasks-dir`. Confirm it completes and writes into `artifacts/` before starting all 29 tasks.

### 6.2 Full 29-task dev run (Ledger Harness — all flags ON)
```bash
bash scripts/04_run_experiments.sh full
```

### 6.3 Controlled Ablations (for the Stage 1 Rubric)
Run these in order (commit or save each run's `outputs_to_send/` zip before overwriting `artifacts/`!):
```bash
bash scripts/05_validate_and_package.sh   # save full run zip first!
bash scripts/04_run_experiments.sh baseline
bash scripts/05_validate_and_package.sh   # save baseline zip
bash scripts/04_run_experiments.sh ledger_only
bash scripts/05_validate_and_package.sh   # save ledger_only zip
bash scripts/04_run_experiments.sh ledger_gate
bash scripts/05_validate_and_package.sh   # save ledger_gate zip
```
*Tip:* If you are short on time before Jan 5, prioritize **`full`** and **`baseline`** first, then `ledger_only` and `ledger_gate`. Keep the **final** `artifacts/` directory on disk matching your submitted `full` configuration!

### 6.4 Optional: Using Your 16 GB GPU for Cross-Model Comparison
For Stage 1 Criterion 3 (*Cross-Model Generalizability*, 15 pts), testing a second model family helps significantly. With a 16 GB GPU in WSL2, you can run a quantized open-weight model locally via Ollama or vLLM (e.g., an 8B-14B coding/reasoning model) by pointing `OPENAI_BASE_URL` / `OPENAI_API_KEY` in `local.env` and running a subset or full dev pass, documenting the exact model and judge used in the Writeup.

---

## Step 7: Validate, Package Outputs & Send Back

```bash
cd ~/ledger-harness-wsl
bash scripts/05_validate_and_package.sh
```
This script:
1. Runs `uv run python -m kit artifacts ~/ledger-harness-wsl`.
2. Prints total size (must be `<= 512 MiB`) and file count (must be `<= 10,000`).
3. Creates `outputs_to_send/ple_results_<timestamp>.zip` containing `artifacts/`, `logs/`, `smoke_check.log`, `results/`, and `submission.yaml` (**with all `.env` secrets excluded**).

Send that **`ple_results_<timestamp>.zip`** back in chat! Once we have the real measured outputs, we will:
1. Populate `results/ablation.csv` and `results/failures.csv`.
2. Run `python3 tools/make_figures.py --results results/` to generate `fig_score_vs_cost.png` and `fig_failure_breakdown.png`.
3. Replace every `[MEASURE]` placeholder in `writeup/WRITEUP_DRAFT.md` with verified numbers (keeping it under 2,000 words).

---

## Step 8: Final Stage 2 Submission Checklist

1. Ensure `artifacts/` holds the unpacked results from your **submitted** run (not an ablation).
2. Switch `model_api` in `submission.yaml` to one of the **14 official sponsored models**:
   - `google-cloud/gemini-4-carbon`
   - `google-cloud/gemini-4-neon`
   - `google-cloud/gemini-4-hydrogen`
   - `google-cloud/gemini-4-argon`
   - `google-cloud/gemini-helium`
   - `google-cloud/gemini-3.8-flash`
   - `google-cloud/gemini-3.1-pro-preview`
   - `google-cloud/gemma-4-26b`
   - `google-cloud/claude-opus-5-6`
   - `google-cloud/claude-sonnet-5-6`
   - `google-cloud/claude-opus-5-5`
   - `google-cloud/gpt-oss-120b`
   - `google-cloud/glm-5.2`
   - `google-cloud/llama-4-maverick`
3. Re-run `uv run python -m kit artifacts .` in `~/ple` to confirm pass.
4. Commit and push to GitHub:
   ```bash
   git add -A
   git commit -m "Final PLE Ledger Harness submission with dev artifacts"
   git push -u origin main
   git rev-parse HEAD   # copy this exact 40-char SHA into the top of the Kaggle Writeup
   ```
5. Make sure your repo is public (or has the `ple-submission` GitHub App installed).
6. Upload the 3 figures + `cover_560x280.png` and paste the finalized Writeup on Kaggle, link the GitHub repo under **Project Links**, and click **Submit** before **Jan 5, 2027 11:59 PM UTC (Jan 6, 5:29 AM IST)**.

---

## Troubleshooting

| Error | Cause | Fix |
| :--- | :--- | :--- |
| `gated file GET (task.toml) HTTP: 403` | HF account hasn't accepted terms or token lacks gated-repo read permission | Sign in as the token owner, accept terms on the HF dataset page, create a fine-grained **Read** token with gated repo access, update `~/ple/local.env`, re-run `02_check_keys.sh`. |
| `HTTP 429` on HF or Gemini | Rate limit | `ci/fetch_task.py` retries HF 429s with backoff. On Gemini, free-tier quotas are too slow for 29 long tasks — enable AI Studio billing or use a local model. |
| `docker: command not found` or daemon unreachable | WSL integration disabled | Enable Docker Desktop -> Settings -> Resources -> WSL Integration -> `Ubuntu-24.04` -> Apply & Restart. |
| Out of memory on heavy tasks | Default WSL2 memory cap too low | Set `memory=24GB` in `C:\Users\<YOU>\.wslconfig`, run `wsl --shutdown`, restart Ubuntu. |
| `submission.yaml` model not found | Model ID changed on AI Studio | Run `bash scripts/02_check_keys.sh` and copy an exact printed Gemini ID into `submission.yaml` and `JUDGE_MODEL`. |
| Want to use kit's built-in HF download instead of prefetch | Optional toggle | Run `USE_PREFETCH=0 bash scripts/04_run_experiments.sh test`. |
