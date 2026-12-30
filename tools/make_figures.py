"""Builds the Kaggle writeup figures.

  python tools/make_figures.py            # diagram + cover need no data
  python tools/make_figures.py --results results/

Reads results/ablation.csv and results/failures.csv (fill the templates from
your real dev runs; never type numbers you have not measured). Writes PNGs to
figures/.
"""
import argparse
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image, ImageDraw, ImageFont

FIG = "figures"


def box(ax, x, y, w, h, text, color):
  ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.02",
                              fc=color, ec="#333", lw=1.2))
  ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=9.5, wrap=True)


def arrow(ax, x1, y1, x2, y2):
  ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
              arrowprops=dict(arrowstyle="->", lw=1.3, color="#333"))


def architecture():
  fig, ax = plt.subplots(figsize=(11, 6.2))
  ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
  ax.text(0.5, 0.97, "Ledger harness: control loop and tools", ha="center", fontsize=14, weight="bold")
  box(ax, 0.02, 0.72, 0.2, 0.14, "1. Ledger\nlist deliverables,\nformat, checkable values", "#dbe9ff")
  box(ax, 0.30, 0.72, 0.2, 0.14, "2. Tool loop\nmodel call, then\nbash / read / write", "#e4f5e1")
  box(ax, 0.58, 0.72, 0.2, 0.14, "3. Completion gate\nmissing or empty?\nreturn to loop", "#fde7c9")
  box(ax, 0.84, 0.72, 0.14, 0.14, "4. Verify\nre-open each\ndeliverable once", "#f7d6e6")
  arrow(ax, 0.22, 0.79, 0.30, 0.79)
  arrow(ax, 0.50, 0.79, 0.58, 0.79)
  arrow(ax, 0.78, 0.79, 0.84, 0.79)
  arrow(ax, 0.68, 0.72, 0.40, 0.72)  # gate sends the model back to the loop
  box(ax, 0.02, 0.36, 0.3, 0.18, "COMPACT\nshorten tool results older\nthan the last 24 messages", "#eeeeee")
  box(ax, 0.36, 0.36, 0.28, 0.18, "Time guard\nwrap-up at 240 s left;\nstop tool use", "#eeeeee")
  box(ax, 0.68, 0.36, 0.30, 0.18, "Recovery\nretry 429/5xx with backoff;\ncut context on 400 overflow", "#eeeeee")
  box(ax, 0.02, 0.04, 0.3, 0.16, "Task container\n(bash, files, MCP apps)\nread-only /opt/harness", "#fff4c2")
  box(ax, 0.36, 0.04, 0.28, 0.16, "Sponsored model\nvia evaluator proxy\n(OPENAI_BASE_URL)", "#fff4c2")
  box(ax, 0.68, 0.04, 0.30, 0.16, "Evaluator (WebSocket)\nsends task, receives\nrequests and done", "#fff4c2")
  arrow(ax, 0.17, 0.36, 0.17, 0.20)
  arrow(ax, 0.50, 0.36, 0.50, 0.20)
  ax.text(0.5, 0.60, "every model call and tool call passes through the control loop above",
          ha="center", fontsize=9, style="italic", color="#555")
  fig.savefig(os.path.join(FIG, "fig_architecture.png"), dpi=200, bbox_inches="tight")
  plt.close(fig)


def cover():
  """560x280 cover. Kaggle's square thumbnail crop keeps roughly x 31 to 310,
  so all text sits inside x 50 to 290 and is centred on x 170."""
  W, H = 560, 280
  img = Image.new("RGB", (W, H), (18, 32, 52))
  d = ImageDraw.Draw(img)
  bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
  plain = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
  title_f = ImageFont.truetype(bold, 28)
  sub_f = ImageFont.truetype(plain, 15)
  tag_f = ImageFont.truetype(bold, 13)
  CX = 170
  lines = [
      (title_f, "Ledger Harness", (255, 255, 255), 78),
      (sub_f, "Deliverable checks", (180, 210, 255), 122),
      (sub_f, "before the agent finishes", (180, 210, 255), 144),
      (tag_f, "PLE Agent Harness", (255, 200, 120), 200),
      (tag_f, "Google-sponsored model", (255, 200, 120), 220),
  ]
  for font, text, colour, y in lines:
    w = d.textlength(text, font=font)
    d.text((CX - w / 2, y), text, font=font, fill=colour)
  img.save(os.path.join(FIG, "cover_560x280.png"))

def read_rows(path):
  if not os.path.exists(path):
    raise SystemExit(f"missing {path}: fill it from your dev runs first")
  with open(path, newline="") as f:
    rows = [r for r in csv.DictReader(f) if any((v or "").strip() for v in r.values())]
  if not rows:
    raise SystemExit(f"{path} has no rows yet: fill it from your dev runs first")
  return rows


def score_vs_cost(results):
  rows = read_rows(os.path.join(results, "ablation.csv"))
  fig, ax = plt.subplots(figsize=(8, 5))
  for r in rows:
    x, y = float(r["cost_per_task_usd"]), float(r["dev_score"])
    ax.scatter(x, y, s=60, zorder=3)
    ax.annotate(r["config"], (x, y), textcoords="offset points", xytext=(6, 4), fontsize=9)
  ax.set_xlabel("Mean cost per dev task (USD)")
  ax.set_ylabel("Dev score, 29 tasks (0 to 1)")
  ax.set_title("Score vs cost on the 29 public dev tasks")
  ax.grid(alpha=0.3)
  fig.savefig(os.path.join(FIG, "fig_score_vs_cost.png"), dpi=200, bbox_inches="tight")
  plt.close(fig)


def failures(results):
  rows = read_rows(os.path.join(results, "failures.csv"))
  labels = [f"{r['discipline']}: {r['failure_type']}" for r in rows]
  counts = [int(r["count"]) for r in rows]
  fig, ax = plt.subplots(figsize=(9, 5))
  ax.barh(labels, counts, color="#4a7bd1")
  ax.invert_yaxis()
  ax.set_xlabel("Failed dev tasks (count)")
  ax.set_title("Dev-set failure breakdown after the submitted configuration")
  ax.grid(axis="x", alpha=0.3)
  fig.savefig(os.path.join(FIG, "fig_failure_breakdown.png"), dpi=200, bbox_inches="tight")
  plt.close(fig)


if __name__ == "__main__":
  ap = argparse.ArgumentParser()
  ap.add_argument("--results", default=None)
  args = ap.parse_args()
  os.makedirs(FIG, exist_ok=True)
  architecture()
  cover()
  print("wrote fig_architecture.png and cover_560x280.png")
  if args.results:
    score_vs_cost(args.results)
    failures(args.results)
    print("wrote score-vs-cost and failure figures")
