#----------------------------------------------------------------------------------------------------------
#
# AUTOMATICALLY GENERATED FILE TO BE USED BY W_HOTBOX
#
# NAME: Copy Path
#
#----------------------------------------------------------------------------------------------------------

x = '\n\n'
for i in nuke.selectedNodes():
    fl = i.knob('file').value()
    f = fl.split('/')[-2] + ':\n' + fl
    x = x + f + '\n\n'
print (x)
 
clipboard = QtWidgets.QApplication.clipboard()
clipboard.setText(f)