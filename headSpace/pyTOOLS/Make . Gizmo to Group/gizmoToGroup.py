#------------------------------------------------------------------------------
# Gizmo to group convert & replace by Victor Perez
#------------------------------------------------------------------------------
import nuke

_COPY_KNOBS = (
    "hide_input",
    "cached",
    "postage_stamp",
    "disable",
    "dope_sheet",
    "tile_color",
    "label",
    "note_font",
    "note_font_size",
    "note_font_color",
    "useLifetime",
    "lifetimeStart",
    "lifetimeEnd",
)

_CALLBACK_KNOBS = (
    "onCreate",
    "knobChanged",
    "onDestroy",
    "updateUI",
    "autolabel",
)


def _unique_temp_name(base_name):
    candidate = f"temp__{base_name}__temp"
    idx = 1
    while nuke.exists(candidate):
        candidate = f"temp__{base_name}_{idx}__temp"
        idx += 1
    return candidate


def _copy_knob_state(src, dst, knob_name):
    src_knob = src.knob(knob_name)
    dst_knob = dst.knob(knob_name)
    if src_knob is None or dst_knob is None:
        return
    try:
        # fromScript/toScript preserves expressions, animations, and values
        dst_knob.fromScript(src_knob.toScript())
    except Exception:
        try:
            dst_knob.setValue(src_knob.value())
        except Exception:
            pass


def _create_group_from_gizmo(gizmo):
    """Create a Group copy from a Gizmo using makeGroup(), falling back to TCL."""
    if hasattr(gizmo, "makeGroup"):
        try:
            grp = gizmo.makeGroup()
            if grp is not None and grp != gizmo:
                return grp
        except Exception:
            pass

    for node in nuke.selectedNodes():
        node.setSelected(False)
    gizmo.setSelected(True)
    nuke.tcl("copy_gizmo_to_group [selected_node]")
    try:
        grp = nuke.selectedNode()
    except ValueError:
        return None
    if grp is None or grp == gizmo:
        return None
    return grp


def _is_gizmo(node):
    return "gizmo_file" in node.knobs()


def _is_plain_group(node):
    return node.Class() == "Group" and not _is_gizmo(node)


def _copy_callbacks(src, dst):
    """Copy non-empty node callback knobs from src to dst. Return (copied, failed)."""
    copied = []
    failed = []
    for cb_name in _CALLBACK_KNOBS:
        src_knob = src.knob(cb_name)
        if src_knob is None:
            continue
        try:
            code = str(src_knob.value() or "")
        except Exception:
            continue
        if not code.strip():
            continue
        dst_knob = dst.knob(cb_name)
        if dst_knob is None:
            failed.append(cb_name)
            continue
        try:
            dst_knob.setValue(code)
            copied.append(cb_name)
        except Exception:
            failed.append(cb_name)
    return copied, failed


def _check_gizmo_warnings(gizmo):
    """Return list of warning strings for fragile gizmo links."""
    reasons = []
    uses_gizmo_file = False
    uses_this_name = False
    for knob_name, knob in gizmo.knobs().items():
        if knob_name in ("gizmo_file", "name"):
            continue
        try:
            script = str(knob.toScript() or "")
        except Exception:
            continue
        if "gizmo_file" in script:
            uses_gizmo_file = True
        if "this.name" in script:
            uses_this_name = True
    if uses_gizmo_file:
        reasons.append("references gizmo_file")
    if uses_this_name:
        reasons.append("references this.name")
    return reasons


def _collect_nested_gizmos(group_node, seen):
    """Collect (parent_group, gizmo) pairs inside group_node recursively (post-order)."""
    found = []
    with group_node:
        children = nuke.allNodes(recurseGroups=False)
        for child in children:
            if _is_plain_group(child):
                found.extend(_collect_nested_gizmos(child, seen))
            elif _is_gizmo(child) and child not in seen:
                seen.add(child)
                found.append((group_node, child))
    return found


def _convert_single_gizmo(gizmo, warnings):
    node_name = gizmo.name()
    xpos = gizmo.xpos()
    ypos = gizmo.ypos()
    inputs = [gizmo.input(i) for i in range(gizmo.maxInputs())]

    # Capture downstream connections (node, input_index) before replacing
    outputs = []
    for dep in gizmo.dependent(nuke.INPUTS | nuke.HIDDEN_INPUTS):
        for inp_idx in range(dep.inputs()):
            if dep.input(inp_idx) == gizmo:
                outputs.append((dep, inp_idx))

    reasons = _check_gizmo_warnings(gizmo)

    new_group = _create_group_from_gizmo(gizmo)
    if new_group is None:
        return None

    new_group.setXYpos(int(xpos), int(ypos))
    for knob_name in _COPY_KNOBS:
        _copy_knob_state(gizmo, new_group, knob_name)

    for idx, inp_node in enumerate(inputs):
        new_group.setInput(idx, inp_node)

    for dep, inp_idx in outputs:
        dep.setInput(inp_idx, new_group)

    gizmo.setName(_unique_temp_name(node_name))
    new_group.setName(node_name)

    # Copy callbacks after wiring and naming so knobChanged doesn't fire prematurely
    copied_cbs, failed_cbs = _copy_callbacks(gizmo, new_group)
    if copied_cbs:
        print(f"Gizmo to Group: copied {', '.join(copied_cbs)} on '{node_name}'.")
    if failed_cbs:
        reasons.append(f"could not copy callback(s): {', '.join(failed_cbs)}")
    if reasons:
        warnings.append(f"{node_name}: {'; '.join(reasons)}")

    new_group.setSelected(False)

    nuke.delete(gizmo)
    return new_group


def convertGizmosToGroups(recurse_groups=True, show_warnings=True):
    node_selection = nuke.selectedNodes()
    if not node_selection:
        return []

    seen = set()
    top_gizmos = []
    non_gizmo_selection = []
    nested_targets = []

    for node in node_selection:
        if _is_gizmo(node):
            if node not in seen:
                seen.add(node)
                top_gizmos.append(node)
        else:
            non_gizmo_selection.append(node)
            if recurse_groups and _is_plain_group(node):
                nested_targets.extend(_collect_nested_gizmos(node, seen))

    if not top_gizmos and not nested_targets:
        return []

    converted_top = []
    converted_all = []
    failed_top = []
    failed_names = []
    warnings = []

    undo = nuke.Undo()
    undo.begin("Gizmo to Group")
    try:
        # Convert nested gizmos inside selected Groups first
        for parent_group, gizmo in nested_targets:
            with parent_group:
                gizmo_name = gizmo.fullName() if hasattr(gizmo, "fullName") else gizmo.name()
                was_selected = gizmo.isSelected()
                new_group = _convert_single_gizmo(gizmo, warnings)
                if new_group is None:
                    failed_names.append(gizmo_name)
                else:
                    if was_selected:
                        new_group.setSelected(True)
                    converted_all.append(new_group)

        # Convert top-level selected gizmos
        for gizmo in top_gizmos:
            gizmo_name = gizmo.fullName() if hasattr(gizmo, "fullName") else gizmo.name()
            new_group = _convert_single_gizmo(gizmo, warnings)
            if new_group is None:
                failed_top.append(gizmo)
                failed_names.append(gizmo_name)
            else:
                converted_top.append(new_group)
                converted_all.append(new_group)
    finally:
        undo.end()

    for node in nuke.selectedNodes():
        node.setSelected(False)
    for node in converted_top + non_gizmo_selection + failed_top:
        node.setSelected(True)

    summary_lines = [f"Gizmo to Group: converted {len(converted_all)} gizmo(s)."]
    if failed_names:
        summary_lines.append(f"Failed ({len(failed_names)}): {', '.join(failed_names)}")
    if warnings:
        summary_lines.append(f"Warnings ({len(warnings)}):")
        summary_lines.extend(f"  - {w}" for w in warnings)

    summary = "\n".join(summary_lines)
    print(summary)
    if show_warnings and (warnings or failed_names):
        nuke.message(summary)

    return converted_all