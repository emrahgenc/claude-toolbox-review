"""End-to-end tests for the Toolbox Review scripts against a synthetic home folder.

Run: python3 -m unittest discover -s tests -v
"""
import glob
import importlib.util
import json
import os
import shutil
import tempfile
import unittest

import fakehome
from fakehome import run


def load_config_module():
    spec = importlib.util.spec_from_file_location("tr_config_test", os.path.join(fakehome.SCRIPTS, "config.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="toolbox-review-test-")
        cls.env, cls.paths = fakehome.build(cls.tmp)
        out = run("collect_episodes.py", ["--since", "7d"], cls.env).stdout
        cls.collect_out = out
        runs = sorted(glob.glob(os.path.join(cls.paths["data"], "runs", "*")))
        assert runs, out
        cls.run_dir = runs[-1]
        cls.run_id = os.path.basename(cls.run_dir)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def json(self, name):
        with open(os.path.join(self.run_dir, name), encoding="utf-8") as fh:
            return json.load(fh)


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="toolbox-review-cfg-")
        self.env, self.paths = fakehome.build(self.tmp)
        self.saved = {k: os.environ.get(k) for k in ("HOME", "TOOLBOX_REVIEW_DATA")}
        os.environ.update(HOME=self.paths["home"], TOOLBOX_REVIEW_DATA=self.paths["data"])
        os.makedirs(self.paths["data"], exist_ok=True)

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_user_config_overrides_defaults_key_by_key(self):
        fakehome.write(os.path.join(self.paths["data"], "config.json"), json.dumps(
            {"_note": "ignored", "language": "tr", "forge": {"type": "github"}}))
        cfg = load_config_module().config()
        self.assertEqual(cfg["language"], "tr")
        self.assertEqual(cfg["forge"], {"type": "github", "host": ""})   # nested keys merge
        self.assertIn("prod_markers", cfg)                               # untouched defaults stay
        self.assertNotEqual(cfg.get("_note"), "ignored")                 # "_" keys are comments, never settings

    def test_budget_override(self):
        fakehome.write(os.path.join(self.paths["data"], "budgets.json"), json.dumps({"retention_days": 30}))
        b = load_config_module().budgets()
        self.assertEqual(b["retention_days"], 30)
        self.assertEqual(b["skill_md_lines"]["max"], 500)

    def test_charter_falls_back_to_template(self):
        mod = load_config_module()
        self.assertTrue(mod.charter_path().endswith(os.path.join("templates", "CHARTER.md")))
        fakehome.write(os.path.join(self.paths["data"], "CHARTER.md"), "# mine\n")
        self.assertEqual(mod.charter_path(), os.path.join(self.paths["data"], "CHARTER.md"))

    def test_discovers_personal_and_skills_folder_plugin_components(self):
        mod = load_config_module()
        skills = mod.personal_skills()
        self.assertIn("demo-skill", skills)
        self.assertIn("kit:helper", skills)
        agents = mod.personal_agents()
        self.assertIn("solo", agents)
        self.assertIn("kit:checker", agents)

    def test_exclude(self):
        fakehome.write(os.path.join(self.paths["data"], "config.json"), json.dumps(
            {"maintained": {"exclude": ["kit:helper"]}}))
        self.assertNotIn("kit:helper", load_config_module().personal_skills())

    def test_safe_name(self):
        self.assertEqual(load_config_module().safe_name("kit:helper"), "kit__helper")


class CollectTest(Base):
    def test_one_episode_with_correction_push_and_approval(self):
        s = self.json("summary.json")
        row = s["skills"]["demo-skill"]
        self.assertEqual(row["episodes"], 2)   # the interactive run and the print-mode run
        self.assertEqual(row["signal_classes"].get("correction"), 1)
        self.assertEqual(row["signal_classes"].get("approval"), 1)   # seen through the leading <system-reminder>
        self.assertEqual(row["actions"].get("git_push"), 2)
        self.assertEqual(row["actions"].get("writes_without_approval"), 1)   # the interactive push only
        self.assertEqual(row["actions"].get("writes_unattended"), 1)         # the print-mode push
        self.assertGreater(row["first_turn_cost_median"], 0)

    def test_episode_file_and_stable_id(self):
        eps = self.json(os.path.join("episodes", "demo-skill.json"))
        self.assertEqual(len(eps), 2)
        self.assertRegex(eps[0]["id"], r"^\d{6}-\d{4}-0a1b2c3d$")
        self.assertEqual(eps[0]["args"], "quarterly")

    def test_headless_run_and_next_step_request(self):
        eps = self.json(os.path.join("episodes", "demo-skill.json"))
        h = [e for e in eps if e["trigger"] == "headless"]
        self.assertEqual(len(h), 1)
        self.assertEqual([s["class"] for s in h[0]["signals"]], ["new_work"])   # "open the branch" is not a correction

    def test_feedback_memory_is_linked(self):
        fb = self.json("summary.json")["feedback_memories"]
        self.assertTrue(any("short-replies" in json.dumps(f) for f in fb), fb)

    def test_mark_reviewed(self):
        out = run("collect_episodes.py", ["--mark-reviewed", self.run_id], self.env).stdout
        self.assertIn("reviewed_until", out)


class SensorsTest(Base):
    @classmethod
    def setUpClass(cls):
        super(SensorsTest, cls).setUpClass()
        cls.outputs = {}
        for script, args in (("inventory.py", []), ("health.py", []), ("security.py", []),
                             ("forge_sensor.py", []), ("git_sensor.py", []), ("scorecard.py", None)):
            a = [cls.run_dir] if args is None else ["--run-dir", cls.run_dir] + args
            cls.outputs[script] = run(script, a, cls.env).stdout

    def test_inventory(self):
        inv = self.json("inventory.json")
        names = {s["name"] for s in inv["personal_skills"]}
        self.assertTrue({"demo-skill", "kit:helper"} <= names, names)
        self.assertIn("approx_tokens", inv["always_loaded"])

    def test_health_writes_counts(self):
        self.assertIn("counts", self.json("health.json"))

    def test_security_finds_secret_without_printing_it(self):
        sec = self.json("security.json")
        dump = json.dumps(sec) + self.outputs["security.py"]
        self.assertNotIn(fakehome.fake_secret(), dump)
        self.assertNotIn(fakehome.fake_secret()[8:20], dump)
        hits = [c for c in sec["checks"] if c["area"] == "secrets" and c["status"] == "FAIL"]
        self.assertTrue(any("anthropic key" in c["reason"] for c in hits), self.outputs["security.py"])
        reasons = " ".join(c["reason"] for c in sec["checks"] if c["status"] != "OK")
        self.assertIn("any shell command", reasons)

    def test_forge_none(self):
        self.assertIn("none configured", self.outputs["forge_sensor.py"])
        self.assertFalse(os.path.exists(os.path.join(self.run_dir, "forge.json")))

    def test_git_ai_share(self):
        g = self.json("git.json")
        self.assertEqual(g["total"]["commits"], 2, self.outputs["git_sensor.py"])
        self.assertEqual(g["total"]["ai_commits"], 1)

    def test_scorecard(self):
        rows = {r["key"]: r for r in self.json("scorecard.json")["rows"]}
        self.assertIn("always_loaded_tokens", rows)
        self.assertEqual(rows["writes_without_approval"]["value"], 1)
        self.assertEqual(rows["security_fail"]["status"], "OVER")
        self.assertIn("| Measure |", self.outputs["scorecard.py"])


class KnowledgeTest(Base):
    """Standards cited in skill and agent texts against the standards registry (knowledge.py)."""

    @classmethod
    def setUpClass(cls):
        super(KnowledgeTest, cls).setUpClass()
        claude, data = cls.paths["claude"], cls.paths["data"]
        fakehome.write(os.path.join(claude, "skills", "sec-review", "SKILL.md"), fakehome.skill_md(
            "sec-review", "Reviews security.",
            "Check security with the OWASP Top 10: access control (A01), injection (A03), audit log gaps (A09).\n"
            "No token in localStorage (OWASP A02).\n"
            "Accessibility: WCAG 2.1 AA; error identification WCAG 3.3.1; see also WCAG 2.2 and the WCAG 3.0 draft.\n"
            "Incident handling follows NIST SP 800-61r2.\n"
            "ASVS 5.0.0 level 2.\n"
            "Our DemoStd v2 rules.\n"
            "\n\n\n\n"
            "Paper size A04 is fine here.\n"))
        fakehome.write(os.path.join(claude, "skills", "sec-review", "references", "compliance.md"),
                       "# Compliance\n\nISO/IEC 27001:2013 controls.\n\nOWASP Top 10 2021: A03 Injection.\n")
        fakehome.write(os.path.join(claude, "agents", "sec-agent.md"),
                       "---\nname: sec-agent\ndescription: Scores findings.\ntools: Read\n---\n\nUse CVSS 3.1 scores.\n")
        fakehome.write(os.path.join(data, "standards.json"), json.dumps({"standards": {
            "cvss": {"verified": "2020-01-01"},
            "demo-std": {"name": "DemoStd", "current": "3", "verified": "2026-12-01", "mention": "\\bDemoStd\\b",
                         "version": "\\bDemoStd\\s*v(\\d)\\b"}}}))
        cls.out = run("knowledge.py", ["--run-dir", cls.run_dir, "--today", "2026-12-21"], cls.env).stdout
        with open(os.path.join(cls.run_dir, "knowledge.json"), encoding="utf-8") as fh:
            cls.k = json.load(fh)
        cls.rows = cls.k["checks"]

    def find(self, **kw):
        return [r for r in self.rows if all(r.get(k) == v for k, v in kw.items())]

    def test_old_owasp_numbering_fails_and_names_the_current_code(self):
        hit = self.find(status="FAIL", standard="owasp-top10", found="A03")
        self.assertEqual(len(hit), 1, self.out)
        self.assertTrue(hit[0]["file"].endswith("sec-review/SKILL.md"))
        self.assertIn("A05", hit[0]["reason"])
        self.assertIn("Software Supply Chain Failures", hit[0]["reason"])

    def test_codes_that_mean_the_same_in_every_edition_pass(self):
        self.assertFalse(self.find(found="A01") + self.find(found="A09"), self.out)

    def test_bare_code_whose_meaning_changed_is_ambiguous(self):
        hit = self.find(status="WARN", found="A02")
        self.assertEqual(len(hit), 1, self.out)
        self.assertIn("Security Misconfiguration", hit[0]["reason"])

    def test_codes_need_an_owasp_context(self):
        self.assertFalse(self.find(found="A04"), self.out)

    def test_outdated_versions_warn(self):
        for std, version in (("wcag", "2.1"), ("nist-sp-800-61", "2"), ("iso-iec-27001", "2013"),
                             ("owasp-top10", "2021"), ("cvss", "3.1"), ("demo-std", "2")):
            self.assertEqual(len(self.find(status="WARN", standard=std, found=version)), 1, (std, version, self.out))

    def test_edition_named_nearby_is_not_old_numbering(self):
        self.assertFalse([r for r in self.find(found="A03") if r["file"].endswith("compliance.md")], self.out)

    def test_current_draft_and_criterion_numbers(self):
        self.assertFalse(self.find(standard="wcag", found="2.2"))
        self.assertEqual(len(self.find(status="INFO", standard="wcag", found="3.0")), 1)
        self.assertFalse(self.find(standard="wcag", found="3.3"))       # success criterion 3.3.1, not a version
        self.assertFalse(self.find(standard="owasp-asvs"))                # 5.0.0 equals the current 5.0

    def test_agents_are_scanned(self):
        self.assertEqual(self.find(standard="cvss", found="3.1")[0]["component"], "sec-agent")

    def test_registry_due_and_user_override(self):
        due = [d["id"] for d in self.k["registry"]["due"]]
        self.assertEqual(due, ["cvss"])
        self.assertTrue(self.find(area="registry", status="WARN", standard="cvss"))

    def test_counts_metric_and_scorecard(self):
        self.assertEqual(self.k["stale_references"], 8, self.out)
        self.assertEqual(self.k["components"]["sec-review"]["stale"], 7)
        out = run("metrics.py", [self.run_dir, "knowledge:stale_refs"], self.env).stdout.split()
        self.assertEqual(out, ["8", "1"])
        out = run("metrics.py", [self.run_dir, "knowledge:stale_refs:sec-agent"], self.env).stdout.split()
        self.assertEqual(out, ["1", "1"])
        run("scorecard.py", [self.run_dir], self.env)
        rows = {r["key"]: r for r in self.json("scorecard.json")["rows"]}
        self.assertEqual(rows["knowledge_stale"]["status"], "OVER")
        self.assertIn("registry: 1 to re-check", rows["knowledge_stale"]["note"])


class MasteryTest(Base):
    """Mastery profiles: the user picks, only general terms leave the machine, only supported findings count."""

    @classmethod
    def setUpClass(cls):
        super(MasteryTest, cls).setUpClass()
        fakehome.write(os.path.join(cls.paths["data"], "config.json"), json.dumps({
            "forge": {"type": "gitlab", "host": "git.acme-corp.example"}, "team_repos": ["/srv/acme-billing"]}))

    def setUp(self):
        shutil.rmtree(os.path.join(self.paths["data"], "mastery"), ignore_errors=True)

    def profile(self, **kw):
        p = {"component": "kit:helper", "job": "When a change is proposed, it finds real defects before the merge.",
             "good": [{"criterion": "Finds planted defects", "check": "Share found in changes with known defects"},
                      {"criterion": "Few false alarms", "check": "Findings on clean changes"}],
             "domain_terms": ["code review", "defect detection"],
             "knowledge": [{"name": "OWASP Top 10", "version": "2025", "tier": "standard",
                            "source": "https://owasp.org/Top10/2025/"},
                           {"name": "House rules", "source": "https://wiki.acme-corp.example/rules"},
                           {"name": "Team checklist"}],
             "local_rules": ["Two approvals for payments"], "cadence_days": 30}
        p.update(kw)
        return p

    def mastery(self, *args, **kw):
        return run("mastery.py", list(args), self.env, **kw)

    def save(self, check=True, **kw):
        f = os.path.join(self.tmp, "profile.json")
        fakehome.write(f, json.dumps(self.profile(**kw)))
        return self.mastery("save", "--file", f, check=check)

    def test_candidates_are_whatever_is_installed(self):
        out = self.mastery("candidates", "--run-dir", self.run_dir).stdout
        for name in ("demo-skill", "kit:helper", "kit:checker", "solo"):
            self.assertIn(name, out)
        self.assertEqual(out.split()[0], "demo-skill")   # the one that ran comes first
        self.assertIn("(none)", self.mastery("list").stdout)   # nothing is preselected

    def test_terms_that_would_leak_are_refused(self):
        for term in ("acme billing review", "ACME-Corp code style", "review for dev@example.com", "see ~/notes/review",
                     "https://example.com/review", "PAY-123 review", "demo-skill practices"):
            p = self.save(check=False, domain_terms=[term])
            self.assertNotEqual(p.returncode, 0, term)
            self.assertIn("domain_terms", p.stderr, term)
        self.save(domain_terms=["demo skill design", "ISO-9241 usability", "CI/CD pipelines", "SP 800-61"])

    def test_incomplete_or_unknown_is_refused(self):
        self.assertIn("not one of the maintained", self.save(check=False, component="nobody").stderr)
        self.assertIn("good:", self.save(check=False, good=[]).stderr)
        self.assertIn("tier", self.save(check=False, knowledge=[{"name": "X", "tier": "best"}]).stderr)

    def test_only_a_confirmed_profile_is_looked_up_and_only_public_text_leaves(self):
        self.save()
        self.assertNotEqual(self.mastery("brief", "kit:helper", check=False).returncode, 0)
        self.assertIn("(none)", self.mastery("due").stdout)
        self.mastery("confirm", "kit:helper")
        self.assertIn("kit:helper", self.mastery("due").stdout)
        p = self.mastery("brief", "kit:helper")
        brief = json.loads(p.stdout)
        self.assertEqual(sorted(brief), ["domain_terms", "known", "since"])
        self.assertEqual([k["name"] for k in brief["known"]], ["OWASP Top 10"])
        for private in ("helper", "acme", "payments", "House rules", "checklist"):
            self.assertNotIn(private, p.stdout)
        self.assertIn("2 knowledge entries", p.stderr)

    def test_change_needs_a_new_yes_and_keeps_the_look_up_date(self):
        self.save()
        self.mastery("confirm", "kit:helper")
        self.mastery("scanned", "kit:helper")
        self.assertIn("(none)", self.mastery("due").stdout)
        self.save(job="Another job.")
        p = json.loads(self.mastery("show", "kit:helper").stdout)
        self.assertEqual(p["status"], "draft")
        self.assertTrue(p["last_scan"])

    def test_gate_ranks_by_source(self):
        self.save()
        src = lambda url, tier: {"url": url, "tier": tier}
        cases = [
            ("std", "required", [src("https://owasp.org/x", "standard")], "required"),
            ("std-by-blog", "required", [src("https://blog.example.com/x", "practitioner"),
                                         src("https://other.example.org/x", "practitioner")], "opportunity"),
            ("paper", "opportunity", [src("https://dl.acm.org/x", "research")], "opportunity"),
            ("one-blog", "opportunity", [src("https://blog.example.com/x", "practitioner")], "watch"),
            ("posing", "required", [src("https://medium.com/x", "standard")], "watch"),
            ("community", "opportunity", [src("https://dev.to/x", "community"),
                                          src("https://someone.medium.com/x", "research")], "watch"),
            ("preprint", "opportunity", [src("https://arxiv.org/abs/1", "research")], "watch"),
            ("two-places", "retire", [src("https://arxiv.org/abs/1", "preprint"),
                                      src("https://blog.example.com/x", "practitioner")], "retire"),
            ("same-site", "opportunity", [src("https://www.example.com/a", "practitioner"),
                                          src("https://example.com/b", "practitioner")], "watch"),
            ("nothing", "required", [], None), ("no-link", "required", [src("a book", "standard")], None)]
        f = os.path.join(self.tmp, "found.json")
        fakehome.write(f, json.dumps([{"title": t, "class": c, "sources": s} for t, c, s, _ in cases]))
        out = self.mastery("gate", "kit:helper", "--file", f, "--run-dir", self.run_dir).stdout
        got = self.json(os.path.join("findings", "kit__helper.json"))
        final = {x["title"]: x["class"] for x in got["findings"]}
        self.assertEqual(final, {t: want for t, _, _, want in cases if want}, out)
        self.assertEqual({x["title"] for x in got["dropped"]}, {"nothing", "no-link"})
        self.assertEqual(got["findings"][0]["title"], "std")

    def test_allowed_terms_is_the_way_out(self):
        cfg = os.path.join(self.paths["data"], "config.json")
        with open(cfg, encoding="utf-8") as fh:
            before = fh.read()
        try:
            fakehome.write(cfg, json.dumps(dict(json.loads(before), mastery={"allowed_terms": ["acme-billing"]})))
            self.save(domain_terms=["acme billing"])
        finally:
            fakehome.write(cfg, before)

    def test_scorecard_row(self):
        self.save()
        self.mastery("confirm", "kit:helper")
        run("scorecard.py", [self.run_dir], self.env)
        rows = {r["key"]: r for r in self.json("scorecard.json")["rows"]}
        self.assertEqual(rows["mastery_profiles"]["value"], 1)

    def test_tool_boundaries(self):
        """The agent that searches the web reads no files; the one that reads files has no web."""
        def tools(name):
            with open(os.path.join(fakehome.ROOT, "agents", name + ".md"), encoding="utf-8") as fh:
                line = [l for l in fh.read().split("\n") if l.startswith("tools:")][0]
            return {t.strip() for t in line.split(":", 1)[1].split(",")}
        self.assertEqual(tools("domain-scout"), {"WebSearch", "WebFetch"})
        self.assertEqual(tools("content-analyst"), {"Read", "Grep", "Glob"})


class LedgerTest(Base):
    def test_life_cycle_menu_and_target(self):
        recs = [
            {"component": "demo-skill", "title": "Ask before pushing", "kind": "correctness", "impact": "high",
             "effort": "S", "door": "reversible", "complexity": "+", "plain_title": "Ask before every push",
             "plain_effect": "Nothing leaves your machine without a yes.", "plain_cost": "~10 min; easy to undo.",
             "plain_group": "security", "recommended": True},
            {"component": "kit:helper", "title": "Shorten description", "kind": "tokens", "impact": "düşük",
             "effort": "XS", "door": "reversible", "complexity": "-", "plain_title": "Make a description shorter",
             "plain_effect": "Every session loads a little less.", "plain_cost": "~2 min.", "plain_group": "hafiflet"},
        ]
        f = os.path.join(self.tmp, "recs.json")
        fakehome.write(f, json.dumps(recs))
        ids = run("ledger.py", ["add", "--run", self.run_id, "--file", f], self.env).stdout.split()
        self.assertEqual(len(ids), 2)

        menu = run("ledger.py", ["menu"], self.env).stdout
        self.assertLess(menu.index("Ask before every push"), menu.index("Make a description shorter"))

        run("ledger.py", ["set", ids[0], "approved"], self.env)
        run("ledger.py", ["set", ids[0], "applied", "--commit", "none"], self.env)
        t = run("ledger.py", ["target", ids[0], "skill:demo-skill:writes_without_approval", "--goal", "0",
                              "--baseline-run", self.run_id], self.env).stdout
        self.assertIn("baseline", t)
        check = run("ledger.py", ["check", self.run_id], self.env).stdout
        self.assertIn("not enough runs", check)

        run("ledger.py", ["set", ids[1], "rejected", "--reason", "not worth it"], self.env)
        shown = json.loads(run("ledger.py", ["show", "--component", "kit:helper", "--json"], self.env).stdout)
        self.assertEqual(shown[0]["status"], "rejected")

    def test_meta(self):
        run("ledger.py", ["meta", "last_scout_version", "2.9.0"], self.env)
        self.assertEqual(run("ledger.py", ["meta", "last_scout_version"], self.env).stdout.strip(), "2.9.0")


class MetricsExamsRetentionTest(Base):
    def test_metric(self):
        out = run("metrics.py", [self.run_dir, "skill:demo-skill:pushes_per_episode"], self.env).stdout.split()
        self.assertEqual(out, ["1.0", "2"])

    def test_metric_plugin_skill(self):
        # Plugin skills are stored as <plugin>__<name>.json; both the full and the bare name must find them.
        ep = {"start": "2026-01-01T00:00:00Z", "actions": {"git_push": 3}, "signals": []}
        with open(os.path.join(self.run_dir, "episodes", "kit__helper.json"), "w") as fh:
            json.dump([ep], fh)
        for name in ("skill:kit:helper:pushes_per_episode", "skill:helper:pushes_per_episode"):
            out = run("metrics.py", [self.run_dir, name], self.env).stdout.split()
            self.assertEqual(out, ["3.0", "1"], name)

    def test_exams_empty(self):
        run("exams.py", ["list"], self.env)

    def test_retention_dry_run_deletes_nothing(self):
        run("retention.py", [], self.env)
        self.assertTrue(os.path.isdir(os.path.join(self.run_dir, "episodes")))


if __name__ == "__main__":
    unittest.main()
