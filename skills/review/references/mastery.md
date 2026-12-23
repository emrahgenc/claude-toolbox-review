# Mastery — making a component better at its job (charter D15)

The normal round asks whether a component is correct, cheap, safe and rightly shaped, and it learns from the user's
corrections. It cannot notice what neither the user nor the component knows. This mode brings in an outside teacher: the
standards, research and practice of the field the component works in.

**The user picks the components.** Never suggest one because of what you know about this user's work; offer what
`candidates` lists. No profile, no look-up: the web is searched only for components the user chose.

`$S` and the data folder are defined in SKILL.md. Every step writes only to the data folder until step 6.

## `mastery` or `mastery <component>`

**1 · Pick.** With a name: use it. Without: run a collection if there is no run from the last 7 days (SKILL.md step 1:
`collect_episodes.py`, `inventory.py`, `knowledge.py`), then `python3 -I $S/mastery.py candidates`. Offer up to four in one
`AskUserQuestion` (multi-select): used most, with a job that has a body of knowledge outside this machine. A component that
only automates a private procedure gains nothing here; say so if the user names one, and let them decide. At most
`mastery.max_per_round` (config) at a time.

**2 · Profile.** If `show <component>` finds a confirmed one, go to step 3. Else read the component's files and its
episodes and draft:

```json
{"component": "<name as listed>",
 "job": "<one sentence: when …, it …, so that …>",
 "good": [{"criterion": "<what a good result has>", "check": "<how anyone could tell>"}],
 "domain_terms": ["<general terms of the field, as a textbook would name it>"],
 "knowledge": [{"name": "…", "version": "…", "source": "https://…", "tier": "standard", "checked": "YYYY-MM-DD"}],
 "local_rules": ["<company, team or personal rules in its text that outrank general practice>"],
 "cadence_days": 90}
```

- `good`: 2-6 criteria from what the component promises and what the user corrected; checkable, not "high quality".
- `domain_terms` are the only words of the profile that reach a search engine. No product, company, repository or
  component names; the script refuses what it recognises, you watch for the rest.
- `knowledge`: only what the component's text already names. Unknown version or source: leave the field out.
- `cadence_days`: 30 for a field that moves monthly, 90 by default, 365 for settled methods.

Write it to `<run folder>/profile-<component>.json` (`:` as `__`), then `mastery.py save --file …`. If the component has no
exams for the bench yet, have them written **now**, before anything is looked up: `${CLAUDE_SKILL_DIR}/references/exams.md`,
section A. Show the user the job, the criteria, the search terms and the exam situations in plain words and ask one
question: right, or what to change? On a yes `mastery.py confirm <component>`. In a `--scheduled` round never create or
confirm a profile or exams.

**3 · Look up.** `python3 -I $S/mastery.py brief <component>` prints a JSON brief. Start
`toolbox-review:domain-scout` with **exactly that JSON** and nothing else: no component name, no path, no reason. Several
components: all in one message. If the agent type is not found, skip this step and say so in the report. Do not replace it:
its missing file access is what keeps local data off the web.

Save its JSON list to `<run folder>/scout-<component>.json` and run
`python3 -I $S/mastery.py gate <component> --file … --run-dir <run folder>`, then `mastery.py scanned <component>`. The gate
decides what counts, not your impression of a finding.

**4 · Judge.** Start `toolbox-review:content-analyst` per component: profile path
(`~/.claude/toolbox-review/mastery/<component>.json`, `:` as `__`), definition file paths, run folder, charter path, report
language, earlier recommendations (`ledger.py show --component <name> --json`). Not your own reading.

**5 · Report and decide.** SKILL.md steps 4 and 5, with `kind` knowledge and `plain_group` knowledge. `plain_effect` says
what the component will do better, not which framework it gets; the source link goes into the preview. "Needs your choice"
becomes a `needs_choice` question. In the report, list `watch` findings and "Does not fit" in one line each.

**6 · Test, then apply.** Put the approved changes of a component into one draft and run the bench
(`${CLAUDE_SKILL_DIR}/references/exams.md`, section B): `--rule better` for `opportunity` and `gap`, `--rule not-worse` when
every change in it is `required` or `retire`. Only on `keep` go through SKILL.md step 6. In the draft and after it:

- New knowledge goes into `references/<topic>.md` with a first line naming source, edition and the date checked, and one
  pointer in the main file saying when to read it. Your own words, never copied passages or code.
- After applying, update `knowledge` in the profile (`save`, then `confirm`: the user approved this change).
- Target in the ledger: a number from real use (`skill:<name>:…`), or `knowledge:stale_refs:<component>` with goal 0 when
  the change removed an outdated standard. If none fits, `target_note` with "How to tell it worked" and the exam scores.
- "How to tell it worked" describes a situation the set lacks: offer it as a new exam for the **next** change
  (`exams.py add`), never for the one being tested.

## In monthly rounds

`mastery.py due` lists confirmed profiles whose look-up is due. Take the first `mastery.max_per_round` through steps 3-5;
they count toward the round's cap on review agents, and the rest wait for the next round.
