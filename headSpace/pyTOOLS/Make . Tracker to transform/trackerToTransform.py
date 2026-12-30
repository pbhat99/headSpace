# Replaces selected Tracker4 nodes with Transform nodes by copying Transform-tab knobs directly.


import re
import nuke

_TRANSFORM_TAB_KNOBS = (
    "translate",
    "rotate",
    "scale",
    "skewX",
    "skewY",
    "skew_order",
    "center",
    "filter",
    "clamp",
    "black_outside",
    "motionblur",
    "shutter",
    "shutteroffset",
    "shuttercustomoffset",
    "disable",
    "hide_input",
    "tile_color",
)


def _unique_node_name(base_name):
    candidate = base_name
    idx = 1
    while nuke.exists(candidate):
        candidate = f"{base_name}_{idx}"
        idx += 1
    return candidate


def _sanitize_name_part(text):
    cleaned = re.sub(r"[^0-9A-Za-z_]+", "_", str(text or "").strip()).strip("_")
    return cleaned or "none"


def _copy_knob_state(src, dst, knob_name):
    src_knob = src.knob(knob_name)
    dst_knob = dst.knob(knob_name)
    if src_knob is None or dst_knob is None:
        return
    try:
        dst_knob.fromScript(src_knob.toScript())
    except Exception:
        try:
            dst_knob.setValue(src_knob.value())
        except Exception:
            pass


def trackerToTransform():
    trackers = nuke.selectedNodes("Tracker4")
    if not trackers:
        print("Tracker to Transform: no Tracker4 nodes selected.")
        return []

    created_transforms = []

    undo = nuke.Undo()
    undo.begin("Tracker to Transform")
    try:
        for tracker in trackers:
            tracker_name = tracker.name()
            typ_raw = tracker["transform"].value()
            mode_name = _sanitize_name_part(typ_raw)

            src_node = tracker.input(0)
            outputs = []
            for dep in tracker.dependent(nuke.INPUTS | nuke.HIDDEN_INPUTS):
                for inp_idx in range(dep.inputs()):
                    if dep.input(inp_idx) == tracker:
                        outputs.append((dep, inp_idx))

            for node in nuke.selectedNodes():
                node.setSelected(False)
            pin = nuke.createNode("Transform", inpanel=False)
            if pin is None:
                continue

            pin_x, pin_y = pin.xpos(), pin.ypos()
            trk_x, trk_y = tracker.xpos(), tracker.ypos()

            for knob_name in _TRANSFORM_TAB_KNOBS:
                _copy_knob_state(tracker, pin, knob_name)

            pin.setName(_unique_node_name(f"transform_{mode_name}"))
            ref_knob = tracker.knob("reference_frame")
            label = f"from {tracker_name}"
            if ref_knob is not None:
                label += f"\nRef {int(ref_knob.value())}"
            pin["label"].setValue(label)

            if src_node is not None:
                pin.setInput(0, src_node)
            for dep, inp_idx in outputs:
                dep.setInput(inp_idx, pin)

            pin.setXYpos(int(trk_x), int(trk_y))
            tracker.setXYpos(int(pin_x), int(pin_y))
            tracker.setInput(0, None)
            created_transforms.append(pin)
    finally:
        undo.end()

    for node in nuke.selectedNodes():
        node.setSelected(False)
    for node in created_transforms:
        node.setSelected(True)

    print(f"Tracker to Transform: created {len(created_transforms)} Transform(s).")
    return created_transforms