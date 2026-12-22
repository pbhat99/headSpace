#----------------------------------------------------------------------------------------------------------
#
# AUTOMATICALLY GENERATED FILE TO BE USED BY W_HOTBOX
#
# NAME: Remove Static Animation
#
#----------------------------------------------------------------------------------------------------------


def remove_static_animation(node=None, eps=1e-6):
    if node is None:
        try:
            node = nuke.selectedNode()
        except ValueError:
            print("No node selected.")
            return 0

    const_interp = getattr(nuke, 'CONSTANT', None)
    linear_interp = getattr(nuke, 'LINEAR', None)
    removed_count = 0

    undo = nuke.Undo()
    undo.begin('Remove Static Animation')
    try:
        for knob_name, knob in node.knobs().items():
            if (
                not hasattr(knob, 'hasExpression')
                or not hasattr(knob, 'isAnimated')
                or not hasattr(knob, 'animation')
                or not hasattr(knob, 'clearAnimated')
            ):
                continue

            try:
                array_size = int(knob.arraySize()) if hasattr(knob, 'arraySize') else 1
            except Exception:
                array_size = 1

            for i in range(max(1, array_size)):
                try:
                    if knob.hasExpression(i) or not knob.isAnimated(i):
                        continue
                    curve = knob.animation(i)
                    if curve is None:
                        continue
                    keyframes = curve.keys()
                except Exception:
                    continue

                if not keyframes:
                    continue

                first_y = keyframes[0].y
                if any(abs(kf.y - first_y) > eps for kf in keyframes[1:]):
                    continue

                is_static = True
                if len(keyframes) > 1:
                    for idx, kf in enumerate(keyframes):
                        interp = getattr(kf, 'interpolation', None)
                        if (const_interp is not None and interp == const_interp) or (
                            linear_interp is not None and interp == linear_interp
                        ):
                            continue
                        if idx > 0 and abs(getattr(kf, 'lslope', 0.0)) > eps:
                            is_static = False
                            break
                        if idx < len(keyframes) - 1 and abs(getattr(kf, 'rslope', 0.0)) > eps:
                            is_static = False
                            break

                if not is_static:
                    continue

                knob.clearAnimated(i)
                try:
                    if array_size > 1:
                        knob.setValue(first_y, i)
                    else:
                        knob.setValue(first_y)
                except Exception:
                    pass

                removed_count += 1
                label = f"{node.name()}.{knob_name}[{i}]" if array_size > 1 else f"{node.name()}.{knob_name}"
                print(f"Removed static animation from: {label} (value={first_y})")
    finally:
        undo.end()

    if removed_count == 0:
        print("No static animations found.")
    else:
        print(f"Removed {removed_count} static animation channel(s).")
    return removed_count

for i in nuke.selectedNodes():
    remove_static_animation(i)
