# Architecture

Toolbox Review treats your Claude Code setup as a system that needs maintenance, not as a pile of files. It is built
around one loop:

```
 CHARTER  ── your values, 15 areas, budgets, decision rights ── only you change it
    │
 SENSORS  (Python, local, deterministic, no model)
    session episodes · inventory · health · security · knowledge · git · forge · scorecard
    │      → ~/.claude/toolbox-review/runs/<run>/*.json
 LENSES   (read-only agents, in parallel)
    component-analyst · portfolio-architect · safety-auditor · process-analyst · values-auditor · scout
    for components you picked: domain-scout (web, no files) → source gate → content-analyst (files, no web)
    │      → recommendations with evidence, impact, effort, door, complexity
 DECISION (main session)
    synthesis → report + scorecard → plain-language menu → apply what you approved (backup, commit)
    │
 MEASURE
    ledger: status history, baseline, own target measure → verified or regressed in later rounds
```

## Why sensors are scripts

Reading thousands of transcript lines with a model would be expensive, slow and open to prompt injection (transcripts
contain pasted emails, logs and review comments). The sensors are plain Python: they produce the same numbers every time,
cost nothing, and treat every text as data. Agents only see their JSON output and the files they are pointed at.

## Episodes — the unit of evidence

An **episode** is everything between one call of a maintained skill and the next call of any command (or a long idle
gap). For each episode the collector keeps:

- **signals** from you only: typed messages, messages typed while work ran, menu answers, interrupts, refused tool
  permissions — each with `n` (how many typed replies came before it; `n=1` is the first reaction) and a first-guess
  class (approval, new work, correction). Signals after the first `followup_window` replies (default 3) are marked
  **late**: once a skill has finished, people often go on to other work in the same session, and those messages would
  otherwise count as corrections of the skill. Late signals stay in the episode for the reviewer; they are not counted;
- **cost**: tokens of the skill's own run (from the call to your first typed reply) and of the whole episode, as an
  input-token-equivalent `cost_index` (input ×1, cache write ×1.25 or ×2, cache read ×0.1, output ×5). The subagents a
  run starts are charged to it from their own transcripts (`<session>/subagents/`, linked by the call that started
  them, nested agents included), because background agents report no tokens to the main transcript. `first_turn_total`
  adds them in: moving work into a subagent moves its cost, it does not remove it;
- **shape**: tools used, largest tool results, repeated reads, errors, models, outward actions (pushes, writes to GitLab
  or GitHub through `glab` and `gh`) and whether an approval came before them.

Episode ids (`yymmdd-hhmm-<session prefix>`) are stable across runs, so a report's evidence can be found again.

## Two doors

`/toolbox-review:review` carries `disable-model-invocation`: it starts when you type it and costs no tokens in other
sessions. Scheduled tasks may only start skills Claude may start, so they use `toolbox-review:scheduled`, a skill of a few
lines that reads the same instructions and follows them as `--scheduled`.

## Lenses

| Agent | Areas | Looks at |
|---|---|---|
| component-analyst | D1, D3 | One component: corrections, form conversions, token savings with an equivalence test |
| portfolio-architect | D2, D3, D7, D11, D12 | The whole: overlaps, budgets, memory hygiene, subagent cost, developer experience, team view |
| safety-auditor | D6, D10 | Sorts sensor findings into real risks, false alarms, accepted risks; proposes the right tool for each fix |
| process-analyst | D4, D5, D13 | Flow and output quality of AI-assisted work; approval gates; exam candidates |
| values-auditor | D8 | A sample of components and output against the charter's ten values |
| scout | D9 | Official release notes and docs since the last scan, tied to your components (no personal data leaves) |
| domain-scout | D15 | What the field of a component knows today: standards, research, practice, with sources |
| exam-writer, exam-taker, exam-judge | D13 | Whether a changed version really does the job better, see [Exams](#exams) |
| content-analyst | D15 | Whether a component meets its own definition of good, and which outside findings fit it |

Each agent either reads your files (`Read`, `Grep`, `Glob`) or searches the web (scout, domain-scout: `WebSearch`,
`WebFetch`), never both, and none can write. If a plugin agent is not yet visible in a session, the skill falls back to the
built-in `Plan` agent with the agent file as its instructions. The scouts, the content-analyst and the exam agents have no
fallback: what they cannot do is the point.

## The ledger

Every recommendation gets an id and walks through `proposed → approved → applied → verified | regressed`, or
`rejected` / `deferred` with your reason. Rejected ideas are not proposed again without new evidence. When a change is
applied, the review picks **the measure that proves its promise** (for example
`skill:<name>:writes_without_approval` → 0, or `always_loaded_tokens` → below 4000) with a baseline from before the
change. Later rounds compare episodes after the change against that baseline and say REACHED, REGRESSED, not yet, or
"not enough runs yet". Each run remembers how its measures were counted. When that changed since the baseline, the baseline
is counted again from its run; where that is impossible there is no verdict, and the scorecard shows no trend, so a new way
of counting is never reported as progress or as a regression.

## Exams

Repeated corrections become **exams**: a replayable case (input, expected behaviour) attached to a skill. Before and
after a skill change the review lists its exams; an exam that passed before and fails after means the change is not
done.

A self-contained exam (`"mode": "bench"`) runs on the **exam bench**: the current version and a draft answer the same
exams, and the draft replaces the installed component only if it wins. `bench.py` freezes both versions, hands out the
tasks, reads the answers from the agents' own logs, runs the exact checks, and counts. Three agents do the rest, none
can write: `exam-writer` (never told what change is planned), `exam-taker` (plays one version on one exam), `exam-judge`
(marks both answers without knowing which is which). The same bench shows whether a component's text still adds anything
for the model that runs it. `mastery.py level` turns profile, exams and past rounds into a level and a stopping rule. See
[skill mastery](skill-mastery.md#the-exam-bench).

Knowledge that several components rest on lives in one pack in the data folder (`packs.py`). Components carry marked
copies, not links, so none of them depends on this plugin; the knowledge sensor finds copies that are behind.

## Decision rights

| What | Who decides |
|---|---|
| The charter | You only |
| Your own components | You, per recommendation |
| One-way doors (delete, move, rename, command-blocking hooks, settings) | You, with a separate yes |
| Team repositories | The team — read only, findings in the report |
| Organisation plugins | The organisation — on/off suggestion or feedback draft only |
