#----------------------------------------------------------------------------------------------------------
#
# AUTOMATICALLY GENERATED FILE TO BE USED BY W_HOTBOX
#
# NAME: Bake keys
#
#----------------------------------------------------------------------------------------------------------

"""
Bake expressions and linked knobs on the selected nodes (Nuke / hotbox button).

- Plain links (also with "(frame+n)", "*n", "+n") copy the source curve,
  including tangents, with the offset applied.
- Other expressions are keyed on the source knobs' keyframes first. Extra keys
  are added only where the curve drifts from the original result.
- Expressions with no source keys (sin(frame), noise, ...) get every frame.
- Constant results become plain values.
"""
import re
import nuke

NUM = r"(?:\d+(?:\.\d+)?)"
REF = r"[A-Za-z_]\w*(?:\.\w+)*"
TIME = r"\(\s*frame\s*(?:([+-])\s*(%s))?\s*\)" % NUM

SIMPLE = re.compile(
    r"^\s*(?P<ref>%s)\s*(?:\(\s*frame\s*(?:(?P<ts>[+-])\s*(?P<t>%s))?\s*\))?"
    r"\s*(?:\*\s*(?P<mul>-?%s))?\s*(?:(?P<os>[+-])\s*(?P<off>%s))?\s*$"
    % (REF, NUM, NUM, NUM))
TOKENS = re.compile(r"(?<![\w.$])(%s)(\s*%s)?" % (REF, TIME))


def _parent(node):
    name = node.fullName()
    if "." not in name:
        return nuke.root()
    with nuke.root():
        return nuke.toNode(name.rsplit(".", 1)[0])


def _resolve(node, ref, channel):
    """Turn 'parent.Blur1.size.w' into (node, knob, channel), or None."""
    parts = ref.split(".")
    group, obj, i = _parent(node), node, 0

    if parts[0] == "this":
        i = 1
    elif parts[0] == "root":
        obj, i = nuke.root(), 1
    elif parts[0] == "parent":
        obj, i = group, 1
        while i < len(parts) and parts[i] == "parent":
            obj, i = _parent(obj), i + 1

    while i < len(parts) - 1:
        name = parts[i]
        child = None
        inp = re.match(r"^input(\d*)$", name)
        if inp:
            child = obj.input(int(inp.group(1) or 0))
        elif i == 0:
            child = group.node(name)
        elif isinstance(obj, nuke.Group):
            child = obj.node(name)
        if child is None:
            break
        obj, i = child, i + 1

    if i >= len(parts):
        return None
    knob = obj.knob(parts[i])
    if not isinstance(knob, nuke.Array_Knob):
        return None

    size, rest = knob.arraySize(), parts[i + 1:]
    if not rest:
        return obj, knob, channel if channel < size else 0
    if rest[0].isdigit() and int(rest[0]) < size:
        return obj, knob, int(rest[0])
    for c in range(size):
        if knob.names(c) == rest[0]:
            return obj, knob, c
    return None


def _signed(sign, value):
    return 0.0 if value is None else float(value) * (-1 if sign == "-" else 1)


def _key_data(anim):
    return [(k.x, k.y, k.lslope, k.rslope, k.la, k.ra, k.interpolation)
            for k in anim.keys()]


def _linked_curve(node, knob, c, seen):
    """Exact source keys for a plain link chain, else None."""
    ident = (node.fullName(), knob.name(), c)
    if ident in seen:
        return None
    seen.add(ident)

    anim = knob.animation(c)
    if anim is None:
        return None
    if not knob.hasExpression(c):
        return _key_data(anim) or None

    match = SIMPLE.match(anim.expression())
    if not match:
        return None
    target = _resolve(node, match.group("ref"), c)
    if target is None:
        return None
    keys = _linked_curve(*target, seen=seen)
    if keys is None:
        return None

    shift = _signed(match.group("ts"), match.group("t"))
    mul = float(match.group("mul") or 1)
    off = _signed(match.group("os"), match.group("off"))
    return [(x - shift, y * mul + off, ls * mul, rs * mul, la, ra, interp)
            for x, y, ls, rs, la, ra, interp in keys]


def _source_frames(node, knob, c, shift=0.0, seen=None):
    """Keyframe positions that feed this channel, time offsets included."""
    seen = set() if seen is None else seen
    ident = (node.fullName(), knob.name(), c, shift)
    anim = knob.animation(c)
    if ident in seen or anim is None:
        return set()
    seen.add(ident)

    if not knob.hasExpression(c):
        return {k.x - shift for k in anim.keys()}

    frames = set()
    for m in TOKENS.finditer(anim.expression()):
        ref, offset = m.group(1), _signed(m.group(3), m.group(4))
        if ref == "curve":
            frames |= {k.x - shift - offset for k in anim.keys()}
        elif ref != "frame":
            target = _resolve(node, ref, c)
            if target:
                frames |= _source_frames(*target, shift=shift + offset,
                                         seen=seen)
    return frames


def _make_key(x, y, ls=None, rs=None, la=None, ra=None, interp=None):
    key = nuke.AnimationKey(x, y)
    if interp is not None:
        key.interpolation = interp
        key.lslope, key.rslope, key.la, key.ra = ls, rs, la, ra
    return key


def _plan(node, knob, c, first, last):
    """Record the true values and choose starting keys. Changes nothing."""
    truth = {f: knob.getValueAt(f, c) for f in range(first, last + 1)}
    linked = _linked_curve(node, knob, c, set())
    if linked:
        return knob, c, truth, linked

    frames = {f for f in _source_frames(node, knob, c) if first <= f <= last}
    values = list(truth.values())
    if not frames and max(values) - min(values) < 1e-6:
        return knob, c, truth, None  # constant

    frames = frames | {first, last} if frames else set(truth)
    keys = [(f, knob.getValueAt(f, c)) for f in sorted(frames)]
    return knob, c, truth, keys


def _apply(knob, c, truth, keys, tolerance):
    knob.clearAnimated(c)
    if keys is None:
        knob.setValue(next(iter(truth.values())), c)
        return

    knob.setAnimated(c)
    anim = knob.animation(c)
    anim.clear()
    anim.addKey([_make_key(*k) for k in keys])

    stepped = knob.Class() in ("Boolean_Knob", "Disable_Knob",
                               "Enumeration_Knob", "Int_Knob")
    if stepped:
        anim.changeInterpolation(anim.keys(), nuke.CONSTANT)

    # Add keys at the worst frame of each drifting section until it matches.
    for _ in range(len(truth)):
        worst, run = [], None
        for f in sorted(truth):
            error = abs(anim.evaluate(f) - truth[f])
            if error > tolerance:
                if run is None or error > run[0]:
                    run = (error, f)
            elif run:
                worst.append(run[1])
                run = None
        if run:
            worst.append(run[1])
        if not worst:
            break
        anim.addKey([_make_key(f, truth[f]) for f in worst])
        if stepped:
            anim.changeInterpolation(anim.keys(), nuke.CONSTANT)


def bake_expressions(nodes=None, first=None, last=None, tolerance=0.001):
    nodes = nodes or nuke.selectedNodes()
    if not nodes:
        nuke.message("Select at least one node.")
        return
    first = int(nuke.root().firstFrame() if first is None else first)
    last = int(nuke.root().lastFrame() if last is None else last)

    # Read everything before writing, so links between knobs stay intact.
    plans, failed = [], []
    for node in nodes:
        for knob in node.knobs().values():
            if not isinstance(knob, nuke.Array_Knob):
                continue
            for c in range(knob.arraySize()):
                try:
                    if knob.hasExpression(c):
                        plans.append(_plan(node, knob, c, first, last))
                except Exception as e:
                    failed.append("%s.%s [%d]: %s"
                                  % (node.name(), knob.name(), c, e))

    undo = nuke.Undo()
    undo.begin("Bake expressions")
    try:
        for knob, c, truth, keys in plans:
            try:
                _apply(knob, c, truth, keys, tolerance)
            except Exception as e:
                failed.append("%s.%s [%d]: %s"
                              % (knob.node().name(), knob.name(), c, e))
    finally:
        undo.end()

    if failed:
        nuke.message("Some channels could not be baked:\n" + "\n".join(failed))
    elif not plans:
        nuke.message("No expressions found on the selected nodes.")



for i in nuke.selectedNodes():
    bake_expressions()