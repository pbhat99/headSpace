nuke.pluginAddPath('./aeBrokenShapes')

nuke.pluginAddPath('./aeTransform')

nuke.pluginAddPath('./aePowerPin')

nuke.pluginAddPath('./aeRelight2D')

nuke.pluginAddPath('./aeBrokenEdges')

nuke.pluginAddPath('./aeFiller')

nuke.pluginAddPath('./aeMotionBlur')



####Integrate aePowerPin in the Tracker
def OnTrackerCreate():
	import aePowerPinFun; aePowerPinFun.creation()
nuke.addOnCreate(OnTrackerCreate , nodeClass="Tracker4")

#####Integrate aePowerPin in the Planar Tracker
def OnPlanarCreate(): 
	import aePowerPinFun; aePowerPinFun.creation_planar()
nuke.addOnCreate(OnPlanarCreate , nodeClass="Roto")


'''
def OnViewerCreate():
    import aeSnapShot; aeSnapShot.launch()
nuke.addOnCreate(OnViewerCreate , nodeClass="Viewer")
'''





toolbar = nuke.toolbar("Nodes")
m = toolbar.addMenu("SharedToolSets/Aitor Echeveste", icon="AitorEchevesteNukeLogo.png")

m.addCommand("aeAnamorphic", "nuke.createNode(\"aeAnamorphic\")", icon="aeAnamorphic_icon.png")
m.addCommand("aeRefracTHOR", "nuke.createNode(\"aeRefracTHOR\")", icon="aeRefracTHOR_icon.png")
m.addCommand("aePowerPin", "nuke.createNode(\"aePowerPin\")", icon="aePowerPin_icon.png")
m.addCommand("aeBrokenShapes", "nuke.createNode(\"aeBrokenShapes\")", icon="BrokenShapes_icon.png")
m.addCommand("aeTransform", "nuke.createNode(\"aeTransform\")", icon="aeTransform_icon.png")
m.addCommand("aeRelight2D", "nuke.createNode(\"aeRelight2D\")", icon="aeRelight2D_icon.png")
m.addCommand("aeBrokenEdges", "nuke.createNode(\"aeBrokenEdges\")", icon="BrokenEdges_icon.png")
m.addCommand("aeFiller", "nuke.createNode(\"aeFiller\")", icon="aeFiller_icon.png")
m.addCommand("aeMotionBlur", "nuke.createNode(\"aeMotionBlur\")", icon="aeMotionBlur_icon.png")






nuke.tprint('(c) Aitor Echeveste')
