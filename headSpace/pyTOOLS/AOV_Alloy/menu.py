# AOV Alloy
import nuke
nuke.menu("Nodes").addCommand("Image/AOV Alloy", "nuke.createNode('AOV_Alloy')", icon="zb.png")

# Register Node Graph drag-and-drop handler
import aov_drop_handler
