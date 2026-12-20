# Prasannakumar T Bhat
# This is the main menu.py file to load into nuke

# importing important modules
import inspect
import os
import sys
import nuke
import nukescripts

_HEADSPACE_DIR = os.path.dirname(os.path.abspath(__file__))
if _HEADSPACE_DIR not in sys.path:
    sys.path.insert(0, _HEADSPACE_DIR)

import headspace_config as _hs_cfg

_HEADSPACE_MENU_LABEL = _hs_cfg.get_menu_label()


def menuMaker():
    # Makes menu path using configured top-level label and calling tool's folder name.
    frame = inspect.currentframe()
    caller_file = frame.f_back.f_globals.get("__file__", __file__) if frame and frame.f_back else __file__
    del frame
    folder = os.path.basename(os.path.dirname(os.path.normpath(caller_file)))
    parts = folder.split(" . ")
    if len(parts) > 1:
        sub = "/".join(parts[:-1]) + "/"
        return f"{_HEADSPACE_MENU_LABEL}/{sub}"
    return f"{_HEADSPACE_MENU_LABEL}/"


def openWeb(webLink):
    from webbrowser import open as openUrl
    openUrl(webLink)


def openDoc(docLink):
    from webbrowser import open as openUrl
    openUrl(docLink)


def openHeadspaceManager():
    import headspace_manager
    headspace_manager.open_manager(in_nuke=True)


def _scheduleLockClear():
    try:
        try:
            from PySide6 import QtCore, QtWidgets
        except ImportError:
            from PySide2 import QtCore, QtWidgets
        if QtWidgets.QApplication.instance() is not None:
            QtCore.QTimer.singleShot(0, _hs_cfg.clear_lock)
            return
    except Exception:
        pass
    _hs_cfg.clear_lock()


# Submenu's
p = nuke.menu("Nuke").addMenu(_HEADSPACE_MENU_LABEL)

p.addCommand("Manager", openHeadspaceManager, icon="pbicon.png", index=0)
p.addCommand("-", "", "", index=1)
p.addMenu("DAG", index=2)
p.addMenu("Utilities", index=3)
p.addMenu("Make", index=4)
p.addCommand("-", "", "", index=5)

# Clear startup lock once Nuke's event loop is idle (after all menu.py files load)
_scheduleLockClear()

# ctrl^
# shift+
# alt#

# confirm full file loaded properly
nuke.tprint("pb tools Loaded!")
