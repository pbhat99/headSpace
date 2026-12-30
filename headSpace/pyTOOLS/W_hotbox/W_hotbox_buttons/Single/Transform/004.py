#----------------------------------------------------------------------------------------------------------
#
# AUTOMATICALLY GENERATED FILE TO BE USED BY W_HOTBOX
#
# NAME: # Set ref
#
#----------------------------------------------------------------------------------------------------------

# Additive knobs (offset so value at current frame == 0)
_ADDITIVE_KNOBS = ("translate", "rotate", "skewX", "skewY")
# Multiplicative knobs (offset so value at current frame == 1)
_SCALE_KNOBS = ("scale",)


def _offset_curve_channel(knob, idx, ref_frame, mode):
    """
    Re-reference an animated channel to ref_frame, modifying only existing keyframes
    and baking any expression on top of existing keyframes.
    mode: "add" (value - ref_val) or "mul" (value / ref_val).
    Returns (changed, ref_val).
    """
    if knob is None:
        return False, None

    anim = knob.animation(idx)
    if anim is None:
        return False, None

    keys = anim.keys()
    if not keys:
        # Leave pure expressions without keyframes or empty curves untouched
        return False, None

    has_expr = knob.hasExpression(idx)
    if has_expr:
        baked_vals = [float(knob.getValueAt(key.x, idx)) for key in keys]
        ref_val = float(knob.getValueAt(ref_frame, idx))
    else:
        baked_vals = [float(key.y) for key in keys]
        ref_val = float(anim.evaluate(ref_frame))

    if mode == "mul" and abs(ref_val) < 1e-9:
        print(f"Set ref: skipped '{knob.name()}[{idx}]' (scale at frame {ref_frame} is 0).")
        return False, None

    if has_expr:
        # Remove the expression while keeping existing keyframes intact
        knob.setExpression("curve", idx)

    saved_slopes = None
    if mode == "mul" and not has_expr:
        saved_slopes = [(key.lslope / ref_val, key.rslope / ref_val) for key in keys]

    for key, val in zip(keys, baked_vals):
        if mode == "mul":
            key.y = val / ref_val
        else:
            key.y = val - ref_val

    if saved_slopes is not None:
        # Apply scaled slopes after all key.y updates so neighbor edits don't overwrite them
        for key, (ls, rs) in zip(keys, saved_slopes):
            key.lslope = ls
            key.rslope = rs
    elif has_expr and mode == "mul":
        anim.fixSlopes()

    return True, ref_val


def _shift_center(node, tx_ref, ty_ref):
    """Shift pivot (center) by translate(ref) so scale/rotate stays pinned on ref frame."""
    center_knob = node.knob("center")
    if center_knob is None:
        return
    shifts = (tx_ref, ty_ref)
    for idx, shift in enumerate(shifts):
        if shift is None or abs(shift) < 1e-9:
            continue
        if center_knob.hasExpression(idx):
            anim = center_knob.animation(idx)
            if anim is None:
                continue
            keys = anim.keys()
            if not keys:
                continue
            baked_vals = [float(center_knob.getValueAt(key.x, idx)) for key in keys]
            center_knob.setExpression("curve", idx)
            for key, val in zip(keys, baked_vals):
                key.y = val + shift
        elif center_knob.isAnimated(idx):
            anim = center_knob.animation(idx)
            if anim is None:
                continue
            for key in anim.keys():
                key.y += shift
        else:
            center_knob.setValue(float(center_knob.getValue(idx)) + shift, idx)


def set_ref_frame():
    nodes = nuke.selectedNodes()
    if not nodes:
        return

    ref_frame = nuke.frame()
    undo = nuke.Undo()
    undo.begin("Set Ref Frame")
    try:
        for node in nodes:
            t_refs = [None, None]
            has_pivot_anim = False

            for knob_name in _ADDITIVE_KNOBS:
                knob = node.knob(knob_name)
                if knob is None:
                    continue
                size = knob.arraySize()
                for idx in range(size):
                    changed, ref_val = _offset_curve_channel(knob, idx, ref_frame, "add")
                    if changed:
                        if knob_name == "translate" and idx < 2:
                            t_refs[idx] = ref_val
                        elif knob_name in ("rotate", "skewX", "skewY"):
                            has_pivot_anim = True

            for knob_name in _SCALE_KNOBS:
                knob = node.knob(knob_name)
                if knob is None:
                    continue
                size = knob.arraySize()
                for idx in range(size):
                    changed, _ = _offset_curve_channel(knob, idx, ref_frame, "mul")
                    if changed:
                        has_pivot_anim = True

            if has_pivot_anim and (t_refs[0] is not None or t_refs[1] is not None):
                _shift_center(node, t_refs[0], t_refs[1])
    finally:
        undo.end()


set_ref_frame()