"""Settings shared by every Toolbox Review script.

Defaults ship with the plugin (../defaults/config.json, ../defaults/budgets.json). The user's own copies live in the
data folder (~/.claude/toolbox-review/config.json, budgets.json, CHARTER.md) and override the defaults key by key, so
the plugin can be updated without touching anyone's settings.

  config.py          where the data folder is, which of the user's files exist there, and every setting that differs from
                     the defaults; the first thing a round runs, because a session cannot rely on reading a variable
  config.py init     create the data folder (mode 700) and copy the charter template into it, if they are missing

Scripts run with `python3 -I`, which does not put their own folder on sys.path; they load this module by path:

    import importlib.util as _ilu
    _spec = _ilu.spec_from_file_location("tr_config", os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.py"))
    CFG = _ilu.module_from_spec(_spec); _spec.loader.exec_module(CFG)
"""
import glob
import hashlib
import json
import os
import re
import shutil
import sys

HOME = os.path.expanduser("~")
CLAUDE = os.path.join(HOME, ".claude")
PLUGIN_SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../skills/review
DEFAULTS = os.path.join(PLUGIN_SKILL_DIR, "defaults")


_told = set()


def _load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except OSError:
        return {}
    except ValueError as e:   # a missing comma must not silently switch every setting back to its default
        if path not in _told:
            _told.add(path)
            print("IGNORED: %s is not valid JSON (%s); the defaults apply" % (path, e), file=sys.stderr)
        return {}


def _merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        if k.startswith("_"):
            continue
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def data_dir():
    """The user's data folder. TOOLBOX_REVIEW_DATA overrides it (tests use this)."""
    d = os.environ.get("TOOLBOX_REVIEW_DATA") or os.path.join(CLAUDE, "toolbox-review")
    return os.path.expanduser(d)


def config():
    return _merge(_load(os.path.join(DEFAULTS, "config.json")), _load(os.path.join(data_dir(), "config.json")))


def budgets():
    return _merge(_load(os.path.join(DEFAULTS, "budgets.json")), _load(os.path.join(data_dir(), "budgets.json")))


def standards():
    """{id: entry} of the standards registry (defaults/standards.json overlaid with the data folder's copy)."""
    return _merge(_load(os.path.join(DEFAULTS, "standards.json")),
                  _load(os.path.join(data_dir(), "standards.json"))).get("standards", {})


def charter_path():
    p = os.path.join(data_dir(), "CHARTER.md")
    return p if os.path.exists(p) else os.path.join(PLUGIN_SKILL_DIR, "templates", "CHARTER.md")


def expand(p):
    return os.path.expanduser(p) if p else p


def _plugin_name(folder):
    meta = _load(os.path.join(folder, ".claude-plugin", "plugin.json"))
    return meta.get("name") or os.path.basename(folder)


# A config for the functions below that finds what lies in ~/.claude, whatever the user chose to maintain.
AT_HOME = {"maintained": {"auto_discover": True}}


def personal_plugin_dirs(cfg=None):
    """Plugins the user owns and maintains: skills-dir plugins under ~/.claude/skills/<name>/.claude-plugin
    (auto) plus any folders listed in maintained.plugin_dirs. Organisation-synced plugins are not personal."""
    cfg = cfg or config()
    m = cfg.get("maintained", {})
    dirs = []
    if m.get("auto_discover", True):
        for d in sorted(glob.glob(os.path.join(CLAUDE, "skills", "*"))):
            if os.path.basename(d) in ("synced",) or os.path.basename(d).startswith("."):
                continue
            if os.path.exists(os.path.join(d, ".claude-plugin", "plugin.json")):
                dirs.append(d)
    dirs += [expand(d) for d in m.get("plugin_dirs", []) if os.path.isdir(expand(d))]
    out, seen = [], set()
    for d in dirs:
        r = os.path.realpath(d)
        if r not in seen:
            seen.add(r)
            out.append(d)
    return out


def personal_skills(cfg=None):
    """{invocation name: SKILL.md path} for every skill the user maintains:
    ~/.claude/skills/<name>/SKILL.md -> "<name>"; <personal plugin>/skills/<name>/SKILL.md -> "<plugin>:<name>";
    maintained.extra_skill_dirs/<name>/SKILL.md -> "<name>". maintained.exclude drops names."""
    cfg = cfg or config()
    m = cfg.get("maintained", {})
    found = {}
    if m.get("auto_discover", True):
        for p in sorted(glob.glob(os.path.join(CLAUDE, "skills", "*", "SKILL.md"))):
            found[os.path.basename(os.path.dirname(p))] = p
    for d in personal_plugin_dirs(cfg):
        name = _plugin_name(d)
        for p in sorted(glob.glob(os.path.join(d, "skills", "*", "SKILL.md"))):
            found["%s:%s" % (name, os.path.basename(os.path.dirname(p)))] = p
    for d in m.get("extra_skill_dirs", []):
        for p in sorted(glob.glob(os.path.join(expand(d), "*", "SKILL.md"))):
            found[os.path.basename(os.path.dirname(p))] = p
    for x in m.get("exclude", []):
        found.pop(x, None)
    return found


def agent_files(folder):
    """{agent name: path} of an agents folder with its subfolders, as Claude Code reads it: the name is the frontmatter's
    `name`, wherever the file lies. A file without one goes by its file name; in a subfolder it is a note, not an agent."""
    out = {}
    for p in sorted(glob.glob(os.path.join(folder, "**", "*.md"), recursive=True)):
        name = _declared_name(p)
        if name or os.path.dirname(p) == folder.rstrip("/"):
            out.setdefault(name or os.path.basename(p)[:-3], p)
    return out


def plugin_agent_files(plugin_dir):
    """The same for a plugin, where a subfolder is part of the name (agents/review/a.md -> "review:a") and a file without
    a `name` is an agent all the same."""
    root, out = os.path.join(plugin_dir, "agents"), {}
    for p in sorted(glob.glob(os.path.join(root, "**", "*.md"), recursive=True)):
        parts = os.path.relpath(p, root).split(os.sep)
        out.setdefault(":".join(parts[:-1] + [_declared_name(p) or parts[-1][:-3]]), p)
    return out


def _declared_name(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            head = re.match(r"---\n(.*?)\n---", fh.read(), re.S)
    except OSError:
        return ""
    name = re.search(r"^name:[ \t]*(.+?)[ \t]*$", head.group(1), re.M) if head else None
    return name.group(1).strip("\"'") if name else ""


def personal_agents(cfg=None):
    """{agent type: path}: ~/.claude/agents and maintained.extra_agent_dirs -> "<name>", <personal plugin>/agents ->
    "<plugin>:<name>". maintained.exclude drops names."""
    cfg = cfg or config()
    m = cfg.get("maintained", {})
    found = agent_files(os.path.join(CLAUDE, "agents")) if m.get("auto_discover", True) else {}
    for d in personal_plugin_dirs(cfg):
        found.update({"%s:%s" % (_plugin_name(d), n): p for n, p in plugin_agent_files(d).items()})
    for d in m.get("extra_agent_dirs", []):
        found.update(agent_files(expand(d)))
    for x in m.get("exclude", []):
        found.pop(x, None)
    return found


def installed_plugins():
    """[(plugin@marketplace, install record)] of the plugins Claude Code has installed, the first record of each.
    Entries of another shape are skipped: one odd file must not stop a sensor."""
    plugins = _load(os.path.join(CLAUDE, "plugins", "installed_plugins.json"))
    plugins = plugins.get("plugins") if isinstance(plugins, dict) else None
    return [(key, installs[0]) for key, installs in (plugins if isinstance(plugins, dict) else {}).items()
            if isinstance(installs, list) and installs and isinstance(installs[0], dict)]


def counting_rules():
    """How each measure is counted today; a measure that is not here never changed. A run remembers its rules
    (summary.json), a ledger target those of its baseline. Numbers counted differently are not compared, so a new way of
    counting never looks like progress or a regression. Change the name here whenever the counting changes."""
    loaded = "loaded-2"            # only descriptions that really load, none twice
    writes = "writes-2"            # commands read as a shell reads them; GitHub, new merge requests, api calls with fields
    words = config().get("approval_words") or []
    words = "words-2" + ("-" + hashlib.sha256("\n".join(sorted(map(str, words))).encode("utf-8")).hexdigest()[:8] if words else "")
    return {"corrections_per_episode": "followup-window-%d-%s" % (int(config().get("followup_window", 3)), words),
            "first_turn_total_cost_median": "subagents-1", "subagent_cost_median": "subagents-1",
            "writes_without_approval": writes + "-" + words, "pushes_per_episode": writes,
            "always_loaded_tokens": loaded, "always_loaded:approx_tokens": loaded, "always_loaded:total_chars": loaded,
            "always_loaded:personal_skill_descriptions": loaded, "always_loaded:plugin_skill_descriptions": loaded,
            "always_loaded:agent_descriptions": loaded,
            "security:broad_permission_files": "worktrees-2", "security:fail": "worktrees-2"}


def run_folder(run):
    """The folder of a run, given as its folder or its id. Anything outside the data folder is refused, so nothing that
    belongs to a run (copies of components, exams) ends up in a project."""
    data = os.path.realpath(data_dir())
    if re.match(r"^[\w-]+$", run) and os.path.isdir(os.path.join(data, "runs", run)):
        return os.path.join(data, "runs", run)
    if not (os.path.realpath(run) + "/").startswith(data + "/"):
        sys.exit("--run-dir: %s is outside the data folder (%s)" % (run, data))
    return run


def safe_name(skill):
    """A skill name usable as a file name (plugin:skill -> plugin__skill)."""
    return skill.replace(":", "__").replace("/", "_")


def missing_folders(cfg):
    """Folders the user named that are not there; the sensors skip them, so somebody has to say it."""
    m = cfg.get("maintained", {})
    named = [("maintained.plugin_dirs", m.get("plugin_dirs")), ("maintained.extra_skill_dirs", m.get("extra_skill_dirs")),
             ("maintained.extra_agent_dirs", m.get("extra_agent_dirs")), ("team_repos", cfg.get("team_repos"))]
    return [(key, p) for key, paths in named for p in paths or [] if not os.path.isdir(expand(p))]


def main():
    data = data_dir()
    if sys.argv[1:] == ["init"]:
        os.makedirs(data, mode=0o700, exist_ok=True)
        if not os.path.exists(os.path.join(data, "CHARTER.md")):
            shutil.copy(os.path.join(PLUGIN_SKILL_DIR, "templates", "CHARTER.md"), os.path.join(data, "CHARTER.md"))
    elif sys.argv[1:]:
        sys.exit("usage: config.py [init]")
    print("data folder: %s%s" % (data, "" if os.path.isdir(data) else " (does not exist yet: run setup)"))
    for name in ("CHARTER.md", "config.json", "budgets.json", "standards.json", "ledger.json"):
        print("  %-15s %s" % (name, "yes" if os.path.exists(os.path.join(data, name)) else "no"))
    print("language: %s" % config().get("language", "auto"))
    own = {k: v for k, v in _load(os.path.join(data, "config.json")).items() if not k.startswith("_")}
    print("own settings: %s" % (json.dumps(own, ensure_ascii=False) if own else "none, the defaults apply"))
    for key, p in missing_folders(config()):
        print("NOT FOUND: %s (%s) is skipped until the path is right" % (p, key))


if __name__ == "__main__":
    main()
