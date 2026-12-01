---
name: pr-description
description: Draft a pull request title and description from the branch diff and commits - summary, changes, testing, risks. Use when the user is about to open a PR, asks for a PR description, or says "write up this branch".
argument-hint: "[base-branch]"
allowed-tools: Bash(git diff *) Bash(git log *) Bash(git merge-base *) Bash(git rev-parse *)
---

# Pull request description

Base branch: `$ARGUMENTS` (use `main` if empty; if `main` does not exist, try `master`).

## Gather
1. `git log --oneline <base>..HEAD` - the commits on this branch.
2. `git diff --stat <base>...HEAD` then `git diff <base>...HEAD` - the actual change (three dots: compare against the merge base).
3. Look for a linked issue in branch name or commit messages (`#123`, `ABC-123`).
4. If a `.github/pull_request_template.md` exists, fill that template instead of the one below.

## Write

```markdown
<Title: imperative, under ~70 chars, no type prefix unless the repo uses one>

## Summary
One or two sentences: what this PR does and why.

## Changes
- Bullet per logical change, user-visible effects first.

## How to test
1. Exact steps or commands a reviewer can run.

## Risks and rollout
- What could break, migrations, feature flags, config changes. "None" is a valid answer.

Closes #<issue>   (only if you found a real issue number)
```

## Rules
- Describe what the diff does, not what the commits say; commits can be stale.
- Call out anything reviewers should look at closely (security-sensitive code, schema changes, deleted tests).
- Never invent issue numbers, screenshots or test results.
- Output the Markdown only. Do not run `gh pr create` unless the user asks.
