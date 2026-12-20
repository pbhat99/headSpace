#----------------------------------------------------------------------------------------------------------
#
# AUTOMATICALLY GENERATED FILE TO BE USED BY W_HOTBOX
#
# NAME: to RV
#
#----------------------------------------------------------------------------------------------------------

import glob
import os
import platform
import shlex
import shutil
import subprocess
import nuke


def find_rv_executable():
    rv_path = shutil.which("rv")
    if rv_path:
        return rv_path, []

    system = platform.system()
    candidates = []

    if system == "Windows":
        candidates.append(os.path.join(os.path.expanduser("~"), "bin", "rv.exe"))
        for pattern in (
            r"C:\Program Files\Autodesk\RV*\bin\rv.exe",
            r"C:\Program Files\ShotGrid\RV*\bin\rv.exe",
            r"C:\Program Files\Tweak\RV*\bin\rv.exe",
        ):
            candidates.extend(sorted(glob.glob(pattern), reverse=True))
    elif system == "Darwin":
        candidates.extend([
            os.path.join(os.path.expanduser("~"), "bin", "rv"),
            "/Applications/RV.app/Contents/MacOS/RV",
            os.path.join(os.path.expanduser("~"), "Applications", "RV.app", "Contents", "MacOS", "RV"),
            "/usr/local/bin/rv",
            "/opt/homebrew/bin/rv",
        ])
    else:
        candidates.extend([
            os.path.join(os.path.expanduser("~"), "bin", "rv"),
            "/usr/local/bin/rv",
            "/opt/rv/bin/rv",
        ])

    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate, candidates

    return None, candidates


def open_in_rv():
    rv_path, checked_paths = find_rv_executable()

    if not rv_path:
        fallback_list = "\n".join(checked_paths) if checked_paths else "(none)"
        nuke.message(
            "RV executable 'rv' not found in PATH or fallback locations:\n%s"
            % fallback_list
        )
        return

    selected_reads = nuke.selectedNodes("Read")

    if not selected_reads:
        nuke.message("Please select Read nodes to open in RV.")
        return

    file_paths = []

    for node in selected_reads:
        try:
            path = node["file"].value()
            if path:
                file_paths.append(os.path.normpath(path))
        except Exception:
            pass

    if not file_paths:
        nuke.message("No valid paths found.")
        return

    try:
        # --- Start of Conditional Logic ---
        if len(file_paths) == 2:
            # Two files selected: use -wipe argument
            cmd = [rv_path, "-wipe", "-play"] + file_paths
            print("\nLaunching RV (WIPE mode for 2 files):\n")
        else:
            # One or 3+ files selected: skip -wipe argument
            cmd = [rv_path, "-play"] + file_paths
            print("\nLaunching RV:\n")
        # --- End of Conditional Logic ---

        if os.name == "nt":
            print(subprocess.list2cmdline(cmd))
            subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        else:
            print(" ".join(shlex.quote(arg) for arg in cmd))
            subprocess.Popen(cmd, start_new_session=True)
    except Exception as e:
        nuke.message("Failed launching RV:\n%s" % e)



for i in nuke.selectedNodes():
    open_in_rv()