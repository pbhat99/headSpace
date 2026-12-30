#----------------------------------------------------------------------------------------------------------
#
# AUTOMATICALLY GENERATED FILE TO BE USED BY W_HOTBOX
#
# NAME: Bevel
#
#----------------------------------------------------------------------------------------------------------

BEVEL_SIZE = 222
AXIS_TOL = 2.0


def _size(node, fallback_w=12, fallback_h=12):
    w = node.screenWidth() or fallback_w
    h = node.screenHeight() or fallback_h
    return float(w), float(h)


def _center(node, fallback_w=12, fallback_h=12):
    w, h = _size(node, fallback_w, fallback_h)
    return node.xpos() + w / 2.0, node.ypos() + h / 2.0


def _set_center(node, cx, cy, fallback_w=12, fallback_h=12):
    w, h = _size(node, fallback_w, fallback_h)
    node.setXYpos(int(round(cx - w / 2.0)), int(round(cy - h / 2.0)))


def _axis_of_leg(p_from, p_to):
    """Return ('H'|'V', unit_vec, length) if leg is axis-aligned within AXIS_TOL, else (None, None, length)."""
    dx = p_to[0] - p_from[0]
    dy = p_to[1] - p_from[1]
    length = (dx * dx + dy * dy) ** 0.5
    if length < 1e-6:
        return None, None, 0.0
    if abs(dy) <= AXIS_TOL and abs(dx) > AXIS_TOL:
        return "H", (1.0 if dx > 0 else -1.0, 0.0), abs(dx)
    if abs(dx) <= AXIS_TOL and abs(dy) > AXIS_TOL:
        return "V", (0.0, 1.0 if dy > 0 else -1.0), abs(dy)
    return None, None, length


def _outputs_of(node):
    outputs = []
    for dep in node.dependent(nuke.INPUTS | nuke.HIDDEN_INPUTS):
        for idx in range(dep.inputs()):
            if dep.input(idx) == node:
                outputs.append((dep, idx))
    return outputs


def _bevel_corner_dot(dot):
    inp = dot.input(0)
    outputs = _outputs_of(dot)
    if inp is None or not outputs:
        print(f"bevel: '{dot.name()}' needs both an input and output.")
        return []

    dw, dh = _size(dot)
    c = _center(dot, dw, dh)
    p_in = _center(inp)
    axis_in, u_in, len_in = _axis_of_leg(c, p_in)
    if axis_in is None:
        print(f"bevel: '{dot.name()}' input line is not perpendicular.")
        return []

    # Pick the output leg that forms a 90-degree corner with the input leg
    chosen_out = None
    for dep, _ in outputs:
        p_out = _center(dep)
        axis_out, u_out, len_out = _axis_of_leg(c, p_out)
        if axis_out is not None and axis_out != axis_in:
            chosen_out = (u_out, len_out)
            break

    if chosen_out is None:
        print(f"bevel: '{dot.name()}' is not a perpendicular corner.")
        return []

    u_out, len_out = chosen_out
    max_bevel = min(len_in, len_out) - 10.0
    if max_bevel < 2.0:
        print(f"bevel: '{dot.name()}' legs are too short to bevel.")
        return []
    bevel = min(float(BEVEL_SIZE), max_bevel)

    new_dot = nuke.nodes.Dot()
    if dot.knob("tile_color") is not None and new_dot.knob("tile_color") is not None:
        new_dot["tile_color"].setValue(dot["tile_color"].value())

    p1 = (c[0] + u_in[0] * bevel, c[1] + u_in[1] * bevel)
    p2 = (c[0] + u_out[0] * bevel, c[1] + u_out[1] * bevel)

    _set_center(dot, p1[0], p1[1], dw, dh)
    _set_center(new_dot, p2[0], p2[1], dw, dh)

    new_dot.setInput(0, dot)
    for dep, idx in outputs:
        dep.setInput(idx, new_dot)

    return [dot, new_dot]


def _in_between(val, a, b):
    lo, hi = (a, b) if a <= b else (b, a)
    return lo <= val <= hi


def _align_two_dots_45(d1, d2):
    """Move one of two connected Dots along its existing H/V line so the segment between them is 45 degrees."""
    w1, h1 = _size(d1)
    w2, h2 = _size(d2)
    c1 = _center(d1, w1, h1)
    c2 = _center(d2, w2, h2)
    dx = c2[0] - c1[0]
    dy = c2[1] - c1[1]
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return False
    if abs(abs(dx) - abs(dy)) <= 0.5:
        return True  # already 45 degrees

    candidates = []

    # Candidate moving d1 along its upstream leg
    inp1 = d1.input(0)
    if inp1 is not None:
        p_in = _center(inp1)
        ax1, _, _ = _axis_of_leg(p_in, c1)
        if ax1 == "H":
            sign_x = 1.0 if dx >= 0 else -1.0
            nx = c2[0] - sign_x * abs(dy)
            dist = abs(nx - c1[0])
            fits = _in_between(nx, p_in[0], c2[0])
            candidates.append((not fits, dist, d1, nx, c1[1], w1, h1))
        elif ax1 == "V":
            sign_y = 1.0 if dy >= 0 else -1.0
            ny = c2[1] - sign_y * abs(dx)
            dist = abs(ny - c1[1])
            fits = _in_between(ny, p_in[1], c2[1])
            candidates.append((not fits, dist, d1, c1[0], ny, w1, h1))

    # Candidate moving d2 along its downstream leg
    outs2 = _outputs_of(d2)
    for dep, _ in outs2:
        p_out = _center(dep)
        ax2, _, _ = _axis_of_leg(c2, p_out)
        if ax2 == "H":
            sign_x = 1.0 if dx >= 0 else -1.0
            nx = c1[0] + sign_x * abs(dy)
            dist = abs(nx - c2[0])
            fits = _in_between(nx, c1[0], p_out[0])
            candidates.append((not fits, dist, d2, nx, c2[1], w2, h2))
            break
        elif ax2 == "V":
            sign_y = 1.0 if dy >= 0 else -1.0
            ny = c1[1] + sign_y * abs(dx)
            dist = abs(ny - c2[1])
            fits = _in_between(ny, c1[1], p_out[1])
            candidates.append((not fits, dist, d2, c2[0], ny, w2, h2))
            break

    if not candidates:
        print("bevel: could not find an axis-aligned line to slide either Dot along.")
        return False

    # Prefer moves staying between neighbor & opposite Dot, then smallest displacement
    candidates.sort(key=lambda item: (item[0], item[1]))
    _, _, node, nx, ny, nw, nh = candidates[0]
    _set_center(node, nx, ny, nw, nh)
    return True


def bevel_dots():
    dots = nuke.selectedNodes("Dot")
    if not dots:
        return

    undo = nuke.Undo()
    undo.begin("Bevel Dot")
    try:
        if len(dots) == 2:
            a, b = dots
            if b.input(0) == a:
                _align_two_dots_45(a, b)
                return
            if a.input(0) == b:
                _align_two_dots_45(b, a)
                return

        result = []
        for dot in dots:
            created = _bevel_corner_dot(dot)
            result.extend(created if created else [dot])

        for node in nuke.selectedNodes():
            node.setSelected(False)
        for node in result:
            node.setSelected(True)
    finally:
        undo.end()


bevel_dots()