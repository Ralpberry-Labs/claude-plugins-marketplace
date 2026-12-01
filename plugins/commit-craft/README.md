# commit-craft

Two skills for Claude Code:

- `/commit-craft:commit [context]` - Conventional Commits message from the staged diff, in your repo's style. Commits only when you ask.
- `/commit-craft:pr-description [base]` - pull request title and description from the branch diff against its merge base; fills `.github/pull_request_template.md` if present.

Install: `claude plugin install commit-craft@ralpberry-plugins`
