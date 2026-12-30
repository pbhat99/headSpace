# by Prasannakumar T Bhat


import os
import subprocess
import sys
import nuke


def _build_launch_cmd(use_nukex, script_path=""):
    nuke_exe = getattr(nuke, "EXE_PATH", "") or sys.executable
    cmd = [nuke_exe]
    if use_nukex:
        cmd.append("--nukex")
    if nuke.env.get("nc"):
        cmd.append("--nc")
    if nuke.env.get("indie"):
        cmd.append("--indie")
    if script_path:
        cmd.append(script_path)
    return cmd


def _save_current_script():
    if nuke.root().knob("name").value():
        try:
            saved = nuke.scriptSave()
        except RuntimeError:
            return False
        if saved is False:
            return False
        return True
    # Untitled script: only force save if modified
    if nuke.modified():
        try:
            saved = nuke.scriptSave()
        except RuntimeError:
            return False
        if saved is False or not nuke.root().knob("name").value():
            return False
    return True


def _relaunch(use_nukex, action_label):
    if not _save_current_script():
        nuke.tprint(f"nukeSwitch: cancelled ({action_label})")
        return

    script_path = nuke.root().knob("name").value() or ""
    cmd = _build_launch_cmd(use_nukex, script_path)
    popen_kwargs = {"close_fds": True}
    if os.name == "posix":
        popen_kwargs["start_new_session"] = True
    elif os.name == "nt":
        popen_kwargs["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        )

    try:
        subprocess.Popen(cmd, **popen_kwargs)
    except Exception as exc:
        nuke.message(f"Failed to relaunch Nuke:\n{exc}")
        return

    print(action_label)
    nuke.executeInMainThread(nuke.scriptExit)


def nukeXSwitch():
    if nuke.env.get("nukex"):
        _relaunch(use_nukex=False, action_label="Close NukeX and launch Nuke")
    else:
        _relaunch(use_nukex=True, action_label="Close Nuke and launch NukeX")


def reLaunchNuke():
    if nuke.env.get("nukex"):
        _relaunch(use_nukex=True, action_label="Re-launch NukeX")
    else:
        _relaunch(use_nukex=False, action_label="Re-launch Nuke")