"""The Beacon Hotel, 720 Ocean Drive, Miami Beach (Harry O. Nelson, 1936), as it is
today: white, its pylons edged in blue neon.

Its measurements, and where they come from:
  - the site: OpenStreetMap way 380861901. Five storeys, a rectangle 20.67 m
    along Ocean Drive by 40.2 m deep. The photographs show that the hotel's tower
    is the south 12.3 m of it. The rest, to the north, is a low two-storey building
    next door, built here as a plain block;
  - the front: the straight-on HABS photograph (FLA,13-MIAM,12-1, "Entrance,
    detail showing neon signs") for the widths of the middle bay, its pylons and
    the strips of circles and diamonds, scaled from the 3.0 m storeys. The wings
    and every height come from a 2023 photograph ("Miami Beach - Hotels along
    Ocean Drive (2023).jpg"), which is near enough to straight-on: the sign,
    the panels, the canopy, the windows, the crown and the parapet. How far
    things stand out is an estimate;
  - the night: "Beacon Hotel at Night.jpg". White neon up the pylons, blue
    neon on the middle bay's edges and round its five-arched crown, with a blue
    wash in the bay; cyan neon round the half-round bowls on the wings; the
    letters lit white; warm lights under the canopy and along the porch.
Symmetric about the middle bay. From the middle out on each side: the recessed
bay, a pylon, a pilaster with two neon lines, a strip of circles and diamonds,
then a wing one window wide. The first floor is a frieze with the sign and four
fountain panels. A porch runs under a white canvas canopy.
"""
import math

import numpy as np

import parts
from kit import Mesh, arc
from letters import channel_letter, lay_out

# --- Measurements (m) --------------------------------------------------------------
W = 12.3           # the hotel's front (the tower), south corner (x = 0) to north
SITE_W = 20.67     # OSM's front: the hotel plus the low building north of it
D = 40.2           # front to back (OSM)
XC = W / 2
WALL_T = 0.30
PITCH = 3.0        # the storeys

PORCH = 0.80       # the porch's floor (five risers up from the sidewalk)
PORCH_OUT = 3.2    # how far it comes out in front of the piers
LOGGIA = 2.0       # the ground floor's glass wall, behind the piers
CANOPY = (3.55, 4.0, 3.3)  # front edge's bottom, top at the wall, how far out
FRIEZE = (4.0, 6.2)        # the first floor's windowless frieze
PANEL = (4.40, 5.37)       # the fountain panels' bottom and top
ROWS = ((7.75, 9.30), (10.80, 12.35), (13.80, 15.35))  # the windows on floors 2 to 4
CROWN = (15.8, 17.0)       # the middle bay's five arches
TOP = 18.0                 # the parapet
PIL_TOP = 17.45            # the pilasters' and strips' stepped tops
CAP = (17.0, 17.9)         # the pylons' chevron capitals
BODY_TOP = 17.0            # the rest of the building
POLE_TOP = 21.5

# Across the front, from the middle out (HABS, 3.0 m storeys = 155 px).
BAY_HW = 1.30      # half the middle bay
PYLON = 1.06       # each pylon
PILASTER = 0.77    # the pilasters with two neon lines
STRIP = 0.77       # the strips of circles and diamonds
WING = XC - BAY_HW - PYLON - PILASTER - STRIP  # 2.25: a window fills 63% of it (2023)
# How far each stands out from the wings' face (y = 0; estimates).
BAY_Y, PYLON_Y, PIL_Y, STRIP_Y = 0.25, -0.35, -0.20, 0.08
WIN_W = 1.40       # the wing windows (a pair of casements), 0.55 m in from the strip
WIN_IN = 0.55
BAY_WIN = 0.72     # the middle bay's narrow windows, 0.15 m in from its edges

# --- Colours (sRGB) -----------------------------------------------------------------
WHITE = (242, 242, 239)
SHADE = (226, 226, 222)       # the speed lines' and reliefs' faces
COBALT = (30, 62, 200)        # the channels behind the neon, by day
FRAME = (236, 236, 234)
GLASS = (110, 122, 128)
SAND = (206, 186, 138)        # the fountain panels
SILVER = (168, 171, 176)      # the sign's letters: brushed aluminium
NEON_WHITE = (215, 228, 255)
NEON_BLUE = (40, 110, 255)
NEON_CYAN = (40, 200, 255)
WARM = (255, 196, 140)
BULB = (255, 178, 105)
CANVAS = (246, 245, 240)
UMBRELLA = (36, 84, 196)      # the cafe's umbrellas
PAVING = (168, 162, 150)
TERRAZZO = (214, 208, 196)
STEP = (214, 212, 206)


def sym(x0, x1):
    """A span on the left and its mirror on the right."""
    return ((x0, x1), (W - x1, W - x0))


# Where each element is, left half (x from the south corner).
X_STRIP = (WING, WING + STRIP)
X_PIL = (X_STRIP[1], X_STRIP[1] + PILASTER)
X_PYLON = (X_PIL[1], X_PIL[1] + PYLON)
X_BAY = (XC - BAY_HW, XC + BAY_HW)


def speed_lines(m, x0, x1, z_top, y, n=4):
    """Raised horizontal bands under a window, the width of the wall they're on."""
    for i in range(n):
        z1 = z_top - 0.08 - i * 0.25
        m.box((x0, y - 0.045, z1 - 0.12), (x1, y, z1), "Stucco", SHADE, 0.3)


def casement(m, x0, x1, z0, z1, y):
    parts.window(m, x0, x1, z0, z1, 2, "front", y, FRAME, WHITE, WALL_T * 0.6, GLASS)


def wings(m):
    """The two wings: the wall to the parapet, a window a floor with speed lines
    under it, a fountain panel on the frieze, a half-round bowl at the top."""
    for x0, x1 in sym(0.0, WING):
        holes = []
        inner = x1 if x0 == 0 else x0
        wx = (inner - WIN_IN - WIN_W, inner - WIN_IN) if x0 == 0 else (inner + WIN_IN, inner + WIN_IN + WIN_W)
        for z0, z1 in ROWS:
            holes.append([(wx[0], z0), (wx[0], z1), (wx[1], z1), (wx[1], z0)])
        m.slab_y([(x0, FRIEZE[0]), (x1, FRIEZE[0]), (x1, TOP), (x0, TOP)], 0.0, WALL_T, "Stucco", WHITE, 0.25, holes=holes)
        for z0, z1 in ROWS:
            casement(m, wx[0], wx[1], z0, z1, 0.0)
            speed_lines(m, x0, x1, z0 - 0.05, 0.0)
        panel(m, (x0 + x1) / 2, 1.50, 2)
        bowl(m, (x0 + x1) / 2)
    # The corner windows on the sides, by the front.
    for face, at in (("south", 0.0), ("north", W)):
        for z0, z1 in ((4.75, 6.0),) + ROWS:
            parts.window(m, 0.9, 1.9, z0, z1, 2, face, at, FRAME, WHITE, -0.015, GLASS)


def panel(m, xc, w, motifs):
    """A fountain panel: a sand-coloured relief of stylised fountains ('II')."""
    z0, z1 = PANEL
    m.box((xc - w / 2, -0.05, z0), (xc + w / 2, 0.0, z1), "Stucco", SAND, 0.35)
    for i in range(motifs):
        cx = xc - w / 2 + w * (i + 0.5) / motifs
        m.box((cx - 0.05, -0.09, z0 + 0.12), (cx + 0.05, -0.05, z1 - 0.20), "Stucco", SAND, 0.35)   # the jet
        m.box((cx - 0.20, -0.09, z1 - 0.24), (cx + 0.20, -0.05, z1 - 0.16), "Stucco", SAND, 0.35)   # the bowl
        m.box((cx - 0.16, -0.09, z0 + 0.08), (cx + 0.16, -0.05, z0 + 0.14), "Stucco", SAND, 0.35)   # the foot
        for s in (-1, 1):  # falling water: chevrons down each side
            for k in range(4):
                z = z1 - 0.34 - k * 0.14
                m.box((cx + s * 0.13 - 0.05, -0.08, z - 0.03), (cx + s * 0.13 + 0.05, -0.05, z + 0.03), "Stucco", SAND, 0.35)


def bowl(m, xc, r=0.72):
    """The half-round bowl hanging from each wing's parapet, its rim in cyan neon."""
    pts = arc(xc, TOP - 0.10, r, 180, 360, 28)
    m.slab_y(pts, -0.14, 0.0, "Stucco", WHITE, 0.25)
    m.slab_y(arc(xc, TOP - 0.10, r - 0.14, 180, 360, 24), -0.20, -0.14, "Stucco", SHADE, 0.25)
    m.tube([(x, -0.17, z) for x, z in arc(xc, TOP - 0.10, r - 0.05, 182, 358, 30)], 0.022, "Neon", NEON_CYAN, 1.0, sides=6)


def middle(m):
    """The middle: the recessed bay with its narrow windows and five-arched
    crown, the pylons either side with their chevron capitals, the pilasters
    with their neon, the strips of circles and diamonds."""
    z0 = FRIEZE[1]
    # The bay.
    holes = []
    wins = [(X_BAY[0] + 0.15, X_BAY[0] + 0.15 + BAY_WIN), (X_BAY[1] - 0.15 - BAY_WIN, X_BAY[1] - 0.15)]
    for a, b in wins:
        for r0, r1 in ROWS:
            holes.append([(a, r0), (a, r1), (b, r1), (b, r0)])
    m.slab_y([(X_BAY[0], z0), (X_BAY[1], z0), (X_BAY[1], TOP), (X_BAY[0], TOP)], BAY_Y, BAY_Y + WALL_T,
             "Stucco", WHITE, 0.25, holes=holes)
    for r0, r1 in ROWS:
        for a, b in wins:
            casement(m, a, b, r0, r1, BAY_Y)
        speed_lines(m, X_BAY[0], X_BAY[1], r0 - 0.05, BAY_Y)
        # The shield between the windows.
        m.slab_y([(XC - 0.17, r1 - 0.05), (XC + 0.17, r1 - 0.05), (XC + 0.17, r1 - 0.40)] + arc(XC, r1 - 0.40, 0.17, 0, -180, 10)[1:-1]
                 + [(XC - 0.17, r1 - 0.40)], BAY_Y - 0.05, BAY_Y, "Stucco", SHADE, 0.3)
    crown(m)
    for (pa, pb), (sa, sb), (ya, yb), side in zip(sym(*X_PIL), sym(*X_STRIP), sym(*X_PYLON), (-1, 1)):
        # The pylon: the most forward, from the frieze to the parapet, a chevron at the top.
        m.box((ya, PYLON_Y, z0), (yb, BAY_Y, TOP), "Stucco", WHITE, 0.25)
        cx = (ya + yb) / 2
        m.slab_y([(ya + 0.05, CAP[1]), (yb - 0.05, CAP[1]), (cx, CAP[0])], PYLON_Y - 0.08, PYLON_Y, "Stucco", SHADE, 0.3)
        m.slab_y([(ya + 0.20, CAP[1] - 0.06), (yb - 0.20, CAP[1] - 0.06), (cx, CAP[0] + 0.30)], PYLON_Y - 0.12, PYLON_Y - 0.08,
                 "Stucco", WHITE, 0.3)
        # Its edge on the bay: a cobalt channel and a blue tube.
        ex = yb if side < 0 else ya
        ex0, ex1 = (ex - 0.10, ex - 0.02) if side < 0 else (ex + 0.02, ex + 0.10)
        m.box((ex0, PYLON_Y - 0.01, z0 + 0.05), (ex1, PYLON_Y, CAP[0]), "Paint", COBALT, 0.4)
        m.tube([((ex0 + ex1) / 2, PYLON_Y - 0.03, z0 + 0.05), ((ex0 + ex1) / 2, PYLON_Y - 0.03, CAP[0])], 0.02, "Neon", NEON_BLUE, 1.0, sides=6)
        # The pilaster and its two neon lines.
        m.box((pa, PIL_Y, z0), (pb, 0.1, PIL_TOP), "Stucco", WHITE, 0.25)
        m.box((pa + 0.06, PIL_Y - 0.05, PIL_TOP - 0.10), (pb - 0.06, 0.1, PIL_TOP + 0.12), "Stucco", WHITE, 0.25)
        for u in (pa + 0.20, pb - 0.20):
            m.box((u - 0.04, PIL_Y - 0.01, z0 + 0.05), (u + 0.04, PIL_Y, PIL_TOP - 0.15), "Paint", COBALT, 0.4)
            m.tube([(u, PIL_Y - 0.03, z0 + 0.05), (u, PIL_Y - 0.03, PIL_TOP - 0.15)], 0.02, "Neon", NEON_WHITE, 1.0, sides=6)
        # The strip, set back, with raised circles and diamonds down it.
        m.box((sa, STRIP_Y, z0), (sb, 0.3, PIL_TOP), "Stucco", WHITE, 0.25)
        sx = (sa + sb) / 2
        z = z0 + 0.35
        k = 0
        while z < PIL_TOP - 0.3:
            if k % 2 == 0:
                m.prism(arc(sx, STRIP_Y, 0.11, 180, 360, 12), z - 0.11, z + 0.11, "Stucco", SHADE, 0.3)
            else:
                m.slab_y([(sx, z + 0.12), (sx + 0.07, z), (sx, z - 0.12), (sx - 0.07, z)], STRIP_Y - 0.05, STRIP_Y, "Stucco", SHADE, 0.3)
            z += 0.36
            k += 1
    # The wall the middle stands on, over the frieze.
    m.box((WING, 0.0, FRIEZE[0]), (W - WING, WALL_T, z0), "Stucco", WHITE, 0.25)


def crown(m):
    """Five arches across the top of the bay, each a U-shaped channel with a blue
    tube round its outline."""
    n = 5
    w = 2 * BAY_HW / n
    for i in range(n):
        cx = X_BAY[0] + w * (i + 0.5)
        r = w * 0.36
        zb = CROWN[0] + r
        u = [(cx - r, CROWN[1])] + arc(cx, zb, r, 180, 360, 14) + [(cx + r, CROWN[1])]
        ui = [(cx - r + 0.07, CROWN[1])] + arc(cx, zb, r - 0.07, 180, 360, 14) + [(cx + r - 0.07, CROWN[1])]
        m.slab_y(u + ui[::-1], BAY_Y - 0.10, BAY_Y, "Stucco", WHITE, 0.3)
        m.slab_y([(cx - r + 0.07, CROWN[1])] + arc(cx, zb, r - 0.07, 180, 360, 14) + [(cx + r - 0.07, CROWN[1])],
                 BAY_Y - 0.01, BAY_Y, "Stucco", SHADE, 0.3)
        m.tube([(x, BAY_Y - 0.12, z) for x, z in [(cx - r, CROWN[1])] + arc(cx, zb, r, 180, 360, 18) + [(cx + r, CROWN[1])]],
               0.02, "Neon", NEON_BLUE, 1.0, sides=6)


def frieze(m):
    """The first floor's front: the sign and the two fountain panels flanking it."""
    for xc in (X_BAY[0] - 0.35, X_BAY[1] + 0.35):
        panel(m, xc, 0.80, 1)
    sign(m)


def sign(m):
    """'BEACON' over 'HOTEL': silver letters, lit white at night."""
    sw = 0.15
    for word, h, zb, gap in (("BEACON", 0.70, 5.37, 0.14), ("HOTEL", 0.52, 4.72, 0.16)):
        glyphs, w = lay_out(word, sw, gap=gap, wide=0.80)
        xs = XC - w * h / 2
        for ox, strokes in glyphs:
            place = lambda u, v, d, ox=ox, h=h, xs=xs, zb=zb: (xs + (ox + u) * h, -d, zb + v * h)
            channel_letter(m, strokes, place, 0.07, SILVER, NEON_WHITE, sw, 0.012)


def body(m):
    """The rest of the hotel: five storeys back to the alley, rows of windows down
    both sides."""
    # (Its front wall stands back far enough to leave the bay's windows room.)
    back = BAY_Y + WALL_T + 0.05
    m.prism([(0, back), (W, back), (W, D), (0, D)], 0.0, BODY_TOP, "Stucco", WHITE, 0.4, bottom=False)
    for x0, x1 in ((0.0, WALL_T), (W - WALL_T, W)):  # the sides, out to the front
        m.box((x0, 0.0, FRIEZE[0]), (x1, back, TOP), "Stucco", WHITE, 0.4)
    rows = ((1.5, 3.2), (4.75, 6.0)) + ROWS
    for face, at in (("south", 0.0), ("north", W)):
        for y in np.arange(4.4, D - 1.5, 3.3):
            for z0, z1 in rows:
                parts.window(m, y, y + 1.1, z0, z1, 2, face, at, FRAME, WHITE, -0.015, GLASS)
    m.box((XC - 1.8, D * 0.5, BODY_TOP), (XC + 1.8, D * 0.5 + 4.0, BODY_TOP + 2.6), "Stucco", WHITE, 0.5, skip=("-z",))
    m.tube([(XC, 0.5, TOP), (XC, 0.5, POLE_TOP)], 0.04, "Paint", (200, 200, 198), 0.3, sides=8)


def ground_floor(m):
    """The loggia under the frieze: piers by the steps with the number, round
    columns, glass behind; the porch out to the railing; the canopy over it."""
    m.box((0.0, LOGGIA, 0.0), (W, LOGGIA + WALL_T, FRIEZE[0]), "Stucco", WHITE, 0.3)
    for span in ((0.6, XC - 1.9), (XC + 1.9, W - 0.6)):
        parts.window(m, span[0], span[1], PORCH + 0.1, 3.5, 3, "front", LOGGIA, FRAME, None, 0.0, GLASS)
    parts.window(m, XC - 1.0, XC + 1.0, PORCH, 3.5, 2, "front", LOGGIA, FRAME, None, 0.0, GLASS)
    # The loggia's ceiling, and its ends.
    m.box((0.0, 0.0, FRIEZE[0] - 0.25), (W, LOGGIA, FRIEZE[0]), "Stucco", WHITE, 0.3)
    for x0, x1 in ((0.0, 0.35), (W - 0.35, W)):
        m.box((x0, 0.0, 0.0), (x1, LOGGIA, FRIEZE[0]), "Stucco", WHITE, 0.3)
    # Square piers either side of the steps, with the number on them; round columns.
    for x in (XC - 1.6, XC + 1.6):
        m.box((x - 0.35, 0.0, PORCH), (x + 0.35, 0.6, FRIEZE[0] - 0.25), "Stucco", WHITE, 0.3)
    for x in (1.4, 3.7, W - 3.7, W - 1.4):
        m.tube([(x, 0.3, PORCH), (x, 0.3, FRIEZE[0] - 0.25)], 0.23, "Stucco", WHITE, 0.3, sides=16)
    # The porch: the floor from the railing back to the glass.
    m.box((0.0, -PORCH_OUT, 0.0), (W, LOGGIA, PORCH - 0.02), "Stucco", WHITE, 0.45)
    m.box((0.02, -PORCH_OUT + 0.02, PORCH - 0.02), (W - 0.02, LOGGIA, PORCH), "Stone", TERRAZZO, 0.15)
    s0, s1 = XC - 1.2, XC + 1.2
    n = 5
    for i in range(n - 1):
        m.box((s0, -PORCH_OUT - 0.30 * (n - 1 - i), 0.0), (s1, -PORCH_OUT, PORCH * (i + 1) / n), "Stone", STEP, 0.3)
    # The railing: a low wall, three horizontal rails over it, posts.
    y = -PORCH_OUT + 0.10
    top = PORCH + 0.95
    for x0, x1 in ((0.0, s0), (s1, W)):
        m.box((x0, y - 0.10, PORCH), (x1, y + 0.10, PORCH + 0.35), "Stucco", WHITE, 0.3)
        for k in range(3):
            z = PORCH + 0.50 + k * 0.17
            m.box((x0, y - 0.06, z), (x1, y + 0.06, z + 0.08), "Stucco", WHITE, 0.3)
        for x in np.linspace(x0 + 0.1, x1 - 0.1, max(2, int(round((x1 - x0) / 1.8)) + 1)):
            m.box((x - 0.10, y - 0.10, PORCH), (x + 0.10, y + 0.10, top), "Stucco", WHITE, 0.3)
        # The string of warm bulbs along the top rail.
        m.tube([(x0 + 0.1, y - 0.08, top - 0.02), (x1 - 0.1, y - 0.08, top - 0.02)], 0.018, "Neon", BULB, 0.5, sides=6)
    for x in (0.1, W - 0.1):  # the porch's ends
        m.box((x - 0.1, -PORCH_OUT, PORCH), (x + 0.1, 0.0, PORCH + 0.35), "Stucco", WHITE, 0.3)
    # The canopy: white canvas, sloping out over the porch.
    z0, z1, out = CANOPY
    a, b = (-0.2, 0.0, z1), (W + 0.2, 0.0, z1)
    c, d = (W + 0.2, -out, z0), (-0.2, -out, z0)
    m.quad(a, b, c, d, "Fabric", CANVAS, 1.0)
    m.quad(a, d, c, b, "Fabric", CANVAS, 1.0)
    m.box((-0.2, -out - 0.02, z0 - 0.18), (W + 0.2, -out, z0), "Fabric", CANVAS, 1.0)  # the valance
    for x in np.linspace(0.3, W - 0.3, 6):
        m.tube([(x, -out + 0.05, z0 - 0.02), (x, 0.0, z1 - 0.02)], 0.02, "Paint", (200, 200, 198), 0.3, sides=6)


def annex(m):
    """The low building north of the hotel (in OSM's outline): two storeys of
    white with dark glass, a stack of round discs on its front."""
    x0, x1 = W + 0.1, SITE_W
    m.prism([(x0, 0.0), (x1, 0.0), (x1, 20.0), (x0, 20.0)], 0.0, 7.2, "Stucco", WHITE, 0.4, bottom=False)
    parts.window(m, x0 + 0.6, x1 - 0.6, 0.5, 3.0, 3, "front", 0.0, (90, 90, 92), None, -0.015, GLASS)
    parts.window(m, x0 + 0.6, x1 - 2.2, 4.1, 6.2, 3, "front", 0.0, (90, 90, 92), None, -0.015, GLASS)
    for k in range(4):
        m.prism(arc(x1 - 1.2, 0.0, 0.32, 180, 360, 16), 3.6 + k * 0.85, 3.6 + k * 0.85 + 0.08, "Stucco", WHITE, 0.3)
        m.slab_y(arc(x1 - 1.2, 3.95 + k * 0.85, 0.32, 0, 360, 20)[:-1], -0.10, 0.0, "Stucco", WHITE, 0.3)


def street_level(m):
    m.box((-1.5, -9.0, 0.0), (SITE_W + 1.0, 0.0, 0.04), "Stucco", PAVING, 0.95)
    m.box((-0.05, -0.05, -0.8), (SITE_W, D, 0.0), "Stucco", (176, 172, 164), 0.9, skip=("-z",))


def cafe(m):
    """Cobalt umbrellas on the porch with warm lamps, the bistro sets, planters by the steps."""
    for cx in (1.9, 4.4, W - 4.4, W - 1.9):
        cy = -1.5
        parts.umbrella(m, cx, cy, 1.15, PORCH, WARM, UMBRELLA, BULB, lumens=200)
        for dx, dy, yaw in ((-0.62, 0.22, 12), (0.64, -0.24, 190)):
            m.props.append({"kind": "BistroSet", "at": [cx + dx, cy + dy, PORCH], "yaw": yaw + (cx * 11) % 25, "scale": 1.0})
    for x in (XC - 1.75, XC + 1.75):
        m.props.append({"kind": "StonePlanter", "at": [x, -PORCH_OUT - 0.45, 0.04], "yaw": 0, "scale": 1.0})
        m.props.append({"kind": "TropicalPlants_17", "at": [x, -PORCH_OUT - 0.45, 0.66], "yaw": 40 if x < XC else 200, "scale": 0.36})


def street(m):
    """A coconut palm at the kerb either side, framing the front."""
    for x, y, yaw, scale in ((-1.0, -7.8, 60, 2.2), (W + 2.2, -8.0, 200, 2.3)):
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm", "at": [x, y, -0.25], "yaw": yaw, "scale": scale})


def lighting(m):
    """The night photograph: the blue wash up the bay, white up the pilasters,
    the cyan bowls, the sign, warm light under the canopy and along the porch."""
    z0 = FRIEZE[1]
    m.light(kind="rect", at=[XC, BAY_Y - 0.15, z0 + 0.1], aim=[0, 0.30, 1], width=2 * BAY_HW, height=0.1,
            colour=[50, 100, 255], lumens=420, reach=12.5, barn=0.2)
    for (pa, pb) in sym(*X_PIL):
        m.light(kind="rect", at=[(pa + pb) / 2, PIL_Y - 0.35, z0 + 0.1], aim=[0, 0.22, 1], width=0.8, height=0.1,
                colour=[215, 228, 255], lumens=30, reach=12.0, barn=0.2)
    for x0, x1 in sym(0.0, WING):
        m.light(kind="point", at=[(x0 + x1) / 2, -0.55, TOP - 0.55], colour=list(NEON_CYAN), lumens=12, reach=2.0)
    m.light(kind="rect", at=[XC, -0.9, 5.4], aim=[0, 1, 0], width=3.6, height=1.4, colour=[230, 236, 255],
            lumens=25, reach=3.0, barn=0.0)
    m.light(kind="rect", at=[XC, -1.6, CANOPY[0] - 0.05], aim=[0, 0, -1], width=W, height=1.6,
            colour=[255, 205, 160], lumens=160, reach=4.5, barn=0.3)
    for x in (XC - 1.6, XC + 1.6):  # the lamps on the piers by the steps
        m.box((x - 0.07, -0.06, 3.0), (x + 0.07, 0.0, 3.22), "Neon", WARM, 0.5)
        m.light(kind="point", at=[x, -0.25, 3.1], colour=list(WARM), lumens=110, reach=3.0)
    for x in (XC - 1.75, XC + 1.75):  # green up into the planters' palms
        m.light(kind="point", at=[x, -PORCH_OUT - 0.45, 0.9], colour=[60, 255, 110], lumens=100, reach=2.2)
    for x in (2.5, W - 2.5):  # the porch's string of bulbs
        m.light(kind="point", at=[x, -PORCH_OUT + 0.3, PORCH + 1.0], colour=list(BULB), lumens=120, reach=3.0)


# The previews: the whole 18 m front, straight on.
PREVIEWS = {
    "front": dict(eye=(XC, -78, 9.5), at=(XC, 0, 9.5), fov=16, night=False),
    "threequarter": dict(eye=(W + 14, -24, 2.0), at=(XC - 1, 2, 9.5), fov=52, night=False),
    "night": dict(eye=(-9, -22, 1.8), at=(XC, 2, 9.5), fov=54, night=True),
}

# How bright the lit neon is (M_LandmarkNeon's Brightness).
NEON_BRIGHTNESS = 9.0


def build():
    m = Mesh()
    body(m)
    wings(m)
    middle(m)
    frieze(m)
    ground_floor(m)
    annex(m)
    street_level(m)
    cafe(m)
    street(m)
    lighting(m)
    return m


# Its lot (model frame) takes in the low building north of it too: OSM gives the
# two as one outline, and it clears the city's box for it.
LOT = [-1.5, -9.0, SITE_W + 1.0, D + 1.0]
FOOTPRINT = [0.0, -PORCH_OUT - 1.5, SITE_W, D]
TERRACE_OUT = PORCH_OUT + 1.5

# Where it stands: OSM way 380861901's south front corner, and 12.3 m along its
# front toward the north corner (-1421.95, -1600.59) (game metres: x east, z south).
_S, _N = (-1426.46, -1580.42), (-1421.95, -1600.59)
_L = math.hypot(_N[0] - _S[0], _N[1] - _S[1])
SITE = {
    "front_south": list(_S),
    "front_north": [_S[0] + (_N[0] - _S[0]) * W / _L, _S[1] + (_N[1] - _S[1]) * W / _L],
}
