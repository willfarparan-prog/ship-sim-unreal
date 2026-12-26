"""The Cardozo Hotel, 1300 Ocean Drive, Miami Beach (Henry Hohauser, 1939), on the
corner of 13th Street, as it is today.

Its measurements, and where they come from:
  - the footprint (a front wing, a court open to 13th Street, a back wing):
    OpenStreetMap way 380861903;
  - the Ocean Drive front and the 13th Street face: triangulated and unprojected
    from Google Street View panoramas of August 2026 (two viewpoints agree to
    about 10 cm on the front), camera height taken as 2.5 m: the parapets, the
    two rows of windows and their eyebrows, the pink stone bay, the medallions,
    the flagpoles and their corbels, the sign, the porch canopy and columns,
    the corner radius (3.2 m);
  - the layout of the ground floor (open porch to the south, glazed to the
    north): the same panoramas and the 1980 HABS photograph (FL-322);
  - estimates (not measurable from the street): wall depths and projections,
    the back wing, the court, the roof.
The look, from those panoramas, photographs on Wikimedia Commons and the hotel's
own pictures: white stucco, cream medallions, salmon awnings, white umbrellas.

At night, as in the hotel's photographs: rose-pink light up the piers of both
faces, the white letters of CARDOZO HOTEL, warm windows, the porch lamplit with
strings of bulbs along its stone rail.
"""
import math

import numpy as np

from kit import GROUND, arc, unit
from kit import Mesh
from letters import channel_letter, lay_out
from plymouth import hedge, leaf
import parts

# --- Measurements (m) --------------------------------------------------------------
W = 27.8                  # the Ocean Drive front: the 13th Street corner (x = 0) north
D = 38.3                  # the back of the back wing
SOUTH = 15.6              # the front wing's face on 13th Street runs this far back
COURT = (15.3, 25.85)     # the court: x from the south face in to here, y to here
BACK_X = 3.25             # the back wing's face on 13th Street
XC = W / 2                # the front's middle
YS = 8.05                 # the 13th Street face's middle (its stone bay)
R = 3.2                   # the rounded corners on the street
R_SW = 3.0                # and the one into the court

PORCH = 0.60              # the porch floor over the sidewalk
CANOPY = (4.15, 4.70)     # the slab over the porch, bottom and top
CANOPY_OUT = 1.0
ROOF = 12.35
PARAPET_WING = 12.95
PARAPET_MID = 13.45       # the middle bays stand higher
ROWS = ((6.07, 7.55), (9.07, 10.55))       # windows: sill, head
BROWS = ((7.70, 8.08), (10.75, 11.20))     # the eyebrows over them
LINES = (8.90, 9.17)      # the thin ridges between the storeys
LEDGE = (5.73, 6.06)      # the stone ledge under the middle windows
MID = 5.5                 # half the middle section's width on the front

SIGN_Z = (4.96, 5.49)
SIGN_HALF = 3.33

# --- Colours (sRGB) -----------------------------------------------------------------
WHITE = (240, 239, 234)
TRIM = (236, 235, 230)
FRAME = (234, 234, 230)
GLASS = (120, 140, 156)
PINK = (204, 160, 148)        # the keystone: bay, ledge, columns, rail
PINK_PALE = (214, 176, 164)
CREAM = (236, 222, 180)       # the medallions
AWNING = (222, 142, 128)
CANVAS = (244, 241, 232)
METAL = (196, 198, 200)
DARK = (48, 46, 46)
SIDEWALK = (196, 134, 118)
ROOFING = (196, 194, 188)
WARM = (255, 190, 122)
ROSE = (255, 38, 84)          # the uplights
SIGN_FACE = (188, 172, 134)
SIGN_SIDE = (100, 88, 66)
SIGN_NEON = (238, 242, 255)
POT = (236, 236, 232)

UP = np.array([0.0, 0.0, 1.0])


# --- The street faces as one line in plan ---------------------------------------------

def _line(p0, p1):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    return {"len": float(np.linalg.norm(p1 - p0)), "p0": p0, "t": unit(p1 - p0)}


def _arc(c, r, a0, a1):
    return {"len": r * math.radians(a1 - a0), "c": np.array(c, float), "r": r, "a0": a0, "a1": a1}


# Walked so that s runs left to right as you face each wall, the street outside:
# the court's wall, round into 13th Street, round the corner, along Ocean Drive,
# round the north corner and back up the north side.
SEGMENTS = (
    ("court", _line((COURT[0], SOUTH), (R_SW, SOUTH))),
    ("sw", _arc((R_SW, SOUTH - R_SW), R_SW, 90, 180)),
    ("south", _line((0.0, SOUTH - R_SW), (0.0, R))),
    ("se", _arc((R, R), R, 180, 270)),
    ("front", _line((R, 0.0), (W - R, 0.0))),
    ("ne", _arc((W - R, R), R, 270, 360)),
    ("north", _line((W, R), (W, D))),
)
START = {}
_s = 0.0
for _name, _seg in SEGMENTS:
    START[_name] = _s
    _s += _seg["len"]
LENGTH = _s


def at(s):
    """The point and the way out of the wall at s."""
    for name, seg in SEGMENTS:
        if s <= START[name] + seg["len"] + 1e-9 or name == "north":
            u = min(max(s - START[name], 0.0), seg["len"])
            if "c" in seg:
                a = math.radians(seg["a0"]) + u / seg["r"]
                n = np.array([math.cos(a), math.sin(a)])
                return seg["c"] + n * seg["r"], n
            t = seg["t"]
            return seg["p0"] + t * u, np.array([t[1], -t[0]])


def P(s, z, d=0.0):
    p, n = at(s)
    return np.array([p[0] + n[0] * d, p[1] + n[1] * d, z])


def FX(x):
    """s at x along the front."""
    return START["front"] + x - R


def SY(y):
    """s at y along the 13th Street face."""
    return START["south"] + (SOUTH - R_SW) - y


def SA(name, deg):
    """s at an angle round a corner."""
    seg = dict(SEGMENTS)[name]
    return START[name] + seg["r"] * math.radians(deg - seg["a0"])


def NY(y):
    return START["north"] + y - R


def marks(s0, s1, step=0.42):
    """s from s0 to s1 through every joint, finely enough round the corners."""
    out = {round(s0, 5), round(s1, 5)}
    for name, seg in SEGMENTS:
        a, b = START[name], START[name] + seg["len"]
        out |= {round(v, 5) for v in (a, b) if s0 < v < s1}
        if "c" in seg:
            n = int(math.ceil(seg["len"] / step))
            out |= {round(a + seg["len"] * i / n, 5) for i in range(1, n) if s0 < a + seg["len"] * i / n < s1}
    return sorted(out)


def sheet(m, s0, s1, z0, z1, d, mat, colour, alpha=0.3):
    """A surface following the wall at d out from it."""
    k = marks(s0, s1)
    for a, b in zip(k[:-1], k[1:]):
        m.quad(P(a, z0, d), P(b, z0, d), P(b, z1, d), P(a, z1, d), mat, colour, alpha)


def strip(m, s0, s1, z0, z1, d0, d1, mat, colour, alpha=0.25, ends=True):
    """A solid band following the wall, from d0 to d1 out from it."""
    k = marks(s0, s1)
    for a, b in zip(k[:-1], k[1:]):
        m.quad(P(a, z0, d1), P(b, z0, d1), P(b, z1, d1), P(a, z1, d1), mat, colour, alpha)
        m.quad(P(a, z1, d1), P(b, z1, d1), P(b, z1, d0), P(a, z1, d0), mat, colour, alpha)
        m.quad(P(a, z0, d0), P(b, z0, d0), P(b, z0, d1), P(a, z0, d1), mat, colour, alpha)
    if ends:
        m.quad(P(s0, z0, d0), P(s0, z0, d1), P(s0, z1, d1), P(s0, z1, d0), mat, colour, alpha)
        m.quad(P(s1, z0, d1), P(s1, z0, d0), P(s1, z1, d0), P(s1, z1, d1), mat, colour, alpha)


def wall(m, s0, s1, z0, z1, holes=(), colour=WHITE, alpha=0.2, deep=0.18, mat="Stucco"):
    """The wall from s0 to s1 with its openings (sa, sb, za, zb) and reveals."""
    ss = sorted({*marks(s0, s1), *[round(h[i], 5) for h in holes for i in (0, 1) if s0 < h[i] < s1]})
    zs = sorted({z0, z1, *[h[i] for h in holes for i in (2, 3) if z0 < h[i] < z1]})
    for a, b in zip(ss[:-1], ss[1:]):
        for c, e in zip(zs[:-1], zs[1:]):
            ms, mz = (a + b) / 2, (c + e) / 2
            if not any(h[0] < ms < h[1] and h[2] < mz < h[3] for h in holes):
                m.quad(P(a, c), P(b, c), P(b, e), P(a, e), mat, colour, alpha)
    for a, b, c, e in holes:
        if not (s0 - 1e-6 <= a and b <= s1 + 1e-6 and z0 - 1e-6 <= c and e <= z1 + 1e-6):
            continue
        m.quad(P(a, c, -deep), P(a, c), P(a, e), P(a, e, -deep), mat, colour, alpha)
        m.quad(P(b, c), P(b, c, -deep), P(b, e, -deep), P(b, e), mat, colour, alpha)
        k = marks(a, b)
        for u, v in zip(k[:-1], k[1:]):
            m.quad(P(u, e), P(v, e), P(v, e, -deep), P(u, e, -deep), mat, colour, alpha)
            m.quad(P(u, c, -deep), P(v, c, -deep), P(v, c), P(u, c), mat, colour, alpha)


def room(a, z):
    """Which room is behind a pane (Glass's alpha), the same every build."""
    return (math.sin(a * 12.9898 + z * 78.233) * 43758.5453) % 1.0


def casement(m, sa, sb, za, zb, lights=4, rows=4, deep=0.18, sill=True):
    """A steel window: `lights` narrow casements side by side, each barred."""
    d = -deep
    light = room(sa, za)          # one room behind the whole window
    sheet(m, sa, sb, za, zb, d, "Glass", GLASS, light)
    t = 0.05

    def bar(a, b, c, e, out):
        strip(m, a, b, c, e, d, d + out, "Stucco", FRAME, 0.1)

    bar(sa, sb, za, za + t, 0.07)
    bar(sa, sb, zb - t, zb, 0.07)
    for i in range(lights + 1):
        a = sa + (sb - sa) * i / lights
        wide = 0.05 if i in (0, lights) else 0.07
        a0 = min(max(a - wide / 2, sa), sb - wide)
        bar(a0, a0 + wide, za, zb, 0.06)
    for j in range(1, rows):
        z = za + (zb - za) * j / rows
        bar(sa, sb, z - 0.011, z + 0.011, 0.03)
    if sill:
        strip(m, sa - 0.05, sb + 0.05, za - 0.09, za, -0.02, 0.07, "Stucco", TRIM, 0.2)


# --- The street faces ------------------------------------------------------------------

def front_windows():
    """(sa, sb, za, zb, lights) for every window above the porch."""
    out = []
    lo, hi = ROWS
    for z0, z1 in ROWS:
        out.append((FX(XC - 0.90), FX(XC + 0.90), z0, z1, 4))                 # in the stone bay
        for side in (-1, 1):
            a, b = sorted((XC + side * 1.63, XC + side * 2.05))
            out.append((FX(a), FX(b), z0 + 0.03, z1 + 0.02, 1))               # slits
            a, b = sorted((XC + side * 2.82, XC + side * 4.63))
            out.append((FX(a), FX(b), z0 + 0.05, z1 + 0.03, 4))               # the pavilion's
        out.append((FX(XC + 6.60), FX(XC + 8.55), z0 - 0.03, z1 - 0.13, 4))   # north wing
    for c in (-7.65, -5.87):                                                   # south wing: small
        out.append((FX(XC + c - 0.25), FX(XC + c + 0.25), 6.82, 7.62, 2))
        out.append((FX(XC + c - 0.25), FX(XC + c + 0.25), 9.85, 10.68, 2))
    # 13th Street: the bay's pair, then a single each side.
    for z0, z1 in ROWS:
        out.append((SY(YS + 1.12), SY(YS + 0.08), z0, z1, 3))
        out.append((SY(YS - 0.08), SY(YS - 1.12), z0, z1, 3))
        for y in (YS - 2.55, YS + 2.55):
            out.append((SY(y + 0.47), SY(y - 0.47), z0 - 0.03, z1 - 0.05, 3))
        # The corners' ribbons, five lights round each curve.
        out.append((SA("se", 194), SA("se", 265), z0 - 0.04, z1 - 0.07, 5))
        out.append((SA("ne", 275), SA("ne", 346), z0 - 0.04, z1 - 0.07, 5))
        out.append((SA("sw", 104), SA("sw", 172), z0 - 0.04, z1 - 0.07, 5))
        # The north side and the court.
        for y in (6.0, 10.4, 14.8, 19.2, 23.6, 28.0, 32.4):
            out.append((NY(y - 0.75), NY(y + 0.75), z0 - 0.03, z1 - 0.10, 3))
        for x in (6.0, 10.0, 13.6):
            s = START["court"] + COURT[0] - x
            out.append((s - 0.6, s + 0.6, z0 - 0.03, z1 - 0.10, 3))
    return out


def upper_walls(m):
    wins = front_windows()
    holes = [w[:4] for w in wins]
    z0 = CANOPY[1]
    mid0, mid1 = FX(XC - MID), FX(XC + MID)
    bay0, bay1 = SY(YS + 4.9), SY(YS - 4.9)
    for a, b, top in ((0.0, bay0, PARAPET_WING), (bay0, bay1, PARAPET_WING + 0.3), (bay1, mid0, PARAPET_WING),
                      (mid0, mid1, PARAPET_MID), (mid1, LENGTH, PARAPET_WING)):
        wall(m, a, b, z0, top, holes)
        strip(m, a, b, top - 0.10, top + 0.03, -0.30, 0.07, "Stucco", TRIM, 0.3)
        sheet_back(m, a, b, ROOF, top)
    for sa, sb, za, zb, lights in wins:
        casement(m, sa, sb, za, zb, lights, sill=lights > 1)
    # The middle stands a little higher still.
    strip(m, FX(XC - 1.55), FX(XC + 1.55), PARAPET_MID, PARAPET_MID + 0.16, -0.30, 0.07, "Stucco", TRIM, 0.3)


def sheet_back(m, s0, s1, z0, z1):
    """The parapet's inner side."""
    k = marks(s0, s1)
    for a, b in zip(k[:-1], k[1:]):
        m.quad(P(b, z0, -0.30), P(a, z0, -0.30), P(a, z1, -0.30), P(b, z1, -0.30), "Stucco", TRIM, 0.4)


def eyebrows(m):
    """The wings' eyebrows, running on round the corners, and the thin ridges."""
    runs = ((START["court"] + 0.4, SY(YS + 4.9)), (SY(YS - 4.9), FX(XC - MID)), (FX(XC + MID), NY(11.0)))
    for a, b in runs:
        for z0, z1 in BROWS:
            strip(m, a, b, z1 - 0.14, z1, 0.0, 0.52, "Stucco", TRIM, 0.22)
            strip(m, a, b, z0, z1 - 0.14, 0.0, 0.24, "Stucco", TRIM, 0.22)
        for z in LINES:
            strip(m, a, b, z - 0.025, z + 0.025, 0.0, 0.045, "Stucco", TRIM, 0.3)
    # Plain eyebrows along the rest of the north side.
    for z0, z1 in BROWS:
        strip(m, NY(11.0), LENGTH, z1 - 0.12, z1, 0.0, 0.30, "Stucco", TRIM, 0.25)


def hood(m, sa, sb, z0, z1):
    """The rounded slab over one middle window."""
    r = 0.24
    strip(m, sa + r, sb - r, z1 - 0.20, z1, 0.0, 0.48, "Stucco", TRIM, 0.22, ends=False)
    strip(m, sa + r, sb - r, z0, z1 - 0.20, 0.0, 0.30, "Stucco", TRIM, 0.22, ends=False)
    for s_end, way in ((sa + r, -1), (sb - r, 1)):
        for depth, a, b in ((0.48, z1 - 0.20, z1), (0.30, z0, z1 - 0.20)):
            pts = [(s_end + way * r * math.sin(t), depth - r * (1 - math.cos(t))) for t in np.linspace(0, math.pi / 2, 7)]
            for (s0, d0), (s1, d1) in zip(pts[:-1], pts[1:]):
                q = [P(s0, a, d0), P(s1, a, d1), P(s1, b, d1), P(s0, b, d0)]
                if way < 0:
                    q = [q[1], q[0], q[3], q[2]]
                m.quad(*q, "Stucco", TRIM, 0.22)
                for z, flip in ((a, True), (b, False)):
                    tri = [P(s_end, z, 0.0), P(s0, z, d0), P(s1, z, d1)]
                    if flip != (way < 0):
                        tri = [tri[0], tri[2], tri[1]]
                    m.tri(*tri, "Stucco", TRIM, 0.22)
            m.quad(*[P(s_end, a, 0.0), P(s_end, a, depth - r), P(s_end, b, depth - r), P(s_end, b, 0.0)], "Stucco", TRIM, 0.22)


def stone_bay(m, s_of, mid, half_out, half_in, top, pairs):
    """The pink keystone bay: a frame up both sides, a panel of squared stone
    between the storeys, a hood over it. s_of(v) -> s; mid: its middle."""
    for side in (-1, 1):
        a, b = sorted((s_of(mid + side * half_in), s_of(mid + side * half_out)))
        strip(m, a, b, LEDGE[1], top, 0.0, 0.10, "Stone", PINK, 0.25)
        for f in (0.28, 0.72):          # the reeding
            c = a + (b - a) * f
            strip(m, c - 0.028, c + 0.028, LEDGE[1], top - 0.05, 0.10, 0.14, "Stone", PINK_PALE, 0.15)
    a, b = sorted((s_of(mid - half_in), s_of(mid + half_in)))
    z0, z1 = ROWS[0][1] + 0.05, ROWS[1][0] - 0.02
    sheet(m, a, b, z0, z1, 0.05, "Stone", PINK_PALE, 0.3)
    n = 4
    for i in range(1, n):
        c = a + (b - a) * i / n
        strip(m, c - 0.008, c + 0.008, z0, z1, 0.05, 0.056, "Stone", (150, 116, 108), 0.5)
    strip(m, a, b, (z0 + z1) / 2 - 0.008, (z0 + z1) / 2 + 0.008, 0.05, 0.057, "Stone", (150, 116, 108), 0.5)
    sheet(m, a, b, ROWS[1][1] + 0.05, top, 0.05, "Stone", PINK_PALE, 0.3)
    hood(m, *sorted((s_of(mid - half_out - 0.10), s_of(mid + half_out + 0.10))), top - 0.12, top + 0.22)


def disc(m, s, z, r, d0, d1, mat, colour, alpha=0.2, sides=28):
    """A round plaque standing on the wall (flat walls only)."""
    p, n = at(s)
    t = np.array([-n[1], n[0]])
    ring = lambda d, k: np.array([p[0] + n[0] * d + t[0] * r * math.cos(k), p[1] + n[1] * d + t[1] * r * math.cos(k), z + r * math.sin(k)])
    face = np.array([p[0] + n[0] * d1, p[1] + n[1] * d1, z])
    for i in range(sides):
        a, b = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
        m.tri(face, ring(d1, a), ring(d1, b), mat, colour, alpha)
        m.quad(ring(d0, a), ring(d0, b), ring(d1, b), ring(d1, a), mat, colour, alpha)


def medallion(m, s):
    disc(m, s, 12.05, 0.70, 0.0, 0.05, "Stucco", CREAM)
    disc(m, s, 12.05, 0.56, 0.05, 0.07, "Stucco", TRIM)
    disc(m, s, 12.05, 0.46, 0.07, 0.09, "Stucco", CREAM)
    disc(m, s, 12.05, 0.24, 0.09, 0.13, "Stucco", CREAM)


def corbel(m, s):
    """A flagpole's fluted bracket: three half rings, biggest at the top, on a stem."""
    p, n = at(s)
    base = math.atan2(n[1], n[0])
    for z0, z1, r in ((12.12, 12.32, 0.42), (11.82, 12.00, 0.33), (11.54, 11.69, 0.24)):
        pts = [(p[0] + r * math.cos(base + a), p[1] + r * math.sin(base + a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 15)]
        m.prism(pts, z0, z1, "Stucco", TRIM, 0.2, smooth=40)
    strip(m, s - 0.09, s + 0.09, 11.05, 12.12, 0.0, 0.10, "Stucco", TRIM, 0.2)


def flagpole(m, s, top, flag, size):
    p, n = at(s)
    x, y = p[0] + n[0] * 0.20, p[1] + n[1] * 0.20
    m.tube([(x, y, 12.3), (x, y, top)], 0.035, "Stucco", (232, 232, 232), 0.1, sides=8)
    m.tube([(x, y, top), (x, y, top + 0.12)], 0.06, "Stucco", (214, 182, 100), 0.1, sides=8)
    # The flag hangs from the hoist, drooping as it flies along the front.
    t = np.array([-n[1], n[0]])
    w, h = size
    cols, rows = 6, 13 if flag == "us" else 4

    def pt(i, j):
        f = i / cols
        out = 0.10 * math.sin(f * 7.0) * f
        return (x + t[0] * f * w * 0.82 + n[0] * out, y + t[1] * f * w * 0.82 + n[1] * out,
                top - 0.08 - h * j / rows - 0.55 * h * f ** 1.6)

    for i in range(cols):
        for j in range(rows):
            if flag == "us":
                colour = (178, 34, 52) if j % 2 == 0 else (238, 238, 236)
                if i < 3 and j < 7:
                    colour = (42, 50, 108)
            else:
                colour = (44, 88, 168)
                if 1 <= i <= 3 and 1 <= j <= 2:
                    colour = (232, 234, 240)
            m.quad(pt(i, j + 1), pt(i + 1, j + 1), pt(i + 1, j), pt(i, j), "Fabric", colour, 0.9)


def middle(m):
    """Ocean Drive's middle section: the stone bay and its ledge, the piers and
    hoods, the corbels, flags and medallions."""
    strip(m, FX(XC - MID), FX(XC + MID), LEDGE[0], LEDGE[1], 0.0, 0.16, "Stone", PINK, 0.25)
    stone_bay(m, lambda dx: FX(XC + dx), 0.0, 1.34, 0.92, 11.11, 1)
    for side in (-1, 1):
        for dx, out in ((1.50, 0.13), (2.33, 0.13)):
            s = FX(XC + side * dx)
            strip(m, s - 0.07, s + 0.07, LEDGE[1], 11.55, 0.0, out, "Stucco", TRIM, 0.2)
        for z0, z1 in BROWS:
            hood(m, *sorted((FX(XC + side * 2.57), FX(XC + side * 5.11))), z0, z1 + 0.02)
        s = FX(XC + side * (MID + 0.04))
        strip(m, s - 0.04, s + 0.04, CANOPY[1], PARAPET_MID, 0.0, 0.07, "Stucco", TRIM, 0.2)
        medallion(m, FX(XC + side * 3.85))
    for dx, top, size, flag in ((-1.90, 15.45, (0.95, 0.60), "blue"), (0.0, 17.5, (1.55, 0.95), "us"), (1.90, 15.45, (0.95, 0.60), "blue")):
        corbel(m, FX(XC + dx))
        flagpole(m, FX(XC + dx), top, flag, size)


def side_middle(m):
    """The same on 13th Street."""
    strip(m, SY(YS + 5.4), SY(YS - 5.4), LEDGE[0], LEDGE[1], 0.0, 0.16, "Stone", PINK, 0.25)
    stone_bay(m, lambda v: SY(v), YS, 1.38, 1.16, 11.11, 2)
    strip(m, SY(YS + 0.075), SY(YS - 0.075), LEDGE[1], ROWS[1][1], 0.0, 0.09, "Stone", PINK, 0.25)
    for side in (-1, 1):
        y = YS + side * 1.72
        strip(m, SY(y + 0.07), SY(y - 0.07), LEDGE[1], 11.55, 0.0, 0.13, "Stucco", TRIM, 0.2)
        for z0, z1 in BROWS:
            hood(m, *sorted((SY(YS + side * 1.95), SY(YS + side * 3.45))), z0, z1)
        medallion(m, SY(YS + side * 4.15))
        corbel(m, SY(YS + side * 2.35))
        flagpole(m, SY(YS + side * 2.35), 15.45, "blue", (0.95, 0.60))


def small_things(m):
    """Vents in the wings' parapets and the flood lamps over the porch."""
    for s in (FX(XC - 6.8), FX(XC + 7.8), SY(1.9 + 2.0), NY(8.0)):
        for i in range(3):
            a = s + (i - 1) * 0.24
            strip(m, a - 0.07, a + 0.07, 11.55, 11.67, 0.0, 0.02, "Stucco", DARK, 0.6)
    for dx in (-5.3, 5.3):
        s = FX(XC + dx)
        strip(m, s - 0.14, s + 0.14, 5.02, 5.18, 0.02, 0.22, "Stucco", METAL, 0.15)


# --- The sign -------------------------------------------------------------------------

def sign(m):
    sw = 0.19
    glyphs, width = lay_out("CARDOZO HOTEL", sw, gap=0.17, wide=0.74)
    h = SIGN_Z[1] - SIGN_Z[0]
    stretch = 2 * SIGN_HALF / (width * h)
    for ox, strokes in glyphs:
        def place(u, v, d, ox=ox):
            return (XC - SIGN_HALF + (ox + u) * h * stretch, -d, SIGN_Z[0] + v * h)
        if strokes:
            channel_letter(m, strokes, place, 0.07, SIGN_FACE, SIGN_NEON, sw, 0.007, return_colour=SIGN_SIDE, sides=5, step=0.10, mat="Stucco")


# --- The ground floor ------------------------------------------------------------------

GLAZE_FROM = 16.6         # where the glazed north half of the ground floor begins


def canopy(m):
    """The slab over the porch, round both corners."""
    a, b = START["court"] + 1.0, NY(12.0)
    strip(m, a, b, CANOPY[0], CANOPY[1] - 0.12, -0.3, CANOPY_OUT, "Stucco", TRIM, 0.22)
    strip(m, a, b, CANOPY[1] - 0.12, CANOPY[1], -0.3, CANOPY_OUT + 0.06, "Stucco", TRIM, 0.3)
    strip(m, b, LENGTH, CANOPY[0] + 0.2, CANOPY[1], -0.1, 0.35, "Stucco", TRIM, 0.3)


def column(m, x, y):
    def ring(r, z0, z1, colour=PINK, alpha=0.2):
        pts = [(x + r * math.cos(a), y + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 21)[:-1]]
        m.prism(pts, z0, z1, "Stone", colour, alpha, smooth=40)

    ring(0.34, PORCH, PORCH + 0.14)
    ring(0.27, PORCH + 0.14, CANOPY[0] - 0.14)
    ring(0.33, CANOPY[0] - 0.14, CANOPY[0])


def columns_at():
    out = [(XC - 2.15, 0.34), (XC + 2.15, 0.34), (XC - 10.93, 0.34), (XC - 8.45, 0.34)]
    for deg in (192, 232):
        a = math.radians(deg)
        out.append((R + (R - 0.34) * math.cos(a), R + (R - 0.34) * math.sin(a)))
    out += [(0.34, 3.5), (0.34, 6.5), (0.34, 9.6), (0.34, 13.0)]
    return out


def door(m, f_p, u0, u1, z1, lights=2):
    """A pair of glazed doors with a transom, on a wall given by f_p(u, z, d)."""
    def bar(a, b, c, e, out=0.07):
        m.quad(f_p(a, c, out), f_p(b, c, out), f_p(b, e, out), f_p(a, e, out), "Stucco", FRAME, 0.1)

    m.quad(f_p(u0, PORCH, 0.02), f_p(u1, PORCH, 0.02), f_p(u1, z1, 0.02), f_p(u0, z1, 0.02), "Glass", (150, 150, 140), 0.93)
    for i in range(lights + 1):
        u = u0 + (u1 - u0) * i / lights
        bar(u - 0.05, u + 0.05, PORCH, z1)
    for z in (PORCH + 0.05, PORCH + 0.75, z1 - 0.75, z1 - 0.04):
        bar(u0, u1, z - 0.04, z + 0.04)


def porch(m):
    """The open porch on the south half: its floor, its back walls with their
    windows and doors, the columns."""
    # The floor, out to the columns and round the corner.
    floor = [(GLAZE_FROM, 0.0), (GLAZE_FROM, 2.8), (3.0, 2.8), (3.0, SOUTH - 0.2), (0.0, SOUTH - 0.2)]
    floor += [(0.0, R)] + arc(R, R, R, 180, 270)[1:]
    m.prism(floor, 0.0, PORCH, "Stone", PINK_PALE, 0.35, bottom=False)
    # The back walls.
    front = lambda x, z, d=0.0: np.array([x, 2.8 - d, z])
    side = lambda u, z, d=0.0: np.array([3.0 - d, SOUTH - u, z])
    m.quad(front(3.0, PORCH), front(GLAZE_FROM, PORCH), front(GLAZE_FROM, CANOPY[0]), front(3.0, CANOPY[0]), "Stucco", WHITE, 0.25)
    m.quad(side(0.0, PORCH), side(SOUTH - 2.8, PORCH), side(SOUTH - 2.8, CANOPY[0]), side(0.0, CANOPY[0]), "Stucco", WHITE, 0.25)
    m.quad((GLAZE_FROM, 0.2, PORCH), (GLAZE_FROM, 2.8, PORCH), (GLAZE_FROM, 2.8, CANOPY[0]), (GLAZE_FROM, 0.2, CANOPY[0]), "Stucco", WHITE, 0.25)
    door(m, front, XC - 0.85, XC + 0.85, 3.6)
    for x0, x1 in ((4.0, 6.4), (7.3, 9.7), (10.2, 11.7)):
        door(m, front, x0, x1, 3.4, 3)
    door(m, front, XC + 1.35, XC + 2.45, 3.4, 1)
    for y in (5.0, 9.9):
        door(m, side, SOUTH - y - 1.0, SOUTH - y + 1.0, 3.5, 2)
    for x, y in columns_at():
        column(m, x, y)
    # Lanterns on the back walls.
    for x, y in ((XC - 1.4, 2.72), (XC + 1.15, 2.72), (6.85, 2.72), (2.92, 7.4), (2.92, 12.3)):
        m.box((x - 0.07, y - 0.05, 2.55), (x + 0.07, y + 0.05, 2.95), "Neon", WARM, 0.5)
        m.box((x - 0.10, y - 0.08, 2.95), (x + 0.10, y + 0.08, 3.02), "Stucco", DARK, 0.6)


def glazing(m):
    """The north half's tall windows, curving round the corner."""
    a, b = FX(GLAZE_FROM), NY(9.0)
    piers = [(FX(GLAZE_FROM), FX(GLAZE_FROM + 0.25)), (FX(XC + 5.73), FX(XC + 6.74)), (FX(XC + 9.28), FX(XC + 9.70)),
             (SA("ne", 345), NY(3.9)), (NY(8.7), b)]
    z0, z1 = 0.55, 3.75
    wall(m, a, b, 0.0, z0, mat="Stucco", colour=TRIM)
    wall(m, a, b, z1, CANOPY[0], colour=WHITE)
    edge = a
    spans = []
    for p0, p1 in piers:
        if p0 - edge > 0.3:
            spans.append((edge, p0))
        wall(m, p0, p1, z0, z1)
        edge = p1
    for sa, sb in spans:
        lights = max(1, int(round((sb - sa) / 0.62)))
        light = 0.62 + 0.3 * room(sa, 1.0)          # the lobby and restaurant are lit
        sheet(m, sa, sb, z0, z1, -0.12, "Glass", (130, 146, 156), light)
        for i in range(lights + 1):
            c = min(max(sa + (sb - sa) * i / lights - 0.03, sa), sb - 0.06)
            strip(m, c, c + 0.06, z0, z1, -0.12, -0.05, "Stucco", FRAME, 0.1)
        for z, t in ((z0, 0.06), (1.45, 0.025), (2.65, 0.05), (3.20, 0.025), (z1 - 0.06, 0.06)):
            strip(m, sa, sb, z, z + t, -0.12, -0.06, "Stucco", FRAME, 0.1)
    wall(m, b, LENGTH, 0.0, CANOPY[0])


def rail_runs():
    """The porch's stone rail: (s0, s1) along the wall line, open at the steps."""
    return ((SY(13.4), FX(XC - 1.55)), (FX(XC + 1.55), FX(GLAZE_FROM + 0.1)))


def balustrade(m):
    """Pink keystone: square posts on a plinth under a broad cap, with a string
    of warm bulbs under the cap."""
    for a, b in rail_runs():
        strip(m, a, b, PORCH, PORCH + 0.10, -0.16, 0.04, "Stone", PINK, 0.3)
        strip(m, a, b, PORCH + 0.84, PORCH + 0.97, -0.19, 0.07, "Stone", PINK, 0.2)
        n = int((b - a) / 0.46)
        for i in range(n + 1):
            c = a + (b - a) * i / max(n, 1)
            c = min(max(c - 0.09, a), b - 0.18)
            strip(m, c, c + 0.18, PORCH + 0.10, PORCH + 0.84, -0.13, 0.01, "Stone", PINK_PALE, 0.3)
        for s in np.arange(a + 0.15, b - 0.1, 0.30):
            m.tube([P(s, PORCH + 0.79, 0.04), P(s, PORCH + 0.83, 0.04)], 0.022, "Neon", WARM, 0.5, sides=5)


def steps(m):
    for i in range(3):
        z = PORCH * (i + 1) / 3
        m.box((XC - 1.6, -1.05 + 0.34 * i, 0.0), (XC + 1.6, 0.0, z), "Stone", PINK_PALE, 0.3, skip=("-z",))
    for x in (XC - 1.45, XC + 1.45):
        m.tube([(x, -1.0, 0.2), (x, -1.0, 1.05), (x, 0.25, 1.55), (x, 0.25, PORCH)], 0.022, "Stucco", METAL, 0.1, sides=6)


def awnings(m):
    """Salmon canvas from the canopy's edge out over the café, white front bars."""
    y_in, z_in = -CANOPY_OUT + 0.02, CANOPY[0] + 0.28
    y_out, z_out = -2.85, 3.36
    for d0, d1 in ((-12.6, -7.0), (-6.75, -2.55), (-2.30, 2.20), (2.45, 6.90), (7.15, 11.6)):
        x0, x1 = XC + d0, XC + d1
        m.quad((x0, y_out, z_out), (x1, y_out, z_out), (x1, y_in, z_in), (x0, y_in, z_in), "Fabric", AWNING, 0.9)
        m.quad((x0, y_out, z_out - 0.34), (x1, y_out, z_out - 0.34), (x1, y_out, z_out - 0.10), (x0, y_out, z_out - 0.10), "Fabric", AWNING, 0.9)
        m.tube([(x0 - 0.05, y_out - 0.01, z_out - 0.04), (x1 + 0.05, y_out - 0.01, z_out - 0.04)], 0.07, "Stucco", FRAME, 0.1, sides=8)
        for x in (x0 + 0.25, x1 - 0.25):
            m.tube([(x, -CANOPY_OUT, 3.35), (x, y_out, z_out - 0.05)], 0.025, "Stucco", METAL, 0.1, sides=5, caps=False)


def entry_canopy(m):
    """The pink barrel awning over the walk into the court from 13th Street."""
    yc, half, z0, rise = 17.6, 1.15, 2.45, 1.05
    x0, x1 = -4.4, 1.0
    pts = [(yc + half * math.cos(a), z0 + rise * math.sin(a)) for a in np.linspace(0, math.pi, 17)]
    for (ya, za), (yb, zb) in zip(pts[:-1], pts[1:]):
        m.quad((x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb), "Fabric", AWNING, 0.9)
        for x in (x0, x1):
            m.tri((x, yc, z0), (x, ya, za), (x, yb, zb), "Fabric", AWNING, 0.9)
    for x in (x0 + 0.1, -2.0):
        for y in (yc - half, yc + half):
            m.tube([(x, y, 0.0), (x, y, z0)], 0.035, "Stucco", METAL, 0.1, sides=8)
    for y in (yc - half, yc + half):
        m.tube([(x0, y, z0), (x1, y, z0)], 0.03, "Stucco", FRAME, 0.1, sides=6)


# --- The rest of the building ----------------------------------------------------------

def back_wing(m):
    """The wing behind the court: plain white with its windows."""
    faces = (((BACK_X, D), (BACK_X, COURT[1]), 3), ((BACK_X, COURT[1]), (COURT[0], COURT[1]), 3),
             ((COURT[0], COURT[1]), (COURT[0], SOUTH), 2), ((W, D), (BACK_X, D), 6))
    for p0, p1, count in faces:
        p0, p1 = np.array(p0, float), np.array(p1, float)
        L = float(np.linalg.norm(p1 - p0))
        t = (p1 - p0) / L
        n = np.array([t[1], -t[0]])
        pt = lambda u, z, d=0.0: np.array([p0[0] + t[0] * u + n[0] * d, p0[1] + t[1] * u + n[1] * d, z])
        m.quad(pt(0, 0), pt(L, 0), pt(L, PARAPET_WING - 0.3), pt(0, PARAPET_WING - 0.3), "Stucco", WHITE, 0.25)
        for i in range(count):
            u = L * (i + 0.5) / count
            for z0, z1 in ((1.3, 2.9), (4.55, 5.95)) + tuple((a - 0.03, b - 0.10) for a, b in ROWS):
                m.quad(pt(u - 0.55, z0, 0.02), pt(u + 0.55, z0, 0.02), pt(u + 0.55, z1, 0.02), pt(u - 0.55, z1, 0.02), "Glass", GLASS, room(u + L, z0))
                for du in (-0.55, 0.0, 0.55):
                    m.quad(pt(u + du - 0.03, z0, 0.05), pt(u + du + 0.03, z0, 0.05), pt(u + du + 0.03, z1, 0.05), pt(u + du - 0.03, z1, 0.05), "Stucco", FRAME, 0.1)
                for z in (z0, (z0 + z1) / 2, z1):
                    m.quad(pt(u - 0.55, z - 0.03, 0.055), pt(u + 0.55, z - 0.03, 0.055), pt(u + 0.55, z + 0.03, 0.055), pt(u - 0.55, z + 0.03, 0.055), "Stucco", FRAME, 0.1)
        m.quad(pt(0, PARAPET_WING - 0.4, 0.06), pt(L, PARAPET_WING - 0.4, 0.06), pt(L, PARAPET_WING - 0.27, 0.06), pt(0, PARAPET_WING - 0.27, 0.06), "Stucco", TRIM, 0.3)
    # The court's wall under the canopy's height, and the north side's far end.
    court_u = lambda x, z: (x, SOUTH, z)
    m.quad(court_u(COURT[0], 0), court_u(3.0, 0), court_u(3.0, CANOPY[0] + 0.55), court_u(COURT[0], CANOPY[0] + 0.55), "Stucco", WHITE, 0.25)
    for x in (6.0, 10.0, 13.6):
        for z0, z1 in ((1.2, 2.9),):
            m.quad((x + 0.6, SOUTH + 0.02, z0), (x - 0.6, SOUTH + 0.02, z0), (x - 0.6, SOUTH + 0.02, z1), (x + 0.6, SOUTH + 0.02, z1), "Glass", GLASS, room(x, z0))


def roof(m):
    plan = [(0.3, R), (R, 0.3), (W - R, 0.3), (W - 0.3, R), (W - 0.3, D - 0.3), (BACK_X + 0.3, D - 0.3),
            (BACK_X + 0.3, COURT[1] + 0.3), (COURT[0] - 0.3, COURT[1] + 0.3), (COURT[0] - 0.3, SOUTH - 0.3), (R_SW, SOUTH - 0.3), (0.3, SOUTH - R_SW)]
    plan = [(0.3, R)] + arc(R, R, R - 0.3, 180, 270)[1:] + arc(W - R, R, R - 0.3, 270, 360) + plan[4:10] + arc(R_SW, SOUTH - R_SW, R_SW - 0.3, 90, 180)
    m.prism(plan, ROOF - 0.15, ROOF, "Stucco", ROOFING, 0.8, bottom=False)
    for x, y in ((8.0, 8.0), (19.0, 7.0), (22.0, 22.0), (10.0, 31.0), (20.0, 33.0)):
        m.box((x, y, ROOF), (x + 2.0, y + 1.4, ROOF + 0.55), "Stucco", METAL, 0.4, skip=("-z",))


# --- The street: café, planting, paving -------------------------------------------------

PALM = "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm"


def pot(m, x, y, z, plant, yaw):
    """A tall white tapered pot with a palm or a broad-leaved plant."""
    ring = lambda r, h: [(x + r * math.cos(a), y + r * math.sin(a), h) for a in np.linspace(0, 2 * math.pi, 17)]
    low, high = ring(0.19, z), ring(0.29, z + 0.66)
    for i in range(16):
        m.quad(low[i], low[i + 1], high[i + 1], high[i], "Stucco", POT, 0.1)
        m.tri((x, y, z + 0.62), high[i], high[i + 1], "Ground", (110, 84, 60), GROUND["mulch"])
    m.props.append({"kind": "TropicalPlants_17", "at": [x, y, z + 0.62], "yaw": yaw, "scale": plant})


def cafe(m):
    """Tables with rattan chairs under white umbrellas along the front."""
    for i, x in enumerate((1.6, 4.6, 7.6, 10.6, 17.4, 20.5, 23.6, 26.4)):
        y = -3.55 if i % 2 == 0 else -3.25
        parts.umbrella(m, x, y, 1.45, 0.0, WARM, CANVAS, WARM, 34)
        m.props.append({"kind": "BistroSet", "at": [x - 0.2, y + 1.35, 0.03], "yaw": (i * 47) % 40 - 20, "scale": 1.0})
        m.props.append({"kind": "BistroSet", "at": [x + 0.5, y - 1.0, 0.03], "yaw": 180 + (i * 31) % 40 - 20, "scale": 1.0})
    for x, y in ((3.0, -2.0), (9.0, -2.1), (19.0, -2.0), (22.0, -4.6), (25.0, -2.1), (12.2, -4.4),
                 (1.0, -4.9), (6.0, -4.8), (8.9, -4.6), (16.6, -4.7), (19.6, -5.0), (24.9, -4.7), (5.9, -1.9), (27.4, -3.0)):
        m.props.append({"kind": "BistroSet", "at": [x, y, 0.03], "yaw": (x * 37) % 360, "scale": 1.0})
    # The host's stand and menu board by the steps.
    m.box((XC - 3.0, -4.5, 0.0), (XC - 1.9, -3.95, 1.1), "Stucco", (128, 84, 50), 0.6, skip=("-z",))
    m.tube([(XC - 1.25, -3.9, 0.0), (XC - 1.25, -3.9, 1.0)], 0.03, "Stucco", (176, 140, 80), 0.1, sides=6)
    m.box((XC - 1.6, -3.93, 0.95), (XC - 0.9, -3.89, 1.85), "Stucco", (236, 226, 204), 0.2)
    for z in (1.20, 1.35, 1.50):
        m.box((XC - 1.5, -3.945, z), (XC - 1.0, -3.93, z + 0.035), "Stucco", DARK, 0.6)


def planting(m):
    rng = np.random.default_rng(1939)
    # White pots round the porch on 13th Street and at the steps.
    for i, y in enumerate((-0.4, 0.9, 2.3, 4.0, 5.4, 6.9, 8.4, 9.9, 11.4, 12.9)):
        x = -0.75 if y > 2.0 else (-0.2 if y > 0 else 0.55)
        pot(m, x, y, 0.0, 0.42 + 0.06 * (i % 3), (i * 67) % 360)
    for x, y in ((XC - 2.05, -0.55), (XC + 2.05, -0.55), (25.6, -0.55), (27.9, -0.4)):
        pot(m, x, y, 0.0, 0.5, (x * 57) % 360)
    # The clipped planting strip along 13th Street, white gravel at the kerb, and its palms.
    for y0, y1 in ((-1.2, 3.0), (3.4, 7.4), (7.8, 11.4)):
        hedge(m, -3.1, -2.0, y0, y1, 0.0, 0.42, rng)
    m.box((-3.6, -1.4, 0.0), (-3.1, 11.6, 0.10), "Ground", (226, 222, 214), GROUND["rock"], skip=("-z",))
    for x, y, s, yaw in ((-2.55, -0.6, 1.25, 40), (-2.55, 3.9, 1.5, 200), (2.2, -5.3, 1.35, 300), (-2.6, 21.5, 1.0, 110)):
        m.props.append({"mesh": PALM, "at": [x, y, -0.2], "yaw": yaw, "scale": s})
    # The sea grape at the north end, between the Cardozo and the Cavalier.
    x, y = 29.6, -1.6
    m.tube([(x, y, 0.0), (x - 0.1, y, 1.5), (x + 0.05, y, 3.0)], 0.18, "Stucco", (104, 88, 70), 0.8, sides=9)
    for dx, dy, z, r in ((0.0, 0.0, 7.0, 1.6), (1.2, 0.6, 5.8, 1.4), (-1.2, -0.3, 5.6, 1.3), (0.2, -1.4, 5.0, 1.3),
                         (-0.3, 1.3, 5.2, 1.3), (0.6, -0.4, 4.2, 1.2), (-0.8, 0.5, 4.4, 1.1)):
        m.tube([(x, y, 2.8), (x + dx * 0.5, y + dy * 0.5, (z + 2.8) / 2), (x + dx, y + dy, z)], 0.045, "Stucco", (104, 88, 70), 0.8, sides=5)
        for _ in range(int(300 * r)):
            q = unit(rng.normal(size=3)) * r * rng.random() ** 0.25
            leaf(m, (x + dx + q[0], y + dy + q[1], z + q[2] * 0.75), 0.15, rng)


def paving(m):
    """The rose sidewalks up to the walls, and the court's floor."""
    m.box((-4.2, -8.4, 0.0), (W + 2.2, 0.0, 0.03), "Stucco", SIDEWALK, 0.95, skip=("-z",))
    m.box((-4.2, 0.0, 0.0), (0.0, COURT[1] + 4.0, 0.03), "Stucco", SIDEWALK, 0.95, skip=("-z",))
    m.box((0.0, SOUTH, 0.0), (COURT[0], COURT[1], 0.035), "Stone", PINK_PALE, 0.5, skip=("-z",))
    m.box((W, 0.0, 0.0), (W + 2.2, D, 0.03), "Stucco", (176, 172, 164), 0.9, skip=("-z",))
    # Under the walls, down into the ground.
    m.box((0.05, 2.8, -0.8), (W - 0.05, SOUTH, 0.0), "Stucco", (176, 172, 164), 0.9, skip=("-z", "+z"))


# --- Night -----------------------------------------------------------------------------

def lighting(m):
    """As the hotel's night photographs show: rose light up the piers from the
    canopy, the letters white, the porch and café warm."""
    def rect(at_, aim, width, lumens, reach, colour=ROSE, height=0.12, barn=0.0):
        m.light(kind="rect", at=[float(v) for v in at_], aim=[float(v) for v in aim], width=width, height=height,
                colour=list(colour), lumens=lumens, reach=reach, barn=barn)

    def pier(s, lumens, on_ledge, reach=9.5):
        # The fitting on the ledge (above the sign) or on the canopy.
        z0, out = (LEDGE[1], 0.17) if on_ledge else (CANOPY[1], 0.55)
        p, n = at(s)
        rect((p[0] + n[0] * 0.80, p[1] + n[1] * 0.80, z0 + 0.22), (-n[0] * 0.07, -n[1] * 0.07, 1.0), 0.22, lumens, reach)
        strip(m, s - 0.11, s + 0.11, z0, z0 + 0.09, out - 0.14, out, "Stucco", METAL, 0.2)
        m.tube([P(s - 0.09, z0 + 0.10, out - 0.05), P(s + 0.09, z0 + 0.10, out - 0.05)], 0.02, "Neon", ROSE, 0.5, sides=5)

    # Ocean Drive: beside the bay, beside the slits, the pavilion's edges.
    for dx, lm in ((-5.28, 150), (-2.38, 135), (-1.48, 80), (1.48, 80), (2.38, 135), (5.28, 150)):
        pier(FX(XC + dx), lm, abs(dx) < MID)
    # 13th Street: the same about its bay.
    for dy, lm in ((-4.95, 135), (-1.75, 125), (1.75, 125), (4.95, 135)):
        pier(SY(YS + dy), lm, True)
    # A softer rose on the wings and round the corners.
    for s in (FX(XC - 9.6), FX(XC + 10.4), SA("se", 225), SA("ne", 315)):
        p, n = at(s)
        rect((p[0] + n[0] * 1.15, p[1] + n[1] * 1.15, 4.85), (-n[0] * 0.2, -n[1] * 0.2, 1.0), 1.4, 48, 8.0)
    # The sign's own spill.
    for dx in (-2.0, 2.0):
        m.light(kind="point", at=[XC + dx, -0.55, 5.25], colour=list(SIGN_NEON), lumens=14, reach=2.5)
    # The porch: warm lamps in its ceiling, a little rose by the doors.
    for x, y in ((5.2, 1.4), (9.6, 1.4), (XC, 1.4), (15.6, 1.4), (1.6, 6.4), (1.6, 11.4)):
        rect((x, y, CANOPY[0] - 0.06), (0, 0, -1), 1.2, 70, 5.0, WARM, 0.5)
        m.box((x - 0.18, y - 0.18, CANOPY[0] - 0.04), (x + 0.18, y + 0.18, CANOPY[0]), "Neon", WARM, 0.5)
    for x, y in ((XC - 2.9, 2.0), (XC + 2.2, 2.0)):
        m.light(kind="point", at=[x, y, 2.6], colour=[255, 70, 130], lumens=60, reach=3.5)
    # The canopy's underside along the glazed half, and the café's edge.
    for x in (19.5, 24.0):
        rect((x, -0.55, CANOPY[0] - 0.06), (0, 0, -1), 2.0, 90, 4.5, WARM, 0.4)
    # What the rail's strings of bulbs leave on the stone.
    for x, y in ((6.0, -0.45), (9.6, -0.45), (17.0, -0.5), (-0.55, 5.0), (-0.55, 10.0)):
        m.light(kind="point", at=[x, y, 1.35], colour=list(WARM), lumens=28, reach=2.2)


# How bright the lit neon is (M_LandmarkNeon's Brightness; the LED strips a third).
NEON_BRIGHTNESS = 6.0

LOT = [-4.2, -8.4, W + 2.2, D + 0.6]
FOOTPRINT = [0.0, -2.9, W, D]

PREVIEWS = {
    "front": dict(eye=(W / 2, -62.0, 8.0), at=(W / 2, 0.0, 8.5), fov=22, night=False, size=(1400, 900)),
    "corner": dict(eye=(-24.0, -26.0, 6.0), at=(10.0, 4.0, 7.0), fov=40, night=False, size=(1400, 1000)),
    "south": dict(eye=(-58.0, 14.0, 8.0), at=(0.0, 14.0, 8.0), fov=30, night=False, size=(1500, 850)),
    "aerial": dict(eye=(-30.0, -30.0, 46.0), at=(14.0, 18.0, 4.0), fov=40, night=False, size=(1400, 1000)),
    "night": dict(eye=(-8.0, -26.0, 2.2), at=(12.0, 3.0, 7.5), fov=52, night=True, size=(1400, 1000)),
}


def build():
    m = Mesh()
    upper_walls(m)
    eyebrows(m)
    middle(m)
    side_middle(m)
    small_things(m)
    sign(m)
    canopy(m)
    porch(m)
    glazing(m)
    balustrade(m)
    steps(m)
    awnings(m)
    entry_canopy(m)
    back_wing(m)
    roof(m)
    cafe(m)
    planting(m)
    paving(m)
    lighting(m)
    return m


# Where it stands (the game's metres: x east, z south): OpenStreetMap way
# 380861903's Ocean Drive corners, moved 0.2 m back and 0.4 m north to where the
# panoramas put the wall and its middle.
SITE = {
    "front_south": [-1272.95, -2354.37],
    "front_north": [-1268.56, -2381.82],
}
