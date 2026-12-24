# Changelog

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
