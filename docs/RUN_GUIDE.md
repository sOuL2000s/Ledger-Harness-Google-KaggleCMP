# Run guide: no local Docker, personal Gemini key

You need a Linux machine with Docker. Your laptop is not needed.

## 1. Rent a Docker machine (Google Compute Engine)
1. Console: console.cloud.google.com → create a project → Compute Engine → Create instance.
2. Machine: `e2-standard-8` (8 vCPU, 32 GB). The kit asks for at least 6 vCPU and 16 GB.
3. Boot disk: Ubuntu 24.04 LTS, 100 GB.
4. Use the free trial credit or set a budget alert. Check current prices and terms before creating it.
5. SSH into it from the console (browser SSH button) and run:

```bash
sudo apt-get update && sudo apt-get install -y docker.io git tmux
sudo usermod -aG docker $USER && newgrp docker
curl -LsSf https://astral.sh/uv/install.sh | sh && source ~/.local/bin/env
docker run --rm hello-world        # must print "Hello from Docker!"
```

Stop the VM when you are not running anything, so it stops billing.

## 2. Check your Gemini key (do not paste it in chat)
In the VM shell:
```bash
export GEMINI_API_KEY='PASTE_KEY_HERE'
curl -s "https://generativelanguage.googleapis.com/v1beta/models?key=$GEMINI_API_KEY" | grep '"name"'
```
Pick the model id after `models/` and put it in `submission.yaml` as `gemini/<id>`. Check that the id is in the list; if not, choose another one.

Test the OpenAI-compatible route the harness uses:
```bash
curl -s https://generativelanguage.googleapis.com/v1beta/openai/chat/completions \
  -H "Authorization: Bearer $GEMINI_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"gemini-3.8-flash","messages":[{"role":"user","content":"say ok"}]}'
```
If you get 429 "quota" errors during the run, enable billing on that AI Studio project. The harness retries 429s with backoff, but a free quota will be too slow for 29 long tasks.

## 3. Hugging Face dataset
Sign in at huggingface.co, open `google/physical-engineerings-last-exam`, accept the terms, and create a read token under Settings → Access Tokens.

## 4. Get the kit and your entry onto the VM
```bash
cd ~ && git clone https://github.com/google-research/ple.git
# Upload ledger-harness.zip with the browser "Upload file" option, then:
unzip ledger-harness.zip && mv ledger-harness ~/my-harness
cd ~/my-harness && git init -q && git add -A && git commit -qm "ledger harness, initial"
cd ~ && cp ~/my-harness/local.env.example ~/ple/local.env   # or create it yourself
nano ~/ple/local.env                                     # fill in the keys
uv tool install harbor==0.20.0 --with websockets
```
`local.env` is ignored by git, so the keys stay out of your repo.

Note: the commands above use the `ledger-harness` folder name. Use `~/my-harness` in the commands below.

## 5. Smoke check (about 10 to 20 minutes the first time, it builds images)
```bash
cd ~/ple
set -a; source local.env; set +a
export HF_TOKEN=$HF_TOKEN
uv run python -m kit check ../my-harness --env-file local.env
```
Expected: the build and smoke test pass. For a `gemini/` entry the final line will say it is not ready to submit. That is expected for dev runs. If `--env-file` is rejected, run `uv run python -m kit check --help` and use the flag it lists.

## 6. Dev run on the 29 public tasks (start this early)
Run it in tmux so it survives a disconnect:
```bash
tmux new -s ple
cd ~/ple && set -a && source local.env && set +a
uv run python eval/run.py ../my-harness --env-file local.env 2>&1 | tee ~/run-submitted.log
# Detach: Ctrl-b then d.   Reattach later: tmux attach -t ple
```
When it ends, `../my-harness/artifacts/` holds the outputs and a dev score. Save the log and the results file.

Run the baseline and the ablations the same way, with HARNESS_<NAME>=0 switches set in serve.py (or the FLAGS dict), committing each config first. Ablations are optional for the submission, but the writeup needs at least the submitted run and one comparison. Tell judges any ablation you did not run.

## 7. Check the artifacts
```bash
uv run python -m kit artifacts ../my-harness
cd ~/my-harness && git add -A && git commit -m "dev artifacts"
```

## 8. Final commit for Stage 2
1. Change `model_api` in `submission.yaml` to one `google-cloud/<id>` model (the rules allow this after artifacts are generated).
2. `kit check` and `kit artifacts` must pass on the final commit. `kit check` with a `google-cloud/` model needs the Vertex-backed proxy:
   ```bash
   gcloud auth application-default login
   export VERTEXAI_PROJECT=<your-gcp-project-id> MODEL_PROXY_KEY=$(openssl rand -hex 24)
   ~/ple/kit/model_proxy/start.sh &
   # add MODEL_PROXY_URL=http://localhost:4000 and MODEL_PROXY_KEY to local.env
   ```
   The Vertex AI API must be enabled on that project. If this step is blocked, stop and tell me the exact error before you submit.
3. `git rev-parse HEAD` gives the 40-character SHA for the writeup.
4. Push to GitHub. Keep the repo private until close if you want, but install the ple-submission GitHub App and make it public by competition close.

## 9. Kaggle writeup
Follow the list in `SUBMIT_CHECKLIST` or the steps in the chat: New Writeup, title, subtitle, cover image (560×280), the three figures, the description with real numbers, the GitHub link, the SHA at the top, and the judge note (`JUDGE_MODEL` is gemini-…, not the leaderboard's Claude judge).

## Timeline
Today is Dec 30. The 29-task dev run may take many hours. Start step 5 today and step 6 tomorrow. Leave the last 2 days for the final commit and the writeup. Submit before Jan 5 at 23:59 UTC.
