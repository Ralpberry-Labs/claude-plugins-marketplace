---
name: commit
description: Write a Conventional Commits message for the staged changes and, if asked, commit. Use when the user says commit this, write a commit message, or asks to wrap up staged work.
argument-hint: "[extra context]"
allowed-tools: Bash(git diff *) Bash(git log *) Bash(git status *)
---

# Commit

Extra context from the user: $ARGUMENTS

## Context
- Staged files: !`git diff --cached --stat`
- Recent subjects: !`git log --oneline -10`

## Steps
1. If nothing is staged, tell the user and stop. Do not run `git add` unless they asked.
2. Read the full staged diff with `git diff --cached`.
3. If the diff mixes unrelated changes, propose how to split it (which files or hunks go together) instead of writing one vague message.
4. Write the message:
   - `type(scope): summary` - imperative, lowercase type, no trailing period, about 72 characters max.
   - Types: feat, fix, perf, refactor, test, docs, build, ci, chore, revert.
   - Body: why the change was needed and anything surprising. Wrap at 72 columns. Skip it for trivial changes.
   - Breaking changes: `!` after the type/scope and a `BREAKING CHANGE: <what to do>` footer.
   - Match the scope names and style already used in recent commits.
5. Show the message. Only commit if the user asked to, using a heredoc so newlines survive:
   ```bash
   git commit -F - <<'MSG'
   <message>
   MSG
   ```
