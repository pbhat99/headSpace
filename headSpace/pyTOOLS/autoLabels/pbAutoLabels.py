import os
import nuke


def format_num(value):
    def _fmt(x):
        rounded = round(float(x), 2) + 0.0  # "+ 0.0" normalizes -0.0 to 0.0
        return f"{rounded:.2f}".rstrip("0").rstrip(".")

    if isinstance(value, (list, tuple)):
        return ", ".join(_fmt(x) for x in value)
    return _fmt(value)


def knob_val(node, name, default=None):
    knob = node.knob(name)
    return knob.value() if knob else default


def update_indicators():
    ind = nuke.expression(
        "(keys?1:0)+(has_expression?2:0)+(clones?8:0)+(viewsplit?32:0)"
    )
    if int(nuke.numvalue("maskChannelInput", 0)):
        ind += 4
    if nuke.numvalue("this.mix", 1) < 1:
        ind += 16
    nuke.knob("this.indicators", str(ind))


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

LABEL_BUILDERS = {}


def register_autolabel(*node_classes):
    """Register a builder function: (node) -> list[str] for one or more classes."""
    def decorator(func):
        for cls in node_classes:
            LABEL_BUILDERS[cls] = func
        return func
    return decorator


# ---------------------------------------------------------------------------
# Node-specific label builders
# ---------------------------------------------------------------------------

@register_autolabel(
    "Defocus",
    "Blur",
    "Erode",
    "Dilate",
    "FilterErode",
    "EdgeBlur",
    "Median",
    "ZDefocus2",
    "Sharpen",
    "Soften",
)
def label_filter(node):
    knob_name = "defocus" if node.Class() == "Defocus" else "size"
    lines = [f"{node.name()} [{format_num(knob_val(node, knob_name, 0))}]"]
    channels = knob_val(node, "channels", "rgba")
    if channels != "rgba":
        lines.append(f"({channels})")
    return lines


@register_autolabel("Transform", "CornerPin2D", "Card3D", "MotionBlur2D", "Tracker4")
def label_transform(node):
    cls = node.Class()
    if cls == "Tracker4":
        lines = [f"{node.name()} [{knob_val(node, 'reference_frame')}]"]
        transform = knob_val(node, "transform", "none")
        if transform != "none":
            lines.append(transform)
    else:
        lines = [node.name()]
        if knob_val(node, "invert_matrix") or knob_val(node, "invert"):
            lines.append("[inverted]")

    shutter = knob_val(node, "shutter")
    if shutter is not None and (cls == "MotionBlur2D" or knob_val(node, "motionblur")):
        offset = knob_val(node, "shutteroffset", "")
        lines.append(f"[mb : {offset} ~ {format_num(shutter)}]")
    return lines


@register_autolabel("Mirror2")
def label_mirror(node):
    lines = [node.name()]
    axes = [
        label
        for knob, label in (("flip", "vertical"), ("flop", "horizontal"))
        if knob_val(node, knob)
    ]
    if axes:
        lines.append(f"[{' & '.join(axes)}]")
    return lines


@register_autolabel("Read", "DeepRead", "TimeClip")
def label_read(node):
    lines = [node.name()]
    filepath = knob_val(node, "file")
    if filepath:
        lines.append(os.path.basename(filepath))

    if knob_val(node, "raw"):
        lines.append("[RAW]")
    elif node.knob("colorspace"):
        lines.append(f"[{node['colorspace'].value()}]")

    first = int(knob_val(node, "first", 0))
    last = int(knob_val(node, "last", 0))
    lines.append(f"[{first}-{last}]")
    return lines


@register_autolabel("ScanlineRender")
def label_scanline(node):
    samples = int(knob_val(node, "samples", 0))
    lines = [f"{node.name()} [{samples}]"]
    proj = knob_val(node, "projection_mode", "render camera")
    if proj != "render camera":
        lines.append(f"[{proj}]")
    return lines


@register_autolabel("Remove")
def label_remove(node):
    lines = [f"{node.name()} [{knob_val(node, 'operation', '')}]"]
    for knob in ("channels", "channels2", "channels3", "channels4"):
        val = knob_val(node, knob, "none")
        if val != "none":
            lines.append(f"({val})")
    return lines


# @register_autolabel("Shuffle2")
# def label_shuffle2(node):
#     out_layer = knob_val(node, "out1", "")
#     mappings = knob_val(node, "mappings", [])
#     src_channels, dst_channels, src_layers = [], [], []
#
#     for m in mappings:
#         try:
#             src_layer, src_chan = m[1].split(".")
#             _, dst_chan = m[2].split(".")
#             if src_layer not in src_layers:
#                 src_layers.append(src_layer)
#             if src_layer == "black":
#                 continue
#             src_channels.append(src_chan)
#             dst_channels.append(dst_chan)
#         except (ValueError, IndexError):
#             continue
#
#     src_layer_text = "-".join(src_layers) if src_layers else "?"
#     return [
#         f"{node.name()} [{src_layer_text} -> {out_layer}]",
#         f"{'-'.join(src_channels)} -> {'-'.join(dst_channels)}",
#     ]


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def pbAutoLabel():
    node = nuke.thisNode()
    builder = LABEL_BUILDERS.get(node.Class())
    if builder is None:
        return None

    try:
        lines = builder(node)
    except Exception as exc:
        nuke.tprint(f"pbAutoLabel error on {node.name()}: {exc}")
        return None

    update_indicators()
    user_label = node["label"].evaluate() if node.knob("label") else ""
    if user_label:
        lines.append(user_label)

    return "\n".join(line for line in lines if line).strip()


nuke.addAutolabel(pbAutoLabel)
