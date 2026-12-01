# work-log

- A `Stop` hook records one line per finished Claude turn (time, first line of the final message, modified files) in `${CLAUDE_PLUGIN_DATA}/logs/<project>.jsonl`. Nothing is written to your repository.
- `/work-log:standup [days]` turns the log plus your recent commits into a Yesterday / Today / Blockers update.

Install: `claude plugin install work-log@ralpberry-plugins`

View the raw log: `python3 <plugin-root>/scripts/work_log.py show --days 7` (run from the project directory). Delete the log file to clear it.
