#!/usr/bin/env python3
"""Downloads one PLE dev task folder from Hugging Face over plain HTTP.

Why this exists: the kit's own download (huggingface_hub snapshot_download)
was refused with GatedRepoError in every CI run, while the same token read the
dataset over HTTP (HTTP 200 for the dataset info and for the README). This
script fetches the task's files directly with curl, so the kit can run with
--tasks-dir and never touches the library download path.

It refuses to continue if the dataset is not at the pinned commit, so the
files always match the commit the kit was reviewed against.

Usage (the token is read from the HF_TOKEN environment variable only):
  HF_TOKEN=... python3 ci/fetch_task.py <task-id> <dest-dir> --repo REPO --rev SHA
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request


def die(message):
    print(f"fetch_task: {message}", file=sys.stderr)
    sys.exit(1)


def get_json(url, token):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def fetch_file(url, token, out):
    out.parent.mkdir(parents=True, exist_ok=True)
    # Errors are reported without the command line, which holds the token.
    cmd = ["curl", "-fsSL", "--retry", "6", "--retry-delay", "10", "--retry-all-errors",
           "-H", f"Authorization: Bearer {token}", "-o", str(out), url]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as exc:
        die(f"download failed for {out.name} (curl exit {exc.returncode})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("dest")
    ap.add_argument("--repo", required=True)
    ap.add_argument("--rev", required=True)
    ap.add_argument("--base", default="https://huggingface.co", help=argparse.SUPPRESS)
    args = ap.parse_args()

    token = os.environ.get("HF_TOKEN", "").strip()
    if not token:
        die("HF_TOKEN is empty or not set")

    try:
        info = get_json(f"{args.base}/api/datasets/{args.repo}", token)
    except urllib.error.HTTPError as exc:
        die(f"Hugging Face returned HTTP {exc.code} for the dataset info; "
            "check that HF_TOKEN is the current token of an account that was granted access")
    except urllib.error.URLError as exc:
        die(f"could not reach Hugging Face: {exc.reason}")
    if info.get("sha") != args.rev:
        die(f"dataset is at commit {str(info.get('sha'))[:12]}, not the pinned "
            f"{args.rev[:12]}; update DATASET_REV in the workflow after reviewing the change")

    prefix = f"tasks/{args.task}/"
    files = [s["rfilename"] for s in info.get("siblings", []) if s.get("rfilename", "").startswith(prefix)]
    if not files:
        die(f"the dataset at {args.rev[:12]} has no files under {prefix}")

    dest = pathlib.Path(args.dest) / args.task
    for name in files:
        url = f"{args.base}/datasets/{args.repo}/resolve/{args.rev}/{urllib.parse.quote(name)}"
        fetch_file(url, token, dest / name[len(prefix):])

    if not (dest / "task.toml").is_file():
        die(f"task.toml is missing for {args.task} after download")
    print(f"fetch_task: {len(files)} files for {args.task} at commit {args.rev[:12]}")


if __name__ == "__main__":
    main()
