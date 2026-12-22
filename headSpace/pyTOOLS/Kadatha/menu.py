import nuke
import nukescripts

mainMenu = menuMaker()

nukescripts.panels.registerWidgetAsPanel(
    "__import__('kadatha').start_kadatha",
    "Kadatha",
    "com.Headshift.Kadatha",
    False,
)

nuke.menu("Nuke").addCommand(mainMenu + "Kadatha", "import kadatha; kadatha.open_kadatha_panel()")
