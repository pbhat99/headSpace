#----------------------------------------------------------------------------------------------------------
#
# AUTOMATICALLY GENERATED FILE TO BE USED BY W_HOTBOX
#
# NAME: Hue
#
#----------------------------------------------------------------------------------------------------------

import colorsys

STEP = 1.0 / 12.0

undo = nuke.Undo()
undo.begin("Backdrop Hue")
try:
    for node in nuke.selectedNodes():
        raw = int(node["tile_color"].value()) & 0xFFFFFFFF
        if raw == 0:
            raw = 0x666666FF
        r = ((raw >> 24) & 0xFF) / 255.0
        g = ((raw >> 16) & 0xFF) / 255.0
        b = ((raw >> 8) & 0xFF) / 255.0
        a = (raw & 0xFF) or 0xFF
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        h = (h + STEP) % 1.0
        r, g, b = colorsys.hls_to_rgb(h, l, s)
        packed = (
            (int(round(r * 255)) << 24)
            | (int(round(g * 255)) << 16)
            | (int(round(b * 255)) << 8)
            | a
        )
        node["tile_color"].setValue(packed)
finally:
    undo.end()