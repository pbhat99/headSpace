import argparse
import json
import os
import sys
import webbrowser

try:
    from PySide6 import QtCore, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtWidgets

import headspace_config as cfg

GITHUB_URL = "https://github.com/pbhat99/headSpace"
WEBSITE_URL = "https://pbhat99.github.io"
EMAIL_URL = "mailto:pbhat99@gmail.com?subject=Headspace"
NST_GITHUB_URL = "https://github.com/CreativeLyons/NukeSurvivalToolkit_publicRelease"
NDK_GITHUB_URL = "https://github.com/pbhat99/nuke-NDK-pugins"

ITEM_ROLE = QtCore.Qt.UserRole
FLAG_CHECKABLE = QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsUserCheckable


class _CollapsibleGroup(QtWidgets.QWidget):
    toggled = QtCore.Signal(bool)

    def __init__(self, title, expanded=True, parent=None):
        super().__init__(parent)
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(2)

        self._toggle_btn = QtWidgets.QToolButton()
        self._toggle_btn.setText(title)
        self._toggle_btn.setCheckable(True)
        self._toggle_btn.setChecked(expanded)
        self._toggle_btn.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self._toggle_btn.setArrowType(QtCore.Qt.DownArrow if expanded else QtCore.Qt.RightArrow)
        self._toggle_btn.setAutoRaise(True)
        self._toggle_btn.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        font = self._toggle_btn.font()
        font.setBold(True)
        self._toggle_btn.setFont(font)

        self._content = QtWidgets.QWidget()
        self.content_layout = QtWidgets.QVBoxLayout(self._content)
        self.content_layout.setContentsMargins(14, 4, 0, 6)
        self.content_layout.setSpacing(6)
        self._content.setVisible(expanded)

        self._toggle_btn.toggled.connect(self._on_toggled)
        outer.addWidget(self._toggle_btn)
        outer.addWidget(self._content)

    def _on_toggled(self, checked):
        self._toggle_btn.setArrowType(QtCore.Qt.DownArrow if checked else QtCore.Qt.RightArrow)
        self._content.setVisible(checked)
        self.toggled.emit(checked)

    def is_expanded(self):
        return self._toggle_btn.isChecked()

    def set_expanded(self, expanded):
        self._toggle_btn.setChecked(bool(expanded))


def _exec(obj):
    return getattr(obj, "exec", obj.exec_)()


def _checked(state):
    return state == QtCore.Qt.Checked


def _set_checked(item, enabled):
    item.setCheckState(0, QtCore.Qt.Checked if enabled else QtCore.Qt.Unchecked)


class SanitizeGrizmosDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Sanitize GRiZMOS")
        self.resize(1240, 960)
        self._plans = []

        layout = QtWidgets.QVBoxLayout(self)

        # Target folder row
        folder_row = QtWidgets.QHBoxLayout()
        folder_row.addWidget(QtWidgets.QLabel("Folder:"))
        self._folder_edit = QtWidgets.QLineEdit(cfg.GRIZMOS_DIR)
        self._folder_edit.textChanged.connect(self._refresh_preview)
        browse_btn = QtWidgets.QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse_folder)
        folder_row.addWidget(self._folder_edit)
        folder_row.addWidget(browse_btn)
        layout.addLayout(folder_row)

        self._checkboxes = {}
        for key, label in cfg.SANITIZE_TASKS:
            cb = QtWidgets.QCheckBox(label)
            cb.setChecked(True)
            cb.toggled.connect(self._refresh_preview)
            layout.addWidget(cb)
            self._checkboxes[key] = cb

        self._summary_label = QtWidgets.QLabel("")
        layout.addWidget(self._summary_label)

        self._preview = QtWidgets.QPlainTextEdit()
        self._preview.setReadOnly(True)
        self._preview.setLineWrapMode(QtWidgets.QPlainTextEdit.NoWrap)
        layout.addWidget(self._preview)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addStretch()
        self._apply_btn = QtWidgets.QPushButton("Apply")
        cancel_btn = QtWidgets.QPushButton("Cancel")
        self._apply_btn.clicked.connect(self._on_apply)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(self._apply_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

        self._refresh_preview()

    def _browse_folder(self):
        start_dir = self._folder_edit.text().strip() or cfg.GRIZMOS_DIR
        if not os.path.isdir(start_dir):
            start_dir = cfg.GRIZMOS_DIR
        chosen = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Gizmos Folder", start_dir)
        if chosen:
            self._folder_edit.setText(chosen)

    def _options(self):
        return {key: cb.isChecked() for key, cb in self._checkboxes.items()}

    def _refresh_preview(self):
        target_dir = self._folder_edit.text().strip()
        if not target_dir or not os.path.isdir(target_dir):
            self._plans = []
            self._summary_label.setText("Folder not found.")
            self._preview.setPlainText("")
            self._apply_btn.setEnabled(False)
            return

        options = self._options()
        if not any(options.values()):
            self._plans = []
            self._summary_label.setText("Select at least one task.")
            self._preview.setPlainText("")
            self._apply_btn.setEnabled(False)
            return

        self._plans = cfg.scan_grizmo_sanitize(options, target_dir=target_dir)
        lines = []
        for plan in self._plans:
            parts = list(plan["changes"])
            if plan["skip_reason"]:
                parts.append(f"SKIP: {plan['skip_reason']}")
            lines.append(f"{plan['rel']}  [{', '.join(parts)}]")

        count = sum(1 for p in self._plans if p["text_changed"] or p["new_path"] != p["path"])
        skipped = sum(1 for p in self._plans if p["skip_reason"] and not p["text_changed"])
        summary = f"{count} file(s) will be affected."
        if skipped:
            summary += f" ({skipped} rename(s) skipped)"
        self._summary_label.setText(summary)
        self._preview.setPlainText("\n".join(lines) if lines else "No files need changes.")
        self._apply_btn.setEnabled(count > 0)

    def _on_apply(self):
        if not self._plans:
            return
        result = cfg.apply_grizmo_sanitize(self._plans)
        msg = (
            f"Done.\n"
            f"Content updated: {result['updated']} file(s)\n"
            f"Renamed (.nk -> .gizmo): {result['renamed']} file(s)"
        )
        if result["skipped"]:
            msg += f"\nSkipped: {len(result['skipped'])}"
        if result["errors"]:
            msg += f"\nErrors: {len(result['errors'])}\n" + "\n".join(result["errors"][:5])
        QtWidgets.QMessageBox.information(self, "Sanitize GRiZMOS", msg)
        self._refresh_preview()


class HeadspaceManagerDialog(QtWidgets.QDialog):
    def __init__(
        self,
        config,
        tools,
        grizmos,
        new_tools=None,
        reason="",
        lock_info="",
        in_nuke=False,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Headspace Manager")
        self.resize(500, 560)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.WindowStaysOnTopHint)

        self._config = config
        self._new_tools = set(new_tools or [])
        self._updating = False
        self._tool_items = {}
        self._grizmo_items = {}

        # Updater state
        self._entries = []
        self._nst_entries = []
        self._nst_fetched = False
        self._ndk_entries = []
        self._ndk_fetched = False
        self._fetch_thread = None
        self._fetch_worker = None
        self._nst_fetch_thread = None
        self._nst_fetch_worker = None
        self._ndk_fetch_thread = None
        self._ndk_fetch_worker = None
        self._update_thread = None
        self._update_worker = None
        self._active_status_label = None
        self._repo_updating = False

        layout = QtWidgets.QVBoxLayout(self)

        # Status message (only when triggered automatically)
        status_text = self._build_status_text(reason, lock_info)
        if status_text:
            status_label = QtWidgets.QLabel(status_text)
            status_label.setWordWrap(True)
            layout.addWidget(status_label)

        # Menu label row
        menu_row = QtWidgets.QHBoxLayout()
        menu_row.addWidget(QtWidgets.QLabel("Menu Label:"))
        self._menu_edit = QtWidgets.QLineEdit(cfg.get_menu_label(config))
        menu_row.addWidget(self._menu_edit)
        layout.addLayout(menu_row)

        # Tabs (About | pyTOOLS | GRiZMOS), evenly spaced across full width
        self._tabs = QtWidgets.QTabWidget()
        self._tabs.tabBar().setExpanding(True)
        self._tabs.tabBar().setUsesScrollButtons(False)

        about_tab = self._build_about_tab()
        self._tabs.addTab(about_tab, "About")

        self._tools_tree = self._build_tools_tree(tools, config.get("tools", {}))
        self._tabs.addTab(self._tools_tree, "pyTOOLS")

        grizmos_tab = QtWidgets.QWidget()
        grizmos_layout = QtWidgets.QVBoxLayout(grizmos_tab)
        grizmos_layout.addWidget(
            QtWidgets.QLabel("Disabling a parent folder also skips its subfolders.")
        )
        self._grizmos_tree = self._build_grizmos_tree(grizmos, config.get("grizmos", {}))
        grizmos_layout.addWidget(self._grizmos_tree)
        if in_nuke:
            sanitize_btn = QtWidgets.QPushButton("Sanitize...")
            sanitize_btn.clicked.connect(self._open_sanitize_dialog)
            grizmos_layout.addWidget(sanitize_btn)
        self._tabs.addTab(grizmos_tab, "GRiZMOS")

        self._tabs.currentChanged.connect(self._on_tab_changed)
        layout.addWidget(self._tabs)

        # Unified progress bar just above Save / Cancel
        self._progress = QtWidgets.QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        layout.addWidget(self._progress)

        # Buttons
        btn_row = QtWidgets.QHBoxLayout()
        self._enable_all_btn = QtWidgets.QPushButton("Enable All")
        self._disable_all_btn = QtWidgets.QPushButton("Disable All")
        self._save_btn = QtWidgets.QPushButton("Save")
        self._cancel_btn = QtWidgets.QPushButton("Cancel")

        self._enable_all_btn.clicked.connect(lambda: self._set_all_current_tab(True))
        self._disable_all_btn.clicked.connect(lambda: self._set_all_current_tab(False))
        self._save_btn.clicked.connect(self.accept)
        self._cancel_btn.clicked.connect(self.reject)

        btn_row.addWidget(self._enable_all_btn)
        btn_row.addWidget(self._disable_all_btn)
        btn_row.addStretch()
        btn_row.addWidget(self._save_btn)
        btn_row.addWidget(self._cancel_btn)
        layout.addLayout(btn_row)

        self._on_tab_changed(self._tabs.currentIndex())
        self._fetch_versions()

    def _build_about_tab(self):
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)

        tab = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(tab)

        layout.addWidget(QtWidgets.QLabel("<b>HeadSpace</b>"))
        self._about_label = QtWidgets.QLabel("")
        self._about_label.setWordWrap(True)
        layout.addWidget(self._about_label)
        self._refresh_about_label(cfg.get_version_info())

        links_row = QtWidgets.QHBoxLayout()
        github_btn = QtWidgets.QPushButton("GitHub")
        github_btn.clicked.connect(lambda: webbrowser.open(GITHUB_URL))
        website_btn = QtWidgets.QPushButton("Website")
        website_btn.clicked.connect(lambda: webbrowser.open(WEBSITE_URL))
        email_btn = QtWidgets.QPushButton("Email")
        email_btn.clicked.connect(lambda: webbrowser.open(EMAIL_URL))
        links_row.addWidget(github_btn)
        links_row.addWidget(website_btn)
        links_row.addWidget(email_btn)
        links_row.addStretch()
        layout.addLayout(links_row)

        layout.addSpacing(8)
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setFrameShadow(QtWidgets.QFrame.Sunken)
        layout.addWidget(sep)
        layout.addSpacing(4)

        # Foldable HeadSpace Update section (unfolded by default)
        self._hs_group = _CollapsibleGroup("HeadSpace Update", expanded=True)
        hs_layout = self._hs_group.content_layout

        combo_row = QtWidgets.QHBoxLayout()
        self._version_combo = QtWidgets.QComboBox()
        self._version_combo.setEnabled(False)
        self._refresh_btn = QtWidgets.QPushButton("Refresh")
        self._refresh_btn.clicked.connect(self._fetch_versions)
        combo_row.addWidget(self._version_combo, 1)
        combo_row.addWidget(self._refresh_btn)
        hs_layout.addLayout(combo_row)

        self._update_status_label = QtWidgets.QLabel(
            self._format_installed_text(cfg.get_version_info())
        )
        self._update_status_label.setWordWrap(True)
        hs_layout.addWidget(self._update_status_label)

        update_row = QtWidgets.QHBoxLayout()
        update_row.addStretch()
        self._update_btn = QtWidgets.QPushButton("Replace")
        self._update_btn.setEnabled(False)
        self._update_btn.clicked.connect(self._start_update)
        update_row.addWidget(self._update_btn)
        hs_layout.addLayout(update_row)
        layout.addWidget(self._hs_group)

        sep2 = QtWidgets.QFrame()
        sep2.setFrameShape(QtWidgets.QFrame.HLine)
        sep2.setFrameShadow(QtWidgets.QFrame.Sunken)
        layout.addWidget(sep2)

        # Foldable Nuke Survival Toolkit section (collapsed by default)
        self._nst_group = _CollapsibleGroup("Nuke Survival Toolkit", expanded=False)
        self._nst_group.toggled.connect(self._on_nst_group_toggled)
        nst_layout = self._nst_group.content_layout

        nst_combo_row = QtWidgets.QHBoxLayout()
        self._nst_version_combo = QtWidgets.QComboBox()
        self._nst_version_combo.setEnabled(False)
        self._nst_refresh_btn = QtWidgets.QPushButton("Refresh")
        self._nst_refresh_btn.clicked.connect(self._fetch_nst_versions)
        nst_combo_row.addWidget(self._nst_version_combo, 1)
        nst_combo_row.addWidget(self._nst_refresh_btn)
        nst_layout.addLayout(nst_combo_row)

        nst_info = cfg.get_nst_version_info()
        self._nst_status_label = QtWidgets.QLabel(self._format_nst_installed_text(nst_info))
        self._nst_status_label.setWordWrap(True)
        nst_layout.addWidget(self._nst_status_label)

        nst_action_row = QtWidgets.QHBoxLayout()
        nst_github_btn = QtWidgets.QPushButton("GitHub")
        nst_github_btn.clicked.connect(lambda: webbrowser.open(NST_GITHUB_URL))
        nst_action_row.addWidget(nst_github_btn)
        nst_action_row.addStretch()
        self._nst_remove_btn = QtWidgets.QPushButton("Remove")
        self._nst_remove_btn.setVisible(nst_info["installed"])
        self._nst_remove_btn.setEnabled(nst_info["installed"])
        self._nst_remove_btn.clicked.connect(self._remove_nst)
        nst_action_row.addWidget(self._nst_remove_btn)
        self._nst_action_btn = QtWidgets.QPushButton("Replace" if nst_info["installed"] else "Install")
        self._nst_action_btn.setEnabled(False)
        self._nst_action_btn.clicked.connect(self._start_nst_update)
        nst_action_row.addWidget(self._nst_action_btn)
        nst_layout.addLayout(nst_action_row)
        layout.addWidget(self._nst_group)

        sep3 = QtWidgets.QFrame()
        sep3.setFrameShape(QtWidgets.QFrame.HLine)
        sep3.setFrameShadow(QtWidgets.QFrame.Sunken)
        layout.addWidget(sep3)

        # Foldable Nuke NDK Plugins section (OS-filtered, collapsed by default)
        os_label = cfg.get_current_os_info()[2]
        ndk_title = f"Nuke NDK Plugins ({os_label})" if os_label else "Nuke NDK Plugins"
        self._ndk_group = _CollapsibleGroup(ndk_title, expanded=False)
        self._ndk_group.toggled.connect(self._on_ndk_group_toggled)
        ndk_layout = self._ndk_group.content_layout

        ndk_combo_row = QtWidgets.QHBoxLayout()
        self._ndk_version_combo = QtWidgets.QComboBox()
        self._ndk_version_combo.setEnabled(False)
        self._ndk_refresh_btn = QtWidgets.QPushButton("Refresh")
        self._ndk_refresh_btn.clicked.connect(self._fetch_ndk_versions)
        ndk_combo_row.addWidget(self._ndk_version_combo, 1)
        ndk_combo_row.addWidget(self._ndk_refresh_btn)
        ndk_layout.addLayout(ndk_combo_row)

        ndk_info = cfg.get_ndk_version_info()
        self._ndk_status_label = QtWidgets.QLabel(self._format_nst_installed_text(ndk_info))
        self._ndk_status_label.setWordWrap(True)
        ndk_layout.addWidget(self._ndk_status_label)

        ndk_action_row = QtWidgets.QHBoxLayout()
        ndk_github_btn = QtWidgets.QPushButton("GitHub")
        ndk_github_btn.clicked.connect(lambda: webbrowser.open(NDK_GITHUB_URL))
        ndk_action_row.addWidget(ndk_github_btn)
        ndk_action_row.addStretch()
        self._ndk_remove_btn = QtWidgets.QPushButton("Remove")
        self._ndk_remove_btn.setVisible(ndk_info["installed"])
        self._ndk_remove_btn.setEnabled(ndk_info["installed"])
        self._ndk_remove_btn.clicked.connect(self._remove_ndk)
        ndk_action_row.addWidget(self._ndk_remove_btn)
        self._ndk_action_btn = QtWidgets.QPushButton("Replace" if ndk_info["installed"] else "Install")
        self._ndk_action_btn.setEnabled(False)
        self._ndk_action_btn.clicked.connect(self._start_ndk_update)
        ndk_action_row.addWidget(self._ndk_action_btn)
        ndk_layout.addLayout(ndk_action_row)
        layout.addWidget(self._ndk_group)

        layout.addStretch()
        scroll.setWidget(tab)
        return scroll

    def _on_nst_group_toggled(self, expanded):
        if expanded and not self._nst_fetched:
            self._fetch_nst_versions()

    def _on_ndk_group_toggled(self, expanded):
        if expanded and not self._ndk_fetched:
            self._fetch_ndk_versions()

    def _format_installed_text(self, info):
        ver = info.get("version", "Unknown")
        channel = info.get("channel", "")
        commit = info.get("commit", "")
        updated = info.get("last_updated", "")
        meta = ver
        if channel == "nightly" and commit:
            meta += f" (nightly, {commit})"
        elif commit:
            meta += f" ({commit})"
        if updated and updated != "Unknown":
            meta += f" — {updated}"
        return f"Installed: {meta}"

    def _format_nst_installed_text(self, info):
        if not info.get("installed"):
            return "Not installed"
        ver = info.get("version", "Unknown")
        channel = info.get("channel", "")
        commit = info.get("commit", "")
        updated = info.get("last_updated", "")
        meta = ver
        if channel == "nightly" and commit:
            meta += f" (nightly, {commit})"
        elif commit:
            meta += f" ({commit})"
        if updated:
            meta += f" — {updated}"
        return f"Installed: {meta}"

    def _on_tab_changed(self, index):
        is_list_tab = index in (1, 2)
        self._enable_all_btn.setVisible(is_list_tab)
        self._disable_all_btn.setVisible(is_list_tab)

    def _refresh_about_label(self, info):
        ver = info.get("version", "Unknown")
        channel = info.get("channel", "")
        commit = info.get("commit", "")
        updated = info.get("last_updated", "Unknown")
        meta = ver
        if channel == "nightly" and commit:
            meta += f" (nightly, {commit})"
        elif commit:
            meta += f" ({commit})"
        self._about_label.setText(
            f"Version: {meta}\n"
            f"Last Updated: {updated}\n"
            f"Collected by: Prasannakumar T Bhat\n"
            f"Location: {cfg.REPO_ROOT}"
        )

    def _set_update_controls_enabled(self, enabled):
        self._refresh_btn.setEnabled(enabled)
        self._update_btn.setEnabled(enabled and bool(self._entries))
        self._version_combo.setEnabled(enabled and bool(self._entries))
        self._nst_refresh_btn.setEnabled(enabled)
        self._nst_remove_btn.setEnabled(enabled and cfg.is_nst_installed())
        self._nst_action_btn.setEnabled(enabled and bool(self._nst_entries))
        self._nst_version_combo.setEnabled(enabled and bool(self._nst_entries))
        self._ndk_refresh_btn.setEnabled(enabled)
        self._ndk_remove_btn.setEnabled(enabled and cfg.is_ndk_installed())
        self._ndk_action_btn.setEnabled(enabled and bool(self._ndk_entries))
        self._ndk_version_combo.setEnabled(enabled and bool(self._ndk_entries))
        self._save_btn.setEnabled(enabled)
        self._cancel_btn.setEnabled(enabled)

    def _fetch_versions(self):
        if self._repo_updating or (self._fetch_thread is not None and self._fetch_thread.isRunning()):
            return
        self._refresh_btn.setEnabled(False)
        self._update_btn.setEnabled(False)
        self._version_combo.setEnabled(False)
        self._version_combo.clear()
        self._update_status_label.setText("Fetching releases from GitHub...")

        self._fetch_thread = QtCore.QThread(self)
        self._fetch_worker = _FetchVersionsWorker(cfg.GITHUB_REPO, cfg.GITHUB_BRANCH)
        self._fetch_worker.moveToThread(self._fetch_thread)
        self._fetch_thread.started.connect(self._fetch_worker.run)
        self._fetch_worker.finished.connect(self._on_versions_loaded)
        self._fetch_worker.failed.connect(self._on_versions_failed)
        self._fetch_worker.finished.connect(self._fetch_thread.quit)
        self._fetch_worker.failed.connect(self._fetch_thread.quit)
        self._fetch_thread.start()

    def _on_versions_loaded(self, entries):
        self._entries = entries
        self._version_combo.clear()
        for entry in entries:
            self._version_combo.addItem(entry["label"])
        if entries:
            self._version_combo.setCurrentIndex(0)  # Nightly selected by default
            self._version_combo.setEnabled(not self._repo_updating)
            self._update_btn.setEnabled(not self._repo_updating)
            self._update_status_label.setText(self._format_installed_text(cfg.get_version_info()))
        else:
            self._update_status_label.setText("No versions found.")
        self._refresh_btn.setEnabled(not self._repo_updating)

    def _on_versions_failed(self, err):
        self._refresh_btn.setEnabled(not self._repo_updating)
        self._update_status_label.setText(f"Could not fetch from GitHub: {err}")

    def _fetch_nst_versions(self):
        if self._repo_updating or (
            self._nst_fetch_thread is not None and self._nst_fetch_thread.isRunning()
        ):
            return
        self._nst_fetched = True
        self._nst_refresh_btn.setEnabled(False)
        self._nst_action_btn.setEnabled(False)
        self._nst_version_combo.setEnabled(False)
        self._nst_version_combo.clear()
        self._nst_status_label.setText("Fetching releases from GitHub...")

        self._nst_fetch_thread = QtCore.QThread(self)
        self._nst_fetch_worker = _FetchVersionsWorker(cfg.NST_GITHUB_REPO, cfg.NST_GITHUB_BRANCH)
        self._nst_fetch_worker.moveToThread(self._nst_fetch_thread)
        self._nst_fetch_thread.started.connect(self._nst_fetch_worker.run)
        self._nst_fetch_worker.finished.connect(self._on_nst_versions_loaded)
        self._nst_fetch_worker.failed.connect(self._on_nst_versions_failed)
        self._nst_fetch_worker.finished.connect(self._nst_fetch_thread.quit)
        self._nst_fetch_worker.failed.connect(self._nst_fetch_thread.quit)
        self._nst_fetch_thread.start()

    def _on_nst_versions_loaded(self, entries):
        self._nst_entries = entries
        self._nst_version_combo.clear()
        for entry in entries:
            self._nst_version_combo.addItem(entry["label"])
        nst_info = cfg.get_nst_version_info()
        self._nst_remove_btn.setVisible(nst_info["installed"])
        self._nst_remove_btn.setEnabled(not self._repo_updating and nst_info["installed"])
        self._nst_action_btn.setText("Replace" if nst_info["installed"] else "Install")
        if entries:
            self._nst_version_combo.setCurrentIndex(0)  # Nightly selected by default
            self._nst_version_combo.setEnabled(not self._repo_updating)
            self._nst_action_btn.setEnabled(not self._repo_updating)
            self._nst_status_label.setText(self._format_nst_installed_text(nst_info))
        else:
            self._nst_status_label.setText("No versions found.")
        self._nst_refresh_btn.setEnabled(not self._repo_updating)

    def _on_nst_versions_failed(self, err):
        self._nst_refresh_btn.setEnabled(not self._repo_updating)
        self._nst_status_label.setText(f"Could not fetch from GitHub: {err}")

    def _fetch_ndk_versions(self):
        if self._repo_updating or (
            self._ndk_fetch_thread is not None and self._ndk_fetch_thread.isRunning()
        ):
            return
        self._ndk_fetched = True
        self._ndk_refresh_btn.setEnabled(False)
        self._ndk_action_btn.setEnabled(False)
        self._ndk_version_combo.setEnabled(False)
        self._ndk_version_combo.clear()
        self._ndk_status_label.setText("Fetching releases from GitHub...")

        self._ndk_fetch_thread = QtCore.QThread(self)
        self._ndk_fetch_worker = _FetchVersionsWorker(fetcher=cfg.fetch_ndk_versions)
        self._ndk_fetch_worker.moveToThread(self._ndk_fetch_thread)
        self._ndk_fetch_thread.started.connect(self._ndk_fetch_worker.run)
        self._ndk_fetch_worker.finished.connect(self._on_ndk_versions_loaded)
        self._ndk_fetch_worker.failed.connect(self._on_ndk_versions_failed)
        self._ndk_fetch_worker.finished.connect(self._ndk_fetch_thread.quit)
        self._ndk_fetch_worker.failed.connect(self._ndk_fetch_thread.quit)
        self._ndk_fetch_thread.start()

    def _on_ndk_versions_loaded(self, entries):
        self._ndk_entries = entries
        self._ndk_version_combo.clear()
        for entry in entries:
            self._ndk_version_combo.addItem(entry["label"])
        ndk_info = cfg.get_ndk_version_info()
        self._ndk_remove_btn.setVisible(ndk_info["installed"])
        self._ndk_remove_btn.setEnabled(not self._repo_updating and ndk_info["installed"])
        self._ndk_action_btn.setText("Replace" if ndk_info["installed"] else "Install")
        if entries:
            self._ndk_version_combo.setCurrentIndex(0)  # Nightly selected by default
            self._ndk_version_combo.setEnabled(not self._repo_updating)
            self._ndk_action_btn.setEnabled(not self._repo_updating)
            self._ndk_status_label.setText(self._format_nst_installed_text(ndk_info))
        else:
            os_label = cfg.get_current_os_info()[2]
            self._ndk_status_label.setText(f"No builds found for {os_label}.")
        self._ndk_refresh_btn.setEnabled(not self._repo_updating)

    def _on_ndk_versions_failed(self, err):
        self._ndk_refresh_btn.setEnabled(not self._repo_updating)
        self._ndk_status_label.setText(f"Could not fetch from GitHub: {err}")

    def _start_update(self):
        idx = self._version_combo.currentIndex()
        if idx < 0 or idx >= len(self._entries) or self._repo_updating:
            return
        entry = self._entries[idx]
        reply = QtWidgets.QMessageBox.question(
            self,
            "Replace HeadSpace",
            f"Replace all files in:\n{cfg.REPO_ROOT}\n\n"
            f"with: {entry['label']}\n\n"
            "HeadspaceConfig.json, version.json, installed extra repos, and .git (if present) will be preserved.",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No,
        )
        if reply != QtWidgets.QMessageBox.Yes:
            return

        self._repo_updating = True
        self._active_status_label = self._update_status_label
        self._set_update_controls_enabled(False)
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._update_status_label.setText("Starting update...")

        self._update_thread = QtCore.QThread(self)
        self._update_worker = _UpdateRepoWorker(entry, target="headspace")
        self._update_worker.moveToThread(self._update_thread)
        self._update_thread.started.connect(self._update_worker.run)
        self._update_worker.progress.connect(self._on_update_progress)
        self._update_worker.finished.connect(self._on_update_finished)
        self._update_worker.failed.connect(self._on_update_failed)
        self._update_worker.finished.connect(self._update_thread.quit)
        self._update_worker.failed.connect(self._update_thread.quit)
        self._update_thread.start()

    def _start_nst_update(self):
        idx = self._nst_version_combo.currentIndex()
        if idx < 0 or idx >= len(self._nst_entries) or self._repo_updating:
            return
        entry = self._nst_entries[idx]
        was_installed = cfg.is_nst_installed()
        action = "Replace" if was_installed else "Install"
        detail = (
            f"Replace:\n{cfg.NST_DIR}\n\nwith: {entry['label']}"
            if was_installed
            else f"Download into:\n{cfg.NST_DIR}\n\nand add:\n{cfg.NST_PLUGIN_LINE}\nto {cfg.ROOT_INIT_PATH}"
        )
        reply = QtWidgets.QMessageBox.question(
            self,
            f"{action} Nuke Survival Toolkit",
            detail,
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No,
        )
        if reply != QtWidgets.QMessageBox.Yes:
            return

        self._repo_updating = True
        self._active_status_label = self._nst_status_label
        self._set_update_controls_enabled(False)
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._nst_status_label.setText(f"Starting {action.lower()}...")

        self._update_thread = QtCore.QThread(self)
        self._update_worker = _UpdateRepoWorker(entry, target="nst")
        self._update_worker.moveToThread(self._update_thread)
        self._update_thread.started.connect(self._update_worker.run)
        self._update_worker.progress.connect(self._on_update_progress)
        self._update_worker.finished.connect(self._on_nst_update_finished)
        self._update_worker.failed.connect(self._on_update_failed)
        self._update_worker.finished.connect(self._update_thread.quit)
        self._update_worker.failed.connect(self._update_thread.quit)
        self._update_thread.start()

    def _start_ndk_update(self):
        idx = self._ndk_version_combo.currentIndex()
        if idx < 0 or idx >= len(self._ndk_entries) or self._repo_updating:
            return
        entry = self._ndk_entries[idx]
        was_installed = cfg.is_ndk_installed()
        action = "Replace" if was_installed else "Install"
        detail = (
            f"Replace:\n{cfg.NDK_DIR}\n\nwith: {entry['label']}"
            if was_installed
            else f"Download into:\n{cfg.NDK_DIR}\n\nand add:\n{cfg.NDK_PLUGIN_LINE}\nto {cfg.ROOT_INIT_PATH}"
        )
        reply = QtWidgets.QMessageBox.question(
            self,
            f"{action} Nuke NDK Plugins",
            detail,
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No,
        )
        if reply != QtWidgets.QMessageBox.Yes:
            return

        self._repo_updating = True
        self._active_status_label = self._ndk_status_label
        self._set_update_controls_enabled(False)
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._ndk_status_label.setText(f"Starting {action.lower()}...")

        self._update_thread = QtCore.QThread(self)
        self._update_worker = _UpdateRepoWorker(entry, target="ndk")
        self._update_worker.moveToThread(self._update_thread)
        self._update_thread.started.connect(self._update_worker.run)
        self._update_worker.progress.connect(self._on_update_progress)
        self._update_worker.finished.connect(self._on_ndk_update_finished)
        self._update_worker.failed.connect(self._on_update_failed)
        self._update_worker.finished.connect(self._update_thread.quit)
        self._update_worker.failed.connect(self._update_thread.quit)
        self._update_thread.start()

    def _on_update_progress(self, pct, msg):
        if pct < 0:
            self._progress.setRange(0, 0)
        else:
            if self._progress.maximum() == 0:
                self._progress.setRange(0, 100)
            self._progress.setValue(pct)
        target_label = self._active_status_label or self._update_status_label
        target_label.setText(msg)

    def _on_update_finished(self, ver_data):
        self._repo_updating = False
        self._active_status_label = None
        self._set_update_controls_enabled(True)
        self._progress.setRange(0, 100)
        self._progress.setValue(100)
        self._refresh_about_label(ver_data)
        self._update_status_label.setText(
            f"Replaced! {ver_data['version']} ({ver_data['last_updated']}). Restart Nuke to apply changes."
        )
        QtWidgets.QMessageBox.information(
            self,
            "Update Complete",
            f"HeadSpace replaced with {ver_data['version']} ({ver_data['last_updated']}).\n"
            "Restart Nuke to apply changes.",
        )

    def _remove_nst(self):
        if self._repo_updating:
            return
        reply = QtWidgets.QMessageBox.question(
            self,
            "Remove Nuke Survival Toolkit",
            f"Delete:\n{cfg.NST_DIR}\n\n"
            f"remove:\n{cfg.NST_PLUGIN_LINE}\nfrom {cfg.ROOT_INIT_PATH}\n\n"
            "and clear its entry from version.json?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No,
        )
        if reply != QtWidgets.QMessageBox.Yes:
            return
        try:
            cfg.remove_nst()
        except Exception as exc:
            QtWidgets.QMessageBox.critical(self, "Remove Failed", str(exc))
            return
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._nst_remove_btn.setVisible(False)
        self._nst_remove_btn.setEnabled(False)
        self._nst_action_btn.setText("Install")
        self._nst_status_label.setText("Removed! Restart Nuke to apply changes.")
        QtWidgets.QMessageBox.information(
            self,
            "Nuke Survival Toolkit",
            "Nuke Survival Toolkit removed.\nRestart Nuke to apply changes.",
        )

    def _on_nst_update_finished(self, ver_data):
        self._repo_updating = False
        self._active_status_label = None
        self._set_update_controls_enabled(True)
        self._progress.setRange(0, 100)
        self._progress.setValue(100)
        self._nst_remove_btn.setVisible(True)
        self._nst_remove_btn.setEnabled(True)
        self._nst_action_btn.setText("Replace")
        verb = "Replaced!" if ver_data.get("replaced") else "Installed!"
        self._nst_status_label.setText(
            f"{verb} {ver_data['version']} ({ver_data['last_updated']}). Restart Nuke to apply changes."
        )
        QtWidgets.QMessageBox.information(
            self,
            "Nuke Survival Toolkit",
            f"Nuke Survival Toolkit {verb.lower()[:-1]}: {ver_data['version']} ({ver_data['last_updated']}).\n"
            "Restart Nuke to apply changes.",
        )

    def _remove_ndk(self):
        if self._repo_updating:
            return
        reply = QtWidgets.QMessageBox.question(
            self,
            "Remove Nuke NDK Plugins",
            f"Delete:\n{cfg.NDK_DIR}\n\n"
            f"remove:\n{cfg.NDK_PLUGIN_LINE}\nfrom {cfg.ROOT_INIT_PATH}\n\n"
            "and clear its entry from version.json?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No,
        )
        if reply != QtWidgets.QMessageBox.Yes:
            return
        try:
            cfg.remove_ndk()
        except Exception as exc:
            QtWidgets.QMessageBox.critical(self, "Remove Failed", str(exc))
            return
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._ndk_remove_btn.setVisible(False)
        self._ndk_remove_btn.setEnabled(False)
        self._ndk_action_btn.setText("Install")
        self._ndk_status_label.setText("Removed! Restart Nuke to apply changes.")
        QtWidgets.QMessageBox.information(
            self,
            "Nuke NDK Plugins",
            "Nuke NDK Plugins removed.\nRestart Nuke to apply changes.",
        )

    def _on_ndk_update_finished(self, ver_data):
        self._repo_updating = False
        self._active_status_label = None
        self._set_update_controls_enabled(True)
        self._progress.setRange(0, 100)
        self._progress.setValue(100)
        self._ndk_remove_btn.setVisible(True)
        self._ndk_remove_btn.setEnabled(True)
        self._ndk_action_btn.setText("Replace")
        verb = "Replaced!" if ver_data.get("replaced") else "Installed!"
        self._ndk_status_label.setText(
            f"{verb} {ver_data['version']} ({ver_data['last_updated']}). Restart Nuke to apply changes."
        )
        QtWidgets.QMessageBox.information(
            self,
            "Nuke NDK Plugins",
            f"Nuke NDK Plugins {verb.lower()[:-1]}: {ver_data['version']} ({ver_data['last_updated']}).\n"
            "Restart Nuke to apply changes.",
        )

    def _on_update_failed(self, err):
        target_label = self._active_status_label or self._update_status_label
        self._repo_updating = False
        self._active_status_label = None
        self._set_update_controls_enabled(True)
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        target_label.setText(f"Update failed: {err}")
        QtWidgets.QMessageBox.critical(self, "Update Failed", str(err))

    def closeEvent(self, event):
        if self._repo_updating:
            event.ignore()
            return
        for thread in (self._fetch_thread, self._nst_fetch_thread, self._ndk_fetch_thread):
            if thread is not None and thread.isRunning():
                thread.quit()
                thread.wait(2000)
        super().closeEvent(event)

    def _open_sanitize_dialog(self):
        dlg = SanitizeGrizmosDialog(parent=self)
        _exec(dlg)

    def _build_status_text(self, reason, lock_info):
        if reason == "safe_mode":
            msg = "Safe Mode active. Disable any problematic tool and click Save."
            if lock_info:
                msg += f"\nReason: {lock_info}"
            return msg
        if reason == "first_run":
            return "First run: review tools and menu label, then click Save."
        if reason == "new_tools":
            count = len(self._new_tools)
            return f"{count} new tool folder(s) detected. Review items marked (new) and click Save."
        return ""

    def _build_tools_tree(self, tools, tool_states):
        tree = QtWidgets.QTreeWidget()
        tree.setHeaderHidden(True)

        grouped = {}
        for folder in tools:
            if " . " in folder:
                category, label = folder.split(" . ", 1)
            else:
                category, label = "General", folder
            grouped.setdefault(category, []).append((folder, label))

        for category in sorted(grouped.keys(), key=lambda s: s.lower()):
            cat_item = QtWidgets.QTreeWidgetItem(tree, [category])
            cat_item.setFlags(FLAG_CHECKABLE)
            all_checked = True
            for folder, label in sorted(grouped[category], key=lambda pair: pair[1].lower()):
                display = f"{label} (new)" if folder in self._new_tools else label
                child = QtWidgets.QTreeWidgetItem(cat_item, [display])
                child.setFlags(FLAG_CHECKABLE)
                child.setData(0, ITEM_ROLE, folder)
                enabled = tool_states.get(folder, True)
                _set_checked(child, enabled)
                self._tool_items[folder] = child
                if not enabled:
                    all_checked = False
            _set_checked(cat_item, all_checked)
            cat_item.setExpanded(True)

        tree.itemChanged.connect(self._on_tool_item_changed)
        return tree

    def _on_tool_item_changed(self, item, column):
        if self._updating or column != 0:
            return
        self._updating = True
        try:
            folder = item.data(0, ITEM_ROLE)
            if folder is None:
                # Category toggled: propagate to children
                checked = _checked(item.checkState(0))
                for i in range(item.childCount()):
                    _set_checked(item.child(i), checked)
            else:
                parent = item.parent()
                if parent is not None:
                    all_checked = all(
                        _checked(parent.child(i).checkState(0))
                        for i in range(parent.childCount())
                    )
                    _set_checked(parent, all_checked)
        finally:
            self._updating = False

    def _build_grizmos_tree(self, grizmos, grizmo_states):
        tree = QtWidgets.QTreeWidget()
        tree.setHeaderHidden(True)

        level1_items = {}
        for rel_path in grizmos:
            parts = rel_path.split("/")
            enabled = grizmo_states.get(rel_path, True)
            if len(parts) == 1:
                item = QtWidgets.QTreeWidgetItem(tree, [parts[0]])
                item.setFlags(FLAG_CHECKABLE)
                item.setData(0, ITEM_ROLE, rel_path)
                _set_checked(item, enabled)
                item.setExpanded(True)
                level1_items[parts[0]] = item
                self._grizmo_items[rel_path] = item
            elif len(parts) == 2:
                parent = level1_items.get(parts[0])
                if parent is None:
                    parent = QtWidgets.QTreeWidgetItem(tree, [parts[0]])
                    parent.setFlags(FLAG_CHECKABLE)
                    parent.setData(0, ITEM_ROLE, parts[0])
                    _set_checked(parent, grizmo_states.get(parts[0], True))
                    parent.setExpanded(True)
                    level1_items[parts[0]] = parent
                    self._grizmo_items[parts[0]] = parent
                child = QtWidgets.QTreeWidgetItem(parent, [parts[1]])
                child.setFlags(FLAG_CHECKABLE)
                child.setData(0, ITEM_ROLE, rel_path)
                _set_checked(child, enabled)
                self._grizmo_items[rel_path] = child

        return tree

    def _set_all_current_tab(self, enabled):
        self._updating = True
        try:
            idx = self._tabs.currentIndex()
            if idx == 1:
                for i in range(self._tools_tree.topLevelItemCount()):
                    cat_item = self._tools_tree.topLevelItem(i)
                    _set_checked(cat_item, enabled)
                    for j in range(cat_item.childCount()):
                        _set_checked(cat_item.child(j), enabled)
            elif idx == 2:
                for item in self._grizmo_items.values():
                    _set_checked(item, enabled)
        finally:
            self._updating = False

    def result_config(self):
        menu_label = self._menu_edit.text().strip() or cfg.DEFAULT_MENU_LABEL
        return {
            "version": cfg.CONFIG_VERSION,
            "menu_label": menu_label,
            "tools": {
                folder: _checked(item.checkState(0))
                for folder, item in sorted(self._tool_items.items(), key=lambda p: p[0].lower())
            },
            "grizmos": {
                rel: _checked(item.checkState(0))
                for rel, item in sorted(self._grizmo_items.items(), key=lambda p: p[0].lower())
            },
        }


class _FetchVersionsWorker(QtCore.QObject):
    finished = QtCore.Signal(list)
    failed = QtCore.Signal(str)

    def __init__(self, repo=cfg.GITHUB_REPO, branch=cfg.GITHUB_BRANCH, fetcher=None):
        super().__init__()
        self._repo = repo
        self._branch = branch
        self._fetcher = fetcher

    def run(self):
        try:
            if self._fetcher is not None:
                entries = self._fetcher()
            else:
                entries = cfg.fetch_github_versions(repo=self._repo, branch=self._branch)
            self.finished.emit(entries)
        except Exception as exc:
            self.failed.emit(str(exc))


class _UpdateRepoWorker(QtCore.QObject):
    progress = QtCore.Signal(int, str)
    finished = QtCore.Signal(dict)
    failed = QtCore.Signal(str)

    def __init__(self, entry, target="headspace"):
        super().__init__()
        self._entry = entry
        self._target = target

    def run(self):
        try:
            cb = lambda pct, msg: self.progress.emit(pct, msg)
            if self._target == "nst":
                ver_data = cfg.download_and_install_nst(self._entry, progress_cb=cb)
            elif self._target == "ndk":
                ver_data = cfg.download_and_install_ndk(self._entry, progress_cb=cb)
            else:
                ver_data = cfg.download_and_install_version(self._entry, progress_cb=cb)
            self.finished.emit(ver_data)
        except Exception as exc:
            self.failed.emit(str(exc))


def open_manager(parent=None, reason="", new_tools=None, lock_info="", in_nuke=False):
    config, _ = cfg.load_config()
    tools = cfg.discover_tools()
    grizmos = cfg.discover_grizmos()
    config, detected_new_tools, _ = cfg.sync_config(config, tools=tools, grizmos=grizmos)

    if new_tools is None:
        new_tools = detected_new_tools
    else:
        new_tools = [t for t in new_tools if t in tools]

    # Default newly discovered tools to enabled in the UI so user can uncheck if desired
    for tool in new_tools:
        config["tools"].setdefault(tool, True)

    dialog = HeadspaceManagerDialog(
        config=config,
        tools=tools,
        grizmos=grizmos,
        new_tools=new_tools,
        reason=reason,
        lock_info=lock_info,
        in_nuke=in_nuke,
        parent=parent,
    )
    if _exec(dialog) == QtWidgets.QDialog.Accepted:
        cfg.save_config(dialog.result_config())
        if in_nuke:
            QtWidgets.QMessageBox.information(
                parent,
                "Headspace Tool Manager",
                "Settings saved. Restart Nuke to apply changes.",
            )
        return True
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(description="Headspace Tool Manager")
    parser.add_argument("--reason", default="")
    parser.add_argument("--new-tools", default="[]")
    parser.add_argument("--lock-info", default="")
    args = parser.parse_args(argv)

    try:
        new_tools = json.loads(args.new_tools)
        if not isinstance(new_tools, list):
            new_tools = []
    except ValueError:
        new_tools = []

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    saved = open_manager(
        reason=args.reason,
        new_tools=new_tools,
        lock_info=args.lock_info,
        in_nuke=False,
    )
    return 0 if saved else 1


if __name__ == "__main__":
    sys.exit(main())
