# Max van Leeuwen - maxvanleeuwen.com
# AlignDots - 1.5
#
# Puts the selected dot in a corner with its input and output node.

import nuke

ALIGN_TOLERANCE = 2
_DEFAULT_DOT_SIZE = (12, 12)
_DEFAULT_NODE_SIZE = (80, 20)


def _is_close(a, b, tol=ALIGN_TOLERANCE):
    return abs(a - b) <= tol


def _node_size(node):
    w = node.screenWidth()
    h = node.screenHeight()
    if w > 0 and h > 0:
        return w, h
    if node.Class() == 'Dot':
        return _DEFAULT_DOT_SIZE
    return _DEFAULT_NODE_SIZE


def _node_center(node):
    w, h = _node_size(node)
    return node.xpos() + (w // 2), node.ypos() + (h // 2)


def _set_center(node, cx, cy):
    w, h = _node_size(node)
    node.setXpos(int(cx - (w // 2)))
    node.setYpos(int(cy - (h // 2)))


def _has_hidden_input(node):
    hide_knob = node.knob('hide_input')
    return bool(hide_knob is not None and hide_knob.getValue())


def _get_visible_outputs(node):
    """Return input-connected downstream nodes, excluding Viewers and hidden inputs."""
    outputs = []
    for out_node in node.dependent(nuke.INPUTS):
        if out_node.Class() != 'Viewer' and not _has_hidden_input(out_node):
            outputs.append(out_node)
    return outputs


def getOutNode(node):
    """Return the closest visible input-connected downstream node, or None."""
    outputs = _get_visible_outputs(node)
    if not outputs:
        return None
    if len(outputs) == 1:
        return outputs[0]
    cx, cy = _node_center(node)
    return min(
        outputs,
        key=lambda out: abs(_node_center(out)[0] - cx) + abs(_node_center(out)[1] - cy),
    )


def _choose_corner(dot_x, dot_y, in_x, in_y, out_x, out_y, force_x=None):
    corner_a = (in_x, out_y)
    corner_b = (out_x, in_y)
    in_pt = (in_x, in_y)
    out_pt = (out_x, out_y)

    if force_x is not None:
        if _is_close(corner_a[0], force_x) and not _is_close(corner_b[0], force_x):
            return corner_a
        if _is_close(corner_b[0], force_x) and not _is_close(corner_a[0], force_x):
            return corner_b

    at_a = _is_close(dot_x, corner_a[0]) and _is_close(dot_y, corner_a[1])
    at_b = _is_close(dot_x, corner_b[0]) and _is_close(dot_y, corner_b[1])

    # Toggle cleanly between corners on repeat press
    if at_a:
        return corner_b
    if at_b:
        return corner_a

    # Avoid collapsing onto either endpoint if the other corner is free
    if corner_a in (in_pt, out_pt) and corner_b not in (in_pt, out_pt):
        return corner_b
    if corner_b in (in_pt, out_pt) and corner_a not in (in_pt, out_pt):
        return corner_a

    # Otherwise choose based on which axis the dot sits closer to
    if abs(dot_y - in_y) < abs(dot_y - out_y):
        return corner_b
    return corner_a


def PlaceInCorner(dotsToAlign, forceXpos=None):
    dots = [n for n in dotsToAlign if n.Class() == 'Dot']
    if not dots:
        return

    # If multiple dots all feed into the same output node, align them on one horizontal row
    same_dot_out = len(dots) > 1
    last_dot_out = None
    closest_dy = float('inf')
    signed_dy = 0

    if same_dot_out:
        for dot in dots:
            dot_in = dot.input(0)
            dot_out = getOutNode(dot)
            if dot_in is None or dot_out is None:
                same_dot_out = False
                break
            if last_dot_out is None or dot_out == last_dot_out:
                last_dot_out = dot_out
                _, in_cy = _node_center(dot_in)
                _, out_cy = _node_center(dot_out)
                delta = out_cy - in_cy
                if abs(delta) < closest_dy:
                    closest_dy = abs(delta)
                    signed_dy = delta
            else:
                same_dot_out = False
                break

    shared_y = None
    if same_dot_out and last_dot_out is not None and closest_dy < float('inf'):
        _, out_cy = _node_center(last_dot_out)
        offset = closest_dy // 3
        shared_y = out_cy - offset if signed_dy >= 0 else out_cy + offset

    for dot in dots:
        dot_in = dot.input(0)
        dot_out = getOutNode(dot)
        if dot_in is None or dot_out is None:
            continue

        in_cx, in_cy = _node_center(dot_in)
        out_cx, out_cy = _node_center(dot_out)
        dot_cx, dot_cy = _node_center(dot)

        if same_dot_out and shared_y is not None:
            _set_center(dot, in_cx, shared_y)
        else:
            go_x, go_y = _choose_corner(dot_cx, dot_cy, in_cx, in_cy, out_cx, out_cy, forceXpos)
            _set_center(dot, go_x, go_y)


def AlignDots(nodes=None):
    dots_to_align = nuke.selectedNodes() if nodes is None else list(nodes)
    if not dots_to_align:
        return

    force_x = None
    undo = nuke.Undo()
    undo.begin('Align Dots')
    try:
        if len(dots_to_align) == 1 and dots_to_align[0].Class() != 'Dot':
            sel_node = dots_to_align[0]
            sel_cx, sel_cy = _node_center(sel_node)
            dots = []

            connected_inputs = []
            for inp in range(sel_node.inputs()):
                curr_input = sel_node.input(inp)
                if curr_input is not None:
                    connected_inputs.append((inp, curr_input))

            visible_out = _get_visible_outputs(sel_node)

            # Side-stream: single input and single visible output sharing the same vertical line
            side_stream = False
            if len(connected_inputs) == 1 and len(visible_out) == 1:
                in_cx, _ = _node_center(connected_inputs[0][1])
                out_cx, _ = _node_center(visible_out[0])
                if _is_close(in_cx, out_cx):
                    side_stream = True

            if side_stream:
                inp_idx, inp_node = connected_inputs[0]
                out_node = visible_out[0]

                if inp_node.Class() == 'Dot':
                    dot_in = inp_node
                else:
                    dot_in = nuke.nodes.Dot()
                    dot_in.setInput(0, inp_node)
                    sel_node.setInput(inp_idx, dot_in)
                    _set_center(dot_in, sel_cx, _node_center(inp_node)[1])

                if out_node.Class() == 'Dot':
                    dot_out = out_node
                else:
                    dot_out = nuke.nodes.Dot()
                    dot_out.setInput(0, sel_node)
                    for i in range(out_node.inputs()):
                        if out_node.input(i) == sel_node:
                            out_node.setInput(i, dot_out)
                    _set_center(dot_out, sel_cx, _node_center(out_node)[1])

                dots = [dot_in, dot_out]
                force_x = sel_cx
            else:
                # Per-input corner dots for angled pipes (skip already horizontal ones)
                dot_candidates = []
                for inp_idx, inp_node in connected_inputs:
                    _, in_cy = _node_center(inp_node)
                    if not _is_close(in_cy, sel_cy):
                        dot_candidates.append((inp_idx, inp_node))

                # When 2 angled inputs exist and one sits directly above/below, only dot the other
                if len(dot_candidates) == 2:
                    first_aligned = _is_close(_node_center(dot_candidates[0][1])[0], sel_cx)
                    second_aligned = _is_close(_node_center(dot_candidates[1][1])[0], sel_cx)
                    if first_aligned and not second_aligned:
                        dot_candidates = [dot_candidates[1]]
                    elif second_aligned and not first_aligned:
                        dot_candidates = [dot_candidates[0]]

                for inp_idx, inp_node in dot_candidates:
                    if inp_node.Class() == 'Dot':
                        dots.append(inp_node)
                    else:
                        new_dot = nuke.nodes.Dot()
                        new_dot.setInput(0, inp_node)
                        sel_node.setInput(inp_idx, new_dot)
                        _set_center(new_dot, _node_center(inp_node)[0], sel_cy)
                        dots.append(new_dot)

            if dots:
                sel_node['selected'].setValue(False)
                for dot in dots:
                    dot['selected'].setValue(True)
                PlaceInCorner(dots, force_x)
        else:
            PlaceInCorner(dots_to_align)
    finally:
        undo.end()


# autostart (if not imported)
if __name__ == '__main__':
    AlignDots()
