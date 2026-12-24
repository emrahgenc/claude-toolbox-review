---
name: scheduled
description: "Unattended Toolbox Review round (report only). Use only when a scheduled task asks for it."
argument-hint: "[--monthly] [--quarterly] [--scout] [--since 30d]"
allowed-tools: Read, Grep, Glob, Agent, ToolSearch, Bash(python3 -I ${CLAUDE_PLUGIN_ROOT}/skills/review/scripts/*)
---

# Toolbox Review — the unattended round

`/toolbox-review:review` runs only when a person types it, so a scheduled task cannot start it. This is its door for
scheduled tasks. The instructions are the same ones; nothing is repeated here.

**Arguments given:** «$ARGUMENTS» (empty between «» means none.)

1. Read `${CLAUDE_PLUGIN_ROOT}/skills/review/SKILL.md` and follow it as if it had been started with `--scheduled` and the
   arguments above. In that file and the files it points to, the variable CLAUDE_SKILL_DIR stands for
   `${CLAUDE_PLUGIN_ROOT}/skills/review` and CLAUDE_PLUGIN_ROOT for `${CLAUDE_PLUGIN_ROOT}`: write the full path in every
   command, that exact form is pre-approved.
2. Nobody is there to answer. Ask nothing, apply nothing, write only to the data folder, and end after step 4 with the
   notification.
3. No charter in the data folder: setup has not been run. Do not run it; say so in the notification and stop.
4. A step that is refused stays undone. Do not look for another way to do it: name it in the report, or in the
   notification when the report itself could not be written.
