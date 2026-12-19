nuke.tprint('Loading Custom Tools by Prasannakumar T Bhat')



nuke.pluginAddPath('./Python')
nuke.pluginAddPath('./Gizmo')
nuke.pluginAddPath('./icons')
nuke.pluginAddPath('./smartRescue')
nuke.pluginAddPath('./Aitor_Echeveste')
nuke.pluginAddPath('./KnobScripter')




import nuke
import os


try:
	#import W_backdropper
	#import Qt
	import W_hotbox, W_hotboxManager
	import dependencyReport
	import mochaImport
	import copyFootage
	import h_viewerShortcuts
	import animatedSnap3D
	import send2mocha
	import gatherFiles
	import XCopy
	import comma
	import knob_scripter

except Exception:
    import traceback
    traceback.print_exc()


'''

try:
    import shortcuteditor
    shortcuteditor.nuke_setup()
except Exception:
    import traceback
    traceback.print_exc()


'''





#more recent items
menubar = nuke.menu("Nuke");
m = menubar.addMenu("File")
m.addCommand ("Open Recent Comp/@recent_file7", "nuke.scriptOpen(nuke.recentFile(7))", "")
m.addCommand ("Open Recent Comp/@recent_file8", "nuke.scriptOpen(nuke.recentFile(8))", "")
m.addCommand ("Open Recent Comp/@recent_file9", "nuke.scriptOpen(nuke.recentFile(9))", "")
m.addCommand ("Open Recent Comp/@recent_file10", "nuke.scriptOpen(nuke.recentFile(10))", "")
m.addCommand ("Open Recent Comp/@recent_file11", "nuke.scriptOpen(nuke.recentFile(11))", "")
m.addCommand ("Open Recent Comp/@recent_file12", "nuke.scriptOpen(nuke.recentFile(12))", "")
m.addCommand ("Open Recent Comp/@recent_file13", "nuke.scriptOpen(nuke.recentFile(13))", "")
m.addCommand ("Open Recent Comp/@recent_file14", "nuke.scriptOpen(nuke.recentFile(14))", "")
m.addCommand ("Open Recent Comp/@recent_file15", "nuke.scriptOpen(nuke.recentFile(15))", "")
m.addCommand ("Open Recent Comp/@recent_file16", "nuke.scriptOpen(nuke.recentFile(16))", "")
m.addCommand ("Open Recent Comp/@recent_file17", "nuke.scriptOpen(nuke.recentFile(17))", "")
m.addCommand ("Open Recent Comp/@recent_file18", "nuke.scriptOpen(nuke.recentFile(18))", "")
m.addCommand ("Open Recent Comp/@recent_file19", "nuke.scriptOpen(nuke.recentFile(19))", "")
m.addCommand ("Open Recent Comp/@recent_file20", "nuke.scriptOpen(nuke.recentFile(20))", "")
m.addCommand ("Open Recent Comp/@recent_file21", "nuke.scriptOpen(nuke.recentFile(21))", "")
m.addCommand ("Open Recent Comp/@recent_file22", "nuke.scriptOpen(nuke.recentFile(22))", "")



nuke.menu('Nuke').addCommand('Edit/NodeGraph/W_scaleTree', 'import W_scaleTree ; W_scaleTree.scaleTreeFloatingPanel()', 'alt+`')

nuke.menu('Nuke').addCommand('Edit/NodeGraph/Align Dots', "import AlignDots ; AlignDots.AlignDots()", 'Shift+.', shortcutContext=2)

nuke.menu('Nuke').addCommand('Edit/NodeGraph/myMerge','import myMerge ; myMerge.mergeThis()', 'm', shortcutContext=2)


nuke.menu('Nuke').addCommand('Edit/NodeGraph/Convert Gizmo','import convertGizmosToGroups ; convertGizmosToGroups.convertGizmosToGroups()','Ctrl+shift+g')



#nuke.menu('Nuke').addCommand('Edit/NodeGraph/autoBackdrop', 'import autoBackdrop ; autoBackdrop.autoBackdrop()', 'Alt+b')

nuke.menu('Nuke').addCommand('Edit/NodeGraph/recursiveLoad','nuke.load("recursiveLoad"), recursive_read()',  'alt+r')



nuke.menu('Nuke').addCommand('Edit/NodeGraph/GrayAutoBackdrop', 'import GrayAutoBackdrop ; GrayAutoBackdrop.GrayAutoBackdrop()', 'alt+b', shortcutContext=2)


# Functions Menu
menubar = nuke.menu("Nuke")
f = menubar.addMenu("-{ PB }-", icon='mill.png')
f.addCommand ('Dependency Report',	'dependencyReport.do()')
f.addCommand ('Script Cleaner',		'scriptCleaner.do()')
f.addCommand ("UPaste",			"XCopy.upaste()")
f.addCommand("WrapItUp", 		"import WrapItUp ; WrapItUp.WrapItUp()")
f.addCommand("mergeTransforms", 	"import mergeTransforms ; mergeTransforms.start()")
f.addCommand('destroyDuplicateReadNodes', 'import dupReadDestroy ; dupReadDestroy.DupReadDestroyer().destroy()','shift+t')

f.addCommand("Nodes to python...", "import nodes_to_python ; nuke.display('nodes_to_python.create_python()', nuke.root(), 'Selected nodes as Python',1000)")

f.addCommand('multi knob edit tool', 'import MultiKnobEdit ; MultiKnobEdit.multiEditExec()', 'F12')

f.addCommand('shuffle From Viewer', 'import shuffleFromViewer ; shuffleFromViewer.shuffleFromViewer()', 'v')











#  $GUI Toggle
def disableGUI():
	for dis in nuke.selectedNodes():
		if dis['disable'].hasExpression():
			dis['disable'].clearAnimated()
			dis['disable'].setValue(0)
		else:
			dis['disable'].setExpression('$gui')
	return

nuke.menu('Nuke').addCommand('Edit/NodeGraph/GUI Disable','disableGUI()','shift+d')





#paste clipboard to stickyNote
def pasteNote():
  try:
     from PySide2 import QtWidgets
  except:
     from PySide import QtGui as QtWidgets
  clipboard = str('<align=left>') + '\n' + QtWidgets.QApplication.clipboard().text()
  clipboard = clipboard.encode('utf-8')

     #copyClip = QtGui.QApplication.clipboard().setText("Yay")
  sn = nuke.createNode("StickyNote")
  sn.knob('label').setValue(clipboard)

nuke.menu('Nodes').addCommand('Other/StickyNote','pasteNote()','alt+n')


# Animation Maker
nuke.menu('Animation').addCommand( 'Animation Maker...', 'import AnimationMaker ; AnimationMaker.showWindow()','',icon='ParticleBounce.png')

#reduce keyframes
nuke.menu('Animation').addCommand( 'Reduce Keyframes', "import reduceKeyframes ; reduceKeyframes.doReduceKeyframes()" )

# Personal Default Node Settings
nuke.knobDefault('Erode.channels','rgba')
nuke.knobDefault('PostageStamp.label','[file tail [knob [topnode].file]]')
nuke.knobDefault('PostageStamp.hide_input','1')
nuke.knobDefault('DirBlurWrapper.BlurType','linear')
nuke.knobDefault('DirBlurWrapper.BlurLayer','rgba')
nuke.knobDefault('Merge.bbox','B')

nuke.knobDefault('zoom_window_behaviour', '3')

nuke.knobDefault('Multiply.label','[value value]')
nuke.knobDefault('Multiply.value','0')
nuke.knobDefault('Multiply.invert_mask','0')


nuke.knobDefault('Blur.channels','rgba')
nuke.knobDefault('Blur.size','2')
nuke.knobDefault('Blur.label','[value size]')

nuke.knobDefault("STMap.uv","rgb")
nuke.knobDefault('Read.auto_alpha','true')
nuke.knobDefault('Viewer.full_frame_processing','true')
nuke.knobDefault('Viewer.gl_lighting','true')
nuke.knobDefault('BackdropNode.note_font_size','99')

nuke.knobDefault('Roto.cliptype','no clip')
nuke.knobDefault('Radial.cliptype','no clip')
nuke.knobDefault('RotoPaint.cliptype','no clip')

nuke.knobDefault('FilterErode.filter','gaussian')
nuke.knobDefault('Constant.channels','rgba')

nuke.knobDefault("Write.mov.colorspace", "MillView")
nuke.knobDefault("Write.mov.codec","apch")
nuke.knobDefault("Write.mov.mov64_codec", "apch")

nuke.knobDefault("Write.label", "[ lindex [split [filename] /] end-2]")




# JOB in Test

jobName = os.getenv('MILL_EPISODE_PATH')
shotName = os.getenv('MILL_SHOT_PATH')
blrName = os.getenv('MILL_SHOT_ELEMENT_PATH')

if jobName == None :
	nuke.ask('no job selected, continue?')
elif shotName == None :
	nuke.addFavoriteDir ('[ JOB ]', jobName, nuke.IMAGE | nuke.SCRIPT, tooltip='job folder by PB')
	nuke.tprint ('no shot selected, Skipped')
elif blrName == None :
	nuke.addFavoriteDir ('[ JOB ]', jobName, nuke.IMAGE | nuke.SCRIPT, tooltip='job folder by PB')
	nuke.addFavoriteDir ('[ SHOT ]', shotName, nuke.IMAGE | nuke.SCRIPT, tooltip='shot folder by PB')
	nuke.tprint ('no BLR folder selected')
else:
	nuke.addFavoriteDir ('[ JOB ]', jobName, nuke.IMAGE | nuke.SCRIPT, tooltip='job folder by PB')
	nuke.addFavoriteDir ('[ SHOT ]', shotName, nuke.IMAGE | nuke.SCRIPT, tooltip='shot folder by PB')
	nuke.addFavoriteDir ('[ n_BLR ]', blrName, nuke.IMAGE | nuke.SCRIPT, tooltip='BLR folder by PB')







#Mirror Nodes

nuke.menu('Nuke').addCommand('Edit/NodeGraph/Mirror horizontally', 'import mirrorNodes ; mirrorNodes.mirrorNodes( nuke.selectedNodes(), direction="x" )', 'alt+ctrl+x')
nuke.menu('Nuke').addCommand('Edit/NodeGraph/Mirror vertically', 'import mirrorNodes ; mirrorNodes.mirrorNodes( nuke.selectedNodes(), direction="y" )', 'alt+ctrl+y')


#W_smartAlign
import W_smartAlign
nuke.menu('Nuke').addCommand('Edit/NodeGraph/Align Left', 'W_smartAlign.alignNodes("left")',"Alt+Shift+left", shortcutContext=2)
nuke.menu('Nuke').addCommand('Edit/NodeGraph/Align Right', 'W_smartAlign.alignNodes("right")',"Alt+Shift+right", shortcutContext=2)
nuke.menu('Nuke').addCommand('Edit/NodeGraph/Align Up',	'W_smartAlign.alignNodes("up")', "Alt+Shift+up", shortcutContext=2)
nuke.menu('Nuke').addCommand('Edit/NodeGraph/Align Down', 'W_smartAlign.alignNodes("down")', "Alt+Shift+down", shortcutContext=2)



# Add menu items under the Axis Menu

try:
	from animatedSnap3D import *
	m = nuke.menu('Axis').findItem('Snap')
	m.addSeparator()
	m.addCommand('Match position - ANIMATED', 'animatedSnap3D.translateThisNodeToPointsAnimated()')
	m.addCommand('Match position, orientation - ANIMATED', 'animatedSnap3D.translateRotateThisNodeToPointsAnimated()')
	m.addCommand('Match position, orientation, scale - ANIMATED', 'animatedSnap3D.translateRotateScaleThisNodeToPointsAnimated()')
except:
	pass

if nuke.NUKE_VERSION_MAJOR < 11:
	#import unsuported here
	print ('new nuke version')
else:
	#anything here
	print ('old nuke version')



#Toggle viewer gamma & exp 
gamma = 1
exp = 1
def reset_viewer():

    global gamma
    global exp

    viewer = nuke.activeViewer().node()
    if viewer['gamma'].value() == 1 and viewer['gain'].value() == 1:
        viewer['gamma'].setValue(gamma)
        viewer['gain'].setValue(exp)
    else:
        gamma = viewer['gamma'].value()
        exp = viewer['gain'].value()
        viewer['gamma'].setValue(1)
        viewer['gain'].setValue(1)

nuke.menu("Nuke").addCommand("Viewer/Toggle y & e", "reset_viewer()","shift+q")

# label replaced by rename
def nLabel():
    lbl = nuke.selectedNode().knob('label').getValue()
    txt = nuke.getInput('Change label', lbl)
    if txt:
        for n in nuke.selectedNodes():
            n['label'].setValue(txt)
nuke.menu("Nuke").addCommand("Edit/Node/Label", "nLabel()","n")



######## shared ToolSets ####################
# shared_toolsets
# Setup your SharedToolSets folder here

import sys

if nuke.GUI:

  import shared_toolsets
  
  sharedToolSetsPaths = {
    "linux2" : "/jobs/ads/training/2D/SharedToolSets",   #LINUX
    "win32"  : "C:/some/nice/place/SharedToolSets",     #WINDOWS
    "darwin" : "/Volume/some/nice/place/SharedToolSets" #MACOS
  }

  def toolSetsFilenameFilter(filename):
      if nuke.env['MACOS']:
          # uppercase
          filename = filename.replace( 'P:', '/Volumes/Project' )
          # lowercase
          filename = filename.replace( 'p:', '/Volumes/Project' )
      elif nuke.env['WIN32']:
          # lowercase
          filename = filename.replace( 'D:', 'C:' )
          filename = filename.replace( '/Volumes/Project', 'P:' )
      elif nuke.env['LINUX']:
          filename = filename.replace( 'P:', '/mnt/project' )
          filename = filename.replace( '/Volumes/Project', '/mnt/project' )
      return filename

  platform = sys.platform

  sharedToolSetsPath = "/jobs/ads/training/2D/SharedToolSets" #sharedToolSetsPaths[platform]
  shared_toolsets.setSharedToolSetsPath(sharedToolSetsPath)
  shared_toolsets.addFileFilter(toolSetsFilenameFilter)

  shared_toolsets.createToolsetsMenu(nuke.menu("Nodes"))
  shared_toolsets.createToolsetsMenu(nuke.menu("Nuke"))


######## add on creates ###########

def xprt():
    n = nuke.thisNode()
    if n.knob('Export'):
       print('export is exists')
    else:
       n.addKnob(nuke.Tab_Knob('Export'))
       n.addKnob(nuke.PyScript_Knob('ExportRoto', "Export Roto", "i= nuke.thisNode()\nrt = nuke.createNode('Roto')\nrt['translate'].fromScript(i['translate'].toScript())\nrt['rotate'].fromScript(i['rotate'].toScript())\nrt['scale'].fromScript(i['scale'].toScript())\nrt['center'].fromScript(i['center'].toScript())\nrt['opacity'].setValue(1)\nrt['label'].setValue('Tracked')"))
       n.addKnob(nuke.PyScript_Knob('ExportRotoPaint', "Export RotoPaint", "i= nuke.thisNode()\nrt = nuke.createNode('RotoPaint')\nrt['translate'].fromScript(i['translate'].toScript())\nrt['rotate'].fromScript(i['rotate'].toScript())\nrt['scale'].fromScript(i['scale'].toScript())\nrt['center'].fromScript(i['center'].toScript())\nrt['opacity'].setValue(1)\nrt['label'].setValue('Tracked')"))

nuke.addOnCreate (xprt, nodeClass='Tracker4')







nuke.tprint('Loaded!')


