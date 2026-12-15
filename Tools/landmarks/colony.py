"""The Colony Hotel, 736 Ocean Drive, Miami Beach (Henry Hohauser, 1935), as it is
today (restored, white, sky blue and cobalt).

Its measurements, and where they come from:
  - the footprint, 11.92 m along Ocean Drive by 37.75 m deep, and the height,
    16.1 m to the top of the sign fin: OpenStreetMap way 435587753;
  - the front, measured off two recent straight-on photographs (day and night),
    across from the frontage and up from the height (each photo's own scale on
    each axis): the fin centred, 1.10 m wide; the bays symmetric about it;
    four rows of windows (the shop front, a low row behind pipe rails beside
    the HOTEL sign, two floors of rooms) under a ledge and two eyebrows;
  - the side walls from the Historic American Buildings Survey (HABS
    FLA,13-MIAM,18-1, public domain).
White stucco with sky-blue wall between the eyebrows, cobalt accents (the base
band, the canopy, lines under the eyebrows), navy channel letters. Neon:
white-blue tubes in every letter, blue tubes up the fin's edges, a neon wave
along the parapet; violet-blue LED strips on the ledge, eyebrows and parapet
wash the walls at night.
"""
import math

import numpy as np

from kit import Mesh, arc, rounded_rect, stroke_outline
from letters import channel_letter, lay_out

# --- Measurements (m) --------------------------------------------------------------
W = 11.92          # the front, south corner (x = 0) to north (x = W)
D = 37.75          # front wall (y = 0) to the back
TERRACE = 0.45     # the lobby floor above the sidewalk (three steps)
BASE = 1.05        # the cobalt base band
SHOP = (1.05, 2.85)            # the shop windows (z)
CANOPY = (2.95, 3.10, 1.55)    # the flat canopy over the ground floor: z0, z1, how far out
ROW2 = (3.30, 4.75)            # the low row behind the pipe rails, beside HOTEL
G_TOP = 6.43       # the ledge over it
ROW3 = (6.60, 8.40)
BROW1 = 8.85       # the first eyebrow (its top)
ROW4 = (10.20, 12.00)
BROW2 = 12.50      # the top eyebrow
ROOF = 13.2
PARAPET = 14.9     # top of the parapet (front)
FIN_TOP = 16.1
WALL_T = 0.30      # wall thickness: windows sit back this far less the frame
TERRACE_OUT = 1.05 # the steps out from the front (the sidewalk runs up to the wall)

# Along the front (x), symmetric about the fin.
LEFT_WIN = (0.40, 3.20)
LEFT_NARROW = (4.20, 5.08)
FIN = (5.41, 6.51)
RIGHT_NARROW = (W - 5.08, W - 4.20)
RIGHT_WIN = (W - 3.20, W - 0.40)
FIN_OUT = 1.30     # how far the fin stands out from the front wall
MARQUEE = (3.29, 8.63, 3.95, 5.40, 1.30)  # x0, x1, z0, z1, how far out
DOOR = (5.02, 6.90)

# --- Colours (sRGB) -----------------------------------------------------------------
WHITE = (240, 241, 240)
SKY = (196, 222, 242)          # the wall between the eyebrows
COBALT = (36, 66, 168)         # the base band, the canopy, the lines under the eyebrows
NAVY = (34, 42, 104)           # the door surround
STRIPE = (120, 140, 196)       # the speed lines beside the fin
LETTER = (30, 38, 100)         # the channel letters
FRAME = (238, 238, 236)        # window frames (white enamel)
DARK = (70, 72, 76)            # the shop windows' frames
GLASS = (150, 165, 175)
NEON = (175, 200, 255)         # white-blue: the letters' tubes
FIN_NEON = (60, 100, 255)      # the blue tubes up the fin's edges and the parapet's wave
LED = (88, 70, 255)            # violet-blue: the wall-wash strips
WARM = (255, 196, 140)         # the wall lamps by the doors
PAVING = (168, 162, 150)       # the sidewalk run up to the wall
STEP = (214, 212, 206)


def window(m, x0, x1, z0, z1, panes, face="front", y=0.0, frame=FRAME, sill=WHITE, deep=WALL_T * 0.6):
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
    """The front wall above the ledge: sky blue between the eyebrows, white above,
    with the two rows of room windows."""
    holes = []
    for z0, z1 in (ROW3, ROW4):
        for x0, x1 in (LEFT_WIN, LEFT_NARROW, RIGHT_NARROW, RIGHT_WIN):
            holes.append(rounded_rect(x0, z0, x1, z1, 0)[::-1])
    m.slab_y([(0, G_TOP), (W, G_TOP), (W, BROW2), (0, BROW2)], 0.0, WALL_T, "Stucco", SKY, 0.25, holes=holes)
    m.slab_y([(0, BROW2), (W, BROW2), (W, PARAPET), (0, PARAPET)], 0.0, WALL_T, "Stucco", WHITE, 0.25)
    for z0, z1 in (ROW3, ROW4):
        window(m, *LEFT_WIN, z0, z1, 4)
        window(m, *LEFT_NARROW, z0, z1, 2)
        window(m, *RIGHT_NARROW, z0, z1, 2)
        window(m, *RIGHT_WIN, z0, z1, 4)


def stripes(m, x0, x1, z0, z1, n, colour=STRIPE, face=0.0):
    """Horizontal relief stripes on a panel whose face is at y = face (the
    speed lines beside the fin)."""
    pitch = (z1 - z0) / n
    for i in range(n):
        z = z0 + pitch * (i + 0.25)
        m.box((x0, face - 0.03, z), (x1, face, z + pitch * 0.45), "Stucco", colour, 0.2)


def eyebrow(m, z, out, wrap=0.9, t=0.16):
    """A cantilevered sunshade the whole width of the front, its front corners
    rounded, wrapping a little way down each side; white, a cobalt line along
    the bottom of its edge."""
    r = out * 0.95
    plan = rounded_rect(-0.32, -out, W + 0.32, wrap, r, corners=(True, True, False, False))
    m.prism(plan, z - t, z, "Stucco", WHITE, 0.3, smooth=40)
    edge = rounded_rect(-0.335, -out - 0.015, W + 0.335, wrap, r + 0.015, corners=(True, True, False, False))
    m.wall_ring(np.asarray(edge, float), z - t - 0.005, z - t + 0.045, "Stucco", COBALT, 0.2, smooth=40)


def ledge(m, z, out=0.30, t=0.14):
    """The ledge over the low row: white, its front edge cobalt."""
    m.box((-0.08, -out, z - t), (W + 0.08, 0.0, z), "Stucco", WHITE, 0.25)
    m.box((-0.085, -out - 0.008, z - t), (W + 0.085, -out + 0.02, z - t + 0.045), "Stucco", COBALT, 0.2)


def wave(m, x0, x1, z, amp=0.09, pitch=0.55):
    """The parapet's wave: a white band in relief with a neon tube along it."""
    pts = []
    n = max(2, int(round((x1 - x0) / pitch)))
    for i in range(n * 8 + 1):
        x = x0 + (x1 - x0) * i / (n * 8)
        pts.append((x, z + amp * math.sin(2 * math.pi * (x - x0) / pitch)))
    m.box((x0 - 0.05, -0.05, z - 0.18), (x1 + 0.05, 0.0, z + 0.18), "Stucco", WHITE, 0.2)
    m.tube([(x, -0.08, zz) for x, zz in pts], 0.018, "Neon", FIN_NEON, 1.0, sides=6)


def ground_floor(m):
    """The lobby front: shop windows either side over a cobalt base band, the
    glazed doors centred in a navy surround up three steps, round lamps either
    side, the flat canopy; above it the low row of windows behind pipe rails."""
    # The wall itself, white over the base band.
    holes = [rounded_rect(x0, SHOP[0], x1, SHOP[1], 0)[::-1] for x0, x1 in ((0.40, 3.20), (W - 3.20, W - 0.40))]
    holes.append(rounded_rect(DOOR[0] - 0.14, TERRACE, DOOR[1] + 0.14, SHOP[1] + 0.12, 0)[::-1])
    for x0, x1 in (LEFT_WIN, RIGHT_WIN):
        holes.append(rounded_rect(x0, ROW2[0], x1, ROW2[1], 0)[::-1])
    m.slab_y([(0, 0), (W, 0), (W, G_TOP), (0, G_TOP)], 0.0, WALL_T, "Stucco", WHITE, 0.3, holes=holes)
    for x0, x1 in ((0.0, DOOR[0] - 0.14), (DOOR[1] + 0.14, W)):
        m.box((x0, -0.025, 0.0), (x1, 0.0, BASE), "Stucco", COBALT, 0.35)
    # Shop windows (dark frames) and the low row (white).
    for x0, x1 in ((0.40, 3.20), (W - 3.20, W - 0.40)):
        window(m, x0, x1, *SHOP, 3, frame=DARK, sill=None, deep=0.22)
    for x0, x1 in (LEFT_WIN, RIGHT_WIN):
        window(m, x0, x1, *ROW2, 4, sill=None, deep=0.20)
    # The doors: glass double doors and side lights, a transom; a navy surround.
    window(m, DOOR[0], DOOR[1], TERRACE, SHOP[1], 4, frame=FRAME, sill=None, deep=0.24)
    x0, x1, zt = DOOR[0] - 0.14, DOOR[1] + 0.14, SHOP[1] + 0.12
    for a, b in (((x0, -0.04, 0.0), (x0 + 0.14, 0.02, zt)), ((x1 - 0.14, -0.04, 0.0), (x1, 0.02, zt)),
                 ((x0, -0.04, zt - 0.12), (x1, 0.02, zt))):
        m.box(a, b, "Paint", NAVY, 0.4)
    # The round wall lamps either side of the doors.
    for cx in (3.62, W - 3.62):
        disc = arc(cx, 2.30, 0.19, 0, 360, 32)[:-1]
        m.slab_y(disc, -0.06, 0.0, "Paint", (214, 214, 210), 0.3)
        m.slab_y(arc(cx, 2.30, 0.15, 0, 360, 32)[:-1], -0.075, -0.06, "Neon", WARM, 0.5)
        m.light(kind="point", at=[cx, -0.35, 2.30], colour=list(WARM), lumens=220, reach=4.0)
    # The flat canopy, cobalt, the whole front and a little past it.
    z0, z1, out = CANOPY
    m.box((-1.10, -out, z0), (W + 1.10, 0.0, z1), "Stucco", COBALT, 0.3)
    # The pipe rails before the low row, turning the corners.
    for side in (-1, 1):
        xa = -0.32 if side < 0 else W + 0.32
        xb = MARQUEE[0] - 0.05 if side < 0 else MARQUEE[1] + 0.05
        for z in np.linspace(ROW2[0] + 0.18, ROW2[1] - 0.12, 4):
            path = [(xa, 1.10, z), (xa, -0.18, z)] + [(xa - side * 0.14 * (1 - math.cos(a)), -0.32 + 0.14 * (1 - math.sin(a)), z)
                                                       for a in np.linspace(0.1, math.pi / 2, 5)] + [(xb, -0.32, z)]
            m.tube(path, 0.022, "Paint", FRAME, 0.3)
        for x in (xa, (xa + xb) / 2, xb):
            m.tube([(x, -0.32 if x != xa else -0.18, ROW2[0]), (x, -0.32 if x != xa else -0.18, ROW2[1] - 0.05)], 0.018, "Paint", FRAME, 0.3)
    # The ledge over it.
    ledge(m, G_TOP)


def marquee(m):
    x0, x1, z0, z1, out = MARQUEE
    r = 0.55
    plan = rounded_rect(x0, -out, x1, 0.05, r, corners=(True, True, False, False))
    m.prism(plan, z0, z1, "Stucco", WHITE, 0.2, smooth=40)
    # A cobalt band round its foot, and a tube under its front edge.
    edge = rounded_rect(x0 - 0.015, -out - 0.015, x1 + 0.015, 0.05, r + 0.015, corners=(True, True, False, False))
    m.wall_ring(np.asarray(edge, float), z0 - 0.005, z0 + 0.16, "Stucco", COBALT, 0.2, smooth=40)
    m.tube(_front_run(x0 + 0.08, x1 - 0.08, -out + 0.08, r - 0.08, z0 - 0.05), 0.016, "Neon", FIN_NEON, 1.0, sides=6)
    # HOTEL across its front, nearly the whole width.
    sw = 0.15
    word, width = lay_out("HOTEL", sw, gap=0.20, wide=0.82)
    hgt = min(1.08, (x1 - x0 - 0.42) / width)
    xs = (x0 + x1) / 2 - width * hgt / 2
    zb = (z0 + 0.16 + z1) / 2 - hgt / 2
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
    """The sign fin: a white slab standing out of the front from the marquee to
    above the parapet, COLONY down its front (and both sides), blue tubes up its
    front edges."""
    x0, x1 = FIN
    zb = MARQUEE[3]
    m.box((x0, -FIN_OUT, zb), (x1, WALL_T + 0.2, FIN_TOP - 0.12), "Stucco", WHITE, 0.2)
    m.box((x0 - 0.03, -FIN_OUT - 0.03, FIN_TOP - 0.12), (x1 + 0.03, WALL_T + 0.2, FIN_TOP), "Stucco", WHITE, 0.2)
    for x in (x0 + 0.025, x1 - 0.025):
        m.tube([(x, -FIN_OUT - 0.025, zb + 0.05), (x, -FIN_OUT - 0.025, FIN_TOP - 0.15)], 0.02, "Neon", FIN_NEON, 1.0, sides=6)
    # COLONY: tall narrow letters, 1.12 m high on a 1.70 m pitch, every one
    # between the eyebrows (which meet the fin's sides), each standing 0.18 m
    # proud of the fin so it reads from along the street as well as head on.
    sw = 0.15
    word, _ = lay_out("COLONY", sw, wide=0.62)
    hgt, pitch, top, proud = 1.12, 1.70, 15.42, 0.18
    for i, (_, strokes) in enumerate(word):
        adv = max(max(p[0] for p in line) for line, _ in strokes) + sw / 2
        zl = top - i * pitch - hgt
        cx = (x0 + x1) / 2
        place = lambda u, v, d, adv=adv, zl=zl: (cx + (u - adv / 2) * hgt, -FIN_OUT - d, zl + v * hgt)
        channel_letter(m, strokes, place, proud, LETTER, NEON, sw, 0.012)
        # The sides: as big as the front's, on the part of the fin clear of the eyebrows.
        cy = -FIN_OUT / 2 - 0.05
        south = lambda u, v, d, adv=adv, zl=zl: (x0 - d, cy - (u - adv / 2) * hgt, zl + v * hgt)
        north = lambda u, v, d, adv=adv, zl=zl: (x1 + d, cy + (u - adv / 2) * hgt, zl + v * hgt)
        channel_letter(m, strokes, south, proud, LETTER, NEON, sw, 0.012)
        channel_letter(m, strokes, north, proud, LETTER, NEON, sw, 0.012)


def parapet(m):
    """The top: the neon wave either side, white coping; speed lines beside the
    fin at the parapet and under each narrow window."""
    wave(m, 0.35, LEFT_NARROW[0] - 0.20, PARAPET - 0.38)
    wave(m, RIGHT_NARROW[1] + 0.20, W - 0.35, PARAPET - 0.38)
    m.box((-0.06, -0.10, PARAPET - 0.12), (W + 0.06, 0.40, PARAPET), "Stucco", WHITE, 0.2)
    for x0, x1 in ((LEFT_NARROW[0] - 0.05, FIN[0] - 0.05), (FIN[1] + 0.05, RIGHT_NARROW[1] + 0.05)):
        stripes(m, x0, x1, BROW2 + 0.40, PARAPET - 0.30, 6)
    for x0, x1 in (LEFT_NARROW, RIGHT_NARROW):
        stripes(m, x0 - 0.05, x1 + 0.05, BROW1 + 0.30, ROW4[0] - 0.25, 3)
        stripes(m, x0 - 0.05, x1 + 0.05, MARQUEE[3] + 0.25, G_TOP - 0.18, 2)


def body(m):
    """Side and back walls, roof, a stair house."""
    rows = ((TERRACE + 1.0, TERRACE + 2.3), (ROW2[0] + 0.15, ROW2[1]), (ROW3[0] + 0.2, ROW3[1]), (ROW4[0] + 0.2, ROW4[1]))
    for side in ("south", "north"):
        holes, wins = [], []
        for y in np.arange(3.2, D - 1.5, 3.4):
            for z0, z1 in rows:
                holes.append(rounded_rect(y, z0, y + 1.0, z1, 0)[::-1])
                wins.append((y, y + 1.0, z0, z1))
        outline = [(0, 0), (D, 0), (D, ROOF + 1.0), (0, PARAPET)]
        if side == "south":
            m.slab_x(outline, -0.0, WALL_T, "Stucco", WHITE, 0.45, holes=holes)
        else:
            m.slab_x(outline, W - WALL_T, W, "Stucco", WHITE, 0.45, holes=holes)
        for y0, y1, z0, z1 in wins:
            window(m, y0, y1, z0, z1, 2, face=side, sill=None, deep=0.18)
    m.box((0, D - WALL_T, 0), (W, D, ROOF + 1.0), "Stucco", WHITE, 0.5, skip=("-z",))
    m.box((WALL_T, WALL_T, ROOF - 0.2), (W - WALL_T, D - WALL_T, ROOF), "Stucco", (190, 188, 182), 0.8, skip=("-z",))
    m.box((W / 2 - 1.6, D * 0.45, ROOF), (W / 2 + 1.6, D * 0.45 + 4.0, ROOF + 2.6), "Stucco", WHITE, 0.5, skip=("-z",))
    # A wall behind the ground floor's glass (so nothing shows through).
    m.box((0, WALL_T, 0), (W, WALL_T + 0.06, G_TOP), "Stucco", WHITE, 0.2, skip=("-z",))


def front(m):
    """At the street: the sidewalk run up to the wall, the foundation, three
    steps up to the doors with pipe rails either side."""
    m.box((-1.5, -9.0, 0.0), (W + 1.5, 0.0, 0.04), "Stucco", PAVING, 0.95)
    m.box((-0.05, -0.05, -0.8), (W + 0.05, D, 0.0), "Stucco", (176, 172, 164), 0.9, skip=("-z",))
    x0, x1 = DOOR[0] - 0.40, DOOR[1] + 0.40
    rise = TERRACE / 3
    for i in range(3):
        m.box((x0 + 0.06 * i, -TERRACE_OUT + 0.33 * i, 0.0), (x1 - 0.06 * i, 0.0, rise * (i + 1)), "Stone", STEP, 0.3)
    for x in (x0 + 0.08, x1 - 0.08):
        m.tube([(x, -TERRACE_OUT + 0.05, 0.95), (x, -TERRACE_OUT + 0.70, TERRACE + 0.9), (x, -0.08, TERRACE + 0.9)], 0.022, "Paint", FRAME, 0.3)
        for y, z in ((-TERRACE_OUT + 0.05, 0.04), (-0.08, TERRACE)):
            m.tube([(x, y, z), (x, y, z + 0.92 if y > -0.5 else 0.95)], 0.02, "Paint", FRAME, 0.3)


def lighting(m):
    """The night: violet-blue LED strips along the ledge, on the eyebrows and the
    parapet, each with a light washing the wall above it; the neon's spill on
    the fin and marquee; the canopy's strip and warm light from under it."""
    for z, h in ((G_TOP + 0.02, 2.4), (BROW1 + 0.02, 3.4), (BROW2 + 0.02, 2.4)):
        m.box((-0.1, -0.30, z), (W + 0.1, -0.22, z + 0.035), "Neon", LED, 0.5)
        m.light(kind="rect", at=[W / 2, -0.35, z + 0.05], aim=[0, 0.55, 1], width=W, height=0.10,
                colour=list(LED), lumens=1300, reach=h + 2.0, barn=0.2)
    m.box((-0.06, -0.12, PARAPET), (W + 0.06, -0.06, PARAPET + 0.035), "Neon", LED, 0.5)
    # The canopy's front edge, blue, and warm light down from under it.
    z0, z1, out = CANOPY
    m.box((-1.10, -out - 0.02, z0 + 0.03), (W + 1.10, -out, z1 - 0.03), "Neon", FIN_NEON, 0.5)
    m.light(kind="rect", at=[W / 2, -0.8, z0 - 0.05], aim=[0, 0, -1], width=W, height=1.0,
            colour=[255, 205, 160], lumens=400, reach=4.5, barn=0.3)
    # The cafe's magenta strip under the canopy's front edge, washing the shop
    # front and the base band pink behind the tables.
    m.box((-1.05, -out + 0.06, z0 - 0.03), (W + 1.05, -out + 0.12, z0), "Neon", PINK, 0.5)
    m.light(kind="rect", at=[W / 2, -out + 0.1, z0 - 0.06], aim=[0, 0.45, -1], width=W + 2.0, height=0.1,
            colour=list(PINK), lumens=900, reach=4.0, barn=0.2)
    # The neon's spill: the fin's front and sides, the marquee.
    zc = (MARQUEE[3] + FIN_TOP) / 2 + 0.6
    m.light(kind="rect", at=[(FIN[0] + FIN[1]) / 2, -FIN_OUT - 0.9, zc], aim=[0, 1, 0], width=1.2, height=8.0,
            colour=list(FIN_NEON), lumens=90, reach=9.0, barn=0.0)
    for x, ax in ((FIN[0] - 0.9, 1), (FIN[1] + 0.9, -1)):
        m.light(kind="rect", at=[x, -FIN_OUT / 2, zc], aim=[ax, 0, 0], width=1.2, height=8.0,
                colour=list(FIN_NEON), lumens=200, reach=4.0, barn=0.0)
    x0, x1, z0, z1, out = MARQUEE
    m.light(kind="rect", at=[(x0 + x1) / 2, -out - 1.2, (z0 + z1) / 2], aim=[0, 1, 0], width=x1 - x0, height=1.4,
            colour=list(FIN_NEON), lumens=110, reach=6.0, barn=0.0)


CANVAS = (246, 244, 238)      # the umbrellas: white canvas
BULB = (255, 178, 105)        # incandescent bulbs under them
PINK = (255, 46, 190)         # the cafe's party lights: magenta
PURPLE = (96, 40, 255)        # and violet
# The cafe's umbrellas on the sidewalk, clear of the canopy and the path to the
# steps: x, y, radius.
UMBRELLAS = ((1.85, -3.05, 1.50), (10.05, -3.05, 1.50), (1.85, -6.35, 1.50), (10.05, -6.35, 1.50))


def umbrella(m, cx, cy, r, z, glow=PURPLE):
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
            m.tri(t[2], t[1], t[0], "Fabric", CANVAS, 0.9)
        # The valance: a band hanging from the edge, a shallow scallop at its middle.
        drop, dip = 0.17, 0.05
        m.quad((a[0], a[1], a[2] - drop), (mid_edge[0], mid_edge[1], mid_edge[2] - drop - dip), mid_edge, a, "Fabric", CANVAS, 0.9)
        m.quad((mid_edge[0], mid_edge[1], mid_edge[2] - drop - dip), (b[0], b[1], b[2] - drop), b, mid_edge, "Fabric", CANVAS, 0.9)
        # The rib under the canopy, and three bulbs hung from it.
        under = (rib[i][0], rib[i][1], rim - 0.02)
        m.tube([(cx, cy, peak - 0.30), under], 0.010, "Paint", (210, 208, 200), 0.4, sides=5, caps=False)
        for f in (0.38, 0.62, 0.86):
            px, py = cx + (under[0] - cx) * f, cy + (under[1] - cy) * f
            pz = (peak - 0.30) + (under[2] - (peak - 0.30)) * f - 0.07
            m.tube([(px, py, pz + 0.05), (px, py, pz - 0.02)], 0.022, "Neon", BULB, 1.0, sides=6)
    ring = [(cx + r * 0.93 * math.cos(2 * math.pi * k / 32), cy + r * 0.93 * math.sin(2 * math.pi * k / 32), rim - 0.06)
            for k in range(33)]
    m.tube(ring, 0.014, "Neon", glow, 0.5, sides=5, caps=False)
    m.light(kind="point", at=[cx, cy, rim - 0.45], colour=list(glow), lumens=750, reach=6.0)
    m.light(kind="point", at=[cx, cy, z + 1.2], colour=list(BULB), lumens=180, reach=2.5)


def cafe(m):
    """The hotel's cafe out on the sidewalk: white umbrellas, the game's own
    bistro tables and chairs (Content/Props/BistroSet) two under each, and
    potted palms either side of the steps."""
    z = 0.04  # the paving's top
    for cx, cy, r in UMBRELLAS:
        umbrella(m, cx, cy, r, z, PURPLE if cy > -4.5 else PINK)
        for dx, dy, yaw in ((-0.78, 0.25, 8), (0.80, -0.30, 185)):
            m.props.append({"kind": "BistroSet", "at": [cx + dx, cy + dy, z], "yaw": yaw + (cy * 7) % 20, "scale": 1.0})
    for x in (DOOR[0] - 0.95, DOOR[1] + 0.95):
        m.props.append({"kind": "StonePlanter", "at": [x, -0.75, z], "yaw": 0, "scale": 1.0})
        m.props.append({"kind": "TropicalPlants_17", "at": [x, -0.75, z + 0.62], "yaw": 40 if x < W / 2 else 200, "scale": 0.36})
        # A green spot in each planter, up into the leaves.
        m.light(kind="point", at=[x, -0.95, z + 0.75], colour=[60, 255, 110], lumens=120, reach=1.8)


def street(m):
    """Coconut palms on the sidewalk either side, as in the photographs."""
    for x, y, yaw, scale in ((-3.2, -3.6, 25, 2.1), (15.2, -3.4, 140, 2.2)):
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm", "at": [x, y, -0.25], "yaw": yaw, "scale": scale})


# How bright the lit neon is (M_LandmarkNeon's Brightness; the LED strips a third).
NEON_BRIGHTNESS = 9.0


def build():
    m = Mesh()
    body(m)
    front_wall(m)
    ground_floor(m)
    front(m)
    eyebrow(m, BROW1, 0.95)
    eyebrow(m, BROW2, 1.05)
    parapet(m)
    marquee(m)
    fin(m)
    cafe(m)
    street(m)
    lighting(m)
    return m


# Where it stands (OpenStreetMap way 435587753, in the game's metres: x east, z
# south): the front's middle, and which way the front looks.
SITE = {
    "front_south": [-1419.65, -1619.48],   # the front's south corner
    "front_north": [-1417.16, -1631.14],   # its north corner
}
