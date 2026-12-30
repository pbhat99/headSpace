#----------------------------------------------------------------------------------------------------------
#
# AUTOMATICALLY GENERATED FILE TO BE USED BY W_HOTBOX
#
# NAME: Shrink (-)
#
#----------------------------------------------------------------------------------------------------------

PIXELS = 10

deltas = (PIXELS, PIXELS, -PIXELS, -PIXELS)

for node in nuke.selectedNodes():
    box_knob = node.knob("box")
    if box_knob is None:
        continue
    for idx, delta in enumerate(deltas):
        if box_knob.hasExpression(idx):
            continue
        if box_knob.isAnimated(idx):
            anim = box_knob.animation(idx)
            if anim is None:
                continue
            keys = anim.keys()
            if not keys:
                continue
            for key in keys:
                key.y += delta
        else:
            box_knob.setValue(box_knob.getValue(idx) + delta, idx)