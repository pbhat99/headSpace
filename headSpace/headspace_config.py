import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from datetime import datetime

HEADSPACE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HEADSPACE_DIR)
CONFIG_PATH = os.path.join(REPO_ROOT, "HeadspaceConfig.json")
LOCK_PATH = os.path.join(REPO_ROOT, "Headspace.lock")
VERSION_PATH = os.path.join(HEADSPACE_DIR, "version.json")
PYTOOLS_DIR = os.path.join(HEADSPACE_DIR, "pyTOOLS")
GRIZMOS_DIR = os.path.join(HEADSPACE_DIR, "GRiZMOS")

GITHUB_REPO = "pbhat99/headSpace"
GITHUB_BRANCH = "main"
PRESERVE_ON_UPDATE = {"HeadspaceConfig.json", "Headspace.lock", ".git"}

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


def get_version_info():
    """Read headSpace/version.json with safe defaults."""
    fallback = {
        "version": "v0.2.5",
        "channel": "nightly",
        "commit": "",
        "last_updated": "Unknown",
    }
    if not os.path.isfile(VERSION_PATH):
        return fallback
    try:
        with open(VERSION_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return fallback
        return {
            "version": str(data.get("version") or fallback["version"]).strip(),
            "channel": str(data.get("channel") or fallback["channel"]).strip(),
            "commit": str(data.get("commit") or "").strip(),
            "last_updated": str(data.get("last_updated") or fallback["last_updated"]).strip(),
        }
    except (OSError, ValueError):
        return fallback


def write_version_info(version, channel="nightly", commit="", last_updated=""):
    data = {
        "version": str(version).strip(),
        "channel": str(channel).strip(),
        "commit": str(commit).strip(),
        "last_updated": str(last_updated).strip(),
    }
    tmp_path = VERSION_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    os.replace(tmp_path, VERSION_PATH)
    return data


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


def fetch_github_versions(repo=GITHUB_REPO, branch=GITHUB_BRANCH, timeout=15):
    """Fetch Nightly (latest main) and all published GitHub releases."""
    entries = []

    commit_data = _github_get_json(
        f"https://api.github.com/repos/{repo}/commits/{branch}",
        timeout=timeout,
    )
    sha = str(commit_data.get("sha", ""))[:7]
    commit_date = str(commit_data.get("commit", {}).get("committer", {}).get("date", ""))[:10]
    nightly_label = f"Nightly ({branch}"
    if sha or commit_date:
        details = ", ".join(p for p in (sha, commit_date) if p)
        nightly_label += f" - {details}"
    nightly_label += ")"
    entries.append(
        {
            "id": "nightly",
            "label": nightly_label,
            "version": sha or "nightly",
            "channel": "nightly",
            "commit": sha,
            "date": commit_date,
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
            src_ver_path = os.path.join(src_root, "headSpace", "version.json")
            if os.path.isfile(src_ver_path):
                try:
                    with open(src_ver_path, "r", encoding="utf-8") as f:
                        src_ver = json.load(f)
                    if isinstance(src_ver, dict) and src_ver.get("version"):
                        installed_version = str(src_ver["version"]).strip()
                except (OSError, ValueError):
                    pass

        report(55, "Replacing existing files...")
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

        # Write version.json into dest_root/headSpace/version.json
        dest_ver_path = os.path.join(dest_root, "headSpace", "version.json")
        ver_data = {
            "version": installed_version,
            "channel": entry.get("channel", "nightly"),
            "commit": entry.get("commit", ""),
            "last_updated": entry.get("date", "") or datetime.now().strftime("%Y-%m-%d"),
        }
        tmp_ver = dest_ver_path + ".tmp"
        with open(tmp_ver, "w", encoding="utf-8") as f:
            json.dump(ver_data, f, indent=2)
            f.write("\n")
        os.replace(tmp_ver, dest_ver_path)

        report(100, "Update complete. Restart Nuke to apply changes.")
        return ver_data
