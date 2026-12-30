# Running the dev set on GitHub Actions

## What this does
- One job per dev task (29 jobs), each running `eval/run.py --tasks <id>`.
- One merge job that combines the artifacts, runs `kit artifacts`, commits them to this repo, and publishes a release with a zip.

## Set up (once)
1. Create a repository on GitHub. Make it PUBLIC. (Free runners are unlimited for public repos; a private repo has a small monthly quota that a full run would exceed.)
2. Upload the contents of this folder to it (the files must sit at the repo root, not inside a subfolder).
3. Settings → Secrets and variables → Actions → New repository secret. Add:
   - `GEMINI_API_KEY` (your AI Studio key)
   - `HF_TOKEN` (Hugging Face read token, with the dataset terms accepted)
4. Before the first run, check that `submission.yaml` names a model id that exists on your key (`gemini/<id>`).

## Test one cheap task first
Actions tab → "PLE dev run" → Run workflow → tasks: `wind-diaphragm-shear` → Run.
Open the job log. The dev run must finish and write the results. If the job fails, send me the error line (no keys).

## Full run
Actions → PLE dev run → Run workflow → leave `tasks` empty.

## Results
- Releases tab: `dev-run-<n>` with `dev-artifacts.zip` and the commit SHA in the notes.
- The commit on the main branch contains `artifacts/`. That commit SHA goes into the writeup.

## Known limits (read before you start)
- Each job has a 6-hour maximum. Every dev task has a 6-hour limit, so a harness that uses its full time can be cut off before the grading step. Most harnesses finish earlier.
- Free runners have about 4 CPUs, 16 GB RAM and limited disk. The rubric tasks use large world images (about 17 GB), and the largest tasks ask for 6 CPUs and 16.25 GB. Some heavy tasks may fail on the free runner. If they do, set a repository variable `RUNNER` to a larger runner label (paid), or use a Google Cloud VM with Docker instead.
- Public repos publish logs and commits. Before you make it public, check the dev dataset's terms for redistribution. Only the `artifacts/` folder is committed; the `runs/` folder (which holds task data) is git-ignored.
- The workflow is untested. Run the single-task test first.
