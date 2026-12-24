# Shared knowledge — one place, many components (charter D7, D15)

When three components teach the same standard, a new edition has to be noticed and written three times, and one gets
forgotten. A **pack** holds such knowledge once, in `<data folder>/knowledge/<topic>.md`. Components carry a marked copy
instead of a link, so they keep working when they are shared or used without this plugin. `$S` is defined in SKILL.md.

## A · When to make one

`knowledge.json` → `shared.candidates` (or `packs.py candidates`) lists standards that two or more components cite. Read
the passages before you recommend anything: a pack is worth it when they need the **same facts** (codes, thresholds,
definitions). Naming the same standard in passing is no reason, and neither is a similar rule of behaviour: that belongs
in CLAUDE.md or `.claude/rules/`. Two components with one short line each are cheaper to correct twice: say so in the
report and wait for a third, unless the user wants the pack.

One recommendation per topic (`component` "knowledge:<topic>", `kind` knowledge, `plain_group` knowledge): "Keep <topic>
in one place for <N> components". Once approved, write the pack to the run folder and check it with
`packs.py save --file …` (nothing is stored yet, see B):

```
---
topic: <short-name>
title: <name of the standard or method>
edition: <version or year; for a method the year of the source>
source: https://…
tier: standard | research | practitioner | preprint
checked: YYYY-MM-DD
standard: <id in the standards registry, if it is there>
---

<what changes a decision: the current codes, thresholds, definitions, what changed since the last edition>
```

Your own words, short, general. Take the facts from the source or from a finding that passed the gate, never from memory
and never from the components' old text without checking it. No commands to run. What is special to one component stays in
that component.

## B · Bringing it into the components

**The text needs its own yes.** `packs.py save --file …` prints the text (for a new edition: what changed), the source and
the components that would carry it, and stores nothing. Show the user exactly that and ask, also when they already said
"make a pack" or "do it now": they approved the idea, not words from the web that go into several components. After the yes
`packs.py save --file … --approved <code>`; it lists the copies that are behind. One yes covers the topic. In a
`--scheduled` round never store a pack. Then **one component at a time**:

- **With exams:** first correct those that expect the old edition (exams.md, section A), or the right change loses. Then
  `bench.py start <component> --run-dir <run folder> --rule not-worse`, `packs.py place <topic> --bench <bench>`, finish the
  draft (below), and exams.md section B from step 4. At most `mastery.max_per_round` of these per round.
- **Without:** `packs.py place <topic> --component <component> --run-dir <run folder>` prints the changed file and the
  installed one it replaces. Finish it there and compare the two. Say that it was not tested.

Finish the draft: for a first copy, remove what the component said about the topic before and add one line in the main
file saying when to read it. For a new edition, look for places outside the copy that use old codes or values. An agent
has only its one file, which it reads in every run: put a pack in only if it is short, else keep the one fact it needs.

Then SKILL.md step 6 from the start (backup first; "make the change" is copying the finished file), one commit per
repository.

**Keep track of the rest.** The recommendation stays `approved` until the last component has its copy; write the names that
wait into `check_note` and take them up next round. Only then set it to `applied`, with `target_note` "`packs.py list
<topic>` shows every component of the preview as current". No measured target: the count before the change is always 0.

A component whose bench says `drop` although its exams are up to date keeps its old copy. Say so, and look at that component
by itself: something in it depends on the old edition.

## C · What the sensor reports

`knowledge.json` → `shared` holds counts, copies, candidates and `without_copy`; the rows of `checks` with `area` "shared"
hold the reasons.

| What it says | What it means | What you recommend |
|---|---|---|
| copy behind the pack | The pack moved on | Section B |
| copy changed by hand | Someone corrected or adapted it in one place | Read the change. True for everyone: into the pack. Special to this component: outside the marks. Never overwrite it unseen |
| pack behind the registry | The registry already knows the new edition | Write the new edition from its source |
| pack not checked for long | It may be old | It is in `registry.due` and goes to the scout with the others; a correction becomes a new edition |
| cited without a copy | A component names the standard and has no copy: it waits, or only mentions it | Read the passage. If it needs the facts, section B |
| no pack here | The component came from someone else | Nothing. It works as it is |

An outdated standard reported "in its copy of the shared pack" is fixed in the pack, once.
