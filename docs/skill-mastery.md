# Skill mastery: getting better at the job, not only cheaper

Toolbox Review started as maintenance: is a component correct, cheap, safe and rightly shaped? Its only teacher was you.
A correctness finding exists because you corrected something, and a change counts as a success when you correct less. That
loop has a ceiling: **what neither you nor the component knows never becomes a signal.** A review skill can teach the
2021 numbering of a security standard for years without anyone correcting it.

Mastery adds what is missing: a teacher from outside, a definition of good to aim for, and a judge that is not your
patience.

## How it works

```
 MASTERY PROFILE   the job, what a good result looks like, search terms, local rules ── you confirm it
        │
 OUTSIDE TEACHER   domain-scout: standards, research, practice of the field (web, no file access)
        │              → source gate (script): who says so decides what a finding may do
 JUDGEMENT         content-analyst: does it fit this component and its job? (files, no web)
        │              → at most 5 small, sourced changes, each naming what goes out
 DECISION          the same plain-language menu, backup, commit and ledger as every other change
        │
 JUDGE             exam bench: current version and draft on the same exams, marked blind
                       → better: the draft replaces the installed version · not better: nothing changes
```

**You pick the components.** The plugin lists every skill and agent you maintain, numbered, with what it does and how often
it ran in the last 30 days. You choose as many as you like; each run takes the first two (`mastery.max_per_round`) and the
rest wait their turn. What is on your machine but not in the list is named with the reason: installed plugins (an update
would overwrite a change) and project folders (they may belong to a team; [settings](configuration.md#configjson) for your
own). Nothing is preselected and there is no built-in list of skills worth improving. Without a profile you confirmed,
nothing is looked up. A tool that only automates a private procedure has nothing to learn outside, and the maintenance
round is enough for it.

```
/toolbox-review:review mastery                 choose from the whole list
/toolbox-review:review mastery my-plugin:thing    one component
```

Monthly rounds look again when a profile's own interval has passed.

## Design rules

| Rule | Why |
|---|---|
| A finding without a source is dropped; the model never adds "best practice" from memory | In SkillsBench, curated skills raised pass rates by about 16 points on average while skills the model wrote for itself brought nothing ([arXiv 2602.12670](https://arxiv.org/abs/2602.12670)) |
| Fit is judged for each finding, and "does not fit" is a result | In the same benchmark even curated skills made about one task in five worse |
| Small additions in `references/`, never a rewrite | Repeated rewriting wears details away; adding step by step keeps them ([ACE, arXiv 2510.04618](https://arxiv.org/abs/2510.04618)) |
| Every change says how to tell whether it worked | Anthropic's guidance is to create evaluations before extensive documentation ([best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)) |
| Other people's skills are never copied, neither text nor code | A study of marketplace skills found at least one vulnerability in 26 % of them ([arXiv 2601.10338](https://arxiv.org/abs/2601.10338)) |
| Law, company and team rules come before outside practice | A conflict becomes a question to you, never a silent change |

### The source gate

| Behind the finding | What it may do |
|---|---|
| The owner of a standard, on a site that the standards registry, your profile or `mastery.standard_hosts` names | Required update |
| A site that calls itself the owner and is not known as one | Proposal, until you say that it is |
| Peer-reviewed or industrial research | Proposal |
| Practitioners or preprints, two independent sites | Proposal |
| One practitioner or one preprint | Watch list |
| Community posts only (Medium, forums, social) | Watch list, whatever tier the agent claimed |
| No link | Dropped |

`mastery.py gate` applies this, so it does not depend on an agent's judgement of itself. Two pages of one site or one
account count as one place. A menu preview shows you the exact text that would go into your component, because it comes from
outside.

### What leaves your machine

Only the general search terms you confirmed and the public standards the profile names. Two things hold that line:

- `mastery.py` refuses terms that carry your name, e-mail, forge host, team repository, project folder and its owner, or
  component names, a path, a link or a ticket id. It holds back knowledge entries without a public source or with such a
  name, and points out terms that hold an ordinary word which is also a name on your machine.
- The agent that searches the web has no file access and starts without your CLAUDE.md files (Claude Code 2.1.271 or later;
  company-wide policy files still load, and it can see the path of the working folder). The agent that reads your files has
  no web access.

The script recognises names it can find on your machine. It cannot know every product or customer name, which is why you
see the search terms before you confirm a profile.

## The exam bench

A changed text always reads better to whoever changed it, so a change has to win before it is installed.

1. **Exams first.** `exam-writer` writes about six self-contained cases from the job, with a planted truth, before anyone
   talks about a change. You confirm that they show what matters.
2. **A draft, not the original.** The change is made in a copy. The installed component stays as it is until the end.
3. **Same exams, both versions.** Each version answers each exam in its own fresh agent that can only read.
4. **Marked blind.** What a script can decide, a script decides. The rest goes to two judges who get the answers as 1 and
   2, one judge in the reverse order of the other.
5. **Counted by a script.** `bench.py` reads answers and marks from the agents' own logs; the session that made the
   change never passes them on.

| What could go wrong | What the bench does |
|---|---|
| The exams fit the change | The writer is never told about it |
| The judge likes the first, the longer or the familiar answer | Two judges in opposite order; yes/no per criterion instead of "which is better"; both answers come from the same model unless the change is about the model |
| A run peeks at the key or at the other version, uses more than reading, or ends in an error | Its log is checked afterwards; the run does not count |
| The standard behind an exam changed | The exam is corrected before the bench, else the right change would lose |
| One lucky answer | A close result is repeated once and everything is pooled; there is no third time |
| The change is tuned until it passes | Every third exam is held back and never shown; at most two drafts |
| It gets better on average but loses something vital | Guard exams: losing one drops the draft, whatever the average |

A change that promises a better result must score higher. A change with another reason (a standard was updated, tokens are
saved, a cheaper model) must not score lower.

**Limits.** Six exams show a direction, not statistical proof. The bench reaches only what an agent can show by reading
and answering: a component whose job is to run or send something is judged by eye instead. Results belong to the model
they were run on. That is why the measure from real use in the ledger still has the last word.

To test a whole plugin against having no plugin at all, or in CI, use Claude Code's own `claude plugin eval`. The bench
answers a different question: is this version better than the one before?

## When is it good enough?

Nobody declares a component finished, neither an agent nor the plugin. A script works out the level from what exists:

| Level | Evidence |
|---|---|
| draft → described | You confirmed the job and what a good result looks like |
| examined | There is an exam set |
| improving | Changes are being tested, and at least one of the last rounds brought a gain |
| upkeep | Two rounds in a row brought none |

In upkeep the plugin stops looking for improvements and only checks, half as often, whether the knowledge a component
rests on has been outdated or refuted. That keeps the effort where it pays.

- **What counts as a round without a gain:** the look-up found nothing that fits, or the change did not score better.
  Your "no" to a proposal does not count, nor does an update that only had to be not worse.
- **What ends upkeep:** a new criterion, a new exam, or you (`mastery.py reopen`). Results are only comparable by the same
  yardstick.
- **What does not earn upkeep:** exams that are too easy. A component that passes nearly everything gets harder exams
  first; only when those show no way up either does it move on.

Upkeep means that this yardstick shows no further way up. It does not mean that nothing better exists.

## Slimming: help the current model no longer needs

Instructions pile up around the weaknesses of a model, and the model is replaced while they stay. The plugin notes which
model every exam ran on. When a component starts running on another one, it suggests a check:

1. **Without the text.** The component competes against itself with its instructions removed.

   | Result | Meaning |
   |---|---|
   | earns its place | The answers are worse without the text |
   | adds nothing | For these exams the model does as well alone |
   | in the way | The answers are better without the text |
   | mixed | Better on average, but something vital is lost |

2. **Without the ballast.** Passages the model no longer needs are removed in a draft that must not score lower.

Exams rarely show that a safety, approval or privacy rule is missing, because the rule matters on the one day it is
needed. The script therefore lists every such line a draft loses, in several languages, and none goes without your word.
Retiring a component is never recommended from this check alone.

## Shared knowledge: written once, carried by many

When several components teach the same standard, a new edition has to be noticed and written in each of them, and one gets
forgotten. The knowledge sensor lists standards that two or more of your components cite. If they really need the same
facts, the plugin suggests a **pack**: one file in your data folder with the current codes, thresholds and definitions,
its source, its edition and the date it was checked.

Components do not link to the pack. Each carries a **marked copy**, so it still works when you share it, move it or remove
this plugin. The mark holds the edition and a fingerprint, which lets a script tell four states apart:

| State | Meaning |
|---|---|
| current | Same as the pack |
| outdated | The pack has a newer edition |
| edited | Someone changed the copy by hand. It is never overwritten unseen |
| no-pack | The component came from someone else. It is left alone |

A new edition is written once, and the script names every copy that is now behind. You approve the new text once; the
components follow one at a time, through the exam bench where they have exams. A component that gets worse with the new text keeps
its old copy until you have looked at it.

The text of a pack needs a yes of its own: the script shows the text (or what changed) and the components that would carry
it, and stores only exactly what was shown.

A pack holds general knowledge only. A text that carries a name from your machine is refused, and what is special to one
component stays in that component.

## Phases

| Phase | What | State |
|---|---|---|
| 0 | Outdated standards in skill and agent texts, checked against a registry | done |
| 1 | Mastery profiles, domain-scout, source gate, content-analyst, `mastery` mode | done |
| 2 | Exam bench: old and new version compared on the same exams, some held back; a change that does not score better is not kept. Model judges are biased towards position, length and their own output ([survey](https://arxiv.org/abs/2411.15594)), so exact checks come first and the marking is blind | done |
| 3 | Levels and a stopping rule: two rounds without a gain put a component into upkeep; removing old workarounds that newer models no longer need, tested by the same exams | done |
| 4 | Knowledge shared by several components in one place: packs, marked copies, a sensor that finds copies left behind | done |
