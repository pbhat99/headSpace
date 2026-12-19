# :coding: utf-8

from Qt import QtCore, QtWidgets


class SearchDialog(QtWidgets.QDialog):
    """Dialog to search a node from a list per name or per node class."""

    def __init__(self, nodes, parent=None):
        """Initialize SearchDialog

        *nodes* should be a list of Nuke nodes.

        """
        super(SearchDialog, self).__init__(parent)

        self._nodes = nodes
        self._no_filter_symbol = "-- no filter --"

        # UI Attributes
        self._names_combobox = None
        self._filters_combobox = None
        self._button_box = None

        # Initiate UI
        self._setup_ui()

        node_classes = set([node.Class() for node in nodes])
        self._filters_combobox.addItems(
            [self._no_filter_symbol] + sorted(node_classes)
        )
        self._filters_combobox.insertSeparator(1)
        self._filters_combobox.currentIndexChanged["QString"].connect(
            self._update
        )

        self._update(filter_value=self._no_filter_symbol)

        self.exec_()

    @property
    def requested_node(self):
        """Return requested node name."""
        return self._names_combobox.currentText()

    def _setup_ui(self):
        """Initiate the UI."""
        self.setWindowTitle("Search Node in DAG")

        self.resize(450, 106)
        self.setMinimumSize(QtCore.QSize(450, 106))

        layout = QtWidgets.QGridLayout(self)

        names_label = QtWidgets.QLabel("Search", self)
        names_label.setMaximumSize(QtCore.QSize(80, 80))
        self._names_combobox = QtWidgets.QComboBox(self)
        self._names_combobox.setEditable(True)
        layout.addWidget(names_label, 0, 0, 1, 1)
        layout.addWidget(self._names_combobox, 0, 1, 1, 1)

        filter_label = QtWidgets.QLabel("Class Filter", self)
        filter_label.setMaximumSize(QtCore.QSize(80, 80))
        self._filters_combobox = QtWidgets.QComboBox(self)
        self._filters_combobox.setEditable(False)
        layout.addWidget(filter_label, 1, 0, 1, 1)
        layout.addWidget(self._filters_combobox, 1, 1, 1, 1)

        buttons_layout = QtWidgets.QGridLayout()
        self._button_box = QtWidgets.QDialogButtonBox(self)
        self._button_box.setOrientation(QtCore.Qt.Horizontal)
        self._button_box.setStandardButtons(
            QtWidgets.QDialogButtonBox.Cancel | QtWidgets.QDialogButtonBox.Ok
        )
        buttons_layout.addWidget(self._button_box, 0, 2, 1, 1)

        spacer = QtWidgets.QSpacerItem(
            40, 20, QtWidgets.QSizePolicy.Expanding,
            QtWidgets.QSizePolicy.Minimum
        )
        buttons_layout.addItem(spacer, 0, 1, 1, 1)
        layout.addLayout(buttons_layout, 2, 0, 1, 2)

        self._button_box.rejected.connect(self.reject)
        self._button_box.accepted.connect(self.accept)

    def _update(self, filter_value):
        """Update available node names according to *filter_value*."""
        self._names_combobox.clear()

        if filter_value == self._no_filter_symbol:
            names = [node.name() for node in self._nodes]
        else:
            names = [
                node.name() for node in self._nodes
                if node.Class() == filter_value
            ]

        # Add empty item as combo box is editable
        self._names_combobox.addItems([""] + sorted(names))

        completer_search = QtWidgets.QCompleter(names, self)
        completer_search.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
        completer_search.setCompletionMode(QtWidgets.QCompleter.PopupCompletion)
        self._names_combobox.setCompleter(completer_search)



def search():
    """Search a node in the DAG_.

    Display a panel to look for a node by name or by node class, then zoom
    on the requested node.

    .. _DAG: https://en.wikipedia.org/wiki/Directed_acyclic_graph

    """
    nodes = nuke.allNodes(group=nuke.root())
    _panel = search_node_nuke.panel.SearchDialog(nodes)
    if not _panel.result():
        return

    node = nuke.toNode(_panel.requested_node)
    if node is not None:
        nuke.zoom(1, (node.xpos(), node.ypos()))
        