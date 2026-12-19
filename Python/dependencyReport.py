# -*- coding: utf-8 -*-
import nuke

allnodes=[]

# Dependency Report
def showFileValue():
                readNodeList = []
                for node in allNodes:
                                if node.Class() == "Read":
                                                readNodeList.append(node.name() + " -> " + node.knob("file").value() )
                return '\n'.join(readNodeList)
 

def do():
        global allNodes
	allNodes = nuke.allNodes()
        nuke.display('dependencyReport.showFileValue()', allNodes[0], 'Dependency Report')
