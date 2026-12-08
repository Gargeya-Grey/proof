"""Tests for tools/doctor.py. Each test builds a fake home folder; none reads the real one."""
import builtins
import contextlib
import hashlib
import io
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from toolload import load

doctor = load("doctor")

ROUTER = "# Work\n\nroute A\n"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def plugin(root, text=ROUTER):
    write(Path(root) / "skills" / "work" / "SKILL.md", text)
    return Path(root)


@contextlib.contextmanager
def denied(target):
    """Every read of `target` and of what is under it raises PermissionError. Patched, because
    chmod cannot take read access away on Windows or from root."""
    prefix = os.path.normcase(str(target))

    def guard(real):
        def call(path=".", *args, **kwargs):
            if isinstance(path, (str, os.PathLike)):
                text = os.path.normcase(os.fspath(path))
                if text == prefix or text.startswith(prefix + os.sep):
                    raise PermissionError(13, "Permission denied", text)
            return real(path, *args, **kwargs)
        return call

    with mock.patch.object(builtins, "open", guard(builtins.open)), \
            mock.patch.object(io, "open", guard(io.open)), \
            mock.patch.object(os, "stat", guard(os.stat)), \
            mock.patch.object(os, "listdir", guard(os.listdir)), \
            mock.patch.object(os, "scandir", guard(os.scandir)):
        yield


def transcript(home, name, base, age=0, stamp=None, extra=""):
    """A transcript line as Claude Code writes it: JSON with the base directory escaped."""
    entry = {"type": "user", "message": {"content": [
        {"type": "text", "text": f"Base directory for this skill: {base}\n\n# Work"}]}}
    if stamp:
        entry["timestamp"] = stamp
    line = json.dumps(entry) + ("\n" + extra if extra else "")
    p = Path(home) / ".claude" / "projects" / "proj" / f"{name}.jsonl"
    write(p, line + "\n")
    t = time.time() - age
    os.utime(p, (t, t))
    return p


class DoctorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.repo = self.base / "repo"
        plugin(self.repo / "plugins" / "proof")
        self.home = self.base / "home"

    def run_report(self):
        return doctor.report(self.home, self.repo)

    def test_names_the_copy_from_the_transcript_not_from_the_cache(self):
        live = plugin(self.base / "clone" / "plugins" / "proof")
        plugin(self.home / ".claude" / "plugins" / "cache" / "m" / "proof" / "0.1.0", "# Work\n\nold\n")
        transcript(self.home, "s1", str(live / "skills" / "work"))
        lines, code = self.run_report()
        self.assertIn(f"claude: loads {live}", lines[0])
        self.assertIn("same as this repository", lines[0])
        self.assertNotIn("cache", lines[0])

    def test_newest_transcript_wins(self):
        old = plugin(self.base / "old" / "plugins" / "proof", "# Work\n\nold\n")
        new = plugin(self.base / "new" / "plugins" / "proof")
        transcript(self.home, "a", str(old / "skills" / "work"), age=100)
        transcript(self.home, "b", str(new / "skills" / "work"))
        self.assertIn(str(new), self.run_report()[0][0])

    def test_a_different_router_fails_with_the_fix(self):
        other = plugin(self.base / "gh" / "plugins" / "proof", "# Work\n\nold\n")
        transcript(self.home, "s1", str(other / "skills" / "work"))
        lines, code = self.run_report()
        self.assertEqual(code, 1)
        self.assertIn("DIFFERS", lines[0])
        self.assertIn("claude plugin update", lines[0])

    def test_windows_escaped_path_is_read(self):
        live = plugin(self.base / "win" / "plugins" / "proof")
        transcript(self.home, "s1", str(live / "skills" / "work").replace("/", "\\"))
        self.assertIn("same as this repository", self.run_report()[0][0])

    def test_every_codex_copy_is_compared(self):
        """Codex does not record which version folder runs, so a stale folder is reported, not
        hidden behind the newest one (Codex review round 3)."""
        plugin(self.home / ".codex" / "plugins" / "cache" / "m" / "proof" / "0.5.0", "# Work\n\nold\n")
        plugin(self.home / ".codex" / "plugins" / "cache" / "m" / "proof" / "0.10.0")
        lines, code = self.run_report()
        codex = next(l for l in lines if l.startswith("codex:"))
        self.assertEqual(code, 1)
        self.assertIn(str(Path("proof") / "0.5.0") + ": plugin DIFFERS", codex)
        self.assertNotIn("0.10.0:", codex)
        self.assertIn("2 copies", codex)

    def test_codex_copies_that_all_match_pass(self):
        plugin(self.home / ".codex" / "plugins" / "cache" / "m" / "proof" / "local")
        plugin(self.home / ".codex" / "plugins" / "cache" / "m" / "proof" / "0.7.0")
        lines, code = self.run_report()
        self.assertEqual(code, 0)
        self.assertIn("same as this repository", next(l for l in lines if l.startswith("codex:")))

    def test_codex_stale_copy_fails(self):
        plugin(self.home / ".codex" / "plugins" / "cache" / "m" / "proof" / "0.6.0", "# Work\n\nold\n")
        lines, code = self.run_report()
        self.assertEqual(code, 1)
        self.assertIn("codex plugin add", next(l for l in lines if l.startswith("codex:")))

    def test_no_observed_install_cannot_certify_parity(self):
        lines, code = self.run_report()
        self.assertEqual(code, 1)
        self.assertTrue(lines[0].startswith("claude: no proof router load found"))
        self.assertTrue(any(l.startswith("codex: no installed proof copy") for l in lines))
        self.assertTrue(any(l.startswith("antigravity: no installed proof copy") for l in lines))

    def test_profile_drift_and_missing_enabled_marketplace_fail(self):
        self.antigravity()
        data = self.home / ".t3" / "userdata"
        profile = "named-profile"
        self.t3(**{profile: {"driver": "antigravity", "enabled": True}})
        lines, code = self.run_report()
        self.assertEqual(code, 1)
        self.assertTrue(any(profile in line and "missing" in line for line in lines))
        name = hashlib.sha256(profile.encode()).hexdigest()
        root = plugin(data / "providers" / "antigravity" / name / "config" / "plugins" / "proof")
        self.assertEqual(self.run_report()[1], 0)
        write(root / "hooks" / "hooks.json", "{}")
        self.assertEqual(self.run_report()[1], 1)
        self.t3(**{profile: {"driver": "antigravity", "enabled": False}})
        self.assertEqual(self.run_report()[1], 0)
        write(self.home / ".codex" / "config.toml", '[plugins."proof@missing"]\nenabled = true\n')
        self.assertEqual(self.run_report()[1], 1)

    def t3(self, overrides=None, **instances):
        """T3 settings. T3 turns an unlisted claudeAgent or codex profile on, so a test about another
        profile turns both off."""
        off = {name: {"driver": name, "enabled": False} for name in ("claudeAgent", "codex")}
        data = {"providerInstances": dict(off, **instances)}
        if overrides:
            data["projectSettingsOverrides"] = {"project-1": {"providerInstances": overrides}}
        self.t3_raw(data)

    def t3_raw(self, data):
        write(self.home / ".t3" / "userdata" / "settings.json", json.dumps(data))

    def default_claude(self, claude_home=None):
        """A Claude Code folder that is installed, enabled, recorded and loaded."""
        home = claude_home or self.home
        market = self.base / "default-market"
        live = plugin(market / "plugins" / "proof")
        self.registry("directory", market, self.base / "unused-cache", home=home)
        transcript(home, "loaded", str(live / "skills" / "work"))
        return live

    def default_codex(self, codex_dir=None):
        codex_dir = codex_dir or self.home / ".codex"
        write(codex_dir / "config.toml", '[plugins."proof@m"]\nenabled = true\n')
        return plugin(codex_dir / "plugins" / "cache" / "m" / "proof" / "1.0.0")

    def test_t3_settings_without_provider_instances_still_run_the_default_profiles(self):
        self.antigravity()
        self.t3_raw({})
        lines, code = self.run_report()
        self.assertEqual(code, 1, lines)
        self.assertTrue(any(l.startswith("t3/claudeAgent:") for l in lines), lines)
        self.assertTrue(any(l.startswith("t3/codex:") for l in lines), lines)
        self.default_claude()
        self.assertEqual(self.run_report()[1], 1, "codex has no copy yet")
        self.default_codex()
        lines, code = self.run_report()
        self.assertEqual(code, 0, lines)

    def test_t3_codex_profile_with_its_own_home_is_checked(self):
        self.antigravity()
        own = self.base / "own-codex"
        self.t3(local={"driver": "codex", "config": {"homePath": str(own)}})
        line = next(l for l in self.run_report()[0] if l.startswith("t3/local:"))
        self.assertIn("no installed proof copy", line)
        self.assertEqual(self.run_report()[1], 1)
        copy = plugin(own / "plugins" / "cache" / "m" / "proof" / "1.0.0")
        self.assertEqual(self.run_report()[1], 1, "a copy that config.toml does not enable is not verified")
        write(own / "config.toml", '[plugins."proof@m"]\nenabled = true\n')
        self.assertEqual(self.run_report()[1], 0)
        write(copy / "references" / "playbook.md", "old")
        self.assertEqual(self.run_report()[1], 1)
        self.t3(local={"driver": "codex", "enabled": False, "config": {"homePath": str(own)}})
        self.assertEqual(self.run_report()[1], 0)

    def test_t3_claude_profile_with_its_own_home_needs_a_load(self):
        self.antigravity()
        own = self.base / "own-claude"
        self.t3(work={"driver": "claudeAgent", "config": {"homePath": str(own / ".claude")}})
        self.assertEqual(self.run_report()[1], 1)
        market = self.base / "own-market"
        live = plugin(market / "plugins" / "proof")
        self.registry("directory", market, self.base / "unused-cache", home=own)
        self.assertEqual(self.run_report()[1], 1, "installed but never loaded")
        transcript(own, "s1", str(live / "skills" / "work"))
        lines, code = self.run_report()
        self.assertEqual(code, 0, lines)
        self.assertTrue(any(l.startswith("t3/work: loads") for l in lines), lines)

    def test_t3_profile_without_its_own_home_needs_the_default_folders(self):
        self.antigravity()
        self.t3(claudeAgent={"driver": "claudeAgent"}, codex={"driver": "codex"})
        self.assertEqual(self.run_report()[1], 1)
        self.default_claude()
        self.default_codex()
        lines, code = self.run_report()
        self.assertEqual(code, 0, lines)

    def test_t3_project_override_turns_a_profile_on(self):
        self.antigravity()
        own = self.base / "override-codex"
        off = {"driver": "codex", "enabled": False, "config": {"homePath": str(own)}}
        self.t3(extra=off)
        self.assertEqual(self.run_report()[1], 0)
        self.t3(overrides={"extra": {"enabled": False}}, extra=off)
        self.assertEqual(self.run_report()[1], 0)
        self.t3(overrides={"extra": {"enabled": True}}, extra=off)
        lines, code = self.run_report()
        self.assertEqual(code, 1, lines)
        self.assertTrue(any(l.startswith("t3/extra:") for l in lines), lines)

    def test_t3_antigravity_is_off_until_something_turns_it_on(self):
        self.antigravity()
        self.t3(agy={"driver": "antigravity"})
        self.assertEqual(self.run_report()[1], 0)
        self.t3(agy={"driver": "antigravity", "config": {"enabled": True}})
        self.assertEqual(self.run_report()[1], 1)
        self.t3(overrides={"antigravity": {"enabled": True}})
        self.assertEqual(self.run_report()[1], 1, "a project turns on the unlisted default instance")

    def test_t3_legacy_providers_settings_are_still_read(self):
        self.antigravity()
        own = self.base / "legacy-codex"
        self.t3_raw({"providers": {"codex": {"homePath": str(own)}, "claudeAgent": {"enabled": False}}})
        lines, code = self.run_report()
        self.assertEqual(code, 1, lines)
        self.assertTrue(any(l.startswith("t3/codex:") and str(own) in l for l in lines), lines)
        self.default_codex(own)
        lines, code = self.run_report()
        self.assertEqual(code, 0, lines)

    def test_t3_home_path_expands_a_tilde(self):
        self.antigravity()
        for text, folder in (("~", self.home), ("~/tilde-codex", self.home / "tilde-codex")):
            with self.subTest(text):
                self.t3(t={"driver": "codex", "config": {"homePath": text}})
                self.default_codex(folder)
                lines, code = self.run_report()
                self.assertEqual(code, 0, lines)

    def test_t3_folders_that_cannot_be_derived_are_unverified(self):
        self.antigravity()
        self.default_codex()
        cases = {
            "environment": {"driver": "codex", "environment": [{"name": "CODEX_HOME", "value": "/elsewhere"}]},
            "relative": {"driver": "codex", "config": {"homePath": "some/where"}},
        }
        for case, entry in cases.items():
            with self.subTest(case):
                self.t3(p=entry)
                lines, code = self.run_report()
                self.assertEqual(code, 1, lines)
                self.assertTrue(any(l.startswith("t3/p: unverified") for l in lines), lines)
                self.assertFalse(any("/elsewhere" in l for l in lines), "environment values stay private")

    def test_t3_codex_shadow_home_shares_the_plugins_of_the_main_home(self):
        self.antigravity()
        self.t3(p={"driver": "codex", "config": {"shadowHomePath": str(self.base / "shadow")}})
        self.assertEqual(self.run_report()[1], 1)
        self.default_codex()
        lines, code = self.run_report()
        self.assertEqual(code, 0, lines)

    def test_grok_cannot_be_verified(self):
        self.antigravity()
        self.t3(g={"driver": "grok"})
        lines, code = self.run_report()
        self.assertEqual(code, 1)
        self.assertTrue(any(l.startswith("grok:") and "unverified" in l for l in lines))
        self.t3(g={"driver": "grok", "enabled": False})
        self.assertEqual(self.run_report()[1], 0)
        (self.home / ".grok").mkdir()
        self.assertEqual(self.run_report()[1], 1)

    def registry(self, source, location, install, home=None):
        home = home or self.home
        plugins = home / ".claude" / "plugins"
        write(plugins / "installed_plugins.json",
              json.dumps({"plugins": {"proof@m": [{"installPath": str(install)}]}}))
        write(plugins / "known_marketplaces.json",
              json.dumps({"m": {"source": {"source": source}, "installLocation": str(location)}}))
        write(location / ".claude-plugin" / "marketplace.json",
              json.dumps({"plugins": [{"name": "proof", "source": "./plugins/proof"}]}))
        write(home / ".claude" / "settings.json", json.dumps({"enabledPlugins": {"proof@m": True}}))

    def flags(self, path, **markets):
        write(path, json.dumps({"enabledPlugins": {f"proof@{k}": v for k, v in markets.items()}}))

    def test_an_enabled_plugin_without_an_install_record_fails(self):
        live = plugin(self.base / "norecord" / "plugins" / "proof")
        transcript(self.home, "s1", str(live / "skills" / "work"))
        self.flags(self.home / ".claude" / "settings.json", m=True)
        lines, code = self.run_report()
        self.assertEqual(code, 1, lines)
        self.assertIn("claude: enabled proof@m has no install record", lines)

    def test_the_record_of_another_marketplace_does_not_count(self):
        market = self.base / "market-b"
        live = plugin(market / "plugins" / "proof")
        self.registry("directory", market, self.base / "unused-cache")
        transcript(self.home, "s1", str(live / "skills" / "work"))
        self.flags(self.home / ".claude" / "settings.json", a=True, m=False)
        lines, code = self.run_report()
        self.assertEqual(code, 1, lines)
        self.assertIn("claude: enabled proof@a has no install record", lines)

    def disabled_user_with_a_stale_record(self):
        live = plugin(self.base / "now3" / "plugins" / "proof")
        stale = plugin(self.base / "cache-old3", "# Work\n\nold\n")
        self.registry("github", self.base / "market3", stale)
        transcript(self.home, "s1", str(live / "skills" / "work"))
        self.flags(self.home / ".claude" / "settings.json", m=False)
        self.assertEqual(self.run_report()[1], 0)
        project = self.base / "a-project"
        project.mkdir()
        return project, stale

    def test_a_project_from_the_claude_state_file_can_enable_a_stale_record(self):
        project, _ = self.disabled_user_with_a_stale_record()
        write(self.home / ".claude.json", json.dumps({"projects": {str(project): {}}}))
        self.assertEqual(self.run_report()[1], 0)
        for name in ("settings.json", "settings.local.json"):
            with self.subTest(name):
                self.flags(project / ".claude" / name, m=True)
                lines, code = self.run_report()
                self.assertEqual(code, 1, lines)
                (project / ".claude" / name).unlink()

    def test_a_project_seen_in_a_transcript_can_enable_a_stale_record(self):
        project, _ = self.disabled_user_with_a_stale_record()
        self.flags(project / ".claude" / "settings.json", m=True)
        write(self.home / ".claude" / "projects" / "other" / "s.jsonl",
              json.dumps({"type": "user", "cwd": str(project)}) + "\n")
        self.assertEqual(self.run_report()[1], 1)

    def test_a_project_scoped_install_record_is_judged_by_its_project(self):
        project, stale = self.disabled_user_with_a_stale_record()
        write(self.home / ".claude" / "plugins" / "installed_plugins.json", json.dumps({"version": 2, "plugins": {
            "proof@m": [{"scope": "local", "projectPath": str(project), "installPath": str(stale)}]}}))
        self.assertEqual(self.run_report()[1], 0, "that project does not enable proof")
        self.flags(project / ".claude" / "settings.local.json", m=True)
        self.assertEqual(self.run_report()[1], 1)

    def test_project_settings_that_cannot_be_read_are_unverified(self):
        project, _ = self.disabled_user_with_a_stale_record()
        write(self.home / ".claude.json", json.dumps({"projects": {str(project): {}}}))
        self.flags(project / ".claude" / "settings.json", m=False)
        with denied(project / ".claude" / "settings.json"):
            lines, code = self.run_report()
        self.assertEqual(code, 1, lines)
        self.assertTrue(any("unverified" in l and str(project) in l for l in lines), lines)

    def test_a_version_1_install_record_is_still_read(self):
        stale = plugin(self.base / "cache-v1", "# Work\n\nold\n")
        self.registry("github", self.base / "market-v1", stale)
        write(self.home / ".claude" / "plugins" / "installed_plugins.json",
              json.dumps({"version": 1, "plugins": {"proof@m": {"installPath": str(stale)}}}))
        lines, code = self.run_report()
        self.assertEqual(code, 1, lines)
        self.assertTrue(any(str(stale) in l and "DIFFERS" in l for l in lines), lines)

    def test_a_marketplace_of_unknown_source_is_unverified(self):
        """The cached copy may be a leftover of a local-folder marketplace, so it is not judged."""
        market = self.base / "market4"
        live = plugin(market / "plugins" / "proof")
        cache = plugin(self.base / "cache-same")
        self.registry("github", market, cache)
        transcript(self.home, "s1", str(live / "skills" / "work"))
        self.assertEqual(self.run_report()[1], 0)
        known = self.home / ".claude" / "plugins" / "known_marketplaces.json"
        for case, text in (("no entry", "{}"), ("new kind", '{"m": {"source": {"source": "future"}}}'), ("no file", None)):
            with self.subTest(case):
                if text is None:
                    known.unlink()
                else:
                    write(known, text)
                lines, code = self.run_report()
                self.assertEqual(code, 1, lines)
                self.assertTrue(any("proof@m" in l and "unverified" in l for l in lines), lines)

    def test_a_directory_marketplace_that_no_longer_lists_proof_fails(self):
        market = self.base / "market5"
        live = plugin(market / "plugins" / "proof")
        self.registry("directory", market, self.base / "unused-cache")
        transcript(self.home, "s1", str(live / "skills" / "work"))
        write(market / ".claude-plugin" / "marketplace.json", json.dumps({"plugins": []}))
        self.assertEqual(self.run_report()[1], 1)

    def test_a_directory_marketplace_is_judged_by_its_folder_not_the_cache(self):
        """A local-folder marketplace loads in place and leaves an old cache behind (DECISIONS.md D10)."""
        market = self.base / "market"
        live = plugin(market / "plugins" / "proof")
        stale = plugin(self.base / "cache-old", "# Work\n\nold\n")
        self.registry("directory", market, stale)
        transcript(self.home, "s1", str(live / "skills" / "work"))
        lines, code = self.run_report()
        self.assertEqual(code, 0, lines)
        write(live / "hooks" / "hooks.json", "{}")
        self.assertEqual(self.run_report()[1], 1)

    def test_a_github_marketplace_is_judged_by_its_installed_copy(self):
        live = plugin(self.base / "now" / "plugins" / "proof")
        stale = plugin(self.base / "cache-old2", "# Work\n\nold\n")
        self.registry("github", self.base / "market2", stale)
        transcript(self.home, "s1", str(live / "skills" / "work"))
        self.assertEqual(self.run_report()[1], 1)
        write(self.home / ".claude" / "settings.json", json.dumps({"enabledPlugins": {"proof@m": False}}))
        self.assertEqual(self.run_report()[1], 0, "a disabled plugin's installed copy is not a failure")

    def antigravity(self, text=ROUTER):
        return plugin(self.home / ".gemini" / "config" / "plugins" / "proof", text)

    def test_antigravity_copy_that_matches_passes(self):
        copy = self.antigravity()
        lines, code = self.run_report()
        self.assertEqual(code, 0)
        line = next(l for l in lines if l.startswith("antigravity:"))
        self.assertIn(f"runs {copy}", line)
        self.assertIn("same as this repository", line)

    def test_antigravity_stale_copy_fails_with_the_fix(self):
        """A stale copy left by an older `agy plugin install` must fail, not pass silently
        (Codex review, 2026-11-20)."""
        self.antigravity("# Work\n\nold\n")
        lines, code = self.run_report()
        self.assertEqual(code, 1)
        line = next(l for l in lines if l.startswith("antigravity:"))
        self.assertIn("plugin DIFFERS", line)
        self.assertIn("agy plugin install", line)

    def test_dependencies_the_watcher_installs_are_not_drift(self):
        """watch-pr/watch-pr runs bootstrap.ts, which installs into the installed copy."""
        copy = self.antigravity()
        write(copy / doctor.GENERATED / "commander" / "package.json", "{}")
        write(copy / doctor.GENERATED / ".poteto-mode-tools-install-key", "key\n")
        lines, code = self.run_report()
        self.assertEqual(code, 0, lines)
        write(copy / "node_modules" / "extra.js", "x")
        self.assertEqual(self.run_report()[1], 1, "only the folder the watcher writes is skipped")

    def test_the_generated_folder_follows_the_published_layout(self):
        scripts = doctor.ROOT / "plugins" / "proof" / doctor.GENERATED.parent
        self.assertEqual(doctor.GENERATED.name, "node_modules")
        self.assertTrue((scripts / "bootstrap.ts").is_file())

    def test_an_unreadable_file_or_folder_is_unverified_and_the_rest_is_still_reported(self):
        antigravity = self.antigravity()
        codex = self.default_codex()
        write(codex / "hooks" / "hooks.json", "{}")
        write(self.repo / "plugins" / "proof" / "hooks" / "hooks.json", "{}")
        write(antigravity / "hooks" / "hooks.json", "{}")
        extra = antigravity / "added-later"
        extra.mkdir()
        self.assertEqual(self.run_report()[1], 0)
        cases = {
            "a file": (codex / "hooks" / "hooks.json", "codex:"),
            "the router": (codex / "skills" / "work" / "SKILL.md", "codex:"),
            "the codex cache": (self.home / ".codex" / "plugins" / "cache", "codex:"),
            "a folder inside a copy": (extra, "antigravity:"),
            "a whole copy": (antigravity, "antigravity:"),
        }
        for case, (target, label) in cases.items():
            with self.subTest(case):
                with denied(target):
                    lines, code = self.run_report()
                self.assertEqual(code, 1, lines)
                self.assertTrue(any(l.startswith(label) and "cannot be read" in l for l in lines), lines)
                self.assertTrue(any(l.startswith("grok:") for l in lines), lines)

    def test_host_settings_that_cannot_be_read_are_unverified(self):
        self.antigravity()
        self.default_claude()
        self.default_codex()
        self.t3_raw({})
        self.assertEqual(self.run_report()[1], 0)
        for target in (self.home / ".claude" / "settings.json", self.home / ".claude" / "projects",
                       self.home / ".claude" / "plugins" / "installed_plugins.json",
                       self.home / ".codex" / "config.toml", self.home / ".t3" / "userdata"):
            with self.subTest(target.name):
                with denied(target):
                    lines, code = self.run_report()
                self.assertEqual(code, 1, lines)

    @unittest.skipIf(os.name == "nt" or getattr(os, "geteuid", lambda: 0)() == 0,
                     "needs a system where chmod can take read access away")
    def test_a_real_permission_error_is_reported(self):
        target = self.antigravity() / "skills" / "work" / "SKILL.md"
        target.chmod(0)
        self.addCleanup(target.chmod, 0o600)
        lines, code = self.run_report()
        self.assertEqual(code, 1, lines)
        self.assertTrue(any(l.startswith("antigravity:") and "cannot be read" in l for l in lines), lines)

    def test_a_grok_folder_that_cannot_be_read_still_counts(self):
        self.antigravity()
        (self.home / ".grok").mkdir()
        with denied(self.home / ".grok"):
            lines, code = self.run_report()
        self.assertEqual(code, 1, lines)

    def test_a_codex_config_that_is_not_text_or_shape_does_not_abort(self):
        self.antigravity()
        self.default_codex()
        self.t3(p={"driver": "codex"})
        config = self.home / ".codex" / "config.toml"
        config.write_bytes(b"\xff\xfe not utf-8")
        lines, code = self.run_report()
        self.assertEqual(code, 1, lines)
        self.assertTrue(any(l.startswith("t3/p:") and "unverified" in l for l in lines), lines)

    def test_a_t3_codex_config_that_cannot_be_read_is_called_unverified(self):
        self.antigravity()
        own = self.base / "locked-codex"
        self.default_codex(own)
        self.t3(p={"driver": "codex", "config": {"homePath": str(own)}})
        with denied(own / "config.toml"):
            lines, code = self.run_report()
        self.assertEqual(code, 1, lines)
        self.assertTrue(any(l.startswith("t3/p:") and "cannot be read" in l for l in lines), lines)

    def test_a_project_is_found_when_its_newest_transcript_names_no_folder(self):
        project, _ = self.disabled_user_with_a_stale_record()
        self.flags(project / ".claude" / "settings.json", m=True)
        folder = self.home / ".claude" / "projects" / "other"
        write(folder / "old.jsonl", json.dumps({"type": "user", "cwd": str(project)}) + "\n")
        write(folder / "new.jsonl", json.dumps({"type": "summary"}) + "\n")
        os.utime(folder / "old.jsonl", (time.time() - 100, time.time() - 100))
        self.assertEqual(self.run_report()[1], 1)

    def test_codex_enable_with_a_trailing_comment_counts(self):
        self.antigravity()
        write(self.home / ".codex" / "config.toml", '[plugins."proof@gone"] # mine\nenabled = true # yes\n')
        self.assertEqual(self.run_report()[1], 1)

    def test_crlf_router_counts_as_the_same(self):
        live = plugin(self.base / "crlf" / "plugins" / "proof")
        (live / "skills" / "work" / "SKILL.md").write_bytes(ROUTER.replace("\n", "\r\n").encode("utf-8"))
        transcript(self.home, "s1", str(live / "skills" / "work"))
        self.assertIn("same as this repository", self.run_report()[0][0])


    def test_the_latest_load_event_wins_over_the_latest_written_file(self):
        old = plugin(self.base / "old2" / "plugins" / "proof", "# Work\n\nold\n")
        new = plugin(self.base / "new2" / "plugins" / "proof")
        # The old session loaded first but wrote its transcript last (it is still running).
        transcript(self.home, "still-running", str(old / "skills" / "work"), age=0,
                   stamp="2026-11-01T10:00:00.000Z", extra='{"type": "assistant"}')
        transcript(self.home, "newer-load", str(new / "skills" / "work"), age=100,
                   stamp="2026-11-07T10:00:00.000Z")
        self.assertIn(str(new), self.run_report()[0][0])

    def test_unc_path_keeps_its_prefix(self):
        self.assertEqual(doctor._clean(r"\\\\server\\share\\proof\\skills\\work"),
                         "//server/share/proof/skills/work")
        self.assertEqual(doctor._clean(r"C:\\x\\\\y"), "C:/x/y")

    def test_a_quoted_load_line_is_not_a_load(self):
        real = plugin(self.base / "real" / "plugins" / "proof")
        quoted = plugin(self.base / "quoted" / "plugins" / "proof", "# Work\n\nold\n")
        transcript(self.home, "s1", str(real / "skills" / "work"), age=50, stamp="2026-11-01T10:00:00.000Z")
        quote = json.dumps({"type": "user", "timestamp": "2026-11-07T10:00:00.000Z", "message": {"content": [
            {"type": "tool_result", "content": f"Base directory for this skill: {quoted / 'skills' / 'work'}"}]}})
        write(self.home / ".claude" / "projects" / "proj" / "s2.jsonl", quote + "\n")
        self.assertIn(str(real), self.run_report()[0][0])

    def test_claude_disabled_plugin_is_noted(self):
        """A user-level disable is noted, not trusted: a project's settings may enable it."""
        other = plugin(self.base / "gh2" / "plugins" / "proof", "# Work\n\nold\n")
        transcript(self.home, "s1", str(other / "skills" / "work"))
        write(self.home / ".claude" / "settings.json", json.dumps({"enabledPlugins": {"proof@m": False}}))
        line = self.run_report()[0][0]
        self.assertIn("disables proof", line)
        self.assertIn("a project's settings", line)

    def test_claude_line_says_when_the_load_was_seen(self):
        live = plugin(self.base / "seen" / "plugins" / "proof")
        transcript(self.home, "s1", str(live / "skills" / "work"), stamp="2026-11-07T10:00:00.000Z")
        write(self.home / ".claude" / "settings.json", json.dumps({"enabledPlugins": {"proof@m": True}}))
        line = self.run_report()[0][0]
        self.assertIn("last load seen 2026-11-07T10:00:00.000Z", line)
        self.assertNotIn("may be history", line)

    def test_release_sorts_above_its_prerelease(self):
        key = doctor._version_key
        self.assertGreater(key("0.7.0"), key("0.7.0-rc.1"))
        self.assertGreater(key("0.7.0-rc.2"), key("0.7.0-rc.1"))
        self.assertGreater(key("0.10.0"), key("0.9.0"))
        self.assertGreater(key("0.1.0"), key("local"))

    def codex_config(self, text):
        write(self.home / ".codex" / "config.toml", text)

    def test_codex_user_disable_is_noted_not_trusted(self):
        plugin(self.home / ".codex" / "plugins" / "cache" / "m" / "proof" / "0.6.0", "# Work\n\nold\n")
        self.codex_config('[plugins."proof@m"]\nenabled = false\n')
        codex = next(l for l in self.run_report()[0] if l.startswith("codex:"))
        self.assertIn("a project's .codex/config.toml may", codex)
        self.assertIn("DIFFERS", codex)

    def test_codex_copy_the_user_config_skips_is_still_compared(self):
        """A trusted project's .codex/config.toml can enable another marketplace, so a stale copy
        in a marketplace the user config does not enable still fails (Codex review round 4)."""
        plugin(self.home / ".codex" / "plugins" / "cache" / "a" / "proof" / "0.9.0", "# Work\n\nold\n")
        plugin(self.home / ".codex" / "plugins" / "cache" / "b" / "proof" / "0.1.0")
        self.codex_config('[plugins."proof@b"]\nenabled = true\n')
        lines, code = self.run_report()
        codex = next(l for l in lines if l.startswith("codex:"))
        self.assertEqual(code, 1)
        self.assertIn(str(Path("a") / "proof" / "0.9.0") + ": plugin DIFFERS", codex)
        self.assertIn("the user config.toml enables proof@b", codex)
        self.assertNotIn(str(Path("b") / "proof" / "0.1.0") + ":", codex)

    def test_codex_local_copy_is_compared_too(self):
        plugin(self.home / ".codex" / "plugins" / "cache" / "m" / "proof" / "local", "# Work\n\nold\n")
        plugin(self.home / ".codex" / "plugins" / "cache" / "m" / "proof" / "0.7.0")
        codex = next(l for l in self.run_report()[0] if l.startswith("codex:"))
        self.assertIn(str(Path("proof") / "local") + ": plugin DIFFERS", codex)

    def test_host_folders_follow_the_hosts_environment(self):
        claude, codex = self.base / "cfg-claude", self.base / "cfg-codex"
        saved = {k: os.environ.get(k) for k in ("CLAUDE_CONFIG_DIR", "CODEX_HOME")}
        try:
            os.environ["CLAUDE_CONFIG_DIR"], os.environ["CODEX_HOME"] = str(claude), str(codex)
            self.assertEqual(doctor.host_dirs(None), (claude, codex))
            self.assertEqual(doctor.host_dirs(self.home), (self.home / ".claude", self.home / ".codex"))
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
