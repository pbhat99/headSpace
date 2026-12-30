import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from datetime import datetime

HEADSPACE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HEADSPACE_DIR)
CONFIG_PATH = os.path.join(REPO_ROOT, "HeadspaceConfig.json")
LOCK_PATH = os.path.join(REPO_ROOT, "Headspace.lock")
VERSION_PATH = os.path.join(REPO_ROOT, "version.json")
ROOT_INIT_PATH = os.path.join(REPO_ROOT, "init.py")
PYTOOLS_DIR = os.path.join(HEADSPACE_DIR, "pyTOOLS")
GRIZMOS_DIR = os.path.join(HEADSPACE_DIR, "GRiZMOS")

GITHUB_REPO = "pbhat99/headSpace"
GITHUB_BRANCH = "main"
GITHUB_EXTRA_BRANCHES = ("dev",)
HEADSPACE_VERSION_KEY = "headSpace"
NST_GITHUB_REPO = "CreativeLyons/NukeSurvivalToolkit_publicRelease"
NST_GITHUB_BRANCH = "master"
NST_FOLDER_NAME = "NukeSurvivalToolkit"
NST_VERSION_KEY = "NukeSurvivalToolkit"
NST_DIR = os.path.join(REPO_ROOT, NST_FOLDER_NAME)
NST_PLUGIN_LINE = "nuke.pluginAddPath('./NukeSurvivalToolkit')"

NDK_GITHUB_REPO = "pbhat99/nuke-NDK-pugins"
NDK_GITHUB_BRANCH = "main"
NDK_FOLDER_NAME = "COMPILED"
NDK_VERSION_KEY = "COMPILED"
NDK_DIR = os.path.join(REPO_ROOT, NDK_FOLDER_NAME)
NDK_PLUGIN_LINE = "nuke.pluginAddPath('./COMPILED')"


def get_current_os_info(platform_name=None):
    """Return (platform_dir, asset_tokens, display_name) for the current OS."""
    plat = (platform_name if platform_name is not None else sys.platform).lower()
    if plat.startswith("win"):
        return "WIN", ("windows", "win64", "win"), "Windows"
    if plat.startswith("linux"):
        return "LINUX", ("linux",), "Linux"
    if plat.startswith("darwin"):
        return "MAC", ("macos", "darwin", "mac", "osx"), "macOS"
    return "", (), plat


EXTRA_PLUGIN_ENTRIES = (
    (NST_FOLDER_NAME, NST_PLUGIN_LINE),
    (NDK_FOLDER_NAME, NDK_PLUGIN_LINE),
)

PRESERVE_ON_UPDATE = {
    "HeadspaceConfig.json",
    "Headspace.lock",
    "version.json",
    NST_FOLDER_NAME,
    NDK_FOLDER_NAME,
    ".git",
}

CONFIG_VERSION = 1
DEFAULT_MENU_LABEL = "headSpace"

EXCLUDED_DIRS = {"__pycache__", ".nuke", ".git"}
EXCLUDED_GRIZMO_DIRS = {"__pycache__", ".nuke", ".git"}


def normalize_rel(path):
    return path.replace("\\", "/").strip("/")


def _list_subdirs(path, excluded):
    if not os.path.isdir(path):
        return []
    items = []
    for name in os.listdir(path):
        if name in excluded:
            continue
        full = os.path.join(path, name)
        if os.path.isdir(full):
            items.append(name)
    return sorted(items, key=lambda s: s.lower())


def discover_tools():
    return _list_subdirs(PYTOOLS_DIR, EXCLUDED_DIRS)


def discover_grizmos():
    """Return sorted relative paths up to 2 levels deep inside GRiZMOS."""
    result = []
    for level1 in _list_subdirs(GRIZMOS_DIR, EXCLUDED_GRIZMO_DIRS):
        result.append(level1)
        level1_path = os.path.join(GRIZMOS_DIR, level1)
        for level2 in _list_subdirs(level1_path, EXCLUDED_GRIZMO_DIRS):
            result.append(f"{level1}/{level2}")
    return result


def default_config(tools=None, grizmos=None):
    if tools is None:
        tools = discover_tools()
    if grizmos is None:
        grizmos = discover_grizmos()
    return {
        "version": CONFIG_VERSION,
        "menu_label": DEFAULT_MENU_LABEL,
        "tools": {name: True for name in tools},
        "grizmos": {name: True for name in grizmos},
    }


def load_config():
    """Return (config_dict, exists_and_valid)."""
    if not os.path.isfile(CONFIG_PATH):
        return default_config(), False
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return default_config(), False
    except (OSError, ValueError):
        return default_config(), False

    config = {
        "version": CONFIG_VERSION,
        "menu_label": str(data.get("menu_label", DEFAULT_MENU_LABEL) or DEFAULT_MENU_LABEL).strip(),
        "tools": {str(k): bool(v) for k, v in data.get("tools", {}).items()}
        if isinstance(data.get("tools"), dict)
        else {},
        "grizmos": {normalize_rel(str(k)): bool(v) for k, v in data.get("grizmos", {}).items()}
        if isinstance(data.get("grizmos"), dict)
        else {},
    }
    return config, True


def save_config(config):
    tmp_path = CONFIG_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, sort_keys=False)
        f.write("\n")
    os.replace(tmp_path, CONFIG_PATH)


def sync_config(config, tools=None, grizmos=None):
    """Sync config against disk.

    New tool and GRiZMOS folders are auto-added as enabled.
    Deleted entries are pruned silently.

    Returns (config, new_tools, changed).
    """
    if tools is None:
        tools = discover_tools()
    if grizmos is None:
        grizmos = discover_grizmos()

    changed = False
    tools_set = set(tools)
    grizmos_set = set(grizmos)

    stored_tools = config.setdefault("tools", {})
    for key in list(stored_tools.keys()):
        if key not in tools_set:
            del stored_tools[key]
            changed = True
    new_tools = [name for name in tools if name not in stored_tools]
    for name in new_tools:
        stored_tools[name] = True
        changed = True

    stored_grizmos = config.setdefault("grizmos", {})
    for key in list(stored_grizmos.keys()):
        if key not in grizmos_set:
            del stored_grizmos[key]
            changed = True
    for name in grizmos:
        if name not in stored_grizmos:
            stored_grizmos[name] = True
            changed = True

    return config, new_tools, changed


def is_grizmo_enabled(config, rel_path):
    """Check level-1/level-2 folder state for rel_path."""
    norm = normalize_rel(rel_path)
    if not norm:
        return True
    parts = norm.split("/")
    grizmos = {
        os.path.normcase(normalize_rel(k)): v
        for k, v in config.get("grizmos", {}).items()
    }
    if not grizmos.get(os.path.normcase(parts[0]), True):
        return False
    if len(parts) >= 2:
        level2 = os.path.normcase(f"{parts[0]}/{parts[1]}")
        if not grizmos.get(level2, True):
            return False
    return True


def get_menu_label(config=None):
    if config is None:
        config, _ = load_config()
    label = str(config.get("menu_label", DEFAULT_MENU_LABEL) or "").strip()
    return label or DEFAULT_MENU_LABEL


def is_safe_mode_env():
    val = os.environ.get("HEADSPACE_SAFE", "").strip().lower()
    return val in ("1", "true", "yes", "on")


def is_caps_lock_on():
    """Return True if Caps Lock is toggled on (Windows and Linux)."""
    try:
        if os.name == "nt":
            import ctypes
            return bool(ctypes.windll.user32.GetKeyState(0x14) & 1)

        # Linux: prefer X11 xset when DISPLAY is set (works over remote sessions/VNC/PCoIP)
        if os.environ.get("DISPLAY"):
            try:
                out = subprocess.check_output(
                    ["xset", "q"],
                    stderr=subprocess.DEVNULL,
                    timeout=1,
                    universal_newlines=True,
                )
                for line in out.splitlines():
                    if "Caps Lock:" in line:
                        segment = line.split("Caps Lock:", 1)[1].strip().lower()
                        return segment.startswith("on")
            except Exception:
                pass

        # Fallback: sysfs LED state (local Linux without xset / Wayland)
        for path in glob.glob("/sys/class/leds/*capslock/brightness"):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    if f.read().strip() == "1":
                        return True
            except OSError:
                continue
    except Exception:
        pass
    return False


def has_lock():
    return os.path.isfile(LOCK_PATH)


def write_lock(stage=""):
    timestamp = datetime.now().isoformat(timespec="seconds")
    payload = f"{timestamp} | {stage}" if stage else timestamp
    try:
        with open(LOCK_PATH, "w", encoding="utf-8") as f:
            f.write(payload)
    except OSError:
        pass


def read_lock():
    if not os.path.isfile(LOCK_PATH):
        return ""
    try:
        with open(LOCK_PATH, "r", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def clear_lock():
    try:
        if os.path.isfile(LOCK_PATH):
            os.remove(LOCK_PATH)
    except OSError:
        pass


_NODE_BLOCK_RE = re.compile(r"^([A-Z][A-Za-z0-9_]*)\s*\{")
_ADD_LAYER_RE = re.compile(r"^add_layer\s*\{")
_GIZMO_START_RE = re.compile(r"^Gizmo(\s*\{)")
_GROUP_START_RE = re.compile(r"^Group\s*\{")
_STRIP_KNOB_RE = re.compile(r"^\s*(?:xpos|ypos|selected)\b")
_DISABLE_VIEW_RE = re.compile(r"^\s*disable_group_view\b")
_INDENT_RE = re.compile(r"^([ \t]*)\S")

SANITIZE_TASKS = [
    ("rename_nk", "Rename .nk files to .gizmo (leaves .png icons unchanged)"),
    ("strip_header", "Remove lines and empty lines before first node block"),
    ("gizmo_to_group", "Rename starting Gizmo { block to Group {"),
    ("strip_group_knobs", "If starting with Group { }, remove xpos, ypos, selected lines"),
    ("add_disable_group_view", "If starting with Group { }, add 'disable_group_view true'"),
]


def _read_text_preserve_encoding(path):
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8"


def _find_first_block_index(lines):
    for idx, line in enumerate(lines):
        if _NODE_BLOCK_RE.match(line) or _ADD_LAYER_RE.match(line):
            return idx
    return None


def _find_first_node_index(lines):
    for idx, line in enumerate(lines):
        if _NODE_BLOCK_RE.match(line):
            return idx
    return None


def _find_group_span(lines):
    """Return (start_idx, end_idx) for the first Group { ... } block, or None."""
    start_idx = None
    for idx, line in enumerate(lines):
        if _NODE_BLOCK_RE.match(line) or _ADD_LAYER_RE.match(line):
            if _GROUP_START_RE.match(line):
                start_idx = idx
                break
            if _ADD_LAYER_RE.match(line):
                continue
            return None
    if start_idx is None:
        return None

    depth = 1
    in_quote = False
    for idx in range(start_idx + 1, len(lines)):
        line = lines[idx]
        if depth == 1 and not in_quote and line.strip() == "}":
            return start_idx, idx
        if not in_quote and line.lstrip().startswith("#"):
            continue
        escaped = False
        for ch in line:
            if escaped:
                escaped = False
                continue
            if in_quote:
                if ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_quote = False
            else:
                if ch == '"':
                    in_quote = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        return start_idx, idx
    return None


def sanitize_grizmo_text(text, options):
    """Apply selected text sanitization tasks. Return (new_text, changes)."""
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines(keepends=True)
    changes = []

    if options.get("strip_header"):
        first_idx = _find_first_block_index(lines)
        if first_idx is not None and first_idx > 0:
            lines = lines[first_idx:]
            changes.append(f"strip header ({first_idx} line(s))")

    if options.get("gizmo_to_group"):
        node_idx = _find_first_node_index(lines)
        if node_idx is not None and _GIZMO_START_RE.match(lines[node_idx]):
            lines[node_idx] = _GIZMO_START_RE.sub(r"Group\1", lines[node_idx], count=1)
            changes.append("Gizmo { -> Group {")

    want_strip_knobs = bool(options.get("strip_group_knobs"))
    want_add_disable = bool(options.get("add_disable_group_view"))
    if want_strip_knobs or want_add_disable:
        span = _find_group_span(lines)
        if span is not None:
            start_idx, end_idx = span
            new_body = []
            removed = 0
            has_disable = False
            indent = None
            depth = 1
            in_quote = False

            for idx in range(start_idx + 1, end_idx):
                line = lines[idx]
                at_top = depth == 1 and not in_quote

                if at_top:
                    if indent is None:
                        m = _INDENT_RE.match(line)
                        if m:
                            indent = m.group(1)
                    if _DISABLE_VIEW_RE.match(line):
                        has_disable = True
                    if want_strip_knobs and _STRIP_KNOB_RE.match(line):
                        removed += 1
                        continue

                new_body.append(line)

                if not in_quote and line.lstrip().startswith("#"):
                    continue
                escaped = False
                for ch in line:
                    if escaped:
                        escaped = False
                        continue
                    if in_quote:
                        if ch == "\\":
                            escaped = True
                        elif ch == '"':
                            in_quote = False
                    else:
                        if ch == '"':
                            in_quote = True
                        elif ch == "{":
                            depth += 1
                        elif ch == "}":
                            depth -= 1

            if removed:
                changes.append(f"remove xpos/ypos/selected ({removed})")

            if want_add_disable and not has_disable:
                pad = " " if indent is None else indent
                if new_body and not new_body[-1].endswith(("\n", "\r")):
                    new_body[-1] += eol
                new_body.append(f"{pad}disable_group_view true{eol}")
                changes.append("add disable_group_view true")

            if removed or (want_add_disable and not has_disable):
                lines = lines[: start_idx + 1] + new_body + lines[end_idx:]

    return "".join(lines), changes


def scan_grizmo_sanitize(options, target_dir=None):
    """Return list of affected file plans under target_dir (default: GRIZMOS_DIR)."""
    base_dir = target_dir if target_dir is not None else GRIZMOS_DIR
    plans = []
    if not base_dir or not os.path.isdir(base_dir):
        return plans

    for root, dirs, files in os.walk(base_dir):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_GRIZMO_DIRS)
        for fname in sorted(files, key=lambda s: s.lower()):
            stem, ext = os.path.splitext(fname)
            if ext.lower() not in (".nk", ".gizmo"):
                continue

            path = os.path.join(root, fname)
            rel = normalize_rel(os.path.relpath(path, base_dir))
            text, encoding = _read_text_preserve_encoding(path)
            new_text, changes = sanitize_grizmo_text(text, options)

            new_path = path
            new_rel = rel
            skip_reason = ""
            if options.get("rename_nk") and ext.lower() == ".nk":
                candidate = os.path.join(root, stem + ".gizmo")
                if os.path.exists(candidate):
                    skip_reason = f"target exists: {stem}.gizmo"
                else:
                    new_path = candidate
                    new_rel = normalize_rel(os.path.relpath(candidate, base_dir))
                    changes.append(".nk -> .gizmo")

            if changes or skip_reason:
                plans.append(
                    {
                        "path": path,
                        "rel": rel,
                        "new_path": new_path,
                        "new_rel": new_rel,
                        "text_changed": new_text != text,
                        "new_text": new_text,
                        "encoding": encoding,
                        "changes": changes,
                        "skip_reason": skip_reason,
                    }
                )
    return plans


def apply_grizmo_sanitize(plans):
    """Apply sanitize plans returned by scan_grizmo_sanitize(). Return summary dict."""
    updated = 0
    renamed = 0
    skipped = []
    errors = []

    for plan in plans:
        path = plan["path"]
        new_path = plan["new_path"]
        if plan["skip_reason"]:
            skipped.append(f"{plan['rel']} ({plan['skip_reason']})")
        try:
            if plan["text_changed"]:
                tmp_path = path + ".tmp"
                with open(tmp_path, "w", encoding=plan["encoding"], newline="") as f:
                    f.write(plan["new_text"])
                os.replace(tmp_path, path)
                updated += 1
            if new_path != path:
                if os.path.exists(new_path):
                    skipped.append(f"{plan['rel']} (target exists)")
                else:
                    os.replace(path, new_path)
                    renamed += 1
        except OSError as exc:
            errors.append(f"{plan['rel']}: {exc}")

    return {
        "updated": updated,
        "renamed": renamed,
        "skipped": skipped,
        "errors": errors,
    }


def _read_all_versions(version_path=None):
    path = version_path or VERSION_PATH
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_all_versions(data, version_path=None):
    path = version_path or VERSION_PATH
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    os.replace(tmp_path, path)
    return data


def get_repo_version_info(repo_key, default_version="Unknown", version_path=None):
    """Read a single repo entry from REPO_ROOT/version.json."""
    fallback = {
        "version": default_version,
        "channel": "",
        "commit": "",
        "last_updated": "Unknown",
    }
    entry = _read_all_versions(version_path).get(repo_key)
    if not isinstance(entry, dict):
        return fallback
    return {
        "version": str(entry.get("version") or fallback["version"]).strip(),
        "channel": str(entry.get("channel") or "").strip(),
        "commit": str(entry.get("commit") or "").strip(),
        "last_updated": str(entry.get("last_updated") or fallback["last_updated"]).strip(),
    }


def write_repo_version_info(
    repo_key, version, channel="nightly", commit="", last_updated="", version_path=None
):
    """Update a single repo entry in REPO_ROOT/version.json, preserving all other repos."""
    all_versions = _read_all_versions(version_path)
    entry = {
        "version": str(version).strip(),
        "channel": str(channel).strip(),
        "commit": str(commit).strip(),
        "last_updated": str(last_updated).strip(),
    }
    all_versions[repo_key] = entry
    _write_all_versions(all_versions, version_path)
    return entry


def delete_repo_version_info(repo_key, version_path=None):
    """Remove a single repo entry from REPO_ROOT/version.json, preserving all other repos."""
    all_versions = _read_all_versions(version_path)
    if repo_key not in all_versions:
        return False
    del all_versions[repo_key]
    _write_all_versions(all_versions, version_path)
    return True


def get_version_info(version_path=None):
    """Read headSpace entry from REPO_ROOT/version.json."""
    return get_repo_version_info(
        HEADSPACE_VERSION_KEY, default_version="v0.2.5", version_path=version_path
    )


def write_version_info(version, channel="nightly", commit="", last_updated="", version_path=None):
    return write_repo_version_info(
        HEADSPACE_VERSION_KEY,
        version=version,
        channel=channel,
        commit=commit,
        last_updated=last_updated,
        version_path=version_path,
    )


def _github_get_json(url, timeout=15):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "headSpace-Updater",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _make_nightly_entry(repo, branch_name, timeout=15):
    commit_data = _github_get_json(
        f"https://api.github.com/repos/{repo}/commits/{branch_name}",
        timeout=timeout,
    )
    sha = str(commit_data.get("sha", ""))[:7]
    commit_date = str(commit_data.get("commit", {}).get("committer", {}).get("date", ""))[:10]
    label = f"Nightly ({branch_name}"
    if sha or commit_date:
        details = ", ".join(p for p in (sha, commit_date) if p)
        label += f" - {details}"
    label += ")"
    return {
        "id": "nightly" if branch_name == GITHUB_BRANCH else f"nightly-{branch_name}",
        "label": label,
        "version": sha or "nightly",
        "channel": "nightly",
        "commit": sha,
        "date": commit_date,
        "url": f"https://github.com/{repo}/archive/refs/heads/{branch_name}.zip",
    }


def fetch_github_versions(repo=GITHUB_REPO, branch=GITHUB_BRANCH, extra_branches=None, timeout=15):
    """Fetch Nightly branch(es) and all published GitHub releases."""
    entries = [_make_nightly_entry(repo, branch, timeout=timeout)]

    if extra_branches is None:
        extra_branches = GITHUB_EXTRA_BRANCHES if repo == GITHUB_REPO else ()
    for extra in extra_branches:
        if not extra or extra == branch:
            continue
        try:
            entries.append(_make_nightly_entry(repo, extra, timeout=timeout))
        except Exception:
            continue

    releases = _github_get_json(
        f"https://api.github.com/repos/{repo}/releases?per_page=100",
        timeout=timeout,
    )
    for rel in releases:
        if rel.get("draft"):
            continue
        tag = str(rel.get("tag_name", "")).strip()
        zip_url = rel.get("zipball_url")
        if not tag or not zip_url:
            continue
        title = str(rel.get("name") or "").strip()
        pub_date = str(rel.get("published_at") or "")[:10]
        label = f"Release: {tag}"
        if title and title != tag:
            label = f"Release: {tag} - {title}"
        if pub_date:
            label += f" ({pub_date})"
        entries.append(
            {
                "id": tag,
                "label": label,
                "version": tag,
                "channel": "release",
                "commit": "",
                "date": pub_date,
                "url": zip_url,
            }
        )

    return entries


def _remove_path(path):
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path)
    elif os.path.exists(path) or os.path.islink(path):
        os.remove(path)


def _copy_entry(src, dst):
    if os.path.isdir(src) and not os.path.islink(src):
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
    else:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)


def download_and_install_version(entry, progress_cb=None, target_root=None, timeout=60):
    """Download GitHub zip archive and replace target_root preserving user files."""
    dest_root = target_root if target_root is not None else REPO_ROOT

    def report(pct, msg):
        if progress_cb:
            progress_cb(pct, msg)

    with tempfile.TemporaryDirectory() as tmp_dir:
        zip_path = os.path.join(tmp_dir, "update.zip")
        extract_dir = os.path.join(tmp_dir, "extracted")
        os.makedirs(extract_dir, exist_ok=True)

        report(0, f"Downloading {entry['label']}...")
        req = urllib.request.Request(
            entry["url"],
            headers={"User-Agent": "headSpace-Updater"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            total = int(resp.headers.get("Content-Length") or 0)
            if total <= 0:
                report(-1, f"Downloading {entry['label']}...")
            downloaded = 0
            with open(zip_path, "wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct = int((downloaded / total) * 45)
                        report(min(pct, 45), f"Downloading... {downloaded // 1024} KB / {total // 1024} KB")
                    else:
                        report(-1, f"Downloading... {downloaded // 1024} KB")

        report(50, "Extracting archive...")
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)

        top_items = [os.path.join(extract_dir, n) for n in os.listdir(extract_dir)]
        if len(top_items) == 1 and os.path.isdir(top_items[0]):
            src_root = top_items[0]
        else:
            src_root = extract_dir

        if not os.path.isdir(os.path.join(src_root, "headSpace")):
            raise RuntimeError("Downloaded archive does not contain a 'headSpace' folder.")

        # Preserve version from archive's version.json for nightly builds if present
        installed_version = entry.get("version", "v0.2.5")
        if entry.get("channel") == "nightly":
            src_ver_path = os.path.join(src_root, "version.json")
            src_ver = _read_all_versions(src_ver_path).get(HEADSPACE_VERSION_KEY)
            if isinstance(src_ver, dict) and src_ver.get("version"):
                installed_version = str(src_ver["version"]).strip()

        report(55, "Replacing existing files...")
        preserved_plugin_lines = []
        root_init_path = os.path.join(dest_root, "init.py")
        if os.path.isfile(root_init_path):
            try:
                with open(root_init_path, "r", encoding="utf-8") as f:
                    old_init_content = f.read()
                for folder_name, plugin_line in EXTRA_PLUGIN_ENTRIES:
                    if _has_init_entry(old_init_content, folder_name):
                        preserved_plugin_lines.append((folder_name, plugin_line))
            except OSError:
                pass

        existing = [n for n in os.listdir(dest_root) if n not in PRESERVE_ON_UPDATE]
        incoming = [n for n in os.listdir(src_root) if n not in PRESERVE_ON_UPDATE]
        total_ops = max(len(existing) + len(incoming), 1)
        done = 0

        for name in existing:
            _remove_path(os.path.join(dest_root, name))
            done += 1
            report(55 + int((done / total_ops) * 40), f"Removing {name}...")

        for name in incoming:
            _copy_entry(os.path.join(src_root, name), os.path.join(dest_root, name))
            done += 1
            report(55 + int((done / total_ops) * 40), f"Installing {name}...")

        for folder_name, plugin_line in preserved_plugin_lines:
            ensure_init_entry(folder_name, plugin_line, init_path=root_init_path)

        ver_data = write_version_info(
            version=installed_version,
            channel=entry.get("channel", "nightly"),
            commit=entry.get("commit", ""),
            last_updated=entry.get("date", "") or datetime.now().strftime("%Y-%m-%d"),
            version_path=os.path.join(dest_root, "version.json"),
        )

        report(100, "Replaced! Restart Nuke to apply changes.")
        return ver_data


def _init_entry_pattern(folder_name):
    escaped = re.escape(folder_name)
    return re.compile(
        rf"^[ \t]*nuke\.pluginAddPath\(\s*['\"]\.\/{escaped}['\"]\s*\)[ \t]*\r?\n?",
        re.MULTILINE,
    )


def _has_init_entry(content, folder_name):
    return bool(_init_entry_pattern(folder_name).search(content or ""))


def ensure_init_entry(folder_name, plugin_line, init_path=None):
    """Ensure REPO_ROOT/init.py contains plugin_line for folder_name without duplicating."""
    path = init_path or ROOT_INIT_PATH
    if not os.path.isfile(path):
        return False
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    if _has_init_entry(content, folder_name):
        return False
    sep = "" if (not content or content.endswith("\n")) else "\n"
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{sep}\n{plugin_line}\n")
    return True


def remove_init_entry(folder_name, init_path=None):
    """Remove any nuke.pluginAddPath('./<folder_name>') line from REPO_ROOT/init.py."""
    path = init_path or ROOT_INIT_PATH
    if not os.path.isfile(path):
        return False
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    new_content, count = _init_entry_pattern(folder_name).subn("", content)
    if count == 0:
        return False
    new_content = re.sub(r"(?:\r?\n){3,}", "\n\n", new_content).rstrip()
    if new_content:
        new_content += "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(new_content)
    return True


def remove_extra_repo(folder_name, version_key, repo_root=None):
    """Undo extra-repo install: remove init.py entry, delete folder, clear version.json key."""
    root_dir = repo_root if repo_root is not None else REPO_ROOT
    dest_dir = os.path.join(root_dir, folder_name)
    init_path = os.path.join(root_dir, "init.py")
    ver_path = os.path.join(root_dir, "version.json")

    removed_init = remove_init_entry(folder_name, init_path=init_path)
    removed_dir = False
    if os.path.isdir(dest_dir) and not os.path.islink(dest_dir):
        shutil.rmtree(dest_dir)
        removed_dir = True
    elif os.path.exists(dest_dir) or os.path.islink(dest_dir):
        os.remove(dest_dir)
        removed_dir = True
    removed_ver = delete_repo_version_info(version_key, version_path=ver_path)
    return {
        "removed_init": removed_init,
        "removed_dir": removed_dir,
        "removed_version": removed_ver,
    }


def _has_nst_init_entry(content):
    return _has_init_entry(content, NST_FOLDER_NAME)


def ensure_nst_init_entry(init_path=None):
    return ensure_init_entry(NST_FOLDER_NAME, NST_PLUGIN_LINE, init_path=init_path)


def remove_nst_init_entry(init_path=None):
    return remove_init_entry(NST_FOLDER_NAME, init_path=init_path)


def remove_nst(repo_root=None):
    return remove_extra_repo(NST_FOLDER_NAME, NST_VERSION_KEY, repo_root=repo_root)


def _asset_matches_os(asset_name, asset_tokens):
    low = (asset_name or "").lower()
    if not low.endswith(".zip"):
        return False
    for tok in asset_tokens:
        if re.search(rf"(?:^|[-_.]){re.escape(tok)}(?:[-_.]|\.zip$)", low):
            return True
    return False


def is_ndk_installed(ndk_dir=None):
    target = ndk_dir if ndk_dir is not None else NDK_DIR
    return os.path.isdir(target)


def get_ndk_version_info(ndk_dir=None, version_path=None):
    """Read COMPILED entry from REPO_ROOT/version.json if folder exists."""
    target = ndk_dir if ndk_dir is not None else NDK_DIR
    if not os.path.isdir(target):
        return {
            "installed": False,
            "version": "Not installed",
            "channel": "",
            "commit": "",
            "last_updated": "",
        }
    info = get_repo_version_info(
        NDK_VERSION_KEY, default_version="Installed (unknown version)", version_path=version_path
    )
    if info["last_updated"] == "Unknown":
        info["last_updated"] = ""
    info["installed"] = True
    return info


def remove_ndk(repo_root=None):
    return remove_extra_repo(NDK_FOLDER_NAME, NDK_VERSION_KEY, repo_root=repo_root)


def fetch_ndk_versions(
    repo=NDK_GITHUB_REPO,
    branch=NDK_GITHUB_BRANCH,
    platform_name=None,
    timeout=15,
):
    """Fetch OS-matching Nightly (COMPILED/<OS>) and OS-specific release zip assets."""
    platform_dir, asset_tokens, os_label = get_current_os_info(platform_name)
    if not platform_dir:
        raise RuntimeError(f"Unsupported OS platform: {os_label}")

    entries = []
    commit_data = _github_get_json(
        f"https://api.github.com/repos/{repo}/commits/{branch}",
        timeout=timeout,
    )
    sha = str(commit_data.get("sha", ""))[:7]
    commit_date = str(commit_data.get("commit", {}).get("committer", {}).get("date", ""))[:10]
    details = ", ".join(p for p in (os_label, sha, commit_date) if p)
    entries.append(
        {
            "id": "nightly",
            "label": f"Nightly ({branch} - {details})" if details else f"Nightly ({branch})",
            "version": sha or "nightly",
            "channel": "nightly",
            "commit": sha,
            "date": commit_date,
            "os_subdir": platform_dir,
            "url": f"https://github.com/{repo}/archive/refs/heads/{branch}.zip",
        }
    )

    releases = _github_get_json(
        f"https://api.github.com/repos/{repo}/releases?per_page=100",
        timeout=timeout,
    )
    for rel in releases:
        if rel.get("draft"):
            continue
        tag = str(rel.get("tag_name", "")).strip()
        if not tag:
            continue
        pub_date = str(rel.get("published_at") or "")[:10]
        for asset in rel.get("assets") or []:
            asset_name = str(asset.get("name") or "")
            dl_url = asset.get("browser_download_url")
            if not dl_url or not _asset_matches_os(asset_name, asset_tokens):
                continue
            label = f"Release: {tag} ({os_label}"
            if pub_date:
                label += f", {pub_date}"
            label += ")"
            entries.append(
                {
                    "id": f"{tag}-{platform_dir.lower()}",
                    "label": label,
                    "version": tag,
                    "channel": "release",
                    "commit": "",
                    "date": pub_date,
                    "os_subdir": platform_dir,
                    "url": dl_url,
                }
            )
            break

    return entries


def download_and_install_ndk(entry, progress_cb=None, repo_root=None, timeout=180):
    """Download OS-specific COMPILED/<OS> contents directly into REPO_ROOT/COMPILED, update init.py and version.json."""
    root_dir = repo_root if repo_root is not None else REPO_ROOT
    dest_dir = os.path.join(root_dir, NDK_FOLDER_NAME)
    init_path = os.path.join(root_dir, "init.py")
    ver_path = os.path.join(root_dir, "version.json")
    was_installed = os.path.isdir(dest_dir)
    platform_dir = entry.get("os_subdir") or get_current_os_info()[0]
    if not platform_dir:
        raise RuntimeError("Could not determine OS subfolder for NDK plugins.")

    def report(pct, msg):
        if progress_cb:
            progress_cb(pct, msg)

    with tempfile.TemporaryDirectory() as tmp_dir:
        zip_path = os.path.join(tmp_dir, "ndk.zip")
        extract_dir = os.path.join(tmp_dir, "extracted")
        os.makedirs(extract_dir, exist_ok=True)

        report(0, f"Downloading {entry['label']}...")
        req = urllib.request.Request(
            entry["url"],
            headers={"User-Agent": "headSpace-Updater"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            total = int(resp.headers.get("Content-Length") or 0)
            if total <= 0:
                report(-1, f"Downloading {entry['label']}...")
            downloaded = 0
            with open(zip_path, "wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct = int((downloaded / total) * 55)
                        report(min(pct, 55), f"Downloading... {downloaded // 1024} KB / {total // 1024} KB")
                    else:
                        report(-1, f"Downloading... {downloaded // 1024} KB")

        report(60, f"Extracting COMPILED/{platform_dir}...")
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)

        top_items = [os.path.join(extract_dir, n) for n in os.listdir(extract_dir)]
        if len(top_items) == 1 and os.path.isdir(top_items[0]):
            candidate = top_items[0]
            if os.path.basename(candidate).upper() == "COMPILED":
                compiled_src = candidate
            else:
                compiled_src = os.path.join(candidate, "COMPILED")
        else:
            compiled_src = os.path.join(extract_dir, "COMPILED")

        if not os.path.isdir(compiled_src):
            compiled_src = extract_dir

        os_src = os.path.join(compiled_src, platform_dir)
        if not os.path.isdir(os_src):
            raise RuntimeError(f"Downloaded archive does not contain 'COMPILED/{platform_dir}'.")

        report(75, f"Replacing {NDK_FOLDER_NAME}...")
        if os.path.isdir(dest_dir):
            shutil.rmtree(dest_dir)
        elif os.path.exists(dest_dir):
            os.remove(dest_dir)
        shutil.copytree(os_src, dest_dir)

        report(90, "Updating init.py and version.json...")
        ensure_init_entry(NDK_FOLDER_NAME, NDK_PLUGIN_LINE, init_path=init_path)

        ver_data = write_repo_version_info(
            NDK_VERSION_KEY,
            version=entry.get("version") or "Unknown",
            channel=entry.get("channel") or "nightly",
            commit=entry.get("commit") or "",
            last_updated=entry.get("date") or datetime.now().strftime("%Y-%m-%d"),
            version_path=ver_path,
        )
        ver_data = dict(ver_data, installed=True, replaced=was_installed)

        done_msg = "Replaced! Restart Nuke to apply changes." if was_installed else "Installed! Restart Nuke to apply changes."
        report(100, done_msg)
        return ver_data


def is_nst_installed(nst_dir=None):
    target = nst_dir if nst_dir is not None else NST_DIR
    return os.path.isdir(target)


def get_nst_version_info(nst_dir=None, version_path=None):
    """Read NukeSurvivalToolkit entry from REPO_ROOT/version.json if folder exists."""
    target = nst_dir if nst_dir is not None else NST_DIR
    if not os.path.isdir(target):
        return {
            "installed": False,
            "version": "Not installed",
            "channel": "",
            "commit": "",
            "last_updated": "",
        }
    info = get_repo_version_info(
        NST_VERSION_KEY, default_version="Installed (unknown version)", version_path=version_path
    )
    if info["last_updated"] == "Unknown":
        info["last_updated"] = ""
    info["installed"] = True
    return info


def fetch_nst_versions(repo=NST_GITHUB_REPO, branch=NST_GITHUB_BRANCH, timeout=15):
    return fetch_github_versions(repo=repo, branch=branch, timeout=timeout)


def download_and_install_nst(entry, progress_cb=None, repo_root=None, timeout=120):
    """Download NukeSurvivalToolkit (subfolder only) into REPO_ROOT/NukeSurvivalToolkit, update init.py and version.json."""
    root_dir = repo_root if repo_root is not None else REPO_ROOT
    dest_dir = os.path.join(root_dir, NST_FOLDER_NAME)
    init_path = os.path.join(root_dir, "init.py")
    ver_path = os.path.join(root_dir, "version.json")
    was_installed = os.path.isdir(dest_dir)

    def report(pct, msg):
        if progress_cb:
            progress_cb(pct, msg)

    with tempfile.TemporaryDirectory() as tmp_dir:
        zip_path = os.path.join(tmp_dir, "nst.zip")
        extract_dir = os.path.join(tmp_dir, "extracted")
        os.makedirs(extract_dir, exist_ok=True)

        report(0, f"Downloading {entry['label']}...")
        req = urllib.request.Request(
            entry["url"],
            headers={"User-Agent": "headSpace-Updater"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            total = int(resp.headers.get("Content-Length") or 0)
            if total <= 0:
                report(-1, f"Downloading {entry['label']}...")
            downloaded = 0
            with open(zip_path, "wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct = int((downloaded / total) * 50)
                        report(min(pct, 50), f"Downloading... {downloaded // 1024} KB / {total // 1024} KB")
                    else:
                        report(-1, f"Downloading... {downloaded // 1024} KB")

        report(55, "Extracting NukeSurvivalToolkit...")
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)

        top_items = [os.path.join(extract_dir, n) for n in os.listdir(extract_dir)]
        if len(top_items) == 1 and os.path.isdir(top_items[0]):
            src_root = top_items[0]
        else:
            src_root = extract_dir

        nst_src = os.path.join(src_root, NST_FOLDER_NAME)
        if not os.path.isdir(nst_src):
            if os.path.isfile(os.path.join(src_root, "init.py")):
                nst_src = src_root
            else:
                raise RuntimeError("Downloaded archive does not contain a 'NukeSurvivalToolkit' folder.")

        report(70, "Replacing NukeSurvivalToolkit...")
        if os.path.isdir(dest_dir):
            shutil.rmtree(dest_dir)
        elif os.path.exists(dest_dir):
            os.remove(dest_dir)

        shutil.copytree(nst_src, dest_dir)

        report(90, "Updating init.py and version.json...")
        ensure_nst_init_entry(init_path)

        ver_data = write_repo_version_info(
            NST_VERSION_KEY,
            version=entry.get("version") or "Unknown",
            channel=entry.get("channel") or "nightly",
            commit=entry.get("commit") or "",
            last_updated=entry.get("date") or datetime.now().strftime("%Y-%m-%d"),
            version_path=ver_path,
        )
        ver_data = dict(ver_data, installed=True, replaced=was_installed)

        done_msg = "Replaced! Restart Nuke to apply changes." if was_installed else "Installed! Restart Nuke to apply changes."
        report(100, done_msg)
        return ver_data
