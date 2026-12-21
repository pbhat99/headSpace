#------------------------------------------------------------------------------

# $GUI Tool
# by Prasannakumar T Bhat
# This handles $gui expressions.
# if scanlineRender is selected sets the expression for samples knob
# for all other nodes it sets $gui expression for disable knob if exists
# if selected node already has $gui expression, it clears it
# if no node is selected opens the $gui Expression Finder panel

#------------------------------------------------------------------------------

import re
import nuke

try:
    from PySide6 import QtCore, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtWidgets

_GUI_VAR_RE = re.compile(r'\$gui\b', re.IGNORECASE)

if '_GUI_FINDER_PANEL' not in globals():
    _GUI_FINDER_PANEL = None


def _knob_channel_count(knob):
    try:
        return int(knob.arraySize())
    except AttributeError:
        pass
    try:
        return int(knob.width())
    except AttributeError:
        return 1


def _knob_channel_label(knob, idx, count):
    if count <= 1:
        return knob.name()
    try:
        ch_name = knob.names(idx)
        if ch_name:
            return f'{knob.name()}.{ch_name}'
    except Exception:
        pass
    return f'{knob.name()}[{idx}]'


def _clear_gui_expr(knob, idx, expr):
    new_expr = _GUI_VAR_RE.sub('0', expr)
    knob.setExpression(new_expr, idx)
    knob.clearAnimated(idx)


def find_gui_expressions():
    """Return list of dicts for all knobs using $gui expressions (including inside groups)."""
    results = []
    for node in nuke.allNodes(recurseGroups=True):
        for knob_name in node.knobs():
            knob = node[knob_name]
            if not hasattr(knob, 'hasExpression') or not hasattr(knob, 'animation'):
                continue
            count = _knob_channel_count(knob)
            for idx in range(count):
                try:
                    if not knob.hasExpression(idx):
                        continue
                    anim = knob.animation(idx)
                    if anim is None:
                        continue
                    expr = anim.expression()
                except Exception:
                    continue
                if expr and _GUI_VAR_RE.search(expr):
                    results.append({
                        'node': node,
                        'node_name': node.fullName(),
                        'knob': knob,
                        'knob_name': knob_name,
                        'knob_label': _knob_channel_label(knob, idx, count),
                        'channel_idx': idx,
                        'expression': expr,
                    })
    results.sort(key=lambda item: (item['node_name'].lower(), item['knob_label'].lower()))
    return results


class GuiExpressionFinder(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('$gui Expression Finder')
        self.resize(780, 420)
        self.setWindowFlags(
            self.windowFlags() | QtCore.Qt.Tool | QtCore.Qt.WindowStaysOnTopHint
        )

        self._entries = []

        layout = QtWidgets.QVBoxLayout(self)

        # Top row
        top_row = QtWidgets.QHBoxLayout()
        self._summary_label = QtWidgets.QLabel('')
        refresh_btn = QtWidgets.QPushButton('Refresh')
        refresh_btn.clicked.connect(self.refresh)
        self._clear_all_btn = QtWidgets.QPushButton('Clear All')
        self._clear_all_btn.clicked.connect(self._clear_all)
        top_row.addWidget(self._summary_label)
        top_row.addStretch()
        top_row.addWidget(refresh_btn)
        top_row.addWidget(self._clear_all_btn)
        layout.addLayout(top_row)

        # 5-column table: Node | Knob | Expression | Zoom | Clear
        self._table = QtWidgets.QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(['Node', 'Knob', 'Expression', 'Zoom', 'Clear'])
        self._table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self._table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)

        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        header.setSectionResizeMode(3, QtWidgets.QHeaderView.Fixed)
        header.setSectionResizeMode(4, QtWidgets.QHeaderView.Fixed)
        self._table.setColumnWidth(3, 70)
        self._table.setColumnWidth(4, 70)

        layout.addWidget(self._table)

        self.refresh()

    def refresh(self):
        self._entries = find_gui_expressions()
        self._table.setRowCount(len(self._entries))

        for row, entry in enumerate(self._entries):
            self._table.setItem(row, 0, QtWidgets.QTableWidgetItem(entry['node_name']))
            self._table.setItem(row, 1, QtWidgets.QTableWidgetItem(entry['knob_label']))
            self._table.setItem(row, 2, QtWidgets.QTableWidgetItem(entry['expression']))

            zoom_btn = QtWidgets.QPushButton('Zoom')
            zoom_btn.clicked.connect(lambda checked=False, e=entry: self._zoom_to(e))
            self._table.setCellWidget(row, 3, zoom_btn)

            clear_btn = QtWidgets.QPushButton('Clear')
            clear_btn.clicked.connect(lambda checked=False, e=entry: self._clear_one(e))
            self._table.setCellWidget(row, 4, clear_btn)

        count = len(self._entries)
        self._summary_label.setText(f'Found {count} $gui expression(s).')
        self._clear_all_btn.setEnabled(count > 0)

    def _zoom_to(self, entry):
        node = nuke.toNode(entry['node_name'])
        if node is None:
            self.refresh()
            return

        # Open parent group DAG if node lives inside a Group
        full_name = entry['node_name']
        if '.' in full_name:
            parent_name = full_name.rsplit('.', 1)[0]
            parent_node = nuke.toNode(parent_name)
            if parent_node is not None and hasattr(nuke, 'showDag'):
                nuke.showDag(parent_node)
        else:
            parent_node = nuke.root()

        with parent_node:
            for sel in nuke.selectedNodes():
                sel['selected'].setValue(False)
            node['selected'].setValue(True)
            w = node.screenWidth() or 80
            h = node.screenHeight() or 20
            nuke.zoom(1.5, [node.xpos() + (w / 2.0), node.ypos() + (h / 2.0)])

    def _clear_one(self, entry):
        node = nuke.toNode(entry['node_name'])
        if node is None or entry['knob_name'] not in node.knobs():
            self.refresh()
            return

        knob = node[entry['knob_name']]
        idx = entry['channel_idx']
        if not knob.hasExpression(idx):
            self.refresh()
            return
        anim = knob.animation(idx)
        if anim is None:
            self.refresh()
            return

        undo = nuke.Undo()
        undo.begin(f"Clear $gui on {entry['node_name']}.{entry['knob_label']}")
        try:
            _clear_gui_expr(knob, idx, anim.expression())
        finally:
            undo.end()

        print(f"Removed $gui expression from {entry['node_name']}.{entry['knob_label']}")
        self.refresh()

    def _clear_all(self):
        if not self._entries:
            return
        reply = QtWidgets.QMessageBox.question(
            self,
            'Clear All $gui Expressions',
            f'Clear $gui expressions from all {len(self._entries)} knob(s)?',
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No,
        )
        if reply != QtWidgets.QMessageBox.Yes:
            return

        undo = nuke.Undo()
        undo.begin('Clear all $gui expressions')
        try:
            cleared = 0
            for entry in self._entries:
                node = nuke.toNode(entry['node_name'])
                if node is None or entry['knob_name'] not in node.knobs():
                    continue
                knob = node[entry['knob_name']]
                idx = entry['channel_idx']
                if knob.hasExpression(idx):
                    anim = knob.animation(idx)
                    if anim is not None:
                        _clear_gui_expr(knob, idx, anim.expression())
                        cleared += 1
        finally:
            undo.end()

        print(f'Removed $gui expressions from {cleared} knob(s)')
        self.refresh()


def open_gui_finder():
    global _GUI_FINDER_PANEL
    if _GUI_FINDER_PANEL is None:
        parent = QtWidgets.QApplication.activeWindow()
        _GUI_FINDER_PANEL = GuiExpressionFinder(parent=parent)
    else:
        _GUI_FINDER_PANEL.refresh()
    _GUI_FINDER_PANEL.show()
    _GUI_FINDER_PANEL.raise_()
    _GUI_FINDER_PANEL.activateWindow()


def guiTool():
    selNodes = nuke.selectedNodes()

    if not selNodes:
        open_gui_finder()
        return

    for sel in selNodes:
        has_gui_expression = False

        # Iterate through all knobs in the node
        for knob_name in sel.knobs():
            knob = sel[knob_name]
            count = _knob_channel_count(knob)

            # Check each channel of the knob for expressions
            for idx in range(count):
                if not hasattr(knob, 'hasExpression') or not knob.hasExpression(idx):
                    continue
                anim = knob.animation(idx)
                if anim is None:
                    continue
                knob_expr = anim.expression()
                if _GUI_VAR_RE.search(knob_expr):
                    has_gui_expression = True
                    _clear_gui_expr(knob, idx, knob_expr)

        if has_gui_expression:
            print(f'Removed $gui expressions from {sel.name()}')
        else:
            # Handle ScanlineRender node specifically
            if sel.Class() == 'ScanlineRender':
                smpl = int(sel['samples'].value())
                sel['samples'].setExpression('$gui ? 2 : %s' % smpl)
                print(f'Added $gui expression to samples knob of {sel.name()}')
            # General handling for 'disable' knob
            elif sel.knob('disable'):
                sel['disable'].setExpression('$gui')
                print(f'Added $gui expression to disable knob of {sel.name()}')
            else:
                print('skipped $gui handling')
