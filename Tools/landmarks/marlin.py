"""The Marlin Hotel, 1200 Collins Avenue, Miami Beach (L. Murray Dixon, 1939), on
the north-west corner of 12th Street, as it is today: butter-cream Streamline
Moderne with rounded corners, a stepped central tower of periwinkle and lavender
pilasters with carved sea-life panels, MARLIN on the ledge over the door, blue
scalloped awnings, a coral-rock terrace, and at night magenta along the roofline
and violet washes.

Its measurements, and where they come from:
  - the footprint: OpenStreetMap way 255402268, 13.67 m on Collins Avenue by
    40.7 m along 12th Street, height 13.7 m;
  - the front: recent straight-on photographs on Wikimedia Commons (2024, and
    "Marlin Hotel - Miami.JPG"), scaled to the 13.67 m frontage: the tower's
    6.4 m, its piers and pilasters, the window columns, MARLIN;
  - the 12th Street side: street-level imagery of August 2026, square on to the
    wall (looked at, not copied): the window columns (metres from the front),
    the storeys, the three ledges, the door and its awning, the low windows.
    Positions are good to about 0.2 m;
  - the night: the hotel's own recent photographs.
How far things stand out, the corners' radius (1.6 m), the north side and the
back (hardly seen), and the roof are estimates.
"""
import math

import numpy as np

from kit import Mesh, arc, unit
from letters import channel_letter, lay_out

# --- Measurements (m) --------------------------------------------------------------
W = 13.67          # the front on Collins Avenue, 12th Street corner (x = 0) to north
D = 40.69          # along 12th Street
XC = W / 2
R = 1.6            # the rounded corners
WALL_T = 0.30

ROW1 = (3.03, 4.62)     # ground-floor windows along the side (raised over the low ones)
ROW2 = (6.35, 7.95)
ROW3 = (9.66, 11.26)
LEDGE1 = (4.68, 5.08)   # the ledge over the ground floor: the canopy on the front
BROW2 = (8.36, 8.74)    # the eyebrows over the second and third floors
BROW3 = (11.78, 12.18)
FRIEZE = (13.22, 13.72)
ROOF = 13.10
PARAPET = 13.70         # the long side's top
CROWN = 14.02           # the rounded corners' and wings' top
TERRACE = 0.70          # the terrace floor over the sidewalk (three steps)
TERRACE_OUT = 2.40
TOWER = 3.20            # half the central tower's width
TX0, TX1 = XC - TOWER, XC + TOWER

# The 12th Street side: metres back from the front (from the street imagery).
PAIRS = (8.65, 11.80, 17.10, 20.20, 25.55, 28.80, 33.90)   # two casements each
SMALLS = (5.95, 14.40, 22.85, 31.30, 36.55)
DOOR_Y = 13.80          # the side door under its awning

# --- Colours (sRGB) -----------------------------------------------------------------
CREAM = (247, 232, 184)        # the walls
CREAM_LIGHT = (250, 240, 204)  # the parapet and the wings' spandrels
YELLOW = (238, 204, 116)       # the window bands
PERIWINKLE = (164, 192, 236)   # the tower's piers
SKY = (190, 212, 242)          # its pilasters
LAVENDER = (214, 190, 232)     # the thin strips beside the middle
BROW = (206, 220, 236)         # ledges and eyebrows
FRAME = (232, 236, 238)
GLASS = (86, 102, 118)
PANEL = (236, 234, 214)        # the carved panels' ground
STEM = (164, 198, 160)
BLOOM = (206, 176, 220)
AQUA = (200, 224, 210)         # the wave frieze
AWNING = (20, 138, 224)
CORAL = (214, 202, 178)        # keystone
MINT = (184, 214, 188)         # the terrace railing
BRASS = (184, 148, 84)
SILVER = (196, 200, 204)
TEAL = (0, 128, 150)          # OSTERIA POSITANO
PAVING = (200, 156, 142)       # Miami Beach's pink sidewalk
LEAF = (46, 104, 44)
PINK_FLOWER = (232, 52, 120)
# Night.
MAGENTA = (255, 36, 208)
VIOLET = (118, 52, 255)
NEON_WHITE = (214, 226, 255)
NEON_CYAN = (80, 226, 255)
WARM = (255, 196, 132)
GREEN = (60, 255, 110)


# --- The plan: a path round the walls, and what follows it --------------------------
class Path:
    """An open line in plan, walked anticlockwise (outside on its right):
    s metres along it; a point, its direction and the way out at any s."""

    def __init__(self, pts):
        self.p = [np.asarray(q, float) for q in pts]
        self.s = [0.0]
        for a, b in zip(self.p[:-1], self.p[1:]):
            self.s.append(self.s[-1] + float(np.linalg.norm(b - a)))
        seg = [unit((b - a)) for a, b in zip(self.p[:-1], self.p[1:])]
        out = [np.array([t[1], -t[0]]) for t in seg]
        self.n = []
        for i in range(len(self.p)):
            a, b = out[max(i - 1, 0)], out[min(i, len(out) - 1)]
            self.n.append(unit(a + b))
        self.length = self.s[-1]

    def at(self, s):
        s = min(max(s, 0.0), self.length)
        i = int(np.searchsorted(self.s, s, side="right")) - 1
        i = min(max(i, 0), len(self.p) - 2)
        f = (s - self.s[i]) / max(self.s[i + 1] - self.s[i], 1e-9)
        p = self.p[i] + (self.p[i + 1] - self.p[i]) * f
        n = unit(self.n[i] + (self.n[i + 1] - self.n[i]) * f)
        t = unit(self.p[i + 1] - self.p[i])
        return p, t, n

    def point(self, s, out, z):
        p, _, n = self.at(s)
        return np.array([p[0] + n[0] * out, p[1] + n[1] * out, z])

    def samples(self, s0, s1, step=0.5):
        """s from s0 to s1 through every corner of the path between."""
        marks = {round(s0, 5), round(s1, 5)} | {round(s, 5) for s in self.s if s0 < s < s1}
        marks = sorted(marks)
        out = []
        for a, b in zip(marks[:-1], marks[1:]):
            n = max(1, int(math.ceil((b - a) / step)))
            out += [a + (b - a) * i / n for i in range(n)]
        return out + [marks[-1]]


def _corner(cx, cy, a0, a1):
    return arc(cx, cy, R, a0, a1, 18)


def plan():
    pts = [(TX1, 0.0), (W - R, 0.0)]
    pts += _corner(W - R, R, 270, 360)[1:]
    pts += [(W, D - R)] + _corner(W - R, D - R, 0, 90)[1:]
    pts += [(R, D)] + _corner(R, D - R, 90, 180)[1:]
    pts += [(0.0, R)] + _corner(R, R, 180, 270)[1:]
    pts += [(TX0, 0.0)]
    return Path(pts)


PATH = plan()
ARC = math.pi / 2 * R


def _s_of(x, y):
    """s of the path vertex at (x, y)."""
    for p, s in zip(PATH.p, PATH.s):
        if abs(p[0] - x) < 1e-6 and abs(p[1] - y) < 1e-6:
            return s
    raise ValueError((x, y))


def s_south(y):
    """s at y metres back along the 12th Street side."""
    return _s_of(0.0, D - R) + (D - R - y)


def s_north(y):
    return _s_of(W, R) + (y - R)


def s_front(x):
    """s at x on the front's two wings."""
    return x - TX1 if x > XC else _s_of(R, 0.0) + (x - R)


SE = _s_of(0.0, R) + ARC / 2      # the corners' middles
NE = _s_of(W - R, 0.0) + ARC / 2
NW = _s_of(W, D - R) + ARC / 2
SW = _s_of(R, D) + ARC / 2


def wall(m, z0, z1, s0, s1, openings=(), paint=None, colour=CREAM, out=0.0, alpha=0.22, depth=0.16,
         s_marks=(), z_marks=(), path=PATH, mat="Stucco"):
    """The wall along the path from s0 to s1, z0 to z1, with openings (sa, sb,
    za, zb) and their reveals. paint(s, z) may colour a part."""
    ss = set(path.samples(s0, s1, 0.6))
    zs = {z0, z1} | {z for z in z_marks if z0 < z < z1}
    for a, b, c, d in openings:
        ss |= {v for v in (a, b) if s0 < v < s1}
        zs |= {v for v in (c, d) if z0 < v < z1}
    ss |= {v for v in s_marks if s0 < v < s1}
    ss, zs = sorted(ss), sorted(zs)
    for a, b in zip(ss[:-1], ss[1:]):
        if b - a < 1e-5:
            continue
        sm = (a + b) / 2
        na, nb = path.at(a)[2], path.at(b)[2]
        for c, d in zip(zs[:-1], zs[1:]):
            zm = (c + d) / 2
            if any(o[0] < sm < o[1] and o[2] < zm < o[3] for o in openings):
                continue
            col = (paint(sm, zm) if paint else None) or colour
            p0, p1 = path.point(a, out, c), path.point(b, out, c)
            p2, p3 = path.point(b, out, d), path.point(a, out, d)
            n0, n1 = (na[0], na[1], 0), (nb[0], nb[1], 0)
            m.tri(p0, p1, p2, mat, col, alpha, n0, n1, n1)
            m.tri(p0, p2, p3, mat, col, alpha, n0, n1, n0)
    for a, b, c, d in openings:
        if b <= s0 or a >= s1:
            continue
        col = (paint((a + b) / 2, c + 0.01) if paint else None) or colour
        along = path.samples(a, b, 0.3)
        for u, v in zip(along[:-1], along[1:]):
            m.quad(path.point(u, out, c), path.point(v, out, c), path.point(v, out - depth, c), path.point(u, out - depth, c), mat, col, alpha)
            m.quad(path.point(u, out - depth, d), path.point(v, out - depth, d), path.point(v, out, d), path.point(u, out, d), mat, col, alpha)
        m.quad(path.point(a, out, c), path.point(a, out - depth, c), path.point(a, out - depth, d), path.point(a, out, d), mat, col, alpha)
        m.quad(path.point(b, out - depth, c), path.point(b, out, c), path.point(b, out, d), path.point(b, out - depth, d), mat, col, alpha)


def band(m, s0, s1, z0, z1, out, colour=BROW, mat="Stucco", alpha=0.2, round0=0.0, round1=0.0, path=PATH, back=-0.02, bottom=True):
    """A slab following the path, standing out from the wall (out: a number, or
    a function of s), its ends rounded over round0 and round1 metres."""
    s = path.samples(s0, s1, 0.35)
    for r, end, sign in ((round0, s0, 1), (round1, s1, -1)):
        if r > 0:
            s += [end + sign * r * (1 - math.cos(a)) for a in np.linspace(0, math.pi / 2, 7)]
    # (samples() rounds to 5 places, so allow for it at the ends or the last piece is lost)
    s = sorted(x for x in set(s) if s0 - 1e-4 <= x <= s1 + 1e-4)

    def reach(x):
        o = out(x) if callable(out) else out
        for r, d in ((round0, x - s0), (round1, s1 - x)):
            if r > 0 and d < r:
                o *= 0.15 + 0.85 * math.sqrt(max(0.0, 1 - ((r - d) / r) ** 2))
        return o

    for a, b in zip(s[:-1], s[1:]):
        if b - a < 1e-5:
            continue
        oa, ob = reach(a), reach(b)
        na, nb = path.at(a)[2], path.at(b)[2]
        A0, B0 = path.point(a, oa, z0), path.point(b, ob, z0)
        B1, A1 = path.point(b, ob, z1), path.point(a, oa, z1)
        n0, n1 = (na[0], na[1], 0), (nb[0], nb[1], 0)
        m.tri(A0, B0, B1, mat, colour, alpha, n0, n1, n1)
        m.tri(A0, B1, A1, mat, colour, alpha, n0, n1, n0)
        m.quad(A1, B1, path.point(b, back, z1), path.point(a, back, z1), mat, colour, alpha)
        if bottom:
            m.quad(path.point(a, back, z0), path.point(b, back, z0), B0, A0, mat, colour, alpha)
    for x, flip in ((s0, False), (s1, True)):
        o = reach(x)
        q = [path.point(x, back, z0), path.point(x, o, z0), path.point(x, o, z1), path.point(x, back, z1)]
        m.quad(*(q[::-1] if flip else q), mat, colour, alpha)


def run(m, s0, s1, z, out, r, colour, alpha=1.0, mat="Neon", path=PATH, step=0.3, sides=6):
    """A tube along the path (a neon line, an LED strip, a rail)."""
    pts = [path.point(s, out(s) if callable(out) else out, z(s) if callable(z) else z) for s in path.samples(s0, s1, step)]
    m.tube(pts, r, mat, colour, alpha, sides=sides)


def obox(m, place, u0, u1, d0, d1, z0, z1, mat, colour, alpha=0.5):
    """A box in a wall's own frame: u along it, d out from it, z up."""
    c = lambda u, d, z: place(u, d, z)
    for q in (((u0, d1, z0), (u1, d1, z0), (u1, d1, z1), (u0, d1, z1)),
              ((u1, d0, z0), (u0, d0, z0), (u0, d0, z1), (u1, d0, z1)),
              ((u0, d0, z0), (u0, d1, z0), (u0, d1, z1), (u0, d0, z1)),
              ((u1, d1, z0), (u1, d0, z0), (u1, d0, z1), (u1, d1, z1)),
              ((u0, d1, z1), (u1, d1, z1), (u1, d0, z1), (u0, d0, z1)),
              ((u0, d0, z0), (u1, d0, z0), (u1, d1, z0), (u0, d1, z0))):
        m.quad(*(c(*v) for v in q), mat, colour, alpha)


def frame_at(s, path=PATH):
    """The wall's own frame at s: (u along, d out, z) to the model."""
    p, t, n = path.at(s)
    return lambda u, d, z: np.array([p[0] + t[0] * u + n[0] * d, p[1] + t[1] * u + n[1] * d, z])


def flat(x0, y):
    """The frame of a flat wall facing the front at y, u from x0."""
    return lambda u, d, z: np.array([x0 + u, y - d, z])


def sashes(m, place, width, z0, z1, n=2, cols=2, rows=6, depth=0.14, seed=0, frame=FRAME, sill=True):
    """Steel casements in an opening: n sashes side by side, each with its
    small panes, set depth behind the wall's face."""
    rng = np.random.default_rng(seed + int(z0 * 100) * 7919)
    g = -depth
    w = width / n
    for i in range(n):
        a, b = -width / 2 + i * w, -width / 2 + (i + 1) * w
        obox(m, place, a, b, g - 0.02, g, z0, z1, "Glass", GLASS, float(rng.random()))
        for u0, u1, v0, v1 in ((a, b, z0, z0 + 0.05), (a, b, z1 - 0.05, z1), (a, a + 0.045, z0, z1), (b - 0.045, b, z0, z1)):
            obox(m, place, u0, u1, g, g + 0.06, v0, v1, "Paint", frame, 0.4)
        for k in range(1, cols):
            u = a + (b - a) * k / cols
            obox(m, place, u - 0.011, u + 0.011, g, g + 0.03, z0 + 0.05, z1 - 0.05, "Paint", frame, 0.4)
        for k in range(1, rows):
            v = z0 + (z1 - z0) * k / rows
            obox(m, place, a + 0.045, b - 0.045, g, g + 0.028, v - 0.011, v + 0.011, "Paint", frame, 0.4)
    if sill:
        obox(m, place, -width / 2 - 0.04, width / 2 + 0.04, -0.03, 0.06, z0 - 0.07, z0, "Stucco", FRAME, 0.2)


# --- The wings, the corners and the sides -------------------------------------------
CORNER_WIN = 0.95
FRONT_COLUMNS = (-2.10, -1.05, 0.0, 1.05, 2.10)   # round each front corner, from its middle
BACK_COLUMNS = (-1.05, 0.0, 1.05)


def side_openings():
    """Every window and door in the walls: (s, width, z0, z1, sashes, cols, kind)."""
    out = []
    for mid in (SE, NE):
        for d in FRONT_COLUMNS:
            for z0, z1 in (ROW2, ROW3):
                out.append((mid + d, CORNER_WIN, z0, z1, 1, 2, "steel"))
    for mid in (SW, NW):
        for d in BACK_COLUMNS:
            for z0, z1 in (ROW1, ROW2, ROW3):
                out.append((mid + d, CORNER_WIN, z0, z1, 1, 2, "steel"))
    for side in (s_south, s_north):
        for z0, z1 in (ROW1, ROW2, ROW3):
            ground = z0 == ROW1[0]
            for y in PAIRS:
                if not (ground and side is s_south and y < 15.0):
                    out.append((side(y), 1.90, z0, z1, 2, 3, "steel"))
            for y in SMALLS:
                if not (ground and side is s_south and y < 15.0):
                    out.append((side(y), 0.52, z0 + 0.12, z1 - 0.06, 1, 2, "steel"))
        # the low windows at the sidewalk
        for y in (17.10, 20.20, 33.90, 37.0):
            out.append((side(y), 1.70 if y < 36 else 0.9, 0.36, 1.34, 2 if y < 36 else 1, 3, "low"))
    # 12th Street's ground floor at the Collins end: the shop's tall windows and door.
    out.append((s_south(3.35), 1.90, 1.00, 4.60, 2, 3, "shop"))
    out.append((s_south(8.30), 2.25, 1.00, 4.60, 3, 3, "shop"))
    out.append((s_south(11.55), 2.25, 1.00, 4.60, 3, 3, "shop"))
    out.append((s_south(DOOR_Y), 1.35, 0.06, 3.02, 2, 1, "door"))
    # Collins Avenue's ground floor wings, and round the corners.
    for mid, a, b in ((SE, s_front(1.55), s_front(TX0 - 0.05)), (NE, s_front(TX1 + 0.05), s_front(W - 1.55))):
        sm, w = (a + b) / 2, b - a
        out.append((sm, w, 0.80, 4.60, int(round(w / 0.62)), 1, "shopfront"))
        out.append((mid, 1.70, 0.80, 4.60, 3, 1, "shopfront"))
    return out


def shell(m):
    """The walls round the building, their windows, paint and recesses."""
    openings = side_openings()
    holes = [(s - w / 2, s + w / 2, z0, z1) for s, w, z0, z1, *_ in openings]
    y_up = (7.55, 35.35)
    bands_y = ((s_south(y_up[1]), s_south(y_up[0])), (s_north(y_up[0]), s_north(y_up[1])))
    ground_y = (s_south(35.35), s_south(15.15))
    corner = ((SE - 3.0, PATH.length), (0.0, NE + 2.9))     # the wings and front corners

    def paint(s, z):
        for z0, z1 in (ROW2, ROW3):
            if z0 - 0.08 < z < z1 + 0.42:
                if any(a < s < b for a, b in bands_y) or any(a < s < b for a, b in corner):
                    return YELLOW
                if abs(s - SW) < 1.9 or abs(s - NW) < 1.9:
                    return YELLOW
        if ROW1[0] - 0.08 < z < ROW1[1] + 0.06 and (ground_y[0] < s < ground_y[1] or bands_y[1][0] < s < bands_y[1][1]):
            return YELLOW
        if z > BROW3[1] + 0.2 and any(a < s < b for a, b in corner):
            return CREAM_LIGHT
        return None

    z_marks = [z for r in (ROW1, ROW2, ROW3) for z in (r[0] - 0.08, r[1] + 0.06, r[1] + 0.42)] + [BROW3[1] + 0.2]
    s_marks = [v for a, b in bands_y + corner for v in (a, b)] + list(ground_y) + [SW - 1.9, SW + 1.9, NW - 1.9, NW + 1.9]
    wall(m, 0.0, PARAPET, 0.0, PATH.length, holes, paint, s_marks=s_marks, z_marks=z_marks)
    for s, w, z0, z1, n, cols, kind in openings:
        place = frame_at(s)
        seed = int(s * 977)
        if kind == "steel":
            sashes(m, place, w, z0, z1, n, cols, 6, seed=seed)
        elif kind == "low":
            sashes(m, place, w, z0, z1, n, cols, 3, seed=seed, sill=False)
        elif kind == "door":
            sashes(m, place, w, z0, z1, n, cols, 1, depth=0.15, seed=seed, frame=(214, 218, 220), sill=False)
        else:
            # Tall shop glazing: a transom row over, the lower lights under.
            zt = z1 - 0.72
            zl = z0 + (zt - z0) * 0.44
            for a, b, rows in ((z0, zl, 3 if kind == "shop" else 1), (zl, zt, 3 if kind == "shop" else 1), (zt, z1, 1)):
                sashes(m, place, w, a, b, n, cols, rows, depth=0.15, seed=seed, sill=False)
    # The blank recessed panels between the low windows.
    for y in (25.55, 28.80):
        for side, sign in ((s_south, 1), (s_north, 1)):
            place = frame_at(side(y))
            for u0, u1, v0, v1 in ((-0.85, 0.85, 0.34, 0.38), (-0.85, 0.85, 1.32, 1.36), (-0.89, -0.85, 0.34, 1.36), (0.85, 0.89, 0.34, 1.36)):
                obox(m, place, u0, u1, 0.0, 0.02 * sign, v0, v1, "Stucco", (226, 208, 164), 0.4)
    # Little vents under the side's parapet, and a drain pipe.
    for y in (9.6, 17.6, 24.0):
        place = frame_at(s_south(y))
        for i in range(3):
            obox(m, place, -0.24 + i * 0.18, -0.12 + i * 0.18, 0.0, 0.012, 12.85, 12.95, "Paint", (70, 66, 60), 0.6)
    for y in (31.95, 10.05):
        run(m, s_south(y), s_south(y) + 0.001, 0.0, 0.0, 0.0, CREAM, mat="Stucco")
        p = PATH.point(s_south(y), 0.05, 0.0)
        m.tube([(p[0], p[1], 0.2), (p[0], p[1], 4.6)], 0.035, "Paint", (214, 204, 170), 0.6, sides=8)


def ledges(m):
    """The ledge over the ground floor (deep over the front, a slim one down the
    side), the curved eyebrows round the corners and the long ones down the side."""
    def out1(s):
        # deep across the front and round the corners, narrowing back along the sides
        for mid, sign in ((SE, -1), (NE, 1)):
            d = (s - mid) * sign
            if d > ARC / 2:
                return max(0.45, 1.15 - (d - ARC / 2) * 0.35)
        if s < NE or s > SE:
            return 1.15
        return 0.45

    z0, z1 = LEDGE1
    band(m, 0.0, s_north(36.0), z0, z1, out1, round1=0.45)
    band(m, s_south(36.0), PATH.length, z0, z1, out1, round0=0.45)
    band(m, NW - 3.0, SW + 3.0, z0, z1, 0.62, round0=0.6, round1=0.6)
    for z0, z1 in (BROW2, BROW3):
        band(m, 0.0, s_north(3.45), z0, z1, 0.66, round1=0.55)                  # round the north corner
        band(m, s_south(3.45), PATH.length, z0, z1, 0.66, round0=0.55)          # round the 12th Street corner
        band(m, s_south(35.9), s_south(7.35), z0, z1, 0.48, round0=0.5, round1=0.5)
        band(m, s_north(7.35), s_north(35.9), z0, z1, 0.48, round0=0.5, round1=0.5)
        band(m, NW - 2.9, SW + 2.9, z0, z1, 0.66, round0=0.6, round1=0.6)
    # The white lamp cans under the side's ledge.
    for y in (7.0, 10.0, 15.6, 18.65, 21.5, 24.2, 27.2, 30.05, 32.6, 35.3):
        p = PATH.point(s_south(y), 0.20, 0.0)
        m.tube([(p[0], p[1], LEDGE1[0]), (p[0], p[1], LEDGE1[0] - 0.24)], 0.065, "Paint", (240, 238, 232), 0.4, sides=10)
        m.tube([(p[0], p[1], LEDGE1[0] - 0.24), (p[0], p[1], LEDGE1[0] - 0.255)], 0.05, "Neon", WARM, 0.5, sides=10)
        if y in (10.0, 18.65, 24.2, 30.05, 35.3):
            m.light(kind="point", at=[float(p[0]) - 0.15, float(p[1]), LEDGE1[0] - 0.45], colour=list(WARM), lumens=160, reach=4.5)


def wave(m, s0, s1):
    """The frieze: a running wave of curls in relief on a pale band."""
    z0, z1 = FRIEZE
    band(m, s0, s1, z0, z1, 0.035, AQUA, bottom=True)
    band(m, s0, s1, z0 - 0.07, z0, 0.07, CREAM_LIGHT)
    band(m, s0, s1, z1, z1 + 0.04, 0.06, CREAM_LIGHT)
    pitch = 0.46
    n = int((s1 - s0) / pitch)
    off = (s1 - s0 - n * pitch) / 2
    h = z1 - z0
    for i in range(n):
        a = s0 + off + i * pitch
        # one curl: the swell rising from the trough, breaking over and coiling in
        pts = []
        for k in range(9):
            f = k / 8
            pts.append((a + pitch * 0.55 * f, z0 + h * (0.14 + 0.62 * f * f)))
        cx, cz, r = a + pitch * 0.66, z0 + h * 0.52, h * 0.27
        for k in range(1, 15):
            ang = math.radians(120 - k * 27)
            rr = r * (1 - k / 20)
            pts.append((cx + rr * math.cos(ang), cz + rr * math.sin(ang)))
        m.tube([PATH.point(s, 0.055, z) for s, z in pts], 0.028, "Stucco", (246, 246, 232), 0.2, sides=6)
        m.tube([PATH.point(a + pitch * f, 0.05, z0 + h * (0.14 - 0.06 * math.sin(math.pi * f))) for f in np.linspace(0, 1, 6)],
               0.022, "Stucco", STEM, 0.3, sides=5)


def crown(m):
    """The parapet: the corners and wings stand a little higher than the long
    side, with the wave frieze; white coping; the roof."""
    for s0, s1 in ((0.0, s_north(3.6)), (s_south(3.6), PATH.length)):
        wall(m, PARAPET, CROWN, s0, s1, colour=CREAM_LIGHT)
        band(m, s0, s1, CROWN - 0.07, CROWN, 0.05, CREAM_LIGHT, back=-0.30)
    band(m, s_north(3.6), s_south(3.6), PARAPET - 0.07, PARAPET, 0.04, CREAM_LIGHT, back=-0.30)
    wave(m, 0.02, s_north(3.3))
    wave(m, s_south(3.3), PATH.length - 0.02)
    # The roof, inside the walls, and what stands on it.
    ring = [tuple(PATH.point(s, -0.20, 0)[:2]) for s in PATH.samples(0.0, PATH.length, 1.0)]
    m.prism(ring, ROOF - 0.12, ROOF, "Stucco", (206, 204, 198), 0.75, sides=False, bottom=False)
    m.box((TX0 + 0.2, 1.2, ROOF), (TX1 - 0.2, 6.5, ROOF + 1.3), "Stucco", CREAM, 0.5, skip=("-z",))
    units = [(x, y) for x in (9.4, 10.6, 11.8) for y in (8.0, 9.2, 10.4, 11.6, 12.8)]
    units += [(12.2, y) for y in np.arange(15.0, 36.0, 1.45)]
    for x, y in units:
        m.box((x - 0.42, y - 0.42, ROOF), (x + 0.42, y + 0.42, ROOF + 0.72), "Paint", (150, 154, 156), 0.6, skip=("-z",))
        m.prism(arc(x, y, 0.30, 0, 360, 12)[:-1], ROOF + 0.72, ROOF + 0.78, "Paint", (60, 62, 66), 0.7)


# --- The central tower ---------------------------------------------------------------
# (from, to (m out from the middle), how far it stands out, its top, its colour)
STEPS = ((2.55, 3.20, 0.28, 14.70, PERIWINKLE),
         (2.12, 2.55, 0.40, 15.02, SKY),
         (1.08, 2.12, 0.20, 14.90, YELLOW),
         (0.72, 1.08, 0.42, 15.06, SKY),
         (0.54, 0.72, 0.48, 15.46, LAVENDER))
MID = (0.54, 0.34, 15.78)       # the middle bay: half width, how far out, top
WIN_X = 1.60                    # the outer window columns
TOWER_W = 0.93
PANELS = ((4.95, 6.22), (8.10, 9.48))


def carving(m, x, y, w, z0, z1, seed):
    """A carved panel: sinuous sea grass, leaves and blooms in low relief."""
    place = flat(x, y)
    obox(m, place, -w / 2, w / 2, 0.0, 0.03, z0, z1, "Stucco", PANEL, 0.35)
    for u0, u1, v0, v1 in ((-w / 2, w / 2, z0, z0 + 0.045), (-w / 2, w / 2, z1 - 0.045, z1),
                           (-w / 2, -w / 2 + 0.04, z0, z1), (w / 2 - 0.04, w / 2, z0, z1)):
        obox(m, place, u0, u1, 0.03, 0.05, v0, v1, "Stucco", PANEL, 0.2)
    rng = np.random.default_rng(seed)
    h = z1 - z0 - 0.12
    for k, (colour, r, amp) in enumerate(((STEM, 0.024, 0.26), (STEM, 0.018, 0.30), (BLOOM, 0.012, 0.36), (STEM, 0.010, 0.38))):
        phase = rng.random() * 6.3
        waves = (1.1 + 0.35 * k) * max(1.0, h / 1.3)
        base = (k - 1.5) * w * 0.12
        pts = [place(base + amp * w * math.sin(phase + waves * math.pi * f) * (0.55 + 0.45 * f), 0.045 + 0.004 * k, z0 + 0.06 + h * f * (1 - 0.06 * k))
               for f in np.linspace(0, 1, 28)]
        m.tube(pts, r, "Stucco", colour, 0.25, sides=5)
        for f in (0.22, 0.45, 0.68, 0.86):
            if rng.random() < 0.75:
                u = base + amp * w * math.sin(phase + waves * math.pi * f) * (0.55 + 0.45 * f)
                z = z0 + 0.06 + h * f
                side = 1 if rng.random() < 0.5 else -1
                leaf = [(u, z - 0.02), (u + side * 0.07, z + 0.05), (u + side * 0.10, z + 0.17), (u + side * 0.02, z + 0.10)]
                if side < 0:
                    leaf = leaf[::-1]
                for a, b, c in ((0, 1, 2), (0, 2, 3)):
                    m.tri(*(place(np.clip(leaf[i][0], -w / 2 + 0.04, w / 2 - 0.04), 0.052, leaf[i][1]) for i in (a, b, c)), "Stucco", colour, 0.3)
    for i in range(7):
        u = -w * 0.34 + w * 0.68 * i / 6
        z = z0 + 0.07 + 0.05 * (i % 3)
        m.tube([place(u, 0.04, z), place(u + 0.03 * ((i % 2) * 2 - 1), 0.05, z + 0.20)], 0.022, "Stucco", BLOOM if i % 2 else STEM, 0.3, sides=5)


def tower(m):
    """The stepped middle of the front, standing out and above: periwinkle piers,
    pale pilasters, two lavender strips, yellow window bays and carved panels."""
    for sign in (-1, 1):
        for a, b, out, top, colour in STEPS:
            x0, x1 = sorted((XC + sign * a, XC + sign * b))
            if colour != YELLOW:
                m.box((x0, -out, 0.0 if a >= 2.0 else LEDGE1[0]), (x1, WALL_T + 0.3, top), "Stucco", colour, 0.2, skip=("-z",))
                m.box((x0 - 0.01, -out - 0.015, top - 0.05), (x1 + 0.01, WALL_T + 0.32, top + 0.012), "Stucco", BROW, 0.2)
        # The yellow bay: a wall with its two windows.
        x0, x1 = sorted((XC + sign * 1.08, XC + sign * 2.12))
        cx = XC + sign * WIN_X
        holes = [[(cx - TOWER_W / 2, z0), (cx - TOWER_W / 2, z1), (cx + TOWER_W / 2, z1), (cx + TOWER_W / 2, z0)] for z0, z1 in (ROW2, ROW3)]
        m.slab_y([(x0, LEDGE1[0]), (x1, LEDGE1[0]), (x1, 14.90), (x0, 14.90)], -0.20, 0.10, "Stucco", YELLOW, 0.2, holes=holes)
        for z0, z1 in (ROW2, ROW3):
            sashes(m, flat(cx, -0.20), TOWER_W, z0, z1, 2, 1, 6, depth=0.14, seed=int(cx * 311))
        for i, (z0, z1) in enumerate(PANELS):
            carving(m, cx, -0.20, 0.62, z0, z1, 11 + i + 3 * (sign > 0))
        carving(m, cx, -0.20, 0.62, 11.62, 14.55, 31 + (sign > 0))
    half, out, top = MID
    hole = [[(XC - TOWER_W / 2, z0), (XC - TOWER_W / 2, z1), (XC + TOWER_W / 2, z1), (XC + TOWER_W / 2, z0)] for z0, z1 in (ROW2, ROW3)]
    m.slab_y([(XC - half, LEDGE1[0]), (XC + half, LEDGE1[0]), (XC + half, top), (XC - half, top)], -out, 0.10, "Stucco", PERIWINKLE, 0.2, holes=hole)
    for z0, z1 in (ROW2, ROW3):
        sashes(m, flat(XC, -out), TOWER_W, z0, z1, 2, 1, 6, depth=0.16, seed=401)
    for i, (z0, z1) in enumerate(PANELS):
        carving(m, XC, -out, 0.62, z0, z1, 51 + i)
    carving(m, XC, -out, 0.62, 11.62, 15.30, 61)
    # The little stepped cap and the flag.
    m.box((XC - 0.50, -out - 0.02, top), (XC + 0.50, 0.5, top + 0.14), "Stucco", BROW, 0.2)
    m.prism(arc(XC, -0.05, 0.34, 0, 360, 16)[:-1], top + 0.14, top + 0.26, "Stucco", CREAM_LIGHT, 0.2)
    m.prism(arc(XC, -0.05, 0.16, 0, 360, 12)[:-1], top + 0.26, top + 0.46, "Paint", SILVER, 0.3)
    foot, tip = top + 0.46, 20.0
    m.tube([(XC, -0.05, foot), (XC, -0.05, tip)], 0.035, "Paint", SILVER, 0.25, sides=8)
    m.prism(arc(XC, -0.05, 0.07, 0, 360, 10)[:-1], tip, tip + 0.11, "Paint", BRASS, 0.25)
    flag(m, XC + 0.05, -0.05, tip - 0.05)


def flag(m, x, y, top, width=1.55, height=0.95):
    """The stars and stripes, stirring."""
    def p(f, v):
        sag = 0.10 * f * f
        return (x + width * f, y + 0.09 * math.sin(f * 7.0) * f, top - sag - height * v)

    n = 12
    for k in range(13):
        v0, v1 = k / 13, (k + 1) / 13
        colour = (178, 34, 52) if k % 2 == 0 else (240, 240, 240)
        for i in range(n):
            f0, f1 = i / n, (i + 1) / n
            if k < 7 and f1 <= 0.42:
                continue
            m.quad(p(f0, v1), p(f1, v1), p(f1, v0), p(f0, v0), "Fabric", colour, 0.9)
    for i in range(5):
        f0, f1 = 0.42 * i / 5, 0.42 * (i + 1) / 5
        m.quad(p(f0, 7 / 13), p(f1, 7 / 13), p(f1, 0), p(f0, 0), "Fabric", (38, 48, 108), 0.9)


# --- The ground floor, the terrace and the awnings -----------------------------------
def entrance(m):
    """The door: coral-stone piers, glazed double doors with their square
    grilles, a round window over them, the two tall lamps."""
    z0 = TERRACE
    y = -0.02
    m.box((TX0, 0.0, 0.0), (XC - 0.98, WALL_T, LEDGE1[0]), "Stucco", CREAM, 0.3, skip=("-z",))
    m.box((XC + 0.98, 0.0, 0.0), (TX1, WALL_T, LEDGE1[0]), "Stucco", CREAM, 0.3, skip=("-z",))
    for sign in (-1, 1):
        x0, x1 = sorted((XC + sign * 0.98, XC + sign * 2.12))
        m.box((x0, y - 0.10, z0), (x1, 0.0, LEDGE1[0]), "Stone", CORAL, 0.35)
        # the windows between the stone and the pier, on the tower's own face
        x0, x1 = sorted((XC + sign * 2.12, XC + sign * 3.20))
        cx = (x0 + x1) / 2
        for a, b in ((0.82, 2.30), (2.30, 3.85), (3.85, 4.60)):
            sashes(m, flat(cx, -0.42), x1 - x0 - 0.66, a, b, 1, 2, 1, depth=-0.02, seed=int(cx * 97), sill=False)
        # the lamps
        lx = XC + sign * 1.55
        m.box((lx - 0.09, y - 0.15, 1.95), (lx + 0.09, y - 0.10, 3.25), "Paint", SILVER, 0.3)
        m.tube([(lx, y - 0.19, 2.03), (lx, y - 0.19, 3.17)], 0.045, "Neon", WARM, 0.5, sides=8)
        m.light(kind="point", at=[lx, -0.55, 2.6], colour=list(WARM), lumens=200, reach=3.5)
    # Doors.
    m.box((XC - 0.98, 0.10, z0), (XC + 0.98, 0.14, 3.05), "Glass", GLASS, 0.93)
    for x in (XC - 0.95, XC - 0.02, XC + 0.91):
        m.box((x, 0.04, z0), (x + 0.04, 0.10, 3.05), "Paint", (44, 40, 36), 0.4)
    for z in (z0, 3.0):
        m.box((XC - 0.98, 0.04, z), (XC + 0.98, 0.10, z + 0.07), "Paint", (44, 40, 36), 0.4)
    for cx in (XC - 0.48, XC + 0.48):
        for zc in (z0 + 0.55, z0 + 1.20, z0 + 1.85):
            for h in (0.20, 0.09):
                ring = [(cx - h, 0.03, zc - h), (cx + h, 0.03, zc - h), (cx + h, 0.03, zc + h), (cx - h, 0.03, zc + h)]
                m.tube(ring + [ring[0]], 0.012, "Paint", BRASS, 0.3, sides=5)
        m.tube([(cx, 0.03, z0 + 0.1), (cx, 0.03, 2.95)], 0.010, "Paint", BRASS, 0.3, sides=5)
    # The round window over the door.
    m.box((XC - 0.98, 0.08, 3.07), (XC + 0.98, 0.14, 4.62), "Glass", GLASS, 0.88)
    for x in (XC - 0.98, XC - 0.62, XC + 0.58, XC + 0.94):
        m.box((x, 0.02, 3.07), (x + 0.04, 0.08, 4.62), "Paint", SILVER, 0.3)
    for z in (3.07, 4.56):
        m.box((XC - 0.98, 0.02, z), (XC + 0.98, 0.08, z + 0.06), "Paint", SILVER, 0.3)
    for r in (0.56, 0.30):
        m.tube([(XC + r * math.cos(a), 0.03, 3.83 + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 40)], 0.022, "Paint", SILVER, 0.25, sides=6)
    for a in (0.0, math.pi / 2):
        m.tube([(XC - 0.56 * math.cos(a), 0.03, 3.83 - 0.56 * math.sin(a)), (XC + 0.56 * math.cos(a), 0.03, 3.83 + 0.56 * math.sin(a))], 0.018, "Paint", SILVER, 0.3, sides=5)
    # The restaurant's name board over the doors, under the awning.
    m.box((XC - 1.05, -0.16, 2.98), (XC + 1.05, -0.12, 3.30), "Paint", (34, 30, 24), 0.4)
    lettering(m, "OSTERIA POSITANO", flat(XC, -0.16), 0.15, 3.06, 1.90, (214, 176, 90), None, depth=0.012, sw=0.10)
    # Two pale green columns carrying the ledge.
    for sign_ in (-1, 1):
        cx = XC + sign_ * 4.40
        m.prism(arc(cx, -0.85, 0.14, 0, 360, 20)[:-1], 0.0, LEDGE1[0], "Stucco", (178, 208, 186), 0.2, smooth=50, top=False, bottom=False)
        m.prism(arc(cx, -0.85, 0.20, 0, 360, 20)[:-1], LEDGE1[0] - 0.12, LEDGE1[0], "Stucco", BROW, 0.2, smooth=50)


def lettering(m, text, place, height, z, width, face, neon, depth=0.08, sw=0.11, wide=0.62, gap=0.16, tube=0.010):
    """A word on a flat or curved wall: place(u, d, z) is the wall's frame, the
    word centred on u = 0, height tall, no wider than width."""
    word, total = lay_out(text, sw, gap=gap, wide=wide)
    h = min(height, width / total)
    us = -total * h / 2
    for ox, strokes in word:
        put = lambda u, v, d, ox=ox: place(us + (ox + u) * h, d, z + v * h)
        # Faces matte, so their colour holds by day (dark glossy Paint mirrors the sky).
        sub = Mesh()
        channel_letter(sub, strokes, put, depth, face, neon or face, sw, tube)
        P, N, U, C = sub.parts["Paint"]
        for dst, src in zip(m.parts["Stucco"], (P, N, U, [c[:3] + [0.12] for c in C])):
            dst.extend(src)
        for mat in ("Neon",):
            for dst, src in zip(m.parts[mat if neon else "Stucco"], sub.parts[mat]):
                dst.extend(src if neon else [])


def signs(m):
    # MARLIN, silver, standing on the ledge's front edge.
    lettering(m, "MARLIN", flat(XC, -1.10), 0.92, LEDGE1[1] + 0.02, 2.70, (62, 72, 94), NEON_WHITE, depth=0.10, sw=0.15, wide=0.58, gap=0.13, tube=0.010)
    # OSTERIA POSITANO in teal, bent round the 12th Street corner.
    def around(u, d, z):
        return PATH.point(SE + u, d + 0.02, z)

    lettering(m, "OSTERIA POSITANO", around, 0.50, 5.34, 4.2, TEAL, NEON_CYAN, depth=0.07, sw=0.15, wide=0.66, gap=0.14, tube=0.016)


def outline_path():
    """The line the terrace and awnings follow: from a little way down 12th
    Street, round the corner, across the front, round the north corner."""
    pts = [(0.0, 4.3), (0.0, R)] + _corner(R, R, 180, 270)[1:] + [(W - R, 0.0)] + _corner(W - R, R, 270, 360)[1:-4]
    return Path(pts)


def foliage(m, cx, cy, cz, rx, ry, rz, count, colour, size, seed):
    """A clump of leaves or blossom: small leaves scattered through an ellipsoid."""
    rng = np.random.default_rng(seed)
    for _ in range(count):
        v = rng.normal(size=3)
        v = v / np.linalg.norm(v) * rng.random() ** 0.35
        c = np.array([cx + v[0] * rx, cy + v[1] * ry, cz + v[2] * rz])
        a, b = unit(rng.normal(size=3)), unit(rng.normal(size=3))
        b = unit(b - a * np.dot(a, b))
        shade = 0.75 + 0.45 * rng.random()
        col = tuple(int(min(255, x * shade)) for x in colour)
        m.quad(c - a * size, c - b * size * 0.55, c + a * size, c + b * size * 0.55, "Fabric", col, 0.9)


def railing(m, path, s0, s1, out, z):
    """The terrace's sea-green rail: posts, two rippling bars between them, a
    brass handrail over, and a sweeping quarter circle at each end."""
    top = z + 0.82
    if s1 - s0 < 0.3:
        return
    n = max(2, int(round((s1 - s0) / 0.34)))
    for i in range(n + 1):
        s = s0 + (s1 - s0) * i / n
        m.tube([path.point(s, out, z), path.point(s, out, top - 0.04)], 0.016, "Paint", MINT, 0.4, sides=6)
    for level, phase in ((z + 0.20, 0.0), (z + 0.42, math.pi), (z + 0.62, 0.0)):
        pts = [path.point(s0 + (s1 - s0) * k / (n * 6), out, level + 0.055 * math.sin(phase + math.pi * k / 6)) for k in range(n * 6 + 1)]
        m.tube(pts, 0.012, "Paint", MINT, 0.4, sides=5)
    run(m, s0, s1, top, out, 0.028, BRASS, 0.3, mat="Paint", path=path, sides=8)
    reach = min(0.75, (s1 - s0) / 2)
    for end, sign_ in ((s0, 1), (s1, -1)):
        for r in (reach, reach * 0.72):
            m.tube([path.point(end + sign_ * r * math.sin(a), out, z + (top - z - 0.04) / reach * r * math.cos(a)) for a in np.linspace(0, math.pi / 2, 10)],
                   0.022, "Paint", MINT, 0.4, sides=6)


def pillar(m, path, s, out, z1=1.30, half=0.42):
    place = lambda u, d, z: frame_at(s, path)(u, out + d, z)
    obox(m, place, -half, half, -0.20, 0.20, 0.0, z1, "Stone", CORAL, 0.45)
    obox(m, place, -half - 0.04, half + 0.04, -0.24, 0.24, z1, z1 + 0.08, "Stone", (226, 216, 194), 0.3)


def terrace(m):
    """The cafe terrace: a keystone base with its low wall, pillars and rails,
    the steps up to the door, tables, flower boxes, bougainvillea and a hedge."""
    path = outline_path()
    out = TERRACE_OUT
    gap = 1.45          # half the steps' width
    front = lambda x: _outline_s(path, x)
    sa, sb = front(XC - gap), front(XC + gap)
    # The floor, in two parts and the strip behind the steps.
    def floor(s0, s1):
        s = path.samples(s0, s1, 0.5)
        ring = [tuple(path.point(v, out, 0)[:2]) for v in s] + [tuple(path.point(v, -0.02, 0)[:2]) for v in s[::-1]]
        m.prism(ring, 0.0, TERRACE, "Stone", (212, 204, 188), 0.35, bottom=False)

    floor(0.0, sa)
    floor(sb, path.length)
    m.box((XC - gap, -1.45, 0.0), (XC + gap, 0.0, TERRACE), "Stone", (212, 204, 188), 0.35, skip=("-z",))
    for i in range(3):
        y = -out - 0.25 + 0.34 * i
        m.box((XC - gap, y, 0.0), (XC + gap, -1.45, TERRACE * (i + 1) / 3 - (0.001 if i == 2 else 0.0)), "Stone", (222, 214, 198), 0.3, skip=("-z",))
    for x in (XC + 0.15,):
        pts = [(x, -out - 0.20, 0.0), (x, -out - 0.20, 0.95), (x, -1.45, TERRACE + 0.92), (x, -1.05, TERRACE + 0.92), (x, -1.05, TERRACE)]
        m.tube(pts, 0.026, "Paint", BRASS, 0.3, sides=8)
    # The low wall's base course and cap along the edge.
    for s0, s1 in ((0.0, sa), (sb, path.length)):
        band(m, s0, s1, 0.0, TERRACE + 0.10, out + 0.10, CORAL, "Stone", 0.45, path=path, back=out - 0.14, bottom=False)
    # Pillars, and the rails between them.
    marks_a = [0.35, _s_vertex(path, 0.0, R) + ARC * 0.5, front(3.6), sa - 0.45]
    marks_b = [sb + 0.45, front(XC + 4.6), path.length - 0.45]
    for marks in (marks_a, marks_b):
        for s in marks:
            pillar(m, path, s, out)
        for a, b in zip(marks[:-1], marks[1:]):
            railing(m, path, a + 0.42, b - 0.42, out, TERRACE + 0.10)
    # Flower boxes and their blooms on the rails of the corner and the north end.
    for k, s in enumerate(np.linspace(marks_a[1] - 1.5, marks_a[1] + 1.5, 6)):
        place = lambda u, d, z, s=s: frame_at(s, path)(u, out + 0.02 + d, z)
        obox(m, place, -0.22, 0.22, -0.12, 0.12, TERRACE + 0.95, TERRACE + 1.17, "Paint", (176, 96, 66), 0.6)
        c = place(0, 0, TERRACE + 1.27)
        foliage(m, c[0], c[1], c[2], 0.28, 0.20, 0.16, 90, PINK_FLOWER, 0.05, 100 + k)
    for k, s in enumerate((marks_b[1], marks_b[2])):
        c = path.point(s, out, TERRACE + 1.55)
        foliage(m, c[0], c[1], c[2], 0.35, 0.30, 0.22, 120, PINK_FLOWER, 0.055, 130 + k)
    # The bougainvillea arching over the corner.
    for k, f in enumerate(np.linspace(0, 1, 16)):
        s = marks_a[1] - 1.7 + 2.9 * f
        c = path.point(s, out - 0.45, TERRACE + 0.9 + 1.75 * math.sin(math.pi * (0.10 + 0.62 * f)))
        foliage(m, c[0], c[1], c[2], 0.30, 0.30, 0.24, 110, PINK_FLOWER if k % 3 else LEAF, 0.055, 200 + k)
        foliage(m, c[0], c[1], c[2] - 0.08, 0.34, 0.34, 0.26, 50, LEAF, 0.065, 300 + k)
    # Hanging baskets under the awning.
    for k, s in enumerate((front(2.4), front(4.9), front(XC + 1.9), front(XC + 3.9))):
        c = path.point(s, out - 0.35, 2.75)
        m.tube([(c[0], c[1], c[2]), (c[0], c[1], 3.30)], 0.006, "Paint", (60, 60, 60), 0.5, sides=4)
        foliage(m, c[0], c[1], c[2] - 0.08, 0.24, 0.24, 0.20, 90, LEAF if k % 2 else PINK_FLOWER, 0.05, 400 + k)
    # Tables and chairs, with a candle's warm light on some.
    spots = [front(v) for v in (2.3, 3.9, 5.0)] + [front(v) for v in (9.1, 10.7, 12.3)]
    spots += [marks_a[1], 1.55]
    for k, s in enumerate(spots):
        for d in ((0.75,) if k % 2 else (0.75, 1.75)):
            p = path.point(s, d, TERRACE)
            _, t, _ = path.at(s)
            m.props.append({"kind": "BistroSet", "at": [float(p[0]), float(p[1]), TERRACE], "yaw": math.degrees(math.atan2(t[1], t[0])) + (k * 13) % 30 - 15, "scale": 1.0})
    # Plants in stone pots either side of the steps.
    for x in (XC - gap - 0.45, XC + gap + 0.45):
        y = -out + 0.55
        m.props.append({"kind": "StonePlanter", "at": [x, y, TERRACE], "yaw": 0, "scale": 0.9})
        foliage(m, x, y, TERRACE + 0.95, 0.30, 0.30, 0.34, 130, LEAF, 0.07, int(x * 10))
        foliage(m, x, y, TERRACE + 1.05, 0.26, 0.26, 0.24, 24, (236, 214, 40), 0.045, int(x * 10) + 1)
    # The hedge at the kerb north of the steps.
    m.box((XC + 1.9, -4.15, 0.0), (W + 0.3, -3.55, 0.30), "Stucco", (30, 66, 30), 0.9, skip=("-z",))
    foliage(m, XC + 4.5, -3.85, 0.34, 2.7, 0.34, 0.20, 1500, (58, 122, 46), 0.055, 7)


def _s_vertex(path, x, y):
    for p, s in zip(path.p, path.s):
        if abs(p[0] - x) < 1e-6 and abs(p[1] - y) < 1e-6:
            return s
    raise ValueError((x, y))


def _outline_s(path, x):
    return _s_vertex(path, R, 0.0) + (x - R)


def awnings(m):
    """The blue scalloped awning over the terrace, from under the ledge out past
    the tables; the small domed one over the 12th Street door."""
    path = outline_path()
    inner, outer = 1.05, TERRACE_OUT + 0.45
    zi, zo = LEDGE1[0] - 0.20, 3.34
    s = path.samples(0.6, path.length, 0.4)
    prof = [(inner, zi), (inner + 0.55, zi - 0.34), (inner + 1.20, zo + 0.26), (outer, zo)]
    for a, b in zip(s[:-1], s[1:]):
        for (d0, z0), (d1, z1) in zip(prof[:-1], prof[1:]):
            m.quad(path.point(a, d0, z0), path.point(a, d1, z1), path.point(b, d1, z1), path.point(b, d0, z0), "Fabric", AWNING, 0.9)
    # The valance's scallops.
    n = int(path.length / 0.30)
    for i in range(n):
        a = 0.6 + (path.length - 0.6) * i / n
        b = 0.6 + (path.length - 0.6) * (i + 1) / n
        pts = [(a + (b - a) * k / 6, zo - 0.17 - 0.09 * math.sin(math.pi * k / 6)) for k in range(7)]
        for (u0, v0), (u1, v1) in zip(pts[:-1], pts[1:]):
            m.quad(path.point(u0, outer, v0), path.point(u1, outer, v1), path.point(u1, outer, zo), path.point(u0, outer, zo), "Fabric", AWNING, 0.9)
    run(m, 0.6, path.length, zo, outer, 0.012, (240, 244, 248), 0.3, mat="Paint", path=path, sides=5)
    # Closed ends.
    for end in (0.6, path.length):
        for (d0, z0), (d1, z1) in zip(prof[:-1], prof[1:]):
            m.quad(path.point(end, inner, zo - 0.02), path.point(end, d0, z0), path.point(end, d1, z1), path.point(end, d1, zo - 0.02), "Fabric", AWNING, 0.9)
    # Its thin posts.
    for v in (1.2, _s_vertex(path, 0.0, R) + ARC * 0.5, _outline_s(path, 3.6), _outline_s(path, XC - 1.75), _outline_s(path, XC + 1.75), _outline_s(path, XC + 4.6), path.length - 0.3):
        m.tube([path.point(v, TERRACE_OUT, TERRACE + 1.3), path.point(v, outer - 0.08, zo)], 0.025, "Paint", (236, 238, 240), 0.3, sides=8)
    # The door's awning on 12th Street: a quarter dome.
    w, rise, depth = 1.55, 1.45, 1.15
    y0 = DOOR_Y
    n = 8
    ring = lambda f, g: (-depth * math.sin(f * math.pi / 2), y0 + w * g, 3.14 + rise * math.cos(f * math.pi / 2))
    for i in range(n):
        f0, f1 = i / n, (i + 1) / n
        m.quad(ring(f0, -1), ring(f1, -1), ring(f1, 1), ring(f0, 1), "Fabric", AWNING, 0.9)
        for g in (-1, 1):
            m.tri((0.0, y0 + w * g, 3.14), ring(f0, g), ring(f1, g), "Fabric", AWNING, 0.9)
    for i in range(10):
        g0, g1 = -1 + 2 * i / 10, -1 + 2 * (i + 1) / 10
        mid = (g0 + g1) / 2
        m.quad((-depth, y0 + w * g0, 3.02), (-depth, y0 + w * mid, 2.93), (-depth, y0 + w * mid, 3.14), (-depth, y0 + w * g0, 3.14), "Fabric", AWNING, 0.9)
        m.quad((-depth, y0 + w * mid, 2.93), (-depth, y0 + w * g1, 3.02), (-depth, y0 + w * g1, 3.14), (-depth, y0 + w * mid, 3.14), "Fabric", AWNING, 0.9)


# --- The street, and the night --------------------------------------------------------
def street(m):
    """The pink sidewalk up to the walls, the foundation, the palms."""
    m.box((-3.3, -4.3, 0.0), (W + 0.6, 0.0, 0.035), "Stucco", PAVING, 0.95, skip=("-z",))
    m.box((-3.3, 0.0, 0.0), (0.0, D, 0.035), "Stucco", PAVING, 0.95, skip=("-z",))
    ring = [tuple(PATH.point(s, -0.06, 0)[:2]) for s in PATH.samples(0.0, PATH.length, 1.0)]
    m.prism(ring, -0.8, 0.0, "Stucco", (188, 176, 150), 0.9, bottom=False, top=False)
    palm = "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm"
    for x, y, yaw, scale in ((-2.85, 4.9, 30, 1.55), (-2.95, 9.3, 160, 1.75), (W - 0.45, -3.95, 250, 1.75)):
        m.props.append({"mesh": palm, "at": [x, y, -0.2], "yaw": yaw, "scale": scale})


def lighting(m):
    """The night: a magenta line along the roof's edge and up over the tower,
    violet strips on the ledges washing the walls, floods up the tower, warm
    light on the terrace and green up into the palms."""
    # The roofline: round the corners and wings, then stepping up the tower.
    run(m, 0.0, s_north(3.5), CROWN + 0.03, 0.06, 0.030, MAGENTA)
    run(m, s_south(3.5), PATH.length, CROWN + 0.03, 0.06, 0.030, MAGENTA)
    edges = [(a, b, out, top) for a, b, out, top, _ in STEPS] + [(0.0, MID[0], MID[1], MID[2])]
    for sign in (-1, 1):
        pts = []
        for a, b, out, top in sorted(edges, key=lambda e: -e[0]):
            y = -out - 0.04
            pts += [(XC + sign * b, y, top + 0.04), (XC + sign * a, y, top + 0.04)]
        m.tube(pts, 0.030, "Neon", MAGENTA, 1.0, sides=6)
    for x, z in ((XC - 4.6, CROWN), (XC + 4.6, CROWN)):
        m.light(kind="point", at=[x, -0.9, z - 0.15], colour=list(MAGENTA), lumens=110, reach=3.5)
    m.light(kind="point", at=[XC, -1.2, MID[2] - 0.2], colour=list(MAGENTA), lumens=110, reach=3.5)
    # The strips on the ledge over the ground floor (magenta) and the eyebrows (violet).
    for z, colour, lumens in ((BROW2[1], VIOLET, 140), (BROW3[1], VIOLET, 100)):
        out = 0.52
        run(m, 0.05, s_north(3.0), z + 0.025, out, 0.016, colour, 0.5)
        run(m, s_south(3.0), PATH.length - 0.05, z + 0.025, out, 0.016, colour, 0.5)
        for mid, sign in ((SE, 1), (NE, -1)):
            for d in (-1.3, 0.2, 1.7):
                p = PATH.point(mid + sign * d, 0.42, z + 0.22)
                m.light(kind="point", at=[float(p[0]), float(p[1]), float(p[2])], colour=list(colour), lumens=lumens, reach=3.6)
    run(m, 0.05, s_north(3.0), LEDGE1[1] + 0.025, 0.95, 0.016, MAGENTA, 0.5)
    run(m, s_south(3.0), PATH.length - 0.05, LEDGE1[1] + 0.025, 0.95, 0.016, MAGENTA, 0.5)
    for mid, sign in ((SE, 1), (NE, -1)):
        for d in (-1.9, 2.3):        # clear of the letters round the corner
            p = PATH.point(mid + sign * d, 0.55, LEDGE1[1] + 0.14)
            m.light(kind="point", at=[float(p[0]), float(p[1]), float(p[2])], colour=list(MAGENTA), lumens=55, reach=3.0)
    # The strips down the side eyebrows, dimmer.
    for z in (BROW2[1], BROW3[1]):
        run(m, s_south(35.4), s_south(7.9), z + 0.02, 0.36, 0.010, VIOLET, 0.5, step=1.0)
    for y in (12.0, 21.0, 30.0):
        for z in (BROW2[1], BROW3[1]):
            m.light(kind="rect", at=[-0.40, y, z + 0.10], aim=[0.5, 0, 1], width=8.0, height=0.10, colour=list(VIOLET), lumens=150, reach=3.5, barn=0.2)
    # Floods on the ledge, up the tower's pilasters.
    for dx in (-2.85, -0.90, 0.90, 2.85):
        m.tube([(XC + dx, -0.85, LEDGE1[1]), (XC + dx, -0.85, LEDGE1[1] + 0.12)], 0.09, "Paint", (70, 70, 76), 0.4, sides=8)
        m.tube([(XC + dx, -0.85, LEDGE1[1] + 0.12), (XC + dx, -0.85, LEDGE1[1] + 0.14)], 0.07, "Neon", VIOLET, 0.5, sides=8)
        m.light(kind="rect", at=[XC + dx, -0.78, LEDGE1[1] + 0.75], aim=[0, 0.10, 1], width=0.3, height=0.3, colour=list(VIOLET), lumens=210 if abs(dx) < 2 else 300, reach=11.0, barn=0.2)
    # The sign's and the letters' own glow.
    p = PATH.point(SE, 0.9, 5.65)
    m.light(kind="point", at=[float(p[0]), float(p[1]), 5.65], colour=list(NEON_CYAN), lumens=40, reach=2.5)
    # Warm under the awning, and the door.
    path = outline_path()
    for v in (_s_vertex(path, 0.0, R) + ARC * 0.5, _outline_s(path, 3.2), _outline_s(path, XC), _outline_s(path, 10.4)):
        p = path.point(v, 1.35, 3.30)
        m.light(kind="rect", at=[float(p[0]), float(p[1]), 3.12], aim=[0, 0.08, -1], width=0.5, height=0.5, colour=list(WARM), lumens=420, reach=4.5, barn=0.0)
        for dd in (-0.9, 0.9):
            a = path.point(v + dd, 1.9, 3.34)
            m.tube([(a[0], a[1], a[2]), (a[0], a[1], a[2] - 0.09)], 0.035, "Neon", WARM, 1.0, sides=6)
    m.light(kind="point", at=[-1.0, DOOR_Y, 2.7], colour=list(WARM), lumens=220, reach=4.0)
    # Green up into the palms.
    for x, y in ((-2.6, 4.9), (-2.7, 9.3), (W - 0.55, -3.7)):
        m.light(kind="point", at=[x, y, 3.6], colour=list(GREEN), lumens=190, reach=5.0)


# How bright the lit neon is (M_LandmarkNeon's Brightness; the LED strips a third).
NEON_BRIGHTNESS = 9.0


def build():
    m = Mesh()
    shell(m)
    ledges(m)
    crown(m)
    tower(m)
    entrance(m)
    signs(m)
    terrace(m)
    awnings(m)
    street(m)
    lighting(m)
    return m


# Where it stands (OpenStreetMap way 255402268, in the game's metres: x east, z
# south): the front's 12th Street corner and north corner, and a back corner.
SITE = {
    "front_south": [-1398.81, -2234.78],
    "front_north": [-1396.64, -2248.28],
    "back_hint": [-1438.99, -2241.23],
}
# What it clears of the city's boxes and trees, and its own footprint.
LOT = [-3.4, -4.4, W + 0.6, D + 0.8]
FOOTPRINT = [0.0, -TERRACE_OUT, W, D]

PREVIEWS = {
    "front": dict(eye=(XC, -72, 9.0), at=(XC, 0, 9.0), fov=19, night=False),
    "threequarter": dict(eye=(-19, -24, 3.0), at=(2.5, 6, 8.0), fov=50, night=False),
    "side": dict(eye=(-62, D / 2, 8.0), at=(0, D / 2, 7.0), fov=32, night=False),
    "night": dict(eye=(-13, -20, 2.0), at=(4.5, 2, 8.0), fov=52, night=True),
}
