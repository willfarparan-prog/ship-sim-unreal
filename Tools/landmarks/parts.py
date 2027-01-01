"""Pieces the landmark buildings share (Tools/landmarks/<name>.py): ribbon
windows set in a wall, and cafe umbrellas with their bulbs and lights."""
import math

import numpy as np

FRAME = (238, 238, 236)        # window frames (white enamel)
WHITE = (240, 241, 240)        # sills
GLASS = (150, 165, 175)
CANVAS = (246, 244, 238)       # white canvas
BULB = (255, 178, 105)         # incandescent bulbs
PURPLE = (96, 40, 255)         # an umbrella's LED ring


def window(m, x0, x1, z0, z1, panes, face="front", y=0.0, frame=FRAME, sill=WHITE, deep=0.18, glass=GLASS):
    """A ribbon window set back in its opening: glass, a frame round it and
    mullions between `panes` lights, a transom a third down. face: front
    (glass toward -y) or 'south'/'north' side walls (x = 0 or W, glass toward
    -x / +x; x0, x1 are then y positions along the side). y: where the wall's
    face is (its y for the front, its x for a side). deep: how far the glass
    sits behind the face; a little under 0 puts it on a wall with no hole."""
    t = 0.05
    # d: out from the glass; the wall's face is at d = deep.
    if face == "front":
        place = lambda u, z, d: (u, y + deep - d, z)
    elif face == "south":
        place = lambda u, z, d: (y + deep - d, u, z)
    else:
        place = lambda u, z, d: (y - deep + d, u, z)

    def box(u0, u1, v0, v1, d0, d1, mat, colour, alpha=0.5):
        a, b = place(u0, v0, d0), place(u1, v1, d1)
        lo = np.minimum(a, b)
        hi = np.maximum(a, b)
        m.box(lo, hi, mat, colour, alpha)

    # The glass, one pane per light, each with its own room light.
    rng = np.random.default_rng(int(x0 * 1000 + z0 * 77 + (0 if face == "front" else 5)))
    for i in range(panes):
        u0 = x0 + (x1 - x0) * i / panes
        u1 = x0 + (x1 - x0) * (i + 1) / panes
        box(u0, u1, z0, z1, -0.01, 0.0, "Glass", glass, float(rng.random()))
    # The frame round it, the mullions and a transom.
    box(x0, x1, z0, z0 + t, 0.0, 0.07, "Paint", frame)
    box(x0, x1, z1 - t, z1, 0.0, 0.07, "Paint", frame)
    box(x0, x0 + t, z0, z1, 0.0, 0.07, "Paint", frame)
    box(x1 - t, x1, z0, z1, 0.0, 0.07, "Paint", frame)
    for i in range(1, panes):
        u = x0 + (x1 - x0) * i / panes
        box(u - t * 0.6, u + t * 0.6, z0, z1, 0.0, 0.06, "Paint", frame)
    zt = z1 - (z1 - z0) * 0.32
    box(x0, x1, zt - t * 0.5, zt + t * 0.5, 0.0, 0.05, "Paint", frame)
    # A sill under it, standing out of the wall.
    if sill:
        box(x0 - 0.04, x1 + 0.04, z0 - 0.07, z0, deep - 0.02, deep + 0.10, "Stucco", sill, 0.2)


def umbrella(m, cx, cy, r, z, glow=PURPLE, canvas=CANVAS, bulb=BULB, lumens=750, trim=None):
    """An octagonal white market umbrella on a pole: the canopy sagging a
    little between its ribs, a scalloped valance, warm bulbs strung under the
    ribs, a coloured LED strip round the inside of the rim; and the light they
    give (for the night): the strip's colour on the canvas above and the tables
    below."""
    ribs = 8
    rim, peak = z + 2.20, z + 2.78
    pole_r = 0.026
    m.tube([(cx, cy, z), (cx, cy, peak + 0.12)], pole_r, "Paint", (232, 230, 224), 0.35, sides=8)
    m.box((cx - 0.22, cy - 0.22, z), (cx + 0.22, cy + 0.22, z + 0.06), "Paint", (40, 40, 42), 0.5)
    m.box((cx - 0.04, cy - 0.04, peak + 0.10), (cx + 0.04, cy + 0.04, peak + 0.20), "Paint", (232, 230, 224), 0.35)
    top = (cx, cy, peak)
    angle = [2 * math.pi * (i + 0.5) / ribs for i in range(ribs)]
    rib = [(cx + r * math.cos(a), cy + r * math.sin(a), rim) for a in angle]
    for i in range(ribs):
        a, b = rib[i], rib[(i + 1) % ribs]
        # A panel: the middle of its edge and of its face sag a little.
        mid_edge = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, rim + 0.03)
        mid_a = ((top[0] + a[0]) / 2, (top[1] + a[1]) / 2, (top[2] + a[2]) / 2)
        mid_b = ((top[0] + b[0]) / 2, (top[1] + b[1]) / 2, (top[2] + b[2]) / 2)
        face = ((top[0] + a[0] + b[0]) / 3, (top[1] + a[1] + b[1]) / 3, (top[2] + a[2] + b[2]) / 3 - 0.04)
        for t in ((top, mid_b, face), (top, face, mid_a), (mid_a, face, a), (face, mid_edge, a),
                  (face, mid_b, mid_edge), (mid_b, b, mid_edge)):
            m.tri(t[2], t[1], t[0], "Fabric", canvas, 0.9)
        # The valance: a band hanging from the edge, a shallow scallop at its middle.
        drop, dip = 0.17, 0.05
        m.quad((a[0], a[1], a[2] - drop), (mid_edge[0], mid_edge[1], mid_edge[2] - drop - dip), mid_edge, a, "Fabric", trim or canvas, 0.9)
        m.quad((mid_edge[0], mid_edge[1], mid_edge[2] - drop - dip), (b[0], b[1], b[2] - drop), b, mid_edge, "Fabric", trim or canvas, 0.9)
        # The rib under the canopy, and three bulbs hung from it.
        under = (rib[i][0], rib[i][1], rim - 0.02)
        m.tube([(cx, cy, peak - 0.30), under], 0.010, "Paint", (210, 208, 200), 0.4, sides=5, caps=False)
        for f in (0.38, 0.62, 0.86):
            px, py = cx + (under[0] - cx) * f, cy + (under[1] - cy) * f
            pz = (peak - 0.30) + (under[2] - (peak - 0.30)) * f - 0.07
            m.tube([(px, py, pz + 0.05), (px, py, pz - 0.02)], 0.022, "Neon", bulb, 1.0, sides=6)
    ring = [(cx + r * 0.93 * math.cos(2 * math.pi * k / 32), cy + r * 0.93 * math.sin(2 * math.pi * k / 32), rim - 0.06)
            for k in range(33)]
    m.tube(ring, 0.014, "Neon", glow, 0.5, sides=5, caps=False)
    m.light(kind="point", at=[cx, cy, rim - 0.45], colour=list(glow), lumens=lumens, reach=6.0)
    m.light(kind="point", at=[cx, cy, z + 1.2], colour=list(bulb), lumens=180, reach=2.5)
