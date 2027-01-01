"""The Miami Circle at Brickell Point, 401 Brickell Avenue, Miami: the park on the
south bank of the Miami River's mouth where a ring of basins cut in the limestone
some 2,000 years ago (the Tequesta) was found in 1998. The ring was buried again
in 2003 to keep it; the park over it opened in 2011. As it is today.

Its measurements, and where they come from:
  - the park, its paths, the drive loop by the bridge and the palms along the
    river: OpenStreetMap (the park, way 217385717, 0.87 ha; the riverwalk, ways
    618950093 and 992923009; the shore, way 1167456395; the paths, ways
    992923006/7/8 and 1194505045; the drive, way 491844283; the palms, nodes
    12440436719-31), in the game's metres;
  - the circle: centred on the mapped ring path (way 992923007), which is the
    paved disc's edge, 18.7 m across; its rings measured off the overhead
    photograph "Miami Circle aerial view.JPG" (Wikimedia Commons) scaled by it:
    a ring of tall grass 11.3-14.5 m across, a gravel ring inside it
    8.8-11.3 m across (where the 11.6 m ring of basins lies below: the gravel
    ring marks it), and a disc of the same grass in the middle;
  - the rubble round the disc, the boulder east of it, the rough boulders and
    cut blocks along the walk, the globe lamps and the hedge along the
    neighbour: placed from the Commons photographs ("Miami FL Miami Circle
    pano01", "...01", "...03", "Miami Circle Brickell Point Site", "...aerial
    view with river and tower", "Brickell Point Site 2012-09-15");
  - estimates: the riverwalk's width (the mapped walk line is its inner edge,
    give or take; 5-7 m), the lamps' spacing and height, the hedge, the boulders'
    sizes, the number of dark stones in the gravel ring (24, one per basin, as
    the 24 basins of the ring below; their spacing in the photos is about that).
Pale coral-stone paving laid as crazy paving with a ragged edge of rough oolite,
sage-green muhly grass on bark mulch, pale gravel, mown lawn; grey concrete-paver
riverwalk on a concrete seawall. At night: warm globe lamps along the walk.
"""
import math

import numpy as np

from kit import GROUND, Mesh, arc, stroke_outline

# --- Where it is: the game's metres (x east, z south), from OpenStreetMap ------------
# The model's frame: its origin the park's south-west corner (by Brickell Avenue),
# x east, y north (toward the river), z up from the sidewalk.
OX, OZ = -7279.5, -789.4


def G(x, z):
    """Game metres (x east, z south) to the model's (x east, y north)."""
    return (x - OX, OZ - z)


def Gs(pts):
    return [G(x, z) for x, z in pts]


PARK = Gs([(-7279.5, -789.4), (-7161.5, -788.1), (-7125.2, -837.1), (-7121.5, -839.0), (-7126.8, -845.6),
           (-7135.0, -852.3), (-7142.7, -857.8), (-7146.7, -859.3), (-7151.5, -860.5), (-7155.4, -860.8),
           (-7160.0, -860.8), (-7164.3, -860.1), (-7178.7, -855.5), (-7192.2, -851.8), (-7204.1, -847.9),
           (-7279.5, -844.5)])
# The seawall's top edge, west (the bridge) to the point.
SHORE = Gs([(-7279.5, -844.5), (-7242.0, -846.2), (-7204.1, -847.9), (-7192.2, -851.8), (-7178.7, -855.5),
            (-7164.3, -860.1), (-7160.0, -860.8), (-7155.4, -860.8), (-7151.5, -860.5), (-7146.7, -859.3),
            (-7142.7, -857.8), (-7135.0, -852.3), (-7126.8, -845.6), (-7121.5, -839.0)])
# The riverwalk's mapped line, west to the point (its inner edge, give or take).
WALK_LINE = Gs([(-7279.5, -840.0), (-7276.0, -839.7), (-7270.6, -839.6), (-7265.4, -840.0), (-7260.1, -841.0),
                (-7256.1, -841.9), (-7251.6, -842.3), (-7244.4, -842.3), (-7239.8, -840.3), (-7235.2, -841.8),
                (-7229.7, -842.2), (-7223.1, -840.2), (-7218.0, -839.6), (-7211.1, -840.6), (-7203.3, -843.9),
                (-7197.4, -845.4), (-7191.1, -845.7), (-7184.9, -846.7), (-7178.7, -850.0), (-7171.5, -853.4),
                (-7166.3, -854.4), (-7161.5, -854.8), (-7157.0, -854.6), (-7151.5, -854.1), (-7146.4, -853.0),
                (-7142.9, -851.6), (-7139.6, -850.2), (-7137.5, -848.3), (-7135.1, -845.0), (-7133.3, -841.7),
                (-7129.5, -839.0), (-7125.2, -837.1), (-7123.0, -837.6)])
WALK_IN = 1.2      # the walk's inner edge, this far inland of the mapped line (estimate)
# The other paths (concrete): the loop off the riverwalk by the bridge, the path
# from the circle out to the south-west corner, its two branches.
PATHS = [
    (2.4, Gs([(-7239.8, -840.3), (-7244.7, -836.6), (-7246.9, -831.1), (-7249.4, -827.1), (-7252.2, -825.7),
              (-7255.6, -827.8), (-7259.5, -829.8), (-7261.2, -830.3), (-7264.1, -830.7), (-7266.9, -830.6),
              (-7269.0, -830.2), (-7271.2, -829.4), (-7273.6, -828.2), (-7277.7, -824.7), (-7279.9, -821.2)])),
    (2.2, Gs([(-7191.5, -821.2), (-7194.8, -817.9), (-7199.0, -813.5), (-7205.1, -807.4), (-7209.6, -802.9),
              (-7214.4, -798.7), (-7218.3, -796.6), (-7222.4, -795.6), (-7226.3, -795.4), (-7230.3, -795.7),
              (-7233.8, -796.4), (-7238.0, -798.0), (-7240.5, -799.8), (-7243.0, -801.1), (-7244.8, -801.7),
              (-7249.6, -800.9), (-7252.9, -799.9), (-7256.2, -798.5), (-7258.2, -796.4), (-7259.3, -794.6),
              (-7259.9, -792.9), (-7260.3, -790.9), (-7260.3, -788.4)])),
    (2.0, Gs([(-7252.2, -825.7), (-7250.2, -820.4), (-7249.4, -813.2), (-7248.8, -810.1), (-7247.5, -807.3),
              (-7244.8, -801.7)])),
    (2.0, Gs([(-7248.8, -810.1), (-7253.7, -806.0), (-7258.3, -801.7), (-7256.2, -798.5)])),
]
# The drive loop by the bridge (OSM way 491844283, a service road): pavers.
DRIVE = Gs([(-7273.4, -795.5), (-7264.7, -801.3), (-7257.3, -808.9), (-7253.6, -814.6), (-7253.6, -819.4),
            (-7256.1, -823.5), (-7261.3, -826.2), (-7267.4, -826.3), (-7271.5, -824.9), (-7274.0, -822.1),
            (-7275.3, -817.7), (-7274.8, -801.3)])
DRIVE_W = 4.0      # estimate
DRIVE_IN = Gs([(-7273.5, -789.4), (-7273.4, -795.5)])   # its way in from the service road to the south
# The palms along the river (OSM's mapped trees).
PALMS = Gs([(-7235.1, -835.2), (-7243.4, -826.9), (-7250.2, -835.6), (-7241.4, -842.5), (-7222.1, -843.1),
            (-7217.0, -843.5), (-7213.0, -844.1), (-7191.0, -848.4), (-7186.7, -849.5), (-7182.2, -850.9),
            (-7164.2, -856.7), (-7159.5, -857.1), (-7154.2, -856.9)])

# --- The circle (m) -------------------------------------------------------------------
C = G(-7188.17, -824.57)    # the ring path's centre (way 992923007)
R_DISC = 9.35              # the paved disc (the mapped ring path's mean radius)
R_BED = 7.25               # the grass ring's outside
R_GRAVEL = 5.63            # the gravel ring's outside (the grass ring's inside)
R_INNER = 4.39             # the gravel ring's inside: the middle disc of grass
BASINS = 24                # dark stones in the gravel ring (estimate: one per basin below)
# The rubble of rough oolite round the disc's edge (bearings from east, anticlockwise
# toward north, measured off the overhead photo): two arcs, east and west.
RUBBLE = ((-58, 45), (132, 205))
BOULDER = (11.3, -0.6)     # the big rock east of the disc (from its centre)

W = 158.05         # the park, west to east (its south-west corner to the point)
D = 71.44          # south to north (its south edge to the river at its widest)

# --- Colours (sRGB) -------------------------------------------------------------------
LAWN = (255, 255, 255)         # the scan's own green
CORAL = (236, 228, 208)        # the disc's coral flagstone
OOLITE = (226, 219, 200)       # rough rock: rubble, boulders, blocks
GRAVEL = (214, 208, 194)
BASIN = (88, 88, 86)           # the dark stones in the gravel
MULCH = (120, 86, 58)
PAVERS = (226, 231, 238)       # the riverwalk
CONCRETE = (230, 234, 240)
DRIVE_C = (222, 216, 210)
SEAWALL = (198, 196, 190)
HEDGE = (78, 112, 56)
GRASS_LO = (104, 124, 84)      # muhly grass: sage green at the foot
GRASS_HI = (150, 152, 112)     # tan-green toward the tips (December, past bloom)
POLE = (96, 98, 102)
GLOBE = (255, 236, 205)        # the lamps' globes, warm white lit
WARM = (255, 206, 150)         # the light they give
BRONZE = (112, 84, 52)

Z_LAWN, Z_WALK, Z_DISC = 0.02, 0.06, 0.08


def ground(alpha_name):
    return GROUND[alpha_name]


# --- Shapes ---------------------------------------------------------------------------

def circle(cx, cy, r, n=96):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def ico(subdiv=2):
    """A unit icosphere: (vertices, faces)."""
    t = (1 + 5 ** 0.5) / 2
    v = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
         (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    v = [np.array(p, float) / np.linalg.norm(p) for p in v]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
         (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10),
         (8, 6, 7), (9, 8, 1)]
    for _ in range(subdiv):
        mid = {}

        def m(a, b):
            k = (min(a, b), max(a, b))
            if k not in mid:
                p = v[a] + v[b]
                v.append(p / np.linalg.norm(p))
                mid[k] = len(v) - 1
            return mid[k]
        f = [g for a, b, c in f for g in ((a, m(a, b), m(a, c)), (b, m(b, c), m(a, b)), (c, m(a, c), m(b, c)),
                                          (m(a, b), m(b, c), m(a, c)))]
    return np.array(v), f


SPHERE = ico(2)
LUMP = ico(1)


def rock(m, x, y, sx, sy, sz, rng, yaw=None, colour=OOLITE, sink=0.25):
    """A rough oolite boulder: a lumpy blob sx by sy by sz (m), flat underneath,
    sunk a little into the ground."""
    v, f = LUMP
    yaw = rng.uniform(0, 2 * math.pi) if yaw is None else yaw
    k = rng.normal(size=(3, 3))
    bump = 1 + 0.16 * np.sin(v @ k[0] * 2.3 + k[1, 0]) + 0.10 * np.sin(v @ k[2] * 4.1 + k[1, 1])
    p = v * bump[:, None] * np.array([sx / 2, sy / 2, sz])
    p[:, 2] = np.maximum(p[:, 2], -sink)
    c, s = math.cos(yaw), math.sin(yaw)
    p = np.stack([x + p[:, 0] * c - p[:, 1] * s, y + p[:, 0] * s + p[:, 1] * c, p[:, 2] + Z_LAWN], 1)
    for a, b, cc in f:
        m.tri(p[a], p[b], p[cc], "Ground", colour, ground("rock"))


def block(m, x, y, l, w, h, yaw, rng, colour=OOLITE):
    """A cut block of oolite (a bench): l along yaw, w across, h high, its edges
    a little worn."""
    c, s = math.cos(yaw), math.sin(yaw)
    e = 0.04
    for lo, hi in (((-l / 2, -w / 2, 0), (l / 2, w / 2, h - e)), ((-l / 2 + e, -w / 2 + e, h - e), (l / 2 - e, w / 2 - e, h))):
        corners = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]
        pts = [(x + u * c - v * s, y + u * s + v * c) for u, v in corners]
        m.prism(pts, lo[2] - 0.1 + Z_LAWN, hi[2] + Z_LAWN, "Ground", colour, ground("rock"))


def grass_clump(m, x, y, rng, h=0.85):
    """A clump of muhly grass: fine blades arching out from the crown."""
    n = int(rng.integers(8, 12))
    h *= rng.uniform(0.75, 1.15)
    for i in range(n):
        a = 2 * math.pi * (i + rng.random()) / n
        lean = rng.uniform(0.18, 0.45)
        hh = h * rng.uniform(0.7, 1.05)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        side = np.array([-d[1], d[0], 0.0]) * 0.014
        base = np.array([x, y, Z_DISC - 0.03]) + d * 0.05
        mid = base + d * lean * hh * 0.35 + np.array([0, 0, hh * 0.62])
        tip = base + d * lean * hh * 1.05 + np.array([0, 0, hh * (0.95 - 0.25 * lean)])
        m.quad(base - side, base + side, mid + side * 0.7, mid - side * 0.7, "Fabric", GRASS_LO, 0.9)
        m.tri(mid - side * 0.7, mid + side * 0.7, tip, "Fabric", GRASS_HI, 0.9)


# --- The park -------------------------------------------------------------------------

def lawn(m):
    """The lawn: the whole park, the disc cut out of it."""
    m.prism(PARK, -0.5, Z_LAWN, "Ground", LAWN, ground("lawn"),
            holes=[circle(*C, R_DISC - 0.05, 64)[::-1]], bottom=False)


def riverwalk(m):
    """The riverwalk along the seawall: concrete pavers between the mapped line
    (a little inland of it) and the wall; the wall's concrete cap and face."""
    from kit import offset_polyline
    inner = offset_polyline(WALK_LINE, -WALK_IN)
    outline = SHORE + [tuple(p) for p in inner[::-1]]
    m.prism(outline, -0.2, Z_WALK, "Ground", PAVERS, ground("pavers"), bottom=False)
    cap, _ = stroke_outline(SHORE, 0.55)
    m.prism([tuple(p) for p in cap], -0.2, Z_WALK + 0.07, "Ground", SEAWALL, ground("concrete"), bottom=False)
    # The wall's face down to the water (the cap's outer edge).
    face = [tuple(p) for p in offset_polyline(SHORE, 0.275)]
    for a, b in zip(face[:-1], face[1:]):
        m.quad((*b, -3.0), (*a, -3.0), (*a, Z_WALK + 0.07), (*b, Z_WALK + 0.07), "Ground", SEAWALL, ground("concrete"))
    return inner


def paths(m):
    for w, pts in PATHS:
        outline, _ = stroke_outline(pts, w)
        m.prism([tuple(p) for p in outline], -0.2, Z_WALK - 0.01, "Ground", CONCRETE, ground("concrete"), bottom=False)
    outer, holes = stroke_outline(DRIVE, DRIVE_W, closed=True)
    m.prism([tuple(p) for p in outer], -0.2, Z_WALK - 0.015, "Ground", DRIVE_C, ground("pavers"),
            holes=[[tuple(p) for p in h] for h in holes], bottom=False)
    outline, _ = stroke_outline(DRIVE_IN, DRIVE_W)
    m.prism([tuple(p) for p in outline], -0.2, Z_WALK - 0.016, "Ground", DRIVE_C, ground("pavers"), bottom=False)


def the_circle(m, rng):
    """The disc of coral flagstone with its ragged rubble edge; in it the ring of
    muhly grass, the gravel ring over the basins with a dark stone for each, and
    the middle disc of grass."""
    cx, cy = C
    m.prism(circle(cx, cy, R_DISC, 128), -0.3, Z_DISC, "Ground", CORAL, ground("flagstone"),
            holes=[circle(cx, cy, R_BED, 96)[::-1]], bottom=False)
    m.prism(circle(cx, cy, R_BED, 96), -0.3, Z_DISC - 0.04, "Ground", MULCH, ground("mulch"), bottom=False)
    # The gravel ring, a little proud of the mulch.
    m.prism(circle(cx, cy, R_GRAVEL, 96), Z_DISC - 0.06, Z_DISC - 0.01, "Ground", GRAVEL, ground("rock"),
            holes=[circle(cx, cy, R_INNER, 96)[::-1]], bottom=False)
    for i in range(BASINS):
        a = 2 * math.pi * (i + rng.uniform(-0.2, 0.2)) / BASINS
        r = (R_GRAVEL + R_INNER) / 2 + rng.uniform(-0.15, 0.15)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        ln, wd = rng.uniform(0.22, 0.34), rng.uniform(0.15, 0.22)
        c, s = math.cos(a + 1.3), math.sin(a + 1.3)
        pts = [(x + u * c - v * s, y + u * s + v * c) for u, v in ((-ln / 2, -wd / 2), (ln / 2, -wd / 2), (ln / 2, wd / 2), (-ln / 2, wd / 2))]
        m.prism(pts, Z_DISC - 0.03, Z_DISC + 0.015, "Ground", BASIN, ground("rock"))
    # The grass: the ring and the middle disc, clumps about 0.45 m apart.
    for r0, r1 in ((R_GRAVEL + 0.15, R_BED - 0.12), (0.0, R_INNER - 0.12)):
        r = r0 + 0.22 if r0 > 0 else 0.0
        while r < r1:
            n = max(1, int(2 * math.pi * r / 0.45))
            for k in range(n):
                a = 2 * math.pi * (k + rng.random() * 0.6) / n
                rr = r + rng.uniform(-0.08, 0.08)
                grass_clump(m, cx + rr * math.cos(a), cy + rr * math.sin(a), rng)
            r += 0.45
    # The rubble round the edge: two arcs of rough rocks, a few more strays.
    for a0, a1 in RUBBLE:
        a = a0
        while a < a1:
            # Flat slabs of coral rock lying in the paving's ragged edge, a few standing proud.
            r = R_DISC + rng.uniform(-0.35, 0.5)
            size = rng.uniform(0.4, 0.95)
            high = 0.22 if rng.random() < 0.2 else 0.11
            rock(m, cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)),
                 size * rng.uniform(1.0, 1.5), size, high * rng.uniform(0.8, 1.3), rng, sink=0.1)
            a += math.degrees(size * 0.75 / R_DISC) + rng.uniform(0, 2.5)
    for a, r, s in ((93, 10.0, 0.5), (-70, 10.2, 0.45), (-109, 9.9, 0.5), (60, 11.3, 0.4), (150, 11.6, 0.35),
                    (230, 10.8, 0.4), (-20, 11.8, 0.35), (175, 12.1, 0.3)):
        rock(m, cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)), s * 1.3, s, s * 0.45, rng)
    rock(m, cx + BOULDER[0], cy + BOULDER[1], 1.5, 1.1, 0.75, rng)


def walk_edge(m, inner, rng):
    """Along the walk's inner edge: rough boulders and cut blocks to sit on (as in
    the photographs), globe lamps, palms (OSM), bins."""
    pts = [np.asarray(p, float) for p in inner]
    seg = [np.linalg.norm(b - a) for a, b in zip(pts[:-1], pts[1:])]
    total = sum(seg)

    def at(s, off):
        """The point s metres along the inner edge, off metres inland (+) or onto the walk (-)."""
        for a, b, L in zip(pts[:-1], pts[1:], seg):
            if s <= L:
                t = (b - a) / max(L, 1e-9)
                p = a + t * s
                return p + np.array([t[1], -t[0]]) * off, math.atan2(t[1], t[0])
            s -= L
        return pts[-1], 0.0

    # Seats: a trio of cut blocks, then a rough boulder or two, in turn.
    s, k = 6.0, 0
    while s < total - 6:
        if k % 2 == 0:
            for j in range(3):
                p, yaw = at(s + j * 2.1, 1.0)
                block(m, p[0], p[1], 1.55, 0.62, 0.46, yaw + rng.uniform(-0.05, 0.05), rng)
            s += 6.3
        else:
            p, yaw = at(s, 1.3)
            rock(m, p[0], p[1], rng.uniform(1.3, 1.8), rng.uniform(0.8, 1.0), rng.uniform(0.45, 0.6), rng, yaw=yaw)
            s += 2.2
        s += rng.uniform(9.0, 13.0)
        k += 1
    # Globe lamps on the walk's inner edge, about every 16 m (estimate).
    n = int(total // 16)
    lamps = []
    for i in range(n + 1):
        p, _ = at(3.0 + i * (total - 6.0) / n, -0.6)
        lamps.append(p)
        lamp(m, p[0], p[1])
    # Bins by a few of them.
    for i in (2, 5, 8):
        if i < len(lamps):
            p, yaw = at(3.0 + i * (total - 6.0) / n + 1.2, -0.7)
            m.props.append({"kind": "TrashCanSteel", "at": [float(p[0]), float(p[1]), Z_WALK], "yaw": math.degrees(yaw), "scale": 1.0})
    for i, (x, y) in enumerate(PALMS):
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm", "at": [x, y, -0.25],
                        "yaw": float(rng.uniform(0, 360)), "scale": float(rng.uniform(1.6, 2.1))})


def lamp(m, x, y, h=4.3):
    """A park lamp: a slim grey pole on a round foot, a white globe on top, and
    the warm light it gives at night."""
    m.tube([(x, y, Z_WALK), (x, y, Z_WALK + 0.45)], 0.11, "Paint", POLE, 0.45, sides=12)
    m.tube([(x, y, Z_WALK + 0.45), (x, y, Z_WALK + h - 0.18)], 0.055, "Paint", POLE, 0.45, sides=10)
    m.tube([(x, y, Z_WALK + h - 0.22), (x, y, Z_WALK + h - 0.12)], 0.09, "Paint", POLE, 0.45, sides=10)
    v, f = SPHERE
    p = v * 0.24 + np.array([x, y, Z_WALK + h + 0.08])
    for a, b, c in f:
        m.tri(p[a], p[b], p[c], "Neon", GLOBE, 0.5, na=v[a], nb=v[b], nc=v[c])
    m.light(kind="point", at=[float(x), float(y), Z_WALK + h - 0.2], colour=list(WARM), lumens=500, reach=13.0)


def hedge(m, rng):
    """The clipped hedge along the neighbour (Icon Brickell): its south edge and
    the diagonal to the point, about 1.3 m high (estimate), lumpy on top."""
    runs = [((21.5, 0.2), (117.0, -0.9)), ((118.8, 0.4), (153.0, 46.2))]
    for (x0, y0), (x1, y1) in runs:
        L = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        nx, ny = -uy, ux   # into the park
        s = 0.0
        while s < L:
            step = rng.uniform(1.4, 2.2)
            a = (x0 + ux * s, y0 + uy * s)
            b = (x0 + ux * min(s + step, L), y0 + uy * min(s + step, L))
            h = rng.uniform(1.15, 1.45)
            w = rng.uniform(1.1, 1.3)
            pts = [a, b, (b[0] + nx * w, b[1] + ny * w), (a[0] + nx * w, a[1] + ny * w)]
            m.prism(pts, -0.1, h, "Paint", HEDGE, 0.95, bottom=False)
            s += step


def plaques(m):
    """The interpretive panels: bronze on a block of oolite, tilted to read."""
    for gx, gz, yaw in ((-7203.5, -808.5, 135), (-7178.0, -843.0, 200)):
        x, y = G(gx, gz)
        a = math.radians(yaw)
        c, s = math.cos(a), math.sin(a)
        local = lambda u, v, z: (x + u * c - v * s, y + u * s + v * c, z)
        foot = [local(-0.35, -0.2, 0)[:2], local(0.35, -0.2, 0)[:2], local(0.35, 0.2, 0)[:2], local(-0.35, 0.2, 0)[:2]]
        m.prism(foot, -0.1, 0.75, "Ground", OOLITE, ground("rock"))
        m.quad(local(-0.42, 0.25, 0.80), local(0.42, 0.25, 0.80), local(0.42, -0.22, 1.02), local(-0.42, -0.22, 1.02),
               "Paint", BRONZE, 0.4)
        m.box((x - 0.01, y - 0.01, 0.74), (x + 0.01, y + 0.01, 0.80), "Paint", BRONZE, 0.4)


# How bright the lit globes are (M_LandmarkNeon's Brightness; alpha 0.5 is a third).
NEON_BRIGHTNESS = 9.0


def build():
    rng = np.random.default_rng(1998)   # the year the circle was found
    m = Mesh()
    lawn(m)
    inner = riverwalk(m)
    paths(m)
    the_circle(m, rng)
    walk_edge(m, inner, rng)
    hedge(m, rng)
    plaques(m)
    return m


# Where it stands: the model's x runs east from the park's south-west corner, its y
# north, toward the river (back_hint: a point to the north).
SITE = {
    "front_south": [OX, OZ],
    "front_north": [OX + W, OZ],
    "back_hint": [OX + 60, OZ - 40],
}
# The lot it clears of the city's boxes and trees: the park and the walk.
LOT = [-0.5, -1.5, W + 0.5, D + 0.5]
FOOTPRINT = None   # a park: nothing to draw as a building

# Previews (Tools/landmarks/build.py): over the circle from the south-west, from
# the river, and the walk at night.
_cx, _cy = C
PREVIEWS = {
    "front": dict(eye=(_cx - 26, _cy - 30, 22), at=(_cx, _cy, 0), fov=50, night=False, size=(1400, 900)),
    "threequarter": dict(eye=(_cx + 10, _cy + 70, 6), at=(_cx, _cy - 10, 0), fov=60, night=False, size=(1400, 900)),
    "night": dict(eye=(G(-7140, -856)[0], G(-7140, -856)[1], 1.7), at=(G(-7230, -840)[0], G(-7230, -840)[1], 2.0),
                  fov=60, night=True, size=(1400, 900)),
}
