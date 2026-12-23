# Changelog

## Unreleased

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
- `tests/test_community.py` keeps home paths, private mail addresses and names from a contributor's own toolbox out of
  the repository; the rule is in CLAUDE.md.
- Knowledge sensor (`knowledge.py`): standards cited in maintained skill and agent texts are checked against a
  registry of current versions (`defaults/standards.json`, overridable in the data folder): an older version, an OWASP
  Top 10 code used with its 2021 category (A03 was injection; in 2025 it is software supply chain failures), or a bare
  code whose meaning changed. New scorecard row, `knowledge:stale_refs[:<component>]` metric, `knowledge` budgets;
  the component analyst reads the rows, the scout re-checks registry entries older than 180 days.
- Metrics: `skill:<plugin>:<name>:<measure>` works for plugin skills (it was rejected as an unknown metric), and a
  bare `skill:<name>:<measure>` finds a plugin skill's episodes when the name is unique. Targets written for plugin
  skills before this measured nothing.
- Collector: a print-mode run (`entrypoint` `sdk-*`, e.g. a watcher or cron) is recorded with trigger `headless`,
  and its outward writes are counted as `writes_unattended` instead of `writes_without_approval`.
- Collector: a short typed message right before the next command or skill starts ("open the branch") is classed as
  new work, not a correction of the skill that just ran.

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
