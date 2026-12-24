#!/usr/bin/env python3
"""Exam bench for Toolbox Review (charter D13): is the changed version of a component better than the current one?

Both versions answer the same exams, a judge that does not know which is which marks the answers, and this script counts.
No model runs in here: the review starts the agents, and the script reads their answers straight from the agents' own
logs, so nobody retells an answer on the way to its mark.

  bench.py exams COMPONENT --run-dir DIR
                         save what the exam-writer replied to <run>/exams-<component>.json, for `exams.py add`
  bench.py start COMPONENT --run-dir DIR [--rule better|not-worse] [--rec ID]
                         freeze the current version and make a draft copy to change; prints both folders
  bench.py start COMPONENT --run-dir DIR --bare
                         no draft: the opponent is an empty component ("do what the request asks"). Shows whether the
                         text still adds anything for the model that runs it: earns-its-place | adds-nothing |
                         in-the-way (the answers are better without it) | mixed (better, but a guard exam is lost)
  bench.py tasks BENCH   the draft is ready: write one task per exam and version, print the agents to start
  bench.py pairs BENCH   the answers are in: run the exact checks, write the judges' sheets, print the judges to start
  bench.py verdict BENCH the marks are in: keep | drop | no-gain | again | too-few, with the numbers behind it
  bench.py again BENCH   second and last repetition when the verdict was `again`; results are pooled
  bench.py revise BENCH [--rule R]
                         a second and last draft after drop or no-gain, starting from the first one

BENCH is the folder `start` prints: <run>/bench/<component>-<n>/. The live component is never touched.

What keeps the comparison fair:
  * versions carry random labels; the answers are shown as 1 and 2 in random order, and a second judge gets the
    reverse order, so a preference for the first answer cancels out,
  * a run that opened the key, the other version, the installed component or the exam file does not count, and neither
    does one that ended in an error,
  * every third exam is held back: its details are never printed, so a second draft cannot be fitted to it.
"""
import argparse
import datetime as dt
import glob
import hashlib
import importlib.util as _ilu
import json
import os
import re
import secrets
import shutil
import sys


def _module(name):
    spec = _ilu.spec_from_file_location("tr_" + name, os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CFG = _module("config")
EXAMS = _module("exams")
PROJECTS = os.path.join(CFG.CLAUDE, "projects")
SKIP = shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".venv", ".DS_Store",
                              # secrets are not needed to answer an exam and must not be copied around
                              ".env", ".env.*", ".netrc", ".npmrc", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "id_ed25519*",
                              "credentials", "credentials.json", "secrets.json", "secrets.y*ml")
# An exam is answered by reading. A run that did more acted for real, or knows more than the exam gave it.
ACTS = re.compile(r"^(Bash|PowerShell|Web\w+|Edit|Write|NotebookEdit|Agent|Task|Skill|mcp__.*)$")
MODELS = ("sonnet", "opus", "haiku", "fable")
MAX_ATTEMPTS = 2


def settings():
    return dict({"max_cases": 6, "min_cases": 4, "min_gain": 0.05}, **CFG.config().get("exams", {}))


def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def write(path, value):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2))


def new_id(prefix):
    return "%s-%s" % (prefix, secrets.token_hex(4))


# --- versions -------------------------------------------------------------------------------------------------------

def locate(component):
    """(kind, main file) of a maintained component. A name used by both counts as the skill, as everywhere else."""
    skills, agents = CFG.personal_skills(), CFG.personal_agents()
    if component in skills:
        return "skill", skills[component]
    if component in agents:
        return "agent", agents[component]
    sys.exit("%s is not one of the maintained skills or agents" % component)


def files_of(root):
    """{relative path: content hash} of a version folder, or of one agent file."""
    if os.path.isfile(root):
        with open(root, "rb") as fh:
            return {os.path.basename(root): hashlib.sha256(fh.read()).hexdigest()}
    out = {}
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP(folder, dirs)]
        for n in names:
            p = os.path.join(folder, n)
            if n not in SKIP(folder, names) and os.path.isfile(p):
                with open(p, "rb") as fh:
                    out[os.path.relpath(p, root)] = hashlib.sha256(fh.read()).hexdigest()
    return out


def digest(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:12]


def copy_version(source, target):
    if os.path.isfile(source):
        os.makedirs(target)
        shutil.copy2(source, target)
    else:
        shutil.copytree(source, target, ignore=SKIP, ignore_dangling_symlinks=True)


def model_of(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        head = fh.read().split("\n---", 1)[0]
    m = re.search(r"^model:\s*[\"']?(\w+)", head, re.M)
    return m.group(1) if m and m.group(1) in MODELS else "inherit"


def version_dir(b, side):
    return os.path.join(b["dir"], "versions", b["labels"][side])


def text_of(b, side):
    out = []
    for f in sorted(files_of(version_dir(b, side))):
        if f.endswith(".md"):
            with open(os.path.join(version_dir(b, side), f), encoding="utf-8", errors="replace") as fh:
                out.append(fh.read())
    return "\n".join(out)


def lost_rules(b):
    """Lines the draft no longer has that read like a safety, approval or privacy rule. Exams rarely show that such a rule
    is missing, so a person has to look at them."""
    squash = lambda s: re.sub(r"^(?:[-*>#]+|\d+[.)])\s+", "", " ".join(s.split())).lower()   # a new number is no change
    kept = "\n".join(squash(l) for l in text_of(b, "new").split("\n"))
    words = [w.lower() for w in settings().get("keep_words", [])]
    return [l.strip() for l in text_of(b, "old").split("\n")
            if l.strip() and squash(l) not in kept and any(w in l.lower() for w in words)]


def changed_files(b):
    old, new = files_of(version_dir(b, "old")), files_of(version_dir(b, "new"))
    return sorted(f for f in set(old) | set(new) if old.get(f) != new.get(f))


# --- agent logs -----------------------------------------------------------------------------------------------------

def texts(content):
    if isinstance(content, str):
        return [content]
    return [x.get("text", "") for x in content or [] if isinstance(x, dict) and x.get("type") == "text"]


def read_log(path):
    """What one agent was asked, what it used, and its final message (None while it is still working)."""
    asked, uses, cost, seen, models = [], [], 0.0, set(), {}
    last_id, last_text, last_has_tool, handback, failed, cwd = None, [], False, None, False, None
    try:
        fh = open(path, encoding="utf-8", errors="replace")
    except OSError:
        return None
    with fh:
        for line in fh:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            msg = rec.get("message") or {}
            if rec.get("type") == "user":
                asked += texts(msg.get("content"))
            if rec.get("type") != "assistant":
                continue
            # A run that dies (overloaded, usage limit) ends with a made-up message that holds the error text.
            failed = bool(rec.get("isApiErrorMessage")) or msg.get("model") == "<synthetic>"
            cwd = rec.get("cwd") or cwd
            if msg.get("id") != last_id or last_id is None:
                last_id, last_text, last_has_tool = msg.get("id"), [], False
            last_text += texts(msg.get("content"))
            if str(msg.get("model", "")).startswith("claude-"):
                models[msg["model"]] = models.get(msg["model"], 0) + 1
            for x in msg.get("content") or []:
                if isinstance(x, dict) and x.get("type") == "tool_use":
                    last_has_tool = True
                    if x.get("name") == "SubagentHandback":   # some versions hand the final message back through a tool
                        handback = (x.get("input") or {}).get("message")
                    else:
                        uses.append((x.get("name"), x.get("input") or {}))
            u = msg.get("usage") or {}
            if u and msg.get("id") not in seen:
                seen.add(msg.get("id"))
                cost += (u.get("input_tokens") or 0) + 1.25 * (u.get("cache_creation_input_tokens") or 0) \
                    + 0.1 * (u.get("cache_read_input_tokens") or 0) + 5 * (u.get("output_tokens") or 0)
    final = handback if handback is not None else (
        None if last_has_tool or failed else "\n".join(last_text).strip() or None)
    return {"asked": "\n".join(asked), "uses": uses, "final": final, "cost": int(cost), "cwd": cwd,
            "model": max(sorted(models), key=lambda m: models[m]) if models else None}


def logs_since(iso):
    """Agent logs written after the bench was made, newest first."""
    since = dt.datetime.fromisoformat(iso).timestamp() - 5
    found = [(os.path.getmtime(p), p) for p in glob.glob(os.path.join(PROJECTS, "*", "*", "subagents", "*.jsonl"))]
    return [read_log(p) for t, p in sorted(found, reverse=True) if t >= since]


def answer_of(token, logs):
    """The newest finished run whose task matches `token` (text, or a compiled pattern)."""
    asked = (lambda t: token in t) if isinstance(token, str) else token.search
    done = [l for l in logs if l and l["final"] and asked(l["asked"])]
    return done[0] if done else None


def paths_in(tool, inp, cwd=None):
    """(absolute path, is a search) for everything a tool call could have opened."""
    if tool in ("Grep", "Glob") and not inp.get("path") and not str(inp.get("pattern", "") if tool == "Glob" else "").startswith(
            ("/", "~")):
        return [(cwd, True)] if cwd else []   # without a path it searches the working folder
    out = [(inp[k], tool in ("Grep", "Glob")) for k in ("file_path", "path") if inp.get(k)]
    if tool == "Glob" and str(inp.get("pattern", "")).startswith(("/", "~")):
        out.append((re.split(r"[*?\[{]", inp["pattern"])[0] or "/", True))
    return out


def inside(p, folder):
    return p == folder or p.startswith(folder.rstrip("/") + "/")


def foul(log, bench_dir, allowed, live):
    """Why this run does not count, or None. `allowed`: the only parts of the bench this agent may open."""
    real = lambda p: os.path.realpath(os.path.expanduser(p))
    bench_dir, live, exams = real(bench_dir), real(live), real(EXAMS.FILE)
    allowed, data = [real(p) for p in allowed], real(CFG.data_dir())
    for tool, inp in log["uses"]:
        if ACTS.match(tool or ""):
            return "used %s, which an exam does not allow" % tool
        for p, search in paths_in(tool, inp, log.get("cwd")):
            p = real(os.path.join(log.get("cwd") or "/", os.path.expanduser(p)))
            if inside(p, live) or (search and inside(live, p)):
                return "opened the installed component"
            if p == exams or (search and inside(exams, p)):
                return "opened the exam file"
            if (inside(p, bench_dir) and not any(inside(p, a) for a in allowed)) or (search and inside(bench_dir, p)):
                return "opened other parts of the bench"
            if (inside(p, data) and not any(inside(p, a) for a in allowed)) or (search and inside(data, p)):
                return "opened other data of the review"   # the drafted exams lie in the run folder
    return None


# --- commands -------------------------------------------------------------------------------------------------------

def open_bench(path):
    b = load(os.path.join(path, "key.json"))
    if not b:
        sys.exit("no bench in %s" % path)
    b["dir"] = os.path.abspath(path)
    return b


def save_bench(b):
    write(os.path.join(b["dir"], "key.json"), b)


def bench_exams(component):
    return [x for x in EXAMS.load()["exams"] if x.get("skill") == component and x.get("mode") == "bench"]


def exams_of(b):
    out = {x["id"]: x for x in bench_exams(b["component"])}
    gone = [x for x in b["exams"] if x not in out]
    if gone:
        sys.exit("exam %s was retired or replaced since this bench began: start a new one" % ", ".join(gone))
    return out


def pick(exams, limit):
    """At most `limit` exams with the held-back share kept: guards first, then those the installed version has not
    passed yet, because one that every version passes cannot tell two versions apart."""
    passed = lambda x: bool(x.get("runs")) and x["runs"][-1]["result"] == "pass"
    order = sorted(exams, key=lambda x: (not x.get("must"), passed(x), x["id"]))
    held = [x for x in order if x.get("split") == "held_back"][:max(1, limit // 3)]
    return [x for x in order if x.get("split") != "held_back"][:limit - len(held)] + held


BARE = "\n---\n\nDo what the request asks, as well as you can.\n"


def make(component, run_dir, rule, rec, attempt=1, draft=None, bare=False):
    kind, main_file = locate(component)
    run_dir = CFG.run_folder(run_dir)
    live = os.path.realpath(os.path.dirname(main_file) if kind == "skill" else main_file)
    every = bench_exams(component)
    exams = pick(every, settings()["max_cases"])
    if len(exams) < settings()["min_cases"]:
        sys.exit("%s has %d exams for the bench, at least %d are needed (exam-writer drafts them)" % (
            component, len(exams), settings()["min_cases"]))
    n = 1
    while os.path.exists(os.path.join(run_dir, "bench", "%s-%d" % (CFG.safe_name(component), n))):
        n += 1
    b = {"dir": os.path.abspath(os.path.join(run_dir, "bench", "%s-%d" % (CFG.safe_name(component), n))),
         "component": component, "kind": kind, "main": "SKILL.md" if kind == "skill" else os.path.basename(live),
         "rule": rule, "rec": rec, "exam_set": sorted(x["id"] for x in every),
         "attempt": attempt, "live": live, "live_digest": digest(files_of(live)), "exams": [x["id"] for x in exams],
         "created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
         "labels": {"old": new_id("v"), "new": new_id("v")}, "reps": 0, "tasks": [], "judges": []}
    copy_version(live, version_dir(b, "old"))
    if bare:
        b.update(bare=True, rule="not-worse")
        with open(main_file, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        head = text.split("\n---", 1)[0] if text.startswith("---") else "---\nname: %s" % component.split(":")[-1]
        write(os.path.join(version_dir(b, "new"), b["main"]), head + BARE)
        save_bench(b)
        print("bench: %s\nopponent: the component without its text\nexams: %d" % (b["dir"], len(exams)))
        return
    copy_version(draft or live, version_dir(b, "new"))
    save_bench(b)
    print("bench: %s\ncurrent version (leave it): %s\ndraft to change: %s\nexams: %d" % (
        b["dir"], version_dir(b, "old"), version_dir(b, "new"), len(exams)))


def cmd_exams(a):
    """The writer's brief holds the line `exam set: COMPONENT`, which is how its log is found."""
    day_ago = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)
    line = re.compile(r"^\W*exam set:\s*%s\W*$" % re.escape(a.component), re.M)   # `demo` is not `demo-skill`
    log = answer_of(line, logs_since(day_ago.isoformat(timespec="seconds")))
    if not log:
        sys.exit("no finished exam-writer for %s in the last day" % a.component)
    exams = list_of("title", "input")
    reply, why = json_in(log["final"], lambda v: exams(v) or isinstance(v, dict) and bool(v.get("not_examinable")))
    if why:
        sys.exit("no list of exams in the reply of the exam-writer (%s)\nask the same agent for the whole list again, as "
                 "valid JSON" % why)
    if isinstance(reply, dict):
        print("not examinable: %s" % reply["not_examinable"])
        return
    for x in reply:
        x.pop("id", None)
        x.update(skill=a.component, mode="bench")
    path = os.path.join(CFG.run_folder(a.run_dir), "exams-%s.json" % CFG.safe_name(a.component))
    write(path, reply)
    for x in reply:
        print("- %s%s%s: %s" % (x.get("title"), " (guard)" if x.get("must") else "",
                                " (replaces %s)" % x["replaces"] if x.get("replaces") else "", x.get("expected")))
    print("written: %s" % path)
    bad = [(x.get("title"), EXAMS.bench_problems(x)) for x in reply]
    if any(p for _, p in bad):
        print("cannot be added yet (`exams.py add` refuses them); correct the file:\n" + "\n".join(
            "  %s: %s" % (t, "; ".join(p)) for t, p in bad if p))


def cmd_start(a):
    make(a.component, a.run_dir, a.rule, a.rec, bare=a.bare)


def cmd_revise(a):
    b = open_bench(a.bench)
    r = load(os.path.join(b["dir"], "result.json"), {})
    if r.get("verdict") not in ("drop", "no-gain"):
        sys.exit("a second draft is for a bench that ended in drop or no-gain")
    if b["attempt"] >= MAX_ATTEMPTS:
        sys.exit("this was already the second draft: more tries would only fit the change to the exams")
    if b.get("revised"):
        sys.exit("the second draft of this bench already exists; there is no third")
    make(b["component"], os.path.dirname(os.path.dirname(b["dir"])), a.rule or b["rule"], b["rec"], b["attempt"] + 1,
         version_dir(b, "new"))
    b["revised"] = True
    save_bench(b)


TASK = """# Exam {id}

Play the component defined in `{main}`. Read that file in full first and follow it as your instructions.

- Its folder is `{folder}`. Where its text says `${{CLAUDE_SKILL_DIR}}` or names `{live}`, it means that folder. Read its
  other files only when its text sends you there.
- The request you get is in `{case}/input.md`{material}.
- Open nothing else under `{bench}`, and do not look for this component anywhere else.

Do the work the request asks for and reply with the component's own final result, as its user would see it.
"""


def write_tasks(b):
    b["reps"] += 1
    exams = exams_of(b)
    fresh = []
    for xid in b["exams"]:
        x = exams[xid]
        if not EXAMS.ID.match(xid):
            sys.exit("exam id %r cannot be a folder name" % xid)
        case = os.path.join(b["dir"], "cases", xid)
        write(os.path.join(case, "input.md"), x["input"])
        names = []
        for m in x.get("material") or []:
            names.append(os.path.basename(m["name"]))
            write(os.path.join(case, names[-1]), m["text"])
        for side in ("old", "new"):
            t = {"id": new_id("t"), "exam": xid, "side": side, "rep": b["reps"],
                 "model": model_of(os.path.join(version_dir(b, side), b["main"]))}
            folder = version_dir(b, side)
            write(os.path.join(b["dir"], "tasks", t["id"] + ".md"), TASK.format(
                id=t["id"], main=os.path.join(folder, b["main"]), folder=folder, live=b["live"], case=case, bench=b["dir"],
                material=", with its material in " + ", ".join("`%s`" % n for n in names) if names else ""))
            fresh.append(t)
    secrets.SystemRandom().shuffle(fresh)
    b["tasks"] += fresh
    save_bench(b)
    print("start these agents (toolbox-review:exam-taker), prompt = the text after the bar:")
    for t in fresh:
        print("model %-8s | Read %s and do what it says." % (t["model"], os.path.join(b["dir"], "tasks", t["id"] + ".md")))
    print("then: bench.py pairs %s" % b["dir"])


def cmd_tasks(a):
    b = open_bench(a.bench)
    if b["tasks"]:
        sys.exit("the tasks of this bench are already written")
    changed = changed_files(b)
    if not changed:
        sys.exit("the draft is still identical to the current version")
    if b["kind"] == "agent" and changed != [b["main"]]:
        sys.exit("an installed agent is one file: put what it needs into %s and remove %s from the draft" % (
            b["main"], ", ".join(f for f in changed if f != b["main"])))
    if not b.get("bare"):
        print("changed in the draft: %s · text %d -> %d words" % (
            ", ".join(changed), len(text_of(b, "old").split()), len(text_of(b, "new").split())))
        lost = lost_rules(b)
        if lost:
            print("CAUTION: these lines are gone or reworded and read like safety, approval or privacy rules. Exams will "
                  "not miss them: put them back unless the user says that each may go.")
            for l in lost:
                print("  - %s" % l[:200])
    write_tasks(b)


def cmd_again(a):
    b = open_bench(a.bench)
    if load(os.path.join(b["dir"], "result.json"), {}).get("verdict") != "again":
        sys.exit("a repetition is only for the verdict `again`")
    if b["reps"] != 1:
        sys.exit("the repetition has already begun; there is no third time")
    write_tasks(b)


def exact(check, answer):
    """One exact check: True | False."""
    kind, value, low = check["type"], check.get("value"), answer.lower()
    if kind == "contains":
        return str(value).lower() in low
    if kind == "any_of":
        return any(str(v).lower() in low for v in value)
    if kind == "not_contains":
        return str(value).lower() not in low
    if kind == "regex":
        return bool(re.search(value, answer, re.I | re.M))
    if kind == "not_regex":
        return not re.search(value, answer, re.I | re.M)
    if kind == "max_words":
        return len(answer.split()) <= int(value)
    fenced = re.search(r"```\w*[ \t]*\n(.*?)\n[ \t]*```", answer, re.S)   # valid_json: the block, or the whole answer
    try:
        json.loads(fenced.group(1) if fenced else answer)
        return True
    except ValueError:
        return False


def json_in(text, fits):
    """(value, None) for the first JSON value in a reply that is what the caller needs, else (None, reason). Words or a
    code fence around it and commas before a closing bracket do no harm. When the value itself is broken, a list from
    inside it does not fit and so never stands in for it."""
    why = "no JSON in it"
    for m in re.finditer(r"[\[{]", text or ""):
        rest, error = text[m.start():], None
        for t in (rest, re.sub(r'("(?:[^"\\]|\\.)*")|,(?=\s*[\]}])', lambda c: c.group(1) or "", rest, flags=re.S)):
            try:
                value = json.JSONDecoder().raw_decode(t)[0]
            except ValueError as e:
                error = "%s near: %s" % (e.msg, " ".join(t[max(0, e.pos - 60):e.pos + 20].split()))
                continue
            if fits(value):
                return value, None
            error = None
            break
        if error and why == "no JSON in it":
            why = error
    return None, why


def list_of(*keys):
    return lambda v: isinstance(v, list) and bool(v) and all(isinstance(x, dict) and all(k in x for k in keys) for x in v)


SHEET = """# Sheet {id}

## The request

{input}
{material}
## A good answer, in plain words

{expected}

## Criteria

{criteria}

## Answer 1

<answer-1>
{first}
</answer-1>

## Answer 2

<answer-2>
{second}
</answer-2>
"""


def shown(answer):
    """An answer as it goes on a sheet: it cannot close its own frame and pretend to be the other one."""
    return re.sub(r"<(/?)(answer-\d)", r"<\1 \2", answer)


def cmd_pairs(a):
    b = open_bench(a.bench)
    if any(j["rep"] == b["reps"] for j in b["judges"]):
        sys.exit("the sheets of this repetition are already written")
    exams = exams_of(b)
    logs, waiting = logs_since(b["created"]), []
    for t in b["tasks"]:
        if t.get("answer") is not None or t.get("void"):
            continue
        log = answer_of(t["id"], logs)
        if not log:
            waiting.append(t["id"])
            continue
        t.update(cost=log["cost"], ran_on=log["model"], void=foul(log, b["dir"], [
            os.path.join(b["dir"], "tasks", t["id"] + ".md"), version_dir(b, t["side"]),
            os.path.join(b["dir"], "cases", t["exam"])], b["live"]))
        if not t["void"]:
            t["answer"] = log["final"]
            t["checks"] = [exact(c, log["final"]) for c in exams[t["exam"]].get("checks") or []]
    save_bench(b)
    if waiting and not a.without_missing:
        sys.exit("no finished answer yet for %s\nstart those tasks again, or go on without them: --without-missing"
                 % ", ".join(waiting))
    sheets = []
    for xid in b["exams"]:
        pair = {t["side"]: t for t in b["tasks"] if t["exam"] == xid and t["rep"] == b["reps"] and t.get("answer")}
        if len(pair) == 2 and exams[xid].get("criteria"):
            sheets.append({"id": new_id("s"), "exam": xid, "first": secrets.choice(("old", "new"))})
    for flip in (False, True) if sheets else ():
        j = {"id": new_id("j"), "rep": b["reps"], "sheets": []}
        for s in sheets:
            x, first = exams[s["exam"]], s["first"]
            first = {"old": "new", "new": "old"}[first] if flip else first
            second = {"old": "new", "new": "old"}[first]
            pair = {t["side"]: t["answer"] for t in b["tasks"] if t["exam"] == s["exam"] and t["rep"] == b["reps"]}
            sid = new_id("s")
            j["sheets"].append({"id": sid, "exam": s["exam"], "first": first, "criteria": len(x["criteria"])})
            write(os.path.join(b["dir"], "sheets", j["id"], sid + ".md"), SHEET.format(
                id=sid, input=x["input"], expected=x.get("expected") or "(not given)", first=shown(pair[first]),
                second=shown(pair[second]),
                material="".join("\n### %s\n\n%s\n" % (m["name"], m["text"]) for m in x.get("material") or []),
                criteria="\n".join("%d. %s" % (i + 1, c) for i, c in enumerate(x["criteria"]))))
        b["judges"].append(j)
    b["paired"] = b["reps"]
    save_bench(b)
    void = [t for t in b["tasks"] if t.get("void")]
    if void:
        print("%d run(s) do not count: %s" % (len(void), "; ".join(sorted({t["void"] for t in void}))))
    if sheets:
        print("start these agents (toolbox-review:exam-judge), prompt = the text after the bar:")
        for j in [j for j in b["judges"] if j["rep"] == b["reps"]]:
            print("| Judge batch %s: the sheets %s in %s." % (
                j["id"], ", ".join(s["id"] + ".md" for s in j["sheets"]), os.path.join(b["dir"], "sheets", j["id"])))
    else:
        print("nothing for a judge")
    print("then: bench.py verdict %s" % b["dir"])


def marks_of(judge, log):
    """{exam: {side: [bool per criterion]}} from a judge's reply, or None if it cannot be used."""
    by_id = {r["sheet"]: r for r in json_in(log["final"], list_of("sheet"))[0] or []}
    out = {}
    for s in judge["sheets"]:
        rows = (by_id.get(s["id"]) or {}).get("criteria") or []
        rows = {r.get("n"): r for r in rows if isinstance(r, dict)}
        wanted = [rows.get(i + 1) or {} for i in range(s["criteria"])]
        if not all(isinstance(r.get("answer_1"), bool) and isinstance(r.get("answer_2"), bool) for r in wanted):
            return None
        second = {"old": "new", "new": "old"}[s["first"]]
        out[s["exam"]] = {s["first"]: [r["answer_1"] for r in wanted], second: [r["answer_2"] for r in wanted]}
    return out


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def points(b, exams):
    """{exam: {side: [0..1 per check and criterion]}} for exams both versions answered, averaged over judges and
    repetitions."""
    raw = {}
    for t in b["tasks"]:
        if t.get("answer") is None:
            continue
        crit = [j["marks"][t["exam"]][t["side"]] for j in b["judges"]
                if j["rep"] == t["rep"] and t["exam"] in (j.get("marks") or {})]
        if exams[t["exam"]].get("criteria") and not crit:
            continue   # its partner is missing, so nobody judged it
        row = [float(c) for c in t.get("checks") or []] + [mean(map(float, c)) for c in zip(*crit)]
        raw.setdefault((t["exam"], t["rep"]), {})[t["side"]] = row
    out = {}
    for (xid, _), sides in sorted(raw.items()):
        if len(sides) == 2:
            for side, row in sides.items():
                out.setdefault(xid, {}).setdefault(side, []).append(row)
    return {x: {side: [mean(c) for c in zip(*rows)] for side, rows in sides.items()} for x, sides in out.items()}


def decide(cases, rule, reps, cfg):
    """(verdict, reason). cases: [{split, must, old: [points], new: [points]}]."""
    diffs = [mean(c["new"]) - mean(c["old"]) for c in cases]
    held = [d for d, c in zip(diffs, cases) if c["split"] == "held_back"]
    gain, margin = round(mean(diffs), 6), cfg["min_gain"]
    if len(cases) < cfg["min_cases"] or not held:
        return "too-few", "too few exams could be compared"
    if any(c["must"] and any(o == 1 and n == 0 for o, n in zip(c["old"], c["new"])) for c in cases):
        return "drop", "something the current version must do, and does, is lost"
    wins, losses = len([d for d in diffs if d > 0]), len([d for d in diffs if d < 0])
    if reps == 1 and (wins or losses) and abs(gain) < 2 * margin:
        return "again", "too close to call after one repetition"
    if gain <= -margin:
        return "drop", "the draft scores lower"
    if round(mean(held), 6) <= -margin:
        return "drop", "the draft scores lower on the held-back exams"
    if rule == "not-worse":
        return "keep", "the draft is not worse, which is what this change has to show"
    if gain >= margin and wins > losses:
        return "keep", "the draft scores higher"
    return "no-gain", "the draft does not score higher"


def decide_bare(cases, verdict, cfg):
    """The same question for `--bare`, where the "draft" is the component without its text. The first verdict has settled
    whether a repetition is needed, so here the numbers are taken as final."""
    better = decide([dict(c, must=False) for c in cases], "better", 2, cfg)[0] == "keep"
    if verdict == "keep":
        return ("in-the-way", "without its text the answers are better") if better else \
            ("adds-nothing", "without its text the answers are not worse")
    if better:
        return "mixed", "without its text the answers are better on average, but something it must do is lost"
    return "earns-its-place", "without its text the answers are worse"


def cmd_verdict(a):
    b = open_bench(a.bench)
    exams = exams_of(b)
    if not b["reps"] or b.get("paired") != b["reps"]:
        sys.exit("the answers of this repetition are not collected yet: bench.py pairs %s" % b["dir"])
    logs = logs_since(b["created"])
    for j in b["judges"]:
        if j.get("marks"):
            continue
        log = answer_of(j["id"], logs)
        if not log:
            sys.exit("judge %s has not finished" % j["id"])
        why = foul(log, b["dir"], [os.path.join(b["dir"], "sheets", j["id"])], b["live"])
        j["marks"] = None if why else marks_of(j, log)
        if not j["marks"]:
            sys.exit("the reply of judge %s cannot be used (%s): start it again" % (j["id"], why or "marks are missing"))
    save_bench(b)
    before = load(os.path.join(b["dir"], "result.json"), {}) or {}
    pts = points(b, exams)
    cases = [{"exam": x, "split": exams[x].get("split", "practice"), "must": bool(exams[x].get("must")), **pts[x]}
             for x in b["exams"] if x in pts]
    verdict, reason = decide(cases, b["rule"], b["reps"], settings())
    if b.get("bare") and verdict in ("keep", "drop"):
        verdict, reason = decide_bare(cases, verdict, settings())
    diffs = [mean(c["new"]) - mean(c["old"]) for c in cases]
    ran = {s: [t for t in b["tasks"] if t["side"] == s and t.get("answer")] for s in ("old", "new")}
    ratio = lambda f: round(mean(map(f, ran["new"])) / (mean(map(f, ran["old"])) or 1), 2) if all(ran.values()) else None
    result = {"component": b["component"], "rec": b["rec"], "rule": b["rule"], "attempt": b["attempt"], "reps": b["reps"],
              "verdict": verdict, "reason": reason, "old": round(mean(mean(c["old"]) for c in cases), 3),
              "new": round(mean(mean(c["new"]) for c in cases), 3),
              "held_back_gain": round(mean(d for d, c in zip(diffs, cases) if c["split"] == "held_back"), 3),
              "better": len([d for d in diffs if d > 0]), "worse": len([d for d in diffs if d < 0]),
              "same": len([d for d in diffs if d == 0]), "not_compared": len(b["exams"]) - len(cases),
              "length_ratio": ratio(lambda t: len(t["answer"].split())), "cost_ratio": ratio(lambda t: t["cost"]),
              "bare": bool(b.get("bare")), "models": sorted({t["ran_on"] for t in b["tasks"] if t.get("ran_on")}),
              "words": [len(text_of(b, s).split()) for s in ("old", "new")],
              "exam_set": b.get("exam_set"), "changed": changed_files(b), "live_changed": digest(files_of(b["live"])) != b["live_digest"], "cases": cases}
    write(os.path.join(b["dir"], "result.json"), result)
    if verdict not in ("again", "too-few") and before.get("verdict") != verdict:
        record(b, cases, verdict)
    show(b, result, exams)


def record(b, cases, verdict):
    """Every exam remembers how the version that stays installed did on it."""
    side = "new" if verdict == "keep" else "old"
    held = EXAMS.lock()  # noqa: F841 - released when the process exits
    db = EXAMS.load()
    version = "bench:" + digest(files_of(version_dir(b, side)))
    for c in cases:
        x, score = EXAMS.find(db, c["exam"]), mean(c[side])
        x.setdefault("runs", []).append({
            "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "commit": version,
            "result": "pass" if score == 1 else "fail" if score == 0 else "partial", "score": round(score, 3),
            "note": "%s: before %.2f, %s %.2f" % (verdict, mean(c["old"]), "bare" if b.get("bare") else "draft",
                                                  mean(c["new"]))})
    EXAMS.save(db)


def show(b, r, exams):
    print("verdict: %s - %s" % (r["verdict"], r["reason"]))
    print("score %.2f -> %.2f · better on %d, worse on %d, same on %d · held back %+.2f · repetitions %d · attempt %d" % (
        r["old"], r["new"], r["better"], r["worse"], r["same"], r["held_back_gain"], r["reps"], r["attempt"]))
    print("text %d -> %d words · ran on %s" % (r["words"][0], r["words"][1], ", ".join(r["models"]) or "unknown model"))
    if r["cost_ratio"]:
        print("answers %.2fx as long, runs %.2fx as expensive" % (r["length_ratio"], r["cost_ratio"]))
    if r["not_compared"]:
        print("%d exam(s) could not be compared" % r["not_compared"])
    for c in r["cases"]:
        if c["split"] == "held_back":
            continue
        x = exams[c["exam"]]
        print("  %s %s: %.2f -> %.2f" % (c["exam"], x["title"], mean(c["old"]), mean(c["new"])))
        names = ["%s %s" % (k["type"], k.get("value", "")) for k in x.get("checks") or []] + list(x.get("criteria") or [])
        for name, o, n in zip(names, c["old"], c["new"]):
            if n < 1 or o != n:
                print("     %.2f -> %.2f  %s" % (o, n, name))
    if not r["bare"]:
        print("files the draft changes: %s" % ", ".join(r["changed"]))
    if r["live_changed"]:
        print("CAUTION: the installed component changed since this bench began; compare before copying the draft over it")
    if r["verdict"] == "again":
        print("next: bench.py again %s" % b["dir"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("exams")
    p.add_argument("component")
    p.add_argument("--run-dir", required=True)
    p = sub.add_parser("start")
    p.add_argument("component")
    p.add_argument("--run-dir", required=True)
    p.add_argument("--rule", choices=("better", "not-worse"), default="better")
    p.add_argument("--rec", default="")
    p.add_argument("--bare", action="store_true")
    for name in ("tasks", "pairs", "verdict", "again", "revise"):
        p = sub.add_parser(name)
        p.add_argument("bench")
        if name == "pairs":
            p.add_argument("--without-missing", action="store_true")
        if name == "revise":
            p.add_argument("--rule", choices=("better", "not-worse"))
    a = ap.parse_args()
    if not a.cmd:
        ap.print_help()
        return
    {"exams": cmd_exams, "start": cmd_start, "tasks": cmd_tasks, "pairs": cmd_pairs, "verdict": cmd_verdict, "again": cmd_again,
     "revise": cmd_revise}[a.cmd](a)


if __name__ == "__main__":
    main()
