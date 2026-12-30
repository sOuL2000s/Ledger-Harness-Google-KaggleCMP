# Ledger Harness: Making the Agent Prove Each Deliverable Before It Stops

**Subtitle (140 max):** Writing down every deliverable and its checkable values, then gating completion on them, changes what a small agent finishes on PLE.

> **How to use this draft.** Every `[MEASURE: ...]` must be replaced with a number or observation from your own dev runs. Delete any sentence whose claim your data does not support. Keep the whole writeup under 2,000 words. Keep the headline claim only if the ablation supports it.

---

**Repo:** https://github.com/[owner]/[repo]
**Commit SHA:** [40-char output of `git rev-parse HEAD`]
**Primary model_api:** google-cloud/[model-id] (the same value as in submission.yaml)
**Other models tested:** [google-cloud/model-2], [google-cloud/model-3]
**Judge used for dev scores:** [claude-opus-5-5 through MODEL_PROXY_URL, or the name of your open-weight judge]
**Dev score (29 tasks):** [0.XXX] | $[X.XX]/task | [XX] min/task

## Headline finding

[MEASURE, one sentence: for example, "Requiring the agent to list and re-check each deliverable raised the dev score from A to B at C% more cost per task."]

## 1. Insights and failures

A plain-language summary for a reader outside engineering. Engineering agents fail in four main ways on PLE: [MEASURE the counts from your failure breakdown, for example "misread a drawing callout (N tasks), picked the wrong code clause (N), dropped a unit conversion (N), stopped before writing the deliverable (N)"].

The baseline harness, [MEASURE: the minimal starter or your baseline], stopped early on [N] of 29 tasks, leaving a deliverable missing or empty. Its deliverable check was a single file-existence test, which caught none of the wrong-value failures. [MEASURE or delete]

Three things moved the dev score:

- [MEASURE: "The ledger alone moved the score from A to B."]
- [MEASURE: "The completion gate added C points, mainly on the tasks that had stopped early."]
- [MEASURE: "The verification pass changed D tasks, of which E were fixed and F were broken."]

**Ideas that failed or surprised us.** [MEASURE and describe at least one: for example, a second verification round made more tasks worse, or a larger context window did not help.]

### Figure 3: dev-set failure breakdown

![Failure breakdown across the 29 dev tasks](../figures/fig_failure_breakdown.png)

*Failures by discipline and type, after the submitted configuration. Each failed task was classified by reading its artifact and the grader's output. [State how many tasks you classified and whether a second person checked any.]*

### Ablation

| Config | Dev (29) | Str (4) | Civ (9) | Elec (9) | Mech (7) | $/task |
|:-|:-:|:-:|:-:|:-:|:-:|:-:|
| Baseline (minimal starter) | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| + Ledger | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| + Ledger + Gate | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| **Submitted (+ Verify, + Compact)** | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |

Each row is one configuration switched on in turn, using the HARNESS_* switches in serve.py. Do not compare rows that used different models.

## 2. Architecture and engineering reasoning

### Figure 1: architecture

![Architecture of the ledger harness](../figures/fig_architecture.png)

The harness is a WebSocket server built on the official starter. The evaluator sends one task, and the harness drives the sponsored model through a tool loop that runs bash, reads files and writes files inside the task container. Four mechanisms sit on top of that loop.

**Ledger.** Before any tool runs, the model reads the task and returns JSON listing each deliverable path, its format, and the values a grader will check (for example, "settlement in mm" or "three rows"). The ledger is written into the task prompt, so the agent keeps the full list in view.

**Gate.** When the model replies without a tool call, the harness checks every ledger path in the container with a shell test: a file must exist and be non-empty, and a folder must hold something. Missing items go back to the model with the list. This runs at most twice, so a stuck run still ends.

**Verify.** Once the gate is clear, the model gets one turn to re-open each deliverable and check each requirement, with units, before it writes the final summary.

**Compact.** Tool results older than the last 24 messages are shortened to 800 characters, with a note that the command can be re-run. This keeps six-hour runs inside the context window without the summarisation step that could drop engineering values.

Time and recovery are handled as in the starter: a wrap-up request arrives 240 seconds before the limit, model calls retry on rate limits and server errors, and a context-overflow error shortens the oldest tool results and retries.

### Walkthrough: one dev task compared with an engineer's workflow

Task: [MEASURE: name the dev task, for example "LV cable sizing" or "Foundation strategy"].

A practicing engineer would [describe the workflow in 3 to 5 steps: read the load schedule, select the cable table, apply the derating factors, check the voltage drop, and write the sizing memo].

The agent's trajectory [MEASURE: the number of tool calls, and the step where it went right]. Where it held up: [MEASURE]. Where it took a shortcut: [MEASURE, for example "it used the ampacity table for a different installation method"]. The skill that separated its pass from its failure was [MEASURE: reading the table callout, or running the voltage-drop calculation in code, or checking the unit].

## 3. Cross-model generalizability

We ran the same harness on [N] sponsored models from [N] families: [list]. Changes that helped every model: [MEASURE]. Changes that helped only one model: [MEASURE, and say which]. Model choice shifted dev accuracy by [MEASURE] points and token cost by [MEASURE] times.

| model_api | Baseline | Yours | Delta | Tokens in/out/cached | $/task |
|:-|:-:|:-:|:-:|:-:|:-:|
| google-cloud/[m1] | [ ] | [ ] | [ ] | [ ] | [ ] |
| google-cloud/[m2] | [ ] | [ ] | [ ] | [ ] | [ ] |

The submitted model_api is google-cloud/[model-id], chosen because [MEASURE: its dev score and cost on the same configuration].

## 4. Efficiency and scaling

### Figure 2: score vs cost

![Dev score against mean cost per task](../figures/fig_score_vs_cost.png)

Each point is one configuration on the 29 dev tasks. [MEASURE: where the curve flattens. For example: "Past about N tool calls, the score moved less than 0.01 while the cost per task kept rising."] We estimate the remaining headroom as [MEASURE, with its basis].

The six-hour limit is handled by [MEASURE: the wrap-up timing and how often tasks reached it, from your artifacts or logs]. Tasks that reached the limit scored [MEASURE] on average, against [MEASURE] for tasks that finished.

## 5. Reproducibility

- `uv run python -m kit check ../my-harness` passed on this commit: [yes / the output line]. Its last line read: "ready to submit".
- `uv run python -m kit artifacts ../my-harness` passed: [yes / the output].
- The harness reads only the environment variables the evaluator sets (MODEL_NAME, OPENAI_BASE_URL, OPENAI_API_KEY). It contains no API keys.
- Dev artifacts were produced by `eval/run.py` on commit [SHA] using [model] and the judge above.
- Limits: [MEASURE: what you did not test, such as only one run per configuration, or a judge other than the leaderboard's].

## Acknowledgements

This submission builds on the official PLE minimal starter and its WebSocket protocol helper, licensed under Apache-2.0. Benchmark: Han et al., *PLE: Physical-Engineering's Last Exam* (2026), arXiv:2610.30537.
