#!/usr/bin/env python3
"""Shared knowledge packs (charter D7, D15) for Toolbox Review: knowledge several components rest on, kept in one place.

A pack is one Markdown file in the data folder (knowledge/<topic>.md) with topic, title, edition, source, tier and the
date it was checked. Components do not point to it: each carries a marked copy, so it still works when it is shared,
moved, or used without this plugin. The mark holds the edition and a fingerprint, which is how a copy that is behind the
pack, or was changed by hand, is found.

  packs.py list [TOPIC]                 packs, and the state of every copy: current | outdated | edited | no-pack
  packs.py candidates [--run-dir DIR]   standards that two or more components cite and no pack covers
  packs.py save --file pack.md          check a pack (a new one or a new edition) and show what the user has to approve: its
                                        text or what changed, and who would carry it. Stores nothing, prints a code
  packs.py save --file pack.md --approved CODE
                                        store it after the user's yes; another text than the one shown is refused. Lists the
                                        copies now behind
  packs.py place TOPIC --bench BENCH [--file REL] [--discard-edits]
                                        put the current pack into the draft of a bench. Every copy the component already
                                        has is replaced; --file says where a first copy goes
  packs.py place TOPIC --component C --run-dir DIR [--file REL] [--discard-edits]
                                        the same for a component without a bench: writes the changed file to
                                        <run>/shared/ and says which installed file it is meant to replace

This script writes to the data folder only. A copy replaces only what stands between its marks; what a component adds
around them stays. A copy that was edited by hand is never overwritten without --discard-edits.
"""
import argparse
import datetime as dt
import difflib
import glob
import hashlib
import importlib.util as _ilu
import json
import os
import re
import sys


def _module(name):
    spec = _ilu.spec_from_file_location("tr_" + name, os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CFG = _module("config")
DATA = CFG.data_dir()
FOLDER = os.path.join(DATA, "knowledge")
SKIP_DIRS = {".git", "node_modules", "__pycache__"}
FIELDS = ("topic", "title", "edition", "source", "tier", "checked", "standard")
HOME_PATH = re.compile(r"(?:^|[\s(\"'`])(?:~/|/(?:Users|home|srv|opt|mnt|Volumes)/|[A-Za-z]:\\)")
BLOCK = re.compile(r"<!-- shared-knowledge: ([\w-]+) \| edition: ([^|\n]*?) \| ([0-9a-f]{12}) \|([^\n]*)-->\n(.*?)\n?"
                   r"<!-- /shared-knowledge: \1 -->", re.S)
AGENT_WORDS = 300   # an agent file is read whole in every run, so a long copy in it is paid for every time


def settings():
    return dict({"max_words": 800}, **CFG.config().get("packs", {}))


def read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except (OSError, UnicodeDecodeError):
        return None


def write(path, text):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def parse(text):
    """{topic, title, ..., body} of a pack file, or None."""
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*\n(.*)$", text or "", re.S)
    if not m:
        return None
    p = {}
    for line in m.group(1).split("\n"):
        k, _, v = line.partition(":")
        if k.strip() in FIELDS:
            p[k.strip()] = v.strip().strip("\"'")
    p["body"] = m.group(2).strip()
    return p


def fingerprint(edition, body):
    return hashlib.sha256(("%s\n%s" % (edition.strip(), body.strip())).encode("utf-8")).hexdigest()[:12]


def mark_of(p):
    return fingerprint(p.get("edition", ""), p["body"])


def packs():
    """{topic: pack}"""
    out = {}
    for f in sorted(glob.glob(os.path.join(FOLDER, "*.md"))):
        p = parse(read(f))
        if p and p.get("topic") == os.path.basename(f)[:-3]:
            out[p["topic"]] = dict({k: "?" for k in FIELDS if k != "standard"}, **p)   # one edited by hand may lack some
    return out


def block(p):
    return "<!-- shared-knowledge: %s | edition: %s | %s | %s, checked %s, %s | change the pack, not this copy -->\n%s\n" \
           "<!-- /shared-knowledge: %s -->" % (p["topic"], p["edition"], mark_of(p), p["title"], p["checked"], p["source"],
                                              p["body"], p["topic"])


def md_files(root):
    """Relative paths of a skill's own .md files; skills nested inside it are components of their own."""
    out = []
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not os.path.exists(os.path.join(folder, d, "SKILL.md")))
        out += [os.path.relpath(os.path.join(folder, n), root) for n in sorted(names) if n.endswith(".md")]
    return out


def component_files():
    """[(component, kind, root, relative path)] of every .md file of a maintained component."""
    out = []
    for name, main in sorted(CFG.personal_skills().items()):
        root = os.path.dirname(main)
        out += [(name, "skill", root, rel) for rel in md_files(root)]
    out += [(n, "agent", os.path.dirname(p), os.path.basename(p)) for n, p in sorted(CFG.personal_agents().items())]
    return out


def copies(known=None):
    """[{topic, component, kind, file, edition, state, first_line, last_line}] of every marked copy."""
    known, out = packs() if known is None else known, []
    for name, kind, root, rel in component_files():
        text = read(os.path.join(root, rel)) or ""
        for m in BLOCK.finditer(text):
            topic, edition, mark, about, body = m.groups()
            if fingerprint(edition, body) != mark:
                state = "edited"
            elif topic not in known:
                state = "no-pack"
            else:
                state = "current" if mark == mark_of(known[topic]) else "outdated"
            out.append({"topic": topic, "component": name, "kind": kind, "file": os.path.join(root, rel), "edition": edition,
                        "about": about.strip(), "state": state, "first_line": text.count("\n", 0, m.start()) + 1,
                        "last_line": text.count("\n", 0, m.end()) + 1})
    return out


def candidates(components, known=None):
    """[{topic, components}] of standards that several components cite and no pack covers. `components` is the part of
    knowledge.json with that name."""
    known = packs() if known is None else known
    covered = {p.get("standard") for p in known.values()} | set(known)
    users = {}
    for name, info in sorted((components or {}).items()):
        for sid in info.get("standards", {}):
            users.setdefault(sid, []).append(name)
    return [{"topic": sid, "components": names} for sid, names in sorted(users.items(), key=lambda kv: (-len(kv[1]), kv[0]))
            if len(names) >= 2 and sid not in covered]


def survey(registry, components, max_age, today):
    """What the knowledge sensor adds to its run: (checks, packs due for a re-check, the `shared` part of the file)."""
    known, checks, due = packs(), [], []
    found = copies(known)
    waiting = []
    for topic, p in known.items():
        has = {c["component"] for c in found if c["topic"] == topic}
        without = [n for n, info in sorted((components or {}).items())
                   if p.get("standard") in info.get("standards", {}) and n not in has]
        if without:
            waiting.append({"topic": topic, "components": without})
            checks.append({"area": "shared", "name": topic, "topic": topic, "status": "INFO",
                           "reason": "cited without a copy of the pack in: %s" % ", ".join(without)})
    for c in found:
        if c["state"] == "current":
            continue
        reason = {"outdated": "its copy of '%s' (edition %s) is behind the pack (edition %s)" % (
                      c["topic"], c["edition"], known.get(c["topic"], {}).get("edition")),
                  "edited": "its copy of '%s' was changed by hand: move the change into the pack or outside the marks" % c["topic"],
                  "no-pack": "holds a copy of '%s', for which there is no pack here" % c["topic"]}[c["state"]]
        checks.append({"area": "shared", "name": c["component"], "component": c["component"], "file": c["file"],
                       "line": c["first_line"], "topic": c["topic"], "reason": reason,
                       "status": "INFO" if c["state"] == "no-pack" else "WARN"})
    for topic, p in known.items():
        std = registry.get(p.get("standard") or "")
        if std:
            if p["edition"] != str(std.get("current")):
                checks.append({"area": "shared", "name": topic, "topic": topic, "status": "WARN",
                               "reason": "the pack holds edition %s, the standards registry says %s is current" % (
                                   p["edition"], std.get("current"))})
            continue   # its age is the age of the registry entry
        try:
            age = (today - dt.date.fromisoformat(p.get("checked", ""))).days
        except ValueError:
            age = None
        if age is None or age > max_age:
            due.append({"id": topic, "name": p["title"], "current": p["edition"], "verified": p.get("checked"),
                        "source": p["source"]})
            checks.append({"area": "shared", "name": topic, "topic": topic, "status": "WARN",
                           "reason": "the pack was checked %s; re-check from %s" % (p.get("checked") or "never", p["source"])})
    return checks, due, {"packs": len(known), "outdated": len([c for c in found if c["state"] == "outdated"]),
                         "edited": len([c for c in found if c["state"] == "edited"]), "copies": found, "without_copy": waiting,
                         "candidates": candidates(components, known)}


# --- commands -------------------------------------------------------------------------------------------------------

def latest_knowledge(run_dir):
    run_dir = run_dir or (sorted(glob.glob(os.path.join(DATA, "runs", "*", "knowledge.json"))) or [""])[-1]
    path = run_dir if run_dir.endswith(".json") else os.path.join(run_dir, "knowledge.json")
    try:
        return json.loads(read(path) or "{}")
    except ValueError:
        return {}


def cmd_list(a):
    known = packs()
    found = [c for c in copies(known) if not a.topic or c["topic"] == a.topic]
    topics = [t for t in sorted(set(known) | {c["topic"] for c in found}) if not a.topic or t == a.topic]
    for t in topics:
        p = known.get(t)
        print("%s: %s" % (t, "%s, edition %s, %s, checked %s, %s" % (
            p["title"], p["edition"], p["tier"], p["checked"], p["source"]) if p else "no pack here"))
        for c in found:
            if c["topic"] == t:
                print("  %-9s %-40s %s:%d" % (c["state"], c["component"], c["file"].replace(CFG.HOME, "~", 1), c["first_line"]))
    if not topics:
        print("(no shared knowledge)")


def cmd_candidates(a):
    rows = candidates(latest_knowledge(a.run_dir).get("components"))
    for r in rows:
        print("%-24s %d components: %s" % (r["topic"], len(r["components"]), ", ".join(r["components"])))
    if not rows:
        print("(none)")


def problems(p, today):
    mastery = _module("mastery")
    out = ["%s is missing" % f for f in FIELDS if f != "standard" and not p.get(f)]
    if not re.match(r"^[a-z0-9][a-z0-9-]*$", p.get("topic", "")):
        out.append("topic: lower-case letters, digits and hyphens")
    if any("|" in p.get(f, "") or "--" in p.get(f, "") for f in ("edition", "title", "source")):
        out.append("edition, title and source may not contain '|' or '--'")
    if p.get("tier") not in mastery.TIERS or p.get("tier") == "community":
        out.append("tier: one of %s" % ", ".join(t for t in mastery.TIERS if t != "community"))
    names = mastery.local_names()
    if not mastery.public_source(p.get("source"), names):
        out.append("source: a public web address")
    try:
        if dt.date.fromisoformat(p.get("checked", "")) > today:
            out.append("checked: lies in the future")
    except ValueError:
        out.append("checked: YYYY-MM-DD")
    words = len(p["body"].split())
    if not words or words > settings()["max_words"]:
        out.append("text: 1 to %d words, it has %d. A pack holds what changes a decision, not the whole standard" % (
            settings()["max_words"], words))
    if "shared-knowledge:" in p["body"]:
        out.append("text: holds the marks of a copy")
    for f in ("title", "edition"):   # these reach the web when the pack is due for a re-check
        why = mastery.leak(p.get(f, ""), names)
        if why:
            out.append("%s: carries %s" % (f, why))
    own = mastery.own_name(p["body"], names) or ("an e-mail address" if mastery.MAIL.search(p["body"]) else None) \
        or ("a path on a computer" if HOME_PATH.search(p["body"]) else None)
    if own:
        out.append("text: carries %s. A pack is general knowledge; what is special to you belongs in the component" % own)
    std = CFG.standards().get(p.get("standard") or "")
    if p.get("standard") and not std:
        out.append("standard: %s is not in the standards registry" % p["standard"])
    elif std and str(std.get("current")) != p.get("edition"):
        out.append("edition: %s, but the standards registry says %s is current; correct whichever is wrong" % (
            p.get("edition"), std.get("current")))
    return out


def cmd_save(a):
    text = read(a.file)
    p = parse(text)
    if not p:
        sys.exit("cannot read a pack from %s (front matter and text)" % a.file)
    bad = problems(p, dt.date.today())
    if bad:
        sys.exit("not saved:\n  " + "\n  ".join(bad))
    path = os.path.join(FOLDER, p["topic"] + ".md")
    before = read(path)
    old = parse(before)
    code = hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
    if a.approved != code:
        if before is None:
            print(text.strip())
        else:
            print("\n".join(difflib.unified_diff(before.splitlines(), text.splitlines(), "stored", "new", lineterm="", n=1))
                  or "(no change)")
        users = {c["component"] for c in copies() if c["topic"] == p["topic"]}
        users |= {n for n, info in (latest_knowledge(None).get("components") or {}).items()
                  if p.get("standard") and p["standard"] in info.get("standards", {})}
        print("\nwould go into: %s" % (", ".join(sorted(users)) or "the components you choose"))
        print("source: %s" % p["source"])
        if a.approved:
            sys.exit("not stored: this is not the text that was approved. Show it to the user again")
        print("NOT STORED YET. Show the user this text and these names; after their yes: --approved %s" % code)
        return
    if before is not None and (not old or mark_of(old) != mark_of(p)):
        write(os.path.join(FOLDER, "previous", "%s-%s.md" % (
            p["topic"], mark_of(old) if old else hashlib.sha256(before.encode("utf-8")).hexdigest()[:12])), before)
    write(path, text)
    behind = [c for c in copies() if c["topic"] == p["topic"] and c["state"] != "current"]
    print("%s: %s" % ("updated" if before is not None else "saved", path))
    for c in behind:
        print("  %-9s %s" % (c["state"], c["component"]))
    print("%d cop%s to bring up to date" % (len(behind), "y" if len(behind) == 1 else "ies"))


def put(p, get, files, main, rel, discard):
    """[(relative path, new text, what was done)] for the component whose files `get` reads. Every copy it has is
    replaced; without one, a first copy goes to `rel` or the usual place."""
    out = []
    for f in files:
        text = get(f) or ""
        if not any(m.group(1) == p["topic"] for m in BLOCK.finditer(text)):
            continue

        def swap(m):
            if m.group(1) != p["topic"]:
                return m.group(0)
            if fingerprint(m.group(2), m.group(5)) != m.group(3) and not discard:
                sys.exit("%s: this copy was changed by hand. Move the change into the pack or outside the marks, or pass "
                         "--discard-edits" % f)
            return block(p)
        out.append((f, BLOCK.sub(swap, text), "replaced the copy"))
    if rel:
        rel = os.path.normpath(rel)
        if os.path.isabs(rel) or rel.startswith("..") or not rel.endswith(".md"):
            sys.exit("--file: a .md file inside the component")
        if out and rel not in [f for f, _, _ in out]:
            sys.exit("--file: the component already has a copy in %s; leave --file out" % out[0][0])
    if out:
        return out
    rel = rel or (main if main != "SKILL.md" else os.path.join("references", p["topic"] + ".md"))
    if main != "SKILL.md" and rel != main:
        sys.exit("--file: an installed agent is one file, %s" % main)
    text = get(rel)
    if text is None:
        return [(rel, "# %s\n\n%s\n" % (p["title"], block(p)), "new file: the main file needs a line that says when to read it")]
    return [(rel, text.rstrip("\n") + "\n\n" + block(p) + "\n", "added at the end: remove what the component said about it before")]


def raw(path):
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        return b""


def sha(path):
    return hashlib.sha256(raw(path)).hexdigest() if os.path.exists(path) else None


def cmd_place(a):
    p = packs().get(a.topic) or sys.exit("no pack %s" % a.topic)
    if a.bench:
        key = json.loads(read(os.path.join(a.bench, "key.json")) or "{}")
        if not key:
            sys.exit("no bench in %s" % a.bench)
        if key.get("tasks") or key.get("bare"):
            sys.exit("this bench is already running, its draft is closed")
        source = target = os.path.join(a.bench, "versions", key["labels"]["new"])
        main, installed = key["main"], None
    elif a.component and a.run_dir:
        skills, agents = CFG.personal_skills(), CFG.personal_agents()
        path = skills.get(a.component) or agents.get(a.component) or sys.exit("%s is not a maintained component" % a.component)
        source, main = os.path.dirname(path), os.path.basename(path)
        target, installed = os.path.join(CFG.run_folder(a.run_dir), "shared", CFG.safe_name(a.component)), source
    else:
        sys.exit("name a --bench, or a --component with --run-dir")
    if not (os.path.realpath(target) + "/").startswith(os.path.realpath(DATA) + "/"):
        sys.exit("%s is outside the data folder; this script never writes to a component" % target)
    base_file = os.path.join(target, ".prepared-from.json")
    base = json.loads(read(base_file) or "{}") if installed else {}
    # A file prepared earlier in this run and not installed yet is carried on, so a second topic does not undo the first.
    waiting = {f for f in base if os.path.exists(os.path.join(target, f)) and sha(os.path.join(source, f)) == base[f]}
    get = lambda f: read(os.path.join(target if f in waiting else source, f))
    files = [main] if main != "SKILL.md" else sorted(set(md_files(source)) | waiting)
    for rel, text, done in put(p, get, files, main, a.file, a.discard_edits):
        if b"\r\n" in raw(os.path.join(source, rel)):
            text = text.replace("\n", "\r\n")
        if installed and rel not in waiting:
            base[rel] = sha(os.path.join(source, rel))
        write(os.path.join(target, rel), text)
        print("%s: %s" % (os.path.join(target, rel), done))
        if installed:
            print("to install: copy it over %s" % os.path.join(installed, rel))
    if installed:
        write(base_file, json.dumps(base, indent=2))
    if main != "SKILL.md" and len(p["body"].split()) > AGENT_WORDS:
        print("CAUTION: an agent reads its whole file in every run; %d words is a lot" % len(p["body"].split()))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("list").add_argument("topic", nargs="?")
    sub.add_parser("candidates").add_argument("--run-dir")
    s = sub.add_parser("save")
    s.add_argument("--file", required=True)
    s.add_argument("--approved", metavar="CODE")
    s = sub.add_parser("place")
    s.add_argument("topic")
    for o in ("--bench", "--component", "--run-dir", "--file"):
        s.add_argument(o)
    s.add_argument("--discard-edits", action="store_true")
    a = ap.parse_args()
    if not a.cmd:
        ap.print_help()
        return
    {"list": cmd_list, "candidates": cmd_candidates, "save": cmd_save, "place": cmd_place}[a.cmd](a)


if __name__ == "__main__":
    main()
