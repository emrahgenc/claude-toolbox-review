# Skill mastery: getting better at the job, not only cheaper

Toolbox Review started as maintenance: is a component correct, cheap, safe and rightly shaped? Its only teacher was you.
A correctness finding exists because you corrected something, and a change counts as a success when you correct less. That
loop has a ceiling: **what neither you nor the component knows never becomes a signal.** A review skill can teach the
2021 numbering of a security standard for years without anyone correcting it.

Mastery adds what is missing: a teacher from outside, a definition of good to aim for, and later a judge that is not your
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
```

**You pick the components.** The plugin lists what is installed on your machine; nothing is preselected and there is no
built-in list of skills worth improving. Without a profile you confirmed, nothing is looked up. A tool that only automates
a private procedure has nothing to learn outside, and the maintenance round is enough for it.

```
/toolbox-review:review mastery                 choose from what is installed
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
| A standard or the owner of a product | Required update |
| Peer-reviewed or industrial research | Proposal |
| Practitioners or preprints, two independent sites | Proposal |
| One practitioner or one preprint | Watch list |
| Community posts only (Medium, forums, social) | Watch list, whatever tier the agent claimed |
| No link | Dropped |

`mastery.py gate` applies this, so it does not depend on an agent's judgement of itself.

### What leaves your machine

Only the general search terms you confirmed and the public standards the profile names. Two things hold that line:

- `mastery.py` refuses terms that carry your name, e-mail, forge host, team repository, project folder or component
  names, a path, a link or a ticket id. It holds back knowledge entries without a public source.
- The agent that searches the web has no file access; the agent that reads your files has no web access.

The script recognises names it can find on your machine. It cannot know every product or customer name, which is why you
see the search terms before you confirm a profile.

## Phases

| Phase | What | State |
|---|---|---|
| 0 | Outdated standards in skill and agent texts, checked against a registry | done |
| 1 | Mastery profiles, domain-scout, source gate, content-analyst, `mastery` mode | done |
| 2 | Judge: exams that measure how good a component is; old and new version compared on the same cases, some held back; a change that does not score better is not kept. Model judges are biased towards position, length and their own output ([survey](https://arxiv.org/abs/2411.15594)), so exact checks come first and the judge compares blind | planned |
| 3 | Levels and a stopping rule: two rounds without a gain put a component into upkeep; removing old workarounds that newer models no longer need, proven by the same exams | planned |
| 4 | Knowledge shared by several components in one place | planned |
