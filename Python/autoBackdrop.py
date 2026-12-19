import nuke

# Auto Backdrop Node

def randomGray(min = .15, max = .15):

    return int('%02x%02x%02x%02x' % (30,30,30,255),16)

def autoBackdrop( padding=55, top = 99, fontSize = 55, text ='' ):

    bd = nuke.nodes.BackdropNode()
    nodes = nuke.selectedNodes()
    if not nodes:
            return
    bd.setSelected( False )
    minX = [ n.xpos()  for n in nodes]
    maxX = [ n.xpos() + n.screenWidth() for n in nodes]
    minY = [ n.ypos() for n in nodes]
    maxY = [ n.ypos() + n.screenHeight()  for n in nodes]
    minX.sort(), minY.sort(), maxX.sort(), maxY.sort()
    
    x, y = minX[0], minY[0]
    r, t = maxX[-1], maxY[-1]
    bd.setXYpos( x-padding, y-padding-top )
    bd['bdwidth'].setValue( r-x + 2*padding )
    bd['bdheight'].setValue( t-y +2*padding+top )
    bd['note_font_size'].setValue( fontSize )     
    bd['tile_color'].setValue( randomGray() )
    bd.showControlPanel()
        
    txt = nuke.getInput('Change Label', 'new label')
    if txt:
        bd['label'].setValue(txt)

#    col = nuke.getColor()
#    if col:
#        bd['tile_color'].setValue(col)
#        bd['gl_color'].setValue(col)

