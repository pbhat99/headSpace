import nuke

def match_retime():
    node = nuke.thisNode()
    
    # Inputs check
    if not node.input(0) or not node.input(1):
        nuke.message("Please connect both 'src' and 'ref' inputs.")
        return
        
    lookup_knob = node['lookup']
    if not lookup_knob.isAnimated():
        nuke.message("Please set at least a start and end keyframe on the 'lookup' knob.")
        return
        
    tol_knob = node['tolerance']
    tol_r = tol_knob.value(0)
    tol_g = tol_knob.value(1)
    tol_b = tol_knob.value(2)
    
    search_mode = node['search_mode'].value()
    
    with node:
        # Internal CurveTool node
        curve_tool = nuke.toNode("CurveTool1")
        if not curve_tool:
            nuke.message("Internal Error: Could not find CurveTool1")
            return
            
        keys = lookup_knob.animations()[0].keys()
        if len(keys) < 2:
            nuke.message("Please set at least two keyframes (e.g. first and last frames) on the 'lookup' knob.")
            return
            
        user_key_frames = [int(k.x) for k in keys]
        start_frame = min(user_key_frames)
        end_frame = max(user_key_frames)
        
        # Create a set to track frames we already added keys for, starting with user keys
        processed_frames = set(user_key_frames)
        
        def measure_diff(frame, val):
            lookup_knob.setValueAt(val, frame)
            # Execute the CurveTool for this single frame
            nuke.execute(curve_tool, frame, frame)
            
            # CurveTool intensitydata knob typically has 4 values (RGBA)
            intensity_knob = curve_tool['intensitydata']
            r = intensity_knob.getValueAt(frame, 0)
            g = intensity_knob.getValueAt(frame, 1)
            b = intensity_knob.getValueAt(frame, 2)
            
            # We consider a match if all color channels are below or equal to their tolerance
            # Also return a single scalar for comparison (e.g., max distance from black)
            is_match = (r <= tol_r and g <= tol_g and b <= tol_b)
            scalar_diff = r + g + b 
            return scalar_diff, is_match

        def set_match_key(frame, val):
            lookup_knob.setValueAt(val, frame)
            anim = lookup_knob.animations()[0]
            for k in anim.keys():
                if k.x == frame:
                    k.interpolation = nuke.LINEAR
                    break

        def find_best_lookup(frame, min_v, max_v):
            # Ensure we set a keyframe so interpolation updates properly for future frames during measurement
            lookup_knob.setKeyAt(frame)
            
            # Start scanning from the interpolated value outwards? Or just strictly min to max?
            # Since it's always incremental, scanning from min_v to max_v guarantees finding the first match.
            # However, to be fast, we can start at the interpolated guess and expand, but bounded by min_v and max_v.
            v_float = lookup_knob.getValueAt(frame)
            guess = int(round(v_float))
            guess = max(min_v, min(max_v, guess))
            
            # Test guess first
            diff, is_match = measure_diff(frame, guess)
            if is_match:
                set_match_key(frame, guess)
                return True
                
            # Expanding search within bounds
            offset = 1
            while True:
                tested_any = False
                
                # Test guess + offset
                v_up = guess + offset
                if v_up <= max_v:
                    tested_any = True
                    diff, match = measure_diff(frame, v_up)
                    if match:
                        set_match_key(frame, v_up)
                        return True
                        
                # Test guess - offset
                v_down = guess - offset
                if v_down >= min_v:
                    tested_any = True
                    diff, match = measure_diff(frame, v_down)
                    if match:
                        set_match_key(frame, v_down)
                        return True
                        
                if not tested_any:
                    break
                    
                offset += 1
                
            # If no match found in the entire range
            lookup_knob.removeKeyAt(frame)
            return False
                    
        task = nuke.ProgressTask("Matching Retime")
        
        try:
            if search_mode == "Bisection":
                queue = []
                # Initialize queue with adjacent user keyframe pairs
                user_keys_sorted = sorted(user_key_frames)
                for i in range(len(user_keys_sorted)-1):
                    queue.append((user_keys_sorted[i], user_keys_sorted[i+1]))
                    
                total_frames = end_frame - start_frame
                frames_processed = 0
                
                while queue:
                    if task.isCancelled():
                        break
                        
                    s, e = queue.pop(0)
                    mid = (s + e) // 2
                    
                    if mid == s or mid == e:
                        continue
                        
                    if mid not in processed_frames:
                        task.setMessage(f"Processing frame {mid}")
                        task.setProgress(int((frames_processed / float(max(1, total_frames))) * 100))
                        
                        min_v = int(round(lookup_knob.getValueAt(s)))
                        max_v = int(round(lookup_knob.getValueAt(e)))
                        # Ensure min <= max
                        if min_v > max_v:
                            min_v, max_v = max_v, min_v
                            
                        success = find_best_lookup(mid, min_v, max_v)
                        processed_frames.add(mid)
                        frames_processed += 1
                        
                    # Add subdivisions back to queue
                    queue.append((s, mid))
                    queue.append((mid, e))
                    
            else:
                # Linear mode
                # Track the last found value to use as min_v
                last_v = int(round(lookup_knob.getValueAt(start_frame)))
                max_possible_v = int(round(lookup_knob.getValueAt(end_frame)))
                
                for f in range(start_frame, end_frame + 1):
                    if task.isCancelled():
                        break
                    if f in processed_frames:
                        last_v = int(round(lookup_knob.getValueAt(f)))
                        continue
                        
                    task.setMessage(f"Processing frame {f}")
                    task.setProgress(int(((f - start_frame) / float(max(1, end_frame - start_frame))) * 100))
                    
                    # Search range: from the last found value up to the end_frame's value
                    min_v = last_v
                    max_v = max(min_v, max_possible_v)
                    
                    success = find_best_lookup(f, min_v, max_v)
                    if success:
                        last_v = int(round(lookup_knob.getValueAt(f)))
                    processed_frames.add(f)
        finally:
            del task

def clear_calculated():
    node = nuke.thisNode()
    
    lookup_knob = node['lookup']
    
    if nuke.ask("This will clear all keys, set frame 1001 to value 1001, and reset the CurveTool animations. Are you sure?"):
        # Clear everything on lookup and set 1001 at 1001
        lookup_knob.clearAnimated()
        lookup_knob.setAnimated()
        lookup_knob.setValueAt(1001, 1001)
        
        # Set the new key to linear interpolation
        if lookup_knob.isAnimated():
            anim = lookup_knob.animations()[0]
            for k in anim.keys():
                if k.x == 1001:
                    k.interpolation = nuke.LINEAR
                    
        # Reset CurveTool by clearing all generated animations
        with node:
            curve_tool = nuke.toNode("CurveTool1")
            if curve_tool:
                for k in curve_tool.allKnobs():
                    if k.isAnimated():
                        k.clearAnimated()

def export_timewarp():
    node = nuke.thisNode()
    
    # Find parent context to create the node outside the gizmo
    full_name = node.fullName()
    if '.' in full_name:
        parent_name = full_name.rsplit('.', 1)[0]
        parent_node = nuke.toNode(parent_name)
    else:
        parent_node = nuke.root()
        
    with parent_node:
        for n in nuke.selectedNodes():
            n.setSelected(False)
            
        tw = nuke.createNode("TimeWarp", inpanel=False)
        tw.setInput(0, None)
        tw.setXYpos(node.xpos() + 100, node.ypos())
        
        lookup_knob = node['lookup']
        if lookup_knob.isAnimated():
            tw['lookup'].fromScript(lookup_knob.toScript())
        else:
            tw['lookup'].setValue(lookup_knob.value())
