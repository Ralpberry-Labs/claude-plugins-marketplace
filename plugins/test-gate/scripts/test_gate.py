#!/usr/bin/env python3
"""test-gate: Stop hook that keeps Claude working while tests fail.

Runs only when code files changed since the last commit (git status), so pure
Q&A turns stay fast. The test command comes from, in order:
  1. .claude/test-gate.json  {"command": "pytest -q -x", "timeout": 300, "enabled": true}
  2. auto-detection (package.json test script, pytest, go test, cargo test, make test)
If no command is found, the hook does nothing.
"""
import json
import os
import shlex
import subprocess
import sys

CODE_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs", ".rb", ".java",
            ".kt", ".cs", ".php", ".swift", ".c", ".cc", ".cpp", ".h", ".vue", ".svelte"}


def load_config(root):
    try:
        with open(os.path.join(root, ".claude", "test-gate.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def detect_command(root):
    pkg = os.path.join(root, "package.json")
    if os.path.exists(pkg):
        try:
            with open(pkg, encoding="utf-8") as f:
                scripts = json.load(f).get("scripts", {})
            test = scripts.get("test", "")
            if test and "no test specified" not in test:
                runner = "pnpm" if os.path.exists(os.path.join(root, "pnpm-lock.yaml")) else \
                         "yarn" if os.path.exists(os.path.join(root, "yarn.lock")) else \
                         "bun" if os.path.exists(os.path.join(root, "bun.lock")) else "npm"
                return [runner, "test"] if runner != "npm" else ["npm", "test", "--silent"]
        except (OSError, json.JSONDecodeError):
            pass
    if any(os.path.exists(os.path.join(root, f)) for f in ("pytest.ini", "conftest.py", "tox.ini")) or \
       _file_contains(os.path.join(root, "pyproject.toml"), "[tool.pytest"):
        return ["python3", "-m", "pytest", "-q", "-x"]
    if os.path.exists(os.path.join(root, "go.mod")):
        return ["go", "test", "./..."]
    if os.path.exists(os.path.join(root, "Cargo.toml")):
        return ["cargo", "test", "--quiet"]
    if _file_contains(os.path.join(root, "Makefile"), "\ntest:"):
        return ["make", "test"]
    return None


def _file_contains(path, needle):
    try:
        with open(path, encoding="utf-8") as f:
            return needle in "\n" + f.read()
    except OSError:
        return False


def code_changed(root):
    try:
        out = subprocess.run(["git", "-C", root, "status", "--porcelain"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return True  # not sure: be safe and run tests
    if out.returncode != 0:
        return True
    return any(os.path.splitext(l[3:].strip().strip('"'))[1] in CODE_EXT for l in out.stdout.splitlines())


def decide(stop_hook_active, returncode, output, max_lines=60):
    if stop_hook_active or returncode == 0:
        return None
    tail = "\n".join(output.strip().splitlines()[-max_lines:])
    return {"decision": "block",
            "reason": "test-gate: the test suite is failing. Fix the failures (or explain why they are "
                      "unrelated to your change) before finishing.\n\n" + tail}


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    if payload.get("stop_hook_active"):
        return 0
    root = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()
    cfg = load_config(root)
    if cfg.get("enabled") is False or not code_changed(root):
        return 0
    cmd = shlex.split(cfg["command"]) if cfg.get("command") else detect_command(root)
    if not cmd:
        return 0
    try:
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=int(cfg.get("timeout", 300)))
        rc, out = proc.returncode, proc.stdout + proc.stderr
    except subprocess.TimeoutExpired:
        rc, out = 1, f"Tests timed out after {cfg.get('timeout', 300)}s: {' '.join(cmd)}"
    except OSError as exc:
        if cfg.get("command"):  # the user configured it, so tell them it is broken
            json.dump({"systemMessage": f"test-gate: cannot run {' '.join(cmd)}: {exc}"}, sys.stdout)
        return 0
    result = decide(False, rc, out)
    if result:
        json.dump(result, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
