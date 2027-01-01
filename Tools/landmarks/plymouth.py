"""The Plymouth Hotel, 336 21st Street, Miami Beach (Anton Skislewicz, 1940), on
the corner of Park Avenue, as it is today (restored 2017: white, with peach
lettering and striped awnings).

Its measurements, and where they come from:
  - the footprint (an L round the pool court): OpenStreetMap way 255437948, its
    wing depths (14.2 m along 21st Street, 17.4 m along Park Avenue);
  - everything on the two street fronts: triangulated from Google Street View
    panoramas of August 2026 (several viewpoints agree to 3-20 cm), with
    camera height taken as 2.5 m: the walls stand about 3 m off OSM's trace;
    the corner drum's radius 7.3 m and top 15.8 m; the pylon's ridge 22.3 m;
    three storeys of windows at 3.1 m; the slit windows (7 on 21st Street,
    5 on Park Avenue), the pole sign at the corner;
  - estimates (not measurable from the street): wall depths and projections,
    the court's side, the pool, the roof.
The look, from photographs by P. Hughes (Wikimedia Commons, CC BY 4.0), the
1940s postcards there, and the hotel's and its architects' own pictures.

At night, as in photographs: the white walls and the fluted pylon washed warm
from the marquee and the planting, lanterns between the windows, peach neon in
PLYMOUTH either side of the pylon, warm neon on the pole sign, lamplit
umbrellas on the terrace, the pool lit from under its edge.
"""
import math

import numpy as np

from kit import GROUND, arc, unit
from kit import Mesh
from letters import channel_letter, lay_out
import parts

# --- Measurements (m) --------------------------------------------------------------
W = 41.8                 # along 21st Street: the east end (x = 0) to the corner (x = W)
D = 34.2                 # along Park Avenue: the corner (y = 0) to its south end
DEPTH21 = 14.2           # the 21st Street wing, front to court
COURT_X = W - 17.4       # the Park Avenue wing's court wall
TERRACE = 0.18           # the terrace floor over the sidewalk
ROOF = 13.0
PARAPET = 13.6           # the 21st Street front
PARAPET_P = 13.3         # Park Avenue
BLOCK_TOP = 14.1         # the two slit blocks beside the drum
BAY_END = 3.3            # the east end bay, standing 0.35 out
BLOCK21 = (22.1, 29.6)   # the slit block on 21st Street (x)
BLOCKP = (8.0, 13.2)     # and on Park Avenue (y)

# The corner drum: rounded corner, its crown standing over the roof.
CX, CY = W - 7.3, 7.3
R = 7.3
DRUM_TOP = 15.3
FLUTE = 11.25            # degrees of the circle per flute
BULGE = 0.17

# The pylon: a blade standing out of the drum toward the corner.
PHI = math.radians(-53.5)
PYL_T = 1.10             # half its thickness
PYL_FRONT = 8.85         # its front, from the drum's centre
PYL_EAVE, PYL_RIDGE = 19.7, 22.3

# Storeys: (sill, head) of the windows, the eyebrow over each, its top.
ROWS = ((3.10, 4.50), (6.05, 7.70), (9.20, 10.90))
BROWS = (4.85, 8.08, 11.28)     # just over the window heads
SLIT_ROWS = ((2.40, 4.50), (5.52, 7.70), (8.66, 10.90))

# 21st Street's windows (x): pairs of sashes, then one narrow light.
PAIRS21 = ((4.05, 6.12), (7.50, 9.57), (10.93, 13.00), (14.37, 16.44), (17.82, 19.89))
NARROW21 = (21.37, 21.90)
SLITS21 = [24.28 + 0.68 * i for i in range(7)]      # left edges, 0.36 wide
# Park Avenue's (y from the corner).
PAIRSP = ((13.9, 16.0), (17.0, 18.9), (19.9, 21.8), (23.0, 24.7), (29.2, 31.0))
NARROWP = ((25.9, 26.8), (27.2, 28.2))
SLITSP = [8.50 + 0.92 * i for i in range(5)]        # left edges, 0.45 wide

# --- Colours (sRGB) -----------------------------------------------------------------
WHITE = (241, 239, 233)
TRIM = (235, 233, 227)
FRAME = (232, 232, 228)
SLIT_FRAME = (92, 100, 112)
GLASS = (118, 138, 158)
PEACH = (224, 154, 116)
CREAM = (244, 235, 216)
MARBLE = (232, 230, 225)
IRON = (34, 34, 36)
FLOOR = (206, 198, 184)
SIDEWALK = (196, 134, 118)    # Miami Beach's rose sidewalks
ROOFING = (196, 194, 188)
LEAF = (66, 108, 48)
WARM = (255, 190, 120)
UPLIGHT = (255, 158, 92)
NEON_PEACH = (255, 82, 34)
NEON_SIGN = (255, 214, 160)
POOL = (92, 186, 196)
POOL_LIGHT = (70, 225, 235)

UP = np.array([0.0, 0.0, 1.0])


class Face:
    """A vertical wall plane: u along it (to the right as you face it), z up,
    d out from it."""

    def __init__(self, at, n):
        self.at = np.array([at[0], at[1], 0.0])
        self.n = unit([n[0], n[1], 0.0])
        self.u = np.cross(UP, self.n)

    def p(self, u, z, d=0.0):
        return self.at + self.u * u + self.n * d + UP * z

    def box(self, m, u0, u1, z0, z1, d0, d1, mat, colour, alpha=0.3, skip=()):
        p = self.p
        faces = {
            "front": (p(u0, z0, d1), p(u1, z0, d1), p(u1, z1, d1), p(u0, z1, d1)),
            "back": (p(u1, z0, d0), p(u0, z0, d0), p(u0, z1, d0), p(u1, z1, d0)),
            "right": (p(u1, z0, d1), p(u1, z0, d0), p(u1, z1, d0), p(u1, z1, d1)),
            "left": (p(u0, z0, d0), p(u0, z0, d1), p(u0, z1, d1), p(u0, z1, d0)),
            "top": (p(u0, z1, d1), p(u1, z1, d1), p(u1, z1, d0), p(u0, z1, d0)),
            "bottom": (p(u0, z0, d0), p(u1, z0, d0), p(u1, z0, d1), p(u0, z0, d1)),
        }
        for k, f in faces.items():
            if k not in skip:
                m.quad(*f, mat, colour, alpha)

    def quad(self, m, u0, u1, z0, z1, d, mat, colour, alpha=0.3):
        m.quad(self.p(u0, z0, d), self.p(u1, z0, d), self.p(u1, z1, d), self.p(u0, z1, d), mat, colour, alpha)

    def wall(self, m, u0, u1, z0, z1, holes=(), colour=WHITE, alpha=0.22, deep=0.20, d=0.0):
        """The wall's face with rectangular openings (u0, u1, z0, z1) and their reveals."""
        us = sorted({u0, u1, *[h[i] for h in holes for i in (0, 1) if u0 < h[i] < u1]})
        zs = sorted({z0, z1, *[h[i] for h in holes for i in (2, 3) if z0 < h[i] < z1]})
        for a, b in zip(us[:-1], us[1:]):
            for c, e in zip(zs[:-1], zs[1:]):
                mu, mz = (a + b) / 2, (c + e) / 2
                if not any(h[0] < mu < h[1] and h[2] < mz < h[3] for h in holes):
                    self.quad(m, a, b, c, e, d, "Stucco", colour, alpha)
        p = self.p
        for a, b, c, e in holes:
            if not (u0 <= a and b <= u1 and z0 <= c and e <= z1):
                continue
            back = d - deep
            m.quad(p(a, c, back), p(a, c, d), p(a, e, d), p(a, e, back), "Stucco", colour, alpha)
            m.quad(p(b, c, d), p(b, c, back), p(b, e, back), p(b, e, d), "Stucco", colour, alpha)
            m.quad(p(a, e, d), p(b, e, d), p(b, e, back), p(a, e, back), "Stucco", colour, alpha)
            m.quad(p(a, c, back), p(b, c, back), p(b, c, d), p(a, c, d), "Stucco", colour, alpha)


def room(u, z, salt=0.0):
    """Which room is behind a pane (Glass's alpha), the same every build."""
    return (math.sin(u * 12.9898 + z * 78.233 + salt) * 43758.5453) % 1.0


def sash(m, f, u0, u1, z0, z1, deep=0.20, cols=3, rows=4, frame=FRAME, salt=0.0, sill=True):
    """A steel window of small panes set back in its opening."""
    d = -deep
    f.quad(m, u0, u1, z0, z1, d, "Glass", GLASS, room(u0, z0, salt))
    t = 0.055
    for a, b, c, e in ((u0, u1, z0, z0 + t), (u0, u1, z1 - t, z1), (u0, u0 + t, z0, z1), (u1 - t, u1, z0, z1)):
        f.box(m, a, b, c, e, d, d + 0.07, "Stucco", frame, 0.1, skip=("back",))
    for i in range(1, cols):
        u = u0 + (u1 - u0) * i / cols
        f.box(m, u - 0.012, u + 0.012, z0, z1, d, d + 0.035, "Stucco", frame, 0.1, skip=("back", "top", "bottom"))
    for j in range(1, rows):
        z = z0 + (z1 - z0) * j / rows
        f.box(m, u0, u1, z - 0.012, z + 0.012, d, d + 0.030, "Stucco", frame, 0.1, skip=("back", "left", "right"))
    if sill:
        f.box(m, u0 - 0.05, u1 + 0.05, z0 - 0.08, z0, -0.02, 0.07, "Stucco", TRIM, 0.2)


def pair(m, f, u0, u1, z0, z1, salt=0.0, deep=0.20):
    """Two sashes side by side with a mullion between."""
    mid = (u0 + u1) / 2
    sash(m, f, u0, mid - 0.04, z0, z1, deep, salt=salt, sill=False)
    sash(m, f, mid + 0.04, u1, z0, z1, deep, salt=salt + 3.1, sill=False)
    f.box(m, mid - 0.04, mid + 0.04, z0, z1, -deep, -deep + 0.09, "Stucco", FRAME, 0.1, skip=("back",))
    f.box(m, u0 - 0.05, u1 + 0.05, z0 - 0.08, z0, -0.02, 0.07, "Stucco", TRIM, 0.2)


def ledge(m, f, u0, u1, z, out=0.30, t=0.13):
    """The thin eyebrow over a storey's windows."""
    f.box(m, u0, u1, z - t, z, 0.0, out, "Stucco", TRIM, 0.25, skip=("back",))


def coping(m, f, u0, u1, z):
    f.box(m, u0, u1, z - 0.10, z + 0.02, -0.28, 0.06, "Stucco", TRIM, 0.3)


def lantern(m, f, u, z, h=0.55, lumens=130):
    """A black iron carriage lamp on a bracket, warm glass."""
    w = h * 0.34
    f.box(m, u - 0.03, u + 0.03, z + h * 0.35, z + h * 0.45, 0.0, w + 0.05, "Paint", IRON, 0.5)
    d = w + 0.02
    f.box(m, u - w / 2, u + w / 2, z - h * 0.3, z + h * 0.3, d - w / 2, d + w / 2, "Neon", WARM, 0.5)
    for a in (-w / 2, w / 2):
        for b in (-w / 2, w / 2):
            f.box(m, u + a - 0.012, u + a + 0.012, z - h * 0.32, z + h * 0.32, d + b - 0.012, d + b + 0.012, "Paint", IRON, 0.5)
    f.box(m, u - w * 0.7, u + w * 0.7, z + h * 0.3, z + h * 0.38, d - w * 0.7, d + w * 0.7, "Paint", IRON, 0.5)
    f.box(m, u - w * 0.3, u + w * 0.3, z + h * 0.38, z + h * 0.5, d - w * 0.3, d + w * 0.3, "Paint", IRON, 0.5)
    f.box(m, u - w * 0.35, u + w * 0.35, z - h * 0.40, z - h * 0.3, d - w * 0.35, d + w * 0.35, "Paint", IRON, 0.5)
    m.light(kind="point", at=[float(v) for v in f.p(u, z, d + 0.30)], colour=list(WARM), lumens=lumens, reach=3.5)


# --- The two street fronts -----------------------------------------------------------

FRONT = Face((0, 0), (0, -1))     # 21st Street: u = x
PARK = Face((W, 0), (1, 0))       # Park Avenue: u = y


def front_21(m):
    # The ribbon section.
    holes, x0, x1 = [], BAY_END, BLOCK21[0]
    for z0, z1 in ROWS:
        holes += [(a, b, z0, z1) for a, b in PAIRS21]
        holes.append((*NARROW21, z0, z1))
    FRONT.wall(m, x0, x1, 0.0, PARAPET, holes)
    for i, (z0, z1) in enumerate(ROWS):
        for a, b in PAIRS21:
            pair(m, FRONT, a, b, z0, z1, salt=i * 1.7)
        sash(m, FRONT, *NARROW21, z0, z1, cols=1, salt=i)
        ledge(m, FRONT, x0, x1, BROWS[i])
    FRONT.box(m, x0, x1, 12.40, 12.52, 0.0, 0.07, "Stucco", TRIM, 0.25, skip=("back",))
    coping(m, FRONT, x0, x1, PARAPET)
    # Lanterns between the ground floor's windows, big ones on the slit block.
    for x in (6.8, 10.25, 13.7, 17.1):
        lantern(m, FRONT, x, 3.85, 0.45, 70)
    lantern(m, FRONT, 23.2, 3.80, 0.75, 95)
    lantern(m, FRONT, 30.7, 3.95, 0.75, 95)

    # The slit block: seven tall slits in three tiers between white piers.
    x0, x1 = BLOCK21
    holes = [(a, a + 0.36, z0, z1) for a in SLITS21 for z0, z1 in SLIT_ROWS]
    FRONT.wall(m, x0, x1, 0.0, BLOCK_TOP, holes, deep=0.22, d=0.12)
    FRONT.box(m, x0, x0 + 0.02, 0.0, BLOCK_TOP, 0.0, 0.12, "Stucco", WHITE, 0.25, skip=("back", "front"))
    FRONT.box(m, x1 - 0.02, x1, 0.0, BLOCK_TOP, 0.0, 0.12, "Stucco", WHITE, 0.25, skip=("back", "front"))
    for k, a in enumerate(SLITS21):
        for i, (z0, z1) in enumerate(SLIT_ROWS):
            sash(m, FRONT, a, a + 0.36, z0, z1, deep=0.10, cols=1, rows=6, frame=SLIT_FRAME, salt=k + i * 9.0, sill=False)
    coping(m, FRONT, x0, x1, BLOCK_TOP)
    FRONT.box(m, x0, x1, BLOCK_TOP - 0.02, BLOCK_TOP + 0.02, -0.25, 0.16, "Stucco", TRIM, 0.3)

    # Between the block and the drum: plain wall stepping up to the crown in two fins.
    FRONT.wall(m, x1, CX, 0.0, PARAPET)
    coping(m, FRONT, x1, CX - 2.0, PARAPET)
    for x, top in ((31.0, 14.6), (32.5, 15.2)):
        FRONT.box(m, x, x + 0.55, 4.55, top, 0.0, 0.16, "Stucco", WHITE, 0.2, skip=("back",))


def end_bay(m):
    """The east end: a shallow bay whose windows turn the corner onto the side."""
    bay = Face((0, -0.35), (0, -1))
    holes = [(0.0, 3.0, z0, z1) for z0, z1 in ROWS]
    bay.wall(m, 0.0, BAY_END, 0.0, PARAPET + 0.3, holes)
    for i, (z0, z1) in enumerate(ROWS):
        pair(m, bay, 0.10, 3.0, z0, z1, salt=20 + i)
        bay.box(m, -0.30, BAY_END + 0.05, BROWS[i] - 0.13, BROWS[i], 0.0, 0.28, "Stucco", TRIM, 0.25)
    coping(m, bay, 0.0, BAY_END, PARAPET + 0.3)
    m.box((BAY_END - 0.02, -0.35, 0.0), (BAY_END, 0.0, PARAPET + 0.3), "Stucco", WHITE, 0.25)


def front_park(m):
    holes, y0, y1 = [], BLOCKP[1], D
    for i, (z0, z1) in enumerate(ROWS):
        for a, b in PAIRSP:
            if i == 0 and a > 29:     # the service door takes the last one below
                continue
            holes.append((a, b, z0, z1))
        holes += [(a, b, z0, z1) for a, b in NARROWP]
    door = (29.0, 30.9, 0.20, 2.90)
    holes.append(door)
    PARK.wall(m, y0, y1, 0.0, PARAPET_P, holes)
    for i, (z0, z1) in enumerate(ROWS):
        for a, b in PAIRSP:
            if i == 0 and a > 29:
                continue
            pair(m, PARK, a, b, z0, z1, salt=40 + i * 2.3)
        for a, b in NARROWP:
            sash(m, PARK, a, b, z0, z1, cols=2, salt=50 + i)
        ledge(m, PARK, y0, y1 - 0.4, BROWS[i])
    PARK.box(m, y0, y1, 12.35, 12.47, 0.0, 0.07, "Stucco", TRIM, 0.25, skip=("back",))
    coping(m, PARK, y0, y1, PARAPET_P)
    # Louvred service doors, a vent beside them, lamps by the ground windows.
    PARK.quad(m, door[0], door[1], door[2], door[3], -0.14, "Stucco", (214, 214, 208), 0.3)
    for k in range(18):
        z = 0.35 + k * 0.135
        PARK.box(m, 29.1, 29.9, z, z + 0.05, -0.14, -0.10, "Stucco", (232, 232, 226), 0.2)
        PARK.box(m, 30.0, 30.8, z, z + 0.05, -0.14, -0.10, "Stucco", (232, 232, 226), 0.2)
    PARK.box(m, 26.2, 27.4, 0.5, 1.5, 0.0, 0.04, "Stucco", (176, 176, 170), 0.4)
    for y in (16.5, 22.4, 28.6):
        f = PARK
        f.box(m, y - 0.12, y + 0.12, 3.95, 4.19, 0.0, 0.10, "Neon", WARM, 0.5)
        m.light(kind="point", at=[W + 0.45, y, 4.0], colour=list(WARM), lumens=100, reach=3.0)

    # The slit block: five slits.
    y0, y1 = BLOCKP
    holes = [(a, a + 0.45, z0, z1) for a in SLITSP for z0, z1 in SLIT_ROWS]
    PARK.wall(m, y0, y1, 0.0, BLOCK_TOP, holes, deep=0.22, d=0.12)
    for y in (y0 + 0.01, y1 - 0.01):
        PARK.box(m, y - 0.01, y + 0.01, 0.0, BLOCK_TOP, 0.0, 0.12, "Stucco", WHITE, 0.25, skip=("back", "front"))
    for k, a in enumerate(SLITSP):
        for i, (z0, z1) in enumerate(SLIT_ROWS):
            sash(m, PARK, a, a + 0.45, z0, z1, deep=0.10, cols=1, rows=6, frame=SLIT_FRAME, salt=70 + k + i * 9.0, sill=False)
    coping(m, PARK, y0, y1, BLOCK_TOP)
    PARK.box(m, y0, y1, BLOCK_TOP - 0.02, BLOCK_TOP + 0.02, -0.25, 0.16, "Stucco", TRIM, 0.3)
    for y in (9.2, 10.6, 12.0):     # the little round vents at its foot
        disc = [(y + 0.11 * math.cos(a), 1.35 + 0.11 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 13)[:-1]]
        m.slab_x(disc, W + 0.12, W + 0.17, "Paint", (150, 150, 146), 0.5)
    PARK.wall(m, CY, y0, 0.0, PARAPET_P)
    coping(m, PARK, CY + 1.0, y0, PARAPET_P)


# --- The corner drum -----------------------------------------------------------------

def drum_r(a):
    """The radius at angle a (degrees): convex flutes with sharp grooves."""
    return R - 0.05 + BULGE * math.sin(math.pi * (((a + 180.0) / FLUTE) % 1.0))


def drum_point(a, r, z):
    t = math.radians(a)
    return np.array([CX + r * math.cos(t), CY + r * math.sin(t), z])


def drum_normal(a, side):
    """The outward normal of the fluting at a, from the side (+1 after, -1 before)."""
    e = 0.05 * side
    p, q = drum_point(a, drum_r(a), 0), drum_point(a + e, drum_r(a + e), 0)
    t = unit(q - p) * side
    return np.array([t[1], -t[0], 0.0])


STEP_A = FLUTE / 4


def drum_wall(m, a0, a1, z0, z1, holes=()):
    """The fluted wall from angle a0 to a1; holes (b0, b1, z0, z1) in angle are
    glazed, set back."""
    n = int(round((a1 - a0) / STEP_A))
    for i in range(n):
        a, b = a0 + i * STEP_A, a0 + (i + 1) * STEP_A
        mid = (a + b) / 2
        cuts = sorted((h[2], h[3]) for h in holes if h[0] < mid < h[1])
        spans, z = [], z0
        for c, e in cuts:
            if c > z:
                spans.append((z, c))
            z = max(z, e)
        if z1 > z:
            spans.append((z, z1))
        na, nb = drum_normal(a, 1), drum_normal(b, -1)
        pa, pb = drum_r(a), drum_r(b - 1e-6)
        for c, e in spans:
            q = (drum_point(a, pa, c), drum_point(b, pb, c), drum_point(b, pb, e), drum_point(a, pa, e))
            m.tri(q[0], q[1], q[2], "Stucco", WHITE, 0.2, na, nb, nb)
            m.tri(q[0], q[2], q[3], "Stucco", WHITE, 0.2, na, nb, na)


def drum_glazing(m, holes, frame=SLIT_FRAME, rows=6):
    """Glass and frames in the drum's openings (with their reveals)."""
    for k, (b0, b1, z0, z1) in enumerate(holes):
        front = min(drum_r(b0), drum_r(b1))
        back = front - 0.20
        g = back + 0.02
        for a, flip in ((b0, False), (b1, True)):
            q = [drum_point(a, back, z0), drum_point(a, drum_r(a), z0), drum_point(a, drum_r(a), z1), drum_point(a, back, z1)]
            m.quad(*(q[::-1] if flip else q), "Stucco", WHITE, 0.2)
        n = max(1, int(round((b1 - b0) / 6.0)))
        angles = [b0 + (b1 - b0) * i / n for i in range(n + 1)]
        for i, (a, b) in enumerate(zip(angles[:-1], angles[1:])):
            m.quad(drum_point(a, g, z0), drum_point(b, g, z0), drum_point(b, g, z1), drum_point(a, g, z1),
                   "Glass", GLASS, room(a, z0, k + i))
            # Sill and head of the reveal.
            m.quad(drum_point(a, g, z1), drum_point(b, g, z1), drum_point(b, front, z1), drum_point(a, front, z1), "Stucco", WHITE, 0.2)
            m.quad(drum_point(a, front, z0), drum_point(b, front, z0), drum_point(b, g, z0), drum_point(a, g, z0), "Stucco", WHITE, 0.2)
        for a in angles:
            m.tube([drum_point(a, g + 0.02, z0), drum_point(a, g + 0.02, z1)], 0.028, "Paint", frame, 0.45, sides=5)
        for j in range(rows + 1):
            z = z0 + (z1 - z0) * j / rows
            m.tube([drum_point(a, g + 0.02, z) for a in angles], 0.016, "Paint", frame, 0.45, sides=4, caps=False)


def snap(a):
    return round((a + 180.0) / STEP_A) * STEP_A - 180.0


def drum(m):
    # Ground floor: the entrance doors and the restaurant's glass, under the awnings.
    door = (snap(-106.0), snap(-89.0), TERRACE, 2.90)
    ground = [(snap(-117.0), snap(-109.0), TERRACE + 0.3, 2.90), door,
              (snap(-86.0), snap(-67.0), TERRACE + 0.3, 2.90), (snap(-40.0), snap(-8.0), TERRACE + 0.3, 2.90)]
    # The slits above, three tiers, three columns left of the pylon and two right.
    slits = []
    for a in (-112.5, -95.6, -78.75, -30.9, -14.0):
        for z0, z1 in ((5.30, 8.00), (8.90, 11.10), (12.10, 13.45)):
            slits.append((snap(a), snap(a) + STEP_A, z0, z1))
    drum_wall(m, -90.0, 0.0, 0.0, PARAPET, ground + slits)
    drum_wall(m, -112.5, -90.0, 0.0, PARAPET, ground + slits)
    drum_glazing(m, ground, frame=(58, 56, 54), rows=3)
    drum_glazing(m, slits)
    # The crown over the roof, all round.
    drum_wall(m, -180.0, -112.5, ROOF, DRUM_TOP)
    drum_wall(m, -112.5, 180.0, PARAPET, DRUM_TOP)
    ring = [drum_point(-180 + i * STEP_A, drum_r(-180 + i * STEP_A) - 0.02, 0)[:2] for i in range(int(360 / STEP_A))]
    m.prism(ring, DRUM_TOP - 0.25, DRUM_TOP - 0.05, "Stucco", ROOFING, 0.7, sides=False, bottom=False)
    for a0 in np.arange(-180.0, 180.0, FLUTE):     # each flute's rounded cap
        pts = [drum_point(a0 + i * STEP_A, drum_r(a0 + i * STEP_A - (1e-6 if i == 4 else 0)) - 0.04, DRUM_TOP + 0.02) for i in range(5)]
        m.tube(pts, 0.07, "Stucco", TRIM, 0.25, sides=6)
    # Inside the ground floor's glass: a dim warm lobby wall.
    back = [drum_point(a, R - 1.6, 0)[:2] for a in np.linspace(-125, 5, 27)]
    for a, b in zip(back[:-1], back[1:]):
        m.quad((*a, 0), (*b, 0), (*b, 3.2), (*a, 3.2), "Stucco", (150, 120, 92), 0.5)


# --- The pylon -----------------------------------------------------------------------

E = np.array([math.cos(PHI), math.sin(PHI), 0.0])
S = np.cross(UP, E)            # to the right as you face its front
C = np.array([CX, CY, 0.0])


def along(m, poly, r0, r1, colour=WHITE, alpha=0.2):
    """A convex outline (s, z), anticlockwise seen from the front, carried from
    radius r0 to r1."""
    P = lambda s, r, z: C + S * s + E * r + UP * z
    for i in range(1, len(poly) - 1):
        m.tri(P(poly[0][0], r1, poly[0][1]), P(poly[i][0], r1, poly[i][1]), P(poly[i + 1][0], r1, poly[i + 1][1]), "Stucco", colour, alpha)
        m.tri(P(poly[0][0], r0, poly[0][1]), P(poly[i + 1][0], r0, poly[i + 1][1]), P(poly[i][0], r0, poly[i][1]), "Stucco", colour, alpha)
    for (sa, za), (sb, zb) in zip(poly, poly[1:] + poly[:1]):
        m.quad(P(sa, r1, za), P(sa, r0, za), P(sb, r0, zb), P(sb, r1, zb), "Stucco", colour, alpha)


def pylon(m):
    t = PYL_T
    along(m, [(-t, 0.0), (t, 0.0), (t, DRUM_TOP - 0.3), (-t, DRUM_TOP - 0.3)], 6.0, PYL_FRONT)
    along(m, [(-t, DRUM_TOP - 0.3), (t, DRUM_TOP - 0.3), (t, PYL_EAVE), (0.0, PYL_RIDGE), (-t, PYL_EAVE)], 0.8, PYL_FRONT)
    # Its front's flutes: a raised middle rib to a point, a lower one each side.
    along(m, [(-0.36, 4.55), (0.36, 4.55), (0.36, 20.6), (0.0, 22.25), (-0.36, 20.6)], PYL_FRONT, PYL_FRONT + 0.30)
    for s0, s1 in ((-0.95, -0.60), (0.60, 0.95)):
        along(m, [(s0, 4.55), (s1, 4.55), (s1, 19.0), ((s0 + s1) / 2, 19.6), (s0, 19.0)], PYL_FRONT, PYL_FRONT + 0.15)
    for s0, s1 in ((-0.19, -0.08), (0.08, 0.19)):
        along(m, [(s0, 4.55), (s1, 4.55), (s1, 20.4), (s0, 20.4)], PYL_FRONT + 0.30, PYL_FRONT + 0.36, TRIM)
    # The thin ribs down its flanks, near the front.
    for side in (-1, 1):
        for k, back in enumerate((0.35, 0.85, 1.35)):
            a, b = sorted((side * t, side * (t + 0.11)))
            along(m, [(a, 4.55), (b, 4.55), (b, 19.3 - k * 0.2), (a, 19.3 - k * 0.2)], PYL_FRONT - back - 0.2, PYL_FRONT - back, TRIM)
    # The tall lamp at its foot, over the marquee.
    f = Face((C + E * (PYL_FRONT + 0.36))[:2], E[:2])
    f.box(m, -0.14, 0.14, 4.75, 6.25, 0.0, 0.16, "Neon", NEON_SIGN, 0.5)
    for u in (-0.17, 0.0, 0.17):
        f.box(m, u - 0.015, u + 0.015, 4.65, 6.35, 0.14, 0.19, "Paint", IRON, 0.5)
    for z in (4.65, 6.30):
        f.box(m, -0.19, 0.19, z, z + 0.06, 0.0, 0.20, "Paint", IRON, 0.5)


# --- The marquees, the awnings and PLYMOUTH -------------------------------------------

def band(m, a0, a1, r0, r1, z0, z1, mat, colour, alpha=0.2, caps=True):
    """A curved slab round the drum's centre."""
    n = max(2, int((a1 - a0) / 3))
    for i in range(n):
        a, b = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        P = drum_point
        m.quad(P(a, r1, z0), P(b, r1, z0), P(b, r1, z1), P(a, r1, z1), mat, colour, alpha)
        m.quad(P(a, r1, z1), P(b, r1, z1), P(b, r0, z1), P(a, r0, z1), mat, colour, alpha)
        m.quad(P(a, r0, z0), P(b, r0, z0), P(b, r1, z0), P(a, r1, z0), mat, colour, alpha)
    if caps:
        for a, flip in ((a0, False), (a1, True)):
            q = [drum_point(a, r0, z0), drum_point(a, r1, z0), drum_point(a, r1, z1), drum_point(a, r0, z1)]
            m.quad(*(q[::-1] if flip else q), mat, colour, alpha)


MARQUEE_R = 8.20
MARQUEES = ((-121.0, -61.5, -97.0), (-45.5, -6.0, -26.5))     # from, to, the word's middle


def marquee(m):
    for a0, a1, mid in MARQUEES:
        band(m, a0, a1, R - 0.3, MARQUEE_R, 3.45, 4.55, "Stucco", CREAM)
        band(m, a0, a1, R - 0.3, MARQUEE_R + 0.06, 4.55, 4.66, "Stucco", TRIM)
        band(m, a0, a1, R - 0.3, MARQUEE_R + 0.05, 3.40, 3.47, "Stucco", TRIM)
        # PLYMOUTH in tall narrow letters, peach, a neon tube in each.
        sw = 0.17
        word, width = lay_out("PLYMOUTH", sw, gap=0.30, wide=0.56)
        arc_deg = min(31.0, (a1 - a0) - 6.0)
        hgt = min(0.70, math.radians(arc_deg) * MARQUEE_R / width)
        start = math.radians(mid) - width * hgt / 2 / MARQUEE_R
        for ox, strokes in word:
            def place(u, v, d, ox=ox):
                t = start + (ox + u) * hgt / MARQUEE_R
                rr = MARQUEE_R + d
                return (CX + rr * math.cos(t), CY + rr * math.sin(t), 4.00 - hgt / 2 + v * hgt)
            channel_letter(m, strokes, place, 0.09, PEACH, NEON_PEACH, sw, 0.010, sides=5, step=0.10, mat="Stucco")
        # A warm strip under its edge.
        band(m, a0 + 1, a1 - 1, MARQUEE_R - 0.12, MARQUEE_R - 0.05, 3.36, 3.40, "Neon", WARM, 0.5, caps=False)


def awning(m, a0, a1, r_in=MARQUEE_R - 0.1, r_out=9.35, z_in=3.34, z_out=2.92, stripe=0.62):
    """A striped canvas awning round the drum with a scalloped valance."""
    n = max(2, int(math.radians(a1 - a0) * r_out / stripe))
    for i in range(n):
        a, b = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        mid = (a + b) / 2
        for x, y in ((a, mid), (mid, b)):
            m.quad(drum_point(x, r_out, z_out), drum_point(y, r_out, z_out), drum_point(y, r_in, z_in), drum_point(x, r_in, z_in), "Fabric", CREAM, 0.9)
        pts = [a, a + (b - a) * 0.25, mid, a + (b - a) * 0.75, b]
        drops = [0.18, 0.25, 0.28, 0.25, 0.18]
        for (x, dx), (y, dy) in zip(zip(pts[:-1], drops[:-1]), zip(pts[1:], drops[1:])):
            m.quad(drum_point(x, r_out, z_out - dx + 0.07), drum_point(y, r_out, z_out - dy + 0.07), drum_point(y, r_out, z_out), drum_point(x, r_out, z_out), "Fabric", CREAM, 0.9)
            m.quad(drum_point(x, r_out, z_out - dx), drum_point(y, r_out, z_out - dy), drum_point(y, r_out, z_out - dy + 0.07), drum_point(x, r_out, z_out - dx + 0.07), "Fabric", PEACH, 0.9)
    for a in np.linspace(a0 + 3, a1 - 3, max(2, int((a1 - a0) / 18))):
        m.tube([drum_point(a, r_out - 0.12, 0.2), drum_point(a, r_out - 0.12, z_out)], 0.025, "Paint", (176, 140, 96), 0.35, sides=6)


# --- The back and the roof -------------------------------------------------------------

def rows_on(m, f, u0, u1, z_top, salt, spacing=3.4, width=1.7):
    """A plain wall with a window on each storey every few metres (the court,
    the ends)."""
    holes, wins = [], []
    u = u0 + 1.2
    while u + width < u1 - 0.8:
        for z0, z1 in ROWS:
            holes.append((u, u + width, z0, z1))
            wins.append((u, u + width, z0, z1))
        u += spacing
    f.wall(m, u0, u1, 0.0, z_top, holes)
    for k, (a, b, z0, z1) in enumerate(wins):
        sash(m, f, a, b, z0, z1, cols=4, salt=salt + k)
    coping(m, f, u0, u1, z_top)


def body(m):
    court21 = Face((0, DEPTH21), (0, 1))           # u = -x
    rows_on(m, court21, -COURT_X, 0.0, PARAPET, 100)
    courtp = Face((COURT_X, 0), (-1, 0))           # u = -y
    rows_on(m, courtp, -D, -DEPTH21, PARAPET_P, 200)
    south = Face((0, D), (0, 1))                   # u = -x
    rows_on(m, south, -W, -COURT_X, PARAPET_P, 300)
    east = Face((0, 0), (-1, 0))                   # u = -y
    holes = [(-1.3, 0.35, z0, z1) for z0, z1 in ROWS]
    holes += [(-u - 1.0, -u, z0, z1) for u in (9.0, 11.6) for z0, z1 in ROWS]
    east.wall(m, -DEPTH21, 0.35, 0.0, PARAPET, holes)
    for i, (z0, z1) in enumerate(ROWS):
        sash(m, east, -1.3, 0.30, z0, z1, cols=3, salt=400 + i)
        for k, u in enumerate((9.0, 11.6)):
            sash(m, east, -u - 1.0, -u, z0, z1, cols=2, salt=410 + i * 2 + k)
        # The open galleries on the side.
        z = z0 - 0.45
        east.box(m, -8.0, -3.4, z - 0.15, z, 0.0, 1.0, "Stucco", TRIM, 0.3)
        for u in np.arange(-8.0, -3.35, 0.23):
            east.box(m, u, u + 0.03, z, z + 1.0, 0.94, 0.98, "Stucco", FRAME, 0.1)
        east.box(m, -8.0, -3.4, z + 1.0, z + 1.06, 0.92, 1.0, "Stucco", FRAME, 0.1)
        east.box(m, -6.2, -5.2, z, z + 2.1, 0.0, 0.03, "Paint", (120, 130, 140), 0.4)
    coping(m, east, -DEPTH21, 0.0, PARAPET)
    # The roof, rounded at the corner, and what stands on it.
    plan = [(0, 0), (CX, 0)] + arc(CX, CY, R - 0.1, -90, 0)[1:] + [(W, CY), (W, D), (COURT_X, D), (COURT_X, DEPTH21), (0, DEPTH21)]
    m.prism(plan, ROOF - 0.2, ROOF, "Stucco", ROOFING, 0.8, sides=False, bottom=False)
    for x, y, w, d, h in ((14.0, 6.0, 2.2, 1.6, 0.9), (20.5, 7.5, 1.4, 1.4, 0.7), (33.0, 18.0, 1.8, 2.4, 1.1),
                          (33.5, 22.0, 1.8, 2.4, 1.1), (31.0, 27.5, 2.6, 1.8, 0.8), (6.0, 8.0, 1.2, 1.2, 0.5)):
        m.box((x, y, ROOF), (x + w, y + d, ROOF + h), "Paint", (184, 186, 188), 0.6, skip=("-z",))
    m.box((27.0, 14.0, ROOF), (30.0, 17.0, ROOF + 1.5), "Stucco", WHITE, 0.4, skip=("-z",))
    m.box((27.4, 14.4, ROOF + 1.5), (29.6, 16.6, ROOF + 1.56), "Glass", GLASS, 0.9)
    # The court's rounded two-storey porch in the inner corner, a railed deck on top.
    pts = [(COURT_X, DEPTH21)] + arc(COURT_X, DEPTH21, 4.2, 90, 180)
    m.prism(pts, 0.0, 6.4, "Stucco", WHITE, 0.25, smooth=40)
    m.wall_ring(np.asarray([(COURT_X, DEPTH21)] + arc(COURT_X, DEPTH21, 4.35, 90, 180), float), 3.0, 3.18, "Stucco", TRIM, 0.3, smooth=40)
    for z0, z1 in ((0.3, 2.7), (3.6, 5.6)):
        m.wall_ring(np.asarray([(COURT_X, DEPTH21)] + arc(COURT_X, DEPTH21, 4.22, 100, 170), float), z0, z1, "Glass", GLASS, 0.3, smooth=40)
    rail_pts = arc(COURT_X, DEPTH21, 4.0, 90, 180, 24)
    m.tube([(x, y, 7.4) for x, y in rail_pts], 0.035, "Stucco", FRAME, 0.1)
    for x, y in rail_pts[::2]:
        m.tube([(x, y, 6.4), (x, y, 7.4)], 0.022, "Paint", FRAME, 0.4, sides=5)


# --- The pool court --------------------------------------------------------------------

POOL_PLAN = [(9.0, 21.0), (13.0, 19.8), (17.5, 20.6), (19.2, 23.0), (18.4, 25.6), (15.4, 26.2), (14.0, 28.6),
             (10.6, 29.6), (7.6, 28.2), (6.8, 25.0), (7.4, 22.4)]


def court(m):
    """Checkered paving round the pool, a garden wall on the open sides."""
    step = 1.1
    nx, ny = int(COURT_X / step), int((D - DEPTH21) / step)
    dx, dy = COURT_X / nx, (D - DEPTH21) / ny
    for i in range(nx):
        for j in range(ny):
            x, y = i * dx, DEPTH21 + j * dy
            m.quad((x, y, 0.06), (x + dx, y, 0.06), (x + dx, y + dy, 0.06), (x, y + dy, 0.06), "Stucco",
                   (214, 198, 170) if (i + j) % 2 else (160, 112, 86), 0.6)
    pool = np.asarray(POOL_PLAN, float)
    mid = pool.mean(0)
    smooth = []
    for i in range(len(pool)):
        p0, p1, p2, p3 = pool[i - 1], pool[i], pool[(i + 1) % len(pool)], pool[(i + 2) % len(pool)]
        for t in np.linspace(0, 1, 6)[:-1]:
            smooth.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    m.prism(smooth, 0.06, 0.09, "Stucco", POOL, 0.0, sides=False, bottom=False)
    rim = [mid + (p - mid) * 1.06 for p in smooth]
    m.prism(rim, 0.06, 0.20, "Stone", MARBLE, 0.2, holes=[smooth], bottom=False)
    m.tube([(*(mid + (p - mid) * 0.985), 0.12) for p in smooth], 0.02, "Neon", POOL_LIGHT, 0.5, sides=5, closed=True)
    for x, y in ((11.0, 23.0), (15.5, 23.5), (10.5, 27.0)):
        m.light(kind="point", at=[x, y, 0.9], colour=list(POOL_LIGHT), lumens=260, reach=6.0)
    for x, y in ((3.6, 20.0), (3.6, 27.0), (21.5, 26.5), (16.5, 31.2)):
        parts.umbrella(m, x, y, 1.35, 0.06, WARM, CREAM, WARM, 140, trim=PEACH)
    for y0 in (19.0, 22.0, 25.0, 28.0):     # sun loungers
        m.box((4.9, y0, 0.3), (6.6, y0 + 0.75, 0.45), "Stucco", PEACH, 0.3)
        m.box((4.9, y0, 0.45), (5.3, y0 + 0.75, 0.85), "Stucco", PEACH, 0.3)
    m.box((-0.1, DEPTH21, 0.0), (0.2, D, 2.8), "Stucco", WHITE, 0.45)
    m.box((0.2, D - 0.3, 0.0), (COURT_X, D, 2.8), "Stucco", WHITE, 0.45)
    for x, y, s in ((2.0, 16.5, 1.2), (2.0, 32.0, 1.6), (20.0, 32.2, 1.4), (22.0, 20.0, 1.0)):
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm", "at": [x, y, -0.2], "yaw": (x * 37) % 360, "scale": s})


# --- Foliage ---------------------------------------------------------------------------

GREENS = ((74, 120, 52), (92, 140, 58), (60, 104, 46), (108, 148, 66))
BARK = (104, 88, 70)


def leaf(m, at, size, rng):
    """One leaf (the mesh gives it both sides)."""
    a = unit(rng.normal(size=3))
    b = unit(np.cross(a, rng.normal(size=3)))
    colour = GREENS[int(rng.integers(len(GREENS)))]
    p = np.asarray(at, float)
    m.quad(p - a * size, p - b * size * 0.55, p + a * size, p + b * size * 0.55, "Leaf", colour, 1.0)


def hedge(m, x0, x1, y0, y1, z0, z1, rng):
    """A clipped hedge: a dark heart under a skin of small leaves."""
    m.box((x0 + 0.1, y0 + 0.1, z0), (x1 - 0.1, y1 - 0.1, z1 - 0.1), "Leaf", (44, 72, 34), 1.0, skip=("-z",))
    lx, ly, lz = x1 - x0, y1 - y0, z1 - z0
    for area, face in ((lx * lz, "s"), (lx * lz, "n"), (lx * ly, "t"), (ly * lz, "w"), (ly * lz, "e")):
        for _ in range(int(area * 130)):
            u, v = rng.random(), rng.random()
            p = {"s": (x0 + u * lx, y0, z0 + v * lz), "n": (x0 + u * lx, y1, z0 + v * lz), "t": (x0 + u * lx, y0 + v * ly, z1),
                 "w": (x0, y0 + u * ly, z0 + v * lz), "e": (x1, y0 + u * ly, z0 + v * lz)}[face]
            leaf(m, np.asarray(p) + rng.normal(0, 0.045, 3), 0.075, rng)


TREE_AT = (46.2, 2.6)      # in the corner's planter; three panoramas agree


def street_tree(m, rng):
    """The broad tree at the corner on Park Avenue, to about 8 m."""
    x, y = TREE_AT
    m.tube([(x, y, 0.0), (x + 0.05, y, 1.6), (x, y - 0.05, 3.2)], 0.17, "Stucco", BARK, 0.8, sides=9)
    clumps = [(0.0, 0.0, 6.6, 1.6), (1.6, 0.9, 5.6, 1.5), (-1.5, 1.0, 5.5, 1.4), (0.4, -1.8, 5.5, 1.5), (0.2, 1.9, 5.2, 1.4),
              (-1.3, -1.1, 5.0, 1.3), (1.5, -0.9, 4.8, 1.3), (0.0, 0.3, 4.6, 1.5), (-0.2, -0.2, 7.2, 1.0)]
    for dx, dy, z, r in clumps:
        m.tube([(x, y, 3.0), (x + dx * 0.5, y + dy * 0.5, (z + 3.0) / 2), (x + dx, y + dy, z)], 0.045, "Stucco", BARK, 0.8, sides=5)
        for _ in range(int(330 * r)):
            d = unit(rng.normal(size=3)) * r * rng.random() ** 0.25
            leaf(m, (x + dx + d[0], y + dy + d[1], z + d[2] * 0.75), 0.15, rng)
    m.box((44.9, 0.4, 0.0), (47.5, 4.9, 0.18), "Stucco", (214, 184, 70), 0.6, skip=("-z",))
    hedge(m, 45.05, 47.35, 0.55, 4.75, 0.18, 0.68, rng)


def house_number(m):
    """336, on the wall between the umbrellas and the doors."""
    shapes = {
        "3": [[(0.05, 0.88), (0.22, 1.0), (0.44, 0.96), (0.52, 0.78), (0.40, 0.58), (0.22, 0.52), (0.42, 0.46), (0.54, 0.26), (0.44, 0.06), (0.22, 0.0), (0.05, 0.12)]],
        "6": [[(0.48, 0.96), (0.28, 0.92), (0.12, 0.70), (0.06, 0.40), (0.10, 0.12), (0.30, 0.0), (0.48, 0.10), (0.53, 0.30), (0.44, 0.48), (0.28, 0.52), (0.10, 0.40)]],
    }
    hgt, x = 0.24, 31.05
    for ch in "336":
        for line in shapes[ch]:
            m.tube([tuple(FRONT.p(x + u * hgt, 2.05 + v * hgt, 0.02)) for u, v in line], 0.014, "Paint", IRON, 0.5, sides=5)
        x += hgt * 0.72


# --- The street: terrace, planting, the pole sign ---------------------------------------

RAIL = ([(22.6, 0.0), (22.6, -2.55), (31.7, -2.55)],
        [(34.8, -2.55), (39.3, -2.55)] + arc(39.3, 2.4, 4.95, -90, 0)[1:] + [(44.25, 3.4), (41.0, 3.4)])


def balustrade(m, path):
    """The terrace's white marble rail: square posts on a low plinth under a flat cap."""
    for a, b in zip(path[:-1], path[1:]):
        a, b = np.array([*a, 0.0]), np.array([*b, 0.0])
        L = float(np.linalg.norm(b - a))
        t = (b - a) / L
        f = Face(a[:2], (t[1], -t[0]))
        if float(f.u @ t) < 0:
            f = Face(b[:2], (-t[1], t[0]))
        f.box(m, -0.10, L + 0.10, 0.0, TERRACE + 0.10, -0.14, 0.14, "Stone", MARBLE, 0.3)
        f.box(m, -0.14, L + 0.14, TERRACE + 0.90, TERRACE + 1.00, -0.15, 0.15, "Stone", MARBLE, 0.2)
        n = max(1, int(round(L / 0.52)))
        for i in range(n + 1):
            u = L * i / n
            f.box(m, u - 0.10, u + 0.10, TERRACE + 0.10, TERRACE + 0.90, -0.08, 0.08, "Stone", MARBLE, 0.25, skip=("top", "bottom"))


def terrace(m):
    floor = [(22.6, -2.55), (39.3, -2.55)] + arc(39.3, 2.4, 4.95, -90, 0)[1:] + [(44.25, 3.4), (40.6, 3.4)] + \
            arc(CX, CY, R - 0.4, -33, -90)[1:] + [(22.6, 0.0)]
    m.prism(floor, 0.0, TERRACE, "Stone", FLOOR, 0.3, bottom=False)
    for path in RAIL:
        balustrade(m, path)
    # The mat before the doors, running out between the rails.
    m.box((32.0, -2.9, TERRACE), (34.5, 0.2, TERRACE + 0.02), "Stucco", (112, 100, 88), 0.9, skip=("-z",))
    m.box((31.8, -2.9, 0.0), (34.7, -2.55, TERRACE), "Stone", FLOOR, 0.3, skip=("-z",))
    # Umbrellas, lit, with tables under them.
    for x, y in ((25.0, -1.30), (28.6, -1.30), (40.4, -1.10), (43.0, 1.0)):
        parts.umbrella(m, x, y, 1.20, TERRACE, WARM, CREAM, WARM, 110, trim=PEACH)
    for x, y, yaw in ((24.3, -1.3, 0), (25.8, -1.2, 180), (27.9, -1.3, 10), (29.4, -1.25, 185), (36.6, -1.4, 0),
                      (40.0, -1.0, 20), (43.2, 0.9, 92)):
        m.props.append({"kind": "BistroSet", "at": [x, y, TERRACE], "yaw": yaw, "scale": 1.0})
    # Palms in white pots by the doors, the pylon and along the terrace.
    for x, y, s in ((31.3, -0.75, 0.55), (35.4, -1.1, 0.55), (37.9, -1.6, 0.50), (42.9, 2.6, 0.55), (23.4, -0.9, 0.40)):
        m.props.append({"kind": "StonePlanter", "at": [x, y, TERRACE], "yaw": 0, "scale": 1.15})
        m.props.append({"kind": "TropicalPlants_17", "at": [x, y, TERRACE + 0.75], "yaw": (x * 71) % 360, "scale": s})


def planting(m):
    """Clipped hedges and tall palms before the east wing; the row of slim palms
    along Park Avenue."""
    rng = np.random.default_rng(1940)
    for x0, x1, h in ((0.2, 4.0, 1.5), (4.4, 9.6, 1.9), (10.1, 15.0, 1.6), (15.4, 19.0, 2.1)):
        hedge(m, x0, x1, -1.55, -0.35, 0.0, h * 0.55, rng)
        hedge(m, x0 + 0.15, x1 - 0.15, -1.25, -0.55, h * 0.55, h, rng)
    street_tree(m, rng)
    house_number(m)
    for x in (1.5, 5.6, 8.6, 12.4, 16.8, 20.8):
        m.props.append({"kind": "TropicalPlants_17", "at": [x, -1.8, 0.0], "yaw": (x * 53) % 360, "scale": 0.55})
    for x, y, s in ((8.2, -2.7, 1.55), (13.8, -3.0, 1.75), (2.0, -2.6, 1.2)):
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm", "at": [x, y, -0.2], "yaw": (x * 41) % 360, "scale": s})
    for k, y in enumerate((14.2, 17.4, 20.6, 23.8, 27.6, 32.6)):
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm", "at": [W + 1.25, y, -0.2], "yaw": k * 97 % 360, "scale": 1.05})
        m.box((W + 0.2, y - 0.9, 0.0), (W + 1.5, y + 0.9, 0.12), "Ground", (120, 90, 66), GROUND["mulch"], skip=("-z",))
    m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm", "at": [42.9, 6.0, -0.2], "yaw": 210, "scale": 0.7})
    for y in (15.8, 22.2, 29.0 - 0.9):
        m.props.append({"kind": "StonePlanter", "at": [W + 0.55, y, 0.04], "yaw": 0, "scale": 1.0})
        m.props.append({"kind": "TropicalPlants_17", "at": [W + 0.55, y, 0.66], "yaw": (y * 83) % 360, "scale": 0.45})
    # The paving: the sidewalks run up to the walls.
    m.box((-0.2, -4.6, 0.0), (W + 4.4, -0.0, 0.03), "Stucco", SIDEWALK, 0.95, skip=("-z",))
    m.box((W, 0.0, 0.0), (W + 4.4, D + 0.3, 0.03), "Stucco", SIDEWALK, 0.95, skip=("-z",))
    m.box((-0.05, 0.0, -0.8), (W, DEPTH21, 0.0), "Stucco", (176, 172, 164), 0.9, skip=("-z", "+z"))
    m.box((COURT_X, DEPTH21, -0.8), (W, D, 0.0), "Stucco", (176, 172, 164), 0.9, skip=("-z", "+z"))


def word(m, f, text, u_mid, z0, hgt, max_w, d, face, neon, sw=0.22, tube=0.005, wide=0.68, depth=0.035):
    """A word on a flat face, centred on u_mid, its foot at z0."""
    glyphs, width = lay_out(text, sw, gap=0.20, wide=wide)
    h = min(hgt, max_w / width)
    start = u_mid - width * h / 2
    for ox, strokes in glyphs:
        place = lambda u, v, dd, ox=ox: tuple(f.p(start + (ox + u) * h, z0 + v * h, d + dd))
        if strokes:
            channel_letter(m, strokes, place, depth, face, neon, sw, tube, sides=4, step=0.25, mat="Stucco")


SIGN_AT = (41.92, -1.43)


def pole_sign(m):
    """The old sign at the corner: PLYMOUTH HOTEL, PRIVATE POOL IN PATIO, on a
    stepped board on a white post; the restaurant's panel below."""
    n = unit([1.0, -1.0, 0.0])
    x, y = SIGN_AT
    m.tube([(x, y, 0.0), (x, y, 3.2)], 0.09, "Stucco", FRAME, 0.1, sides=10)
    board = (198, 205, 214)
    navy = (30, 40, 70)
    for side in (n, -n):
        f = Face((x, y), side[:2])
        f.box(m, -1.20, 1.20, 3.90, 4.55, 0.0, 0.09, "Stucco", board, 0.1, skip=("back",))
        f.box(m, -0.92, 0.92, 3.38, 3.90, 0.0, 0.09, "Stucco", board, 0.1, skip=("back",))
        f.box(m, -0.74, 0.74, 2.90, 3.38, 0.0, 0.09, "Stucco", board, 0.1, skip=("back",))
        word(m, f, "PLYMOUTH", 0.0, 4.02, 0.40, 2.20, 0.09, navy, NEON_SIGN)
        word(m, f, "HOTEL", 0.0, 3.47, 0.38, 1.66, 0.09, navy, NEON_SIGN)
        word(m, f, "PRIVATE POOL", 0.0, 3.17, 0.17, 1.34, 0.09, navy, NEON_PEACH, tube=0.003, depth=0.02)
        word(m, f, "IN PATIO", 0.0, 2.96, 0.17, 1.10, 0.09, navy, NEON_PEACH, tube=0.003, depth=0.02)
        f.box(m, -0.34, 0.34, 1.00, 2.72, 0.06, 0.12, "Stucco", (240, 240, 236), 0.1, skip=("back",))
        for text, z in (("BLUE", 2.25), ("RIBBON", 1.85), ("SUSHI", 1.45)):
            word(m, f, text, 0.0, z, 0.20, 0.56, 0.12, IRON, (235, 240, 255), tube=0.003, depth=0.006)


# --- Night -----------------------------------------------------------------------------

def lighting(m):
    """Warm light up the white walls from the marquees and the planting, as the
    night photographs show; the pylon lit up its whole height."""
    def rect(at, aim, width, lumens, reach, colour=UPLIGHT, height=0.15, barn=0.0):
        m.light(kind="rect", at=[float(v) for v in at], aim=[float(v) for v in aim], width=width, height=height,
                colour=list(colour), lumens=lumens, reach=reach, barn=barn)

    # Up the pylon: its front, then each flank.
    rect(C + E * (PYL_FRONT + 2.0) + UP * 4.9, -E * 0.14 + UP, 1.6, 480, 24.0)
    for side in (-1, 1):
        rect(C + E * (PYL_FRONT - 0.6) + S * side * (PYL_T + 1.4) + UP * 4.9, -S * side * 0.16 + UP, 1.2, 190, 18.0)
    # Up the drum either side, from the marquees.
    for a in (-104.0, -78.0, -34.0, -12.0):
        p = drum_point(a, MARQUEE_R + 0.45, 4.8)
        inward = unit(np.array([CX, CY, 4.8]) - p)
        rect(p, inward * 0.22 + UP, 2.2, 140, 13.0)
    # Up the east wing from behind the hedges, and up the slit blocks.
    for x in (6.0, 12.0, 18.4):
        rect((x, -1.7, 2.3), (0, 0.22, 1), 3.0, 180, 12.0)
    rect((25.9, -1.0, 4.9), (0, 0.18, 1), 4.0, 150, 11.0)
    rect((W + 1.0, 10.6, 4.9), (-0.18, 0, 1), 4.0, 150, 11.0)
    for y in (18.0, 26.0):
        rect((W + 1.7, y, 2.3), (-0.22, 0, 1), 3.0, 170, 12.0)
    # Warm light down under the awnings, where the doors are.
    for a in (-112.0, -92.0, -72.0, -28.0):
        m.light(kind="point", at=[float(v) for v in drum_point(a, MARQUEE_R + 0.35, 2.7)], colour=list(WARM), lumens=80, reach=4.5)
    # The pole sign's spill.
    n = unit([1.0, -1.0, 0.0])
    m.light(kind="point", at=[float(SIGN_AT[0] + n[0] * 0.8), float(SIGN_AT[1] + n[1] * 0.8), 3.7], colour=list(NEON_SIGN), lumens=18, reach=3.0)
    # What the street's own lamps and the windows' glow leave on the terrace's rail.
    for x, y in ((26.0, -4.2), (38.5, -4.3), (45.6, -0.8)):
        m.light(kind="point", at=[x, y, 1.9], colour=list(WARM), lumens=60, reach=4.0)


# How bright the lit neon is (M_LandmarkNeon's Brightness; the LED strips a third).
NEON_BRIGHTNESS = 6.0

LOT = [0.6, -4.8, W + 5.8, D + 0.6]
FOOTPRINT = [0.0, -2.8, W + 2.6, D]

PREVIEWS = {
    "front": dict(eye=(W + 40.0, -41.0, 6.0), at=(W - 9.0, 7.0, 10.0), fov=33, night=False, size=(1400, 1000)),
    "north": dict(eye=(W / 2, -68.0, 8.0), at=(W / 2, 0.0, 9.0), fov=28, night=False, size=(1500, 850)),
    "park": dict(eye=(W + 66.0, D / 2 - 2.0, 8.0), at=(W, D / 2 - 2.0, 9.0), fov=28, night=False, size=(1500, 850)),
    "aerial": dict(eye=(-22.0, 62.0, 52.0), at=(22.0, 12.0, 4.0), fov=40, night=False, size=(1400, 1000)),
    "night": dict(eye=(W + 22.0, -30.0, 2.2), at=(W - 8.0, 4.0, 9.0), fov=48, night=True, size=(1400, 1000)),
}


def build():
    m = Mesh()
    front_21(m)
    end_bay(m)
    front_park(m)
    drum(m)
    pylon(m)
    marquee(m)
    awning(m, -123.0, -61.5)
    awning(m, -45.5, 4.0)
    body(m)
    court(m)
    terrace(m)
    planting(m)
    pole_sign(m)
    lighting(m)
    return m


# Where it stands (the game's metres: x east, z south): OpenStreetMap way
# 255437948 moved 3 m to where the panoramas put the walls. "front_south" is the
# model's x = 0 end (the east end on 21st Street), "front_north" its x = W (the
# corner of Park Avenue).
SITE = {
    "front_south": [-1284.11, -3774.99],
    "front_north": [-1322.78, -3790.88],
    "back_hint": [-1316.54, -3753.80],
}
