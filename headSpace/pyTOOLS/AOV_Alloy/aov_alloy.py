import nuke
import os
import re
import struct

# --- Configuration ---
PRIMARY_LAYER_NAME = "primary"
EXCLUDED_LAYERS = ["deep", "index"]

NODE_DEFAULTS = {
    'Read': {
        'raw': True,
        'auto_alpha': False
    },
    'Remove': {
        'channels': 'rgba'
    },
    'Copy': {
        'channels': 'all',
        'from0': 'none',
        'to0': 'none',
        'from1': 'none',
        'to1': 'none',
        'from2': 'none',
        'to2': 'none',
        'from3': 'none',
        'to3': 'none',
        'metainput': 'All',
        'bbox': 'B'
    }
}


# --- Utility Functions ---

def apply_node_defaults(node):
    """Applies dictionary-defined default settings to a node based on its class."""
    defaults = NODE_DEFAULTS.get(node.Class(), {})
    for knob_name, val in defaults.items():
        if node.knob(knob_name):
            try:
                node[knob_name].setValue(val)
            except:
                pass

def get_exr_header_channels_metadata(filepath):
    """
    Directly parses the OpenEXR header on disk to extract the exact 'exr/channels'
    metadata string as formatted by Nuke (e.g. 'B:{2 0 1 1},G:{2 0 1 1},R:{2 0 1 1}').
    This guarantees accurate channel discovery even before Nuke evaluates pixels or headers.
    """
    try:
        with open(filepath, 'rb') as f:
            magic = f.read(4)
            if magic != b'\x76\x2f\x31\x01':
                return None
            version = f.read(4)
            while True:
                attr_name = b''
                while True:
                    b = f.read(1)
                    if not b or b == b'\x00':
                        break
                    attr_name += b
                if not attr_name:
                    break
                attr_type = b''
                while True:
                    b = f.read(1)
                    if not b or b == b'\x00':
                        break
                    attr_type += b
                size_data = f.read(4)
                if len(size_data) < 4:
                    break
                size = struct.unpack('<I', size_data)[0]
                if attr_name == b'channels' and attr_type == b'chlist':
                    data = f.read(size)
                    ch_entries = []
                    idx = 0
                    while idx < len(data):
                        end_idx = data.find(b'\x00', idx)
                        if end_idx == -1 or end_idx == idx:
                            break
                        ch_name = data[idx:end_idx].decode('ascii', errors='ignore')
                        idx = end_idx + 1
                        if idx + 16 > len(data):
                            break
                        ptype, plin, res1, res2, res3, xsamp, ysamp = struct.unpack('<IB3BII', data[idx:idx+16])
                        idx += 16
                        ch_entries.append('{}:{{{} {} {} {}}}'.format(ch_name, ptype, plin, xsamp, ysamp))
                    return ','.join(ch_entries)
                else:
                    f.seek(size, 1)
    except Exception:
        return None

def get_text_width(text):
    """Calculates custom visual width of text for UI alignment padding."""
    thin = 'iltjI1.,:\';!|()[]{} '
    wide = 'mwMW@%'
    width = 0
    for char in text:
        if char in thin:
            width += 1
        elif char in wide:
            width += 3
        elif char.isupper():
            width += 2
        else:
            width += 2
    return width

def analyze_frames(frames, p_min, p_max):
    """Analyzes AOV frames against the primary frame range."""
    if not frames:
        return "empty"
    if len(frames) == 3:
        f, m, l = frames[0], frames[1], frames[2]
        if f == p_min and l == p_max:
            expected_mid = (f + l) // 2
            if abs(m - expected_mid) <= 1:
                return "fml"
    
    expected_count = p_max - p_min + 1
    if len(frames) < expected_count:
        return "missing"
        
    return "complete"

def get_seq_and_frames(folder_path):
    """Fetches formatted sequence path and list of frames from a directory."""
    seqs = nuke.getFileNameList(folder_path)
    if not seqs:
        return None, []
    
    seq_str = seqs[0]
    parts = seq_str.split(' ')
    seq_name = parts[0]
    
    frames = []
    if len(parts) > 1:
        # Parse Nuke's compact frame ranges (e.g. "1001-1050 1052-1100")
        for chunk in parts[1:]:
            if '-' in chunk:
                try:
                    start, end = chunk.split('-')
                    frames.extend(range(int(start), int(end) + 1))
                except:
                    pass
            else:
                try:
                    frames.append(int(chunk))
                except:
                    pass
    else:
        # Fallback for a single un-numbered frame or single file without range string
        match = re.search(r'[\._](\d+)\.[a-zA-Z0-9]+$', seq_name)
        if match:
            frames.append(int(match.group(1)))
            
    frames.sort()
    
    # Enforce proper Nuke padding string (e.g., %04d) to override Nuke's occasional single '#'
    if frames:
        pad_len = len(str(frames[0]))
        seq_name = re.sub(r'(%0?\d*d|#+)', '%0{}d'.format(pad_len), seq_name)
        
    seq_path = os.path.join(folder_path, seq_name).replace('\\', '/')
    return seq_path, frames

def get_aov_label(layer, layer_widths, padding_target, status):
    """Generates the properly padded and color-coded HTML label for an AOV."""
    pad_units = padding_target - layer_widths[layer]
    spaced_layer = layer + (" " * pad_units)
    
    if status == "missing":
        return '<font color="red">{} (Missing)</font>'.format(spaced_layer)
    elif status == "fml":
        return '<font color="orange">{} (FML)</font>'.format(spaced_layer)
    else:
        return '{}'.format(spaced_layer)

def update_tile_color(node, status):
    """Updates the Gizmo's node tile color based on the primary AOV status."""
    if status == "missing":
        node['tile_color'].setValue(int('0xff0000ff', 16)) # Red
    elif status == "fml":
        node['tile_color'].setValue(int('0xffa500ff', 16)) # Orange
    else:
        node['tile_color'].setValue(int('0x55bbffff', 16)) # Light Blue for full range


def update_gizmo_label(node, root_dir, status):
    """Updates the Gizmo's visual Node Graph label text."""
    parts = root_dir.strip('/\\').replace('\\', '/').split('/')
    if len(parts) >= 2:
        base_label = "{}\n{}".format(parts[-2], parts[-1])
        node['label'].setValue(base_label)


def toggle_all(state):
    """Toggles all dynamically generated AOV checkboxes on or off."""
    node = nuke.thisNode()
    for k_name in list(node.knobs().keys()):
        if k_name.startswith('aov_chk_') and k_name != 'aov_chk_' + PRIMARY_LAYER_NAME:
            node[k_name].setValue(state)


def toggle_denoise_all(state):
    """Toggles all dynamically generated Denoise checkboxes on or off."""
    node = nuke.thisNode()
    for k_name in list(node.knobs().keys()):
        if k_name.startswith('aov_denoise_chk_'):
            knob = node.knob(k_name)
            if knob and knob.enabled():
                knob.setValue(state)


# --- Core Gizmo Functions ---

def update_settings(node=None):
    """
    Called by the 'Update' button on the Gizmo to manually push 
    all knob settings down to all internal Read nodes.
    """
    if not node:
        node = nuke.thisNode()
    
    # Grab all settings from Gizmo
    frame_val = node['frame'].value()
    first_val = node['first'].value()
    last_val = node['last'].value()
    before_val = node['before'].value()
    after_val = node['after'].value()
    fmode_val = node['frame_mode'].value()
    raw_val = node['raw'].value()
    err_val = node['on_error'].value()
    cs_val = node['colorspace'].value()
    
    # Toggle Colorspace knob UI based on raw data checkbox
    node.knob('colorspace').setEnabled(not raw_val)
    
    task = nuke.ProgressTask("Pushing Settings")
    node.begin()
    reads = [n for n in nuke.allNodes() if n.Class() == 'Read']
    total_reads = len(reads)
    
    for i, n in enumerate(reads):
        if task.isCancelled():
            break
        task.setProgress(int(100 * (i / float(max(1, total_reads)))))
        task.setMessage("Updating {}".format(n.name()))
        
        n['frame'].setValue(frame_val)
        n['first'].setValue(int(first_val))
        n['last'].setValue(int(last_val))
        n['before'].setValue(before_val)
        n['after'].setValue(after_val)
        n['frame_mode'].setValue(fmode_val)
        n['raw'].setValue(raw_val)
        n['on_error'].setValue(err_val)
        n['colorspace'].setValue(cs_val)
        
    node.end()
    del task


def version_change(direction):
    """
    Called by the 'UP' and 'Down' version buttons.
    Directly modifies the 'file' knob strings using regex to avoid UI selection lag,
    updating both the Gizmo and all internal Read nodes simultaneously.
    """
    node = nuke.thisNode()
    path_knob = node.knob('file')
    if not path_knob or not path_knob.value():
        return
        
    old_path = path_knob.value()
    
    # Regex to find the LAST version string (e.g., v001, V2, etc.)
    matches = list(re.finditer(r'([vV])(\d+)', old_path))
    if not matches:
        return
        
    last_match = matches[-1]
    prefix = last_match.group(1)
    old_version_str = last_match.group(2)
    old_version_int = int(old_version_str)
    
    if direction == "up":
        new_version_int = old_version_int + 1
    else:
        new_version_int = max(1, old_version_int - 1)
        
    new_version_str = str(new_version_int).zfill(len(old_version_str))
    new_version_full = prefix + new_version_str
    old_version_full = last_match.group(0)
    
    # Replace in Gizmo
    new_path = old_path[:last_match.start()] + new_version_full + old_path[last_match.end():]
    path_knob.setValue(new_path)
    
    # Check if a structural rebuild is required due to new folders (e.g. new _denoise)
    path_val = new_path
    if os.path.isfile(path_val) or "%" in path_val or "#" in path_val:
        root_dir = os.path.dirname(os.path.dirname(path_val))
    else:
        root_dir = path_val
        
    rebuild = False
    if os.path.isdir(root_dir):
        subdirs = [d for d in os.listdir(root_dir) if os.path.isdir(os.path.join(root_dir, d)) and not d.startswith('.')]
        node.begin()
        if (PRIMARY_LAYER_NAME + '_denoise') in subdirs:
            if not nuke.toNode('Read_{}_denoise'.format(PRIMARY_LAYER_NAME)):
                rebuild = True
        for lyr in subdirs:
            if lyr == PRIMARY_LAYER_NAME or lyr in EXCLUDED_LAYERS:
                continue
            if lyr.endswith('_denoise'):
                if not nuke.toNode('Read_{}_denoise'.format(lyr[:-8])):
                    rebuild = True
                    break
            else:
                if not nuke.toNode('Read_{}'.format(lyr)):
                    rebuild = True
                    break
        node.end()
        
    if rebuild:
        build_aovs(node)
        return
    
    # Replace in all internal Read nodes
    task = nuke.ProgressTask("Versioning {}".format(direction.capitalize()))
    node.begin()
    reads = nuke.allNodes('Read')
    total_reads = len(reads)
    
    for i, n in enumerate(reads):
        if task.isCancelled():
            break
        task.setProgress(int(100 * (i / float(max(1, total_reads)))))
        task.setMessage("Versioning {}".format(n.name()))
        
        file_knob = n.knob('file')
        if file_knob:
            inner_old_path = file_knob.value()
            if old_version_full in inner_old_path:
                inner_new_path = inner_old_path.replace(old_version_full, new_version_full)
                file_knob.setValue(inner_new_path)
    node.end()
    del task
    
    # Refresh everything
    reload_reads(node)


def reload_reads(node=None):
    """
    Called by the 'Reload' button on the Gizmo to reset Gizmo settings
    back to the primary Read's defaults, execute 'reload', and push settings.
    """
    if not node:
        node = nuke.thisNode()
    
    # Check path to update frame bounds and info labels before reloading
    path_knob = node.knob('file')
    if path_knob and path_knob.value():
        path_val = path_knob.value()
        if os.path.isfile(path_val) or "%" in path_val or "#" in path_val:
            root_dir = os.path.dirname(os.path.dirname(path_val))
        else:
            root_dir = path_val
            
        # Check if structural rebuild is needed for new folders
        rebuild = False
        if os.path.isdir(root_dir):
            subdirs = [d for d in os.listdir(root_dir) if os.path.isdir(os.path.join(root_dir, d)) and not d.startswith('.')]
            node.begin()
            if (PRIMARY_LAYER_NAME + '_denoise') in subdirs:
                if not nuke.toNode('Read_{}_denoise'.format(PRIMARY_LAYER_NAME)):
                    rebuild = True
            for lyr in subdirs:
                if lyr == PRIMARY_LAYER_NAME or lyr in EXCLUDED_LAYERS:
                    continue
                if lyr.endswith('_denoise'):
                    if not nuke.toNode('Read_{}_denoise'.format(lyr[:-8])):
                        rebuild = True
                        break
                else:
                    if not nuke.toNode('Read_{}'.format(lyr)):
                        rebuild = True
                        break
            node.end()
            
        if rebuild:
            build_aovs(node)
            return
            
        sequence_healthy = False
        
        if os.path.isdir(root_dir):
            primary_dir = os.path.join(root_dir, PRIMARY_LAYER_NAME).replace('\\', '/')
            _, primary_frames = get_seq_and_frames(primary_dir)
            
            if primary_frames:
                sequence_healthy = True
                min_frame = primary_frames[0]
                max_frame = primary_frames[-1]
                node['first'].setValue(min_frame)
                node['last'].setValue(max_frame)
                
                primary_status = analyze_frames(primary_frames, min_frame, max_frame)
                update_tile_color(node, primary_status)
                update_gizmo_label(node, root_dir, primary_status)
                
                # Update Info Tab Header & Labels for existing checkboxes
                subdirs = [d for d in os.listdir(root_dir) if os.path.isdir(os.path.join(root_dir, d)) and not d.startswith('.')]
                
                valid_layers = []
                has_denoise = {}
                for lyr in subdirs:
                    if lyr == PRIMARY_LAYER_NAME or lyr in EXCLUDED_LAYERS:
                        continue
                    if lyr.endswith('_denoise'):
                        has_denoise[lyr[:-8]] = True
                    else:
                        valid_layers.append(lyr)
                        if lyr not in has_denoise:
                            has_denoise[lyr] = False
                valid_layers.sort()
                
                if node.knob('read_info'):
                    info_str = "<b>Total AOVs:</b> {}<br><b>Master Range:</b> {}-{}".format(len(valid_layers), min_frame, max_frame)
                    node['read_info'].setValue(info_str)
                    
                all_display_layers = [PRIMARY_LAYER_NAME] + valid_layers
                layer_widths = {lyr: get_text_width(lyr) for lyr in all_display_layers}
                max_width = max(layer_widths.values()) if layer_widths else 0
                padding_target = max_width + 8
                
                # Update Primary UI row if present
                has_dn_primary = (PRIMARY_LAYER_NAME + '_denoise') in subdirs
                dn_chk_primary = node.knob('aov_denoise_chk_' + PRIMARY_LAYER_NAME)
                if dn_chk_primary:
                    dn_chk_primary.setEnabled(has_dn_primary)
                txt_primary = node.knob('aov_txt_' + PRIMARY_LAYER_NAME)
                if txt_primary:
                    txt_primary.setValue(get_aov_label(PRIMARY_LAYER_NAME, layer_widths, padding_target, primary_status))
                
                task = nuke.ProgressTask("Reloading AOV Reads")
                total_layers = len(valid_layers)
                
                for i, layer in enumerate(valid_layers):
                    if task.isCancelled():
                        break
                    task.setProgress(int(100 * (i / float(max(1, total_layers)))))
                    task.setMessage("Analyzing frames: {}".format(layer))
                    
                    layer_dir = os.path.join(root_dir, layer).replace('\\', '/')
                    layer_seq_path, layer_frames = get_seq_and_frames(layer_dir)
                    status = analyze_frames(layer_frames, min_frame, max_frame) if layer_seq_path else "missing"
                    
                    label_text = get_aov_label(layer, layer_widths, padding_target, status)
                    
                    chk_name = 'aov_chk_' + layer
                    chk = node.knob(chk_name)
                        
                    dn_chk_name = 'aov_denoise_chk_' + layer
                    dn_chk = node.knob(dn_chk_name)
                    if dn_chk:
                        dn_chk.setEnabled(has_denoise.get(layer, False))
                        
                    txt_name = 'aov_txt_' + layer
                    txt = node.knob(txt_name)
                    if txt:
                        txt.setValue(label_text)
                del task
                        
        if not sequence_healthy:
            # Fallback if root_dir is missing or primary_frames is entirely empty (e.g., versioned up to pending render)
            update_tile_color(node, "missing")
            update_gizmo_label(node, root_dir, "missing")
            if node.knob('read_info'):
                node['read_info'].setValue("<b>Total AOVs:</b> 0<br><b>Master Range:</b> <font color='red'>Missing / Pending</font>")
                
            # Iterate through all currently active AOV checkboxes and turn them red without breaking UI padding
            existing_layers = [k.replace('aov_chk_', '') for k in node.knobs().keys() if k.startswith('aov_chk_') and k != 'aov_chk___pref']
            if existing_layers:
                layer_widths = {lyr: get_text_width(lyr) for lyr in existing_layers}
                max_width = max(layer_widths.values())
                padding_target = max_width + 8
                for layer in existing_layers:
                    label_text = get_aov_label(layer, layer_widths, padding_target, "missing")
                    txt = node.knob('aov_txt_' + layer)
                    if txt:
                        txt.setValue(label_text)
    
    # Enter Gizmo Context to perform node updates
    node.begin()
    
    primary_read = nuke.toNode('Read_primary')
    if primary_read:
        # Sync Gizmo's colorspace dropdown dynamically from primary_read
        cs_vals = primary_read['colorspace'].values()
        if cs_vals:
            node['colorspace'].setValues(cs_vals)
            node['colorspace'].setValue(primary_read['colorspace'].value())
            
        node['raw'].setValue(primary_read['raw'].value())
        node['before'].setValue(primary_read['before'].value())
        node['after'].setValue(primary_read['after'].value())
        node['on_error'].setValue(primary_read['on_error'].value())
        
    for n in nuke.allNodes():
        if n.Class() == 'Read':
            try:
                n.knob('reload').execute()
            except:
                pass
                
    node.end()
    
    # Push the synced settings down to all read nodes
    update_settings(node)
    
    # If a linked DeepRead exists for this node, sync/update it as well
    for ext_node in nuke.allNodes('DeepRead'):
        f_knob = ext_node.knob('file')
        if ext_node.name().startswith("DeepRead_" + node.name()) or (f_knob and node.name() in str(f_knob.value())):
            export_deep_read(node=node, silent=True, force_new=False)
            break


def export_deep_read(node=None, silent=False, force_new=True):
    """
    Exports or updates a linked DeepRead node 150px to the right of the Alloy gizmo.
    Links the file path via TCL expression to the Alloy path knob for version sync.
    """
    if not node:
        node = nuke.thisNode()
        
    path_knob = node.knob('file')
    if not path_knob or not path_knob.value():
        if not silent:
            nuke.message("Please set a file path on the Gizmo first.")
        return
        
    path_val = path_knob.value()
    if os.path.isfile(path_val) or "%" in path_val or "#" in path_val:
        parent_dir = os.path.dirname(path_val)
        root_dir = os.path.dirname(parent_dir)
    else:
        root_dir = path_val

    if not os.path.isdir(root_dir):
        if not silent:
            nuke.message("Invalid root directory: {}".format(root_dir))
        return
        
    # Look for a deep folder
    deep_dir = None
    for d in os.listdir(root_dir):
        full_path = os.path.join(root_dir, d).replace('\\', '/')
        if os.path.isdir(full_path) and (d.lower() == 'deep' or d.lower().startswith('deep')):
            deep_dir = full_path
            break
            
    if not deep_dir:
        if not silent:
            nuke.message("No deep render folder found in: {}".format(root_dir))
        return
        
    seq_path, deep_frames = get_seq_and_frames(deep_dir)
    if not seq_path:
        if not silent:
            nuke.message("No valid deep file sequence found in: {}".format(deep_dir))
        return
        
    root_norm = root_dir.replace('\\', '/').rstrip('/')
    seq_norm = seq_path.replace('\\', '/')
    
    if seq_norm.startswith(root_norm):
        rel_path = seq_norm[len(root_norm):].lstrip('/')
        if path_val.endswith('/') or path_val.endswith('\\'):
            linked_path = "[value {}.file]{}".format(node.name(), rel_path)
        else:
            linked_path = "[value {}.file]/{}".format(node.name(), rel_path)
    else:
        linked_path = seq_path

    # Find existing linked DeepRead nodes
    existing_deeps = []
    expected_prefix = "DeepRead_" + node.name()
    for ext_node in nuke.allNodes('DeepRead'):
        f_knob = ext_node.knob('file')
        if ext_node.name().startswith(expected_prefix) or (f_knob and node.name() in str(f_knob.value())):
            existing_deeps.append(ext_node)
            
    target_nodes = []
    if force_new or not existing_deeps:
        # Deselect existing nodes in DAG before creation
        for n in nuke.selectedNodes():
            n.setSelected(False)
        new_deep = nuke.createNode('DeepRead', inpanel=False)
        try:
            new_deep.setName(expected_prefix)
        except:
            pass
        y_offset = len(existing_deeps) * 60
        new_deep.setXYpos(node.xpos() + 150, node.ypos() + y_offset)
        target_nodes.append(new_deep)
    else:
        target_nodes = existing_deeps
        
    for d_node in target_nodes:
        d_node['file'].setValue(linked_path)
        d_node['file'].setEnabled(False)
        if deep_frames:
            if d_node.knob('first'):
                d_node['first'].setValue(deep_frames[0])
            if d_node.knob('last'):
                d_node['last'].setValue(deep_frames[-1])
            
    # Reselect gizmo
    node.setSelected(True)


def build_aovs(node=None):
    """
    Helper function to rebuild AOVs from the CG render.
    Called from the AOV_Alloy gizmo.
    """
    if not node:
        node = nuke.thisNode()
    
    # Get path from the knob
    path_knob = node.knob('file')
    if not path_knob or not path_knob.value():
        nuke.message("Please set a file path on the Gizmo first.")
        return
        
    path_val = path_knob.value()
        
    # Resolve root directory
    if os.path.isfile(path_val) or "%" in path_val or "#" in path_val:
        parent_dir = os.path.dirname(path_val)
        root_dir = os.path.dirname(parent_dir)
    else:
        root_dir = path_val

    if not os.path.isdir(root_dir):
        nuke.message("Invalid root directory: {}".format(root_dir))
        return
    
    # Get all subdirectories
    subdirs = []
    for d in os.listdir(root_dir):
        full_path = os.path.join(root_dir, d).replace('\\', '/')
        if os.path.isdir(full_path) and not d.startswith('.'):
            subdirs.append(d)
            
    if PRIMARY_LAYER_NAME not in subdirs:
        nuke.message("Could not find primary folder '{}' in {}".format(PRIMARY_LAYER_NAME, root_dir))
        return

    valid_layers = []
    has_denoise = {}
    for lyr in subdirs:
        if lyr.endswith('_denoise'):
            has_denoise[lyr[:-8]] = True
        elif lyr != PRIMARY_LAYER_NAME and lyr not in EXCLUDED_LAYERS:
            valid_layers.append(lyr)
    for lyr in valid_layers:
        if lyr not in has_denoise:
            has_denoise[lyr] = False
    valid_layers.sort()
    
    has_dn_primary = (PRIMARY_LAYER_NAME + '_denoise') in subdirs
    has_denoise[PRIMARY_LAYER_NAME] = has_dn_primary

    # Wipe all nodes EXCEPT Output
    node.begin()
    for n in nuke.allNodes():
        if n.name() != 'Output':
            nuke.delete(n)
            
    output_node = nuke.toNode('Output')
    if not output_node:
        output_node = nuke.createNode('Output', 'name Output', inpanel=False)

    # Remove old UI elements temporarily to rebuild the AOVControls collapsible group
    ui_knobs = ('AOVControls', 'selecttext', 'selectAll', 'selectNone', 'denoisetext', 'denoiseAll', 'denoiseNone', 'endGroup_1')
    for k_name in list(node.knobs().keys()):
        if k_name.startswith('aov_chk_') or k_name.startswith('aov_denoise_chk_') or k_name.startswith('aov_txt_') or k_name in ui_knobs:
            knob = node.knob(k_name)
            if knob:
                node.removeKnob(knob)
            
    # Parse primary directory frames
    primary_dir = os.path.join(root_dir, PRIMARY_LAYER_NAME).replace('\\', '/')
    primary_seq_path, primary_frames = get_seq_and_frames(primary_dir)
    
    if not primary_frames:
        nuke.message("No frames found in primary directory!")
        node.end()
        return
        
    min_frame = primary_frames[0]
    max_frame = primary_frames[-1]
    
    # Set the Gizmo's Master Frame Range knobs
    node['first'].setValue(min_frame)
    node['last'].setValue(max_frame)
    
    # Update Info Tab Header
    info_str = "<b>Total AOVs:</b> {}<br><b>Master Range:</b> {}-{}".format(len(valid_layers), min_frame, max_frame)
    if node.knob('read_info'):
        node['read_info'].setValue(info_str)

    # Build Primary AOV
    primary_status = analyze_frames(primary_frames, min_frame, max_frame)
    update_tile_color(node, primary_status)
    
    if primary_status == "missing":
        nuke.message("Warning: Primary AOV has missing frames within {}-{}!".format(min_frame, max_frame))
    elif primary_status == "fml":
        nuke.message("Notice: Primary AOV appears to be a First/Middle/Last test render.")

    # Calculate UI text alignment widths including Primary
    all_display_layers = [PRIMARY_LAYER_NAME] + valid_layers
    layer_widths = {lyr: get_text_width(lyr) for lyr in all_display_layers}
    max_width = max(layer_widths.values()) if layer_widths else 0
    padding_target = max_width + 8 # Add fixed unit spacing

    # Add the AOVControls collapsible group header
    grp_knob = nuke.Tab_Knob('AOVControls', 'AOV Controls', nuke.TABBEGINGROUP)
    grp_knob.setValue(True)
    node.addKnob(grp_knob)

    # Add Primary row (1st place)
    primary_label_text = get_aov_label(PRIMARY_LAYER_NAME, layer_widths, padding_target, primary_status)
    
    chk_primary_name = 'aov_chk_' + PRIMARY_LAYER_NAME
    chk_primary = nuke.Boolean_Knob(chk_primary_name, '')
    chk_primary.setTooltip('Primary layer cannot be disabled')
    chk_primary.setValue(True)
    chk_primary.setEnabled(False) # Disabled dummy checkbox to keep UI alignment
    chk_primary.setFlag(nuke.STARTLINE)
    node.addKnob(chk_primary)
    
    dn_chk_primary_name = 'aov_denoise_chk_' + PRIMARY_LAYER_NAME
    dn_chk_primary = nuke.Boolean_Knob(dn_chk_primary_name, '')
    dn_chk_primary.setTooltip('Use Denoised version if available')
    dn_chk_primary.setValue(False)
    dn_chk_primary.clearFlag(nuke.STARTLINE)
    dn_chk_primary.setEnabled(has_dn_primary)
    node.addKnob(dn_chk_primary)
    
    txt_primary_name = 'aov_txt_' + PRIMARY_LAYER_NAME
    txt_primary = nuke.Text_Knob(txt_primary_name, '', primary_label_text)
    txt_primary.clearFlag(nuke.STARTLINE)
    node.addKnob(txt_primary)

    # Layout Tracking
    x_base = 0
    y_base = 0

    # Create Primary Read node
    primary_read = nuke.createNode('Read', 'name Read_{}'.format(PRIMARY_LAYER_NAME), inpanel=False)
    apply_node_defaults(primary_read)
    primary_read['file'].setValue(primary_seq_path)
    if primary_frames:
        primary_read['first'].setValue(primary_frames[0])
        primary_read['last'].setValue(primary_frames[-1])
        primary_read['origfirst'].setValue(primary_frames[0])
        primary_read['origlast'].setValue(primary_frames[-1])
        
    main_trunk = primary_read
    
    if has_dn_primary:
        dn_primary_dir = os.path.join(root_dir, PRIMARY_LAYER_NAME + '_denoise').replace('\\', '/')
        dn_primary_seq_path, dn_primary_frames = get_seq_and_frames(dn_primary_dir)
        if dn_primary_seq_path:
            dn_primary_read = nuke.createNode('Read', 'name Read_{}_denoise'.format(PRIMARY_LAYER_NAME), inpanel=False)
            apply_node_defaults(dn_primary_read)
            dn_primary_read['file'].setValue(dn_primary_seq_path)
            if dn_primary_frames:
                dn_primary_read['first'].setValue(dn_primary_frames[0])
                dn_primary_read['last'].setValue(dn_primary_frames[-1])
                dn_primary_read['origfirst'].setValue(dn_primary_frames[0])
                dn_primary_read['origlast'].setValue(dn_primary_frames[-1])
                
            primary_read.setXYpos(x_base - 150, y_base - 75)
            dn_primary_read.setXYpos(x_base - 150, y_base + 75)
            
            # Switch node for primary
            switch_primary = nuke.createNode('Switch', 'name Switch_{}'.format(PRIMARY_LAYER_NAME), inpanel=False)
            switch_primary.setInput(0, primary_read)
            switch_primary.setInput(1, dn_primary_read)
            switch_primary['which'].setExpression('parent.{}'.format(dn_chk_primary_name))
            switch_primary.setXYpos(x_base, y_base)
            
            main_trunk = switch_primary
        else:
            primary_read.setXYpos(x_base, y_base)
    else:
        primary_read.setXYpos(x_base, y_base)
    
    # Dynamically populate the Gizmo's colorspace dropdown based on the primary read
    cs_vals = primary_read['colorspace'].values()
    if cs_vals:
        node['colorspace'].setValues(cs_vals)
        # Note: We intentionally do not overwrite node['colorspace'].setValue() here
        # or other custom user settings like raw, before, after so that rebuilds 
        # (like version up/down) don't wipe the user's manual choices.
    
    current_y = y_base + 500
    
    task = nuke.ProgressTask("Building AOVs")
    total_layers = len(valid_layers)
    
    for i, layer in enumerate(valid_layers):
        if task.isCancelled():
            break
        task.setProgress(int(100 * (i / float(max(1, total_layers)))))
        task.setMessage("Building layer: {}".format(layer))
        
        layer_dir = os.path.join(root_dir, layer).replace('\\', '/')
        layer_seq_path, layer_frames = get_seq_and_frames(layer_dir)
        if not layer_seq_path:
            continue
            
        status = analyze_frames(layer_frames, min_frame, max_frame)
        label_text = get_aov_label(layer, layer_widths, padding_target, status)
            
        # Add Checkbox to Gizmo (Single Column, i.e. 1 entry per line)
        chk_name = 'aov_chk_' + layer
        chk = nuke.Boolean_Knob(chk_name, '')
        chk.setTooltip('Enable/Disable AOV')
        chk.setValue(True)
        chk.setFlag(nuke.STARTLINE)
        node.addKnob(chk)
        
        # Add Denoise Checkbox
        dn_chk_name = 'aov_denoise_chk_' + layer
        dn_chk = nuke.Boolean_Knob(dn_chk_name, '')
        dn_chk.setTooltip('Use Denoised version if available')
        dn_chk.setValue(False)
        dn_chk.clearFlag(nuke.STARTLINE)
        
        has_dn = has_denoise.get(layer, False)
        dn_chk.setEnabled(has_dn)
        node.addKnob(dn_chk)
        
        # Add Name Label
        txt_name = 'aov_txt_' + layer
        txt = nuke.Text_Knob(txt_name, '', label_text)
        txt.clearFlag(nuke.STARTLINE)
        node.addKnob(txt)
            
        disable_expr = 'parent.{} == 0'.format(chk_name)

        # Create Read for AOV
        aov_read = nuke.createNode('Read', 'name Read_{}'.format(layer), inpanel=False)
        apply_node_defaults(aov_read)
        aov_read['file'].setValue(layer_seq_path)
        if layer_frames:
            aov_read['first'].setValue(layer_frames[0])
            aov_read['last'].setValue(layer_frames[-1])
            aov_read['origfirst'].setValue(layer_frames[0])
            aov_read['origlast'].setValue(layer_frames[-1])
        aov_read['disable'].setExpression(disable_expr)
        target_read_node = aov_read
        
        if has_dn:
            dn_layer_dir = os.path.join(root_dir, layer + '_denoise').replace('\\', '/')
            dn_layer_seq_path, dn_layer_frames = get_seq_and_frames(dn_layer_dir)
            if dn_layer_seq_path:
                dn_read = nuke.createNode('Read', 'name Read_{}_denoise'.format(layer), inpanel=False)
                apply_node_defaults(dn_read)
                dn_read['file'].setValue(dn_layer_seq_path)
                if dn_layer_frames:
                    dn_read['first'].setValue(dn_layer_frames[0])
                    dn_read['last'].setValue(dn_layer_frames[-1])
                    dn_read['origfirst'].setValue(dn_layer_frames[0])
                    dn_read['origlast'].setValue(dn_layer_frames[-1])
                dn_read['disable'].setExpression(disable_expr)
                
                aov_read.setXYpos(x_base - 650, current_y - 100)
                dn_read.setXYpos(x_base - 650, current_y + 50)
                
                # Switch node
                switch_node = nuke.createNode('Switch', 'name Switch_{}'.format(layer), inpanel=False)
                switch_node.setInput(0, aov_read)
                switch_node.setInput(1, dn_read)
                switch_node['which'].setExpression('parent.{}'.format(dn_chk_name))
                switch_node.setXYpos(x_base - 500, current_y - 15)
                
                target_read_node = switch_node
            else:
                aov_read.setXYpos(x_base - 500, current_y - 25)
        else:
            aov_read.setXYpos(x_base - 500, current_y - 25)
        
        # Smart Shuffle Detection
        # Check if exr/channels matches B:{2 0 1 1},G:{2 0 1 1},R:{2 0 1 1} or A:{2 0 1 1},B:{2 0 1 1},G:{2 0 1 1},R:{2 0 1 1}
        meta_chans = None
        try:
            if layer_frames:
                meta_chans = aov_read.metadata('exr/channels', int(layer_frames[0]))
            if not meta_chans:
                meta_chans = aov_read.metadata('exr/channels')
        except:
            pass
            
        if not meta_chans:
            sample_file = None
            if layer_frames:
                try:
                    sample_file = (layer_seq_path % layer_frames[0]).replace('\\', '/')
                except:
                    pass
            if not sample_file or not os.path.isfile(sample_file):
                if os.path.isdir(layer_dir):
                    for f in os.listdir(layer_dir):
                        if f.lower().endswith('.exr'):
                            sample_file = os.path.join(layer_dir, f).replace('\\', '/')
                            break
            if sample_file and os.path.isfile(sample_file):
                meta_chans = get_exr_header_channels_metadata(sample_file)
        
        needs_shuffle = False
        if meta_chans:
            clean_meta = meta_chans.replace(' ', '').strip()
            if clean_meta in ["B:{2 0 1 1},G:{2 0 1 1},R:{2 0 1 1}", "A:{2 0 1 1},B:{2 0 1 1},G:{2 0 1 1},R:{2 0 1 1}"]:
                needs_shuffle = True
            else:
                ch_names = [c.split(':')[0] for c in clean_meta.split(',') if ':' in c]
                if ch_names in [['B', 'G', 'R'], ['A', 'B', 'G', 'R'], ['R', 'G', 'B'], ['R', 'G', 'B', 'A']]:
                    needs_shuffle = True
        if needs_shuffle:
            if layer == 'depth':
                layer_channels = ['depth.Z']
                mappings = [(0, 'rgba.red', 'depth.Z')]
            elif layer in ['forward', 'backward', 'motion']:
                layer_channels = ['{}.u'.format(layer), '{}.v'.format(layer)]
                mappings = [(0, 'rgba.red', '{}.u'.format(layer)), (0, 'rgba.green', '{}.v'.format(layer))]
            elif layer == 'mask':
                layer_channels = ['mask.a']
                mappings = [(0, 'rgba.red', 'mask.a')]
            else:
                layer_channels = ['{}.red'.format(layer), '{}.green'.format(layer), '{}.blue'.format(layer)]
                mappings = [
                    (0, 'rgba.red', '{}.red'.format(layer)),
                    (0, 'rgba.green', '{}.green'.format(layer)),
                    (0, 'rgba.blue', '{}.blue'.format(layer))
                ]
            
            nuke.Layer(layer, layer_channels)
            
            shuffle_node = nuke.createNode('Shuffle2', 'name Shuffle_{}'.format(layer), inpanel=False)
            shuffle_node['in1'].setValue('rgba')
            shuffle_node['out1'].setValue(layer)
            shuffle_node['mappings'].setValue(mappings)
                
            apply_node_defaults(shuffle_node)
            shuffle_node.setInput(0, target_read_node)
            shuffle_node['disable'].setExpression(disable_expr)
            shuffle_node.setXYpos(x_base - 375, current_y - 15)
            target_read_node = shuffle_node
        
        # Remove RGBA from AOV
        remove_node = nuke.createNode('Remove', 'name Remove_{}'.format(layer), inpanel=False)
        apply_node_defaults(remove_node)
        remove_node.setInput(0, target_read_node)
        remove_node['disable'].setExpression(disable_expr)
        remove_node.setXYpos(x_base - 250, current_y - 15)
        
        # Copy to main trunk
        copy_node = nuke.createNode('Copy', 'name Copy_{}'.format(layer), inpanel=False)
        apply_node_defaults(copy_node)
        copy_node.setInput(0, main_trunk)
        copy_node.setInput(1, remove_node)
        copy_node['disable'].setExpression(disable_expr)
        copy_node.setXYpos(x_base, current_y)
        
        main_trunk = copy_node
        current_y += 360

            
    del task

    # Finally, connect to output
    output_node.setInput(0, main_trunk)
    output_node.setXYpos(x_base, current_y + 100)
    
    # Update the visual label on the Gizmo node itself
    update_gizmo_label(node, root_dir, primary_status)

    # Add Select All / None buttons at the bottom of the group
    txt_knob = nuke.Text_Knob('selecttext', '', 'Select : ')
    txt_knob.setFlag(nuke.STARTLINE)
    node.addKnob(txt_knob)
    
    btn_all = nuke.PyScript_Knob('selectAll', 'All', "import aov_alloy\naov_alloy.toggle_all(True)")
    btn_all.clearFlag(nuke.STARTLINE)
    node.addKnob(btn_all)
    
    btn_none = nuke.PyScript_Knob('selectNone', 'None', "import aov_alloy\naov_alloy.toggle_all(False)")
    btn_none.clearFlag(nuke.STARTLINE)
    node.addKnob(btn_none)
    
    txt_dn_knob = nuke.Text_Knob('denoisetext', '', '  |  Denoise : ')
    txt_dn_knob.clearFlag(nuke.STARTLINE)
    node.addKnob(txt_dn_knob)

    btn_dn_all = nuke.PyScript_Knob('denoiseAll', 'All', "import aov_alloy\naov_alloy.toggle_denoise_all(True)")
    btn_dn_all.clearFlag(nuke.STARTLINE)
    node.addKnob(btn_dn_all)
    
    btn_dn_none = nuke.PyScript_Knob('denoiseNone', 'None', "import aov_alloy\naov_alloy.toggle_denoise_all(False)")
    btn_dn_none.clearFlag(nuke.STARTLINE)
    node.addKnob(btn_dn_none)
    
    # Close the AOVControls collapsible group
    end_grp = nuke.Tab_Knob('endGroup_1', 'endGroup', nuke.TABENDGROUP)
    node.addKnob(end_grp)

    # Sync the initial frame value and all other settings down manually on generation
    update_settings(node)

    node.end()

    # Backdrop generation logic
    if node.knob('bDrop') and node.knob('bDrop').value():
        parts = root_dir.strip('/\\').replace('\\', '/').split('/')
        if len(parts) >= 2:
            asset_name = parts[-2]
            bd_name = node.name() + "_BD"
            
            bd = nuke.toNode(bd_name)
            if not bd:
                # Deselect all outer nodes so the backdrop doesn't snap to them
                for n in nuke.selectedNodes():
                    n.setSelected(False)
                bd = nuke.createNode('BackdropNode', inpanel=False)
                bd.setName(bd_name)
                
            bd['label'].setValue('<center>{}'.format(asset_name))
            
            # Snap it visually around the Gizmo
            pad = 400
            bd['xpos'].setValue(node.xpos() - pad)
            bd['ypos'].setValue(node.ypos() - 100)
            bd['bdwidth'].setValue(node.screenWidth() + pad * 2)
            # bd['bdheight'].setValue(node.screenHeight() + pad * 2 + 60)
            bd['bdheight'].setValue(20)
            bd['note_font_size'].setValue(55)
            bd['z_order'].setValue(5)
            bd['tile_color'].setValue(0x000000ff)
            
            # Re-select the gizmo so the user doesn't lose it
            node.setSelected(True)

    # Auto-export linked Deep Read on build (on drop) if deep directory exists
    export_deep_read(node=node, silent=True, force_new=False)
    node.setSelected(True)

    # Force Nuke's lazy evaluation engine to validate the node immediately
    # to clear any ghost UI errors from the expression linking.
    try:
        node.bbox()
        node.channels()
    except:
        pass
