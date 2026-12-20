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

ITEM_ROLE = QtCore.Qt.UserRole
FLAG_CHECKABLE = QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsUserCheckable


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
        self._fetch_thread = None
        self._fetch_worker = None
        self._update_thread = None
        self._update_worker = None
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

        layout.addWidget(QtWidgets.QLabel("Update from GitHub:"))

        combo_row = QtWidgets.QHBoxLayout()
        self._version_combo = QtWidgets.QComboBox()
        self._version_combo.setEnabled(False)
        self._refresh_btn = QtWidgets.QPushButton("Refresh")
        self._refresh_btn.clicked.connect(self._fetch_versions)
        combo_row.addWidget(self._version_combo, 1)
        combo_row.addWidget(self._refresh_btn)
        layout.addLayout(combo_row)

        self._progress = QtWidgets.QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        layout.addWidget(self._progress)

        self._update_status_label = QtWidgets.QLabel("")
        self._update_status_label.setWordWrap(True)
        layout.addWidget(self._update_status_label)

        update_row = QtWidgets.QHBoxLayout()
        update_row.addStretch()
        self._update_btn = QtWidgets.QPushButton("Update")
        self._update_btn.setEnabled(False)
        self._update_btn.clicked.connect(self._start_update)
        update_row.addWidget(self._update_btn)
        layout.addLayout(update_row)

        layout.addStretch()
        return tab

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

    def _fetch_versions(self):
        if self._repo_updating or (self._fetch_thread is not None and self._fetch_thread.isRunning()):
            return
        self._refresh_btn.setEnabled(False)
        self._update_btn.setEnabled(False)
        self._version_combo.setEnabled(False)
        self._version_combo.clear()
        self._update_status_label.setText("Fetching releases from GitHub...")

        self._fetch_thread = QtCore.QThread(self)
        self._fetch_worker = _FetchVersionsWorker()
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
            self._version_combo.setEnabled(True)
            self._update_btn.setEnabled(True)
            self._update_status_label.setText(f"Loaded {len(entries)} option(s). Nightly is selected by default.")
        else:
            self._update_status_label.setText("No versions found.")
        self._refresh_btn.setEnabled(True)

    def _on_versions_failed(self, err):
        self._refresh_btn.setEnabled(True)
        self._update_status_label.setText(f"Could not fetch from GitHub: {err}")

    def _start_update(self):
        idx = self._version_combo.currentIndex()
        if idx < 0 or idx >= len(self._entries):
            return
        entry = self._entries[idx]
        reply = QtWidgets.QMessageBox.question(
            self,
            "Update HeadSpace",
            f"Replace all files in:\n{cfg.REPO_ROOT}\n\n"
            f"with: {entry['label']}\n\n"
            "HeadspaceConfig.json and .git (if present) will be preserved.",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No,
        )
        if reply != QtWidgets.QMessageBox.Yes:
            return

        self._repo_updating = True
        self._refresh_btn.setEnabled(False)
        self._update_btn.setEnabled(False)
        self._version_combo.setEnabled(False)
        self._save_btn.setEnabled(False)
        self._cancel_btn.setEnabled(False)
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._update_status_label.setText("Starting update...")

        self._update_thread = QtCore.QThread(self)
        self._update_worker = _UpdateRepoWorker(entry)
        self._update_worker.moveToThread(self._update_thread)
        self._update_thread.started.connect(self._update_worker.run)
        self._update_worker.progress.connect(self._on_update_progress)
        self._update_worker.finished.connect(self._on_update_finished)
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
        self._update_status_label.setText(msg)

    def _on_update_finished(self, ver_data):
        self._repo_updating = False
        self._refresh_btn.setEnabled(True)
        self._update_btn.setEnabled(True)
        self._version_combo.setEnabled(True)
        self._save_btn.setEnabled(True)
        self._cancel_btn.setEnabled(True)
        self._progress.setRange(0, 100)
        self._progress.setValue(100)
        self._refresh_about_label(ver_data)
        self._update_status_label.setText("Update complete. Restart Nuke to apply changes.")
        QtWidgets.QMessageBox.information(
            self,
            "Update Complete",
            f"HeadSpace updated to {ver_data['version']} ({ver_data['last_updated']}).\n"
            "Restart Nuke to apply changes.",
        )

    def _on_update_failed(self, err):
        self._repo_updating = False
        self._refresh_btn.setEnabled(True)
        self._update_btn.setEnabled(bool(self._entries))
        self._version_combo.setEnabled(bool(self._entries))
        self._save_btn.setEnabled(True)
        self._cancel_btn.setEnabled(True)
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._update_status_label.setText(f"Update failed: {err}")
        QtWidgets.QMessageBox.critical(self, "Update Failed", str(err))

    def closeEvent(self, event):
        if self._repo_updating:
            event.ignore()
            return
        if self._fetch_thread is not None and self._fetch_thread.isRunning():
            self._fetch_thread.quit()
            self._fetch_thread.wait(2000)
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

    def run(self):
        try:
            entries = cfg.fetch_github_versions()
            self.finished.emit(entries)
        except Exception as exc:
            self.failed.emit(str(exc))


class _UpdateRepoWorker(QtCore.QObject):
    progress = QtCore.Signal(int, str)
    finished = QtCore.Signal(dict)
    failed = QtCore.Signal(str)

    def __init__(self, entry):
        super().__init__()
        self._entry = entry

    def run(self):
        try:
            ver_data = cfg.download_and_install_version(
                self._entry,
                progress_cb=lambda pct, msg: self.progress.emit(pct, msg),
            )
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
