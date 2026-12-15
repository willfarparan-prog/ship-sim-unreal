"""The Colony Hotel, 736 Ocean Drive, Miami Beach (Henry Hohauser, 1935).

Its measurements, and where they come from:
  - the footprint, 11.92 m along Ocean Drive by 37.75 m deep, and the height,
    16.1 m to the top of the sign fin: OpenStreetMap way 435587753;
  - the front, scaled from that frontage: a straight-on photograph
    (Wikimedia Commons, "Colony Hotel Miami.jpg") and the Historic American
    Buildings Survey's 1980 east elevation (HABS FLA,13-MIAM,18-1, public
    domain), which also shows the north side;
  - colours and the night look from photographs of today's hotel.
A tall ground floor (lobby and cafe, with a band of keystone cladding at its
top and small windows in it), two floors of rooms, a parapet about 2.8 m high
with a zigzag band, continuous eyebrows that wrap round the front corners, and
the sign fin carrying COLONY on its front and both sides, over the curved
marquee that says HOTEL. Neon: ice-blue tubes round every letter and up the
fin's front edges, a tube under the marquee; blue LED strips on the eyebrows
and along the parapet wash the walls blue at night.
"""
import math

import numpy as np

from kit import Mesh, arc, rounded_rect, stroke_outline
from letters import channel_letter, lay_out

# --- Measurements (m) --------------------------------------------------------------
W = 11.92          # the front, south corner (x = 0) to north (x = W)
D = 37.75          # front wall (y = 0) to the back
TERRACE = 0.45     # the ground floor and front terrace above the sidewalk
G_TOP = 6.0        # the second floor
F2, F3 = 6.0, 9.3  # floor levels
ROOF = 12.6
PARAPET = 14.6     # top of the parapet (front)
FIN_TOP = 16.1
WALL_T = 0.30      # wall thickness: windows sit back this far less the frame
TERRACE_OUT = 4.6  # how far the front terrace comes out toward the sidewalk

# Along the front (x): the bays, from the photograph (scaled to W).
LEFT_WIN = (0.30, 2.66)
LEFT_NARROW = (3.74, 4.30)
FIN = (4.42, 5.98)
RIGHT_NARROW = (6.34, 7.22)
RIGHT_WIN = (8.52, 11.46)
FIN_OUT = 1.40     # how far the fin stands out from the front wall
MARQUEE = (2.30, 8.40, 3.90, 5.30, 1.55)  # x0, x1, z0, z1, how far out

# --- Colours (sRGB) -----------------------------------------------------------------
WHITE = (236, 235, 231)
LAVENDER = (206, 203, 232)     # the recessed panels round the windows
LILAC = (222, 196, 226)        # the fin and the marquee
JADE = (38, 150, 128)          # the eyebrows' edges, the ledges, the coping
NAVY = (58, 62, 140)           # the zigzag band, the stripes
LETTER = (28, 26, 40)          # the channel letters (dark navy, almost black)
FRAME = (236, 236, 232)        # window frames (white enamel)
BRONZE = (78, 70, 62)          # the old steel casements' dark frames
GLASS = (150, 165, 175)
NEON = (120, 200, 255)         # ice blue: what the tubes glow
LED = (22, 64, 255)            # the deeper blue of the wall-wash strips
TERRAZZO = (214, 208, 196)
STONE = (236, 232, 222)        # keystone cladding, painted


def window(m, x0, x1, z0, z1, panes, face="front", y=0.0, frame=FRAME, sill=JADE, deep=WALL_T * 0.6):
    """A ribbon window set back in its opening: glass, a frame round it and
    mullions between `panes` lights, a transom a third down. face: front
    (glass toward -y) or 'south'/'north' side walls (x = 0 or W, glass toward
    -x / +x; x0, x1 are then y positions along the side)."""
    t = 0.05
    # d: out from the glass; the wall's face is at d = deep.
    if face == "front":
        place = lambda u, z, d: (u, y + deep - d, z)
    elif face == "south":
        place = lambda u, z, d: (deep - d, u, z)
    else:
        place = lambda u, z, d: (W - deep + d, u, z)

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
        box(u0, u1, z0, z1, -0.01, 0.0, "Glass", GLASS, float(rng.random()))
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


def front_wall(m):
    """The front wall from the second floor up, with its window openings."""
    holes = []
    for z0, z1 in ((F2 + 0.45, F2 + 2.35), (F3 + 0.35, F3 + 2.25)):
        for x0, x1 in (LEFT_WIN, LEFT_NARROW, RIGHT_NARROW, RIGHT_WIN):
            holes.append(rounded_rect(x0, z0, x1, z1, 0)[::-1])
    outline = [(0, G_TOP), (W, G_TOP), (W, PARAPET), (0, PARAPET)]
    m.slab_y(outline, 0.0, WALL_T, "Stucco", WHITE, 0.25, holes=holes)
    for z0, z1 in ((F2 + 0.45, F2 + 2.35), (F3 + 0.35, F3 + 2.25)):
        window(m, *LEFT_WIN, z0, z1, 4)
        window(m, *LEFT_NARROW, z0, z1, 1)
        window(m, *RIGHT_NARROW, z0, z1, 2)
        window(m, *RIGHT_WIN, z0, z1, 5)
    # Lavender panels between the windows and round the fin (thin skins on the wall).
    for z0, z1 in ((F2, F3), (F3, ROOF)):
        for x0, x1 in ((LEFT_WIN[1], LEFT_NARROW[0]), (LEFT_NARROW[1], FIN[0]), (FIN[1], RIGHT_NARROW[0]),
                       (RIGHT_NARROW[1], RIGHT_WIN[0])):
            m.box((x0 + 0.02, -0.012, z0 + 0.3), (x1 - 0.02, 0.0, z1 - 0.3), "Stucco", LAVENDER, 0.2)


def stripes(m, x0, x1, z0, z1, n, colour=NAVY, face=0.0):
    """Horizontal relief stripes on a panel whose face is at y = face (the
    speed lines beside the fin)."""
    pitch = (z1 - z0) / n
    for i in range(n):
        z = z0 + pitch * (i + 0.25)
        m.box((x0, face - 0.03, z), (x1, face, z + pitch * 0.45), "Stucco", colour, 0.2)


def eyebrow(m, z, out, colour_edge=JADE, wrap=0.9, t=0.16):
    """A cantilevered sunshade the whole width of the front, its front corners
    rounded, wrapping a little way down each side; the edge painted."""
    r = out * 0.95
    plan = rounded_rect(-0.32, -out, W + 0.32, wrap, r, corners=(True, True, False, False))
    m.prism(plan, z - t, z, "Stucco", WHITE, 0.3, smooth=40)
    # The painted edge: a band round the front and the rounded ends.
    edge = rounded_rect(-0.34, -out - 0.02, W + 0.34, wrap, r + 0.02, corners=(True, True, False, False))
    ring = np.asarray(edge, float)
    m.wall_ring(ring, z - t - 0.005, z + 0.005, "Stucco", colour_edge, 0.2, smooth=40)


def ledge(m, z, out=0.22, t=0.10, colour=JADE, x0=-0.05, x1=W + 0.05):
    m.box((x0, -out, z - t), (x1, 0.0, z), "Stucco", colour, 0.2)


def zigzag(m, x0, x1, z, amp=0.16, pitch=0.62, colour=NAVY, w=0.07):
    """The parapet's zigzag in relief, with a straight band under it."""
    pts = []
    n = max(2, int(round((x1 - x0) / pitch)))
    for i in range(n * 2 + 1):
        pts.append((x0 + (x1 - x0) * i / (n * 2), z + (amp if i % 2 else 0)))
    outer, _ = stroke_outline(pts, w)
    m.slab_y(outer, -0.03, 0.0, "Stucco", colour, 0.2)
    m.box((x0, -0.03, z - 0.24), (x1, 0.0, z - 0.19), "Stucco", JADE, 0.2)


def keystone(m, x0, x1, z0, z1, face_y=0.0, out=0.04):
    """Coursed keystone cladding: blocks of random length in courses, joints
    recessed between them."""
    rng = np.random.default_rng(int(x0 * 100 + z0 * 10))
    course = 0.30
    z = z0
    m.box((x0, face_y - 0.005, z0), (x1, face_y, z1), "Stone", (150, 146, 138), 0.8)  # the joints
    while z < z1 - 0.05:
        zt = min(z + course, z1)
        x = x0 - rng.random() * 0.5
        while x < x1:
            L = 0.45 + rng.random() * 0.65
            a, b = max(x, x0), min(x + L, x1)
            if b - a > 0.05:
                depth = out * (0.75 + 0.5 * rng.random())
                m.box((a + 0.012, face_y - depth, z + 0.012), (b - 0.012, face_y, zt - 0.012), "Stone", STONE,
                      0.35 + 0.5 * rng.random())
            x += L
        z = zt


def ground_floor(m):
    """The lobby and cafe front: big windows either side of the doors, the
    keystone band above them with its small windows, the marquee."""
    zt = 3.45  # the top of the shop windows and doors
    # Glass walls of the cafe (set back a little behind slim mullions).
    for x0, x1, panes in ((0.35, 3.70, 3), (7.40, 11.55, 4)):
        window(m, x0, x1, TERRACE + 0.1, zt, panes, y=0.0, frame=BRONZE, sill=None, deep=0.25)
    # The doors and their surround (glazed double doors, a transom over).
    window(m, 4.15, 6.55, TERRACE, zt, 3, frame=BRONZE, sill=None, deep=0.22)
    # Piers between: keystone.
    for x0, x1 in ((0.0, 0.35), (3.70, 4.15), (6.55, 7.40), (11.55, W)):
        keystone(m, x0, x1, TERRACE, zt)
    # The band above, keystone, with small windows in it on the side bays.
    band_holes = []
    keystone_runs = [(0.0, 0.45), (2.55, MARQUEE[0] + 0.3), (MARQUEE[1] - 0.3, 8.65), (11.35, W)]
    for x0, x1 in keystone_runs:
        keystone(m, x0, x1, zt, G_TOP)
    for x0, x1 in ((0.45, 2.55), (8.65, 11.35)):
        keystone(m, x0, x1, zt, 4.25)
        window(m, x0, x1, 4.25, 5.35, 4 if x1 - x0 > 2.4 else 3, sill=None, deep=0.2)
        keystone(m, x0, x1, 5.35, G_TOP)
    # Behind the marquee the band is plain.
    m.box((MARQUEE[0], 0.0, zt), (MARQUEE[1], WALL_T, G_TOP), "Stucco", WHITE, 0.2)
    # A wall behind all of it (so nothing shows through).
    m.box((0, WALL_T, 0), (W, WALL_T + 0.06, G_TOP), "Stucco", WHITE, 0.2, skip=("-z",))
    # The ledge at the second floor and a slim pipe rail on the side bays' ledge.
    ledge(m, G_TOP + 0.04, out=0.30, t=0.12)
    for x0, x1 in ((-0.02, MARQUEE[0] + 0.1), (MARQUEE[1] - 0.1, W + 0.02)):
        m.box((x0, -0.55, 4.05), (x1, 0.0, 4.20), "Stucco", WHITE, 0.3)
        for k in (0.62, 0.98):
            m.tube([(x0 + 0.05, -0.50, 4.20 + k * 0.6), (x1 - 0.05, -0.50, 4.20 + k * 0.6)], 0.022, "Paint", FRAME, 0.35)
        posts = np.linspace(x0 + 0.08, x1 - 0.08, max(2, int((x1 - x0) / 1.2) + 1))
        for x in posts:
            m.tube([(x, -0.50, 4.20), (x, -0.50, 4.20 + 0.6)], 0.02, "Paint", FRAME, 0.35)


def marquee(m):
    x0, x1, z0, z1, out = MARQUEE
    r = 0.62
    plan = rounded_rect(x0, -out, x1, 0.05, r, corners=(True, True, False, False))
    m.prism(plan, z0, z1, "Stucco", LILAC, 0.2, smooth=40)
    # A jade line round its foot, and the tube under its front edge.
    edge = rounded_rect(x0 - 0.015, -out - 0.015, x1 + 0.015, 0.05, r + 0.015, corners=(True, True, False, False))
    m.wall_ring(np.asarray(edge, float), z0 - 0.005, z0 + 0.10, "Stucco", JADE, 0.2, smooth=40)
    m.tube(_front_run(x0 + 0.08, x1 - 0.08, -out + 0.08, r - 0.08, z0 - 0.06), 0.016, "Neon", NEON, 1.0, sides=6)
    # HOTEL across its front.
    sw = 0.17
    word, width = lay_out("HOTEL", sw, gap=0.24, wide=1.02)
    hgt = 1.0
    xs = (x0 + x1) / 2 - width * hgt / 2
    zb = (z0 + z1) / 2 - hgt / 2 + 0.02
    for ox, strokes in word:
        place = lambda u, v, d, ox=ox: (xs + (ox + u) * hgt, -out - d, zb + v * hgt)
        channel_letter(m, strokes, place, 0.10, LETTER, NEON, sw, 0.011)


def _front_run(x0, x1, y_front, r, z):
    """The front edge of a plan with rounded front corners, left end to right end."""
    left = arc(x0 + r, y_front + r, r, 180, 270)
    right = arc(x1 - r, y_front + r, r, 270, 360)
    pts = [(x0, -0.05)] + left + right + [(x1, -0.05)]
    return [(x, y, z) for x, y in pts]


def fin(m):
    """The sign fin: a slab standing out of the front from the marquee to above
    the parapet, COLONY down its front and both sides, neon up its front edges."""
    x0, x1 = FIN
    zb = MARQUEE[3]
    # The slab, with a stepped cap.
    m.box((x0, -FIN_OUT, zb), (x1, WALL_T + 0.2, FIN_TOP - 0.25), "Stucco", LILAC, 0.2)
    m.box((x0 + 0.08, -FIN_OUT + 0.08, FIN_TOP - 0.25), (x1 - 0.08, WALL_T, FIN_TOP), "Stucco", WHITE, 0.2)
    # Ice-blue tubes up both front edges.
    for x in (x0 + 0.02, x1 - 0.02):
        m.tube([(x, -FIN_OUT - 0.02, zb + 0.2), (x, -FIN_OUT - 0.02, FIN_TOP - 0.35)], 0.018, "Neon", NEON, 1.0, sides=6)
    # COLONY down the front and both sides.
    sw = 0.17
    word, _ = lay_out("COLONY", sw, wide=0.98)
    hgt, pitch, top = 1.16, 1.44, FIN_TOP - 0.40
    for i, (_, strokes) in enumerate(word):
        adv = max(max(p[0] for p in line) for line, _ in strokes) + sw / 2
        zl = top - i * pitch - hgt
        # front: letters face -y, u to the right
        cx = (x0 + x1) / 2
        place = lambda u, v, d, adv=adv, zl=zl: (cx + (u - adv / 2) * hgt, -FIN_OUT - d, zl + v * hgt)
        channel_letter(m, strokes, place, 0.11, LETTER, NEON, sw, 0.011)
        # sides: across the fin's depth; read from the front of the building outward
        cy = (-FIN_OUT + 0.0) / 2 - 0.05
        south = lambda u, v, d, adv=adv, zl=zl: (x0 - d, cy - (u - adv / 2) * hgt, zl + v * hgt)
        north = lambda u, v, d, adv=adv, zl=zl: (x1 + d, cy + (u - adv / 2) * hgt, zl + v * hgt)
        channel_letter(m, strokes, south, 0.11, LETTER, NEON, sw, 0.011)
        channel_letter(m, strokes, north, 0.11, LETTER, NEON, sw, 0.011)


def parapet(m):
    """The top: zigzag band, jade coping; the bays' coping steps up beside the fin."""
    zigzag(m, 0.15, FIN[0] - 0.95, PARAPET - 0.85)
    zigzag(m, FIN[1] + 1.10, W - 0.15, PARAPET - 0.85)
    m.box((-0.06, -0.10, PARAPET - 0.12), (W + 0.06, 0.40, PARAPET), "Stucco", JADE, 0.2)
    # Speed-line panels beside the fin, two at each level, standing to the parapet top.
    for x0, x1 in ((FIN[0] - 0.95, FIN[0] - 0.05), (FIN[1] + 0.05, FIN[1] + 1.10)):
        for z0, z1 in ((ROOF + 0.25, PARAPET - 0.25),):
            m.box((x0, -0.10, z0 - 0.1), (x1, 0.0, z1 + 0.35), "Stucco", LAVENDER, 0.2)
            stripes(m, x0 + 0.06, x1 - 0.06, z0, z1 + 0.25, 7, face=-0.10)
    for x0, x1 in ((LEFT_NARROW[0], LEFT_NARROW[1]), (RIGHT_NARROW[0], RIGHT_NARROW[1])):
        stripes(m, x0, x1, F2 + 0.05, F2 + 0.42, 3)
        stripes(m, x0, x1, F3 + 0.02, F3 + 0.32, 2)


def body(m):
    """Side and back walls, roof, the parapet round the rest of the roof."""
    # Side walls with rows of windows (jalousies) every 3.4 m along.
    for side in ("south", "north"):
        x = 0.0 if side == "south" else W
        holes, wins = [], []
        for y in np.arange(3.2, D - 1.5, 3.4):
            for z0, z1 in ((TERRACE + 1.0, TERRACE + 2.4), (F2 + 0.9, F2 + 2.2), (F3 + 0.9, F3 + 2.2)):
                holes.append(rounded_rect(y, z0, y + 1.0, z1, 0)[::-1])
                wins.append((y, y + 1.0, z0, z1))
        # The front corner's wrap-round panes (the ribbon windows turn the corner).
        for z0, z1 in ((F2 + 0.45, F2 + 2.35), (F3 + 0.35, F3 + 2.25)):
            holes.append(rounded_rect(0.06, z0, 0.75, z1, 0)[::-1])
            wins.append((0.06, 0.75, z0, z1))
        outline = [(0, 0), (D, 0), (D, ROOF + 1.0), (0, PARAPET)]
        if side == "south":
            m.slab_x(outline, -0.0, WALL_T, "Stucco", WHITE, 0.45, holes=holes)
        else:
            m.slab_x(outline, W - WALL_T, W, "Stucco", WHITE, 0.45, holes=holes)
        for y0, y1, z0, z1 in wins:
            window(m, y0, y1, z0, z1, 1 if y1 - y0 < 0.9 else 2, face=side, sill=None, deep=0.18)
    # Back wall, roof and its parapet.
    m.box((0, D - WALL_T, 0), (W, D, ROOF + 1.0), "Stucco", WHITE, 0.5, skip=("-z",))
    m.box((WALL_T, WALL_T, ROOF - 0.2), (W - WALL_T, D - WALL_T, ROOF), "Stucco", (190, 188, 182), 0.8, skip=("-z",))
    # A stair and lift house on the roof, toward the back.
    m.box((W / 2 - 1.6, D * 0.45, ROOF), (W / 2 + 1.6, D * 0.45 + 4.0, ROOF + 2.6), "Stucco", WHITE, 0.5, skip=("-z",))


def terrace(m):
    """The front terrace (the cafe now): terrazzo floor a step up from the
    sidewalk, a low keystone wall along its front with a gap at the doors."""
    out = TERRACE_OUT
    m.box((0, -out, 0), (W, 0.0, TERRACE), "Stone", TERRAZZO, 0.15)
    # The foundation down into the ground (the land lies a little under the sidewalk).
    m.box((-0.05, -out - 0.05, -0.8), (W + 0.05, D, 0.0), "Stucco", (176, 172, 164), 0.9, skip=("-z",))
    for x0, x1 in ((0.0, 4.10), (6.60, W)):
        keystone(m, x0, x1, TERRACE, TERRACE + 0.75, face_y=-out, out=0.03)
        m.box((x0, -out, TERRACE), (x1, -out + 0.30, TERRACE + 0.75), "Stucco", WHITE, 0.3)
        m.box((x0 - 0.02, -out - 0.05, TERRACE + 0.75), (x1 + 0.02, -out + 0.35, TERRACE + 0.83), "Stucco", WHITE, 0.2)
    # Two steps up at the doors.
    m.box((4.10, -out - 0.35, 0), (6.60, -out, TERRACE * 0.5), "Stone", TERRAZZO, 0.2)


def lighting(m):
    """The night: LED strips on top of each eyebrow and along the parapet's
    coping (each with a light washing the wall above it), the neon's own glow on
    the fin and marquee, the cafe's warm light under the terrace awnings."""
    for z, h in ((F3 - 0.15 + 0.02, 3.1), (ROOF + 0.02, 2.2)):
        m.box((-0.1, -0.30, z), (W + 0.1, -0.22, z + 0.035), "Neon", LED, 0.5)
        m.light(kind="rect", at=[W / 2, -0.35, z + 0.05], aim=[0, 0.55, 1], width=W, height=0.10,
                colour=list(LED), lumens=1300, reach=h + 2.0, barn=0.2)
    m.box((-0.06, -0.12, PARAPET), (W + 0.06, -0.06, PARAPET + 0.035), "Neon", LED, 0.5)
    m.light(kind="rect", at=[W / 2, -1.6, PARAPET - 3.2], aim=[0, 0.4, 1], width=W, height=0.5,
            colour=list(LED), lumens=900, reach=6.0, barn=0.5)
    # Under the second-floor ledge and the eyebrow over it: the band washed blue.
    m.box((-0.05, -0.30, G_TOP - 0.10), (W + 0.05, -0.24, G_TOP - 0.065), "Neon", LED, 0.5)
    # The neon's spill: the fin's front and sides, the marquee.
    zc = (MARQUEE[3] + FIN_TOP) / 2 + 0.6
    m.light(kind="rect", at=[(FIN[0] + FIN[1]) / 2, -FIN_OUT - 0.9, zc], aim=[0, 1, 0], width=1.6, height=8.0,
            colour=list(LED), lumens=300, reach=9.0, barn=0.0)
    for x, ax in ((FIN[0] - 0.9, 1), (FIN[1] + 0.9, -1)):
        m.light(kind="rect", at=[x, -FIN_OUT / 2, zc], aim=[ax, 0, 0], width=1.4, height=8.0,
                colour=list(LED), lumens=200, reach=4.0, barn=0.0)
    x0, x1, z0, z1, out = MARQUEE
    m.light(kind="rect", at=[(x0 + x1) / 2, -out - 1.2, (z0 + z1) / 2], aim=[0, 1, 0], width=x1 - x0, height=1.4,
            colour=list(LED), lumens=350, reach=6.0, barn=0.0)
    # The cafe: warm light down from under the marquee and the terrace's awnings,
    # and the lobby's glow through its glass.
    for x in (1.8, 5.35, 9.6):
        m.light(kind="point", at=[x, -2.4, 2.9], colour=[255, 176, 110], lumens=300, reach=7.0)
    m.light(kind="rect", at=[5.35, -0.6, 3.6], aim=[0, -0.3, -1], width=4.5, height=0.8,
            colour=[255, 200, 150], lumens=450, reach=6.0, barn=0.3)


# How bright the lit neon is (M_LandmarkNeon's Brightness; the LED strips a third).
NEON_BRIGHTNESS = 9.0


def build():
    m = Mesh()
    body(m)
    front_wall(m)
    ground_floor(m)
    terrace(m)
    # Eyebrows over the windows, ledges under them.
    eyebrow(m, F3 - 0.15, 0.95)
    eyebrow(m, ROOF, 1.05)
    ledge(m, F3 + 0.34, out=0.18, t=0.08, x0=LEFT_WIN[0] - 0.1, x1=RIGHT_WIN[1] + 0.1)
    ledge(m, F2 + 0.44, out=0.18, t=0.08, x0=LEFT_WIN[0] - 0.1, x1=RIGHT_WIN[1] + 0.1)
    parapet(m)
    marquee(m)
    fin(m)
    lighting(m)
    return m


# Where it stands (OpenStreetMap way 435587753, in the game's metres: x east, z
# south): the front's middle, and which way the front looks.
SITE = {
    "front_south": [-1419.65, -1619.48],   # the front's south corner
    "front_north": [-1417.16, -1631.14],   # its north corner
}
