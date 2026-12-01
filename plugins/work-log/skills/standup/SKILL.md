---
name: standup
description: Write a standup update (yesterday, today, blockers) from the work-log entries and recent git commits for this project. Use when the user asks for a standup, daily update, status update or "what did I do yesterday".
argument-hint: "[days, default 1]"
allowed-tools: Bash(python3 *) Bash(git log *)
---

# Standup

## Data
- Work log: !`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/work_log.py" show --days 1`
- Commits by me in the last day: !`git log --since="1 day ago" --author="$(git config user.email)" --oneline`

If the user passed a number of days ($ARGUMENTS), rerun the work-log command with `--days <n>` and adjust the git `--since`.

## Write

```
Yesterday:
- <outcome-focused bullet, merged from log entries and commits>
Today:
- <next step implied by unfinished work, or ask the user>
Blockers:
- <only real blockers mentioned in the log; otherwise "None">
```

Rules: group related entries into one bullet; describe outcomes ("fixed flaky login test"), not activity ("ran tests"); maximum 5 bullets per section; do not invent work that is not in the log or commits. If both sources are empty, say so and ask the user what they worked on.
