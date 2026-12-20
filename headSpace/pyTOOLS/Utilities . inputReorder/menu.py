mainMenu = menuMaker()

nuke.menu('Nuke').addCommand(mainMenu + 'Inputs Re-Order', "import inputReorder ; inputReorder.open_input_reorder()", icon='pb.png')
