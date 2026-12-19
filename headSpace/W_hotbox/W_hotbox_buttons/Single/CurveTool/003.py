#----------------------------------------------------------------------------------------------------------
#
# AUTOMATICALLY GENERATED FILE TO BE USED BY W_HOTBOX
#
# NAME: Create Grade
#
#----------------------------------------------------------------------------------------------------------

for i in nuke.selectedNodes():
    gradeNode = nuke.createNode('Grade')
    gradeNode.knob('white').fromScript(i.knob('intensitydata').toScript()) # animation
    gradeNode['whitepoint'].setValue(i['intensitydata'].getValue()) # single current frame