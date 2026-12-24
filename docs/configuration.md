# Configuration

All settings live in `~/.claude/toolbox-review/` (or the folder in `$TOOLBOX_REVIEW_DATA`). Each file overrides the
plugin defaults **key by key**, so plugin updates never overwrite your choices. Keys starting with `_` are comments.

`python3 -I <plugin>/skills/review/scripts/config.py` prints where the data folder is, which of your files exist, your own
settings, and named folders that cannot be found. A file that is not valid JSON is ignored with a message.

### Unattended rounds and permissions

A round that runs while nobody is there cannot answer a permission question: what would ask is refused, and the round goes
on without it. In the normal permission mode Claude Code asks before each of these:

1. **Starting the skill**, when the task's prompt is "Run the skill toolbox-review:scheduled". `claude -p
   "/toolbox-review:scheduled"` (cron, launchd) starts it directly.
2. **Writing the report.** Everything under a `.claude` folder is protected: Claude Code asks before each write there, and
   allow rules do not change that. The usual data folder lies there. A folder elsewhere needs an allow rule.
3. **Reading your components**, which lie outside the folder the task runs in.
4. **Looking things up on the web**, in the outside scan of monthly and quarterly rounds. The first round is one of them.

Two ways out:

- run the task in a permission mode that decides by itself (auto), or
- move the data folder out of `.claude` and allow what the round needs in `~/.claude/settings.json`:

```json
{"env": {"TOOLBOX_REVIEW_DATA": "~/toolbox-review-data"},
 "permissions": {"allow": ["Skill(toolbox-review:scheduled)", "Edit(~/toolbox-review-data/**)",
                           "Read(~/.claude/skills/**)", "Read(~/.claude/agents/**)", "Read(~/.claude/plugins/**)",
                           "Read(~/.claude/CLAUDE.md)", "WebSearch", "WebFetch"]}}
```

These rules hold for every session, not only for the round. Leave out the last two and only the outside scan is missing. Add
a `Read(…)` rule for each folder you named in `maintained` or `team_repos`. Without rules of their own, the review agents
also do without your project memories (`~/.claude/projects/*/memory/**`), hook scripts and settings files; the sensors still
check those.

Move the old folder's content to the new place yourself. Choose one outside any repository; the folder holds quotes of
your work.

## config.json

| Key | Default | What it does |
|---|---|---|
| `language` | `"auto"` | Language of reports and menus. `auto` = the language you write in. Instructions and identifiers stay English |
| `maintained.auto_discover` | `true` | Maintain `~/.claude/skills/*`, `~/.claude/agents/` with its subfolders and plugins that live in `~/.claude/skills/<name>/.claude-plugin/` |
| `maintained.plugin_dirs` | `[]` | More plugin folders you develop yourself (their skills become `<plugin>:<skill>`) |
| `maintained.extra_skill_dirs` | `[]` | Folders that hold `<skill>/SKILL.md` outside the above |
| `maintained.extra_agent_dirs` | `[]` | Folders that hold agent files outside the above, such as `~/code/my-app/.claude/agents`. Skills and agents in project folders are not maintained unless you add them here, because they may belong to a team |
| `maintained.exclude` | `[]` | Skill or agent names to leave alone (as invoked, e.g. `my-plugin:draft`) |
| `team_repos` | `[]` | Team repositories to **read only**: their `.claude/` assets are inventoried and findings stay in the report |
| `process_paths` | `[]` | Paths ignored when judging "fixed after merge" (process or decision records that change on every merge) |
| `ai_trailer_pattern` | `(?i)\b(claude\|anthropic)\b` | Regex on `Co-Authored-By` trailers that marks a commit as AI-assisted |
| `forge.type` | `"none"` | `gitlab`, `github` or `none`. Measures your own merge/pull requests, GET requests only, with your `glab`/`gh` login |
| `forge.host` | `""` | Self-hosted GitLab or GitHub Enterprise host. Empty = gitlab.com / github.com |
| `prod_markers` | kubectl, helm, terraform, "prod … deploy/delete" | Regexes for commands that touch production; the security sensor checks they are guarded by a hook or deny rule |
| `prod_guard_words` | `["kubectl", "prod"]` | Words that identify a guard (hook command or deny rule) for those commands |
| `watchers` | `[]` | Long-running helpers to health-check: `{name, status_file, error_file, max_age_minutes, launchd_label}`. With `launchd_label` (macOS) the status file, not the age of the job's log, says whether that job is alive |
| `evidence_folders` | `[]` | Folders of raw evidence (incident logs, exports) whose subfolders should not outlive their use: `{path, max_age_days}` (default 14); older subfolders are flagged for deletion |
| `mastery.max_per_round` | 2 | Components looked up per mastery run or monthly round. You can choose more: the rest wait their turn |
| `mastery.cadence_days` | 90 | How often a profile is looked up again when it does not say |
| `mastery.stop_after` | 2 | Rounds in a row without a gain before a component goes into upkeep |
| `mastery.upkeep_factor` | 2 | In upkeep, look-ups are this many times rarer (at most once a year) |
| `mastery.ceiling` | 0.95 | From this exam score (0-1) on, harder exams are asked for before upkeep is granted |
| `mastery.allowed_terms` | `[]` | General words the leak check mistakes for a name from your machine (a project folder called `payments`) |
| `mastery.community_hosts`, `mastery.preprint_hosts` | (built-in lists) | Sites whose findings count as community posts or preprints, whatever the agent says. A list replaces the default list |
| `mastery.standard_hosts` | (built-in list) | Sites of standards bodies. Only they, the registry's sources and the sources in a profile can make an update "required". Add those of your field |
| `mastery.workspace_hosts` | (built-in list) | Sites that hold company content (wikis, shared documents). Their addresses never go to the web agent |
| `packs.max_words` | 800 | Longest text of a shared knowledge pack. It holds what changes a decision, not the whole standard |
| `exams.max_cases` | 6 | Exams per bench. A bench starts two agent runs per exam plus two judges |
| `exams.min_cases` | 4 | With fewer comparable exams nothing counts as proven |
| `exams.min_gain` | 0.05 | How much higher (0-1) a draft must score to count as better; below twice this, the bench runs once more |
| `exams.keep_words` | (built-in list) | Words that mark a safety, approval or privacy rule, in five languages. Lines with them that a draft loses are listed. A list replaces the default list; add your language here |
| `commit_prefix` | `""` | Prefix for commits the review makes when applying a change (e.g. a ticket id your hooks require) |
| `followup_window` | `3` | How many of your typed replies after a skill runs can still count as corrections of it. Later replies stay in the episode (marked late) for the reviewer, but are often other work in the same session, so they do not count |
| `approval_words` | (built-in English + Turkish list) | Extra words that count as "approved" when you answer a proposal |
| `fix_words` | (fix, revert, lint, typo …) | Extra commit-subject words that mark a commit as a fix |

## budgets.json

| Key | Default | Scorecard row |
|---|---|---|
| `always_loaded_tokens.max` / `.target` | 6000 / 4000 | Text loaded in every session (estimate) |
| `always_loaded_tokens.includes_deferred_tool_names` | `true` | Count MCP/deferred tool names in that estimate |
| `skill_md_lines.max` / `.exceptions` | 500 / `{}` | SKILL.md over its line budget; exceptions as `{"my-plugin:big-skill": 800}` |
| `memory_index_lines.max` | 200 | MEMORY.md over the lines that actually load |
| `regression.corrections_increase_pct` / `cost_increase_pct` | 50 / 20 | When an applied change counts as a regression |
| `run_cost.weekly_max_analyses` / `monthly_max_analyses` | 8 / 15 | Review agents per round |
| `complexity.additions_per_simplification` | 3 | At least one simplification per this many additions |
| `retention_days` | 90 | Episode files older than this are offered for deletion |
| `health.max_fail`, `security.max_fail` | 0 | Allowed FAIL rows |
| `knowledge.max_stale` | 0 | Outdated standard references allowed in skill and agent texts |
| `knowledge.registry_max_age_days` | 180 | A standards registry entry not checked for longer is handed to the scout to re-check |

Keep the charter's §5 and `budgets.json` in step: the charter explains, the JSON is what the scorecard reads.

## standards.json

The registry the knowledge sensor checks skill and agent texts against: for each standard (OWASP Top 10, WCAG, NIST SP
800-61, NIST CSF, OWASP ASVS, CVSS, ISO/IEC 25010, ISO/IEC 27001) its current version, the date it was checked, the
source, and the patterns that find it in a text. OWASP Top 10 also carries its codes per edition, so a code used with
its 2021 category is caught. [The defaults](../skills/review/defaults/standards.json) merge key by key with
`~/.claude/toolbox-review/standards.json`: correct one field, or add a standard your skills rely on:

```json
{"standards": {"my-standard": {"name": "My Standard", "current": "3", "verified": "2026-12-21",
  "source": "https://example.org/my-standard", "mention": "\\bMyStd\\b", "version": "\\bMyStd\\s*v(\\d)\\b"}}}
```

`mention` finds the standard, `version` captures its version (one group); `drafts` lists versions that are drafts.
Monthly rounds give entries older than `knowledge.registry_max_age_days` to the scout, which confirms or corrects them
from the standard body's own site; a correction comes to you as a recommendation.

## CHARTER.md

Copied from [the template](../skills/review/templates/CHARTER.md) at setup. Edit §2 (values) to match the rules you
already follow, §5 if your budgets differ, and record decisions in §10. The review reads it first in every round and
never edits it.

## Data folder layout

```
~/.claude/toolbox-review/
  config.json  budgets.json  standards.json  CHARTER.md
  ledger.json            every recommendation, its status history, baseline and target measure
  exams.json             replayable cases that guard skill changes
  state.json             what period was last reviewed
  mastery/<component>.json   the profiles you confirmed: job, what good looks like, search terms, knowledge, past rounds
  mastery-picks.json     components you chose for mastery that no round has finished yet
  knowledge/<topic>.md   shared knowledge packs; knowledge/previous/ keeps the editions they replaced
  runs/<yyyymmdd-hhmmss>/
    summary.json  inventory.json  health.json  security.json  knowledge.json  git.json  forge.json  scorecard.json
    episodes/<skill>.json   short summaries of each run of a skill (deleted after retention_days)
    findings/<component>.json   outside findings after the source gate
    bench/<component>-<n>/      both versions, tasks, answers, marks, result.json (deleted after retention_days)
    recs.json  report.md
  backups/<recommendation id>/   copies of files outside git, taken before a change
```

The folder holds summaries of your real work. Keep it out of any repository and off shared drives.
