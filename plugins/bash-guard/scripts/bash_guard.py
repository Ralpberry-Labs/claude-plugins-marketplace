#!/usr/bin/env python3
"""bash-guard: PreToolUse hook that denies destructive shell commands.

Built-in rules cover the classics. A project can add its own rules, or turn
built-in ones off, in .claude/bash-guard.json at the project root:

  {
    "deny": [{"pattern": "\\\\bterraform\\\\s+destroy\\\\b", "reason": "Use the pipeline."}],
    "ask":  [{"pattern": "\\\\bkubectl\\\\s+delete\\\\b", "reason": "Deleting cluster resources."}],
    "disable": ["chmod-777"]
  }

"deny" blocks the call; "ask" forces a permission prompt even if an allow rule matches.
"""
import json
import os
import re
import sys

BUILTIN = [
    ("rm-root", r"\brm\s+-[a-zA-Z]*(rf|fr)[a-zA-Z]*\s+(--no-preserve-root\s+)?(/|~|\$HOME)(\*|/)?(\s|$)",
     "Recursive delete of / or the home directory."),
    ("force-push", r"\bgit\s+push\b(?=[^;&|]*\s(--force|-f)(\s|$))",
     "Force-push. Use --force-with-lease on your own branch instead."),
    ("push-main-force", r"\bgit\s+push\b[^;&|]*\b(main|master)\b[^;&|]*--force",
     "Force-push involving main/master."),
    ("reset-hard-remote", r"\bgit\s+reset\s+--hard\s+\S*/(main|master)\b",
     "Hard reset to the remote default branch discards local commits."),
    ("git-clean-force", r"\bgit\s+clean\s+-[a-zA-Z]*f",
     "git clean -f permanently deletes untracked files."),
    ("pipe-to-shell", r"\b(curl|wget)\b[^;&|]*\|\s*(sudo\s+)?(sh|bash|zsh)\b",
     "Downloading and executing a script in one step."),
    ("chmod-777", r"\bchmod\s+(-R\s+)?0?777\b", "World-writable permissions."),
    ("raw-disk-write", r"\bdd\b[^;&|]*\bof=/dev/", "Writing directly to a device."),
    ("mkfs", r"\bmkfs(\.[a-z0-9]+)?\b", "Creating a filesystem erases the device."),
    ("sql-drop", r"(?i)\b(drop\s+(database|schema|table)|truncate\s+table)\b",
     "Destructive SQL statement."),
]


def load_project_config(project_dir):
    path = os.path.join(project_dir or ".", ".claude", "bash-guard.json")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def evaluate(command, config=None):
    """Return (decision, reason) where decision is 'deny', 'ask' or None."""
    config = config or {}
    disabled = set(config.get("disable", []))
    for rule_id, pattern, reason in BUILTIN:
        if rule_id not in disabled and re.search(pattern, command):
            return "deny", f"[{rule_id}] {reason}"
    for kind in ("deny", "ask"):
        for rule in config.get(kind, []):
            try:
                if re.search(rule["pattern"], command):
                    return kind, f"[project] {rule.get('reason', 'Matched a project rule.')}"
            except (re.error, KeyError, TypeError):
                continue
    return None, None


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    if payload.get("tool_name") != "Bash":
        return 0
    command = (payload.get("tool_input") or {}).get("command", "")
    config = load_project_config(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd"))
    decision, reason = evaluate(command, config)
    if decision:
        json.dump({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": f"bash-guard {reason}",
        }}, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
