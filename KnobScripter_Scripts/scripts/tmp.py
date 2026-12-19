#for i in nuke.pluginPath():
#     print (i + '\n')

nodes = nuke.selectedNodes()
crypto = []
for node in nodes:
   node['postage_stamp'].setValue(False)
   if node.Class() == 'Read':
    channels = node.channels()
    layers = list( set([channel.split('.')[0] for channel in channels]) )
    layers.sort()
    if 'rgba' in layers:
     layers.remove('rgba')
    for i in layers:
       if i.startswith('crypto'):
           print i
           crypto.append(i)

    layers = set(layers) - set(crypto)


    for layer in layers:
       shuffleNode = nuke.nodes.Shuffle(label=layer,inputs=[node])
       shuffleNode['in'].setValue( layer )
       shuffleNode['in2'].setValue('rgba')
       shuffleNode['alpha'].setValue( 'red2' )
       shuffleNode['postage_stamp'].setValue(True)
    else:
      pass

    if not crypto == []:
       cryptomatte = nuke.nodes.Cryptomatte(inputs=[node])