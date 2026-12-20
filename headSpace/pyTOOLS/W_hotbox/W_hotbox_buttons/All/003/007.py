#----------------------------------------------------------------------------------------------------------
#
# AUTOMATICALLY GENERATED FILE TO BE USED BY W_HOTBOX
#
# NAME: catmull keys
#
#----------------------------------------------------------------------------------------------------------

def set_first_last_catmull():
    node = nuke.selectedNode()
    changed_knobs = []

    nuke.Undo().begin("First/Last keys to Catmull-Rom")
    try:
        for knob in node.allKnobs():
            try:
                if not knob.isAnimated():
                    continue
                size = knob.arraySize()
            except Exception:
                continue

            knob_changed = False
            for i in range(size):
                curve = knob.animation(i)
                if curve is None:
                    continue

                keys = sorted(curve.keys(), key=lambda k: k.x)
                if not keys:
                    continue

                targets = [keys[0]] if len(keys) == 1 else [keys[0], keys[-1]]
                curve.changeInterpolation(targets, nuke.CATMULL_ROM)
                knob_changed = True

            if knob_changed:
                changed_knobs.append(knob.name())
    except Exception:
        nuke.Undo().cancel()
        raise
    else:
        if changed_knobs:
            nuke.Undo().end()
        else:
            nuke.Undo().cancel()

    for name in changed_knobs:
        print(name)

    return changed_knobs


set_first_last_catmull()