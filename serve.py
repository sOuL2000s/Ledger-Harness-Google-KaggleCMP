# Licensed under the Apache License, Version 2.0 (see LICENSE).
"""Ledger harness for Physical-Engineering's Last Exam (PLE).

Built on the official minimal starter (sample_submissions/minimal). It adds
four mechanisms, each behind a switch so the dev-set ablation can measure
them one at a time:

  LEDGER   Before work starts, the model lists each deliverable path, its
           format, and the specific values a grader will check in it.
  GATE     The model cannot finish while a ledger deliverable is missing or
           empty. It gets the missing list and another turn (bounded).
  VERIFY   Once deliverables exist, the model re-opens each one and checks
           it against its requirements before the final message (once).
  COMPACT  Tool results older than the most recent turns are shortened in
           place, so 6-hour runs stay inside the context window.

Switch a mechanism off for an ablation with HARNESS_<NAME>=0, or change the
default in FLAGS below.
"""

import asyncio
import json
import os
import re
import shlex

import openai

import taskbridge

FLAGS = {"LEDGER": True, "GATE": True, "VERIFY": True, "COMPACT": True}


def on(name):
  return os.environ.get(f"HARNESS_{name}", "1" if FLAGS[name] else "0") == "1"


MODEL = os.environ["MODEL_NAME"]
MAX_EFFORT_MODELS = ("claude", "glm", "gpt-6", "deepseek-v4")
EFFORT = os.environ.get("REASONING_EFFORT") or (
    "max" if any(m in MODEL.lower() for m in MAX_EFFORT_MODELS) else "high"
)
WRAP_UP_SEC = 240
WRAP_UP = {"role": "user", "content": "Time is almost up. Stop and reply with your summary."}
RESULT_CHARS = 20_000
RETRY_WAITS = (5, 15, 30, 60, 120)
MAX_OUTPUT_TOKENS = int(os.environ.get("MAX_OUTPUT_TOKENS", "32000"))
MAX_NUDGES = 3
MAX_MISSING_ROUNDS = 2
KEEP_RECENT = 24          # messages kept verbatim by COMPACT
OLD_RESULT_CHARS = 800    # older tool results are cut to this many characters
CACHE_MARK = "claude" in MODEL.lower()
CONTEXT_FULL = re.compile(
    r"context.?(length|window)|prompt is too long|maximum prompt length"
    r"|exceed[^.]{0,40}(token|context)",
    re.I,
)
CUT_NOTE = "\n[... cut to save context; run the command again if you need it]"

client = openai.AsyncOpenAI(max_retries=5, timeout=1800)

SYSTEM = """You are an expert engineer working on a task in a Linux container with no internet access. Your tools act inside it, and bash starts in {workdir}. Read the task and the files it points to before you start. Compute with code, not by hand. Track units through every step and cite the code clause, table or drawing callout you rely on. Write each deliverable exactly where and in the format the task asks, then open it again to check it. Every number in a deliverable must match your calculation. When you are done, reply without calling a tool: a short summary of each deliverable, where it is, and the key results."""

LEDGER_SYSTEM = "You read engineering task descriptions and list their deliverables precisely. You output JSON only."

LEDGER_PROMPT = """List every deliverable this task asks for and what a grader will check in each. Reply with JSON only: no prose, no code fences.
{"deliverables": [{"path": "<path as the task names it>", "format": "<file type>", "requirements": ["<one specific number, name, unit, section or property the deliverable must have>"]}]}
Use the exact file names and formats the task states. If the task names no path, choose one that fits the format under the work directory. Keep each requirement short and literal."""

VERIFY_PROMPT = """Before you finish, check your work against the deliverable ledger:
{ledger}
For each deliverable: open the file again and confirm every requirement is met, with the right value and units. Fix anything wrong or missing. Then reply without calling a tool with your final summary, and name any requirement you could not meet and why."""

MISSING_PROMPT = "Not finished yet. These deliverables are missing or empty: {missing}. Create them now, then reply again."



def tool(name, description, **params):
  return {
      "type": "function",
      "function": {
          "name": name,
          "description": description,
          "parameters": {
              "type": "object",
              "properties": {k: {"type": v} for k, v in params.items()},
              "required": list(params),
          },
      },
  }


TOOLS = [
    tool("bash", "Run a bash command (120 s limit) and return its exit code and output.",
         command="string"),
    tool("read_file", "Read a text file.", path="string"),
    tool("write_file", "Create or overwrite a file; parent folders are created.",
         path="string", content="string"),
]


def clip(text):
  if len(text) <= RESULT_CHARS:
    return text
  half = RESULT_CHARS // 2
  return f"{text[:half]}\n[... {len(text) - RESULT_CHARS} characters cut ...]\n{text[-half:]}"


def marked(messages):
  """Adds Claude's cache_control markers on a copy; other providers cache automatically."""
  if not CACHE_MARK:
    return messages
  out = list(messages)
  for i in {0, len(out) - 1}:
    m, content = out[i], out[i].get("content")
    if isinstance(content, str) and content:
      out[i] = {**m, "content": [{"type": "text", "text": content,
                                  "cache_control": {"type": "ephemeral"}}]}
    else:
      out[i] = {**m, "cache_control": {"type": "ephemeral"}}
  return out


def shrink(messages, keep, cut):
  """COMPACT: shortens tool results older than the last `keep` messages. Returns the count."""
  changed = 0
  edge = max(2, len(messages) - keep)
  for m in messages[2:edge]:  # skip the system prompt and the task
    content = m.get("content")
    if m.get("role") == "tool" and isinstance(content, str) and len(content) > cut + len(CUT_NOTE):
      if CUT_NOTE.strip() not in content:
        m["content"] = content[:cut] + CUT_NOTE
        changed += 1
  return changed


async def recover(session, messages, exc, waits):
  """Handles a failed model call. Returns True to retry, False to re-raise."""
  status = getattr(exc, "status_code", None)
  if status == 400 and CONTEXT_FULL.search(str(exc)):
    changed = shrink(messages, KEEP_RECENT // 2, 300)
    if changed:
      await session.log(f"context full: shortened {changed} tool results")
    return changed > 0
  wait = next(waits, None)
  if wait is None or not (status is None or status in (408, 409, 429) or status >= 500):
    return False
  left = session.time_left()
  if left is not None and left > WRAP_UP_SEC:
    wait = min(wait, left - WRAP_UP_SEC)
  await session.log(f"model call failed ({str(exc)[:200]}); again in {wait:.0f} s")
  await asyncio.sleep(wait)
  return True


async def complete(session, messages, tools, tool_choice, timeout):
  """One model call with retries. Returns the first choice of the reply."""
  waits = iter(RETRY_WAITS)
  while True:
    kwargs = {"model": MODEL, "messages": marked(messages), "reasoning_effort": EFFORT,
              "max_completion_tokens": MAX_OUTPUT_TOKENS}
    if tools:
      kwargs["tools"] = tools
      kwargs["tool_choice"] = tool_choice or "auto"
    try:
      reply = await asyncio.wait_for(client.chat.completions.create(**kwargs), timeout)
    except openai.APIError as exc:
      if await recover(session, messages, exc, waits):
        continue
      raise
    if reply.usage:
      details = getattr(reply.usage, "prompt_tokens_details", None)
      await session.usage(MODEL, reply.usage.prompt_tokens, reply.usage.completion_tokens,
                          getattr(details, "cached_tokens", 0) or 0)
    return reply.choices[0]


def parse_ledger(text):
  start, end = text.find("{"), text.rfind("}")
  if start < 0 or end <= start:
    return []
  try:
    data = json.loads(text[start:end + 1])
  except ValueError:
    return []
  items = data.get("deliverables") if isinstance(data, dict) else None
  if not isinstance(items, list):
    return []
  ledger = []
  for d in items[:30]:
    if not isinstance(d, dict) or not isinstance(d.get("path"), str) or not d["path"].strip():
      continue
    reqs = d.get("requirements") if isinstance(d.get("requirements"), list) else []
    ledger.append({"path": d["path"].strip(), "format": str(d.get("format") or ""),
                   "requirements": [str(r) for r in reqs[:20]]})
  return ledger


def render_ledger(ledger):
  lines = []
  for i, d in enumerate(ledger, 1):
    reqs = "; ".join(d["requirements"]) or "as the task describes"
    lines.append(f"{i}. {d['path']} ({d['format']}): {reqs}")
  return "\n".join(lines)


async def build_ledger(session):
  messages = [
      {"role": "system", "content": LEDGER_SYSTEM},
      {"role": "user", "content": session.instruction + "\n\n" + LEDGER_PROMPT},
  ]
  try:
    choice = await complete(session, messages, None, None, None)
  except (openai.APIError, asyncio.TimeoutError) as exc:
    await session.log(f"ledger skipped: {str(exc)[:200]}")
    return []
  ledger = parse_ledger(choice.message.content or "")
  await session.log(f"ledger: {len(ledger)} deliverables")
  return ledger


def _exists_check(path):
  q = shlex.quote(path)
  return (f'if [ -d {q} ]; then [ -n "$(ls -A {q} 2>/dev/null)" ] || echo {q}; '
          f'else [ -s {q} ] || echo {q}; fi')


async def missing_deliverables(session, ledger):
  script = "; ".join(_exists_check(d["path"]) for d in ledger)
  try:
    result = await session.exec(script, timeout_sec=60)
  except taskbridge.TaskError:
    return []
  return [line.strip() for line in result["output"].splitlines() if line.strip()]


async def run_tool(session, fn):
  name = fn["name"]
  try:
    args = json.loads(fn["arguments"] or "{}")
    if not isinstance(args, dict):
      raise TypeError("not a JSON object")
    fn["arguments"] = json.dumps(args, allow_nan=False)
  except (TypeError, ValueError) as exc:
    fn["arguments"] = "{}"
    return f"error: the arguments are not a JSON object ({exc}); send the call again"
  try:
    if name == "bash":
      result = await session.exec(args["command"])
      return clip(f"exit code {result['exit_code']}\n{result['output']}")
    if name == "read_file":
      return clip((await session.read_file(args["path"])).decode("utf-8", "replace"))
    if name == "write_file":
      size = await session.write_file(args["path"], args["content"])
      return f"wrote {size} bytes to {args['path']}"
    return f"error: there is no tool named {name}"
  except (taskbridge.TaskError, KeyError, ValueError) as exc:
    return f"error: {type(exc).__name__}: {exc}"


def keep_turn(messages, message):
  """Stores an assistant turn that has text, so the next user note follows it."""
  if message.content:
    messages.append(message.model_dump(exclude_none=True))


async def solve(session):
  try:
    return await _solve(session)
  except asyncio.TimeoutError:
    return session.final_message or "Ran out of time; the deliverables written so far are in the container."


async def _solve(session):
  ledger = await build_ledger(session) if on("LEDGER") else []
  task_text = session.instruction
  if ledger:
    task_text += "\n\nDeliverable ledger (checked before you finish):\n" + render_ledger(ledger)
  messages = [
      {"role": "system", "content": SYSTEM.format(workdir=session.workdir)},
      {"role": "user", "content": task_text},
  ]
  missing_rounds, verified, nudges, head = 0, False, 0, ""
  while True:
    left = session.time_left()
    wrap_up = left is not None and left < WRAP_UP_SEC
    if wrap_up and messages[-1:] != [WRAP_UP]:
      messages.append(dict(WRAP_UP))
    if on("COMPACT"):
      shrink(messages, KEEP_RECENT, OLD_RESULT_CHARS)
    timeout = None if left is None or wrap_up else left - WRAP_UP_SEC
    try:
      choice = await complete(session, messages, TOOLS, "none" if wrap_up else "auto", timeout)
    except asyncio.TimeoutError:
      continue  # the wrap-up starts on the next pass
    message, cut = choice.message, choice.finish_reason == "length"
    text = head + (message.content or "")
    if text:
      session.final_message = text
    turn = message.model_dump(exclude_none=True)

    if wrap_up or not message.tool_calls:
      if wrap_up:
        return session.final_message
      if ledger and on("GATE"):
        missing = await missing_deliverables(session, ledger)
        if missing and missing_rounds < MAX_MISSING_ROUNDS:
          missing_rounds += 1
          await session.log(f"gate: {len(missing)} deliverables missing")
          keep_turn(messages, message)
          messages.append({"role": "user",
                           "content": MISSING_PROMPT.format(missing=", ".join(missing))})
          head = ""
          continue
      if ledger and on("VERIFY") and not verified:
        verified = True
        keep_turn(messages, message)
        messages.append({"role": "user",
                         "content": VERIFY_PROMPT.format(ledger=render_ledger(ledger))})
        head = ""
        continue
      if (message.content and not cut) or nudges == MAX_NUDGES:
        return session.final_message
      nudges, head = nudges + 1, text
      if message.content:  # cut off at the output limit
        messages.append(turn)
      messages.append({"role": "user",
                       "content": "Your reply was cut off; continue where it stopped."
                       if cut else "Continue the task, and finish with your summary."})
      continue

    nudges, head = 0, ""
    messages.append(turn)
    for call in turn["tool_calls"]:
      await session.log(f"{call['function']['name']} {call['function']['arguments'][:200]}")
      content = await run_tool(session, call["function"])
      messages.append({"role": "tool", "tool_call_id": call["id"], "content": content})
    if left is not None:
      messages[-1]["content"] += f"\n[{int(session.time_left() // 60)} minutes left]"


if __name__ == "__main__":
  taskbridge.run(solve)
