#----------------------------------------------------------------------------------------------------------
#
# AUTOMATICALLY GENERATED FILE TO BE USED BY W_HOTBOX
#
# NAME: Set ref
#
#----------------------------------------------------------------------------------------------------------

import re

ref_frame = nuke.frame()
ref_line = f"ref : {ref_frame}"

undo = nuke.Undo()
undo.begin("CornerPin2D Set Ref")
try:
    for node in nuke.selectedNodes():
        for i in range(1, 5):
            from_knob = node[f"from{i}"]
            to_knob = node[f"to{i}"]
            from_knob.clearAnimated()
            from_knob.setValue(to_knob.getValueAt(ref_frame))

        label_knob = node["label"]
        label = label_knob.value() or ""
        if re.search(r"(?m)^ref\s*:\s*.*$", label):
            new_label = re.sub(r"(?m)^ref\s*:\s*.*$", ref_line, label, count=1)
        elif label.strip():
            new_label = f"{label.rstrip()}\n{ref_line}"
        else:
            new_label = ref_line
        label_knob.setValue(new_label)
finally:
    undo.end()