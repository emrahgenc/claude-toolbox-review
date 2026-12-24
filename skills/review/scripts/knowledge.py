#!/usr/bin/env python3
"""Knowledge sensor (charter D7) for Toolbox Review: do skill and agent texts cite the standards they rely on in
their current version?

A skill that teaches "injection (A03)" teaches the OWASP Top 10 of 2021: in the 2025 edition A03 is Software Supply
Chain Failures and injection is A05. Neither the user's corrections nor a token review can notice this; a registry of
current versions can. Checks, all local and read-only (no model, no network):
  * references - every standard named in a maintained skill (SKILL.md and every .md under its folder) or agent file,
                 against the registry: an older version than the current one (WARN), an OWASP Top 10 code used with
                 the category it had in an older edition (FAIL: the code now names another category), a bare code
                 whose meaning changed between editions (WARN), a version newer than the registry knows (WARN: the
                 registry is behind), a draft (INFO).
  * registry   - entries not checked for longer than budgets knowledge.registry_max_age_days (WARN); the scout
                 re-checks them from their source.
  * mentions   - standards named without a version, per component (INFO): the start of a knowledge inventory.
  * shared     - copies of shared knowledge packs (packs.py) that are behind their pack or were changed by hand (WARN),
                 packs behind the registry or not checked for too long (WARN), components that cite the standard of a
                 pack and have no copy of it (INFO).

Registry: defaults/standards.json overlaid key by key with ~/.claude/toolbox-review/standards.json.
Usage: knowledge.py [--run-dir DIR] [--today YYYY-MM-DD]
"""
import argparse
import datetime as dt
import json
import os
import re

import importlib.util as _ilu

_spec = _ilu.spec_from_file_location("tr_config", os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.py"))
CFG = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(CFG)

_spec = _ilu.spec_from_file_location("tr_packs", os.path.join(os.path.dirname(os.path.abspath(__file__)), "packs.py"))
PACKS = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(PACKS)

HOME = os.path.expanduser("~")
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".claude-plugin"}
MAX_BYTES = 1000000
CLAUSE_SPLIT = re.compile(r"[,;·|]")


def short(path):
    return path.replace(HOME, "~", 1) if path.startswith(HOME) else path


def vkey(v):
    return [int(x) for x in re.findall(r"\d+", str(v))]


def vcmp(a, b):
    x, y = vkey(a), vkey(b)
    n = max(len(x), len(y))
    x, y = x + [0] * (n - len(x)), y + [0] * (n - len(y))
    return (x > y) - (x < y)


def texts():
    """[(component, kind, path)]: each maintained skill's SKILL.md and the .md files under its folder (not nested
    skills or plugins), and each maintained agent file."""
    out = []
    for name, skill_md in sorted(CFG.personal_skills().items()):
        root = os.path.dirname(skill_md)
        files = [skill_md]
        for d, dirs, names in os.walk(root):
            dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.endswith("-workspace")
                             and not os.path.exists(os.path.join(d, x, "SKILL.md")))
            files += [os.path.join(d, n) for n in sorted(names) if n.endswith(".md") and os.path.join(d, n) != skill_md]
        out += [(name, "skill", f) for f in files]
    out += [(name, "agent", p) for name, p in sorted(CFG.personal_agents().items())]
    return out


def read_lines(path):
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return []
        with open(path, encoding="utf-8") as fh:
            return fh.read().split("\n")
    except (OSError, UnicodeDecodeError):
        return []


class Codes(object):
    """Edition-numbered codes of one standard (OWASP Top 10 A01-A10)."""

    def __init__(self, std):
        c = std["codes"]
        self.std = std
        self.pattern = re.compile(c["pattern"])
        self.context = re.compile(c["context"], re.I)
        self.context_lines = int(c.get("context_lines", 3))
        self.version = re.compile(std["version"], re.I) if std.get("version") else None
        self.cats = c["categories"]
        self.editions = sorted({e for cat in self.cats.values() for e in cat.get("codes", {})}, key=vkey)
        self.words = {k: re.compile(r"(?<!\w)(?:%s)" % "|".join(re.escape(w.lower()) for w in cat["words"]))
                      for k, cat in self.cats.items() if cat.get("words")}

    def title(self, code, edition):
        for cat in self.cats.values():
            if cat.get("codes", {}).get(edition) == code:
                return cat.get("title", code)
        return None

    def same_everywhere(self, code):
        return len({self.title(code, e) for e in self.editions}) == 1

    def categories_in(self, text):
        low = text.lower()
        return [k for k, words in self.words.items() if words.search(low)]

    def edition_in_context(self, lines, i):
        if not self.version:
            return None
        for line in reversed(lines[max(0, i - self.context_lines):i + 1]):
            m = self.version.search(line)
            if m:
                return m.group(1)
        return None


def clause(line, start):
    """The part of a line around a position, between list separators: 'injection (A03)' in 'a (A01), injection (A03)'."""
    left = max([m.end() for m in CLAUSE_SPLIT.finditer(line, 0, start)] or [0])
    right = CLAUSE_SPLIT.search(line, start)
    return line[left:right.start() if right else len(line)]


def check_codes(sid, std, codes, lines, i, hit):
    line = lines[i]
    window = lines[max(0, i - codes.context_lines):i + 1]
    if not any(codes.context.search(l) for l in window):
        return
    current, name = std["current"], std["name"]
    for m in codes.pattern.finditer(line):
        code, explicit = "A" + m.group(1), m.group(2)
        found = "%s:%s" % (code, explicit) if explicit else code
        text = clause(line, m.start()).replace(m.group(0), " ")
        cats = codes.categories_in(text)
        if explicit:
            if vcmp(explicit, current) < 0:
                hit("WARN", sid, found, "cites %s %s:%s (%s); the current edition is %s%s" % (
                    name, code, explicit, codes.title(code, explicit) or "?", current,
                    (", where %s is %s" % (code, codes.title(code, current))) if codes.title(code, current) else ""))
            continue
        edition = codes.edition_in_context(lines, i)
        if edition:   # an edition named nearby: the version check reports an old edition; here only the pairing
            if cats and not any(codes.cats[k].get("codes", {}).get(edition) == code for k in cats):
                hit("WARN", sid, found, "%s does not match '%s' in %s %s" % (
                    code, text.strip()[:60], name, edition))
            continue
        if cats:
            if any(codes.cats[k].get("codes", {}).get(current) == code for k in cats):
                continue
            for k in cats:
                old = [e for e in codes.editions if vcmp(e, current) < 0 and codes.cats[k].get("codes", {}).get(e) == code]
                if old:
                    title = codes.cats[k].get("title", k)
                    now = codes.cats[k].get("codes", {}).get(current)
                    hit("FAIL", sid, found, "%s is %s in %s %s, but %s in %s; %s:%s means %s. Write '%s:%s %s'" % (
                        title, code, name, old[-1], now or "no category of its own", current, code, current,
                        codes.title(code, current) or "nothing", name, current, "%s %s" % (now, title) if now else title))
                    break
            else:
                hit("WARN", sid, found, "%s does not match '%s' in any %s edition" % (code, text.strip()[:60], name))
        elif not codes.same_everywhere(code):
            others = ", ".join("%s in %s" % (codes.title(code, e), e) for e in codes.editions
                               if e != current and codes.title(code, e))
            hit("WARN", sid, found, "%s without an edition: %s in %s %s (%s). Name the edition and the category" % (
                code, codes.title(code, current) or "nothing", name, current, others or "no other edition"))


def scan(reg, max_age, today):
    checks, comps = [], {}
    compiled = {}
    for sid, s in reg.items():
        try:
            compiled[sid] = (re.compile(s["mention"], re.I), re.compile(s["version"], re.I) if s.get("version") else None,
                             Codes(s) if s.get("codes") else None)
        except (KeyError, re.error) as e:
            checks.append({"area": "registry", "name": sid, "status": "WARN", "reason": "entry unusable: %s" % e})
    seen = set()
    unversioned = {}
    shared = {}
    for c in PACKS.copies():
        shared.setdefault(os.path.realpath(c["file"]), []).append(c)
    for comp, kind, path in texts():
        real = os.path.realpath(path)
        if real in seen:
            continue
        seen.add(real)
        lines = read_lines(path)
        info = comps.setdefault(comp, {"kind": kind, "files": 0, "stale": 0, "standards": {}})
        info["files"] += 1
        for i, line in enumerate(lines):
            for sid, (mention, version, codes) in compiled.items():
                s = reg[sid]

                def hit(status, std_id, found, reason, _comp=comp, _path=path, _i=i, _s=s, _real=real, _mention=mention):
                    copy = next((c for c in shared.get(_real, []) if c["first_line"] <= _i + 1 <= c["last_line"]), {})
                    if copy and _mention.search(copy["about"]) and vcmp(copy["edition"], _s["current"]) == 0:
                        return   # a copy of the current edition may say what the old one was
                    pack = copy.get("topic")
                    checks.append({"area": "references", "name": _comp, "status": status, "reason": reason + (
                                       " - in its copy of the shared pack '%s': correct the pack" % pack if pack else ""),
                                   "component": _comp, "file": short(_path), "line": _i + 1, "standard": std_id,
                                   "found": found, "current": _s["current"], "pack": pack})
                    if status in ("FAIL", "WARN"):
                        comps[_comp]["stale"] += 1

                if codes:
                    check_codes(sid, s, codes, lines, i, hit)
                if not mention.search(line):
                    continue
                found = [m.group(1) for m in version.finditer(line)] if version else []
                versions = info["standards"].setdefault(sid, [])
                if not found:
                    if "unversioned" not in versions:
                        versions.append("unversioned")
                    unversioned.setdefault((comp, sid), []).append("%s:%d" % (short(path), i + 1))
                    continue
                for v in found:
                    if v not in versions:
                        versions.append(v)
                    c = vcmp(v, s["current"])
                    if c < 0:
                        hit("WARN", sid, v, "cites %s %s; the current version is %s (checked %s, %s)" % (
                            s["name"], v, s["current"], s.get("verified", "?"), s.get("source", "no source")))
                    elif c > 0 and any(vcmp(v, d) == 0 for d in s.get("drafts", [])):
                        hit("INFO", sid, v, "cites %s %s, a draft; the current standard is %s" % (
                            s["name"], v, s["current"]))
                    elif c > 0:
                        hit("WARN", sid, v, "cites %s %s, newer than the registry's %s: update the standards "
                            "registry" % (s["name"], v, s["current"]))
    for (comp, sid), where in sorted(unversioned.items()):
        checks.append({"area": "mentions", "name": comp, "status": "INFO", "component": comp, "standard": sid,
                       "reason": "names %s without a version on %d line(s), first %s" % (
                           reg[sid]["name"], len(where), where[0])})
    due = []
    for sid, s in sorted(reg.items()):
        try:
            age = (today - dt.date.fromisoformat(s.get("verified", ""))).days
        except ValueError:
            age = None
        if age is None or age > max_age:
            due.append({"id": sid, "name": s.get("name", sid), "current": s.get("current"),
                        "verified": s.get("verified"), "source": s.get("source")})
            checks.append({"area": "registry", "name": sid, "status": "WARN", "standard": sid,
                           "reason": "%s: current %s, %s; re-check from %s" % (
                               s.get("name", sid), s.get("current"),
                               "never checked" if age is None else "checked %d days ago (limit %d)" % (age, max_age),
                               s.get("source", "its source"))})
    if not due:
        checks.append({"area": "registry", "name": "standards registry", "status": "OK",
                       "reason": "%d standards, all checked within %d days" % (len(reg), max_age)})
    stale = sum(v["stale"] for v in comps.values())
    if not stale:
        checks.append({"area": "references", "name": "skill and agent texts", "status": "OK",
                       "reason": "every versioned standard reference is current"})
    return checks, comps, due


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run-dir")
    ap.add_argument("--today", help="YYYY-MM-DD (tests); default: today")
    a = ap.parse_args()
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    reg = CFG.standards()
    max_age = int(CFG.budgets().get("knowledge", {}).get("registry_max_age_days", 180))
    checks, comps, due = scan(reg, max_age, today)
    more, packs_due, shared = PACKS.survey(reg, comps, max_age, today)
    checks += [dict(r, file=short(r["file"])) if r.get("file") else r for r in more]
    due += packs_due
    order = {"FAIL": 0, "WARN": 1, "INFO": 2, "OK": 3}
    checks.sort(key=lambda r: (order[r["status"]], r["area"], r["name"], r.get("file", ""), r.get("line", 0)))
    counts = {k: len([r for r in checks if r["status"] == k]) for k in order}
    stale = sum(v["stale"] for v in comps.values())
    print("knowledge: %d FAIL, %d WARN, %d INFO, %d OK · %d outdated reference(s) in %d file(s) · registry %d "
          "standard(s), %d due for a re-check" % (counts["FAIL"], counts["WARN"], counts["INFO"], counts["OK"], stale,
                                                  sum(v["files"] for v in comps.values()), len(reg), len(due)))
    if shared["packs"] or shared["candidates"]:
        print("shared knowledge: %d pack(s), %d cop%s, %d outdated, %d edited · %d topic(s) cited by several components "
              "without a pack" % (shared["packs"], len(shared["copies"]), "y" if len(shared["copies"]) == 1 else "ies",
                                  shared["outdated"], shared["edited"], len(shared["candidates"])))
    for r in checks:
        if r["status"] in ("FAIL", "WARN"):
            where = "%s:%s" % (r["file"], r["line"]) if r.get("file") else r["name"]
            print("  %-4s %-10s %s\n       %s" % (r["status"], r["area"], where, r["reason"]))
    if a.run_dir:
        out = {"counts": counts, "stale_references": stale, "registry": {"standards": len(reg), "max_age_days": max_age,
                                                                          "due": due},
               "components": comps, "shared": shared, "checks": checks}
        path = os.path.join(a.run_dir, "knowledge.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=2)
        print("written: %s" % path)


if __name__ == "__main__":
    main()
