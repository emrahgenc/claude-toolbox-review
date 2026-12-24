# Changelog

## 0.3.0 — 2026-12-24

### Fixed

- **A scheduled round could not start.** Setup told a scheduled task to run `/toolbox-review:review --scheduled`, but that
  skill starts only when a person types it, and a task gets such a line as plain words. Tasks now use the small skill
  `toolbox-review:scheduled`. **If you have a weekly task from an earlier version, change its prompt to
  "Run the skill toolbox-review:scheduled".** Setup no longer suggests cloud schedules, which cannot see your machine.
- The docs named one permission question that stops an unattended round and missed three: starting the skill, reading files
  outside the task's folder, and the web scan. They now list what a round needs.
- **Writes to GitHub were not counted**, nor were `glab mr create` and `api` calls that send fields without naming a method.
  "Outward writes without an approval" missed all of them. Commands are now read the way a shell reads them, so a push named
  in a search, a commit message or a quoted text does not count, nor does a `--dry-run`.
- Short orders to send what was just shown ("write it", "post them all, thanks") count as approvals. A yes with a condition
  ("yes, but fix the title first") and a negated order no longer do.
- **Text loaded in every session was overestimated.** A plugin you develop and also have installed counted twice, and
  descriptions of plugin skills that only a person can start counted although Claude Code leaves them out.
- GitHub checks that were cancelled counted as failed, and a failure disappeared once the check was run again.
- **A new way of counting could look like progress or a regression.** Each run now remembers how it counted. Where the old
  number cannot be counted again, the ledger gives no verdict and the scorecard shows no trend. Your first round with this
  version will say so for several measures.
- `ledger.py edit <id> applied_at=…` without a time zone broke every later check. It now takes any time, or `now`.
- An unusual entry in Claude Code's list of installed plugins stopped the inventory.

### Added

- Health: scheduled tasks that call a skill they cannot start; plugins you develop whose installed copy, the one that runs,
  is behind the source folder (a change applied there would be measured on the old text).
- Forge: the names of the failed jobs, and how many failures passed on the same commit when they ran again, so an unreliable
  machine or test is not mistaken for bad code.
- `watchers[].launchd_label`: the watcher's status file, not the age of its log, says whether the job is alive.
- The decision menu has a written form for sessions without the question tool, and ids from the report always work as an
  answer. The report is handed over as a file where the app can do that.
- `bench.py exams` says at once which exams cannot be added and why; the exam-writer knows that material needs plain file
  names.

### Changed

- Security: copies of the same file in a project's worktrees are one line that names them, instead of a line each. Projects
  with the same folder name are told apart.
- Paths under `~/Downloads` and `~/Desktop` in skill texts are no longer reported as stale.
- Setup and the rules for the decision menu moved from SKILL.md to `references/`; rounds that do not need them load less.
- CI tests both Python versions on one machine per system, and a pull request once instead of twice.

## 0.2.1 — 2026-12-24

### Fixed

- **Mastery offered four components, however many there were.** The question tool holds four options, and the rest of the
  list was never mentioned. Now every maintained skill and agent is shown, numbered, with its purpose, and you name as many
  as you like. What does not fit into the run waits its turn (`mastery.py pick`, `mastery-picks.json`) and is offered first
  next time.
- The list says what is not in it and why: installed plugins, skills and agents in project folders, agents that share a
  skill's name. Setup names every component it will maintain instead of a summary.
- Usage in that list covers 30 days instead of the days since the last reviewed round, which made most tools look unused.
- **Agents in subfolders were not found.** `~/.claude/agents/` and the `agents/` folder of a plugin are read with their
  subfolders, and an agent goes by the `name` in its frontmatter, as in Claude Code. `maintained.exclude` and
  `auto_discover` now apply to agents too.
- `team_repos` written with `~` were reported as missing by the inventory.

### Added

- `maintained.extra_agent_dirs`: agent folders outside `~/.claude`, the counterpart of `extra_skill_dirs`.

## 0.2.0 — 2026-12-24

### Added

- Mastery (`/toolbox-review:review mastery [component]`, charter D15): for components you pick, a profile of the job and
  of what a good result looks like; `domain-scout` looks up the standards, research and practice of the field;
  `mastery.py gate` ranks each finding by its sources; `content-analyst` proposes small changes that fit. Only general
  search terms you confirmed leave the machine. New menu group "up-to-date knowledge". See docs/skill-mastery.md.
- Exam bench (`bench.py`, charter D13): the current version of a component and a draft answer the same exams; exact checks
  first, then two judges who see the answers unlabelled and in opposite order; the draft is kept only when it scores
  higher (or is not worse, when that is its promise). Every third exam is held back. New agents `exam-writer`,
  `exam-taker`, `exam-judge`; `exams.py add` accepts self-contained exams (`"mode": "bench"`).
- Levels and a stopping rule (`mastery.py level`, `round`, `reopen`): draft, described, examined, improving, upkeep, worked
  out from profile, exams and past rounds. Two rounds without a gain mean upkeep; a new criterion or exam ends it; exams
  that are too easy do not earn it.
- Slimming: `bench.py start --bare` lets a component compete against itself without its text (earns its place, adds
  nothing, in the way, mixed). `mastery.py due` says when a component runs on a model it was never measured on. Safety,
  approval and privacy lines that a draft loses are listed and need your word.
- Shared knowledge packs (`packs.py`): facts of a standard or method that several components rest on are kept once in the
  data folder; components carry a marked copy that works without this plugin. The knowledge sensor lists candidates and
  copies that are outdated or were changed by hand. A pack is stored only with the code that `save` prints together with
  its text, so nothing goes into several components that the user has not seen. New scorecard row, metric
  `knowledge:shared_outdated[:<topic>]`, setting `packs.max_words`.
- Exams can be corrected when the standard behind them changes (`"replaces"` in `exams.py add`) and retired
  (`exams.py retire`). An exam file can no longer choose its own ids. A broken reply of the exam-writer is refused instead
  of saving a part of it as exams.
- The source gate accepts an update as "required" only from sites known as the owner of a standard
  (`mastery.standard_hosts`, the registry, the profile), whatever the agent claims.
- `config.py` as a command: prints the data folder, the settings that differ from the defaults and folders that do not
  exist; `config.py init` creates the data folder. A round starts with it, so a moved data folder (`TOOLBOX_REVIEW_DATA`)
  is found. A settings file that is not valid JSON is reported instead of silently ignored.
- The scorecard also prints what became of applied changes, measured against their own target; a round could forget to
  run that check. The inventory names the unit of its always-loaded parts (characters).
- `tests/test_community.py` keeps home paths, private mail addresses and names from a contributor's own toolbox out of
  the repository and its recent commit messages; the rule is in CLAUDE.md.
- Knowledge sensor (`knowledge.py`): standards cited in maintained skill and agent texts are checked against a
  registry of current versions (`defaults/standards.json`, overridable in the data folder): an older version, an OWASP
  Top 10 code used with its 2021 category (A03 was injection; in 2025 it is software supply chain failures), or a bare
  code whose meaning changed. New scorecard row, `knowledge:stale_refs[:<component>]` metric, `knowledge` budgets;
  the component analyst reads the rows, the scout re-checks registry entries older than 180 days.

### Fixed

Measurement fixes that the improvement loop depends on: a change can only be judged if its cost and its corrections
are counted right.

- **Subagent cost read as zero.** Background agents, the default in recent Claude Code versions, report no tokens to
  the main transcript, so every skill's subagent cost was missing. Cost now comes from each subagent's own transcript
  (`<session>/subagents/`), linked by the call that started it, nested agents included. Episodes gain
  `tokens.subagents`, `first_turn_total` and `episode_total`; summaries gain `first_turn_total_cost_median`,
  `subagent_runs`, `subagent_cost_median` and `subagents_unresolved`. The component analyst now judges "move this
  work into a subagent" on the total, because a subagent moves cost rather than removing it.
- **Other work counted as corrections.** Once a skill had finished, later messages in the same session about
  unrelated work counted as corrections of it. Only the first `followup_window` typed replies (new setting, default 3)
  count now; later ones stay in the episode marked `late`, for the reviewer.
- **Old baselines compared with the new count.** A ledger target whose baseline was counted under the old rule is
  recounted from its baseline run (or flagged when that run is gone), and the generic check says when corrections are
  not comparable, so the new rule is never reported as an improvement.
- **Plugin skills could not be measured.** `metrics.py` rejected skill names containing `:` (`plugin:skill`), and
  a bare `skill:<name>:<measure>` looked for `<name>.json` while plugin skills are stored as `<plugin>__<name>.json`.
  A bare name now finds the plugin skill's episodes when exactly one matches, so older targets measure again.
- **Unattended writes counted as unapproved.** A print-mode run (`entrypoint` `sdk-*`: a watcher, cron or CI) has
  nobody to ask. It is recorded with trigger `headless`, and its outward writes are counted as `writes_unattended`
  instead of `writes_without_approval`.
- **A request for the next step counted as a correction.** A short typed message after which the model starts the
  next skill ("open the branch", right after a skill proposed it) is classed as new work.

### Changed

- Collector table: new `corr` (counted, late ones in brackets), `all/med` (run plus subagents) and `sub` columns; the
  `deny` column is gone (denials still count as corrections).
- Scorecard "costliest skills" uses the cost with subagents.
- The `scout` agent has no file access any more, and both web agents start without your CLAUDE.md files
  (`omitClaudeMd`, Claude Code 2.1.271 or later). A test keeps every agent either on the web or on your files.
- `--run-dir` also takes a run id and refuses folders outside the data folder (exam bench, mastery, packs).
  Retention covers everything that may quote your work: also `findings/`, `shared/`, `knowledge.json` and the drafts of
  exams, profiles and look-ups.
- `inventory.json` → `team_repos` counts files under your own `process_paths` (`process_files`) instead of the
  folder of one particular process template.

## 0.1.0 — 2026-11-26

First public version.

- `/toolbox-review:review` with `setup`, full, `--scheduled`, `decide` and `status` modes; weekly, monthly and quarterly
  round depths.
- Sensors: session episodes (corrections, interruptions, approvals, outward writes, token cost per run), inventory and
  every-session load, health and continuity, security (permissions, production guards, secrets — values never shown),
  git (AI share, fixes after merge), forge (GitLab or GitHub, read only), scorecard, retention.
- Review agents: component-analyst, portfolio-architect, safety-auditor, process-analyst, values-auditor, scout.
- Ledger with a recommendation life cycle, per-recommendation target measures, regression checks and exams.
- Plain-language decision menu; reports in the configured language.
- Charter template with ten values, fourteen areas, budgets and decision rights.
