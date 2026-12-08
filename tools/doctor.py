#!/usr/bin/env python3
"""Report which copy of proof each host on this machine really loads. Never runs git; reads only.

  python -I tools/doctor.py [--home DIR] [--repo DIR]

A cache folder is not proof of what a host loads (DECISIONS.md D10: on 7 Nov a 0.6.0 cache was
taken for the live copy, while Claude Code loaded the repository in place). So each line comes from
the host's own record:

- Claude Code: the latest "Base directory for this skill: ...work" load event (by its timestamp) in
  ~/.claude/projects transcripts, the folder the host printed when it loaded the router.
- Codex: every installed copy under <codex home>/plugins/cache/<marketplace>/proof/<version>/
  (`local` for a local plugin), narrowed to the marketplace that config.toml enables. Codex does
  not record which version folder runs, so each copy is compared.
- Antigravity: the copy that `agy plugin install` writes to ~/.gemini/config/plugins/proof/, the
  folder Antigravity loads global plugins from. A workspace's .agents/plugins is not checked.

The host folders are CLAUDE_CONFIG_DIR and CODEX_HOME when set, as the hosts read them, else
~/.claude and ~/.codex.

Compare the whole installed plugin, including manifests, hooks and playbooks, after normalizing line
endings. The one folder a host writes into a copy (GENERATED, the watcher's dependencies) is skipped.

Claude Code's install record is checked for each proof@<marketplace> key. Its payload is the
marketplace folder for a local-folder marketplace (it loads in place), the cached copy for a remote
one, and unverified for a marketplace whose source is not recorded or not known. A key counts as
enabled when the user settings or the settings of a project enable it. The projects are those the
install record, .claude.json and the transcripts name. A user-level disable with no such project is
noted, not failed.

T3 Code (~/.t3/userdata/settings.json, or the older `providers` block): every profile that is on
globally or in a project override, including the claudeAgent and codex profiles T3 turns on when the
file does not list them. An Antigravity profile has its own copy. A Claude Code or Codex profile runs
on its homePath, else the default folder, and that folder must enable proof and match. A folder set
through a profile's environment variables, or by a relative path, is unverified.

Grok keeps no record this tool can read, so a Grok on this machine, or an enabled T3 Grok profile, is
unverified. Exit 1 on drift, on a missing configured installation, on anything that cannot be read or
verified, or when no installation could be checked.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROUTER_REL = Path("skills") / "work" / "SKILL.md"
LOAD_PREFIX = "Base directory for this skill: "
SCAN_FILES = 200  # newest transcripts read; enough to find a recent load, cheap to run
CWD_LINES = 50  # lines read from a project's newest transcript to learn the project folder
# poteto-mode/scripts/bootstrap.ts runs `bun install` beside itself, inside the installed copy.
GENERATED = Path("references") / "pstack" / "skills" / "poteto-mode" / "scripts" / "node_modules"
REMOTE_SOURCES = ("github", "git", "url", "npm")  # these run the cached copy
T3_DEFAULTS = ("claudeAgent", "codex", "antigravity")  # instances T3 adds when the file lists none
T3_OFF_BY_DEFAULT = ("antigravity",)
HOME_VARIABLE = {"claudeAgent": "CLAUDE_CONFIG_DIR", "codex": "CODEX_HOME"}
# What reading a host's own files can raise: no access, bad text, or a shape this tool does not know.
BAD = (OSError, ValueError, KeyError, TypeError, AttributeError)


def exists(path):
    """Whether the path is there. Only "no such file" is False: a path that cannot be read raises,
    so it is never taken for a missing one."""
    try:
        os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def list_dir(path):
    """The sorted entry names, or [] when there is no such folder. Raises when it cannot be read."""
    try:
        return sorted(os.listdir(path))
    except (FileNotFoundError, NotADirectoryError):
        return []


def read_json(path):
    """The parsed file, or None when there is no such file. Raises when it cannot be read or parsed."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, NotADirectoryError):
        return None


def plugin_digest(plugin_root):
    """The digest of a plugin tree, or None when it holds no router. Raises OSError when a part of
    it cannot be read."""
    root = Path(plugin_root)
    if not exists(root / ROUTER_REL):
        return None

    def fail(error):
        raise error

    files = []
    for folder, names, filenames in os.walk(root, onerror=fail):
        relative = Path(folder).relative_to(root)
        names[:] = [n for n in names if n not in (".git", "__pycache__") and relative / n != GENERATED]
        files += [(relative / n).as_posix() for n in filenames
                  if n not in (".DS_Store", ".git") and not n.endswith(".pyc")]
    digest = hashlib.sha256()
    for name in sorted(files):
        if not exists(root / name):  # a link to nothing
            continue
        with open(root / name, "rb") as f:
            data = f.read().replace(b"\r\n", b"\n")
        digest.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    return digest.hexdigest()


def plugin_state(root, want):
    """"same", "differs", "missing" (no router there) or "unreadable"."""
    try:
        have = plugin_digest(root)
    except OSError:
        return "unreadable"
    return "missing" if have is None else "same" if have == want else "differs"


def t3_enabled(entry):
    """T3's resolveProviderInstanceEnabled: either `enabled` flag set to false turns it off."""
    own, config = entry.get("enabled"), (entry.get("config") or {}).get("enabled")
    if own is False or config is False:
        return False
    if own is not None or config is not None:
        return True
    return entry.get("driver") not in T3_OFF_BY_DEFAULT


def t3_instances(settings):
    """The profiles T3 builds from its settings, as its own code does: the listed ones, the older
    `providers` block for a driver that has none, then the default instances."""
    instances = dict(settings.get("providerInstances") or {})
    for driver, old in (settings.get("providers") or {}).items():
        config = {k: v for k, v in old.items() if k != "enabled"}
        if driver not in instances:
            instances[driver] = {"driver": driver, "config": config}
            if "enabled" in old:
                instances[driver]["enabled"] = old["enabled"]
        elif instances[driver].get("config") is None and instances[driver].get("driver") == driver:
            instances[driver] = dict(instances[driver], config=config)
    for driver in T3_DEFAULTS:
        instances.setdefault(driver, {"driver": driver})
    return instances


def t3_home(user, entry):
    """(folder, why it is unknown) for a Claude Code or Codex profile. (None, None) means the
    default folder of the host."""
    config, driver = entry.get("config") or {}, entry["driver"]
    home = (config.get("homePath") or "").strip()
    if not home:
        if driver == "codex" and (config.get("shadowHomePath") or "").strip():
            return user / ".codex", None  # the shadow home links its plugins and config to this one
        variable = HOME_VARIABLE[driver]
        if any(v.get("name") == variable for v in entry.get("environment") or []):
            return None, f"it sets {variable} in its environment, which is not followed"
        return None, None
    if home == "~":
        return user, None
    if home.startswith(("~/", "~\\")):
        return user / home[2:], None
    if not Path(home).is_absolute():
        return None, "its homePath is relative to the folder T3 runs in"
    return Path(home), None


def t3_profiles(user):
    """(name, driver, folder, why unknown) for each T3 profile that is on, globally or in a project."""
    data = user / ".t3" / "userdata"
    if not exists(data):
        return []
    settings = read_json(data / "settings.json") or {}
    instances = t3_instances(settings)
    overridden = {name
                  for project in (settings.get("projectSettingsOverrides") or {}).values()
                  for name, value in ((project or {}).get("providerInstances") or {}).items()
                  if (value or {}).get("enabled") is True}
    found = []
    for name, entry in instances.items():
        if not (t3_enabled(entry) or name in overridden):
            continue
        driver = entry.get("driver")
        if driver == "antigravity":
            found.append((name, driver, data / "providers" / "antigravity"
                          / hashlib.sha256(name.encode()).hexdigest() / "config" / "plugins" / "proof", None))
        elif driver in HOME_VARIABLE:
            folder, unknown = t3_home(user, entry)
            found.append((name, driver, folder, unknown))
        elif driver == "grok":
            found.append((name, driver, None, None))
    return found


def _clean(path_text, escaped=True):
    """A path from a transcript line, as a real path (escaped: still JSON-escaped). A UNC prefix
    (\\\\server\\share) keeps its two leading separators; every other run of separators becomes one slash."""
    s = path_text.replace("\\\\", "\\") if escaped else path_text
    unc = re.match(r"^[\\/]{2}(?=[^\\/])", s) is not None
    s = re.sub(r"[\\/]+", "/", s)
    return "/" + s if unc else s


def _skill_loads(line):
    """(router path, timestamp) for each real skill load a transcript line records: a user entry
    whose text block starts with the load line. A quote of it in a tool call or result is not a load."""
    if LOAD_PREFIX not in line:
        return []
    try:
        entry = json.loads(line)
    except ValueError:
        return []
    if not isinstance(entry, dict) or entry.get("type") != "user":
        return []
    content = (entry.get("message") or {}).get("content")
    if not isinstance(content, list):
        return []
    found = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            text = block.get("text") or ""
            if text.startswith(LOAD_PREFIX):
                path = text[len(LOAD_PREFIX):].splitlines()[0].strip() if len(text) > len(LOAD_PREFIX) else ""
                if re.search(r"[\\/]work$", path):
                    found.append((_clean(path, escaped=False), entry.get("timestamp") or ""))
    return found


def proof_flags(settings):
    """{proof@<marketplace>: enabled} from a Claude Code settings file, {} when there is none.
    Raises when it cannot be read."""
    data = read_json(settings)
    if data is None:
        return {}
    return {k: v is not False for k, v in (data.get("enabledPlugins") or {}).items()
            if k.startswith("proof@")}


def claude_transcripts(claude_dir):
    """(modified time, transcript) for every transcript, newest first."""
    projects = Path(claude_dir) / "projects"
    files = []
    for folder in list_dir(projects):
        for name in list_dir(projects / folder):
            if name.endswith(".jsonl"):
                try:
                    files.append((os.stat(projects / folder / name).st_mtime, projects / folder / name))
                except FileNotFoundError:
                    continue
    return sorted(files, reverse=True)


def claude_loaded_root(claude_dir):
    """(plugin root, transcript, timestamp) of the newest proof router load that Claude Code
    recorded, or None. Newest means the latest load event (its timestamp), not the latest-written
    transcript: an old session that is still running writes its transcript last but loaded long ago."""
    best = None  # (timestamp text, file mtime, path, transcript)
    for mtime, p in claude_transcripts(claude_dir)[:SCAN_FILES]:
        try:
            with open(p, encoding="utf-8", errors="ignore") as f:
                for line in f:
                    for path, stamp in _skill_loads(line):
                        if "proof" in path:
                            # ISO 8601 UTC stamps sort as text; a load without one sorts first.
                            key = (stamp, mtime)
                            if best is None or key >= best[0]:
                                best = (key, path, p)
        except FileNotFoundError:
            continue
    if best is None:
        return None
    return Path(best[1]).parent.parent, best[2], best[0][0]  # .../skills/work -> plugin root


def transcript_cwd(transcript):
    """The working folder the first lines of a transcript name, or None."""
    try:
        with open(transcript, encoding="utf-8", errors="ignore") as f:
            for _, line in zip(range(CWD_LINES), f):
                if '"cwd"' in line:
                    try:
                        cwd = json.loads(line).get("cwd")
                    except (ValueError, AttributeError):
                        continue
                    if cwd:
                        return cwd
    except FileNotFoundError:
        pass
    return None


def claude_projects(claude_dir, user):
    """The project folders this Claude Code folder has run in: the keys of .claude.json, and the
    working folder that each transcript folder's newest transcript with one names."""
    found = set()
    states = [Path(claude_dir) / ".claude.json"]
    if Path(claude_dir) == user / ".claude":
        states.append(user / ".claude.json")
    for state in states:
        found.update((read_json(state) or {}).get("projects") or {})
    named = set()  # transcript folders whose project is known
    for _, transcript in claude_transcripts(claude_dir):
        if transcript.parent not in named:
            cwd = transcript_cwd(transcript)
            if cwd:
                found.add(cwd)
                named.add(transcript.parent)
    return found


SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")


def _version_key(name):
    """Sort key for a version folder name, by SemVer 2.0.0 precedence: `0.10.0` > `0.9.0`, and a
    release > its prereleases (`0.7.0` > `0.7.0-rc.1`). A name that is not SemVer (`local`) sorts
    below every version, so the comparison never fails."""
    m = SEMVER_RE.match(name)
    if not m:
        return (0, name)
    pre = m.group(4)
    if pre is None:
        tail = (1,)
    else:
        tail = (0,) + tuple((0, int(x), "") if x.isdigit() else (1, 0, x) for x in pre.split("."))
    return (1, int(m.group(1)), int(m.group(2)), int(m.group(3))) + tail


def codex_enabled(codex_dir):
    """Marketplace names whose proof plugin Codex has enabled, from ~/.codex/config.toml
    ([plugins."proof@<marketplace>"] enabled = true). None when the file cannot be read."""
    path = Path(codex_dir) / "config.toml"
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except (OSError, ValueError):
        return None
    try:
        import tomllib  # Python 3.11+
        plugins = tomllib.loads(text).get("plugins", {})
        return {k.split("@", 1)[1] for k, v in plugins.items()
                if k.startswith("proof@") and isinstance(v, dict) and v.get("enabled") is True}
    except ImportError:
        found = set()
        for m in re.finditer(r'(?ms)^\[plugins\."proof@([^"]+)"\][ \t]*(?:#[^\n]*)?$(.*?)(?=^\[|\Z)', text):
            if re.search(r"(?m)^\s*enabled\s*=\s*true[ \t]*(?:#.*)?$", m.group(2)):
                found.add(m.group(1))
        return found
    except (ValueError, AttributeError):
        return None


def codex_copies(codex_dir):
    """(copies, notes) for the proof copies Codex may run. Codex keeps installed files in
    cache/<marketplace>/proof/<version>/ (`local` for a local plugin) and records the enabled plugin
    in config.toml, but not which version folder runs. So every candidate is returned, and the
    caller compares each one; nothing is guessed from folder names. Raises OSError when the cache
    cannot be read."""
    cache = Path(codex_dir) / "plugins" / "cache"
    roots = []
    for market in list_dir(cache):
        for version in list_dir(cache / market / "proof"):
            root = cache / market / "proof" / version
            if exists(root / ROUTER_REL):
                roots.append(root)
    roots.sort(key=lambda p: (p.parent.parent.name, _version_key(p.name)), reverse=True)
    enabled = codex_enabled(codex_dir)
    notes = []
    if enabled is None:
        notes.append("config.toml not read, so the enabled state is not checked")
    elif enabled:
        # Every copy is kept: a trusted project's .codex/config.toml can enable another marketplace
        # than the user config does, and that file is not read here.
        notes.append("the user config.toml enables " + ", ".join("proof@" + m for m in sorted(enabled))
                     + "; a project's .codex/config.toml may enable another, so no copy is skipped")
    elif roots:
        notes.append("the user config.toml does not enable proof; a project's .codex/config.toml may (not checked)")
    return roots, notes


def host_dirs(home=None):
    """(Claude Code folder, Codex folder). With a home folder (tests, --home): its .claude and
    .codex. Without one: CLAUDE_CONFIG_DIR and CODEX_HOME when set, as the hosts themselves read
    them, else ~/.claude and ~/.codex."""
    if home is not None:
        return Path(home) / ".claude", Path(home) / ".codex"
    user = Path(os.path.expanduser("~"))
    claude = os.environ.get("CLAUDE_CONFIG_DIR") or str(user / ".claude")
    codex = os.environ.get("CODEX_HOME") or str(user / ".codex")
    return Path(claude), Path(codex)


def antigravity_copy(home=None):
    """The global Antigravity copy (<home>/.gemini/config/plugins/proof), or None."""
    user = Path(home) if home is not None else Path(os.path.expanduser("~"))
    root = user / ".gemini" / "config" / "plugins" / "proof"
    return root if exists(root) else None


def marketplace_roots(markets, name, rows):
    """[(payload folder, install row or None)] for one marketplace, [] when its folder no longer
    lists proof, or None when its source is not recorded or not one this tool knows."""
    market = markets.get(name) or {}
    kind = (market.get("source") or {}).get("source")
    if kind in REMOTE_SOURCES:
        return [(Path(row["installPath"]), row) for row in rows]
    if kind != "directory":
        return None
    folder = Path(market["installLocation"])
    listed = read_json(folder / ".claude-plugin" / "marketplace.json") or {}
    return [(folder / item["source"], None) for item in listed.get("plugins", []) if item["name"] == "proof"]


def claude_records(claude_dir, user, want, label):
    """(lines, exit code, whether anything enables proof) from the settings and the install record."""
    lines, code = [], 0
    settings = proof_flags(claude_dir / "settings.json")
    plugins = claude_dir / "plugins"
    registry = (read_json(plugins / "installed_plugins.json") or {"plugins": {}})["plugins"]
    records = {key: rows if isinstance(rows, list) else [rows]  # version 1 holds one object per key
               for key, rows in registry.items() if key.startswith("proof@")}

    projects = claude_projects(claude_dir, user)
    projects.update(row["projectPath"] for rows in records.values() for row in rows if row.get("projectPath"))
    flags = {}  # project folder -> its effective proof flags
    for project in sorted(projects):
        try:
            own = dict(settings)
            for name in ("settings.json", "settings.local.json"):
                own.update(proof_flags(Path(project) / ".claude" / name))
            flags[project] = own
        except BAD:
            lines.append(f"{label}: unverified: cannot read the settings of project {project}")
            code = 1
    enabled = {key for own in [settings, *flags.values()] for key, on in own.items() if on}

    markets = read_json(plugins / "known_marketplaces.json") or {}
    for key in sorted(enabled | set(records)):
        rows = records.get(key)
        if not rows:
            if key in enabled:
                lines.append(f"{label}: enabled {key} has no install record")
                code = 1
            continue
        off = settings.get(key) is False and key not in enabled
        roots = marketplace_roots(markets, key.split("@", 1)[1], rows)
        if not roots:
            why = ("unverified: the source of its marketplace is not recorded or not known" if roots is None
                   else "its marketplace folder no longer lists proof")
            lines.append(f"{label} install record: {key} {why}")
            code = code if off else 1
            continue
        for root, row in roots:
            state = plugin_state(root, want)
            word = {"same": "matches", "differs": "DIFFERS", "missing": "is missing",
                    "unreadable": "cannot be read"}[state]
            lines.append(f"{label} install record: {root} {word}")
            project = row.get("projectPath") if row else None
            active = flags.get(project, {}).get(key) is not False if project else not off
            if state != "same" and active:
                code = 1
    return lines, code, bool(enabled)


def claude_report(claude_dir, want, user, label="claude"):
    """(lines, exit code, why a T3 profile on this folder is not verified or None, whether a router
    load was recorded)."""
    lines, code = [], 0
    claude_dir = Path(claude_dir)
    try:
        records, record_code, enabled = claude_records(claude_dir, user, want, label)
    except BAD:
        records = [f"{label}: unverified: the settings, projects or install record under {claude_dir} "
                   "cannot be read"]
        record_code, enabled = 1, False
    try:
        claude = claude_loaded_root(claude_dir)
        user_flags = proof_flags(claude_dir / "settings.json")
    except BAD:
        lines.append(f"{label}: unverified: the transcripts or settings.json under {claude_dir} cannot be read")
        return lines + records, 1, "its files cannot be read", False

    user_enabled = any(user_flags.values()) if user_flags else None
    if claude is None:
        if user_enabled:
            code = 1
        state = " (proof is not enabled in its settings.json)" if user_enabled is False else ""
        lines.append(f"{label}: no proof router load found in the newest transcripts "
                     f"(not loaded yet, or not installed){state}")
    else:
        root, transcript, stamp = claude
        seen = f"last load seen {stamp or 'at an unknown time'} in {transcript.name}"
        if user_enabled is False:
            seen += f"; {claude_dir / 'settings.json'} disables proof, so this may be history unless a project's settings enable it"
        elif user_enabled is None:
            seen += f"; {claude_dir / 'settings.json'} names no proof plugin, so this may be history"
        state = plugin_state(root, want)
        if state == "same":
            lines.append(f"{label}: loads {root}; plugin same as this repository ({seen})")
        elif state == "unreadable":
            code = 1
            lines.append(f"{label}: loads {root}; the plugin cannot be read, so it is unverified ({seen})")
        elif state == "missing":
            if enabled or user_enabled is not False:
                code = 1
            lines.append(f"{label}: last load was {root}, which no longer exists ({seen}); start a new session")
        else:
            code = 1
            fix = ("it is a local clone that loads in place: merge the change into that checkout"
                   if os.path.exists(root.parent.parent / ".git") else
                   "run `claude plugin update proof@gargeya-grey` (a GitHub install updates only on a new version)")
            lines.append(f"{label}: loads {root}; plugin DIFFERS from this repository ({seen}); {fix}, then start a new session")

    code = max(code, record_code)
    gap = ("a check above failed" if code else "no router load is recorded" if claude is None
           else None if enabled else "nothing enables proof there")
    return lines + records, code, gap, claude is not None


def codex_profile_report(codex_dir, want, label):
    """(line, exit code) for a T3 Codex profile: it is verified only when its config.toml enables an
    installed copy and every installed copy matches."""
    try:
        copies, _ = codex_copies(codex_dir)
        enabled = codex_enabled(codex_dir)
        unreadable_config = enabled is None and exists(codex_dir / "config.toml")
    except OSError:
        unreadable_config = True
    if unreadable_config:
        return f"{label}: the plugin cache or config.toml in {codex_dir} cannot be read, so it is unverified", 1
    if not copies:
        return f"{label}: no installed proof copy found in {codex_dir}", 1
    states = {c: plugin_state(c, want) for c in copies}
    unreadable = [str(c) for c, state in states.items() if state == "unreadable"]
    if unreadable:
        return f"{label}: {', '.join(unreadable)}: the plugin cannot be read, so it is unverified", 1
    differ = [str(c) for c, state in states.items() if state != "same"]
    if differ:
        return f"{label}: {', '.join(differ)}: plugin DIFFERS from this repository", 1
    if not enabled or enabled - {c.parent.parent.name for c in copies}:
        return f"{label}: {codex_dir / 'config.toml'} does not enable an installed proof copy", 1
    return f"{label}: runs {', '.join(map(str, copies))}; plugin same as this repository", 0


def codex_report(codex_dir, want):
    """(lines, exit code, whether a copy was found) for the default Codex folder."""
    lines, code = [], 0
    try:
        copies, notes = codex_copies(codex_dir)
        configured = codex_enabled(codex_dir)
        unreadable_config = configured is None and exists(codex_dir / "config.toml")
    except OSError:
        return [f"codex: the files under {codex_dir} cannot be read, so it is unverified"], 1, False
    note = f" ({'; '.join(notes)})" if notes else ""
    if not copies:
        lines.append(f"codex: no installed proof copy found{note}")
    else:
        states = {c: plugin_state(c, want) for c in copies}
        unreadable = [str(c) for c, state in states.items() if state == "unreadable"]
        differ = [str(c) for c, state in states.items() if state in ("differs", "missing")]
        if len(copies) > 1:
            notes.append(f"{len(copies)} copies; Codex does not record which one runs, so each is compared")
            note = f" ({'; '.join(notes)})"
        if unreadable:
            code = 1
            lines.append(f"codex: {', '.join(unreadable)}: the plugin cannot be read, so it is unverified{note}")
        if differ:
            code = 1
            lines.append(f"codex: {', '.join(differ)}: plugin DIFFERS from this repository{note}. "
                         "Run `codex plugin add proof@gargeya-grey`, then start a new session")
        if not (unreadable or differ):
            lines.append(f"codex: runs {', '.join(map(str, copies))}; plugin same as this repository{note}")

    for marketplace in sorted((configured or set()) - {root.parent.parent.name for root in copies}):
        lines.append(f"codex: enabled proof@{marketplace} is missing")
        code = 1
    if unreadable_config:
        lines.append("codex: cannot read the configured marketplaces")
        code = 1
    return lines, code, bool(copies)


def report(home, repo):
    """Return (lines, exit code). home=None reads the folders the hosts use (host_dirs)."""
    want = plugin_digest(Path(repo) / "plugins" / "proof")
    if want is None:
        return [f"error: no router at {Path(repo) / 'plugins' / 'proof' / ROUTER_REL}"], 1
    claude_dir, codex_dir = host_dirs(home)
    user = Path(home) if home is not None else Path.home()
    lines, code, claude_gap, claude_seen = claude_report(claude_dir, want, user)

    more, failed, codex_seen = codex_report(codex_dir, want)
    lines, code = lines + more, max(code, failed)

    copy = None
    try:
        copy = antigravity_copy(home)
        if copy is None:
            lines.append("antigravity: no installed proof copy found in .gemini/config/plugins "
                         "(a workspace's .agents/plugins is not checked)")
    except OSError:
        lines.append("antigravity: the global plugin folder cannot be read, so it is unverified")
        code = 1
    if copy is not None:
        state = plugin_state(copy, want)
        if state == "same":
            lines.append(f"antigravity: runs {copy}; plugin same as this repository")
        elif state == "unreadable":
            code = 1
            lines.append(f"antigravity: {copy}: the plugin cannot be read, so it is unverified")
        else:
            code = 1
            lines.append(f"antigravity: {copy}: plugin DIFFERS from this repository. "
                         f"Run `agy plugin install \"{Path(repo) / 'plugins' / 'proof'}\"`, then start a new session")

    try:
        profiles = t3_profiles(user)
    except BAD:
        lines.append("t3: cannot read providerInstances from settings.json")
        profiles, code = [], 1
    for name, driver, folder, unknown in profiles:
        label = f"t3/{name}"
        if unknown:
            lines.append(f"{label}: unverified: {unknown}")
            code = 1
        elif driver == "claudeAgent":
            if folder is None or folder == claude_dir:
                gap = claude_gap
                lines.append(f"{label}: uses {claude_dir}; " + (f"not verified: {gap}" if gap else "verified above"))
            else:
                more, _, gap, _ = claude_report(folder, want, user, label)
                lines += more
                if gap:
                    lines.append(f"{label}: not verified: {gap}")
            code = max(code, 1 if gap else 0)
        elif driver == "codex":
            line, failed = codex_profile_report(folder or codex_dir, want, label)
            lines.append(line)
            code = max(code, failed)
        elif driver == "antigravity":
            state = plugin_state(folder, want)
            word = {"same": "same as this repository", "differs": "DIFFERS", "missing": "missing",
                    "unreadable": "cannot be read"}[state]
            lines.append(f"{label}: {folder} {word}")
            if state != "same":
                code = 1

    grok = [f"T3 profile {name}" for name, driver, _, _ in profiles if driver == "grok"]
    try:
        local_grok = exists(user / ".grok")
    except OSError:
        local_grok = True
    if local_grok or (home is None and shutil.which("grok")):
        grok.append("local Grok")
    if grok:
        code = 1
        lines.append(f"grok: unverified ({', '.join(grok)}): it shares Claude Code's plugin settings, but keeps no "
                     "record of the loaded copy that this tool reads. Check it with `grok inspect`")
    else:
        lines.append("grok: no local runtime observed")
    if not (claude_seen or codex_seen or copy or profiles):
        code = 1
    return lines, code


def main(argv):
    p = argparse.ArgumentParser(prog="doctor.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--home", default=None,
                   help="home folder to inspect (for tests); default: the folders the hosts use, "
                        "with CLAUDE_CONFIG_DIR and CODEX_HOME")
    p.add_argument("--repo", default=str(ROOT), help="repository root (default: this repository)")
    args = p.parse_args(argv[1:])
    lines, code = report(args.home, args.repo)
    for line in lines:
        print(line)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
