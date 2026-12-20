import json
import os
import shutil
import subprocess
import sys
import nuke

HEADSPACE_DIR = os.path.dirname(os.path.abspath(__file__))
if HEADSPACE_DIR not in sys.path:
    sys.path.insert(0, HEADSPACE_DIR)

import headspace_config as hs_cfg


def _find_nuke_python():
    nuke_exe = getattr(nuke, "EXE_PATH", "") or ""
    nuke_dir = os.path.dirname(nuke_exe) if nuke_exe else ""
    candidates = ["python.exe"] if os.name == "nt" else ["python3", "python"]
    if nuke_dir:
        for name in candidates:
            path = os.path.join(nuke_dir, name)
            if os.path.isfile(path) and (os.name == "nt" or os.access(path, os.X_OK)):
                return path
    return shutil.which("python3") or shutil.which("python")


def _build_subprocess_env():
    env = os.environ.copy()
    extra_paths = [HEADSPACE_DIR]

    nuke_exe = getattr(nuke, "EXE_PATH", "") or ""
    if nuke_exe:
        nuke_dir = os.path.dirname(nuke_exe)
        ext_sp = os.path.join(nuke_dir, "pythonextensions", "site-packages")
        if os.path.isdir(ext_sp):
            extra_paths.append(ext_sp)

        if not env.get("QT_PLUGIN_PATH"):
            for qt_dir in ("qtplugins", "plugins"):
                candidate = os.path.join(nuke_dir, qt_dir)
                if os.path.isdir(os.path.join(candidate, "platforms")):
                    env["QT_PLUGIN_PATH"] = candidate
                    break

    for entry in sys.path:
        if entry and ("pythonextensions" in entry or "site-packages" in entry) and os.path.isdir(entry):
            if entry not in extra_paths:
                extra_paths.append(entry)

    existing_pp = env.get("PYTHONPATH", "")
    if existing_pp:
        extra_paths.append(existing_pp)
    env["PYTHONPATH"] = os.pathsep.join(extra_paths)
    return env


def _launch_manager(reason, new_tools=None, lock_info=""):
    python_bin = _find_nuke_python()
    manager_script = os.path.join(HEADSPACE_DIR, "headspace_manager.py")
    if not python_bin:
        nuke.tprint("Headspace: could not locate Python executable to launch Tool Manager.")
        return False

    env = _build_subprocess_env()

    cmd = [
        python_bin,
        manager_script,
        "--reason",
        reason,
        "--new-tools",
        json.dumps(new_tools or []),
        "--lock-info",
        lock_info or "",
    ]
    try:
        subprocess.call(cmd, env=env)
        return True
    except Exception as exc:
        nuke.tprint(f"Headspace: failed to launch Tool Manager: {exc}")
        return False


def initAddPath():
    config, exists = hs_cfg.load_config()
    tools = hs_cfg.discover_tools()
    grizmos = hs_cfg.discover_grizmos()
    config, new_tools, changed = hs_cfg.sync_config(config, tools=tools, grizmos=grizmos)

    # Auto-add new tools/GRiZMOS and prune deleted entries silently
    if exists and changed:
        hs_cfg.save_config(config)

    safe_env = hs_cfg.is_safe_mode_env()
    caps_on = hs_cfg.is_caps_lock_on()
    crashed = hs_cfg.has_lock()
    lock_info = hs_cfg.read_lock() if crashed else ""

    reason = ""
    if safe_env or caps_on or crashed:
        reason = "safe_mode"
        triggers = []
        if caps_on:
            triggers.append("Caps Lock is ON")
        if safe_env:
            triggers.append("HEADSPACE_SAFE=1")
        if crashed:
            triggers.append(f"previous startup did not finish ({lock_info})" if lock_info else "previous startup did not finish")
        lock_info = "; ".join(triggers)
    elif not exists:
        reason = "first_run"

    if reason:
        nuke.tprint(f"Headspace: launching Tool Manager ({reason})")
        _launch_manager(reason, new_tools=new_tools, lock_info=lock_info)
        config, exists = hs_cfg.load_config()
        if not exists:
            nuke.tprint("Headspace: setup cancelled; loading default toolset.")

    hs_cfg.write_lock("headSpace/init.py")

    tool_states = config.get("tools", {})
    for dirpath in sorted(tools, reverse=True):
        if tool_states.get(dirpath, False):
            hs_cfg.write_lock(f"pyTOOLS/{dirpath}")
            nuke.pluginAddPath(os.path.join(hs_cfg.PYTOOLS_DIR, dirpath).replace("\\", "/"))

    if any(config.get("grizmos", {}).values()) and os.path.isdir(hs_cfg.GRIZMOS_DIR):
        hs_cfg.write_lock("GRiZMOS")
        nuke.pluginAddPath("GRiZMOS")


if nuke.GUI:
    nuke.tprint(f"Loading Custom Tools by Prasannakumar T Bhat\n{__file__}")
    initAddPath()
else:
    nuke.tprint("skipped (no GUI)")


# nuke.pluginAddPath('./Cattery')
# nuke.ViewerProcess.register("Title_of_Gizmo",nuke.Node,("Your_Saved_Gizmo_Name", ""))
