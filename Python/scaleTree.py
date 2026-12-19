from PySide import QtGui, QtCore

import nuke
import os
from nukescripts import panels

#----------------------------------------------------------------------------------------------------------
#Add to menu.py:
#----------------------------------------------------------------------------------------------------------
'''
import scaleTree
nukeMenu.addCommand('Edit/Node/scaleTree', 'scaleTree.scaleTreeFloatingPanel()', 'alt+`')
'''

#----------------------------------------------------------------------------------------------------------

#Location of the icons
iconFolder = os.getenv('HOME') + '/.nuke/icons/scaleTree'

#----------------------------------------------------------------------------------------------------------

class scaleTreeWidget(QtGui.QWidget):

    def __init__(self):

        super(scaleTreeWidget, self).__init__()

        self.setWindowTitle ('scaleTree')
        self.setWindowFlags(QtCore.Qt.WindowStaysOnTopHint)
        self.setMinimumWidth(250)

        masterLayout = QtGui.QVBoxLayout()

        #--------------------------------------------------------------------------------------------------
        #Pivot manipulator
        #--------------------------------------------------------------------------------------------------

        self.setPivotWidget = pivotWidget()

        #add to layout
        pivotLayout = QtGui.QHBoxLayout()
        pivotLayout.addStretch()
        pivotLayout.addLayout(self.setPivotWidget)
        pivotLayout.addStretch()

        #--------------------------------------------------------------------------------------------------
        #Sliders
        #--------------------------------------------------------------------------------------------------

        sliderLayout = QtGui.QVBoxLayout()

        self.maxSlider = 200

        #uniform
        self.uniformSlider = QtGui.QSlider(QtCore.Qt.Horizontal)
        self.uniformSlider.setMinimum(0)
        self.uniformSlider.setMaximum(self.maxSlider)
        self.uniformSlider.setValue(self.maxSlider/2)

        self.uniformSlider.sliderPressed.connect(self.scanTree)
        self.uniformSlider.sliderMoved.connect(lambda: self.scaleTree(self.uniformSlider,['horizontal','vertical']))
        self.uniformSlider.sliderReleased.connect(self.resetSlider)

        #horizontal
        self.horizontalSlider = QtGui.QSlider(QtCore.Qt.Horizontal)
        self.horizontalSlider.setMinimum(0)
        self.horizontalSlider.setMaximum(self.maxSlider)
        self.horizontalSlider.setValue(self.maxSlider/2)

        self.horizontalSlider.sliderPressed.connect(self.scanTree)
        self.horizontalSlider.valueChanged.connect(lambda: self.scaleTree(self.horizontalSlider,['horizontal']))
        self.horizontalSlider.sliderReleased.connect(self.resetSlider)

        #vertical
        self.verticalSlider = QtGui.QSlider(QtCore.Qt.Horizontal)
        self.verticalSlider.setMinimum(0)
        self.verticalSlider.setMaximum(self.maxSlider)
        self.verticalSlider.setValue(self.maxSlider/2)

        self.verticalSlider.sliderPressed.connect(self.scanTree)
        self.verticalSlider.valueChanged.connect(lambda: self.scaleTree(self.verticalSlider,['vertical']))
        self.verticalSlider.sliderReleased.connect(self.resetSlider)

        #add to layout
        sliderLayout.addSpacing(25)
        sliderLayout.addWidget(QtGui.QLabel('Uniform'))
        sliderLayout.addWidget(self.uniformSlider)
        sliderLayout.addSpacing(25)
        sliderLayout.addWidget(QtGui.QLabel('Horizontal'))
        sliderLayout.addWidget(self.horizontalSlider)
        sliderLayout.addWidget(QtGui.QLabel('Vertical'))
        sliderLayout.addWidget(self.verticalSlider)

        #--------------------------------------------------------------------------------------------------
        #Assamble UI
        #--------------------------------------------------------------------------------------------------

        masterLayout.addSpacing(25)
        masterLayout.addLayout(pivotLayout)
        masterLayout.addSpacing(25)
        masterLayout.addLayout(sliderLayout)
        masterLayout.addSpacing(25)
        masterLayout.addStretch()

        self.setLayout(masterLayout)

        #--------------------------------------------------------------------------------------------------
        #Add shortcuts
        #--------------------------------------------------------------------------------------------------

        #quit

        try:
            self.closeAction = QtGui.QAction(self)
            shortcut = nuke.menu('Nuke').findItem('Edit/Node/scaleTree').shortcut()
            self.closeAction.setShortcut(QtGui.QKeySequence().fromString(shortcut))
            self.closeAction.triggered.connect(self.close)
            self.addAction(self.closeAction)
        except:
            pass

        #corners

        self.setPivotActionTL = QtGui.QAction(self)
        self.setPivotActionTR = QtGui.QAction(self)
        self.setPivotActionBL = QtGui.QAction(self)
        self.setPivotActionBR = QtGui.QAction(self)

        self.setPivotActionTL.setShortcut(QtGui.QKeySequence(QtCore.Qt.Key_1))
        self.setPivotActionTR.setShortcut(QtGui.QKeySequence(QtCore.Qt.Key_2))
        self.setPivotActionBL.setShortcut(QtGui.QKeySequence(QtCore.Qt.Key_3))
        self.setPivotActionBR.setShortcut(QtGui.QKeySequence(QtCore.Qt.Key_4))

        self.setPivotActionTL.triggered.connect(lambda: self.setPivotWidget.allButtons[0].mouseReleaseEvent(''))
        self.setPivotActionTR.triggered.connect(lambda: self.setPivotWidget.allButtons[2].mouseReleaseEvent(''))
        self.setPivotActionBL.triggered.connect(lambda: self.setPivotWidget.allButtons[6].mouseReleaseEvent(''))
        self.setPivotActionBR.triggered.connect(lambda: self.setPivotWidget.allButtons[8].mouseReleaseEvent(''))

        self.addAction(self.setPivotActionTL)
        self.addAction(self.setPivotActionTR)
        self.addAction(self.setPivotActionBL)
        self.addAction(self.setPivotActionBR)


        #--------------------------------------------------------------------------------------------------

        #Spawn widget at current location of cursor
        self.adjustSize()
        self.move(QtGui.QCursor().pos() - QtCore.QPoint((self.width()/2),(self.height()/2)))

        #set pivot to center
        self.setPivotWidget.allButtons[4].mouseReleaseEvent('')

    def scanTree(self):
        '''
        Calculate all need information regarding the current selection. Before doing any actual scaling.
        This method is called when the user starts dragging one of the sliders.
        '''

        selection = nuke.selectedNodes()

        #if there are less than two nodes selected. DOn't do any scaling at all
        if len(selection) < 2:
            self.ignore = True
            return


        #Dictionary of all nodes with current position values. {[Node object] : (x pos, y position)}
        #Positions are all neutralized by taking the size of the node in account.

        self.nodePositions = {}

        allXpos = []
        allYpos = []

        for i in selection:

            #create lists and a dictionary storing position data
            if i.Class() != 'BackdropNode':

                x = i.xpos()+(i.screenWidth()/2)
                y = i.ypos()+(i.screenHeight()/2)

                self.nodePositions[i] = (x, y)

                allXpos.append(x)
                allYpos.append(y)

            else:
                #If a backdrop node is encountered, store the width and height as well as the regular position data.

                #clear current selection
                [node.knob('selected').setValue(False) for node in selection]
                #store the nodes inside the backdrop in a list
                i.selectNodes()
                backdropSelection = nuke.selectedNodes()
                #restore original selection
                [node.knob('selected').setValue(False) for node in backdropSelection]
                [node.knob('selected').setValue(True) for node in selection]

                if len(backdropSelection) > 0:
                    allPositionData = [[node.xpos(), node.ypos(), node.screenWidth(), node.screenHeight()] for node in backdropSelection]

                    selectionX = min([pos[0]+(pos[2]/2) for pos in allPositionData])
                    selectionY = min([pos[1]+(pos[3]/2) for pos in allPositionData])

                    selectionW = max([pos[0]+(pos[2]/2) for pos in allPositionData])
                    selectionH = max([pos[1]+(pos[3]/2) for pos in allPositionData])

                    offsetX = i.xpos() - selectionX
                    offsetY = i.ypos() - selectionY
                    offsetW = (i.xpos() + i.knob('bdwidth').value()) - selectionW
                    offsetH = (i.ypos() + i.knob('bdheight').value()) - selectionH

                    self.nodePositions[i] = (selectionX, selectionY, selectionW, selectionH, offsetX, offsetY, offsetW, offsetH)

                else:
                    #if backdrop is empty, threat it as any other node
                    x = i.xpos()+(i.screenWidth()/2)
                    y = i.ypos()+(i.screenHeight()/2)

                    self.nodePositions[i] = (x, y)

                    allXpos.append(x)
                    allYpos.append(y)


        #calculate the most extreme values to define the borders of the selection
        minXpos = min(allXpos)
        maxXpos = max(allXpos)

        maxYpos = max(allYpos)
        minYpos = min(allYpos)

        #set the pivotpoint
        self.pivotX = (maxXpos * self.setPivotWidget.pivot[0]) + (minXpos * (1 - self.setPivotWidget.pivot[0]))
        self.pivotY = (maxYpos * self.setPivotWidget.pivot[1]) + (minYpos * (1 - self.setPivotWidget.pivot[1]))

        self.ignore = False

        #add the scaling of the nodes to the stack of preformed actions to offer the user the option to undo it.
        self.undo = nuke.Undo()
        self.undo.begin("Scale Nodes")

    def scaleTree(self, slider, mode):
        '''
        Scale the currently selected nodes.
        This method is called when the user is actually moving one of the sliders.
        '''

        if not self.ignore:

            multiplier = float(slider.value())/(self.maxSlider/2)
            #make the slider act exponential rather than linear when the value is above 1.
            if multiplier > 1:
                multiplier *= multiplier

            for i in self.nodePositions.keys():
                
                if len(self.nodePositions[i]) == 2:
                #wehn dealing with a backdrop node, not only adjust the postion but also the scale.

                    if 'horizontal' in mode:
                        screenWidth = i.screenWidth()/2
                        newPos = int((self.pivotX - ((self.pivotX - self.nodePositions[i][0]) * multiplier)) - screenWidth)
                        i.setXpos(newPos)
    
                    if 'vertical' in mode:
                        screenHeight = i.screenHeight()/2
                        newPos = int((self.pivotY - ((self.pivotY - self.nodePositions[i][1]) * multiplier)) - screenHeight)
                        i.setYpos(newPos)
                
                else:
                    if 'horizontal' in mode:

                        newPos = int(self.pivotX - ((self.pivotX - self.nodePositions[i][0]) * multiplier)) + self.nodePositions[i][4]
                        newWidth = int((self.pivotX - ((self.pivotX - self.nodePositions[i][2]) * multiplier)) + self.nodePositions[i][6] ) - newPos

                        i.knob('bdwidth').setValue(newWidth)
                        i.setXpos(newPos)

                    if 'vertical' in mode:

                        newPos = int(self.pivotY - ((self.pivotY - self.nodePositions[i][1]) * multiplier)) + self.nodePositions[i][5]
                        newHeight = int((self.pivotY - ((self.pivotY - self.nodePositions[i][3]) * multiplier)) + self.nodePositions[i][7] ) - newPos

                        i.knob('bdheight').setValue(newHeight)
                        i.setYpos(newPos)

    def resetSlider(self):
        #reset the sliders when the user releases the mouse.
        #use the ignore variable to make sure the nodes in the DAG are not affected by this.

        currentIgnoreValue = self.ignore
        self.ignore = True
        self.uniformSlider.setValue(self.maxSlider/2)
        self.horizontalSlider.setValue(self.maxSlider/2)
        self.verticalSlider.setValue(self.maxSlider/2)
        self.ignore = currentIgnoreValue

        self.undo.end()

#----------------------------------------------------------------------------------------------------------

class pivotWidget(QtGui.QGridLayout):
    '''
    A widget that let's the user interactivaly set a pivot point fro where the nodes in the DAG will be scaled.
    '''
    def __init__(self):
        super(pivotWidget, self).__init__()

        self.allButtons = []

        self.setSpacing(0)
        for i in range(9):
            button = pivotButton(self,i)
            self.addWidget(button,i/3,i%3)
            self.allButtons.append(button)

        self.pivot = (.5,.5)


    def updateButtons(self,buttonID):
        for i in self.allButtons:
            i.update(buttonID)

#----------------------------------------------------------------------------------------------------------

class pivotButton(QtGui.QLabel):
    '''
    The buttons that are used to built the pivotWidget.
    '''
    def __init__(self, parent, position):
        super(pivotButton, self).__init__()

        self.parent = parent
        self.position = position

        #make sure the path to the icon folder doesn't end with a slash
        global iconFolder
        while iconFolder[-1] == '/':
            iconFolder = iconFolder[:-1]

        self.imageFile = '%s/scaleTree_pivotArrow_%i.png'%(iconFolder,position)

        self.setPixmap(QtGui.QPixmap(self.imageFile))

    def mouseReleaseEvent(self,event):
        #set pivot
        self.parent.updateButtons(self.position)
        self.parent.pivot = [(self.position%3)/2.0,(self.position/3)/2.0]

    def update(self,buttonID):
        '''
        Change the icon of the buttons when the user changes the pivot.
        '''

        #the button in the center of the widget has index 4
        offset = 4 - buttonID

        newPosition = self.position + offset

        #when placing the pivot in one of the side tiles,
        #tiles will reappear on the other side of the widget (like snake)
        #make sure that doesn't happen by forcing those tiles to be empty.
        for i in [ [0,3,6], [2,5,8] ]:
            if buttonID in i and newPosition in i:
                newPosition = 9
                break

        #there are only 9 icons (9 being an empty tile).
        #if a button ends up getting a new postion outside this range,
        #force those tiles to be empty.
        if newPosition not in range(9):
            newPosition = 9

        #set new icons
        self.imageFile = '%s/scaleTree_pivotArrow_%i.png'%(iconFolder,newPosition)
        self.setPixmap(QtGui.QPixmap(self.imageFile))

#----------------------------------------------------------------------------------------------------------
#Floating Panel
#----------------------------------------------------------------------------------------------------------

scaleTreeWidgetInstance = None
def scaleTreeFloatingPanel():
    global scaleTreeWidgetInstance
    if scaleTreeWidgetInstance != None:
        try:
            scaleTreeWidgetInstance.close()
        except:
            pass

    scaleTreeWidgetInstance = scaleTreeWidget()
    scaleTreeWidgetInstance.show()

#----------------------------------------------------------------------------------------------------------
#Docked Panel
#----------------------------------------------------------------------------------------------------------

panels.registerWidgetAsPanel('scaleTree.scaleTreeWidget', 'scaleTree', 'scaleTree.widget')

#----------------------------------------------------------------------------------------------------------
