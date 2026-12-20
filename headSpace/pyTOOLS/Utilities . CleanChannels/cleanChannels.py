# CleanChannels v6.0
# Threaded + Fast + Node Detection + live preview
import os
import re
import copy
import nuke
try:
    from PySide6 import QtWidgets, QtCore
except ImportError:
    from PySide2 import QtWidgets, QtCore

# ROW WIDGET FOR CHANNELS
class ChannelRow(QtWidgets.QWidget):
    def __init__(self, layer, refs, main_win):
        super().__init__()
        self.layer = layer
        self.refs = refs
        self.main_win = main_win
        
        self.layout_wrapper = QtWidgets.QHBoxLayout(self)
        self.layout_wrapper.setContentsMargins(8, 4, 8, 4)
        
        # Clickable Channel Name
        self.name_label = QtWidgets.QLabel(layer)
        self.name_label.setStyleSheet("font-weight: bold;")
        self.name_label.setCursor(QtCore.Qt.PointingHandCursor)
        
        ref_text = f"({refs} refs)" if refs > 0 else "(UNUSED)"
        self.ref_label = QtWidgets.QLabel(ref_text)
        if refs == 0:
            self.ref_label.setStyleSheet("color: orange;")
        else:
            self.ref_label.setStyleSheet("color: #888888;")
            
        # Action Buttons
        self.rename_btn = QtWidgets.QPushButton("rename")
        self.rename_btn.setToolTip("Rename channel")
        #self.rename_btn.setFixedWidth(30)
        self.rename_btn.clicked.connect(self.do_rename)
        
        self.delete_btn = QtWidgets.QPushButton("Delete")
        self.delete_btn.setToolTip("Mark for deletion")
        #self.delete_btn.setFixedWidth(30)
        self.delete_btn.clicked.connect(self.do_delete)
        
        self.layout_wrapper.addWidget(self.name_label)
        self.layout_wrapper.addStretch()
        self.layout_wrapper.addWidget(self.ref_label)
        self.layout_wrapper.addWidget(self.rename_btn)
        self.layout_wrapper.addWidget(self.delete_btn)

    def mousePressEvent(self, event):
        self.main_win.show_preview_for_channel(self.layer)
        super().mousePressEvent(event)

    def do_rename(self):
        self.main_win.rename_specific_channel(self.layer)
        
    def do_delete(self):
        self.main_win.delete_specific_channel(self.layer)


# SCAN WORKER
class ScanWorker(QtCore.QObject):
    finished = QtCore.Signal(dict)
    progress = QtCore.Signal(int)
    
    def __init__(self, script_path):
        super().__init__()
        self.script_path = script_path
    
    # MAIN
    
    def run(self):
        try:
            with open(
                self.script_path,
                "r",
                encoding="utf-8",
                errors="ignore"
            ) as f:
                lines = f.readlines()
            total = max(len(lines), 1)
            layer_lines = []
            layer_map = {}
            usage_map = {}
            # ------------------------------------------------
            # PASS 1
            # FIND add_layer
            # ------------------------------------------------
            for idx, line in enumerate(lines):
                if idx % 500 == 0:
                    self.progress.emit(
                        int((idx / total) * 40)
                    )
                if "add_layer" not in line:
                    continue
                match = re.search(
                    r'add_layer\s*\{\s*(.*?)\s*\}',
                    line
                )
                if not match:
                    continue
                layer_lines.append(idx)
                channels = match.group(1).split()
                for ch in channels:
                    layer = ch.split(".")[0]
                    if layer not in layer_map:
                        layer_map[layer] = []
                    if ch not in layer_map[layer]:
                        layer_map[layer].append(ch)
            # ------------------------------------------------
            # PASS 2
            # PARSE NODES PROPERLY
            # ------------------------------------------------
            nodes = []
            idx = 0
            while idx < total:
                line = lines[idx]
                stripped = line.strip()
                node_start = re.match(
                    r'^([A-Za-z0-9_]+)\s*\{$',
                    stripped
                )
                if not node_start:
                    idx += 1
                    continue
                node_class = node_start.group(1)
                # --------------------------------------------
                # IGNORE KNOB BLOCKS
                # --------------------------------------------
                ignored_blocks = {
                    "addUserKnob",
                    "inputs",
                    "push",
                    "set"
                }
                if node_class in ignored_blocks:
                    idx += 1
                    continue
                brace_depth = 1
                node_lines = []
                node_name = node_class
                start_line = idx + 1
                idx += 1
                while idx < total and brace_depth > 0:
                    current_line = lines[idx]
                    node_lines.append(current_line)
                    brace_depth += current_line.count("{")
                    brace_depth -= current_line.count("}")
                    stripped_line = current_line.strip()
                    name_match = re.match(
                        r'^name\s+(.+)$',
                        stripped_line
                    )
                    if name_match:
                        node_name = (
                            name_match.group(1).strip()
                        )
                    idx += 1
                nodes.append({
                    "class": node_class,
                    "name": node_name,
                    "start_line": start_line,
                    "content": "".join(node_lines)
                })
            # ------------------------------------------------
            # PASS 3
            # FIND REFERENCES
            # ------------------------------------------------
            all_layers = list(layer_map.keys())
            for layer in all_layers:
                usage_map[layer] = []
            node_total = max(len(nodes), 1)
            for node_index, node in enumerate(nodes):
                self.progress.emit(
                    40 + int(
                        (node_index / node_total) * 60
                    )
                )
                content = node["content"]
                for layer in all_layers:
                    # ----------------------------------------
                    # SMART MATCH
                    # Avoid partial matches
                    # ----------------------------------------
                    pattern = (
                        r'(?<![A-Za-z0-9_])'
                        + re.escape(layer) +
                        r'(?![A-Za-z0-9_])'
                    )
                    if re.search(pattern, content):
                        usage_map[layer].append({
                            "node": node["name"],
                            "line": node["start_line"]
                        })
            self.progress.emit(100)
            self.finished.emit({
                "lines": lines,
                "layer_lines": layer_lines,
                "layer_map": layer_map,
                "usage_map": usage_map
            })
        except Exception as e:
            nuke.message(str(e))

# MAIN UI
class CleanChannelsWindow(QtWidgets.QDialog):
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle(
            "Clean Channels v6.0"
        )
        self.resize(1600, 800)
        self.lines = []
        self.layer_lines = []
        self.layer_map = {}
        self.usage_map = {}
        self.rows = {}
        self.rename_queue = {}
        self.delete_queue = set()
        self.current_preview_channel = None
        self.build_ui()
        current = nuke.root().name()
        if current != "Root":
            self.input_edit.setText(current)
    
    # UI
    
    def build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        
        # FILES PANEL
        file_group = QtWidgets.QGroupBox("Scripts")
        file_layout = QtWidgets.QGridLayout(file_group)
        self.input_edit = QtWidgets.QLineEdit()
        browse_btn = QtWidgets.QPushButton("Browse")
        scan_btn = QtWidgets.QPushButton("Scan")
        browse_btn.clicked.connect(self.browse)
        scan_btn.clicked.connect(self.scan)
        
        file_layout.addWidget(QtWidgets.QLabel("Input"), 0, 0)
        file_layout.addWidget(self.input_edit, 0, 1)
        file_layout.addWidget(browse_btn, 0, 2)
        file_layout.addWidget(scan_btn, 0, 3)
        
        self.output_edit = QtWidgets.QLineEdit()
        file_layout.addWidget(QtWidgets.QLabel("Output"), 1, 0)
        file_layout.addWidget(self.output_edit, 1, 1, 1, 3)
        layout.addWidget(file_group)
        
        # PROGRESS BAR
        self.progress = QtWidgets.QProgressBar()
        self.progress.setValue(0)
        layout.addWidget(self.progress)
        
        # MAIN SPLITTER
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        
        # COLUMN 1: SEARCH, FILTERS, BUTTONS, CHANNELS SCROLL
        left_widget = QtWidgets.QWidget()
        left_layout = QtWidgets.QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        # SEARCH
        search_layout = QtWidgets.QHBoxLayout()
        search_layout.addWidget(QtWidgets.QLabel("Search"))
        self.search_edit = QtWidgets.QLineEdit()
        self.search_edit.textChanged.connect(self.filter_channels)
        search_layout.addWidget(self.search_edit)
        left_layout.addLayout(search_layout)
        
        # QUICK FILTER BUTTONS
        filter_layout = QtWidgets.QHBoxLayout()
        self.filter_group = QtWidgets.QButtonGroup(self)
        
        all_filter = QtWidgets.QPushButton("All")
        unused_filter = QtWidgets.QPushButton("Unused")
        renamed_filter = QtWidgets.QPushButton("Renamed")
        removed_filter = QtWidgets.QPushButton("Removed")
        
        all_filter.setCheckable(True)
        unused_filter.setCheckable(True)
        renamed_filter.setCheckable(True)
        removed_filter.setCheckable(True)
        all_filter.setChecked(True)
        
        self.filter_group.addButton(all_filter)
        self.filter_group.addButton(unused_filter)
        self.filter_group.addButton(renamed_filter)
        self.filter_group.addButton(removed_filter)
        
        all_filter.clicked.connect(self.filter_channels)
        unused_filter.clicked.connect(self.filter_channels)
        renamed_filter.clicked.connect(self.filter_channels)
        removed_filter.clicked.connect(self.filter_channels)
        
        filter_layout.addWidget(all_filter)
        filter_layout.addWidget(unused_filter)
        filter_layout.addWidget(renamed_filter)
        filter_layout.addWidget(removed_filter)
        left_layout.addLayout(filter_layout)
        
        # SELECTION BUTTONS
        btn_layout = QtWidgets.QHBoxLayout()
        select_btn = QtWidgets.QPushButton("Select All")
        deselect_btn = QtWidgets.QPushButton("Deselect All")
        invert_btn = QtWidgets.QPushButton("Invert")
        unused_btn = QtWidgets.QPushButton("Select Unused")
        
        select_btn.clicked.connect(self.select_all)
        deselect_btn.clicked.connect(self.deselect_all)
        invert_btn.clicked.connect(self.invert)
        unused_btn.clicked.connect(self.select_unused)
        
        btn_layout.addWidget(select_btn)
        btn_layout.addWidget(deselect_btn)
        btn_layout.addWidget(invert_btn)
        btn_layout.addWidget(unused_btn)
        left_layout.addLayout(btn_layout)
        
        # SCROLL AREA FOR CHANNELS LIST
        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.channel_widget = QtWidgets.QWidget()
        self.channel_layout = QtWidgets.QVBoxLayout(self.channel_widget)
        self.channel_layout.setAlignment(QtCore.Qt.AlignTop)
        self.scroll.setWidget(self.channel_widget)
        left_layout.addWidget(self.scroll)
        
        # COLUMN 2: PREVIEW PANEL (Rich HTML clickable QTextBrowser)
        preview_group = QtWidgets.QGroupBox("Preview (Click Node to Locate)")
        preview_layout = QtWidgets.QVBoxLayout(preview_group)
        self.preview = QtWidgets.QTextBrowser()
        self.preview.setOpenLinks(False) # Prevents internal navigation and clearing the HTML
        self.preview.setOpenExternalLinks(False)
        self.preview.anchorClicked.connect(self.node_anchor_clicked)
        preview_layout.addWidget(self.preview)
        
        # ADD COLUMNS TO SPLITTER FOR DYNAMIC RESIZING
        splitter.addWidget(left_widget)
        splitter.addWidget(preview_group)
        
        # Distribute width dynamically (45% list, 55% preview)
        splitter.setSizes([600, 300])
        splitter.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        layout.addWidget(splitter, 1)
        
        # CLEAN CHANNEL BUTTON
        clean_btn = QtWidgets.QPushButton("Clean Channels")
        clean_btn.setMinimumHeight(40)
        clean_btn.clicked.connect(self.clean_channels)
        layout.addWidget(clean_btn)
        
        # Initial preview update
        self.update_preview()
    
    # BROWSE
    
    def browse(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Select Script",
            "",
            "Nuke (*.nk *.gizmo *.tcl)"
        )
        if path:
            self.input_edit.setText(path)
    
    # SCAN
    
    def scan(self):
        script = self.input_edit.text().strip()
        if not script:
            return
        if not os.path.exists(script):
            QtWidgets.QMessageBox.warning(
                self,
                "Error",
                "Script not found."
            )
            return
        base, ext = os.path.splitext(script)
        self.output_edit.setText(
            f"{base}_clean{ext}"
        )
        self.progress.setValue(0)
        self.clear_channels()
        # THREAD
        self.thread = QtCore.QThread()
        self.worker = ScanWorker(script)
        self.worker.moveToThread(
            self.thread
        )
        self.thread.started.connect(
            self.worker.run
        )
        self.worker.progress.connect(
            self.progress.setValue
        )
        self.worker.finished.connect(
            self.scan_finished
        )
        self.worker.finished.connect(
            self.thread.quit
        )
        self.worker.finished.connect(
            self.worker.deleteLater
        )
        self.thread.finished.connect(
            self.thread.deleteLater
        )
        self.thread.start()
    
    # FINISHED
    
    def scan_finished(self, data):
        self.lines = data["lines"]
        self.layer_lines = data["layer_lines"]
        self.layer_map = data["layer_map"]
        self.usage_map = data["usage_map"]
        self.build_checkboxes()
    
    # CHANNEL UI
    
    def clear_channels(self):
        self.rows = {}
        self.rename_queue = {}
        self.delete_queue.clear()
        self.current_preview_channel = None
        self.update_preview()
        while self.channel_layout.count():
            item = self.channel_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
    
    def build_checkboxes(self):
        self.clear_channels()
        sorted_layers = sorted(
            self.layer_map.keys()
        )
        for layer in sorted_layers:
            refs = len(
                self.usage_map.get(layer, [])
            )
            row = ChannelRow(layer, refs, self)
            self.channel_layout.addWidget(row)
            self.rows[layer] = row
            
        self.channel_layout.addStretch()
        self.update_preview()
    
    # RENAME SPECIFIC CHANNEL
    
    def rename_specific_channel(self, old_name):
        # Cancel deletion if marked to avoid conflicts
        if old_name in self.delete_queue:
            self.cancel_delete(old_name)
            
        new_name, ok = QtWidgets.QInputDialog.getText(
            self,
            "Rename Channel",
            f"Rename '{old_name}' to:",
            QtWidgets.QLineEdit.Normal,
            self.rename_queue.get(old_name, old_name)
        )
        if ok and new_name.strip():
            new_name = new_name.strip()
            self.rename_queue[old_name] = new_name
            
            # Update row label
            row = self.rows[old_name]
            row.name_label.setText(f"{old_name} ➔ {new_name}")
            row.name_label.setStyleSheet("color: orange; font-weight: bold;")
            
            # Add inline cancel button if not present
            if not hasattr(row, 'cancel_btn'):
                row.cancel_btn = QtWidgets.QPushButton("Reset")
                row.cancel_btn.setToolTip("Cancel Rename")
                #row.cancel_btn.setFixedWidth(24)
                row.cancel_btn.clicked.connect(lambda checked=False, name=old_name: self.cancel_rename(name))
                row.layout_wrapper.insertWidget(row.layout_wrapper.count(), row.cancel_btn)
                
            self.filter_channels()

    def cancel_rename(self, old_name):
        if old_name in self.rename_queue:
            del self.rename_queue[old_name]
            row = self.rows[old_name]
            row.name_label.setText(old_name)
            row.name_label.setStyleSheet("font-weight: bold;")
            if hasattr(row, 'cancel_btn'):
                row.layout_wrapper.removeWidget(row.cancel_btn)
                row.cancel_btn.deleteLater()
                delattr(row, 'cancel_btn')
            self.filter_channels()
            
    # DELETE SPECIFIC CHANNEL
    
    def delete_specific_channel(self, layer):
        # Cancel rename if marked to avoid conflicts
        if layer in self.rename_queue:
            self.cancel_rename(layer)
            
        if layer in self.delete_queue:
            self.cancel_delete(layer)
        else:
            self.delete_queue.add(layer)
            row = self.rows[layer]
            row.name_label.setStyleSheet("color: red; font-weight: bold; text-decoration: line-through;")
            
            # Add inline cancel button if not present
            if not hasattr(row, 'cancel_del_btn'):
                row.cancel_del_btn = QtWidgets.QPushButton("Reset")
                row.cancel_del_btn.setToolTip("Cancel Delete")
                #row.cancel_del_btn.setFixedWidth(24)
                row.cancel_del_btn.clicked.connect(lambda checked=False, name=layer: self.cancel_delete(name))
                row.layout_wrapper.insertWidget(row.layout_wrapper.count(), row.cancel_del_btn)
                
            self.filter_channels()

    def cancel_delete(self, layer):
        if layer in self.delete_queue:
            self.delete_queue.remove(layer)
            row = self.rows[layer]
            row.name_label.setStyleSheet("font-weight: bold;")
            if hasattr(row, 'cancel_del_btn'):
                row.layout_wrapper.removeWidget(row.cancel_del_btn)
                row.cancel_del_btn.deleteLater()
                delattr(row, 'cancel_del_btn')
            self.filter_channels()

    # SHOW PREVIEW FOR CHANNEL
    
    def show_preview_for_channel(self, layer):
        self.current_preview_channel = layer
        self.update_preview()
            
    # CLICKABLE PREVIEW NODES ZOOMER
    
    def node_anchor_clicked(self, url):
        url_str = url.toString()
        if url_str.startswith("node:"):
            node_name = url_str.split(":", 1)[1]
            current_script = nuke.root().name()
            scanned_script = self.input_edit.text().strip()
            
            # Allow zooming if same script or if scanned inside the Nuke session directly
            if not scanned_script or (current_script and scanned_script and os.path.normpath(current_script) == os.path.normpath(scanned_script)):
                node = nuke.toNode(node_name)
                if node:
                    node.setSelected(True) # Add to selection without clearing others
                    # Zoom DAG to node location
                    nuke.zoom(1.0, [node.xpos() + node.screenWidth()/2, node.ypos() + node.screenHeight()/2])

    # FILTER
    
    def filter_channels(self):
        search_text = self.search_edit.text().lower()
        active_btn = self.filter_group.checkedButton()
        filter_mode = active_btn.text() if active_btn else "All"
        
        for layer, row in self.rows.items():
            # Search match
            match_search = search_text in layer.lower()
            
            # Filter match
            match_filter = True
            if filter_mode == "Unused":
                match_filter = (row.refs == 0)
            elif filter_mode == "Renamed":
                match_filter = (layer in self.rename_queue)
            elif filter_mode == "Removed":
                match_filter = (layer in self.delete_queue)
                
            row.setVisible(match_search and match_filter)
    
    # SELECTION
    
    def select_all(self):
        for layer, row in self.rows.items():
            if row.isVisible() and layer not in self.delete_queue:
                self.delete_specific_channel(layer)
    
    def deselect_all(self):
        for layer, row in self.rows.items():
            if row.isVisible() and layer in self.delete_queue:
                self.cancel_delete(layer)
    
    def invert(self):
        for layer, row in self.rows.items():
            if row.isVisible():
                if layer in self.delete_queue:
                    self.cancel_delete(layer)
                else:
                    self.delete_specific_channel(layer)
    
    def select_unused(self):
        for layer, row in self.rows.items():
            if row.isVisible() and row.refs == 0 and layer not in self.delete_queue:
                self.delete_specific_channel(layer)
    
    # PREVIEW
    
    def update_preview(self):
        if not self.current_preview_channel:
            self.preview.setHtml("<p style='color: #888888;'>Click on a channel in the list to see references.</p>")
            return
            
        layer = self.current_preview_channel
        refs = self.usage_map.get(layer, [])
        
        text = []
        text.append(f"<h3 style='margin: 0; color: #ffb703;'>Channel: {layer}</h3>")
        text.append("<hr style='border: 0; border-top: 1px solid #444;'>")
        
        if refs:
            grouped = {}
            for ref in refs:
                node = ref["node"]
                if node not in grouped:
                    grouped[node] = []
                grouped[node].append(ref["line"])
                
            text.append(f"<p>Found <b>{len(refs)}</b> references in the script:</p>")
            for node, lines in grouped.items():
                line_text = ", ".join(str(x) for x in lines[:20])
                # Made node name HTML link targeting the node
                text.append(f"<div style='margin-bottom: 8px;'>")
                text.append(f"  <b>Node: <a href='node:{node}' style='color: #00b4d8; text-decoration: none;'>{node}</a></b>")
                text.append(f"  <br>&nbsp;&nbsp;&nbsp;&nbsp;<span style='color: #888888;'>Lines: {line_text}</span>")
                text.append(f"</div>")
        else:
            text.append("<p style='color: orange;'>This channel is <b>UNUSED</b> in the script.</p>")
            
        self.preview.setHtml("".join(text))
    
    # CLEAN
    
    def clean_channels(self):
        if not self.delete_queue and not self.rename_queue:
            QtWidgets.QMessageBox.warning(
                self,
                "Warning",
                "Nothing selected to clean or rename."
            )
            return
        selected_layers = set(self.delete_queue)
        new_lines = copy.copy(
            self.lines
        )
        
        # Process queued renames
        if self.rename_queue:
            for old_name, new_name in self.rename_queue.items():
                pattern = (
                    r'(?<![A-Za-z0-9_])'
                    + re.escape(old_name) +
                    r'(?![A-Za-z0-9_])'
                )
                for idx in range(len(new_lines)):
                    new_lines[idx] = re.sub(pattern, new_name, new_lines[idx])
        remove_indices = []
        for idx in self.layer_lines:
            line = new_lines[idx]
            match = re.search(
                r'(add_layer\s*\{\s*)(.*?)(\s*\})',
                line
            )
            if not match:
                continue
            prefix = match.group(1)
            content = match.group(2)
            suffix = match.group(3)
            channels = content.split()
            cleaned = []
            for ch in channels:
                layer = ch.split(".")[0]
                if layer not in selected_layers:
                    cleaned.append(ch)
            if not cleaned:
                remove_indices.append(idx)
            else:
                new_lines[idx] = (
                    prefix +
                    " ".join(cleaned) +
                    suffix +
                    "\n"
                )
        # REMOVE EMPTY add_layer
        for idx in reversed(remove_indices):
            del new_lines[idx]
        out_file = self.output_edit.text()
        try:
            with open(
                out_file,
                "w",
                encoding="utf-8"
            ) as f:
                f.writelines(new_lines)
            QtWidgets.QMessageBox.information(
                self,
                "Done",
                f"Saved:\n{out_file}"
            )
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self,
                "Error",
                str(e)
            )
# SHOW
def show_clean_channels():
    global CLEAN_CHANNELS_WINDOW
    try:
        CLEAN_CHANNELS_WINDOW.close()
        CLEAN_CHANNELS_WINDOW.deleteLater()
    except:
        pass
    CLEAN_CHANNELS_WINDOW = (
        CleanChannelsWindow()
    )
    CLEAN_CHANNELS_WINDOW.show()

#show_clean_channels()