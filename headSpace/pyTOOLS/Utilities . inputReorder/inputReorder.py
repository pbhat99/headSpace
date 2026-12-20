import os
import nuke
try:
    from PySide6 import QtWidgets, QtCore
except ImportError:
    from PySide2 import QtWidgets, QtCore

def get_topnode(node):
    current = node
    visited = set()
    while current:
        if current in visited:
            break
        visited.add(current)
        if current.Class() == "Read":
            return current
        next_node = current.input(0)
        if not next_node:
            return current
        current = next_node
    return node
def get_display_name(node, use_filename=False):
    if not use_filename:
        return node.name()
    top = get_topnode(node)
    # try filename
    if "file" in top.knobs():
        try:
            path = top["file"].evaluate()
            if path:
                return os.path.basename(path)
        except:
            pass
    # fallback
    return top.name()

class InputOrderDialog(QtWidgets.QDialog):
    def __init__(self, node, parent=None):
        super().__init__(parent)
        self.node = node
        self.setWindowTitle(
            "Reorder Inputs : {}".format(node.name())
        )
        self.resize(520, 650)
        self.build_ui()
        self.load_inputs()

    def build_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)
        
        # OPTIONS
        
        options_layout = QtWidgets.QGridLayout()
        self.filename_checkbox = QtWidgets.QCheckBox("Topnode Filename")
        self.filename_checkbox.setChecked(True)
        self.filename_checkbox.stateChanged.connect(self.reload_display_names)
        self.topnode_name_checkbox = QtWidgets.QCheckBox("Topnode Name")
        self.topnode_name_checkbox.setChecked(False)
        self.topnode_name_checkbox.stateChanged.connect(self.reload_display_names)
        self.input_node_name_checkbox = QtWidgets.QCheckBox("Input Node Name")
        self.input_node_name_checkbox.setChecked(False)
        self.input_node_name_checkbox.stateChanged.connect(self.reload_display_names)
        self.input_label_checkbox = QtWidgets.QCheckBox("Input Name Label")
        self.input_label_checkbox.setChecked(False)
        self.input_label_checkbox.stateChanged.connect(self.reload_display_names)
        options_layout.addWidget(self.filename_checkbox, 0, 0)
        options_layout.addWidget(self.topnode_name_checkbox, 0, 1)
        options_layout.addWidget(self.input_node_name_checkbox, 1, 0)
        options_layout.addWidget(self.input_label_checkbox, 1, 1)
        main_layout.addLayout(options_layout)
        
        # INPUT LIST
        
        self.list_widget = QtWidgets.QListWidget()
        self.list_widget.setSelectionMode(
            QtWidgets.QAbstractItemView.ExtendedSelection
        )
        self.list_widget.setDragDropMode(
            QtWidgets.QAbstractItemView.InternalMove
        )
        self.list_widget.setDefaultDropAction(
            QtCore.Qt.MoveAction
        )
        self.list_widget.setAlternatingRowColors(True)
        main_layout.addWidget(self.list_widget)
        
        # MOVE BUTTONS
        
        move_layout = QtWidgets.QHBoxLayout()
        self.up_btn = QtWidgets.QPushButton("↑ Move Up")
        self.down_btn = QtWidgets.QPushButton("↓ Move Down")
        self.refresh_btn = QtWidgets.QPushButton("Refresh")
        move_layout.addWidget(self.up_btn)
        move_layout.addWidget(self.down_btn)
        move_layout.addStretch()
        move_layout.addWidget(self.refresh_btn)
        main_layout.addLayout(move_layout)
        
        # APPLY / CANCEL
        
        bottom_layout = QtWidgets.QHBoxLayout()
        bottom_layout.addStretch()
        self.apply_btn = QtWidgets.QPushButton("Apply")
        self.cancel_btn = QtWidgets.QPushButton("Cancel")
        bottom_layout.addWidget(self.apply_btn)
        bottom_layout.addWidget(self.cancel_btn)
        main_layout.addLayout(bottom_layout)
        
        # SIGNALS
        
        self.up_btn.clicked.connect(self.move_up)
        self.down_btn.clicked.connect(self.move_down)
        self.refresh_btn.clicked.connect(
            self.load_inputs
        )
        self.apply_btn.clicked.connect(
            self.apply_order
        )
        self.cancel_btn.clicked.connect(
            self.close
        )
    
    # GET DISPLAY NAME DYNAMICALLY
    
    def get_item_display_name(self, input_node, index):
        if input_node is None:
            return "None"
        parts = []
        # 1. Topnode Filename (e.g. beauty.exr)
        if self.filename_checkbox.isChecked():
            top = get_topnode(input_node)
            if top:
                filename = None
                if "file" in top.knobs():
                    try:
                        path = top["file"].evaluate()
                        if path:
                            filename = os.path.basename(path)
                    except:
                        pass
                if filename:
                    parts.append(filename)
        # 2. Topnode Name (e.g. Read1)
        if self.topnode_name_checkbox.isChecked():
            top = get_topnode(input_node)
            if top:
                parts.append(top.name())
        # 3. Input Node Name (e.g. Merge2)
        if self.input_node_name_checkbox.isChecked():
            parts.append(input_node.name())
        # 4. Input Name Label (e.g. (mask))
        if self.input_label_checkbox.isChecked():
            parts.append(input_node["label"].value())
        # Fallback if none selected
        if not parts:
            parts.append(input_node.name())
        return " - ".join(parts)
    
    # LOAD INPUTS
    
    def load_inputs(self):
        self.list_widget.clear()
        for i in range(self.node.inputs()):
            input_node = self.node.input(i)
            
            # DISCONNECTED INPUT
            
            if input_node is None:
                item = QtWidgets.QListWidgetItem(
                    "[ {} ]  None".format(i)
                )
                item.setData(
                    QtCore.Qt.UserRole,
                    None
                )
                self.list_widget.addItem(item)
                continue
            
            # CONNECTED INPUT
            
            display_name = self.get_item_display_name(input_node, i)
            item = QtWidgets.QListWidgetItem(
                "[ {} ]  {}".format(i, display_name)
            )
            # store actual node name
            item.setData(
                QtCore.Qt.UserRole,
                input_node.name()
            )
            self.list_widget.addItem(item)
    
    # RELOAD DISPLAY NAMES
    
    def reload_display_names(self):
        current_data = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            current_data.append(
                item.data(QtCore.Qt.UserRole)
            )
        self.list_widget.clear()
        for i, node_name in enumerate(current_data):
            # disconnected input
            if node_name is None:
                item = QtWidgets.QListWidgetItem(
                    "[ {} ]  None".format(i)
                )
                item.setData(
                    QtCore.Qt.UserRole,
                    None
                )
                self.list_widget.addItem(item)
                continue
            node = nuke.toNode(node_name)
            if not node:
                continue
            display_name = self.get_item_display_name(node, i)
            item = QtWidgets.QListWidgetItem(
                "[ {} ]  {}".format(i, display_name)
            )
            item.setData(
                QtCore.Qt.UserRole,
                node_name
            )
            self.list_widget.addItem(item)
    
    # MOVE UP
    
    def move_up(self):
        selected_items = self.list_widget.selectedItems()
        if not selected_items:
            return
        selected_rows = sorted([self.list_widget.row(item) for item in selected_items])
        # If the top item is already at the very top, we can't move up
        if 0 in selected_rows:
            return
        self.list_widget.blockSignals(True)
        for row in selected_rows:
            item = self.list_widget.takeItem(row)
            self.list_widget.insertItem(row - 1, item)
        self.list_widget.blockSignals(False)
        # Restore selection state visually
        for item in selected_items:
            item.setSelected(True)
    
    # MOVE DOWN
    
    def move_down(self):
        selected_items = self.list_widget.selectedItems()
        if not selected_items:
            return
        selected_rows = sorted([self.list_widget.row(item) for item in selected_items], reverse=True)
        # If the bottom item is already at the very bottom, we can't move down
        if (self.list_widget.count() - 1) in selected_rows:
            return
        self.list_widget.blockSignals(True)
        for row in selected_rows:
            item = self.list_widget.takeItem(row)
            self.list_widget.insertItem(row + 1, item)
        self.list_widget.blockSignals(False)
        # Restore selection state visually
        for item in selected_items:
            item.setSelected(True)
    
    # APPLY
    
    def apply_order(self):
        ordered_inputs = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            node_name = item.data(
                QtCore.Qt.UserRole
            )
            ordered_inputs.append(node_name)
        # disconnect all
        for i in range(self.node.inputs()):
            self.node.setInput(i, None)
        # reconnect
        for i, node_name in enumerate(ordered_inputs):
            if node_name is None:
                continue
            node = nuke.toNode(node_name)
            if node:
                self.node.setInput(i, node)
        self.load_inputs()


# LAUNCHER

_INPUT_REORDER_DIALOG = None
def open_input_reorder():
    global _INPUT_REORDER_DIALOG
    nodes = nuke.selectedNodes()
    if not nodes:
        nuke.message(
            "Please select a node."
        )
        return
    node = nodes[0]
    parent = QtWidgets.QApplication.activeWindow()
    _INPUT_REORDER_DIALOG = InputOrderDialog(node, parent)
    # Set Window Flags to keep always on top (but not block UI, which requires it to be non-modal)
    _INPUT_REORDER_DIALOG.setWindowFlags(
        _INPUT_REORDER_DIALOG.windowFlags() | QtCore.Qt.WindowStaysOnTopHint | QtCore.Qt.Tool
    )
    _INPUT_REORDER_DIALOG.show()
