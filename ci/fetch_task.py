#!/usr/bin/env python3
"""Downloads one PLE dev task folder from Hugging Face, and says exactly why a file fails.

Route 1 (default): plain HTTP with curl and the token, one request per file.
  - 429 and 5xx responses are retried, honouring Retry-After (up to ~5 minutes).
  - Any other error (401, 403, 404, ...) stops at once and prints the status code
    and the server's X-Error-Code / X-Error-Message headers. The token is never printed.
Route 2 (fallback, per file): the official huggingface_hub library, the same
  library the kit uses, so a file that fails on route 1 is tried that way too.

It refuses to continue unless the dataset is at the pinned commit.

Usage: HF_TOKEN=... python3 ci/fetch_task.py <task-id> <dest-dir> --repo REPO --rev SHA
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

RETRY_STATUSES = {429, 500, 502, 503, 504}
BACKOFF = [5, 10, 20, 40, 80, 120, 120, 120]


def die(message):
    print(f"fetch_task: {message}", file=sys.stderr, flush=True)
    sys.exit(1)


def get_json(url, token):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def curl_get(url, token, out):
    """One GET with curl. Returns (status, headers_text). Writes the body to `out` on 200."""
    out.parent.mkdir(parents=True, exist_ok=True)
    head = out.with_suffix(out.suffix + ".headers")
    cmd = ["curl", "-sS", "-L", "-D", str(head), "-o", str(out),
           "-w", "%{http_code}", "-H", f"Authorization: Bearer {token}", url]
    res = subprocess.run(cmd, capture_output=True, text=True)
    status = int(res.stdout.strip() or 0) if res.returncode == 0 else 0
    headers = head.read_text(errors="replace") if head.exists() else ""
    head.unlink(missing_ok=True)
    if status != 200:
        out.unlink(missing_ok=True)
    return status, headers


def header(headers, name):
    for line in headers.splitlines():
        if line.lower().startswith(name.lower() + ":"):
            return line.split(":", 1)[1].strip()
    return ""


def fetch_route1(url, token, out, name):
    attempt = 0
    while True:
        status, headers = curl_get(url, token, out)
        if status == 200:
            return None
        if status in RETRY_STATUSES and attempt < len(BACKOFF):
            wait = int(header(headers, "retry-after") or BACKOFF[attempt])
            print(f"  {name}: HTTP {status}, waiting {wait}s before retry {attempt + 1}", flush=True)
            time.sleep(min(wait, 300))
            attempt += 1
            continue
        return (status, header(headers, "x-error-code"), header(headers, "x-error-message"))


def fetch_route2(repo, rev, name, prefix, dest, token):
    """Fallback through the library the kit uses, into a temporary folder.
    Copies the file into dest and returns None, or returns an error text."""
    try:
        from huggingface_hub import hf_hub_download
    except ImportError:
        return "huggingface_hub is not installed in this step"
    tmp = dest.parent / ".hf_fallback"
    try:
        got = hf_hub_download(repo_id=repo, repo_type="dataset", revision=rev, filename=name,
                              local_dir=str(tmp), token=token)
    except Exception as exc:  # report the library's own error class and HTTP status
        code = getattr(getattr(exc, "response", None), "status_code", "?")
        return f"{type(exc).__name__} (HTTP {code})"
    target = dest / name[len(prefix):]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(pathlib.Path(got).read_bytes())
    return None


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
        die(f"Hugging Face returned HTTP {exc.code} for the dataset info; check HF_TOKEN")
    except urllib.error.URLError as exc:
        die(f"could not reach Hugging Face: {exc.reason}")
    if info.get("sha") != args.rev:
        die(f"dataset is at commit {str(info.get('sha'))[:12]}, not the pinned {args.rev[:12]}; "
            "update DATASET_REV after reviewing the change")

    prefix = f"tasks/{args.task}/"
    names = [s["rfilename"] for s in info.get("siblings", []) if s.get("rfilename", "").startswith(prefix)]
    if not names:
        die(f"the dataset at {args.rev[:12]} has no files under {prefix}")

    dest_root = pathlib.Path(args.dest)
    dest = dest_root / args.task
    failures = []
    for n, name in enumerate(names, 1):
        url = f"{args.base}/datasets/{args.repo}/resolve/{args.rev}/{urllib.parse.quote(name)}"
        result = fetch_route1(url, token, dest / name[len(prefix):], name)
        if result is None:
            time.sleep(0.2)  # keep the request rate gentle
            continue
        status, xcode, xmsg = result
        print(f"  route 1 failed: {name} -> HTTP {status} X-Error-Code={xcode or '-'} "
              f"X-Error-Message={xmsg or '-'}", flush=True)
        err = fetch_route2(args.repo, args.rev, name, prefix, dest, token)
        if err is None:
            print(f"  route 2 (huggingface_hub) succeeded for {name}", flush=True)
        else:
            print(f"  route 2 also failed for {name}: {err}", flush=True)
            failures.append(name)

    shutil_rm = dest_root / ".hf_fallback"
    if shutil_rm.exists():
        import shutil
        shutil.rmtree(shutil_rm, ignore_errors=True)

    if failures:
        die(f"{len(failures)} file(s) could not be downloaded by either route: {', '.join(failures[:5])}")
    if not (dest / "task.toml").is_file():
        die(f"task.toml is missing for {args.task} after download")
    print(f"fetch_task: {len(names)} files for {args.task} at commit {args.rev[:12]}", flush=True)


if __name__ == "__main__":
    main()
