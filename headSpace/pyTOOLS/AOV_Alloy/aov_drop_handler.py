import nuke
import nukescripts
import os
import re

def aov_alloy_drop_handler(mimeType, text):
    """
    Handles folder drag-and-drop into the Nuke Node Graph for AOV_Alloy.
    Checks if the dropped path is a directory and matches the lighting/renders structure.
    """
    if mimeType != 'text/plain':
        return False
        
    path = text.strip()
    
    # Standardize OS paths (Windows file URI scrubbing)
    if path.startswith('file:///'):
        path = path.replace('file:///', '')
    elif path.startswith('file://'):
        path = path.replace('file://', '')
        
    path = path.replace('\\', '/')
    
    if os.path.isdir(path):
        # Verify it matches the studio's specific render structure
        # Must strictly match the prefix and a 4-word descriptor ending in a number
        pattern = r'(publish/lighting/renders|renders/preview|publish/lighting|renders/final)/[a-zA-Z0-9]+_[a-zA-Z0-9]+_[a-zA-Z0-9]+_\d+/[vV]\d+/?$'
        
        if re.search(pattern, path, re.IGNORECASE):
            
            # Ensure proper trailing slash for Gizmo
            if not path.endswith('/'):
                path += '/'
                
            # Create node and trigger build automatically
            gizmo = nuke.createNode('AOV_Alloy')
            gizmo['file'].setValue(path)
            gizmo.knob('aovBuild').execute()
            
            # Return True to let Nuke know the drop was handled successfully
            return True
            
    # Return False to pass the drop event to other standard Nuke handlers (e.g. Read node creation)
    return False

# Register the callback globally
nukescripts.addDropDataCallback(aov_alloy_drop_handler)
