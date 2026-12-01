#!/usr/bin/env python3
"""work-log: append one line per finished Claude turn to a private per-project log.

  record          read Stop-hook JSON on stdin and append an entry
  show [--days N] print entries from the last N days (default 1) for the project

Logs live in $CLAUDE_PLUGIN_DATA/logs/<project-slug>.jsonl (falls back to
~/.claude/work-log/), never inside the repository.
"""
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta


def log_dir():
    base = os.environ.get("CLAUDE_PLUGIN_DATA") or os.path.join(os.path.expanduser("~"), ".claude", "work-log")
    path = os.path.join(base, "logs")
    os.makedirs(path, exist_ok=True)
    return path


def slug(project_dir):
    return re.sub(r"[^A-Za-z0-9_-]+", "-", os.path.abspath(project_dir)).strip("-")[-120:] or "default"


def summarize(message, limit=200):
    """First meaningful line of Claude's last message, trimmed."""
    for line in (message or "").splitlines():
        line = line.strip().lstrip("#>*- ").strip()
        if len(line) >= 3:
            return line[:limit] + ("..." if len(line) > limit else "")
    return ""


def changed_files(project_dir):
    try:
        out = subprocess.run(["git", "-C", project_dir, "status", "--porcelain"],
                             capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if out.returncode != 0:
        return []
    return [line[3:] for line in out.stdout.splitlines() if len(line) > 3][:20]


def record(payload, project_dir, now=None):
    summary = summarize(payload.get("last_assistant_message", ""))
    if not summary:
        return None
    entry = {"ts": (now or datetime.now()).isoformat(timespec="seconds"),
             "session": payload.get("session_id", ""),
             "summary": summary,
             "files": changed_files(project_dir)}
    path = os.path.join(log_dir(), slug(project_dir) + ".jsonl")
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return entry


def read_entries(project_dir, days=1, now=None):
    path = os.path.join(log_dir(), slug(project_dir) + ".jsonl")
    cutoff = (now or datetime.now()) - timedelta(days=days)
    entries = []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                    if datetime.fromisoformat(e["ts"]) >= cutoff:
                        entries.append(e)
                except (ValueError, KeyError):
                    continue
    except OSError:
        pass
    return entries


def main(argv):
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    if not argv or argv[0] == "record":
        try:
            payload = json.load(sys.stdin)
        except json.JSONDecodeError:
            return 0
        record(payload, payload.get("cwd") or project_dir)
        return 0
    if argv[0] == "show":
        days = int(argv[argv.index("--days") + 1]) if "--days" in argv else 1
        entries = read_entries(project_dir, days)
        if not entries:
            print(f"No work-log entries in the last {days} day(s) for {project_dir}.")
        for e in entries:
            files = f"  [{', '.join(e['files'][:5])}]" if e.get("files") else ""
            print(f"{e['ts']}  {e['summary']}{files}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
