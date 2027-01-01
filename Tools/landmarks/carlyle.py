"""The Carlyle, 1250 Ocean Drive, Miami Beach (Kiehnel & Elliott, 1941), as it is
today.

Its measurements, and where they come from:
  - the footprint: OpenStreetMap way 380861944. The front block on Ocean Drive is
    21.02 m wide and 16.3 m deep. A light court cuts 2.2 m into its south side,
    then a wider back block (27.4 m) runs to 40.4 m along 13th Street;
  - the front: a straight-on photograph (Wikimedia Commons, "The Carlyle Ocean
    Drive.jpg", Gzzz, 2016-07-25), scaled across from the frontage (2.6 cm a
    pixel, which gives the 3.15 m storeys) and placed up from the canopy. The
    ground floor's height (the canopy 4.2 m up) is an estimate from the corner
    view ("Carlyle hotel (South Beach, Florida) 001.jpg"). So are the depths: how
    far the pylons, hoods and eyebrows stand out (a straight-on photo can't show
    them);
  - the night: "The Carlyle (neon sign), Miami Beach, east view up,
    2018-08-21.jpg". White floodlights at the foot of each pylon, the red-pink
    neon "The CARLYLE" on its teal strip.
All white. Three fluted pylons rise through the middle, each under a half-round
hood, with stepped tops and flagpoles. Between them the wall rises 1.3 m above
the wings, with pierced ornamental grilles. The wings have wrap-around corner
windows under eyebrows that round the corners. Half-round eyebrows sit between
the pylons. There is a flat canopy over the porch, and a café under lavender
umbrellas behind the railing with its ring motif.
"""
import math

import numpy as np

import parts
from kit import Mesh, arc, rounded_rect
from letters import channel_letter, lay_out

# --- Measurements (m) --------------------------------------------------------------
W = 21.02          # the front on Ocean Drive, south corner (x = 0) to north (x = W)
D = 40.4           # front wall (y = 0) to the back, along 13th Street
FRONT_D = 16.3     # the front block's depth on the south side
COURT = (16.3, 24.0, 2.2)  # the light court in the south side: y from, to, how far in
BACK_X0 = -6.4     # the back block's south wall
WALL_T = 0.30
XC = W / 2         # the facade is symmetric about the middle pylon

PORCH = 0.45       # the porch (cafe) floor above the sidewalk
PORCH_OUT = 3.4    # how far it comes out
G_TOP = 4.20       # the canopy's top: the ground floor's height (estimate)
CANOPY = (3.94, 4.20, 1.60)  # z0, z1, how far out
F2 = (5.57, 7.01)  # the second floor's windows
EB2 = 7.35         # its eyebrow (top)
F3 = (8.61, 10.05)
EB3 = 10.50
SMALL_GRILLE = (11.08, 11.45)
WING_TOP = 12.65   # the wings' parapet
BIG_GRILLE = (12.18, 13.52)
CENTRE_TOP = 13.95 # the raised wall between the outer pylons
HOOD = (13.39, 13.91)
PIER_TOP = 14.24
BLOCK_TOP = 14.83  # the pylons' stepped tops
POLE_TOP = 18.5    # the flagpoles

PYLONS = (XC - 4.07, XC, XC + 4.07)  # centres, 4.07 m apart
PIER_HW, SHAFT_HW, BLOCK_HW = 0.985, 0.485, 0.405  # half widths
PIER_OUT, SHAFT_OUT, BLOCK_OUT = 0.25, 0.50, 0.40   # how far each stands out (estimates)
HOOD_R = 0.76
INNER = XC - 5.055  # the wings end at the outer pylons' piers: x = INNER (and W - INNER)

# Windows along the front (x), left half; the right half mirrors it.
CORNER_WIN = (0.12, 1.47)          # wraps round the corner: 0.12 to 1.0 along the side too
WING_WIN = (XC - 7.04, XC - 5.20)  # 1.84 m casements
BAY_WIN = (XC - 2.97, XC - 1.13)
GROUND = ((0.6, XC - 5.6), (XC - 4.6, XC - 1.3))  # the cafe's windows
DOOR = (XC - 1.0, XC + 1.0)

# --- Colours (sRGB) -----------------------------------------------------------------
WHITE = (243, 243, 240)
FRAME = (240, 240, 238)
GLASS = (150, 168, 165)         # a little green
RECESS = (74, 76, 80)           # behind the pierced grilles
TEAL = (64, 178, 168)           # the strip under the sign
SIGN = (236, 122, 128)          # the sign's letters by day: coral
NEON_RED = (255, 64, 84)        # and lit
FLOOD = (236, 240, 255)         # the pylons' floodlights
LAVENDER = (180, 172, 224)      # the cafe's umbrellas
WARM = (255, 196, 140)
PAVING = (168, 162, 150)
TERRAZZO = (214, 208, 196)
STEP = (214, 212, 206)


def mirror(span):
    return (W - span[1], W - span[0])


def casement(m, x0, x1, z0, z1, y=0.0, deep=WALL_T * 0.6, cols=4, rows=4):
    """A pair of steel casements, each sash a grid of small panes."""
    parts.window(m, x0, x1, z0, z1, 2, "front", y, FRAME, WHITE, deep, GLASS)
    t = 0.022
    mid = (x0 + x1) / 2
    for a, b in ((x0, mid), (mid, x1)):
        for i in range(1, cols):
            u = a + (b - a) * i / cols
            m.box((u - t / 2, y + deep - 0.02, z0), (u + t / 2, y + deep, z1), "Paint", FRAME, 0.35)
    for j in range(1, rows):
        z = z0 + (z1 - z0) * j / rows
        m.box((x0, y + deep - 0.02, z - t / 2), (x1, y + deep, z + t / 2), "Paint", FRAME, 0.35)


def front_wall(m):
    """The front from the sidewalk up: the wings to their parapet, the middle
    between the outer pylons higher, with every window's opening."""
    outline = [(0, 0), (W, 0), (W, WING_TOP), (W - INNER, WING_TOP), (W - INNER, CENTRE_TOP),
               (INNER, CENTRE_TOP), (INNER, WING_TOP), (0, WING_TOP)]
    holes = []
    for z0, z1 in (F2, F3):
        for span in (CORNER_WIN, WING_WIN, BAY_WIN):
            for x0, x1 in (span, mirror(span)):
                holes.append(rounded_rect(x0, z0, x1, z1, 0)[::-1])
    for span in GROUND:
        for x0, x1 in (span, mirror(span)):
            holes.append(rounded_rect(x0, PORCH + 0.45, x1, 3.55, 0)[::-1])
    holes.append(rounded_rect(DOOR[0], PORCH, DOOR[1], 3.55, 0)[::-1])
    m.slab_y(outline, 0.0, WALL_T, "Stucco", WHITE, 0.25, holes=holes)
    for z0, z1 in (F2, F3):
        for span in (WING_WIN, BAY_WIN):
            for x0, x1 in (span, mirror(span)):
                casement(m, x0, x1, z0, z1)
        # The corner windows: one sash on the front, one round the corner on the side.
        for x0, x1 in (CORNER_WIN, mirror(CORNER_WIN)):
            casement(m, x0, x1, z0, z1, cols=2)
        parts.window(m, 0.12, 1.0, z0, z1, 1, "south", 0.0, FRAME, None, -0.015, GLASS)
        parts.window(m, 0.12, 1.0, z0, z1, 1, "north", W, FRAME, None, -0.015, GLASS)
    # The cafe: tall windows either side of the glazed doors.
    for span in GROUND:
        for x0, x1 in (span, mirror(span)):
            parts.window(m, x0, x1, PORCH + 0.45, 3.55, 3, "front", 0.0, FRAME, None, 0.22, GLASS)
    parts.window(m, DOOR[0], DOOR[1], PORCH, 3.55, 2, "front", 0.0, FRAME, None, 0.24, GLASS)


def pylon(m, px, shaft_from):
    """A pier the height of the front with a fluted shaft standing out of it
    (from shaft_from up: the middle one starts over the sign), a half-round hood
    over the shaft, a fluted block on top and a flagpole."""
    m.box((px - PIER_HW, -PIER_OUT, G_TOP), (px + PIER_HW, 0.0, PIER_TOP), "Stucco", WHITE, 0.25)
    m.box((px - SHAFT_HW, -SHAFT_OUT, shaft_from), (px + SHAFT_HW, -PIER_OUT, HOOD[0]), "Stucco", WHITE, 0.25)
    for i in range(7):
        x = px + (i - 3) * (2 * SHAFT_HW - 0.12) / 6
        m.tube([(x, -SHAFT_OUT, shaft_from), (x, -SHAFT_OUT, HOOD[0])], 0.062, "Stucco", WHITE, 0.25, sides=8,
               caps=shaft_from > G_TOP)
    # The hood: a half dome flaring out from the shaft to a half-round lid.
    layers = 6
    for k in range(layers):
        t0, t1 = k / layers, (k + 1) / layers
        r = SHAFT_HW + (HOOD_R - SHAFT_HW) * math.sin(math.pi / 2 * t1)
        z0 = HOOD[0] + (HOOD[1] - 0.12 - HOOD[0]) * t0
        z1 = HOOD[0] + (HOOD[1] - 0.12 - HOOD[0]) * t1
        m.prism(arc(px, -PIER_OUT, r, 180, 360, 24), z0, z1, "Stucco", WHITE, 0.25, smooth=40)
    m.prism(arc(px, -PIER_OUT, HOOD_R, 180, 360, 24), HOOD[1] - 0.12, HOOD[1], "Stucco", WHITE, 0.25, smooth=40)
    # The stepped, fluted top and its flagpole.
    m.box((px - BLOCK_HW, -BLOCK_OUT, PIER_TOP), (px + BLOCK_HW, 0.3, BLOCK_TOP), "Stucco", WHITE, 0.25)
    for i in range(3):
        x = px + (i - 1) * 0.24
        m.tube([(x, -BLOCK_OUT, PIER_TOP), (x, -BLOCK_OUT, BLOCK_TOP - 0.05)], 0.05, "Stucco", WHITE, 0.25, sides=8)
    m.tube([(px, -0.05, BLOCK_TOP), (px, -0.05, POLE_TOP)], 0.04, "Paint", (200, 200, 198), 0.3, sides=8)
    m.box((px - 0.07, -0.12, POLE_TOP), (px + 0.07, 0.02, POLE_TOP + 0.12), "Paint", (200, 200, 198), 0.3)


def wing_eyebrow(m, z, north, t=0.22, out=1.0, wrap=1.6):
    """A wing's eyebrow: from the pylon round the corner and a little way back."""
    if north:
        plan = rounded_rect(W - INNER, -out, W + out, wrap, out * 0.95, corners=(False, True, False, False))
    else:
        plan = rounded_rect(-out, -out, INNER, wrap, out * 0.95, corners=(True, False, False, False))
    m.prism(plan, z - t, z, "Stucco", WHITE, 0.3, smooth=40)


def bay_eyebrow(m, x0, x1, z, sag=0.6, t=0.2):
    """A half-round eyebrow between two pylons: an arc in plan, standing out sag
    at its middle."""
    c = (x1 - x0) / 2
    R = (c * c + sag * sag) / (2 * sag)
    xm, cy = (x0 + x1) / 2, -sag + R
    a = math.asin(c / R)
    pts = [(xm + R * math.sin(th), cy - R * math.cos(th)) for th in np.linspace(-a, a, 24)]
    plan = pts + [(x1, 0.05), (x0, 0.05)]
    m.prism(plan, z - t, z, "Stucco", WHITE, 0.3, smooth=40)


def ring(m, cx, cz, r, y, tube_r, colour=WHITE, n=20):
    """A ring in the plane of the front (a grille's rosette, the railing's motif)."""
    pts = [(cx + r * math.cos(2 * math.pi * k / n), y, cz + r * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]
    m.tube(pts, tube_r, "Stucco", colour, 0.25, sides=6, caps=False)


def grille(m, xc, z0, z1, w):
    """A pierced ornamental panel: a dark recess behind a frame, a rosette and bars."""
    x0, x1 = xc - w / 2, xc + w / 2
    m.box((x0, -0.006, z0), (x1, 0.0, z1), "Stucco", RECESS, 0.2)
    f = 0.06
    for a, b in (((x0, -0.05, z0), (x1, 0.0, z0 + f)), ((x0, -0.05, z1 - f), (x1, 0.0, z1)),
                 ((x0, -0.05, z0), (x0 + f, 0.0, z1)), ((x1 - f, -0.05, z0), (x1, 0.0, z1))):
        m.box(a, b, "Stucco", WHITE, 0.25)
    zc, h = (z0 + z1) / 2, z1 - z0
    if h > w:  # the big ones between the pylons: a rosette, quarter rings at the corners
        r = w * 0.30
        ring(m, xc, zc, r, -0.03, 0.035)
        ring(m, xc, zc, r * 0.45, -0.03, 0.03)
        for sx in (-1, 1):
            for sz in (-1, 1):
                ring(m, xc + sx * (w / 2 - 0.16), zc + sz * (h / 2 - 0.18), 0.11, -0.03, 0.025)
        m.box((xc - 0.025, -0.04, z0), (xc + 0.025, 0.0, z1), "Stucco", WHITE, 0.25)
        m.box((x0, -0.04, zc - 0.025), (x1, 0.0, zc + 0.025), "Stucco", WHITE, 0.25)
    else:  # the small bands over the windows: a row of little rings
        n = 4
        for i in range(n):
            ring(m, x0 + w * (i + 0.5) / n, zc, min(h, w / n) * 0.32, -0.03, 0.022)


def ornament(m):
    """Eyebrows, grilles, the wings' toothed parapet and its coping."""
    for z in (EB2, EB3):
        wing_eyebrow(m, z, False)
        wing_eyebrow(m, z, True)
        bay_eyebrow(m, PYLONS[0] + PIER_HW, PYLONS[1] - PIER_HW, z)
        bay_eyebrow(m, PYLONS[1] + PIER_HW, PYLONS[2] - PIER_HW, z)
    for xc in ((BAY_WIN[0] + BAY_WIN[1]) / 2, W - (BAY_WIN[0] + BAY_WIN[1]) / 2):
        grille(m, xc, *BIG_GRILLE, 0.92)
    for span in (WING_WIN, BAY_WIN):
        for x0, x1 in (span, mirror(span)):
            grille(m, (x0 + x1) / 2, *SMALL_GRILLE, 0.80)
    # The wings' parapet: a small toothed edge along the top, and the coping.
    for x0, x1 in ((0.0, INNER), (W - INNER, W)):
        m.box((x0 - 0.03, -0.04, WING_TOP - 0.05), (x1 + 0.03, 0.34, WING_TOP), "Stucco", WHITE, 0.3)
        for x in np.arange(x0 + 0.08, x1 - 0.08, 0.22):
            m.box((x, -0.04, WING_TOP), (x + 0.10, 0.10, WING_TOP + 0.08), "Stucco", WHITE, 0.3)
    m.box((INNER, -0.03, CENTRE_TOP - 0.05), (W - INNER, 0.34, CENTRE_TOP), "Stucco", WHITE, 0.3)


def body(m):
    """The rest of the building: the front block, the light court, the wider back
    block, with rows of windows down the sides."""
    plan = [(0, WALL_T), (W, WALL_T), (W, D), (BACK_X0, D), (BACK_X0, COURT[1]), (COURT[2], COURT[1]),
            (COURT[2], COURT[0]), (0, COURT[0])]
    m.prism(plan, 0.0, WING_TOP, "Stucco", WHITE, 0.4, bottom=False)
    rows = ((PORCH + 1.0, 3.3), (F2[0], F2[1]), (F3[0], F3[1]))
    sides = [("south", 0.0, np.arange(2.6, COURT[0] - 1.0, 3.0)), ("north", W, np.arange(2.6, D - 1.5, 3.0)),
             ("south", BACK_X0, np.arange(COURT[1] + 1.4, D - 1.5, 3.0))]
    for face, at, ys in sides:
        for y in ys:
            for z0, z1 in rows:
                parts.window(m, y, y + 1.1, z0, z1, 2, face, at, FRAME, WHITE, -0.015, GLASS)
    # A stair and lift house on the roof, toward the back.
    m.box((XC - 1.8, D * 0.55, WING_TOP), (XC + 1.8, D * 0.55 + 4.2, WING_TOP + 2.6), "Stucco", WHITE, 0.5, skip=("-z",))


def street_level(m):
    """The sidewalk up to the porch, the porch with its ring-motif railing and
    the steps up the middle, the canopy over it, the sign."""
    m.box((BACK_X0 - 0.6, -9.0, 0.0), (W + 1.5, 0.0, 0.04), "Stucco", PAVING, 0.95)
    m.box((BACK_X0 - 0.05, -0.05, -0.8), (W + 0.05, D, 0.0), "Stucco", (176, 172, 164), 0.9, skip=("-z",))
    # The porch.
    m.box((0.0, -PORCH_OUT, 0.0), (W, 0.0, PORCH - 0.02), "Stucco", WHITE, 0.45)
    m.box((0.02, -PORCH_OUT + 0.02, PORCH - 0.02), (W - 0.02, 0.0, PORCH), "Stone", TERRAZZO, 0.15)
    s0, s1 = DOOR[0] - 0.3, DOOR[1] + 0.3
    rise = PORCH / 3
    for i in range(2):
        m.box((s0, -PORCH_OUT - 0.34 * (2 - i), 0.0), (s1, -PORCH_OUT, rise * (i + 1)), "Stone", STEP, 0.3)
    # The railing: posts, a top and a bottom rail and a ring between each pair of posts.
    y = -PORCH_OUT + 0.08
    top = PORCH + 0.9
    for x0, x1 in ((0.05, s0), (s1, W - 0.05)):
        m.box((x0, y - 0.06, PORCH), (x1, y + 0.06, PORCH + 0.10), "Stucco", WHITE, 0.3)
        m.box((x0, y - 0.07, top - 0.10), (x1, y + 0.07, top), "Stucco", WHITE, 0.3)
        posts = np.linspace(x0, x1, max(2, int(round((x1 - x0) / 0.95)) + 1))
        for i, x in enumerate(posts):
            m.box((x - 0.06, y - 0.06, PORCH), (x + 0.06, y + 0.06, top - 0.1), "Stucco", WHITE, 0.3)
            if i:
                ring(m, (x + posts[i - 1]) / 2, (PORCH + 0.1 + top - 0.1) / 2, 0.27, y, 0.03)
    for x in (0.05, W - 0.05):  # the porch's ends
        m.box((x - 0.06, -PORCH_OUT + 0.02, top - 0.10), (x + 0.06, 0.0, top), "Stucco", WHITE, 0.3)
        m.box((x - 0.06, -PORCH_OUT + 0.02, PORCH), (x + 0.06, 0.0, PORCH + 0.10), "Stucco", WHITE, 0.3)
    # The canopy.
    z0, z1, out = CANOPY
    m.box((-0.4, -out, z0), (W + 0.4, 0.0, z1), "Stucco", WHITE, 0.3)
    sign(m)


SIGN_TOP = CANOPY[1] + 0.84  # the middle pylon's shaft starts just over the sign
SIGN_Y = -PIER_OUT - 0.04    # the sign's face: on brackets in front of the middle pier


def sign(m):
    """'The CARLYLE': script 'The' and capitals, red-pink neon (coral by day) on a
    teal strip over the canopy, in front of the middle pier."""
    sw = 0.13
    the, w_the = lay_out("The", sw, gap=0.06, wide=0.70)
    caps, w_caps = lay_out("CARLYLE", sw, gap=0.15, wide=0.74)
    h_the, h_caps, space = 0.66, 0.50, 0.38
    total = w_the * h_the + space + w_caps * h_caps
    xs = XC - total / 2
    zb = CANOPY[1] + 0.10
    m.box((xs - 0.08, SIGN_Y, CANOPY[1] + 0.04), (xs + total + 0.08, 0.0, CANOPY[1] + 0.26), "Paint", TEAL, 0.4)
    for ox, strokes in the:
        place = lambda u, v, d, ox=ox: (xs + (ox + u) * h_the + v * h_the * 0.20, SIGN_Y - d, zb + v * h_the)
        channel_letter(m, strokes, place, 0.05, SIGN, NEON_RED, sw, 0.011)
    xc = xs + w_the * h_the + space
    for ox, strokes in caps:
        place = lambda u, v, d, ox=ox: (xc + (ox + u) * h_caps, SIGN_Y - d, zb + v * h_caps)
        channel_letter(m, strokes, place, 0.05, SIGN, NEON_RED, sw, 0.011)


def cafe(m):
    """The cafe on the porch: lavender umbrellas with warm lamps, the game's
    bistro tables and chairs, planters by the steps."""
    for cx in (2.0, 5.5, W - 5.5, W - 2.0):
        cy = -2.05
        parts.umbrella(m, cx, cy, 1.35, PORCH, WARM, LAVENDER, parts.BULB, lumens=260)
        for dx, dy, yaw in ((-0.72, 0.25, 8), (0.74, -0.28, 185)):
            m.props.append({"kind": "BistroSet", "at": [cx + dx, cy + dy, PORCH], "yaw": yaw + (cx * 7) % 20, "scale": 1.0})
    for x in (DOOR[0] - 0.75, DOOR[1] + 0.75):
        m.props.append({"kind": "StonePlanter", "at": [x, -PORCH_OUT - 0.55, 0.04], "yaw": 0, "scale": 1.0})
        m.props.append({"kind": "TropicalPlants_17", "at": [x, -PORCH_OUT - 0.55, 0.66], "yaw": 40 if x < XC else 200, "scale": 0.36})


def street(m):
    """Coconut palms at the kerb, where the photographs have them."""
    for x, y, yaw, scale in ((4.4, -8.2, 30, 2.2), (16.6, -8.0, 150, 2.3)):
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm", "at": [x, y, -0.25], "yaw": yaw, "scale": scale})


def lighting(m):
    """The night (the 2018 photograph): a white floodlight on the canopy at the
    foot of each pylon, washing it to the top; a softer white over the wings;
    the sign's red spill; warm light under the canopy and the umbrellas."""
    for px in PYLONS:
        m.box((px - 0.35, -0.80, G_TOP), (px + 0.35, -0.64, G_TOP + 0.07), "Neon", FLOOD, 0.5)
        m.light(kind="rect", at=[px, -0.85, G_TOP + 0.12], aim=[0, 0.16, 1], width=1.0, height=0.1,
                colour=list(FLOOD), lumens=110, reach=11.0, barn=0.15)
    m.light(kind="rect", at=[XC, -1.4, G_TOP + 0.1], aim=[0, 0.35, 1], width=W, height=0.1,
            colour=[225, 230, 245], lumens=40, reach=9.0, barn=0.3)
    m.light(kind="rect", at=[XC, -0.9, CANOPY[1] + 0.4], aim=[0, 1, 0], width=4.8, height=0.6,
            colour=list(NEON_RED), lumens=120, reach=4.0, barn=0.0)
    m.light(kind="rect", at=[XC, -0.8, CANOPY[0] - 0.05], aim=[0, 0, -1], width=W, height=1.0,
            colour=[255, 205, 160], lumens=260, reach=4.5, barn=0.3)


# How bright the lit neon is (M_LandmarkNeon's Brightness).
NEON_BRIGHTNESS = 9.0


def build():
    m = Mesh()
    body(m)
    front_wall(m)
    for px in PYLONS:
        pylon(m, px, SIGN_TOP if px == XC else G_TOP)
    ornament(m)
    street_level(m)
    cafe(m)
    street(m)
    lighting(m)
    return m


# Its lot (model frame), cleared of the city's boxes and trees: the back block is
# wider than the front. Its footprint, for the chart and the plants.
LOT = [BACK_X0 - 0.6, -9.0, W + 1.5, D + 1.0]
FOOTPRINT = [BACK_X0, -PORCH_OUT - 0.7, W, D]
TERRACE_OUT = PORCH_OUT + 0.7

# Where it stands (OpenStreetMap way 380861944, in the game's metres: x east, z
# south): the front's corners on Ocean Drive.
SITE = {
    "front_south": [-1276.22, -2317.51],
    "front_north": [-1273.22, -2338.31],
}
