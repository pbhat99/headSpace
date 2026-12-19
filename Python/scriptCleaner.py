import nuke

def do():
	p = nuke.Panel('Script Cleaner')
	p.addBooleanCheckBox('remove unused nodes', True)
	p.addBooleanCheckBox('remove disabled nodes', True)
	p.addBooleanCheckBox('remove unused read nodes', False)
	ret = p.show()

	unused = p.value('remove unused nodes')
	disabled= p.value('remove disabled nodes')
	delRead = p.value('remove unused read nodes')
	allNodes = nuke.allNodes()

	def scriptCleaner():	
		for node in reversed(allNodes):
			if node.Class()=="BackdropNode" or node.Class()=="Viewer":
				pass
			elif node.Class()=='Read' and delRead and node.dependent() == []:
				nuke.delete(node)
			
			elif node.dependent() == [] and node.input(0) == None and unused:
				nuke.delete(node)
			
			try:
				if node['disable'].value() and disabled:
					nuke.delete(node)
			except:
				pass
	scriptCleaner()
