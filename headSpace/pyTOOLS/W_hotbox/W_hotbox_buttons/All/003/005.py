#----------------------------------------------------------------------------------------------------------
#
# AUTOMATICALLY GENERATED FILE TO BE USED BY W_HOTBOX
#
# NAME: Copy Class
#
#----------------------------------------------------------------------------------------------------------

try:
    from PySide6 import QtWidgets
except ImportError:
    try:
        from PySide2 import QtWidgets
    except ImportError:
        from PySide import QtGui as QtWidgets

nodeClasses = ' '.join(sorted([i.Class() for i in nuke.selectedNodes()]))

QtWidgets.QApplication.clipboard().setText(nodeClasses)

	