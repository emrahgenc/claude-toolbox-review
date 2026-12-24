# Setup — the first round's groundwork

`$S` and the data folder are defined in SKILL.md.

1. `python3 -I $S/config.py init` creates the data folder and puts the charter template there if missing.
2. One `AskUserQuestion` call, plain language (wording rules in `references/decide.md`): report language (auto / a language); forge
   (none / GitLab / GitHub — explain that it measures how the user's own merge/pull requests fare in review, read
   only, through `glab` or `gh` with their login; ask the host for self-hosted GitLab or GitHub Enterprise); team
   repositories to read (read only, findings stay in the report) — ask for paths or "none"; how long to keep collected
   episodes (90 days recommended).
3. Write `config.json` with only the answers that differ from `defaults/config.json`; keep paths as the user wrote them
   (`~` stays `~`). Mention the other keys in one line (`process_paths`, `prod_markers`, `watchers`, `evidence_folders`,
   `commit_prefix`, `maintained`: the folders of plugins and skills the user develops outside `~/.claude`).
4. Run `python3 -I $S/config.py` again: a folder it reports as NOT FOUND is a wrong path, ask for the right one. Then run
   `python3 -I $S/inventory.py` and show what will be maintained: every skill and agent by name, not only a number or
   examples, then plugins and hooks in a line. Say also what it found and will not maintain (installed plugins, project
   folders). Ask whether a project folder among them is the user's own rather than a team's; if so, add its
   `.claude/skills` and `.claude/agents` to `maintained.extra_skill_dirs` and `maintained.extra_agent_dirs`.
5. Offer a weekly unattended round. Create it only on a yes: in the desktop app with the scheduled-tasks tool, elsewhere
   tell the user how (cron, launchd or a timer). Not in the cloud (`/schedule`): transcripts and
   setup are on this machine only. The prompt is "Run the skill toolbox-review:scheduled", **not**
   `/toolbox-review:review --scheduled`: that skill starts only when a person types it, and a task that names it gets the
   words instead of the skill. (`claude -p "/toolbox-review:scheduled"` counts as typed.) A task from an earlier setup
   that still does: offer to correct its prompt. Say that scheduled runs only write a report, and that whatever
   asks for permission is refused when nobody can answer: starting the skill, reading files outside the task's folder, the
   web scan, and every write under a `.claude` folder, whatever the allow rules. So the task needs a permission mode that
   decides by itself (auto), or the data folder elsewhere and a few allow rules:
   `${CLAUDE_PLUGIN_ROOT}/docs/configuration.md`, "Unattended rounds and permissions". The choice is the user's; do not
   change their settings for it.
6. Ask the user to read and adjust `CHARTER.md` §2, §5 and §10; the first round will ask "charter questions" anyway.
