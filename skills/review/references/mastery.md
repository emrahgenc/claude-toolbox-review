# Mastery — making a component better at its job (charter D15)

The normal round asks whether a component is correct, cheap, safe and rightly shaped, and it learns from the user's
corrections. It cannot notice what neither the user nor the component knows. This mode brings in an outside teacher: the
standards, research and practice of the field the component works in.

**The user picks the components, from all of them.** Show everything `candidates` lists, never a selection of your own, and
never suggest one because of what you know about this user's work. No profile, no look-up: the web is searched only for
components the user chose.

`$S` and the data folder are defined in SKILL.md. Every step writes only to the data folder until step 6.

## `mastery` or `mastery <component>`

**1 · Pick.** Always start with a run of its own (three scripts, no model): `collect_episodes.py --since 30d` (without
`--since` the counts begin at the last reviewed round, which may be yesterday, and tools in daily use look unused), then
`inventory.py` and `knowledge.py` with its folder, as in SKILL.md step 1. Never write into the run of a report the user may
not have decided on yet, and do not mark this run as reviewed: its episodes still belong to the next normal round.
`<run folder>` below is the folder it printed.

Then `python3 -I $S/mastery.py candidates`. With a name in the arguments, go on with that component. Without one:

1. **Show the whole list in the chat**, as a table (this one is for the user, unlike the sensor tables): the script's
   number, name, what it does in a few plain words taken from the line the script prints, runs (say since when), profile
   state. Every row the script prints is in it, unused ones too. More than about fifteen: group them by kind of work and
   keep the numbers. Mark each row whose job is only a private procedure: it gains little here, but the user decides. Below
   the table, whatever the script names as not in the list, with its reason.
2. **Say where to start**, as a remark, not as a filter: up to three rows and why. Used most and cites a standard are in the
   list; whether a job has a body of knowledge outside this machine you judge from its purpose.
3. **Ask.** `AskUserQuestion` takes at most four options per question. Two to four components in the list: one multi-select
   question with all of them. More: do not open a menu, because it would hide the rest. End your message with the question
   which numbers or names they want, as many as they like, and wait for the answer. If the script says that earlier choices
   are waiting, open the message with them: going on with those is then one of the answers.
4. `mastery.py pick <component> …` with everything they named, in their order. It prints which ones this run takes
   (`mastery.max_per_round` in the config: each one costs several agent runs) and which wait. Tell the user both. A choice
   stays noted until its round is closed (step 7) or the user drops it (`pick --drop`).

A name that `candidates` does not list is not maintained here. From an installed plugin: stop there, an update would
overwrite every change; say so and offer to write feedback for its author. Never add it to `maintained.plugin_dirs`
yourself. From a project folder: ask whether it is the user's own or a team's. A team's stays as it is. For their own, offer
to add the folder to `maintained.extra_skill_dirs` or `maintained.extra_agent_dirs` in `config.json`, and start step 1 again
after a yes.

**2 · Profile.** If `show <component>` finds a confirmed one, go to "Where it stands". Else read the component's files and
its episodes and draft:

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
- `domain_terms`: one to six; they are the only words of the profile that reach a search engine. No product, company,
  repository or component names; the script refuses what it recognises, you watch for the rest.
- `knowledge`: only what the component's text already names. Unknown version: leave the field out. `source` is the public
  page of whoever owns it; for a standard in the standards registry the script fills it in. An entry without a source is
  not looked up; `brief` names those, and you tell the user.
- `cadence_days`: 30 for a field that moves monthly, 90 by default, 365 for settled methods.

Write it to `<run folder>/profile-<component>.json` (`:` as `__`), then `mastery.py save --file …`. If the component has no
exams for the bench yet, have them written **now**, before anything is looked up: `${CLAUDE_SKILL_DIR}/references/exams.md`,
section A. Show the user the job, the criteria, the search terms and the exam situations in plain words and ask one
question: right, or what to change? A line `LOOK:` from `save` goes into that question. On a yes `mastery.py confirm
<component>`. In a `--scheduled` round never create or confirm a profile or exams.

**Where it stands.** `mastery.py level <component>` prints the level and what comes next. `described`: the exams are
missing, so have them written first (exams.md, section A), before step 3. In `upkeep`, tell
the user that recent rounds brought no gain and what would reopen it: a criterion or an exam it does not meet yet (the
better way), or their wish to go on anyway (`mastery.py reopen <component>`).

**3 · Look up.** `python3 -I $S/mastery.py brief <component>` prints a JSON brief. Start
`toolbox-review:domain-scout` with **exactly that JSON** and nothing else: no component name, no path, no reason. Several
components: all in one message. If the agent type is not found, skip this step and say so in the report. Do not replace it:
its missing file access is what keeps local data off the web. `brief` names knowledge it could not include; tell the user.

Save its JSON list to `<run folder>/scout-<component>.json` and run
`python3 -I $S/mastery.py gate <component> --file … --run-dir <run folder>`, then `mastery.py scanned <component>`. The gate
decides what counts, not your impression of a finding. When it lowers a `required` because it does not know the site as the
owner of a standard, ask the user whether it is; on a yes add it to the profile's `knowledge` and run the gate again.

**4 · Judge.** In upkeep only when the gate kept a `required` or `retire` finding. Start
`toolbox-review:content-analyst` per component, with full paths (`:` in a name is `__` in a file name): the profile
(`mastery/<component>.json` in the data folder), the definition files, `<run folder>/findings/<component>.json`,
`<run folder>/episodes/<component>.json` if it exists, `<run folder>/knowledge.json`, the charter; and the report language
and earlier recommendations (`ledger.py show --component <name> --json`). Not your own reading. No substitute agent here
either: with findings from the web in its brief it must not have a shell or the web.

**5 · Report and decide.** SKILL.md steps 4 and 5, with `kind` knowledge and `plain_group` knowledge. `plain_effect` says
what the component will do better, not which framework it gets. The preview shows **the exact text that would be added and
what goes out**, and the source link: this text comes from outside, and the user approves words, not a topic. "Needs your choice"
becomes a `needs_choice` question. In the report, list `watch` findings and "Does not fit" in one line each.

**6 · Test, then apply.** Put the approved changes of a component into one draft and run the bench
(`${CLAUDE_SKILL_DIR}/references/exams.md`, section B): `--rule better` for `opportunity` and `gap`, `--rule not-worse` when
every change in it is `required` or `retire`. Only on `keep` go through SKILL.md step 6. In the draft and after it:

- Knowledge that has a shared pack (`packs.py list`), or that another maintained component needs as well, goes through
  `${CLAUDE_SKILL_DIR}/references/packs.md` instead of being written into this component alone.
- Other new knowledge of a skill goes into `references/<topic>.md` with a first line naming source, edition and the date
  checked, and one pointer in the main file saying when to read it. An agent is one file: write the fact it needs there.
  Your own words, never copied passages, code or commands.
- A `required` change whose old state the exams still expect: correct the exams first (exams.md, section A).
- After applying, update `knowledge` in the profile (`save`, then `confirm`: the user approved this change).
- Target in the ledger: a number from real use (`skill:<name>:…`), or `knowledge:stale_refs:<component>` with goal 0 when
  the change removed an outdated standard. If none fits, `target_note` with "How to tell it worked" and the exam scores.
- "How to tell it worked" describes a situation the set lacks: offer it as a new exam for the **next** change
  (`exams.py add`, after step 7), never for the one being tested.

**7 · Close the round.** For each component: `mastery.py round <component> --run-dir <run folder>`. The script works out
what the round brought from the benches, findings and ledger entries; do not argue with it. Tell the user the level and
what comes next in one line each, and which choices still wait (`mastery.py level` names them). After a decision taken later
(`decide`), run it again with the run the recommendations came from: it replaces that round's entry.

## Levels and when to stop

| Level | Reached when | Next |
|---|---|---|
| `draft` | A profile is written | The user confirms it |
| `described` | Confirmed | An exam set |
| `examined` | At least `exams.min_cases` exams | A look-up and a first tested change |
| `improving` | A change was tested | Go on while rounds bring gains |
| `upkeep` | `mastery.stop_after` rounds in a row without a gain | Look up half as often, only outdated or refuted knowledge |

"No gain" is measured by one yardstick: job, criteria and exams. Change one of them and counting starts again. When a
component passes nearly every exam, the script asks for harder ones before it grants upkeep: start
`toolbox-review:exam-writer` as in exams.md section A and add to the brief the titles of the existing exams and the
sentence "The component passes these; write three that a very good professional might still get wrong."

Upkeep is not a verdict that nothing better exists. It says that this yardstick no longer shows a way up. Corrections
from daily use still reach the component through the normal rounds.

## Slimming: what does the current model no longer need?

Texts collect help for models that have since been replaced. `mastery.py due` says `new model …` when a component now
runs on a model it was never measured on. The work costs two benches, so it is a recommendation first (`kind`
slimming, `plain_group` lighter: "Check whether <component> still needs all its instructions on the new model"). Once
approved:

Exams run on the model of the session you are in, unless the component names its own. If `due` names another one, ask the
user to switch first; if `ran on` in the verdict is not that model, the result says nothing about it: stop there.

1. **Does the text still add anything?** `bench.py start <component> --run-dir <run folder> --bare`, then exams.md section
   B from step 4. The opponent is the same component without its text.
   - `earns-its-place`: go on with 2; exams it won over the bare version show which passages carry it.
   - `in-the-way`, `mixed`: the answers are better without the text; it narrows the model down. With `mixed` it also
     carries something that must stay. Go on with 2 and look first for instructions that replace judgement by a short
     checklist; if little can go, the text needs improving, not shrinking (steps 3-6).
   - `adds-nothing`: for these exams the model does as well alone. Say so with its limit: exams do not cover team rules,
     safety and formats others rely on. Offer to shrink the text to those. Retiring the component is a separate one-way
     decision and never your recommendation from this alone.
2. **What can go?** Start `toolbox-review:content-analyst` with the usual brief plus the line `slimming` and the result of
   the bare test for the exams that are not held back.
3. Show the user the passages it names in plain words and get one yes.
4. Remove them in a draft and test it: exams.md section B with `--rule not-worse`. `bench.py tasks` lists lost lines that
   read like safety, approval or privacy rules: put each back unless the user says that this one may go.
5. `keep`: apply. `drop`: one second draft that puts back what the lost points need.

## In monthly rounds

`mastery.py due` lists confirmed profiles that need attention and why. `look-up`: take the first `mastery.max_per_round`
through steps 3-5 and 7; they count toward the round's cap on review agents, the rest wait. `new model`: add the slimming
recommendation above, nothing else. No bench runs in a `--scheduled` round.
