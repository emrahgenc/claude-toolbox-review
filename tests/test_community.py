"""This is a community plugin: nothing in the repository may come from one person's setup.

The first tests look for home paths and private e-mail addresses. The last one reads the names of the skills, agents and
plugins installed on the machine that runs it and fails when a distinctive one appears in the repository. On a machine
without a toolbox (CI) it has nothing to compare and passes; the names themselves are never written anywhere else.
"""
import importlib.util
import os
import re
import subprocess
import unittest

import fakehome

HOME_PATH = re.compile(r"/(?:Users|home)/([A-Za-z][\w.-]*)/")
EMAIL = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")
PUBLIC_MAIL = re.compile(r"(?:^|\.)(?:example(?:\.(?:com|org|net))?|invalid|anthropic\.com)$")
# Names that are public in their own right, so finding them here says nothing about whose machine this is.
PUBLIC_NAMES = {"skill-creator", "code-review", "security-review", "claude-api", "plugin-authoring"}


def repository_texts():
    """[(path, text)] of every tracked or new text file (what a commit could contain)."""
    p = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=fakehome.ROOT,
                       capture_output=True, text=True)
    out = []
    for rel in p.stdout.split("\n"):
        try:
            with open(os.path.join(fakehome.ROOT, rel), encoding="utf-8") as fh:
                out.append((rel, fh.read()))
        except (OSError, UnicodeDecodeError):
            continue
    return out


def local_names():
    """Distinctive names from this machine's own toolbox: hyphenated component names that this plugin does not ship."""
    spec = importlib.util.spec_from_file_location("tr_config_local", os.path.join(fakehome.SCRIPTS, "config.py"))
    cfg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cfg)
    own = {os.path.splitext(n)[0] for n in os.listdir(os.path.join(fakehome.ROOT, "agents"))}
    names = {n.split(":")[-1] for n in list(cfg.personal_skills()) + list(cfg.personal_agents())}
    return sorted(n for n in names if "-" in n and len(n) >= 6 and n not in own | PUBLIC_NAMES)


class CommunityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texts = repository_texts()

    def test_no_home_paths(self):
        hits = ["%s: %s" % (p, m.group(0)) for p, t in self.texts for m in HOME_PATH.finditer(t)]
        self.assertFalse(hits)

    def test_no_private_mail_addresses(self):
        hits = ["%s: ...@%s" % (p, m.group(1)) for p, t in self.texts for m in EMAIL.finditer(t)
                if not PUBLIC_MAIL.search(m.group(1))]
        self.assertFalse(hits)

    def test_no_names_in_recent_commit_messages(self):
        log = subprocess.run(["git", "log", "-50", "--format=%B"], cwd=fakehome.ROOT, capture_output=True, text=True).stdout
        self.assertFalse(HOME_PATH.findall(log))
        self.assertFalse([m for m in EMAIL.findall(log) if not PUBLIC_MAIL.search(m)])
        self.assertFalse([n for n in local_names() if re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(n), log)],
                         "a commit message names a component of your own toolbox")

    def test_no_names_from_this_machine(self):
        hits = ["%s names '%s'" % (p, n) for n in local_names() for p, t in self.texts
                if re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(n), t)]
        self.assertFalse(hits, "the repository names a component of your own toolbox")


if __name__ == "__main__":
    unittest.main()
