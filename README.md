# Ledger harness (PLE entry)

A PLE agent harness that makes the model list every deliverable and its checkable
values before work, gates completion on those deliverables existing and being
non-empty, runs one verification pass, and shortens old tool output to keep long
runs inside the context window.

- `serve.py`: the harness (ledger, gate, verify, compact, time guard, recovery).
- `taskbridge.py`: the official WebSocket protocol helper, unchanged, from
  `sample_submissions/minimal` in google-research/ple (Apache-2.0).
- `submission.yaml`: entry config. Set `model_api` to one of the `google-cloud/<id>` models.
- `requirements.txt`, `LICENSE` (Apache-2.0), `.gitignore`.
- `tools/make_figures.py`: builds the writeup figures.
- `results/`: CSV templates to fill from your real dev runs.
- `figures/`: architecture diagram and cover image (generated).
- `writeup/`: writeup draft and Kaggle figures notebook.
- `RUN_GUIDE.md`: step-by-step run guide (cloud Docker machine, personal Gemini key).
- `local.env.example`: template for your keys (copy to ~/ple/local.env, never commit).

## Switches for the ablation

Each mechanism can be turned off with `HARNESS_<NAME>=0`, or by changing `FLAGS`
in `serve.py`: `LEDGER`, `GATE`, `VERIFY`, `COMPACT`. Commit each configuration
you report, so the dev artifacts match the harness that produced them.

## Run it

Follow the PLE README: install Harbor, set `HF_TOKEN`, start the model proxy
(`kit/model_proxy/start.sh`) for the `google-cloud/` models, then:

```bash
uv run python -m kit check ../ledger-harness       # build, smoke test, model test
uv run python eval/run.py ../ledger-harness        # 29 dev tasks, writes artifacts/
uv run python -m kit artifacts ../ledger-harness   # must pass before you commit
git add -A && git commit -m "PLE harness submission"
git rev-parse HEAD                                  # the SHA for the writeup
```

The harness passes its logic tests (ledger parsing, gate, verify, compaction) and
the shell deliverable check was verified with bash. It has not been run on the
dev set in this repository. `artifacts/` must come from your own run.
Follow RUN_GUIDE.md. Dev runs use a personal Gemini key (`gemini/<id>`); the final commit switches `model_api` to a `google-cloud/<id>` model before the Stage 2 commit.
