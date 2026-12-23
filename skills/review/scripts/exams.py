#!/usr/bin/env python3
"""Exam set for Toolbox Review (charter D13): real past situations where a skill went wrong or
had to be right, kept so a skill change can be tried on them before and after it is applied.

File: ~/.claude/toolbox-review/exams.json (outside the skills repo; holds MR numbers and commit SHAs).
Each exam: id, skill, title, source (where it came from), input, expected (plain words), criteria (checkable lines),
runnable (true only when it can run without writing anywhere), how_to_run (the command the user starts), runs[].

An exam with "mode": "bench" is self-contained: bench.py lets two versions of the component answer it. It also has
material [{name, text}] (files the request refers to), checks [{type, value}] (decided without a model: contains, any_of,
not_contains, regex, not_regex, max_words, valid_json) and must (true: losing this is never acceptable). `add` checks
such exams and holds back every third one of a component; `list` and `for-skill` do not show what those contain.

  exams.py list [--skill S]                 one line per exam with its last result
  exams.py show ID                          everything about one exam, including how to run it
  exams.py for-skill S                      the runnable exams of a skill, as commands (used before/after a change)
  exams.py record ID pass|fail|partial --commit SHA [--note TEXT]
  exams.py add --file exams.json            add exams (ids assigned if missing)

Exams never write to GitLab or any other system: an exam that cannot run read-only stays runnable=false until the
skill has a dry-run path; it is still useful as a written expectation for review.
"""
import argparse
import datetime as dt
import fcntl
import json
import os
import re
import sys

import importlib.util as _ilu

_spec = _ilu.spec_from_file_location("tr_config", os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.py"))
CFG = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(CFG)


DATA = CFG.data_dir()
FILE = os.path.join(DATA, "exams.json")


def load():
    try:
        with open(FILE, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {"exams": []}


def save(db):
    os.makedirs(DATA, mode=0o700, exist_ok=True)
    tmp = "%s.tmp.%d" % (FILE, os.getpid())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(db, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, FILE)


def lock():
    os.makedirs(DATA, mode=0o700, exist_ok=True)
    fh = open(FILE + ".lock", "w")
    fcntl.flock(fh, fcntl.LOCK_EX)
    return fh


def find(db, xid):
    for x in db["exams"]:
        if x["id"] == xid:
            return x
    sys.exit("no exam %s" % xid)


CHECKS = ("contains", "any_of", "not_contains", "regex", "not_regex", "max_words", "valid_json")


def bench_problems(x):
    """Why a bench exam cannot be used, as a list."""
    out = []
    if x.get("skill") not in set(CFG.personal_skills()) | set(CFG.personal_agents()):
        out.append("skill: %s is not one of the maintained skills or agents" % x.get("skill"))
    for k in ("title", "input", "expected"):
        if not str(x.get(k) or "").strip():
            out.append("%s is missing" % k)
    names = [str(m.get("name") or "") if isinstance(m, dict) and m.get("text") else "" for m in x.get("material") or []]
    if any(not n or n != os.path.basename(n) or n == "input.md" for n in names) or len(set(names)) != len(names):
        out.append("material: every entry needs a text and its own plain file name (not input.md)")
    criteria = x.get("criteria") or []
    if not all(isinstance(c, str) and c.strip() for c in criteria):
        out.append("criteria: a list of sentences")
    for c in x.get("checks") or []:
        kind, value = (c.get("type"), c.get("value")) if isinstance(c, dict) else (None, None)
        ok = kind in CHECKS and (kind == "valid_json" or bool(value))
        if ok and kind == "any_of":
            ok = isinstance(value, list)
        if ok and kind == "max_words":
            ok = isinstance(value, int)
        if ok and kind in ("regex", "not_regex"):
            try:
                re.compile(value)
            except (re.error, TypeError):
                ok = False
        if not ok:
            out.append("checks: %s cannot be used" % json.dumps(c, ensure_ascii=False))
    if len(criteria) + len(x.get("checks") or []) < 2:
        out.append("at least two checks or criteria are needed")
    return out


def last(x):
    return x["runs"][-1] if x.get("runs") else None


def title(x):
    return "(held back)" if x.get("split") == "held_back" else x["title"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("list"); p.add_argument("--skill")
    p = sub.add_parser("show"); p.add_argument("id")
    p = sub.add_parser("for-skill"); p.add_argument("skill")
    p = sub.add_parser("record"); p.add_argument("id"); p.add_argument("result", choices=("pass", "fail", "partial"))
    p.add_argument("--commit", required=True); p.add_argument("--note", default="")
    p = sub.add_parser("add"); p.add_argument("--file", required=True)
    a = ap.parse_args()
    if not a.cmd:
        ap.print_help()
        return
    if a.cmd in ("record", "add"):
        held = lock()  # noqa: F841
    db = load()

    if a.cmd == "list":
        xs = [x for x in db["exams"] if not a.skill or x["skill"] == a.skill]
        for x in xs:
            l = last(x)
            kind = "bench" if x.get("mode") == "bench" else "runnable" if x.get("runnable") else "written"
            print("%-5s %-26s %-9s %-55s %s" % (x["id"], x["skill"], kind, title(x)[:55],
                                               ("%s @%s" % (l["result"], l["commit"][:14])) if l else "-"))
        if not xs:
            print("(no exams)")
    elif a.cmd == "show":
        print(json.dumps(find(db, a.id), ensure_ascii=False, indent=2))
    elif a.cmd == "for-skill":
        xs = [x for x in db["exams"] if x["skill"] == a.skill]
        bench = [x for x in xs if x.get("mode") == "bench"]
        if bench:
            print("%d exams for the bench (bench.py): %s" % (len(bench), " · ".join(title(x) for x in bench)))
        for x in xs:
            if x.get("mode") == "bench":
                continue
            if x.get("runnable"):
                print("%s  %s\n    %s\n    expected: %s" % (x["id"], x["title"], x["how_to_run"], x["expected"]))
            else:
                print("%s  %s  (written expectation; no read-only run yet: %s)" % (x["id"], x["title"], x.get("why_not_runnable", "")))
        if not xs:
            print("(no exams for %s)" % a.skill)
    elif a.cmd == "record":
        x = find(db, a.id)
        x.setdefault("runs", []).append({"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                         "commit": a.commit, "result": a.result, "note": a.note})
        save(db)
        print("%s %s @%s" % (a.id, a.result, a.commit[:8]))
    elif a.cmd == "add":
        new = json.load(open(a.file, encoding="utf-8"))
        bad = ["%s: %s" % (x.get("title") or "exam %d" % (i + 1), "; ".join(p)) for i, x in enumerate(new)
               for p in [bench_problems(x) if x.get("mode") == "bench" else []] if p]
        if bad:
            sys.exit("nothing added:\n  " + "\n  ".join(bad))
        n = len(db["exams"])
        ids = []
        for x in new:
            n += 1
            x.setdefault("id", "X%02d" % n)
            x.setdefault("runs", [])
            x.setdefault("created", dt.date.today().isoformat())
            if x.get("mode") == "bench":
                before = [y for y in db["exams"] if y["skill"] == x["skill"] and y.get("mode") == "bench"]
                x["split"] = "held_back" if len(before) % 3 == 2 else "practice"
            db["exams"].append(x)
            ids.append(x["id"])
        save(db)
        print(" ".join(ids))


if __name__ == "__main__":
    main()
