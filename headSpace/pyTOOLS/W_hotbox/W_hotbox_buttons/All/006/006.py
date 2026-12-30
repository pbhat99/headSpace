#----------------------------------------------------------------------------------------------------------
#
# AUTOMATICALLY GENERATED FILE TO BE USED BY W_HOTBOX
#
# NAME: Remove Static Animation
#
#----------------------------------------------------------------------------------------------------------


def _is_static_curve(curve, eps, const_interp, linear_interp):
    keyframes = curve.keys()
    if not keyframes:
        return False, None

    first_y = keyframes[0].y
    if any(abs(kf.y - first_y) > eps for kf in keyframes[1:]):
        return False, None

    if len(keyframes) > 1:
        for idx, kf in enumerate(keyframes):
            interp = getattr(kf, "interpolation", None)
            if (const_interp is not None and interp == const_interp) or (
                linear_interp is not None and interp == linear_interp
            ):
                continue
            if idx > 0 and abs(getattr(kf, "lslope", 0.0)) > eps:
                return False, None
            if idx < len(keyframes) - 1 and abs(getattr(kf, "rslope", 0.0)) > eps:
                return False, None

    return True, first_y


def _cast_value_for_knob(knob, value):
    bool_cls = getattr(nuke, "Boolean_Knob", None)
    int_cls = getattr(nuke, "Int_Knob", None)
    enum_cls = getattr(nuke, "Enumeration_Knob", None)
    if bool_cls is not None and isinstance(knob, bool_cls):
        return bool(round(value))
    if (int_cls is not None and isinstance(knob, int_cls)) or (
        enum_cls is not None and isinstance(knob, enum_cls)
    ):
        return int(round(value))
    return value


def _process_node(node, eps, const_interp, linear_interp):
    array_cls = getattr(nuke, "Array_Knob", None)
    removed = 0
    for knob_name, knob in node.knobs().items():
        if array_cls is not None and not isinstance(knob, array_cls):
            continue
        if (
            not hasattr(knob, "hasExpression")
            or not hasattr(knob, "isAnimated")
            or not hasattr(knob, "animation")
            or not hasattr(knob, "clearAnimated")
        ):
            continue

        try:
            array_size = int(knob.arraySize()) if hasattr(knob, "arraySize") else 1
        except Exception:
            array_size = 1

        # Respect per-view animation in multi-view scripts
        views = [None]
        try:
            all_views = nuke.views()
            if len(all_views) > 1:
                views = list(all_views)
        except Exception:
            pass

        for i in range(max(1, array_size)):
            for view in views:
                try:
                    if view is not None:
                        if not knob.isAnimated(i, view):
                            continue
                        curve = knob.animation(i, view)
                        if curve is None or (hasattr(curve, "noExpression") and not curve.noExpression()):
                            continue
                    else:
                        if knob.hasExpression(i) or not knob.isAnimated(i):
                            continue
                        curve = knob.animation(i)
                        if curve is None:
                            continue
                except Exception:
                    continue

                is_static, first_y = _is_static_curve(curve, eps, const_interp, linear_interp)
                if not is_static:
                    continue

                backup_script = curve.toScript()
                target_val = _cast_value_for_knob(knob, first_y)
                try:
                    if view is not None:
                        knob.clearAnimated(i, view)
                        knob.setValue(target_val, i, 0, view)
                    else:
                        knob.clearAnimated(i)
                        if array_size > 1:
                            knob.setValue(target_val, i)
                        else:
                            knob.setValue(target_val)
                except Exception:
                    try:
                        curve.fromScript(backup_script)
                    except Exception:
                        pass
                    continue

                removed += 1
                suffix = f"[{i}]" if array_size > 1 else ""
                v_tag = f" ({view})" if view is not None else ""
                print(f"Removed static animation from: {node.name()}.{knob_name}{suffix}{v_tag} (value={target_val})")

    return removed


def remove_static_animation(nodes=None, eps=1e-6):
    if nodes is None:
        nodes = nuke.selectedNodes()
    elif not isinstance(nodes, (list, tuple)):
        nodes = [nodes]

    if not nodes:
        print("No node selected.")
        return 0

    const_interp = getattr(nuke, "CONSTANT", None)
    linear_interp = getattr(nuke, "LINEAR", None)
    removed_count = 0

    undo = nuke.Undo()
    undo.begin("Remove Static Animation")
    try:
        for node in nodes:
            removed_count += _process_node(node, eps, const_interp, linear_interp)
    finally:
        undo.end()

    if removed_count == 0:
        print("No static animations found.")
    else:
        print(f"Removed {removed_count} static animation channel(s).")
    return removed_count


remove_static_animation()
