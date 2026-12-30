_switch_label = 'File/re-Launch in Nuke' if nuke.env.get('nukex') else 'File/re-Launch in NukeX'

nuke.menu("Nuke").addCommand('File/re-Launch', 'import nukeSwitch ; nukeSwitch.reLaunchNuke()', index=-3, icon='pbicon.png')
nuke.menu("Nuke").addCommand(_switch_label, 'import nukeSwitch ; nukeSwitch.nukeXSwitch()', index=-4, icon='pbicon.png')