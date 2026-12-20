mainMenu = menuMaker()

nuke.menu('Nuke').addCommand(mainMenu + 'Clean Channels', "import cleanChannels ; cleanChannels.show_clean_channels()", icon='pb.png')
