# The exam bench — a change stays only if it helps (charter D13)

A changed text always reads better to whoever changed it. The bench lets the current version and a draft answer the same
exams, has the answers marked blind, and counts. `$S` and the data folder are defined in SKILL.md.

## A · An exam set for a component

Needed once per component; `exams.py list --skill <component>` shows what exists. **Before** any change is discussed for
it, because exams written afterwards fit the change.

1. Start `toolbox-review:exam-writer`. The brief begins with the line `exam set: <component>` and names: profile path (if
   any), definition file paths, the component's episodes file, the number of exams (`exams.max_cases` in the config,
   default 6), the language the component answers in. Nothing about findings, recommendations or plans.
2. `bench.py exams <component> --run-dir <run folder>` takes the list from the agent's log, saves it to
   `<run folder>/exams-<component>.json` and prints one line per exam. Do not retype it. If it finds no valid list, pass
   what it says to the same agent (or start a fresh one with the same brief) and run it again.
3. `not_examinable`: say so in one line. Changes to this component are then judged by eye (section C).
4. Show the user, in plain words, one line per exam: the situation and what a good answer must contain. Ask one question:
   do these show whether it does its job well? They know the job: change the file as they say, then
   `exams.py add --file …`. If the script refuses an exam, fix what it names; a planted truth is never changed for that.

**When the truth itself changed** (a standard has a new edition), exams that expect the old one would punish the right
change. Before the bench, look in the exams of the component (`exams.py show <id>`; in this case the held-back ones too)
for what the new edition makes wrong. Start a fresh `toolbox-review:exam-writer` with the line `exam set: <component>`, the
path of `exams.json`, those ids and the new facts with their source, nothing about the draft. Then steps 2 and 4: the
script puts each new exam in the place of the one it replaces. An exam that no longer fits at all: `exams.py retire <id>
--reason "…"`, after the user agreed.

## B · Testing a change

One bench per component, with all approved content changes for it in one draft.

1. **Tell the user the size** before you start: two runs per exam plus two judges, 14 small agent runs for six exams, the
   same again if the result is close. They can say "apply without testing".
2. `bench.py start <component> --run-dir <run folder> --rec <ids> --rule <rule>`. `better` when the change promises a
   better result. `not-worse` when its reason lies elsewhere: a standard changed (`required`, `retire`), or the change
   saves tokens, moves text or picks a cheaper model.
3. Make the change **in the draft folder** it prints, exactly as recommended. The installed component stays as it is.
   An agent is one file; the script refuses a draft that adds others.
4. `bench.py tasks <bench>` prints one line per agent. Start `toolbox-review:exam-taker` for each with exactly the text
   after the bar and the model named before it (`inherit`: leave the model out), at most 8 in one message. Do not add
   anything: the script finds each answer in the agent's log by the task id. **Do not relay, summarise or judge answers.**
   While they run, do not report every single one. Not sure whether all are done, for example after a pause? Go on with
   `pairs`: it names the runs that are missing.
5. `bench.py pairs <bench>` runs the exact checks and prints two judges. Start both `toolbox-review:exam-judge` in one
   message, again with exactly that text.
6. `bench.py verdict <bench>` (after `start --bare` the answers are others, see mastery.md, Slimming):

| Verdict | What you do |
|---|---|
| `keep` | Go through SKILL.md step 6 from the start (backup first). Its "make the change" is copying the files listed here from the draft over the installed ones. If the script warns that the installed component changed meanwhile, merge by hand |
| `again` | Too close to call: `bench.py again <bench>`, then 4-6 once more. All results count together; there is no third time |
| `no-gain`, `drop` | Do not apply. One second try is allowed, below. Otherwise `ledger.py set <id> rejected --reason "exam: <score before> -> <after>, <reason>"` and tell the user what was tried and what happened |
| `too-few` | Nothing is proven. Say so and ask: apply unproven, or leave it |

**Second draft.** `bench.py revise <bench> [--rule …]`. Give a fresh `toolbox-review:content-analyst` the draft folder, the
profile and the printed details of the exams it lost points on; it returns the exact lines to change. Never give it, or use
yourself, anything about held-back exams. When a required update sat in the same draft as an idea that did not help, the
second draft keeps only the update, with `--rule not-worse`.

If the agent types are not found, stop: the bench needs a new session, in which they are visible. **No substitute.** Another
agent type may have a shell, and an exam-taker follows the component's text, so it could really send, push or delete
something. The script also throws away every run that used more than reading.

**Report it honestly.** Give the scores, on how many exams it was better, worse and the same, and what it costs (answer
length, run cost). Six exams show a direction, not a proof: real use decides, so the ledger target of SKILL.md step 6.8
still applies. Results belong to the model they were run on.

## C · Without exams

Fewer than `exams.min_cases` usable exams, or `not_examinable`: read the change against the profile's criteria and the
written expectations, say plainly that it was not tested, and set `target_note`.
