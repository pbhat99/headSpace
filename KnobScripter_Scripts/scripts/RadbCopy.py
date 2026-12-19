######v003 3/07/2016 #########
####Updated radb holding directories, minor re fixes#######
#### Sam Evenson - same@themill.com ############

import re
import os
import shutil
import time
import nuke
import threading

def radbTransfer():
	if not '/jobs/ads/' in nuke.script_directory():
		nuke.message('Make sure your script is saved to a job!')
		return None
	radbDirs = ['/jobs/radb/', '/mill_in/radb/', '/holding/RADB/']
	newDir = nuke.script_directory().split('/')
	newDir.pop()
	newDir = '/'.join(newDir)
	newDir = newDir + '/live_action/shared/radb/'
	print newDir

	if not os.path.isdir( newDir ):
		print "created dir"
		os.makedirs( newDir )  


	radbNodes = []
	selectedNodes = nuke.selectedNodes("Read")
	if len(selectedNodes) > 0:
		for r in selectedNodes:
			for l in radbDirs:
				if l in r['file'].value():
					radbNodes.append(r)
		print radbNodes

	else:
		nuke.message("Please select read nodes!")
		return None


	task = nuke.ProgressTask("Transferring Footage")
	task.setMessage("Copying files")

	count = 0
	task_cancelled = False
	for f in radbNodes:
		count += 1

    #set task bar stuff
		if task_cancelled:
			del task
			break

		if task.isCancelled():
			nuke.message('Progress terminated')
			del task
			break

		task.setMessage("Copying footage %s of %s" %(str(count), str(len(radbNodes))))


		filename = f['file'].value()
		ext = filename.split('.').pop()
		fileStart = filename.split('%')[0]
		fileStart = fileStart.split('/')[-1]
		filepath = filename.split('/')
		del filepath[-1]
		filepath = '/'.join(filepath)+'/'
        
		element_dir = newDir + fileStart.split('.')[0] + '/'
		new_read_filepath = element_dir + filename.split('/')[-1]


		if not os.path.isdir(element_dir):
			os.makedirs(element_dir)

		for root, dirs, files in os.walk(filepath):
			progIncr = 100.0/len(files)
    
			for i, x in enumerate(files):
				task.setProgress(int(i*progIncr))
				file_to_copy = filepath + x
				if task.isCancelled():
					nuke.message('Progress terminated')
					task_cancelled = True
					del task
					return None
					break
				if x.startswith(fileStart) and x.endswith(ext) and os.path.exists(newDir):
					if os.path.exists(newDir+x):
						print newDir + x +" already exists!"
					else:
						shutil.copy2(file_to_copy, element_dir)

		f.knob('file').setValue(new_read_filepath)
		f['tile_color'].setValue(0)
#		nuke.executeInMainThread(mainThreadReadOps(new_read_filepath, f))		
           


	if count == len(radbNodes):
		del task
		if count == 0:
			nuke.message("No radb nodes to transfer!")
		else:
			nuke.message("Transfer complete!")

#def mainThreadReadOps(filepath, node):
#	node.knob('file').setValue(filepath)
#	node['tile_color'].setValue(0)
#	return True

#def threadedRadbTransfer():
#	threading.Thread( target= radbTransfer).start()	

    
