#!/usr/bin/env python3
"""Mastery profiles (charter D15) for Toolbox Review: what a component's job is, what a good result looks like, which
outside knowledge it rests on, and how often that knowledge is looked up again.

The person who installed the plugin picks the components; nothing is preselected. Profiles live in the data folder
(mastery/<component>.json) and hold: component, job, good [{criterion, check}], domain_terms, knowledge [{name,
version, source, tier, checked}], local_rules, cadence_days, status (draft | confirmed), last_scan.

Two rules are enforced here rather than left to instructions:
  * what leaves the machine - `brief` prints the only text the web-searching agent gets: general domain terms and
    public knowledge entries. A term or entry that carries a name from this machine (user, e-mail, forge host, team
    repository, project folder, component), a path, a link or a ticket id is refused or held back.
  * what may change a skill - `gate` ranks findings by their sources: none -> dropped; only community posts -> watch;
    "required" only with a standard behind it; anything else needs research or two independent places.

  mastery.py candidates [--run-dir DIR]          maintained components with usage, cited standards, profile state
  mastery.py save --file profile.json            check and store a profile as a draft
  mastery.py confirm COMPONENT                   the user said yes to the stored profile
  mastery.py list | show COMPONENT | due         all profiles | one | confirmed ones whose look-up is due
  mastery.py brief COMPONENT                     the JSON brief for the domain-scout agent
  mastery.py gate COMPONENT --file F --run-dir D rank the scout's findings, write findings/<component>.json
  mastery.py scanned COMPONENT                   note that the look-up was done today
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys
from urllib.parse import urlparse

import importlib.util as _ilu

_spec = _ilu.spec_from_file_location("tr_config", os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.py"))
CFG = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(CFG)

DATA = CFG.data_dir()
FOLDER = os.path.join(DATA, "mastery")
TIERS = ("standard", "research", "practitioner", "preprint", "community")   # strongest first
CLASSES = ("required", "opportunity", "retire", "watch")
TICKET = re.compile(r"\b([A-Z][A-Z0-9]+)-\d+\b")
PUBLIC_PREFIXES = {"ISO", "IEC", "IEEE", "NIST", "RFC", "CVE", "CWE", "WCAG", "ASVS", "UTF", "SHA", "GPT"}
# Folder, host and mail-provider words that say nothing about a person or a company.
GENERIC = {"api", "app", "apps", "backend", "code", "demo", "docs", "example", "frontend", "git", "github", "gitlab",
           "gmail", "home", "hotmail", "icloud", "main", "outlook", "project", "projects", "repo", "review", "root",
           "security", "server", "service", "test", "tests", "tools", "user", "users", "web", "website", "work"}
PRIVATE_HOST = re.compile(r"(^[^.]+$|\.(local|internal|intranet|corp|lan|home)$|^\d+\.\d+\.\d+\.\d+$)")


def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def write(path, value):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = "%s.tmp.%d" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(value, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def settings():
    return CFG.config().get("mastery", {})


def components():
    """{name: kind} of everything the user maintains. A name used by both a skill and an agent counts as the skill."""
    out = {n: "agent" for n in CFG.personal_agents()}
    out.update({n: "skill" for n in CFG.personal_skills()})
    return out


def profile_path(component):
    return os.path.join(FOLDER, CFG.safe_name(component) + ".json")


def profile(component):
    p = load(profile_path(component))
    if not p:
        sys.exit("no profile for %s" % component)
    return p


def profiles():
    return [p for p in (load(f) for f in sorted(glob.glob(os.path.join(FOLDER, "*.json")))) if p]


def today():
    return dt.date.today()


def age_days(iso):
    try:
        return (today() - dt.date.fromisoformat((iso or "")[:10])).days
    except ValueError:
        return None


def is_due(p):
    age = age_days(p.get("last_scan"))
    return p.get("status") == "confirmed" and (age is None or age >= p.get("cadence_days", 90))


# --- what may leave the machine -------------------------------------------------------------------------------------

def git_config(key):
    try:
        return subprocess.run(["git", "config", "--global", key], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def local_names():
    """(loose, exact): names from this machine. Loose ones also match with spaces for hyphens ("acme billing");
    component names match only as written, because a skill called code-review must not forbid the words "code review"."""
    cfg = CFG.config()
    mail = git_config("user.email")
    loose = {os.path.basename(os.path.expanduser("~")), git_config("user.name"), mail.split("@")[0]}
    loose |= set(mail.split("@")[-1].split(".")[:-1]) if "@" in mail else set()
    loose |= set((cfg.get("forge", {}).get("host") or "").split(".")[:-1])
    folders = [str(r.get("path", "")) if isinstance(r, dict) else str(r) for r in cfg.get("team_repos", [])]
    folders += list((load(os.path.join(os.path.expanduser("~"), ".claude.json"), {}) or {}).get("projects", {}))
    loose |= {os.path.basename(f.rstrip("/")) for f in folders}
    allowed = {a.lower() for a in settings().get("allowed_terms", [])}
    keep = lambda n: len(n) >= 4 and n.lower() not in GENERIC and n.lower() not in allowed
    exact = {n.split(":")[-1] for n in components()}
    return sorted(filter(keep, loose)), sorted(n for n in exact if "-" in n and keep(n))


def leak(text, names=None):
    """Why this text must not go into a web search, or None."""
    if re.search(r"\S+@\S+\.\w+", text):
        return "an e-mail address"
    if re.search(r"https?://|www\.", text):
        return "a link"
    if re.search(r"(^|\s)[~/][\w.]|\\\\|/\w+/", text):
        return "a path"
    if any(m.group(1) not in PUBLIC_PREFIXES for m in TICKET.finditer(text)):
        return "a ticket id"
    loose, exact = names or local_names()
    for n in loose:
        if re.search(r"(?<!\w)" + r"[\s_.-]+".join(re.escape(x) for x in re.split(r"[\s_.-]+", n) if x) + r"(?!\w)",
                     text, re.I):
            return "a name from this machine (%s)" % n
    for n in exact:
        if re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", text, re.I):
            return "the name of one of your components (%s)" % n
    return None


def host(url):
    return (urlparse(url or "").hostname or "").lower()


def public_source(url, names):
    h = host(url)
    if urlparse(url or "").scheme not in ("http", "https") or not h or PRIVATE_HOST.search(h):
        return False
    if h == (CFG.config().get("forge", {}).get("host") or "").lower():
        return False
    return not leak(re.sub(r"[/.?=&#:]+", " ", url.split("://", 1)[1]), names)


# --- commands -------------------------------------------------------------------------------------------------------

def problems(p):
    out = []
    if p.get("component") not in components():
        out.append("component: %s is not one of the maintained skills or agents (see `candidates`)" % p.get("component"))
    if not str(p.get("job") or "").strip():
        out.append("job: one sentence is needed")
    good = p.get("good") or []
    if not 2 <= len(good) <= 6 or not all(isinstance(g, dict) and g.get("criterion") and g.get("check") for g in good):
        out.append("good: 2 to 6 entries, each with a criterion and a check")
    terms = p.get("domain_terms") or []
    if not 1 <= len(terms) <= 6:
        out.append("domain_terms: 1 to 6 general terms")
    names = local_names()
    for t in terms:
        why = leak(str(t), names)
        if why:
            out.append("domain_terms: '%s' carries %s; it would go into a web search. Use the general term (or, if it is "
                       "one, add it to config mastery.allowed_terms)" % (t, why))
    for k in p.get("knowledge") or []:
        if not k.get("name"):
            out.append("knowledge: every entry needs a name")
        if k.get("tier") and k["tier"] not in TIERS:
            out.append("knowledge: tier of '%s' must be one of %s" % (k.get("name"), ", ".join(TIERS)))
    if not isinstance(p.get("cadence_days", 90), int) or p.get("cadence_days", 90) < 7:
        out.append("cadence_days: a whole number, 7 or more")
    return out


def cmd_candidates(a):
    run_dir = a.run_dir or (sorted(glob.glob(os.path.join(DATA, "runs", "*"))) or [""])[-1]
    summary = load(os.path.join(run_dir, "summary.json"), {}) or {}
    cited = (load(os.path.join(run_dir, "knowledge.json"), {}) or {}).get("components", {})
    agents = (summary.get("usage") or {}).get("agents", {})
    state = {p["component"]: p for p in profiles()}
    rows = []
    for name, kind in components().items():
        runs = (summary.get("skills", {}).get(name) or {}).get("episodes", 0) if kind == "skill" \
            else (agents.get(name) or {}).get("calls", 0)
        p = state.get(name)
        rows.append((-runs, name, kind, sorted((cited.get(name) or {}).get("standards", {})),
                     "-" if not p else p["status"] + (", look-up due" if is_due(p) else "")))
    for runs, name, kind, standards, st in sorted(rows):
        print("%-40s %-6s runs %-4d profile %-22s cites %s" % (name, kind, -runs, st, ", ".join(standards) or "-"))
    if not rows:
        print("(no maintained skills or agents found)")


def cmd_save(a):
    p = load(a.file)
    if not isinstance(p, dict):
        sys.exit("cannot read a profile from %s" % a.file)
    bad = problems(p)
    if bad:
        sys.exit("not saved:\n  " + "\n  ".join(bad))
    old = load(profile_path(p["component"]), {}) or {}
    p.update(kind=components()[p["component"]], status="draft", last_scan=old.get("last_scan"),
             created=old.get("created") or today().isoformat())
    p.setdefault("cadence_days", settings().get("cadence_days", 90))
    p.pop("confirmed_at", None)
    write(profile_path(p["component"]), p)
    print("saved as a draft: %s" % profile_path(p["component"]))


def cmd_confirm(a):
    p = profile(a.component)
    bad = problems(p)
    if bad:
        sys.exit("not confirmed:\n  " + "\n  ".join(bad))
    p.update(status="confirmed", confirmed_at=today().isoformat())
    write(profile_path(a.component), p)
    print("%s confirmed" % a.component)


def cmd_list(a):
    rows = [p for p in profiles() if not a.due or is_due(p)]
    for p in rows:
        print("%-40s %-10s last look-up %-11s every %d days%s" % (
            p["component"], p["status"], p.get("last_scan") or "never", p.get("cadence_days", 90),
            "  DUE" if is_due(p) else ""))
    if not rows:
        print("(none)")


def cmd_brief(a):
    p = profile(a.component)
    if p.get("status") != "confirmed":
        sys.exit("%s is a draft: the user confirms a profile before anything is looked up" % a.component)
    names = local_names()
    for t in p["domain_terms"]:
        why = leak(t, names)
        if why:
            sys.exit("'%s' carries %s; change the profile first" % (t, why))
    known, held = [], 0
    for k in p.get("knowledge") or []:
        if public_source(k.get("source"), names) and not leak(k["name"], names):
            known.append({f: k.get(f) for f in ("name", "version", "source", "tier", "checked")})
        else:
            held += 1
    print(json.dumps({"domain_terms": p["domain_terms"], "since": p.get("last_scan"), "known": known},
                     ensure_ascii=False, indent=2))
    if held:
        print("%d knowledge entr%s without a public source stay%s on this machine" % (
            held, "y" if held == 1 else "ies", "s" if held == 1 else ""), file=sys.stderr)


def host_in(h, hosts):
    return any(h == x or h.endswith("." + x) for x in hosts)


def rank(f, cfg):
    """(finding with its final class, None) or (finding, reason it is dropped)."""
    sources, places = [], set()
    for s in f.get("sources") or []:
        h = host(s.get("url"))
        if urlparse(s.get("url") or "").scheme not in ("http", "https") or not h:
            continue
        tier = s.get("tier") if s.get("tier") in TIERS else "community"
        if host_in(h, cfg.get("community_hosts", [])):
            tier = "community"
        elif host_in(h, cfg.get("preprint_hosts", [])) and TIERS.index(tier) < TIERS.index("preprint"):
            tier = "preprint"
        sources.append(dict(s, tier=tier))
        if tier != "community":
            places.add(h[4:] if h.startswith("www.") else h)
    if not sources:
        return f, "no source"
    best = min((s["tier"] for s in sources), key=TIERS.index)
    claimed = f.get("class") if f.get("class") in CLASSES else "watch"
    final, note = claimed, ""
    if final == "required" and best != "standard":
        final, note = "opportunity", "no standard behind it"
    if final in ("opportunity", "retire") and best not in ("standard", "research") and len(places) < 2:
        final, note = "watch", "only community posts" if best == "community" else "a single %s source" % best
    out = dict(f, sources=sources, best_tier=best)
    out["class"] = final
    if final != claimed:
        out.update(claimed_class=claimed, gate_note=note)
    return out, None


def cmd_gate(a):
    profile(a.component)
    findings = load(a.file)
    if not isinstance(findings, list):
        sys.exit("expected a JSON list of findings in %s" % a.file)
    kept, dropped = [], []
    for f in findings:
        out, why = rank(f, settings())
        (dropped if why else kept).append(dict(out, dropped=why) if why else out)
    kept.sort(key=lambda f: (CLASSES.index(f["class"]), TIERS.index(f["best_tier"])))
    path = os.path.join(a.run_dir, "findings", CFG.safe_name(a.component) + ".json")
    write(path, {"component": a.component, "findings": kept, "dropped": dropped})
    for f in kept:
        print("%-11s %-12s %s%s" % (f["class"], f["best_tier"], f.get("title", ""),
                                   " (was %s: %s)" % (f["claimed_class"], f["gate_note"]) if f.get("gate_note") else ""))
    print("%d kept, %d dropped for want of a source\nwritten: %s" % (len(kept), len(dropped), path))


def cmd_scanned(a):
    p = profile(a.component)
    p["last_scan"] = today().isoformat()
    write(profile_path(a.component), p)
    print("%s looked up %s, next in %d days" % (a.component, p["last_scan"], p.get("cadence_days", 90)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("candidates").add_argument("--run-dir")
    sub.add_parser("save").add_argument("--file", required=True)
    for name in ("confirm", "show", "brief", "scanned"):
        sub.add_parser(name).add_argument("component")
    sub.add_parser("list").set_defaults(due=False)
    sub.add_parser("due").set_defaults(due=True)
    g = sub.add_parser("gate")
    g.add_argument("component")
    g.add_argument("--file", required=True)
    g.add_argument("--run-dir", required=True)
    a = ap.parse_args()
    if not a.cmd:
        ap.print_help()
        return
    {"candidates": cmd_candidates, "save": cmd_save, "confirm": cmd_confirm, "list": cmd_list, "due": cmd_list,
     "show": lambda a: print(json.dumps(profile(a.component), ensure_ascii=False, indent=2)),
     "brief": cmd_brief, "gate": cmd_gate, "scanned": cmd_scanned}[a.cmd](a)


if __name__ == "__main__":
    main()
