##############################################################################
#                            NODES TO PYTHON 1.0                             #
#                            by David Emeny 2020                             #
#                                                                            #
# Converts the selected nodes to python commands as text for you to copy.    #
#                                                                            #
# Let's say you want to make some code to create several nodes and link them #
# up in certain positions relative to each other. Instead of writing all     #
# that python by hand with x and y offsets and working out how to set        #
# various knob parameters, just let this tool do the work for you.           #
#                                                                            #
# If you need nodes dynamically generated, just put in one example node,     #
# run this tool, then replace that section with your dynamic code.           #
#                                                                            #
# For Groups it puts a placeholder node for you to replace with your own     #
# code because you might have put a custom tool there.                       #
#                                                                            #
# Note: this isn't meant to be a foolproof tool for all occasions, but it    #
# should be enough to do most of the donkey-work, then you can refine the    #
# results. There's a few things it misses, but I will try to iron out those  #
# quirks in later versions.                                                  #
##############################################################################


# Add to menu.py like this:
# import nodes_to_python
# nuke.menu('Nuke').addCommand("Python/Nodes to python...", "nuke.display('nodes_to_python.create_python()', nuke.root(), 'Selected nodes as Python',1000)")

import nuke
try:
    # < Nuke 11
    import PySide.QtCore as QtCore
except:
    # >= Nuke 11
    import PySide2.QtCore as QtCore


def create_python():
    sel_nodes = nuke.selectedNodes()
    if not sel_nodes or len(sel_nodes)<1:
        return "Please select some nodes and try again."
        
    min_x = min([n.xpos() for n in sel_nodes])
    min_y = min([n.ypos() for n in sel_nodes])
    node_dicts = []
    nuke.selectAll()
    nuke.invertSelection()
    copies = []
    g = nuke.nodes.Group()
    group_name = g.name()
    for node in sel_nodes:
        n = {}
        n['class'] = node.Class()
        n['x'] = node.xpos()-min_x
        n['y'] = node.ypos()-min_y
        n['orig_name'] = node.name()
        other_nodes = [x for x in node_dicts if x['class'] == n['class']]
        n['ref_name'] = "node_%s_%d" %(n['class'], len(other_nodes)+1)

        if n['class'] == "Group":
            #put a blank empty group instead
            n['settings'] = {}
            n['settings']['label'] = "PLACEHOLDER GROUP FOR %s" %n['orig_name']
            node_dicts.append(n)
            continue

        g.begin()
        blank_node = nuke.createNode(n['class'])
        blank_node['selected'].setValue(False)
        blank_name = blank_node.fullName()
        copies.append(blank_name)
        g.end()
        settings = {}
        for k in node.knobs():
            orig_node = nuke.toNode(n['orig_name'])
            node_copy = nuke.toNode(blank_name)
            knob = orig_node[k]
            has_anim = (knob.hasExpression() or len(knob.getKeyList())>0)
            if has_anim or k=="curves":
                v = knob.toScript().replace("\n","_nl_")
            else:
                v = orig_node[k].value()

            if k in ["first","last"]:
                #make sure these always get noted
                settings[k] = v
                continue

            if k in ["name","xpos","ypos"]:
                #don't need these
                continue

            if k not in node_copy.knobs():
                #default node doesn't have this knob for some reason
                continue

            if v == node_copy[k].value():   
                #default knob has the same value, so no point in making note of it
                continue

            if k == "colorspace":
                #remove 'default' from colourspaces
                settings[k] = v.replace("default (","").replace(")","")
            else:
                if type(v).__name__ == "Format":
                    #this is a Nuke Format type, so get its display name instead
                    settings[k] = v.name()
                else:
                    #try applying that value to the copied node
                    #if it won't, then skip it
                    #(except for 'curves' on rotoshapes)
                    if k != "curves":
                        try:
                            node_copy[k].setValue(v)
                        except:
                            continue
                        
                    #all other settings
                    settings[k] = v

        #force override postage stamps
        if n['class'] == "PostageStamp":
            settings['postage_stamp'] = True

        n['settings'] = settings
        node_dicts.append(n)

    for n in node_dicts:
        inputs = []
        node = nuke.toNode(n['orig_name'])
        for d in node.dependencies():
            for nd in node_dicts:
                if d.name() == nd['orig_name']:
                    inputs.append(nd['ref_name'])
                    break
        n['inputs'] = inputs

    #reorder
    ordered_node_dicts = []
    #get top tree nodes first
    for d in node_dicts:
        if not d['inputs'] or len(d['inputs'])<1:
            ordered_node_dicts.append(d)

    timeout = 100000
    while len(ordered_node_dicts)<len(node_dicts) or timeout<0:
        timeout -= 1
        for d in node_dicts:
            if d not in ordered_node_dicts:
                already_used = [x['ref_name'] for x in ordered_node_dicts]
                if all([xx in already_used for xx in d['inputs']]):                
                    ordered_node_dicts.append(d)


    code_string = ""
    code_string += "#------------------------- SET UP NODES --------------------------\n\n"
    code_string += "#clear selection\n"    
    code_string += "nukescripts.clear_selection_recursive()\n"
    code_string += "\n#get last place clicked (or you can set this to another node's position)\n"
    code_string += "temp_dot = nuke.createNode('Dot')\n"
    code_string += "x = temp_dot.xpos()\n"
    code_string += "y = temp_dot.ypos()\n"
    code_string += "nuke.delete(temp_dot)\n"
    code_string += "\n#store nodes in a list\n"
    code_string += "nodes_created = []\n"
    for n in ordered_node_dicts:
        code_string += "\n#%s\n"%n['ref_name']
        if n['class'] in ["Roto","Group"]:
            code_string += "nukescripts.clear_selection_recursive()\n"
            code_string += "%s = nuke.createNode('%s', inpanel=False)\n" %(n['ref_name'],n['class'])
            code_string += "%s['xpos'].setValue(x+%d)\n"%(n['ref_name'],n['x'])
            code_string += "%s['ypos'].setValue(y+%d)\n"%(n['ref_name'],n['y'])
            i = 0
            for inp in n['inputs']:
                code_string += "%s.setInput(%d,%s)\n"%(n['ref_name'],i,inp)
                i += 1
            if n['class'] == "Group":
                code_string += "%s.begin()\n" %n['ref_name']
                code_string += "nuke.createNode('Input', inpanel=False)\n"
                code_string += "nuke.createNode('Output', inpanel=False)\n"
                code_string += "%s.end()\n" %n['ref_name']
        else:
            code_string += "%s = nuke.nodes.%s(xpos=%d+x,ypos=%d+y,inputs=[%s])\n" %(n['ref_name'],n['class'],n['x'],n['y'],",".join(n['inputs']))
            
        for k in n['settings'].keys():
            v = n['settings'][k]
            if isinstance(v, basestring):
                if v != "":
                    if k == "file":
                        if 'first' in n['settings'] and 'last' in n['settings']:
                            v = "%s %d-%d" %(n['settings'][k],n['settings']['first'],n['settings']['last'])
                        else:
                            v = "%s" %(n['settings'][k])
                        code_string += "%s['%s'].fromUserText('%s')\n" %(n['ref_name'],k,v)
                    else:
                        if '_nl_' in v:
                            code_string += "v = '%s'.replace('_nl_','\\n')\n"%v
                            code_string += "%s['%s'].fromScript(v)\n" %(n['ref_name'],k)
                        else:
                            if k in ["label","format"]:
                                code_string += "%s['%s'].setValue('%s')\n" %(n['ref_name'],k,v)
                            else:
                                code_string += "%s['%s'].fromScript('%s')\n" %(n['ref_name'],k,v)
            else:
                if v and k not in ["first","last"]:
                    code_string += "%s['%s'].setValue(%s)\n" %(n['ref_name'],k,v)
        code_string += "nodes_created.append(%s)\n"%n['ref_name']

    code_string += "\n#Select all newly-created nodes\n"
    code_string += "for node in nodes_created:\n"
    code_string += "    node['selected'].setValue(True)\n"
    code_string += "\n#----------------------- END SET UP NODES ------------------------\n\n"

    #delete the group after a small delay to allow read nodes to finish updating
    g = nuke.toNode(group_name)
    QtCore.QTimer.singleShot(5, lambda: nuke.delete(g))    

    return code_string




