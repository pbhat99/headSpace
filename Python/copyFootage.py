####v002 03/03/2016 ################
####### Sam Evenson - same@themill.com ##########

import os
import nuke
import shutil
import re
import random
def copyFootage():
    reads = nuke.selectedNodes('Read')
    if not 'jobs/ads/' in nuke.script_directory():
        nuke.message('Please save your script to a project')
    #return False
    
    proj_live_action = nuke.script_directory().split('/')
    del proj_live_action[-1]
    proj_live_action = ('/').join(proj_live_action) + '/precomps/'
    print proj_live_action



    p = nuke.Panel('Copy Footage To...')
    p.addFilenameSearch('target directory', proj_live_action)
    
    
    
    path_exists = False
    while not path_exists:
        ret = p.show()
        to_path = p.value('target directory')
        if not ret:
            #break
            return None
        if to_path == "secret code":
            nuke.message('Alabama Hot Pocket')
    
        elif not os.path.isdir(to_path):
            nuke.message('This path does not exist!')
      
        else:
            path_exists = True
        print to_path
    
    task = nuke.ProgressTask("Copying Footage")
    
    count = 0
    task_cancelled = False
    for r in reads:
        count +=1
        last = r['last'].value()
        first = r['first'].value()
        rrange = last - first
        print rrange
        if task_cancelled:
            del task
            break

        filename = r['file'].value()
        ext = filename.split('.').pop()
        fileStart = filename.split('%')[0]
        fileStart = fileStart.split('/')[-1]
        filepath = filename.split('/')
        del filepath[-1]
        filepath = '/'.join(filepath)+'/'
        print filepath
    
    
        new_read_filepath = to_path + filename.split('/')[-1]
        print new_read_filepath

        if task.isCancelled():
            nuke.message('Progress terminated')
            del task
            break
        
        task.setMessage("Copying footage %s of %s" %(str(count), str(len(reads))))
      
        for root, dirs, files in os.walk(filepath):
            file_len = len(files)
            if file_len < 1:
                file_len = 1
                
            progIncr = 100.0/file_len
            print "file loop"    
            frame_limit = 0
            for i, x in enumerate(files):
                
                file_to_copy = filepath + x
                if task.isCancelled():
                    nuke.message('Progress terminated')
                    task_cancelled = True
                    del task
                    return None
                    break
                if x.startswith(fileStart) and x.endswith(ext):
                    task.setProgress(int(i*progIncr))
                    frame_limit+=1
                    if frame_limit -2 == rrange:
                        break
                    
                    elif os.path.exists(to_path + x):
                        print to_path + x +" already exists!"
                    
                    else:
                        shutil.copy2(file_to_copy, to_path)
                        
            print "done copying"
    
        r['file'].setValue(new_read_filepath)
        r['tile_color'].setValue(0)

    if count == len(reads):
        del task
        if count == 0:
            nuke.message("No files to transfer!")
            return None
        else:
            
            compliments = ["You are very handsome/beautiful.", "You are stunning AND approachable.", "You deserve a raise.", "You have very competant hands.", "Your accent is intoxicating.", "I bet you'll be featured in a magazine someday." , "You have a great artistic eye.", "You deserve a better parking spot.", "Tim Davies considers you the best Nuke Op in the world.", "I hope you weren't expecting a fucking compliment.", "You're a great inspiration to artists everywhere.", "You have captivating eyes.", "When you talk, people listen."]
            rn = random.randrange(0, len(compliments)-1)


            nuke.message("File copy complete! %s" %compliments[rn])
            return None



