# The decision menu — wording and form

`$S` and the data folder are defined in SKILL.md; this is its step 5 in detail.

**Standard (charter V1):** someone who has never seen this system or the project must be able to read the menu and
choose with confidence. Looking at an option they must understand: **what changes, what it costs me, can I go back.**
Describe the outcome, not the mechanism. Technical detail is not dropped; it moves to the option's preview.

`ledger.py menu` prints the open recommendations in menu order. Write any missing `plain_*` fields first, by the rules
below, with `ledger.py edit <id> plain_title="…" plain_effect="…" plain_cost="…" plain_group=… recommended=true`.

1. **Chat summary (before the menu, at most 5 lines):** how many recommendations, which you recommend and why, how
   many are shown this round. No ids, area codes or tool names.
2. **Menu — one `AskUserQuestion` call, at most 4 questions:**
   - **Group questions** (`multiSelect: true`) in `plain_group` order: Security and backup · Lighter sessions · Skill
     fixes · Up-to-date knowledge · Tidy-up · Measurement. At most 4 options each, recommended first; at most 3 group questions per round —
     the rest stay open and the summary says how many wait. Question text: "<Group>: which should I do? Unticked items
     wait for the next round; nothing is deleted."
   - **Choice questions** (`needs_choice`): one single-choice question each, your recommendation first and "Not now"
     last; they come before the group questions and count toward the 4.
   - **Option format:** `label` = `plain_title` (+ " (Recommended)"), about 45 characters, starts with a verb, states
     the outcome. `description` = `plain_effect` + " " + `plain_cost`, about 220 characters. `preview` = the technical
     layer: id · component · kind · impact/effort · door · complexity · what it rests on · which files change. For `kind`
     knowledge also the exact text that would go in and the source: it comes from outside.
   - If the retention dry run lists items: one more single-choice question, "Delete the review's episode quotes older
     than <N> days for good?" — "Yes, delete" / "Not now".
   - **No question tool** (`AskUserQuestion` is missing or refused): write the same options as one numbered list in the
     chat, groups as headings, each with its title, effect and cost, and end with one question: which numbers? Wait for
     the answer. The user may also answer with ids from the report, or with "all recommended"; that always works, with
     the menu too.
3. **Writing rules** (`plain_*` and menu text): no recommendation ids, area codes (D6), effort letters (S, M, XS),
   "one-way / reversible" labels, or tool and command names (kubectl, curl, hook, MCP, frontmatter, allow rule) —
   say what they do ("a check that runs before a command", "a connection that gives Claude tools"). Effort as time
   ("~5 min", "~1 hour", "half a day"); doors as consequences ("easy to undo", "changes your settings; reversible, I
   will say what happens first", "deleted items do not come back"). One option, one outcome.
4. **Example**

| | Bad | Good |
|---|---|---|
| label | kubectl guard hook | Block risky commands in production (Recommended) |
| description | T-08 · prod-incident · security · high/M · one-way — a script that runs before Claude executes a command; blocks exec/rollout/apply in prod | Claude can no longer delete or restart production services on its own; deleting a single pod asks you first. ~1 hour; adds a check to your settings, easy to remove. |
