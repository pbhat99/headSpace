import os
import nuke

def recursive_read():
    selected_path = nuke.getFilename("Please Select Root Folder")
    if not selected_path:
        return
    if os.path.isdir(selected_path):
        directory = selected_path
    else:
        nuke.message("Please select a directory")
        return
    file_paths = []
    results = os.walk(directory, followlinks=True)
    for dirpath, _, _ in results:
        filepaths = nuke.getFileNameList(dirpath)
        for filepath in filepaths:
            full_file_path = os.path.join(dirpath, filepath)
            if not os.path.isdir(full_file_path):
                file_paths.append(full_file_path)
            file_paths.sort() #edited
    for file_path_info in file_paths:
        results = file_path_info.split(" ")
        print results
        try:
            file_path, frame_range = results
            print "Frame Range:", frame_range
            start_frame, end_frame = frame_range.split("-")
        except ValueError:
            pass
        else:
            nuke.nodes.Read(file=file_path, first=start_frame, last=end_frame)
