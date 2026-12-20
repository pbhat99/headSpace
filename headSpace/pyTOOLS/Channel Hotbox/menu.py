#Channel Hotbox
mainMenu = menuMaker()

nuke.menu("Nuke").addCommand(mainMenu + 'Channel HotBox', 'import channel_hotbox ; channel_hotbox.start()', 'alt+q', icon='pbicon.png')