#!/usr/bin/env python3
"""Mastery profiles (charter D15) for Toolbox Review: what a component's job is, what a good result looks like, which
outside knowledge it rests on, and how often that knowledge is looked up again.

The person who installed the plugin picks the components; nothing is preselected. Profiles live in the data folder
(mastery/<component>.json) and hold: component, job, good [{criterion, check}], domain_terms, knowledge [{name,
version, source, tier, checked}], local_rules, cadence_days, status (draft | confirmed), last_scan.

Two rules are enforced here rather than left to instructions:
  * what leaves the machine - `brief` prints the only text the web-searching agent gets: general domain terms and
    public knowledge entries. A term or entry that carries a name from this machine (user, e-mail, forge host, team
    repository, project folder and its owner, component), a path, a link or a ticket id is refused or held back.
  * what may change a skill - `gate` ranks findings by their sources: none -> dropped; only community posts -> watch;
    "required" only from the site of an owner that the registry, the profile or config mastery.standard_hosts names;
    anything else needs research or two independent places. Only the known fields pass, shortened, on one line.

When is it good enough? Nobody declares that; `level` works it out from the profile, the exams and the past rounds:
  draft -> described (profile confirmed) -> examined (exam set) -> improving (a change was tested) -> upkeep
Upkeep means: mastery.stop_after rounds in a row brought no gain by the same yardstick (job, criteria, exams). Then only
outdated or refuted knowledge is looked for, half as often. New criteria or exams change the yardstick and end it.

  mastery.py candidates [--run-dir DIR]          every maintained component, numbered, with purpose, usage, cited
                                                 standards and profile state; then what is not in the list and why
  mastery.py pick COMPONENT… [--drop]            note the user's choice; what does not fit into this run waits its turn
  mastery.py save --file profile.json            check and store a profile as a draft
  mastery.py confirm COMPONENT                   the user said yes to the stored profile
  mastery.py list | show COMPONENT | due         all profiles | one | confirmed ones whose look-up is due
  mastery.py brief COMPONENT                     the JSON brief for the domain-scout agent
  mastery.py gate COMPONENT --file F --run-dir D rank the scout's findings, write findings/<component>.json
  mastery.py scanned COMPONENT                   note that the look-up was done today
  mastery.py round COMPONENT --run-dir D         close the round: gain, no-gain, nothing, updated or open, worked out from
                                                 the run's benches, findings and ledger entries
  mastery.py level [COMPONENT]                   how far each component is and what comes next
  mastery.py reopen COMPONENT                    the user wants to go on although it is in upkeep
"""
import argparse
import datetime as dt
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
from urllib.parse import unquote, urlparse

import importlib.util as _ilu

_spec = _ilu.spec_from_file_location("tr_config", os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.py"))
CFG = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(CFG)

DATA = CFG.data_dir()
FOLDER = os.path.join(DATA, "mastery")
PICKS = os.path.join(DATA, "mastery-picks.json")
TIERS = ("standard", "research", "practitioner", "preprint", "community")   # strongest first
CLASSES = ("required", "opportunity", "retire", "watch")
TICKET = re.compile(r"\b([A-Z][A-Z0-9]+)-\d+\b")
MAIL = re.compile(r"\S+@\S+\.\w+")
PATH = re.compile(r"(?:^|[\s(\"'`=])(?:~\w*/|/[\w.])|\\\\|\b[A-Za-z]:[\\/]|/\w[\w.-]*/|\S/\S*\.[A-Za-z]{1,5}\b")
# Codes of public standards and everyday terms that look like ticket ids, from more fields than software.
PUBLIC_PREFIXES = {"ISO", "IEC", "IEEE", "NIST", "RFC", "CVE", "CWE", "CAPEC", "WCAG", "ASVS", "OWASP", "CVSS", "SOC", "PCI",
                   "FIPS", "UTF", "SHA", "AES", "RSA", "TLS", "HTTP", "BCP", "PEP", "ECMA", "ANSI", "ITU", "ASTM", "DIN", "EN",
                   "GPT", "ICD", "DSM", "COVID", "HL7", "IFRS", "IAS", "EIP", "JSR", "MPEG", "CC", "GPL", "KPI", "B2B"}
CODE_HOSTS = {"github.com", "gitlab.com", "bitbucket.org", "codeberg.org", "githubusercontent.com"}
PAGE_HOSTS = {"github.io", "gitlab.io", "readthedocs.io", "wordpress.com", "blogspot.com", "netlify.app", "vercel.app",
              "pages.dev", "web.app", "herokuapp.com", "notion.site", "substack.com"}
# Folder, host and mail-provider words that say nothing about a person or a company.
GENERIC = {"agent", "agents", "analysis", "api", "app", "application", "applications", "apps", "archive", "backend", "build",
           "client", "clients", "code", "coding", "common", "company", "config", "core", "customer", "customers", "data",
           "demo", "design", "desktop", "developer", "development", "docs", "documentation", "documents", "downloads",
           "engineering", "example", "examples", "experiments", "folder", "folders", "frontend", "git", "github", "gitlab", "gmail", "golang",
           "home", "hotmail", "icloud", "infra", "java", "javascript", "kotlin", "learning", "library", "libs", "main",
           "management", "marketing", "misc", "mobile", "node", "notes", "open-source", "opensource", "outlook", "personal",
           "platform", "playground", "plugin", "plugins", "private", "product", "project", "projects", "python", "repo",
           "repos", "repositories", "repository", "research", "review", "root", "ruby", "rust", "sandbox", "scripts",
           "security", "server", "service", "services", "shared", "site", "sites", "skill", "skills", "source", "sources",
           "swift", "system", "team", "temp", "template", "test", "testing", "tests", "tmp", "tool", "tools", "typescript",
           "user", "users", "volumes", "web", "website", "work", "workspace", "workspaces", "worktrees", "writing"}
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


def picks():
    """What the user chose and no round has closed yet, in their order."""
    here = components()
    return [n for n in load(PICKS, []) or [] if n in here]


def per_round():
    return max(1, settings().get("max_per_round", 2))


def profiles():
    return [p for p in (load(f) for f in sorted(glob.glob(os.path.join(FOLDER, "*.json")))) if p]


def today():
    return dt.date.today()


def age_days(iso):
    try:
        return (today() - dt.date.fromisoformat((iso or "")[:10])).days
    except ValueError:
        return None


# --- how far is it --------------------------------------------------------------------------------------------------

def bench_exams(component):
    return [x for x in (load(os.path.join(DATA, "exams.json"), {}) or {}).get("exams", [])
            if x.get("skill") == component and x.get("mode") == "bench"]


def yardstick(p, ids):
    """Changes when the job, the criteria or the exams change: results before and after are not comparable then."""
    text = json.dumps([p.get("job"), p.get("good"), sorted(ids)], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def streak(p, exams):
    """Rounds in a row without a gain, measured by today's yardstick."""
    now, n = yardstick(p, [x["id"] for x in exams]), 0
    for r in reversed(p.get("rounds") or []):
        if r["outcome"] in ("gain", "reopened") or r["yardstick"] != now:
            break
        n += r["outcome"] in ("no-gain", "nothing")   # `updated` and `open` say nothing about whether more is possible
    return n


def score(exams):
    """Mean score of the installed version over the exams it has taken, or None."""
    got = [x["runs"][-1]["score"] for x in exams if x.get("runs") and x["runs"][-1].get("score") is not None]
    return sum(got) / float(len(got)) if got else None


def level(p):
    """(level, what comes next)"""
    if p.get("status") != "confirmed":
        return "draft", "show the profile to the user"
    exams, rounds = bench_exams(p["component"]), p.get("rounds") or []
    n, stop = streak(p, exams), settings().get("stop_after", 2)
    if n >= stop:
        first = next((r["exams"] for r in rounds if r.get("exams")), [])
        renewed = any(x["id"] not in first for x in exams)
        if exams and (score(exams) or 0) >= settings().get("ceiling", 0.95) and not renewed:
            return "improving", "it passes nearly every exam, so they cannot show a gain any more: have harder ones added"
        return "upkeep", "only outdated or refuted knowledge, every %d days" % cadence(p, "upkeep")
    if len(exams) < CFG.config().get("exams", {}).get("min_cases", 4):
        return "described", "have an exam set written"
    if not any(r.get("models") for r in rounds):
        return "examined", "look up, then test a first change"
    return "improving", "%d of %d rounds without a gain" % (n, stop)


def cadence(p, name=None):
    days = p.get("cadence_days", 90)
    return min(365, days * settings().get("upkeep_factor", 2)) if (name or level(p)[0]) == "upkeep" else days


def plain_model(name):
    return re.sub(r"\[.*\]$|-\d{8}$", "", name or "")


def current_model(component):
    """The model that did most of the component's latest run, as far as the last collections show it."""
    for run_dir in sorted(glob.glob(os.path.join(DATA, "runs", "*")), reverse=True)[:10]:
        eps = load(os.path.join(run_dir, "episodes", CFG.safe_name(component) + ".json")) or []
        models = max(eps, key=lambda e: e.get("start") or "").get("models") if eps else None
        if not models:
            summary = load(os.path.join(run_dir, "summary.json"), {}) or {}
            models = ((summary.get("usage") or {}).get("agents", {}).get(component) or {}).get("models")
        models = {m: n for m, n in (models or {}).items() if m.startswith("claude-")}
        if models:
            return plain_model(max(sorted(models), key=lambda m: models[m]))
    return None


def due(p):
    """Why this profile needs attention, as a list; empty when it does not."""
    if p.get("status") != "confirmed":
        return []
    age, out = age_days(p.get("last_scan")), []
    if age is None or age >= cadence(p):
        out.append("look-up")
    measured = {plain_model(m) for r in p.get("rounds") or [] for m in r.get("models") or []}
    model = current_model(p["component"])
    if measured and model and model not in measured:
        out.append("new model %s (measured on %s)" % (model, ", ".join(sorted(measured))))
    return out


# --- what may leave the machine -------------------------------------------------------------------------------------

def git_config(key):
    try:
        return subprocess.run(["git", "config", "--global", key], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def mail_names(mail):
    return {mail.split("@")[0]} | set(mail.split("@")[-1].split(".")[:-1]) if "@" in mail else set()


def repository_names(folder):
    """Owners, company host and mail domain from a repository's own git settings."""
    try:
        with open(os.path.join(folder, ".git", "config"), encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError:
        return set()
    out = set()
    for url in re.findall(r"^\s*url\s*=\s*(\S+)", text, re.M):
        m = re.match(r"(?:\w+://)?(?:[^@/]+@)?([\w.-]+)(?::\d+)?[:/](.+?)/?$", url)
        if m:
            out |= set(m.group(2).split("/")[:-1])
            out |= set() if m.group(1).lower() in CODE_HOSTS else set(m.group(1).split(".")[:-1])
    for mail in re.findall(r"^\s*email\s*=\s*(\S+@\S+)", text, re.M):
        out |= mail_names(mail)
    return out


def names_here():
    """(loose, exact, soft): names from this machine. Loose ones also match with other or no separators ("acme billing",
    "acmebilling"); component and plugin names match only as written, because a skill called code-review must not forbid
    the words "code review". Soft ones are too ordinary to refuse (one-word names, parts of names): they are pointed out."""
    cfg, home = CFG.config(), os.path.expanduser("~")
    projects = list((load(os.path.join(home, ".claude.json"), {}) or {}).get("projects", {}))
    folders = projects + [str(r.get("path", "")) if isinstance(r, dict) else str(r) for r in cfg.get("team_repos", [])]
    person = git_config("user.name")
    loose = {os.path.basename(home), person} | mail_names(git_config("user.email"))
    loose |= set((cfg.get("forge", {}).get("host") or "").split(".")[:-1])
    for f in folders:
        f = os.path.expanduser(f)
        parts = (os.path.relpath(f, home) if (f + "/").startswith(home + "/") else f).split("/")
        loose |= {p for p in parts if not p.startswith(".")} | repository_names(f)
    plugins = {n.split(":")[0] for n in components() if ":" in n}
    for key in (load(os.path.join(CFG.CLAUDE, "plugins", "installed_plugins.json"), {}) or {}).get("plugins", {}):
        plugins |= set(key.split("@"))
    exact = {n.split(":")[-1] for n in components()} | plugins
    allowed = {a.lower() for a in settings().get("allowed_terms", [])}
    fits = lambda n, size: len(n) >= size and n.lower() not in GENERIC and n.lower() not in allowed
    soft = set(person.split()) | {n for n in exact if "-" not in n} | {n for n in loose if len(n) == 3}
    soft |= {part for n in loose for part in re.split(r"[\s_.-]+", n) if part != n and len(part) >= 4}
    loose = {n for n in loose if fits(n, 4)}
    return sorted(loose), sorted(n for n in exact if "-" in n and fits(n, 4)), \
        sorted(n for n in soft if fits(n, 3) and not n.isdigit() and n not in loose)


def local_names():
    return names_here()[:2]


def plain_text(text):
    """The text without what the user allowed and without the names of public standards ("ISO/IEC 25010", "TCP/IP/UDP"),
    which look like paths and ticket ids."""
    for t in sorted(settings().get("allowed_terms", []), key=len, reverse=True):
        text = re.sub(r"(?<!\w)%s(?!\w)" % re.escape(t), " ", text, flags=re.I)
    return re.sub(r"(?<![\w/])[A-Z][A-Z0-9+]{0,5}(?:/[A-Z][A-Z0-9+]{0,5})+(?![\w/])", " ", text)


def leak(text, names=None):
    """Why this text must not go into a web search, or None."""
    plain = plain_text(text)
    if MAIL.search(plain):
        return "an e-mail address"
    if re.search(r"https?://|www\.", plain):
        return "a link"
    if PATH.search(plain):
        return "a path"
    if any(m.group(1) not in PUBLIC_PREFIXES for m in TICKET.finditer(plain)):
        return "a ticket id"
    return own_name(text, names)


def own_name(text, names=None):
    """Which name from this machine the text carries, or None."""
    loose, exact = names or local_names()
    for n in loose:
        if re.search(r"(?<!\w)" + r"[\s_.-]*".join(re.escape(x) for x in re.split(r"[\s_.-]+", n) if x) + r"(?!\w)",
                     text, re.I):
            return "a name from this machine (%s)" % n
    for n in exact:
        if re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", text, re.I):
            return "the name of one of your components (%s)" % n
    return None


def host(url):
    return (urlparse(url or "").hostname or "").lower().rstrip(".")


def host_in(h, hosts):
    return any(h == x or h.endswith("." + x) for x in hosts)


def owner(url):
    """Who stands behind an address: the registered domain, on shared hosts the account ("github.com/acme")."""
    h = host(url)
    labels = h.split(".")
    two_part = len(labels[-1]) == 2 and labels[-2:-1] and labels[-2] in ("co", "com", "org", "gov", "ac", "edu", "net", "or", "ne", "go")
    site = ".".join(labels[-3:] if two_part or ".".join(labels[-2:]) in PAGE_HOSTS else labels[-2:])
    if site in CODE_HOSTS:
        return site + "/" + urlparse(url).path.strip("/").split("/")[0].lower()
    return site


def registry_sources():
    return [s["source"] for s in CFG.standards().values() if s.get("source")]


def public_source(url, names):
    if url in registry_sources():
        return True
    url = unquote(str(url or ""))
    parts, h = urlparse(url), host(url)
    if parts.scheme not in ("http", "https") or not h or PRIVATE_HOST.search(h) or "@" in parts.netloc or parts.query:
        return False
    if h == (CFG.config().get("forge", {}).get("host") or "").lower() or host_in(h, settings().get("workspace_hosts", [])):
        return False
    return not leak(re.sub(r"[/.?=&#:~\\]+", " ", url.split("://", 1)[1]), names)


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
        if k.get("checked") and age_days(str(k["checked"])) is None:
            out.append("knowledge: checked of '%s' must be a date, YYYY-MM-DD" % k.get("name"))
    if not isinstance(p.get("cadence_days", 90), int) or p.get("cadence_days", 90) < 7:
        out.append("cadence_days: a whole number, 7 or more")
    return out


def cmd_candidates(a):
    run_dir = a.run_dir or (sorted(glob.glob(os.path.join(DATA, "runs", "*"))) or [""])[-1]
    summary = load(os.path.join(run_dir, "summary.json"), {}) or {}
    cited = (load(os.path.join(run_dir, "knowledge.json"), {}) or {}).get("components", {})
    inv = load(os.path.join(run_dir, "inventory.json"), {}) or {}
    purpose = {e["name"]: e.get("about") for part in ("user_agents", "plugin_agents", "personal_skills")
               for e in inv.get(part, [])}
    agents = (summary.get("usage") or {}).get("agents", {})
    state = {p["component"]: p for p in profiles()}
    waiting, rows = picks(), []
    for name, kind in components().items():
        runs = (summary.get("skills", {}).get(name) or {}).get("episodes", 0) if kind == "skill" \
            else (agents.get(name) or {}).get("calls", 0)
        p = state.get(name)
        rows.append((-runs, name, kind, sorted((cited.get(name) or {}).get("standards", {})),
                     "-" if not p else level(p)[0] + (", due" if due(p) else "")))
    if rows:
        print("%d maintained skills and agents, runs counted since %s. The user chooses from all of them:" % (
            len(rows), (summary.get("since") or "?")[:10]))
    else:
        print("(no maintained skills or agents found)")
    for i, (runs, name, kind, standards, st) in enumerate(sorted(rows), 1):
        print("%3d  %-40s %-6s runs %-4d profile %-22s cites %s" % (i, name, kind, -runs, st, ", ".join(standards) or "-"))
        if purpose.get(name):
            print("     %s" % purpose[name])
    twins = sorted(set(CFG.personal_agents()) & set(CFG.personal_skills()))
    if twins:
        print("agents that share a skill's name and have no row of their own: %s" % ", ".join(twins))
    if waiting:
        print("chosen earlier, waiting their turn: %s" % ", ".join(waiting))
    count = lambda e: " and ".join("%d %s" % (e[k], k[:-1] if e[k] == 1 else k) for k in ("skills", "agents") if e.get(k))
    own = {n.split(":")[0] for n in components() if ":" in n}
    plugins = [(p["plugin"].split("@")[0], count(p)) for p in inv.get("plugins", []) if p.get("enabled")]
    for what, found in (
            ("installed plugins; an update would overwrite every change", [(n, c) for n, c in plugins if c and n not in own]),
            ("project folders; they may belong to a team", [(p["project"], count(p)) for p in inv.get("projects", [])])):
        if found:
            print("not in the list - %s:" % what)
            for name, n in found:
                print("     %s: %s" % (name, n))


def cmd_pick(a):
    here, now = components(), picks()
    unknown = [n for n in a.component if n not in here and not a.drop]
    if unknown:
        sys.exit("not one of the maintained skills or agents (see `candidates`): %s" % ", ".join(unknown))
    rest = [n for n in now if n not in a.component]
    now = rest if a.drop else list(dict.fromkeys(a.component)) + rest   # what the user just named comes first
    write(PICKS, now)
    print("this run: %s" % (", ".join(now[:per_round()]) or "-"))
    print("waiting for the next: %s" % (", ".join(now[per_round():]) or "-"))


def cmd_save(a):
    p = load(a.file)
    if not isinstance(p, dict):
        sys.exit("cannot read a profile from %s" % a.file)
    bad = problems(p)
    if bad:
        sys.exit("not saved:\n  " + "\n  ".join(bad))
    old = load(profile_path(p["component"]), {}) or {}
    p.update(kind=components()[p["component"]], status="draft", last_scan=old.get("last_scan"),
             created=old.get("created") or today().isoformat(), rounds=old.get("rounds") or [])
    p.setdefault("cadence_days", settings().get("cadence_days", 90))
    p.pop("confirmed_at", None)
    write(profile_path(p["component"]), p)
    print("saved as a draft: %s" % profile_path(p["component"]))
    soft = names_here()[2]
    for t in p["domain_terms"]:
        for n in soft:
            if re.search(r"(?<!\w)%s(?!\w)" % re.escape(n), t, re.I):
                print("LOOK: '%s' holds '%s', which is also a name on this machine. Ask the user whether it is a general word "
                      "of the field; if not, use another term" % (t, n))


def cmd_confirm(a):
    p = profile(a.component)
    bad = problems(p)
    if bad:
        sys.exit("not confirmed:\n  " + "\n  ".join(bad))
    p.update(status="confirmed", confirmed_at=today().isoformat())
    write(profile_path(a.component), p)
    print("%s confirmed" % a.component)


def cmd_list(a):
    rows = [p for p in profiles() if not a.due or due(p)]
    for p in rows:
        print("%-40s %-10s last look-up %-11s every %d days%s" % (
            p["component"], level(p)[0], p.get("last_scan") or "never", cadence(p),
            "  DUE: " + "; ".join(due(p)) if due(p) else ""))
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
    known, held = [], []
    for k in p.get("knowledge") or []:
        k = dict(k, version=short(k.get("version"), 40), checked=(k.get("checked") or "")[:10] or None)
        std = next((s for s in CFG.standards().values() if re.search(s["mention"], k["name"], re.I)), None)
        if std and not k.get("source"):
            k.update(source=std.get("source"), tier="standard")
        if public_source(k.get("source"), names) and not leak("%s %s" % (k["name"], k["version"] or ""), names) \
                and (k["checked"] is None or age_days(k["checked"]) is not None):
            known.append({f: k.get(f) for f in ("name", "version", "source", "tier", "checked")})
        else:
            held.append(k["name"])
    out = {"domain_terms": p["domain_terms"], "since": p.get("last_scan"), "known": known}
    if level(p)[0] == "upkeep":
        out["only"] = ["required", "retire"]
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if held:
        print("not looked up, because it has no public source or carries a local name: %s. Tell the user" % ", ".join(held),
              file=sys.stderr)


def short(value, size):
    """Text from outside on one line and cut to size, or None."""
    return " ".join(str(value).split())[:size] or None if value not in (None, "") else None


def known_owners(p):
    return {owner(u) for u in registry_sources() + [k.get("source") for k in p.get("knowledge") or [] if k.get("source")]}


def rank(f, cfg, owners=()):
    """(finding with its final class, None) or (finding, reason it is dropped)."""
    if not isinstance(f, dict) or not short(f.get("title"), 120):
        return {"title": short(f, 120)}, "not a finding"
    sources, places, by_owner = [], set(), False
    for s in f.get("sources") if isinstance(f.get("sources"), list) else []:
        s = {k: short(s.get(k), 300) for k in ("url", "tier", "published")} if isinstance(s, dict) else {}
        h = host(s.get("url"))
        if urlparse(s.get("url") or "").scheme not in ("http", "https") or not h or " " in s["url"]:
            continue
        tier = s.get("tier") if s.get("tier") in TIERS else "community"
        if host_in(h, cfg.get("community_hosts", [])):
            tier = "community"
        elif host_in(h, cfg.get("preprint_hosts", [])) and TIERS.index(tier) < TIERS.index("preprint"):
            tier = "preprint"
        sources.append(dict(s, tier=tier))
        if tier != "community":
            places.add(owner(s["url"]))
        if tier == "standard" and (owner(s["url"]) in owners or host_in(h, cfg.get("standard_hosts", []))):
            by_owner = True
    out = dict({k: short(f.get(k), n) for k, n in (("title", 120), ("what", 900), ("knowledge", 120), ("version", 40),
                                                   ("applies_when", 400))}, sources=sources)
    if not sources:
        return out, "no source"
    best = min((s["tier"] for s in sources), key=TIERS.index)
    claimed = f.get("class") if f.get("class") in CLASSES else "watch"
    final, note = claimed, ""
    if final == "required" and best != "standard":
        final, note = "opportunity", "no standard behind it"
    elif final == "required" and not by_owner:
        final, note = "opportunity", "%s is not known as the owner of a standard; if it is, add it to the profile's " \
            "knowledge or to config mastery.standard_hosts" % host(next(s["url"] for s in sources if s["tier"] == "standard"))
    if final in ("opportunity", "retire") and best not in ("standard", "research") and len(places) < 2:
        final, note = "watch", "only community posts" if best == "community" else "a single %s source" % best
    out.update({"best_tier": best, "class": final})
    if final != claimed:
        out.update(claimed_class=claimed, gate_note=note)
    return out, None


def cmd_gate(a):
    p = profile(a.component)
    upkeep, owners, run_dir = level(p)[0] == "upkeep", known_owners(p), CFG.run_folder(a.run_dir)
    findings = load(a.file)
    if not isinstance(findings, list):
        sys.exit("expected a JSON list of findings in %s" % a.file)
    kept, dropped = [], []
    for f in findings:
        out, why = rank(f, settings(), owners)
        if not why and upkeep and out["class"] == "opportunity":
            out.update({"class": "watch", "claimed_class": out.get("claimed_class", "opportunity"), "gate_note": "in upkeep"})
        (dropped if why else kept).append(dict(out, dropped=why) if why else out)
    kept.sort(key=lambda f: (CLASSES.index(f["class"]), TIERS.index(f["best_tier"])))
    path = os.path.join(run_dir, "findings", CFG.safe_name(a.component) + ".json")
    write(path, {"component": a.component, "findings": kept, "dropped": dropped})
    for f in kept:
        print("%-11s %-12s %s%s" % (f["class"], f["best_tier"], f.get("title", ""),
                                   " (was %s: %s)" % (f["claimed_class"], f["gate_note"]) if f.get("gate_note") else ""))
    print("%d kept, %d dropped for want of a source\nwritten: %s" % (len(kept), len(dropped), path))


def cmd_scanned(a):
    p = profile(a.component)
    p["last_scan"] = today().isoformat()
    write(profile_path(a.component), p)
    print("%s looked up %s, next in %d days" % (a.component, p["last_scan"], cadence(p)))


def outcome(component, run_dir):
    """(outcome, bench results) of one round, from what the run folder and the ledger hold."""
    results = [r for r in (load(f) for f in sorted(glob.glob(os.path.join(
        run_dir, "bench", CFG.safe_name(component) + "-*", "result.json")))) if r and r.get("component") == component]
    done = [r for r in results if r.get("verdict") in ("keep", "drop", "no-gain") and not r.get("bare")]
    if any(r["verdict"] == "keep" and r["rule"] == "better" for r in done):
        return "gain", results
    if any(r["verdict"] == "keep" for r in done):
        return "updated", results
    if any(r["rule"] == "better" for r in done):
        return "no-gain", results
    run = os.path.basename(os.path.abspath(run_dir))
    recs = [r for r in (load(os.path.join(DATA, "ledger.json"), {}) or {}).get("recs", [])
            if r.get("run") == run and r.get("component") == component and r.get("kind") == "knowledge"]
    if results or recs:
        return "open", results   # proposals that were declined, wait, or went in untested
    if os.path.exists(os.path.join(run_dir, "findings", CFG.safe_name(component) + ".json")):
        return "nothing", results
    sys.exit("no look-up and no bench for %s in %s" % (component, run_dir))


def cmd_round(a):
    p, run_dir = profile(a.component), CFG.run_folder(a.run_dir)
    what, results = outcome(a.component, run_dir)
    exams, rounds = bench_exams(a.component), p.get("rounds") or []
    run = os.path.basename(os.path.abspath(run_dir))
    before = level(p)[0]
    old = next((r for r in rounds if r["run"] == run), None)
    # Measured by the exams that existed when it was tested; one added since then belongs to the next round.
    tested = next((r["exam_set"] for r in reversed(results) if r.get("exam_set")), None)
    ids = tested or (old or {}).get("exams") or [x["id"] for x in exams]
    entry = {"run": run, "at": today().isoformat(), "outcome": what, "exams": ids, "score": score(exams),
             "yardstick": old["yardstick"] if old and not tested else yardstick(p, ids),
             "models": sorted({m for r in results for m in r.get("models") or []})}
    if old:   # closed again after a later decision: it keeps its place in the order
        rounds[rounds.index(old)] = entry
    else:
        rounds.append(entry)
    p["rounds"] = rounds
    write(profile_path(a.component), p)
    if a.component in picks():
        write(PICKS, [n for n in picks() if n != a.component])
    now, then = level(p)
    print("round %s: %s\nlevel: %s%s - %s" % (run, what, now, " (was %s)" % before if now != before else "", then))


def cmd_level(a):
    rows = [profile(a.component)] if a.component else profiles()
    for p in rows:
        s, name = score(bench_exams(p["component"])), level(p)
        print("%-40s %-10s score %-5s %s%s" % (p["component"], name[0], "-" if s is None else "%.2f" % s, name[1],
                                              " · DUE: " + "; ".join(due(p)) if due(p) else ""))
    if not rows:
        print("(none)")
    if picks() and not a.component:
        print("chosen, waiting their turn: %s" % ", ".join(picks()))


def cmd_reopen(a):
    p = profile(a.component)
    p["rounds"] = (p.get("rounds") or []) + [{"run": "reopened-" + today().isoformat(), "at": today().isoformat(),
                                              "outcome": "reopened", "yardstick": "", "models": []}]
    write(profile_path(a.component), p)
    print("%s: %s" % (a.component, level(p)[0]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("candidates").add_argument("--run-dir")
    g = sub.add_parser("pick")
    g.add_argument("component", nargs="+")
    g.add_argument("--drop", action="store_true", help="the user no longer wants these")
    sub.add_parser("save").add_argument("--file", required=True)
    for name in ("confirm", "show", "brief", "scanned", "reopen"):
        sub.add_parser(name).add_argument("component")
    sub.add_parser("level").add_argument("component", nargs="?")
    g = sub.add_parser("round")
    g.add_argument("component")
    g.add_argument("--run-dir", required=True)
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
    {"candidates": cmd_candidates, "pick": cmd_pick, "save": cmd_save, "confirm": cmd_confirm, "list": cmd_list,
     "due": cmd_list, "show": lambda a: print(json.dumps(profile(a.component), ensure_ascii=False, indent=2)),
     "brief": cmd_brief, "gate": cmd_gate, "scanned": cmd_scanned, "round": cmd_round, "level": cmd_level,
     "reopen": cmd_reopen}[a.cmd](a)


if __name__ == "__main__":
    main()
