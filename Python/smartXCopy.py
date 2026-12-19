import nuke
import os
import getpass
import pwd
from Qt import QtWidgets, QtGui, QtCore

window = None
USER_DIR = {}

def paste():
    usr=getpass.getuser()
    fname="/usr/people/"+usr+"/.nuke/smartCopy/smartCopy.nk"
    if os.path.exists(fname):
        nuke.nodePaste(fname)
    else:
        nuke.message("Oh, you are new here... Is this your first time?")

def copy():
    global window
    window = QtWidgets.QDialog()
    window.setWindowTitle('Send to')
    window.resize(200, 100)
    
    ctn_layout = QtWidgets.QVBoxLayout(window)
    label = QtWidgets.QLabel('Send to:')

    input_line = QtWidgets.QLineEdit()
    completer = QtWidgets.QCompleter()
    completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
    input_line.setCompleter(completer)

    model = QtCore.QStringListModel()
    completer.setModel(model)
    get_user(model)

    buttons = QtWidgets.QDialogButtonBox(window)
    ok_btn = buttons.addButton('Ok', QtWidgets.QDialogButtonBox.AcceptRole)
    cal_btn = buttons.addButton('Cancel', QtWidgets.QDialogButtonBox.RejectRole)
    ok_btn.clicked.connect(lambda: do_copy(input_line.text()))
    cal_btn.clicked.connect(window.close)
    ctn_layout.addWidget(label)
    ctn_layout.addWidget(input_line)
    ctn_layout.addWidget(buttons)

    window.show()

def get_user(model):
    global USER_DIR
    usr_id = os.listdir('/usr/people')
    usr_id = filter(lambda x: os.path.isdir(os.path.join('/usr/people', x)), usr_id)

    for u in usr_id:
        try:
            usr_name = pwd.getpwnam(u).pw_gecos
            USER_DIR[usr_name] = u
        except:
            pass
    all_usr = USER_DIR.keys()
    all_usr.sort()
    model.setStringList(all_usr)

def do_copy(usr_full):
    # Get mill user name
    if usr_full in USER_DIR:
        usr = USER_DIR[usr_full]

        if usr:
            usr_dir="/usr/people/"+usr
            if not os.path.isdir(usr_dir):
                QtWidgets.QMessageBox.warning(window, 'Warning', 'Can not find user home directory.')
                return
            dirname = usr_dir +"/.nuke/smartCopy/"
            if not os.path.exists(dirname):
                print 'Create folder under ' + usr
                os.mkdir(os.path.dirname(dirname))
            try:
                nuke.nodeCopy(dirname+"smartCopy.nk")
                print 'Nodes copy successfully.'
            except:
                QtWidgets.QMessageBox.warning(window, 'Warning', 'Nothing is selected.')

            window.close()
        else:
            QtWidgets.QMessageBox.warning(window, 'Warning', 'Input is empty.')
    else:
        QtWidgets.QMessageBox.warning(window, 'Warning', 'User name not found.')

