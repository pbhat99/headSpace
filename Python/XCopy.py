import nuke
import os
import getpass
#import PySide.QtCore as QtCore
#import PySide.QtGui as QtGui

if nuke.NUKE_VERSION_MAJOR < 11:
    from PySide import QtCore, QtGui, QtGui as QtWidgets
else:
    from PySide2 import QtGui, QtCore, QtWidgets

def paste():
    usr=getpass.getuser()
    fname="/usr/people/"+usr+"/.nuke/XCopy/XCopy.nk"
    if os.path.exists(fname):
        nuke.nodePaste(fname)
    else:
        nuke.message("Nothing to paste... Is this your first time?")



class XCopyDialog (QtWidgets.QWidget):

    def __init__(self,parent = QtWidgets.QApplication.activeWindow()):
    
        #parent the Dialog to the existing Nuke Window, inspired by Johan Borgstrom http://www.theshapeofmotion.com/interesting/pyside-nuke-parent-qwidget-to-main-window/
        QtWidgets.QWidget.__init__(self, parent)
        self.setLayout(QtWidgets.QGridLayout())
        self.my_parent = parent
        self.setWindowFlags(QtCore.Qt.Window)
        
        #set window title
        self.setWindowTitle("XCopy")
        
     #line edit with auto complete
        lineedit = QtWidgets.QLineEdit()
        lineedit_completer = QtWidgets.QCompleter()
        lineedit.setCompleter(lineedit_completer)
        model = QtGui.QStringListModel()
        auto_complete_list = []
        for user in os.listdir(os.path.join(os.sep, 'mill3d', 'users')):
              auto_complete_list.append(user)
              model.setStringList(auto_complete_list)
              lineedit_completer.setModel(model)
        
        #create ok and cancel button
        self.okButton=QtWidgets.QPushButton("Copy")
        self.cancelButton=QtWidgets.QPushButton("Cancel")
        
        self.label=QtWidgets.QLabel("XCopy to:")
            
        #add UI Elements
        self.layout().addWidget(self.label,1,0)
        self.layout().addWidget(lineedit,2,0,2,2)
        self.layout().addWidget(self.okButton,4,0)
        self.layout().addWidget(self.cancelButton,4,1)

        def onOK():
            usr=lineedit.text()
            if usr:
             dirname="/usr/people/"+usr+"/.nuke/XCopy/"

            if not os.path.exists(dirname):
                os.mkdir(os.path.dirname(dirname))

            nuke.nodeCopy(dirname+"XCopy.nk")
         
            self.close()
        
        #self explenatory ;)
        def onCancel():
            self.close()
        
            
        def closeWindow():
            self.close()
            
            
        #connect signals to slots
        self.okButton.clicked.connect(onOK)
        self.cancelButton.clicked.connect(onCancel)

def copy():
     x=XCopyDialog()
     x.show()



class UCopyDialog (QtWidgets.QWidget):

    def __init__(self,parent = QtWidgets.QApplication.activeWindow()):
    
        #parent the Dialog to the existing Nuke Window, inspired by Johan Borgstrom http://www.theshapeofmotion.com/interesting/pyside-nuke-parent-qwidget-to-main-window/
        QtWidgets.QWidget.__init__(self, parent)
        self.setLayout(QtWidgets.QGridLayout())
        self.my_parent = parent
        self.setWindowFlags(QtCore.Qt.Window)
        
        #set window title
        self.setWindowTitle("U-Paste")
        
     #line edit with auto complete
        lineedit = QtWidgets.QLineEdit()
        lineedit_completer = QtWidgets.QCompleter()
        lineedit.setCompleter(lineedit_completer)
        model = QtGui.QStringListModel()
        auto_complete_list = []
        for user in os.listdir(os.path.join(os.sep, 'mill3d', 'users')):
              auto_complete_list.append(user)
        model.setStringList(auto_complete_list)
        lineedit_completer.setModel(model)
        
        #create ok and cancel button
        self.okButton=QtWidgets.QPushButton("Paste")
        self.cancelButton=QtWidgets.QPushButton("Cancel")
        
        self.label=QtWidgets.QLabel("XPaste From:")
            
        #add UI Elements
        self.layout().addWidget(self.label,1,0)
        self.layout().addWidget(lineedit,2,0,2,2)
        self.layout().addWidget(self.okButton,4,0)
        self.layout().addWidget(self.cancelButton,4,1)

        def onOK():
            usr=lineedit.text()
            if usr:
             dirname="/usr/people/"+usr+"/.nuke/XCopy/"

            if not os.path.exists(dirname):
                nuke.message("Nothing to paste... ")
            self.close()

            nuke.nodePaste(dirname+"XCopy.nk")
         
            self.close()
        
        #self explenatory ;)
        def onCancel():
            self.close()
        
            
        def closeWindow():
            self.close()
            
            
        #connect signals to slots
        self.okButton.clicked.connect(onOK)
        self.cancelButton.clicked.connect(onCancel)


def upaste():
     x=UCopyDialog()
     x.show()
