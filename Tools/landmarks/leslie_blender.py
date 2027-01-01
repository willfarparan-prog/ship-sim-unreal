"""The Leslie, 1244 Ocean Drive, modelled in Blender with deco_kit.py. Sizes and sources: leslie.py.

  Tools/landmarks/bl.sh leslie [--reuse] [--draft] [--audit] --render day front street close night night_street match
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deco  # noqa: E402
import deco_kit as K  # noqa: E402
import leslie as M  # noqa: E402
from deco_kit import *  # noqa: E402,F403
from kit import stroke_outline  # noqa: E402

begin(M, seed=1937, wall=M.WALL, trim=M.TRIM, frame=M.FRAME, glass=(112, 132, 138), grime=(128, 121, 108), roof=(208, 202, 190), lit=0.42, drips=(12.9,))
L_, R_, FY, GY, FL, D = M.L, M.R, M.FY, M.GY, M.FL, M.D

UP = Path.plan([(R_, D), (M.XB, D), (M.XB, M.YB), (L_, M.YB), (L_, FY), (R_, FY)])      # the building above the canopy
BACKWALL = Path.plan([(L_, GY), (R_, GY)], closed=False)                                 # the ground floor's front


def fx(x):
    return UP.S(4, x - L_)


def ry(y):
    return UP.S(5, y - FY)


def ly(y):
    return UP.S(3, M.YB - y)


def bu(u):
    return UP.S(0, u)


def gx(x):
    return x - L_


STEEL = (188, 190, 190)
DARK = (34, 33, 34)


# --- Small helpers ------------------------------------------------------------------------------------
def beam(p, q, w, h, kind, colour, alpha=0.4, ease=0.008, ends=True):
    """A bar w wide and h deep between two points in space, its long edges eased."""
    p, q = np.array(p, float), np.array(q, float)
    t = (q - p) / np.linalg.norm(q - p)
    a = np.cross(t, Z)
    if np.linalg.norm(a) < 1e-3:
        a = np.array([1.0, 0, 0])
    a /= np.linalg.norm(a)
    b = np.cross(a, t)
    x, y, e = w / 2, h / 2, min(ease, w / 2.1, h / 2.1)
    ring = [(-x + e, -y), (x - e, -y), (x, -y + e), (x, y - e), (x - e, y), (-x + e, y), (-x, y - e), (-x, -y + e)]
    P0, P1 = [p + a * u + b * v for u, v in ring], [q + a * u + b * v for u, v in ring]
    for i in range(8):
        j = (i + 1) % 8
        m = (P0[i] + P0[j]) / 2 - p
        G.poly(kind, [P0[i], P0[j], P1[j], P1[i]], colour, alpha, want=m)
    if ends:
        G.poly(kind, P0, colour, alpha, want=-t)
        G.poly(kind, P1, colour, alpha, want=t)


def post(x, y, z0, z1, w, d, colour, kind="Stucco", alpha=0.14, ease=0.010, top=True):
    beam((x, y, z0), (x, y, z1), w, d, kind, colour, alpha, ease, top)


def pump(kind, c, r, colour, alpha=0.4, seg=10, squash=1.0):
    """A ball."""
    lathe(kind, (c[0], c[1]), [(max(r * math.sin(t), 0.0), c[2] - r * squash * math.cos(t)) for t in np.linspace(0, PI, 6)], colour, alpha, seg)


def frm(f, u0, u1, z0, z1, d, w, t, colour, alpha=0.42):
    """The kit's frame_ with the butt ends closed too (they show from below)."""
    f.box("Enamel", u0, u0 + w, z0, z1, d, d + t, colour, alpha, "olrTB")
    f.box("Enamel", u1 - w, u1, z0, z1, d, d + t, colour, alpha, "olrTB")
    f.box("Enamel", u0 + w, u1 - w, z0, z0 + w, d, d + t, colour, alpha, "oTB")
    f.box("Enamel", u0 + w, u1 - w, z1 - w, z1, d, d + t, colour, alpha, "oTB")


def dark(f, u0, u1, z0, z1, d):
    """Something dark behind the joints between leaves and frames."""
    f.quad("Enamel", u0, u1, z0, z1, d, (52, 52, 52), 0.7)


def ring_(kind, pts, r, colour, alpha=0.4, sides=6):
    """A closed loop of straight bars. (The kit's tube() loses its frame where a path turns a full
    90 degrees from one point to the next, and that piece comes out inside out.)"""
    for a, b in zip(pts, pts[1:] + pts[:1]):
        tube(kind, [a, b], r, colour, alpha, sides)


def shade(c, f):
    return L(c) * f


def fluted(path, s0, s1, z0, z1, grooves, wide, out, deep, colour):
    """A low pilaster: broad flat ribs, and between them soft dished channels (centres from s0;
    wide: from flank to flank), which scallop its top against the sky."""
    k = 8
    q = [(s0, out, 0.0, 0.0)]                                               # s, depth, slope, how far down the channel
    for c in grooves:
        for i in range(k + 1):
            a = 2 * math.pi * i / k
            t = (1 - math.cos(a)) / 2
            q.append((s0 + c + wide * (2 * i / k - 1), out - deep * t, -deep * math.pi / (2 * wide) * math.sin(a), t))
    q.append((s1, out, 0.0, 0.0))
    zs = np.linspace(z0, z1, max(2, round((z1 - z0) / 0.8)) + 1)
    for a, b in zip(q[:-1], q[1:]):
        i = path.seg((a[0] + b[0]) / 2)
        ns = [path.N(p[0], i) - path.T(p[0], i) * p[2] for p in (a, b)]
        ns = [v / np.linalg.norm(v) for v in ns]
        for lo, hi in zip(zs[:-1], zs[1:]):
            cs = [dirty(weather(colour, p[0], z, False), 0.05 * p[3]) for p, z in ((a, lo), (b, lo), (b, hi), (a, hi))]
            G.poly("Stucco", [path.P(a[0], lo, a[1], i), path.P(b[0], lo, b[1], i), path.P(b[0], hi, b[1], i), path.P(a[0], hi, a[1], i)], cs, 0.12, normals=[ns[0], ns[1], ns[1], ns[0]], want=ns[0] + ns[1])
        for z, up in ((z0, False), (z1, True)):
            G.poly("Stucco", [path.P(a[0], z, 0, i), path.P(b[0], z, 0, i), path.P(b[0], z, b[1], i), path.P(a[0], z, a[1], i)], dirty(colour, 0.3 if up else 0), 0.14, want=Z if up else -Z)
    for s, left in ((s0, True), (s1, False)):
        end_s(path, s, z0, z1, 0.0, out, "Stucco", colour, 0.12, left)


def eyebrow(path, s0, s1, z0, z1, out, edge=M.TRIM, under=M.UNDER, left=True, right=True):
    """A straight-edged concrete eyebrow: weathered edge and top, painted yellow under."""
    e = 0.012
    pr = [(out - 0.01, z0), (out, z0 + e), (out, z1 - 2 * e), (out - 2 * e, z1), (0.0, z1 + 0.012)]
    c0 = L(edge)
    pn = profile_normals(pr)
    for i, a, b in path.spans(s0, s1, flat=0.35):
        m = (a + b) / 2
        na, nb = path.N(a, i, m), path.N(b, i, m)
        for j in range(4):
            (d0, y0), (d1, y1) = pr[j], pr[j + 1]
            e0, e1 = pn[j]
            f0, f1 = ((0.05, 0.10), (0.05, 0.30), (0.42, 0.5), (0.5, 0.5))[j]
            q = [path.P(a, y0, d0, i), path.P(b, y0, d0, i), path.P(b, y1, d1, i), path.P(a, y1, d1, i)]
            k = [0.25 + 0.75 * streak(s * 1.7 + z0 * 5) for s in (a, b)]
            G.poly("Stucco", q, [dirty(c0, f0 * k[0]), dirty(c0, f0 * k[1]), dirty(c0, f1 * k[1]), dirty(c0, f1 * k[0])], 0.16,
                   normals=[na * e0[0] + Z * e0[1], nb * e0[0] + Z * e0[1], nb * e1[0] + Z * e1[1], na * e1[0] + Z * e1[1]], want=na + nb + Z * (1 if j > 1 else 0))
    flat_s(path, s0, s1, 0.0, out - 0.01, z0, "Stucco", L(under), 0.12, down=True)
    for s, on, lf in ((s0, left, True), (s1, right, False)):
        if on:
            end_s(path, s, z0, z1, 0.0, out, "Stucco", dirty(edge, 0.08), 0.14, lf)
            q, t = path.P(s, z1, 0.0), path.P(s + (0.01 if lf else -0.01), z1, 0.0)      # (and the sliver under the top's fall)
            G.poly("Stucco", [q, path.P(s, z1, out - 2 * e), path.P(s, z1 + 0.012, 0.0)], dirty(edge, 0.08), 0.14, want=np.array(q) - np.array(t))


def leslie_window(f, u0, u1, z0, z1, alpha=None, frame=None, d=0.0, hinge=1, plain_side=False):
    """The hotel's window today: a wide aluminium frame, a plain light over two by three panes."""
    c = tone(frame or M.FRAME, 0.02, 0.004)
    alpha = room(style=RNG.choices(("curtain", "dark"), (4, 6))[0]) if alpha is None else alpha
    frm(f, u0, u1, z0, z1, d - 0.02, 0.035, 0.055, c)
    dark(f, u0, u1, z0, z1, d - 0.021)
    a, b, lo, hi = u0 + 0.034, u1 - 0.034, z0 + 0.034, z1 - 0.034
    frm(f, a, b, lo, hi, d - 0.01, 0.062, 0.058, c * 1.03)
    a, b, lo, hi = a + 0.062, b - 0.062, lo + 0.062, hi - 0.062
    pane(f, a, b, lo, hi, d, alpha)
    zt = hi - (hi - lo) * 0.235
    bar = 0.010
    f.box("Enamel", a, b, zt - bar, zt + bar, d, d + 0.022, c * 1.08, 0.4, "oTB")
    for k in (1, 2):
        z = lo + (zt - lo) * k / 3
        f.box("Enamel", a, b, z - bar, z + bar, d, d + 0.020, c * 1.08, 0.4, "oTB")
    if not plain_side:
        m = (a + b) / 2
        f.box("Enamel", m - bar, m + bar, lo, zt - bar, d, d + 0.024, c * 1.08, 0.4, "olr")
    if hinge:
        u = u1 - 0.036 if hinge > 0 else u0 + 0.036
        for z in (z0 + 0.13, (z0 + z1) / 2 + 0.02, z1 - 0.22):
            f.box("Enamel", u - 0.011, u + 0.011, z, z + 0.085, d + 0.03, d + 0.060, (62, 60, 58), 0.5)


def pair(f, u0, u1, z0, z1, alpha=None, frame=None, d=0.0):
    """Two of them side by side."""
    m = (u0 + u1) / 2
    leslie_window(f, u0, m, z0, z1, alpha, frame, d, -1)
    leslie_window(f, m, u1, z0, z1, alpha, frame, d, 1)


def french(f, u0, u1, z0, z1, d=0.0, alpha=None, cols=2, rows=4, c=None, stile=0.075, hinge=0):
    """One glazed leaf with its glazing bars."""
    c = tone(c or (222, 224, 220), 0.015, 0.003)
    frm(f, u0, u1, z0, z1, d - 0.01, stile, 0.05, c, 0.35)
    a, b, lo, hi = u0 + stile, u1 - stile, z0 + stile, z1 - stile
    pane(f, a, b, lo, hi, d, room(True, "curtain") if alpha is None else alpha)
    for k in range(1, cols):
        x = a + (b - a) * k / cols
        f.box("Enamel", x - 0.010, x + 0.010, lo, hi, d, d + 0.022, c, 0.35, "olr")
    for k in range(1, rows):
        z = lo + (hi - lo) * k / rows
        f.box("Enamel", a, b, z - 0.010, z + 0.010, d, d + 0.020, c, 0.35, "oTB")
    if hinge:
        u = u0 + 0.012 if hinge < 0 else u1 - 0.012
        for t in (0.12, 0.5, 0.88):
            z = z0 + (z1 - z0) * t
            f.box("Enamel", u - 0.012, u + 0.012, z - 0.05, z + 0.05, d + 0.04, d + 0.058, (110, 110, 108), 0.4)


# --- The building ---------------------------------------------------------------------------------------
def body():
    F2, F3 = M.F2, M.F3
    front = [(fx(a), fx(b), *f) for f in (F2, F3) for a, b in M.WINS]
    bay = (fx(M.BAY[0]), fx(M.BAY[3]), M.MOULD_Z[1] + 0.02, F3[1] + 0.09)
    paint = [(fx(a), fx(b), M.MOULD_Z[1], 12.0, M.PILASTER) for a, b in M.PILS]
    wall(UP, ly(GY), ry(GY), M.ZC, 11.6, front + [bay], paint=paint, foot=False)
    # the sides: measured on the right (camera C); the left is taken as its mirror, and what lies
    # behind the palms and the Carlyle repeats the same rhythm (estimates)
    s2, s3 = (5.45, 6.93), (8.38, 9.86)
    n2, n3 = (6.02, 6.97), (8.95, 9.90)
    right_pairs = [(3.05, 4.45), (10.9, 12.6), (15.95, 17.7), (23.3, 25.0), (29.2, 30.9), (34.2, 35.9)]
    small = [(6.65, 7.5), (20.6, 21.4), (27.0, 27.8), (32.4, 33.2)]
    slim = [(8.35, 9.05)]
    balcony = [15.95, 23.3, 29.2, 34.2]
    rp = [(ry(a), ry(b), *z) for z in (s2, s3) for a, b in right_pairs if not (z is s3 and a in balcony)]
    rb = [(ry(a), ry(b), 7.95, 10.0) for a, b in right_pairs if a in balcony]
    rs = [(ry(a), ry(b), *z) for z in (n2, n3) for a, b in small]
    rn = [(ry(a), ry(b), z0, z1) for a, b in slim for z0, z1 in ((5.45, 6.75), (8.38, 9.68))]
    rg = [(ry(a), ry(b), 2.12, 3.68) for a, b in ((15.7, 17.5), (20.5, 22.1), (24.0, 25.6), (29.0, 30.6), (34.4, 36.0))]
    tall, door, teal = (ry(3.62), ry(4.46), 1.08, 3.24), (ry(7.62), ry(8.64), FL, 3.20), (ry(10.65), ry(12.45), 1.42, 3.74)
    slot = (0.5, 1.2)
    wall(UP, ry(GY), UP.length, 0.0, 11.6, rp + rb + rs + rn + rg + [tall, door, teal], step=(0.8, 0.8))
    lp = [(ly(b), ly(a), *z) for z in (s2, s3) for a, b in ((3.05, 4.45), (10.9, 12.6), (16.0, 17.7), (21.6, 23.3), (26.8, 28.5))]
    ls = [(ly(b), ly(a), *z) for z in (n2, n3) for a, b in ((6.65, 7.5), (14.0, 14.8), (19.4, 20.2), (24.8, 25.6))]
    lg = [(ly(b), ly(a), 2.12, 3.68) for a, b in ((16.0, 17.7), (21.6, 23.3), (26.8, 28.5))]
    ltall = [(ly(b), ly(a), 1.08, 3.24) for a, b in ((3.62, 4.46), (7.6, 8.44), (11.4, 12.24))]
    x1 = [(UP.S(1, a), UP.S(1, a + 1.5), *z) for z in (s2, s3) for a in (1.6, 5.2)]
    wall(UP, UP.S(1, 0.0), ly(GY), 0.0, 11.6, lp + ls + lg + ltall + x1, step=(0.8, 0.8))
    for h in front:
        reveal(UP, h, 0.09)
        leslie_window(UP.facet(h[0], h[1], -0.06), 0, h[1] - h[0], h[2], h[3], hinge=1 if h[0] > fx(8) else -1)
    for h in rp + rg + lp + lg + x1:
        reveal(UP, h, 0.12)
        pair(UP.facet(h[0], h[1], -0.09), 0, h[1] - h[0], h[2], h[3])
        sill(UP, h[0], h[1], h[2], 0.03, 0.05, over=0.03)
    for h in rs + rn + ls:
        reveal(UP, h, 0.12)
        leslie_window(UP.facet(h[0], h[1], -0.09), 0, h[1] - h[0], h[2], h[3])
        sill(UP, h[0], h[1], h[2], 0.03, 0.05, over=0.03)
    for h in rb:
        balcony_door(h)
    for h in [tall] + ltall:
        reveal(UP, h, 0.13)
        f, w = UP.facet(h[0], h[1], -0.10), h[1] - h[0]
        french(f, 0, w, h[2], h[2] + 1.55, cols=2, rows=4)
        fixed(f, 0, w, h[2] + 1.55, h[3], 1, 1, room(True, "curtain"), (222, 224, 220))
    reveal(UP, door, 0.15)
    f, w = UP.facet(door[0], door[1], -0.12), door[1] - door[0]
    french(f, 0, w, door[2], door[2] + 2.12, cols=2, rows=5, stile=0.09, hinge=-1)
    fixed(f, 0, w, door[2] + 2.12, door[3], 1, 1, room(True, "dark"), (222, 224, 220))
    f.tube("Enamel", [(w - 0.12, door[2] + 0.95, 0.04), (w - 0.12, door[2] + 0.95, 0.10), (w - 0.24, door[2] + 0.95, 0.10)], 0.012, STEEL, 0.25, 6)
    reveal(UP, teal, 0.13)
    f, w = UP.facet(teal[0], teal[1], -0.10), teal[1] - teal[0]
    fixed(f, 0, w, teal[2], teal[3] - 0.62, 2, 1, room(True, "dark"), (196, 200, 198))
    fixed(f, 0, w, teal[3] - 0.62, teal[3], 2, 1, room(True, "dark"), (196, 200, 198))
    lamp(UP.facet(ry(5.5), ry(5.9)), 0.1, 3.3, "tube", metal=(120, 118, 110))
    tube_rims(UP.facet(ry(5.5), ry(5.9)), 0.1, 3.3, (120, 118, 110))
    # rain pipes and small things on the sides
    for y in (13.6, 26.4):
        s = ry(y)
        tube("Enamel", [UP.P(s, 0.1, 0.07), UP.P(s, 12.3, 0.07)], 0.05, (232, 230, 222), 0.5, 8)
        for z in (1.0, 4.0, 7.2, 10.4):
            box_s(UP, s - 0.08, s + 0.08, z, z + 0.05, 0, 0.13, "Enamel", (200, 198, 190), 0.5)
    for y in (14.6, 19.0, 28.3):
        s = ry(y)
        box_s(UP, s, s + 0.26, 7.3, 7.5, 0.0, 0.03, "Enamel", (190, 188, 180), 0.6)
        box_s(UP, s, s + 0.26, 10.3, 10.5, 0.0, 0.03, "Enamel", (190, 188, 180), 0.6)


def balcony_door(h):
    """A French window with a glass guard on a thin slab (the right side, third floor)."""
    reveal(UP, h, 0.15)
    f, w = UP.facet(h[0], h[1], -0.12), h[1] - h[0]
    for k in range(2):
        french(f, w * k / 2, w * (k + 1) / 2, h[2], h[3], cols=2, rows=5, stile=0.07, alpha=room(style="curtain"))
    box_s(UP, h[0] - 0.12, h[1] + 0.12, h[2] - 0.16, h[2], 0, 0.42, "Stucco", M.TRIM, 0.14)
    s0, s1, z0, z1 = h[0] - 0.08, h[1] + 0.08, h[2] + 0.08, h[2] + 1.02
    g = Facet(UP.P(s0, 0, 0.38), UP.P(s1, 0, 0.38))
    for dd, want in ((0.0, 1), (-0.012, -1)):
        g.quad("Glass", 0.03, g.L - 0.03, z0, z1 - 0.04, dd, (168, 200, 196), 0.92, want=(0, 0, want))
    for u in (0.0, g.L):
        for o in (0.0, -0.36):
            g.tube("Enamel", [(u, h[2], o), (u, z1, o)], 0.018, (170, 196, 192), 0.3, 6)
        g.tube("Enamel", [(u, z1, 0.0), (u, z1, -0.38)], 0.022, (170, 196, 192), 0.3, 6)
        g.tube("Enamel", [(u, z0 + 0.05, 0.0), (u, z0 + 0.05, -0.38)], 0.014, (170, 196, 192), 0.3, 6)
    g.tube("Enamel", [(0, z1, 0), (g.L, z1, 0)], 0.022, (170, 196, 192), 0.3, 8)
    g.tube("Enamel", [(0, z0, 0), (g.L, z0, 0)], 0.014, (170, 196, 192), 0.3, 6)


def parapets():
    a, b = M.XEND
    p, q = M.PILS
    front = [(ly(GY), fx(a), M.ZEND), (fx(a), fx(p[0]), M.ZWING), (fx(p[0]), fx(p[1]), M.ZPIL), (fx(p[1]), fx(q[0]), M.ZCROWN), (fx(q[0]), fx(q[1]), M.ZPIL),
             (fx(q[1]), fx(b), M.ZWING), (fx(b), ry(GY), M.ZEND)]
    stepped(UP, front, 11.6, M.ZR, paint=[(fx(p[0]), fx(p[1]), 11, 14, M.PILASTER), (fx(q[0]), fx(q[1]), 11, 14, M.PILASTER)], thick=0.24, cap=0.035)
    for s0, s1 in ((ry(GY), UP.length), (0.0, ly(GY))):
        wall(UP, max(s0, UP.S(1, 0.0)), s1, 11.6, M.ZEND, foot=False, step=(0.8, 0.8))
        strip(UP, s0, s1, M.ZR, M.ZEND, -0.24, "Stucco", dirty(M.WALL, 0.2), 0.2, out=False)
        box_s(UP, s0, s1, M.ZEND, M.ZEND + 0.035, -0.26, 0.02, "Stucco", M.TRIM, 0.14, "oiTB")
    wall(UP, 0.0, UP.S(1, 0.0), 11.6, M.ZEND, (), M.BACK, foot=False, step=(0.8, 0.8))
    # the pilasters
    for u, v in M.PILS:
        fluted(UP, fx(u), fx(v), M.MOULD_Z[1] - 0.02, M.ZPIL + 0.07, [(v - u) / 2 + M.GROOVES[0] * k for k in range(-2, 3)], M.GROOVES[1], 0.056, 0.034, M.PILASTER)
        strip(UP, fx(u), fx(v), M.ZPIL, M.ZPIL + 0.07, 0.0, "Stucco", M.PILASTER, 0.14, out=False)
    for u, v in M.STRIPES:
        strip(UP, fx(u), fx(v), M.ZWING, M.ZWING + 0.05, 0.0, "Stucco", M.STRIPE, 0.14, out=False)
        for z0, z1 in ((M.EB2[1], M.EB3[0]), (M.EB3[1], M.ZWING + 0.05)):
            fluted(UP, fx(u), fx(v), z0, z1, *M.STRIPE_GROOVES, 0.034, 0.012, M.STRIPE)


def eyebrows():
    p, q = M.PILS
    for lo, hi in (M.EB2, M.EB3):
        eyebrow(UP, ly(M.EB_SIDE), fx(p[0]), lo, hi, M.EB_OUT)
        eyebrow(UP, fx(q[1]), ry(M.EB_SIDE), lo, hi, M.EB_OUT)
        for t in (0.32, 0.71):                                          # old patches in the edge
            for a, b in ((L_, p[0]), (q[1], R_)):
                s = fx(a + (b - a) * t)
                box_s(UP, s, s + 0.05, lo + 0.02, hi - 0.01, M.EB_OUT, M.EB_OUT + 0.003, "Stucco", dirty(M.TRIM, 0.35), 0.2, "oTBlr")


def bay_windows():
    """The three-sided bay: 17 cm deep, a casement between two slanting side lights, twice."""
    a, b, c, d = M.BAY
    B = Path.plan([(a, FY), (b, FY - M.BAY_OUT), (c, FY - M.BAY_OUT), (d, FY)], closed=False, arris=0.0)
    s = [B.S(0, 0.0), B.S(1, 0.0), B.S(2, 0.0), B.length]
    sides = lambda z: [(s[0] + 0.07, s[1] - 0.03, *z), (s[2] + 0.03, s[3] - 0.07, *z)]  # noqa: E731
    holes = []
    for z in (M.F2, M.F3):
        z = (z[0], z[1] + (0.02 if z is M.F2 else 0.06))
        holes += [(s[0] + 0.07, s[3] - 0.07, *z)]
    wall(B, 0, B.length, M.MOULD_Z[1] - 0.04, M.F3[1] + 0.10, holes, foot=False, drips=(8.3,), step=(0.25, 0.5))
    # from the pilasters to the bay, a sliver of wall each side
    for x0, x1 in ((M.PILS[0][1], a), (d, M.PILS[1][0])):
        if x1 - x0 > 0.01:
            wall(UP, fx(x0), fx(x1), M.MOULD_Z[1] - 0.02, M.F3[1] + 0.10, foot=False)
    for z in (M.F2, M.F3):
        z0, z1 = z[0], z[1] + (0.02 if z is M.F2 else 0.06)
        side_alpha = room(style="dark")
        for k, (u, v, *_r) in enumerate(sides((z0, z1))):
            f = Facet(B.P(u, 0, -0.03, 2 * k), B.P(v, 0, -0.03, 2 * k))
            c_ = tone(M.FRAME, 0.02, 0.004)
            w = 0.026
            frm(f, 0, f.L, z0, z1, -0.02, w, 0.045, c_)
            pane(f, w, f.L - w, z0 + w, z1 - w, 0.0, side_alpha)
            if k and z is M.F3:                                             # (this one has a single sheet of glass)
                continue
            for j in (1, 2, 3):
                zz = z0 + w + (z1 - z0 - 2 * w) * (j / 3 * 0.765 if j < 3 else 0.765)
                f.box("Enamel", w, f.L - w, zz - 0.010, zz + 0.010, 0.0, 0.02, c_ * 1.08, 0.4, "oTB")
        f = Facet(B.P(s[1], 0, -0.03, 1), B.P(s[2], 0, -0.03, 1))
        leslie_window(f, 0.035, f.L - 0.035, z0, z1, hinge=1)
        for q in (B.P(s[1], 0, -0.005, 1), B.P(s[2], 0, -0.005, 1)):       # the bright round mullions
            tube("Enamel", [(q[0], q[1], z0), (q[0], q[1], z1)], 0.042, (232, 234, 234), 0.18, 10)
        flat_poly("Stucco", [(*B.P(t, 0, 0.0)[:2], z0 + 0.001) for t in s] + [(d, FY + 0.05, z0 + 0.001), (a, FY + 0.05, z0 + 0.001)], dirty(M.WALL, 0.15), Z, 0.2)
        # the opening's head and jambs, so that no view slips between the wall and the frames
        flat_poly("Stucco", [(*B.P(t, 0, 0.0)[:2], z1 - 0.001) for t in s] + [(d, FY + 0.16, z1 - 0.001), (a, FY + 0.16, z1 - 0.001)], dirty(M.WALL, 0.15), -Z, 0.2)
        for u, i, way in ((s[0] + 0.069, 0, 1), (s[3] - 0.069, 2, -1)):
            p, q = B.P(u, 0, 0.0, i), B.P(u, 0, -0.18, i)
            G.poly("Stucco", [(p[0], p[1], z0), (q[0], q[1], z0), (q[0], q[1], z1), (p[0], p[1], z1)], dirty(M.WALL, 0.15), 0.2, want=(way, 0, 0))
    # its own three-sided eyebrows
    for lo, hi in (M.EB2, M.EB3):
        pts = [(x, FY - y) for x, y in M.BAY_EB]
        E_ = Path.plan(pts, closed=False, arris=0.0)
        e = 0.014
        for i, u, v in E_.spans(0, E_.length, flat=0.3):
            na = E_.N((u + v) / 2, i)
            k = [0.25 + 0.75 * streak(q * 1.7 + lo) for q in (u, v)]
            for (z0, d0), (z1, d1), f0, f1 in (((lo, -0.008), (lo + e, 0), 0.05, 0.05), ((lo + e, 0), (hi - 2 * e, 0), 0.05, 0.28), ((hi - 2 * e, 0), (hi, -2 * e), 0.42, 0.5)):
                G.poly("Stucco", [E_.P(u, z0, d0, i), E_.P(v, z0, d0, i), E_.P(v, z1, d1, i), E_.P(u, z1, d1, i)],
                       [dirty(M.TRIM, f0 * k[0]), dirty(M.TRIM, f0 * k[1]), dirty(M.TRIM, f1 * k[1]), dirty(M.TRIM, f1 * k[0])], 0.16, want=na + Z * (0.6 if d1 < 0 else 0))
        top = [tuple(E_.P(q, 0, -2 * e)[:2]) for q in [0, *[E_.S(j, 0) for j in (1, 2, 3, 4)], E_.length]]
        flat_poly("Stucco", [(x, min(y, FY + 0.02), hi) for x, y in top], dirty(M.TRIM, 0.3), Z, 0.2)
        foot = [tuple(E_.P(q, 0, -0.008)[:2]) for q in [0, *[E_.S(j, 0) for j in (1, 2, 3, 4)], E_.length]]      # (ends where the edge begins)
        deck([(x, min(y, FY + 0.02)) for x, y in foot], lo, M.UNDER, alpha=0.12, down=True)


def moulding():
    """The stepped yellow moulding under the second floor, its ends stepping in."""
    lo, hi = M.MOULD_Z
    x0, x1 = M.MOULD[0] + 0.33, M.MOULD[1] - 0.33
    U = Path.plan([(x0, FY + 0.02), (x0, FY), (x1, FY), (x1, FY + 0.02)], closed=False, arris=0.004)
    h_ = (hi - lo - 0.02) * 0.235                                          # three steps, and a taller band over them
    pr = []
    for k, d in enumerate((0.16, 0.195, 0.24, 0.33)):
        z0 = lo + h_ * k
        h = h_ if k < 3 else hi - 0.02 - z0
        pr += [(d - 0.045, z0), (d - 0.008, z0 + 0.012), (d, z0 + 0.026), (d, z0 + h - 0.024), (d - 0.012, z0 + h - 0.010), (d - 0.05, z0 + h)]
    pr = [(0.0, lo)] + pr[:-2] + [(0.33, hi - 0.03), (0.316, hi - 0.012), (0.0, hi + 0.055)]
    pn = profile_normals(pr)
    for i, a, b in U.spans(0, U.length, flat=0.8):
        m = (a + b) / 2
        na, nb = U.N(a, i, m), U.N(b, i, m)
        for j in range(len(pr) - 1):
            (d0, z0), (d1, z1) = pr[j], pr[j + 1]
            e0, e1 = pn[j]
            last = j == len(pr) - 2
            c = L(M.MOULDING) if z0 < lo + 3 * h_ - 0.01 else L(M.MOULDING_TOP)
            cs = [dirty(c, (0.22 if last else 0.05) * (0.3 + streak(s))) for s in (a, b, b, a)]
            G.poly("Stucco", [U.P(a, z0, d0, i), U.P(b, z0, d0, i), U.P(b, z1, d1, i), U.P(a, z1, d1, i)], cs, 0.12,
                   normals=[na * e0[0] + Z * e0[1], nb * e0[0] + Z * e0[1], nb * e1[0] + Z * e1[1], na * e1[0] + Z * e1[1]], want=na + nb + Z * (e0[1] + e1[1]) * 2)
    # the two floodlights at the foot of the pilasters: long low fittings painted like the moulding
    for u, v in M.PILS:
        x = (u + v) / 2
        rbox("Enamel", (x - 0.17, FY - 0.15, hi + 0.02), (x + 0.17, FY - 0.045, hi + 0.080), M.MOULDING_TOP, 0.5, 0.010)
        G.poly("Neon", [(x - 0.15, FY - 0.138, hi + 0.082), (x + 0.15, FY - 0.138, hi + 0.082), (x + 0.15, FY - 0.057, hi + 0.082), (x - 0.15, FY - 0.057, hi + 0.082)], (255, 240, 214), 0.5, want=Z)


def _bars(w, mid=None, top=None, stem=0.082, bar=0.066):
    """An L, or an E, as one outline on a cell 1 tall: its upright a little stouter than its bars."""
    pts = [(0.0, 0.0), (w, 0.0), (w, bar), (stem, bar)]
    if mid:
        lo = 0.36 - bar / 2
        pts += [(stem, lo), (mid, lo), (mid, lo + bar), (stem, lo + bar)]
    return pts + ([(stem, 1 - bar), (top, 1 - bar), (top, 1.0)] if top else [(stem, 1.0)]) + [(0.0, 1.0)]


GLYPH = {"L": _bars(0.302), "E": _bars(0.318, 0.298, 0.308), "I": [(0.0, 0.0), (0.084, 0.0), (0.084, 1.0), (0.0, 1.0)]}


def letters():
    """LESLIE: 76 cm high, 26 cm deep, narrow and low-waisted, standing on a white rail. Shapes and
    depth from the A picture, where a centimetre is about a pixel. Not the kit's sign()."""
    z0, z1 = M.LETTERS_Z
    h = z1 - z0
    face, back = 0.15, 0.415
    dark = shade(M.LETTER, 0.86)
    for ch, x in (("L", 6.815), ("E", 7.152), ("S", 7.515), ("L", 7.945), ("I", 8.290), ("E", 8.512)):
        place = lambda u, v, d=0.0, x=x: np.array([x + u * h, back - d, z0 + v * h])  # noqa: E731
        if ch == "S":
            line = []
            for t in np.linspace(25, 262, 15):                            # top bowl, then the lower one
                a = math.radians(t)
                line.append((0.192 + 0.166 * math.cos(a), 0.772 + 0.187 * math.sin(a) * (1 if t < 180 else 0.94)))
            low = [(0.205 + 0.172 * math.cos(math.radians(t)), 0.258 + 0.216 * math.sin(math.radians(t))) for t in np.linspace(58, -150, 14)]
            line = line[:-2] + [(0.125, 0.60), (0.20, 0.52)] + low
            q = np.array(line, float)                                     # (an even, smooth run through them: no flats on its side)
            for _ in range(3):
                q[1:-1] = 0.25 * q[:-2] + 0.5 * q[1:-1] + 0.25 * q[2:]
            lo, hi = q[:, 1].min(), q[:, 1].max()                         # (smoothing shrinks it: back to its height, a hair over the straight letters')
            q[:, 1] = 0.033 + (q[:, 1] - lo) * (0.967 - 0.033) / (hi - lo)
            run_ = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
            at = np.linspace(0, run_[-1], 44)
            line = list(zip(np.interp(at, run_, q[:, 0]), np.interp(at, run_, q[:, 1])))
            shapes = [[tuple(p) for p in stroke_outline(line, 0.080, False)[0]]]
        else:
            shapes = [GLYPH[ch]]
        for flat in shapes:
            tris = [[flat[i] for i in t] for t in K.tessellate_polygon([[K.Vector((*p, 0)) for p in flat]])]
            area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(flat, flat[1:] + flat[:1]))
            turn = 1.0 if area > 0 else -1.0
            K._raise(place, [(flat, turn)], tris, 0.0, back - face, M.LETTER, dark, "Enamel", 0.45)
            K._raise(lambda u, v, d=0.0: place(u, v, -d), [], tris, 0.0, 0.0, dark, dark, "Enamel", 0.45)      # their backs
    rbox("Enamel", (6.79, 0.20, z0 - 0.075), (8.80, 0.38, z0 - 0.02), (226, 226, 222), 0.5, 0.008)
    G.poly("Enamel", [(6.79, 0.20, z0 - 0.075), (8.80, 0.20, z0 - 0.075), (8.80, 0.38, z0 - 0.075), (6.79, 0.38, z0 - 0.075)], (226, 226, 222), 0.5, want=-Z)
    for x in (6.95, 7.6, 8.2, 8.7):
        box("Enamel", (x, 0.22, M.ZCT), (x + 0.05, 0.30, z0 - 0.07), (200, 200, 196), 0.5)
    # a teal bullet floodlight on a stem at each side
    green = (72, 130, 122)
    for x in (6.17, 9.40):
        y = 0.12
        tube("Enamel", [(x, y, M.ZCT), (x, y, 4.33)], 0.013, (150, 150, 146), 0.5, 6)
        rbox("Enamel", (x - 0.035, y - 0.03, 4.24), (x + 0.035, y + 0.03, 4.36), (186, 186, 178), 0.5, 0.006, True)
        tube("Enamel", [(x + 0.03, y, 4.25), (x + 0.07, y + 0.02, 4.13), (x + 0.10, y + 0.03, M.ZCT)], 0.008, (40, 40, 42), 0.6, 5)
        tube("Enamel", [(x, y, 4.36), (x, y + 0.005, 4.41)], 0.018, (44, 44, 46), 0.5, 6)
        prof = [(0.0, 0.0), (0.045, 0.012), (0.062, 0.05), (0.078, 0.14), (0.084, 0.21), (0.080, 0.215), (0.070, 0.18), (0.0, 0.17)]
        lean = np.array([0.0, 0.26, 0.966])
        ax = np.array([1.0, 0, 0])
        by = np.cross(lean, ax)
        c0 = np.array([x, y, 4.40])
        n = 14
        for (r0, t0), (r1, t1) in zip(prof[:-1], prof[1:]):
            for k in range(n):
                a0, a1 = 2 * PI * k / n, 2 * PI * (k + 1) / n
                o0, o1 = ax * math.cos(a0) + by * math.sin(a0), ax * math.cos(a1) + by * math.sin(a1)
                q = [c0 + lean * t0 + o0 * r0, c0 + lean * t0 + o1 * r0, c0 + lean * t1 + o1 * r1, c0 + lean * t1 + o0 * r1]
                inner = t1 < t0
                w = (o0 + o1) * (-1 if inner and r0 < 0.081 and r0 - r1 < 0.03 else 1) * (t1 - t0 if not inner else 0.2) + lean * (r0 - r1)
                nn = [(o0 * (t1 - t0) + lean * (r0 - r1)), (o1 * (t1 - t0) + lean * (r0 - r1))] if not inner else [lean, lean]
                nn = [v / max(np.linalg.norm(v), 1e-9) for v in nn]
                if r0 < 1e-6:
                    q, ns = [q[0], q[2], q[3]], [nn[0], nn[1], nn[0]]
                elif r1 < 1e-6:
                    q, ns = q[:3], [nn[0], nn[1], nn[1]]
                else:
                    ns = [nn[0], nn[1], nn[1], nn[0]]
                G.poly("Enamel", q, green if not inner else (214, 214, 206), 0.4, normals=ns, want=w)


def canopy():
    x0, x1, z0, z1 = M.CAN_L, M.CAN_R, M.ZC, M.ZCT
    C = Path.plan([(L_, M.CAN_YL), (x0, M.CAN_YL), (x0, 0.0), (x1, 0.0), (x1, M.CAN_YR), (R_, M.CAN_YR)], closed=False, arris=0.015)
    pr = [(-0.016, z0), (0.0, z0 + 0.016), (0.0, z1 - 0.03), (-0.03, z1)]
    pn = profile_normals(pr)
    for i, a, b in C.spans(0, C.length, flat=0.22):
        m = (a + b) / 2
        na, nb = C.N(a, i, m), C.N(b, i, m)
        for j in range(3):
            (d0, y0), (d1, y1) = pr[j], pr[j + 1]
            e0, e1 = pn[j]
            f0, f1 = ((0.06, 0.05), (0.05, 0.26), (0.40, 0.5))[j]
            k = [0.15 + 0.85 * streak(s * 2.3 + 9) for s in (a, b)]
            c = L(M.CANOPY)
            G.poly("Stucco", [C.P(a, y0, d0, i), C.P(b, y0, d0, i), C.P(b, y1, d1, i), C.P(a, y1, d1, i)],
                   [dirty(c, f0 * k[0], (150, 128, 84)), dirty(c, f0 * k[1], (150, 128, 84)), dirty(c, f1 * k[1], (150, 128, 84)), dirty(c, f1 * k[0], (150, 128, 84))], 0.14,
                   normals=[na * e0[0] + Z * e0[1], nb * e0[0] + Z * e0[1], nb * e1[0] + Z * e1[1], na * e1[0] + Z * e1[1]], want=na + nb + Z * (0.5 if j == 2 else 0))
    # top, with the dirt that gathers on it
    e = 0.03
    top = lambda x, y: dirty((226, 206, 132), 0.25 + 0.25 * vn(x * 0.9 + y * 0.31) + 0.15 * vn(y * 1.7 + 40))  # noqa: E731
    for a, b, c, d in ((x0 + e, e, x1 - e, FY), (x0 + e, FY, L_, M.CAN_YL - e), (R_, FY, x1 - e, M.CAN_YR - e)):
        nx, ny = max(1, round((c - a) / 0.8)), max(1, round((d - b) / 0.8))
        for i in range(nx):
            for j in range(ny):
                q = [(a + (c - a) * (i + p) / nx, b + (d - b) * (j + r) / ny) for p, r in ((0, 0), (1, 0), (1, 1), (0, 1))]
                G.poly("Stucco", [(*p, z1) for p in q], [top(*p) for p in q], 0.2, want=Z)
    e = 0.016
    soft = lambda x, y: dirty(M.SOFFIT, 0.10 * vn(x * 0.8 + 3) + 0.10 * vn(y * 1.3 + 7))  # noqa: E731
    for a, b, c, d, col in ((x0 + e, e, x1 - e, FY, soft), (x0 + e, FY, L_, M.CAN_YL - e, soft), (R_, FY, x1 - e, M.CAN_YR - e, soft), (L_, FY, R_, GY, None)):
        nx, ny = max(1, round((c - a) / 1.0)), max(1, round((d - b) / 1.0))
        for i in range(nx):
            for j in range(ny):
                q = [(a + (c - a) * (i + p) / nx, b + (d - b) * (j + r) / ny) for p, r in ((0, 0), (1, 0), (1, 1), (0, 1))]
                G.poly("Stucco", [(*p, z0) for p in q], [col(*p) for p in q] if col else (240, 232, 212), 0.12, want=-Z)
    # recessed downlights near the edge (2014)
    for k in range(6):
        x = 1.7 + 2.38 * k
        G.poly("Enamel", [(x + 0.055 * math.cos(t), 0.28 + 0.055 * math.sin(t), z0 - 0.005) for t in np.linspace(0, 2 * PI, 13)[:-1]], (250, 240, 214), 0.3, want=-Z)
        G.poly("Neon", [(x + 0.045 * math.cos(t), 0.28 + 0.045 * math.sin(t), z0 - 0.006) for t in np.linspace(0, 2 * PI, 13)[:-1]], (255, 226, 176), 0.5, want=-Z)
        lathe("Enamel", (x, 0.28), [(0.048, z0 - 0.0102), (0.075, z0 - 0.010), (0.076, z0)], (236, 232, 220), 0.4, 14)
        lathe("Enamel", (x, 0.28), [(0.048, z0 - 0.0045), (0.048, z0 - 0.0102)], (236, 232, 220), 0.4, 14)      # its inside


# --- The ground floor -----------------------------------------------------------------------------------------
def ground_floor():
    w, dp = M.PIER
    P = M.PIERS
    for x0, side in ((L_, 0), (R_ - w, 1)):
        x1 = x0 + w
        prism("Stucco", rect(x0, FY + 0.04, x1, FY + dp), FL - 0.02, M.ZC - 0.17, P, 0.14, top=False, arris=0.02)
        F_ = Path.plan([(x0, FY + 0.04), (x1, FY + 0.04)], closed=False)
        flutes(F_, 0.045, w - 0.045, FL + 0.10, M.ZC - 0.17, 10, 0.045, P)
        box("Stucco", (x0 - 0.0, FY - 0.0, FL), (x1, FY + 0.05, FL + 0.10), dirty(P, 0.10), 0.16, "xXyZ")
        rbox("Stucco", (x0 - 0.03, FY - 0.03, M.ZC - 0.17), (x1 + 0.03, FY + dp + 0.03, M.ZC + 0.01), P, 0.14, 0.02, True)
    a, b, h, bar = M.GF_L, M.GF_R, M.HEAD, M.BAR
    c = M.GF_C
    hl, hr, hc = (gx(a[0]), gx(a[1]), M.SILL, h), (gx(b[0]), gx(b[1]), M.SILL, h), (gx(c[0]), gx(c[1]), FL, h)
    wall(BACKWALL, 0, BACKWALL.length, FL - 0.03, M.ZC, [hl, hr, hc], (244, 240, 230), foot=False, drips=())
    white = (226, 228, 226)
    for hole in (hl, hr):
        reveal(BACKWALL, hole, 0.13, (244, 240, 230))
        f, ww = BACKWALL.facet(hole[0], hole[1], -0.10), hole[1] - hole[0]
        dark(f, 0, ww, hole[2], hole[3], -0.022)
        curtain = room(True, "curtain" if hole is hl else "dark")
        for k in range(3):
            u0, u1 = ww * k / 3, ww * (k + 1) / 3
            french(f, u0 + 0.01, u1 - 0.01, hole[2] + 0.02, bar - 0.04, 0.0, curtain if k != 1 or hole is hl else room(False, "dark"), 2, 4, white, 0.085, -1 if k < 2 else 1)
            fixed(f, u0, u1, bar + 0.04, hole[3], 1, 1, room(False, "dark"), white, edge=0.05)
        f.box("Enamel", 0, ww, bar - 0.05, bar + 0.05, -0.02, 0.07, white, 0.35)
        sill(BACKWALL, hole[0], hole[1], hole[2], 0.05, 0.07, 0.10, (240, 238, 230))
    reveal(BACKWALL, hc, 0.13, (244, 240, 230))
    f, ww = BACKWALL.facet(hc[0], hc[1], -0.10), hc[1] - hc[0]
    d0, d1 = M.DOORS[0] - c[0], M.DOORS[1] - c[0]
    lobby = room(True, "dark")
    dark(f, 0, ww, FL, h, -0.022)
    for u0, u1 in ((0, d0), (d1, ww)):
        french(f, u0, u1, FL + 0.02, bar - 0.04, 0.0, room(True, "curtain"), 2, 5, white, 0.06)
        fixed(f, u0, u1, bar + 0.04, h, 1, 1, room(False, "dark"), white)
    fixed(f, d0, d1, bar + 0.04, h, 1, 1, room(False, "dark"), white)
    f.box("Enamel", 0, ww, bar - 0.05, bar + 0.05, -0.02, 0.07, white, 0.35)
    glass_doors(f, d0, d1, FL, bar - 0.04, 2, 0.0, (214, 217, 217), (214, 214, 208), lobby)
    m = (d1 - d0 - 0.11) / 2
    for k in range(2):                                                  # the doors' middle rail
        u = d0 + 0.055 + m * k
        f.box("Enamel", u + 0.065, u + m - 0.065, FL + 1.03, FL + 1.07, 0.012, 0.045, (214, 217, 217), 0.35)
    n0, n1, z0, z1 = M.NUMBER
    sign("1244", BACKWALL.place(gx(n0), z0, 0.004), z1 - z0, n1 - n0, font="Futura.ttc", face=(72, 66, 60), depth=0.018)
    for x in (5.74, 9.76):                                             # square wall lamps
        g = BACKWALL.facet(gx(x) - 0.2, gx(x) + 0.2)
        g.box("Enamel", 0.12, 0.28, 2.86, 3.04, 0, 0.10, (206, 206, 200), 0.4)
        g.quad("Neon", 0.14, 0.26, 2.88, 3.02, 0.102, (255, 232, 196), 0.5)
    # the loggia's ceiling lamps, and wooden signs hung from it
    for x in (3.9, 7.7, 11.5):
        lathe("Enamel", (x, 1.9), [(0.13, M.ZC - 0.05), (0.14, M.ZC)], (226, 224, 216), 0.4, 16)
        G.poly("Neon", [(x + 0.12 * math.cos(t), 1.9 + 0.12 * math.sin(t), M.ZC - 0.051) for t in np.linspace(0, 2 * PI, 17)[:-1]], (255, 234, 200), 0.5, want=-Z)
    for x, y in ((4.1, 1.0), (6.7, 1.1), (10.4, 1.0), (12.35, 0.95)):
        f = Facet((x - 0.42, y), (x + 0.42, y))
        for u in (0.08, 0.76):
            f.tube("Enamel", [(u, 2.62, 0), (u, M.ZC, 0)], 0.005, (90, 84, 74), 0.7, 5)
        f.box("Enamel", 0, 0.84, 2.34, 2.62, -0.014, 0.014, tone((128, 78, 44), 0.08), 0.65, "oilrTB")
        for s_, g in ((1, f), (-1, Facet((x + 0.42, y), (x - 0.42, y)))):
            for j, (u0, u1, z0, z1) in enumerate(((0.16, 0.68, 2.50, 2.545), (0.24, 0.60, 2.415, 2.44))):
                g.quad("Enamel", u0, u1, z0, z1, 0.017, (232, 214, 170), 0.6)


def balustrade(line, base, top, gap=0.255, w=0.12, colour=M.RAILING, end0=True, end1=True):
    """Plain square balusters between a curb and a flat rail. base, top: heights, or f(t)."""
    b = base if callable(base) else (lambda t: base)
    h = top if callable(top) else (lambda t: top)
    for (x0, y0), (x1, y1) in zip(line[:-1], line[1:]):
        ln = math.hypot(x1 - x0, y1 - y0)
        at = lambda t, z: (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z)  # noqa: E731
        c = tone(colour, 0.02, 0.006)
        beam(at(0, h(0) - 0.055), at(1, h(1) - 0.055), 0.20, 0.11, "Stucco", c, 0.14, 0.014)
        beam(at(0, b(0) + 0.02), at(1, b(1) + 0.02), 0.18, 0.05, "Stucco", dirty(colour, 0.10), 0.16, 0.010)
        a0, a1 = (0.17 if end0 else 0.0) / ln, 1 - (0.17 if end1 else 0.0) / ln
        for t, on in ((0.17 / ln, end0), (1 - 0.17 / ln, end1)):
            if on:
                p = at(t, 0)
                d_ = np.array([(x1 - x0) / ln, (y1 - y0) / ln])
                q0, q1 = (p[0] - d_[0] * 0.165, p[1] - d_[1] * 0.165), (p[0] + d_[0] * 0.165, p[1] + d_[1] * 0.165)
                z0, z1 = b(t), h(t) - 0.10
                beam((*q0, (z0 + z1) / 2), (*q1, (z0 + z1) / 2), 0.17, z1 - z0, "Stucco", tone(colour, 0.02), 0.14, 0.010)
        n = max(1, round((a1 - a0) * ln / gap))
        for k in range(n):
            t = a0 + (a1 - a0) * (k + 0.5) / n
            if (k == 0 and end0) or (k == n - 1 and end1):
                pass
            p = at(t, 0)
            cc = dirty(tone(colour, 0.025, 0.006), 0.06 * RNG.random())
            beam((p[0], p[1], b(t) + 0.03), (p[0], p[1], h(t) - 0.10), w, w, "Stucco", cc, 0.14, 0.012, False)


def terrace():
    x0, x1, y = M.TX0, M.TX1, M.TY
    a, b = M.STEPS
    yi = y + 1.20                                                       # the floor's edge at the top step
    out = [(x0, y), (a, y), (a, yi), (b, yi), (b, y), (x1, y), (x1, GY), (x0, GY)]
    slab(out, 0.0, FL - 0.012, (150, 140, 126), M.BLACK, "Stone", 0.22, 0.012)
    inside = lambda x, yy: x0 < x < x1 and y < yy < GY and not (a < x < b and yy < yi)  # noqa: E731
    tiles(x0 + 0.02, y + 0.02, a, GY, FL, 0.42, ((168, 156, 140), (160, 149, 134), (174, 163, 148)), 0.007, None, "Stone", 0.22)
    tiles(b, y + 0.02, x1 - 0.02, GY, FL, 0.42, ((168, 156, 140), (160, 149, 134), (174, 163, 148)), 0.007, None, "Stone", 0.22)
    tiles(a, yi, b, GY, FL, 0.42, ((168, 156, 140), (160, 149, 134), (174, 163, 148)), 0.007, inside, "Stone", 0.22)
    # black tile on the base
    P = Path.plan([(x0, 1.2), (x0, y), (a, y)], closed=False)
    Q = Path.plan([(b, y), (x1, y), (x1, GY)], closed=False)
    for S_ in (P, Q):
        for i, u, v in S_.spans(0, S_.length, flat=0.31):
            for z0, z1 in ((0.03, 0.27), (0.275, FL - 0.03)):
                c = tone((44, 42, 43), 0.16, 0.02)
                G.poly("Stone", [S_.P(u + 0.003, z0, 0.006, i), S_.P(v - 0.003, z0, 0.006, i), S_.P(v - 0.003, z1, 0.006, i), S_.P(u + 0.003, z1, 0.006, i)], c, 0.10, want=S_.N((u + v) / 2, i),
                       uvo=(RNG.random(), RNG.random()))
        band(S_, 0, S_.length, [(-0.14, FL - 0.02), (0.018, FL - 0.02), (0.018, FL), (0.006, FL + 0.012), (-0.14, FL + 0.012)], (52, 50, 51), "Stone")
    for x, s in ((x0, -1), (x1, 1)):                                    # the tiles' outer corners, closed
        box("Stone", (min(x + 0.0045 * s, x - 0.02 * s), y - 0.0045, 0.03), (max(x + 0.0045 * s, x - 0.02 * s), y + 0.02, FL - 0.03), (44, 42, 43), 0.10, "xXy")
    # five risers up between the balustrades, a pale nosing on each
    n = 5
    for k in range(1, n):
        z = FL * k / n
        yk = y + 0.02 + (yi - y) / (n - 1) * (k - 1)
        slab(rect(a - 0.001, yk, b + 0.001, yi + 0.01), 0.0, z, (66, 62, 60), (48, 46, 46), "Stone", 0.2, 0.012)
        box("Enamel", (a + 0.02, yk + 0.004, z), (b - 0.02, yk + 0.045, z + 0.004), (150, 146, 138), 0.6, "xXyYZ")
    box("Enamel", (a + 0.02, yi + 0.004, FL), (b - 0.02, yi + 0.045, FL + 0.005), (150, 146, 138), 0.6, "xXyYZ")
    for x in (a, b):                                                    # the notch's cheeks
        s = 1 if x == a else -1
        box("Stone", (x - 0.004 if s > 0 else x - 0.008, y + 0.01, 0.0), (x + 0.008 if s > 0 else x + 0.004, yi, FL + 0.013), (46, 44, 45), 0.12, "xXyYZ")
    yr = y + 0.12
    balustrade([(x0 + 0.12, GY - 0.10), (x0 + 0.12, yr)], FL, M.RAIL, end0=True, end1=False)
    balustrade([(x0 + 0.04, yr), (a - 0.03, yr)], FL, M.RAIL)
    balustrade([(b + 0.03, yr), (x1 - 0.02, yr)], FL, M.RAIL)
    balustrade([(x1 - 0.12, yr + 0.05), (x1 - 0.12, FY + 0.02)], FL, M.RAIL, end0=False)
    # steel handrails down the steps
    for x in (a + 0.13, b - 0.13):
        g0, g1 = (x, y - 0.02, 0.88), (x, yi + 0.12, FL + 0.90)
        tube("Enamel", [(x, y - 0.02, 0.03), (x, y - 0.02, 0.84), g0, g1, (x, yi + 0.40, FL + 0.90), (x, yi + 0.44, FL + 0.86), (x, yi + 0.44, FL)], 0.021, STEEL, 0.25, 10)
        tube("Enamel", [(x, y - 0.02, 0.46), (x, yi + 0.12, FL + 0.46), (x, yi + 0.44, FL + 0.46)], 0.013, STEEL, 0.25, 8)
        tube("Enamel", [(x, y + 0.62, 0.2), (x, y + 0.62, 1.12)], 0.016, STEEL, 0.25, 8)
    box("Ground", (7.35, 1.55, FL + 0.004), (9.05, 2.70, FL + 0.016), (62, 48, 42), 0.95, "xXyYZ")       # door mat


def ramp():
    """Up the right side to the door: painted red, its own yellow balustrade on a black base."""
    x0, x1 = M.RAMP
    y0, y1, y2 = M.TY, 7.3, 9.7
    zf = lambda y: 0.03 + (FL - 0.03) * min(1, max(0, (y - y0) / (y1 - y0)))  # noqa: E731
    ys = np.linspace(y0, y1, 13).tolist() + [y2]
    for a, b in zip(ys[:-1], ys[1:]):
        xl = x0 if b <= GY + 0.02 else R_
        for k in range(3):
            u, v = xl + (x1 - xl) * k / 3, xl + (x1 - xl) * (k + 1) / 3
            q = [(u, a, zf(a)), (v, a, zf(a)), (v, b, zf(b)), (u, b, zf(b))]
            G.poly("Stone", q, [dirty(M.RED, 0.30 * vn(p[0] * 3 + p[1] * 1.3)) for p in q], 0.3, want=Z)
    base = lambda y: 0.36 + 0.24 * (y - y0) / (y2 - y0)  # noqa: E731
    X0, X1 = x1, x1 + 0.24
    n = 36
    for i in range(n):
        a, b = y0 + (y2 - y0) * i / n, y0 + (y2 - y0) * (i + 1) / n
        c = tone((44, 42, 43), 0.14, 0.02)
        G.poly("Stone", [(X1, a, 0), (X1, b, 0), (X1, b, base(b)), (X1, a, base(a))], c, 0.12, want=(1, 0, 0), uvo=(RNG.random(), RNG.random()))
        G.poly("Stone", [(X0, a, 0), (X0, b, 0), (X0, b, base(b)), (X0, a, base(a))], c, 0.12, want=(-1, 0, 0))
        G.poly("Stone", [(X0, a, base(a)), (X1, a, base(a)), (X1, b, base(b)), (X0, b, base(b))], c, 0.12, want=Z)
    G.poly("Stone", [(X0, y0, 0), (X1, y0, 0), (X1, y0, base(y0)), (X0, y0, base(y0))], (44, 42, 43), 0.12, want=(0, -1, 0))
    G.poly("Stone", [(X0, y2, 0), (X1, y2, 0), (X1, y2, base(y2)), (X0, y2, base(y2))], (44, 42, 43), 0.12, want=(0, 1, 0))
    xm = (X0 + X1) / 2
    balustrade([(xm, y0 + 0.02), (xm, y2 - 0.02)], lambda t: base(y0 + (y2 - y0) * t), lambda t: base(y0 + (y2 - y0) * t) + 0.66)
    box("Stone", (R_, y2 - 0.12, 0), (x1, y2, FL), (44, 42, 43), 0.12, "xXyYZ")
    railing([(R_ + 0.1, y2 - 0.06), (x1, y2 - 0.06)], FL, 0.95, STEEL, "bars")
    for x in (x0 + 0.10, x1 - 0.08):                                    # handrails both sides
        zz = [y0 + 0.05, y1, y2 - 0.5]
        if x < x1 - 0.5:
            zz = [y0 + 0.05, 1.0, GY - 0.1]
        tube("Enamel", [(x, zz[0], 0.03), (x, zz[0], zf(zz[0]) + 0.86), (x, zz[0] + 0.05, zf(zz[0]) + 0.90)] + [(x, q, zf(q) + 0.90) for q in zz[1:]] + [(x, zz[-1], zf(zz[-1]))], 0.019, STEEL, 0.25, 8)
        for q in np.linspace(zz[0] + 1.6, zz[-1] - 0.3, max(2, int((zz[-1] - zz[0]) / 1.9))):
            tube("Enamel", [(x, q, zf(q)), (x, q, zf(q) + 0.9)], 0.014, STEEL, 0.25, 6)


# --- Awnings, umbrellas, cafe -------------------------------------------------------------------------------------
def roller_awning(x0, x1, zb):
    """A folding-arm awning run out: cassette under the canopy, canvas, front bar, valance."""
    yt, zt, yb = 0.92, M.ZC - 0.09, -1.0
    f = Facet((x0, 0.0), (x1, 0.0))                                     # d is out toward the street
    w = x1 - x0
    n, m = max(3, round(w / 0.62)), 7
    at = lambda u, t, below=0.0: f.at(u, zt + (zb + 0.03 - zt) * t - 0.055 * math.sin(PI * t) * (1 + 0.25 * math.sin(u * 2.1)) - below, -yt + (yt - yb) * t)  # noqa: E731
    for i in range(n):
        c0_ = RNG.uniform(0.985, 1.015)
        for j in range(m):
            u0, u1, t0, t1 = w * i / n, w * (i + 1) / n, j / m, (j + 1) / m
            k0, k1 = 1 - 0.05 * vn(u0 * 3 + t0 * 4), 1 - 0.05 * vn(u1 * 3 + t1 * 4)
            for s, dz in ((1, 0.0), (-1, 0.004)):
                c = shade(M.CANVAS if s > 0 else M.CANVAS_UNDER, c0_)
                q = [at(u0, t0, dz), at(u1, t0, dz), at(u1, t1, dz), at(u0, t1, dz)]
                G.poly("Fabric", q, [c * k0, c * k1, c * k1, c * k0], 0.5, want=(0, -0.4 * s, s))
        if i:                                                           # the seams
            u = w * i / n
            for j in range(m):
                t0, t1 = j / m, (j + 1) / m
                G.poly("Fabric", [at(u - 0.012, t0, -0.002), at(u + 0.012, t0, -0.002), at(u + 0.012, t1, -0.002), at(u - 0.012, t1, -0.002)], shade(M.CANVAS, 0.90), 0.5, want=(0, -0.4, 1))
    # roller and its brackets
    f.tube("Enamel", [(0.0, zt + 0.02, -yt - 0.03), (w, zt + 0.02, -yt - 0.03)], 0.055, (214, 206, 186), 0.5, 12)
    for u in (0.05, w / 2, w - 0.05):
        f.box("Enamel", u - 0.03, u + 0.03, zt - 0.03, M.ZC, -yt - 0.10, -yt + 0.02, (120, 116, 108), 0.5)
    # front bar and valance
    white = (236, 236, 232)
    beam(f.at(-0.02, zb, -yb), f.at(w + 0.02, zb, -yb), 0.075, 0.115, "Enamel", white, 0.35, 0.028)
    N = max(8, round(w / 0.16))
    for i in range(N):
        u0, u1 = w * i / N, w * (i + 1) / N
        wave = lambda u: 0.012 * math.sin(u * 7.3) + 0.008 * math.sin(u * 17.1 + 1)  # noqa: E731
        zz = zb - 0.05
        for s, e in ((1, 0.002), (-1, -0.002)):
            q = [f.at(u0, zz, -yb + e), f.at(u1, zz, -yb + e), f.at(u1, zz - 0.13, -yb + e + wave(u1) * 0.6), f.at(u0, zz - 0.13, -yb + e + wave(u0) * 0.6)]
            r = [q[3], q[2], f.at(u1, zz - 0.265, -yb + e + wave(u1)), f.at(u0, zz - 0.265, -yb + e + wave(u0))]
            v0, v1 = (shade(M.VALANCE, 0.95 + 0.05 * math.sin(u * 7.3) + 0.03 * math.sin(u * 17.1)) for u in (u0, u1))
            c = [v0, v1, v1, v0]
            G.poly("Fabric", q, c, 0.5, want=(0, -s, 0))
            G.poly("Fabric", r, c, 0.5, want=(0, -s, 0))
    # folding arms
    for u, s in ((0.45, 1), (w - 0.45, -1)):
        p, k, q = f.at(u, zt - 0.17, -yt + 0.05), f.at(u + s * 0.42, (zt + zb) / 2 - 0.24, -(yt + yb) / 2), f.at(u + s * 0.05, zb - 0.02, -yb - 0.05)
        beam(p, k, 0.03, 0.055, "Enamel", white, 0.4)
        beam(k, q, 0.028, 0.05, "Enamel", white, 0.4)
        pump("Enamel", k, 0.035, white, 0.4, 8)


def cafe_umbrella(x, y, r=1.47, ztop=2.38, zrim=1.93, turn=0.0):
    """Square market umbrella: eight ribs, a vent flap, a hem; grey pole in a round base."""
    c0 = M.UMBRELLA
    rot = lambda a, b: (x + a * math.cos(turn) - b * math.sin(turn), y + a * math.sin(turn) + b * math.cos(turn))  # noqa: E731
    rim = [(-r, -r), (0, -r), (r, -r), (r, 0), (r, r), (0, r), (-r, r), (-r, 0)]
    zv = ztop - 0.075
    m = 6
    def rib(k, t):
        a, b = rim[k % 8]
        mid = k % 2
        z = zrim + (0.055 if mid else 0.0) + (zv - zrim) * t - (0.055 if mid else 0.02) * t - 0.035 * math.sin(PI * t)
        return np.array([*rot(a * (1 - t), b * (1 - t)), z])
    for k in range(8):
        tint = RNG.uniform(0.985, 1.015)
        for j in range(m):
            t0, t1 = j / m * 0.96, (j + 1) / m * 0.96
            q = [rib(k, t0), rib(k + 1, t0), rib(k + 1, t1), rib(k, t1)]
            ctr = [(q[0] + q[1]) / 2 - Z * 0.018 * (1 - t0), (q[3] + q[2]) / 2 - Z * 0.018 * (1 - t1)]
            for s, dz in ((1, 0.0), (-1, 0.004)):
                c = shade(c0 if s > 0 else M.UMBRELLA_UNDER, tint)
                G.poly("Fabric", [q[0] - Z * dz, ctr[0] - Z * dz, ctr[1] - Z * dz, q[3] - Z * dz], c, 0.5, want=Z * s)
                G.poly("Fabric", [ctr[0] - Z * dz, q[1] - Z * dz, q[2] - Z * dz, ctr[1] - Z * dz], c, 0.5, want=Z * s)
        a, b = rib(k, 0), rib(k + 1, 0)
        o = (a + b) / 2 - np.array([x, y, 0])
        o[2] = 0
        o /= np.linalg.norm(o)
        md = (a + b) / 2 - Z * 0.018
        for s in (1, -1):
            for p, q in ((a, md), (md, b)):
                G.poly("Fabric", [p + o * 0.002 * s, q + o * 0.002 * s, q + o * 0.002 * s - Z * 0.055, p + o * 0.002 * s - Z * 0.055], shade(c0, 0.93), 0.5, want=o * s)
        tube("Enamel", [rib(k, 0) - Z * 0.02, rib(k, 0.5) - Z * 0.022, rib(k, 0.96) - Z * 0.02], 0.010, (120, 118, 112), 0.5, 5)
        tube("Enamel", [rib(k, 0.46) - Z * 0.03, (*rot(0, 0), zrim - 0.12)], 0.008, (120, 118, 112), 0.5, 5)
        # the vent flap over the top
        e = 0.30
        f0, f1 = (rib(q, 1 - e / r) + Z * 0.020 for q in (k, k + 1))
        top = np.array([x, y, ztop])
        for s, dz in ((1, 0.0), (-1, 0.004)):
            G.poly("Fabric", [f0 - Z * dz, f1 - Z * dz, top - Z * dz], shade(c0, 1.02), 0.5, want=Z * s)
            G.poly("Fabric", [f0, f1, f1 - Z * 0.022, f0 - Z * 0.018], shade(c0, 0.86), 0.5, want=((f0 + f1) / 2 - top) * s)
    lathe("Enamel", (x, y), [(0.026, zrim - 0.16), (0.05, zrim - 0.158), (0.05, zrim - 0.08), (0.03, zrim - 0.07)], (110, 108, 104), 0.5, 10)
    lathe("Enamel", (x, y), [(0.026, 0.05), (0.026, ztop - 0.02), (0.050, ztop), (0.030, ztop + 0.035), (0.0, ztop + 0.04)], (150, 150, 146), 0.4, 12)
    lathe("Enamel", (x, y), [(0.36, 0.03), (0.36, 0.075), (0.34, 0.09), (0.055, 0.10), (0.045, 0.34), (0.0, 0.34)], (176, 176, 172), 0.55, 24)


BAMBOO = (152, 86, 52)
WEAVE = (196, 168, 130)
BINDING = (222, 196, 152)


def cushion(c, right, up, out, w, h, t):
    """A striped scatter cushion, full in the middle, its corners pinched."""
    n, m = 7, 6

    def P(a, b, s):                                                     # a, b in -1..1
        k = (1 - abs(a) ** 3.2) * (1 - abs(b) ** 3.2)
        return c + right * w * a / 2 * (1 - 0.07 * (1 - abs(b)) ** 2 * abs(a)) + up * h * b / 2 * (1 - 0.07 * (1 - abs(a)) ** 2 * abs(b)) + out * s * t * max(k, 0.0) ** 0.62

    def N(a, b, s):
        e = 0.05
        a, b = min(0.94, max(-0.94, a)), min(0.94, max(-0.94, b))
        v = np.cross(P(a + e, b, s) - P(a - e, b, s), P(a, b + e, s) - P(a, b - e, s))
        v = v / max(np.linalg.norm(v), 1e-9)
        return v if v @ (out * s) > 0 else -v
    bs = [-1, -0.78, -0.4, 0.0, 0.4, 0.78, 1]
    as_ = [-1, -0.80, -0.44, -0.14, 0.14, 0.44, 0.80, 1]
    for i in range(n):
        col = M.CORAL if i % 2 == 0 else (240, 232, 222)
        for j in range(m):
            for s in (1, -1):
                q = [(as_[i], bs[j]), (as_[i + 1], bs[j]), (as_[i + 1], bs[j + 1]), (as_[i], bs[j + 1])]
                G.poly("Fabric", [P(*p, s) for p in q], col, 0.5, normals=[N(*p, s) for p in q], want=out * s)


def bistro(x, y, yaw, z=0.03, pillow=None):
    """The cafe's rattan side chair: bamboo frame, woven hoop back, coral seat; faces along yaw."""
    c, s = math.cos(yaw), math.sin(yaw)
    fwd, rt = np.array([c, s, 0.0]), np.array([s, -c, 0.0])
    o = np.array([x, y, z])
    at = lambda u, d, h: o + rt * u + fwd * d + Z * h  # noqa: E731
    col = tone(BAMBOO, 0.10, 0.03)
    for u in (-0.19, 0.19):
        tube("Enamel", [at(u * 1.08, 0.215, 0), at(u, 0.19, 0.44)], 0.0135, col, 0.4, 6)
    hoop = [at(-0.205, -0.26, 0), at(-0.195, -0.20, 0.44)]
    arch = [(-0.205, 0.62), (-0.195, 0.76), (-0.150, 0.87), (-0.075, 0.925), (0.0, 0.94), (0.075, 0.925), (0.150, 0.87), (0.195, 0.76), (0.205, 0.62)]
    back = lambda u, h: at(u, -0.20 - (h - 0.44) * 0.20 - 0.05 * (1 - (u / 0.21) ** 2) * min(1, (h - 0.44) / 0.2), h)  # noqa: E731
    hoop += [back(u, h) for u, h in arch] + [at(0.195, -0.20, 0.44), at(0.205, -0.26, 0)]
    tube("Enamel", hoop, 0.0145, col, 0.4, 6)
    fan = [back(-0.19, 0.55)] + [back(u * 0.97, h - 0.012) for u, h in arch] + [back(0.19, 0.55)]
    ctr = back(0.0, 0.72)
    k = RNG.uniform(0.94, 1.04)
    for a, b in zip(fan, fan[1:] + fan[:1]):
        for sg in (1, -1):
            G.poly("Enamel", [ctr + fwd * 0.003 * sg, a + fwd * 0.003 * sg, b + fwd * 0.003 * sg], [shade(WEAVE, k), shade(WEAVE, k * 0.80), shade(WEAVE, k * 0.80)], 0.8, normals=[fwd * sg] * 3, want=fwd * sg)
    tube("Enamel", [back(-0.195, 0.55), back(0.0, 0.55), back(0.195, 0.55)], 0.010, col, 0.4, 5)
    # seat
    ring = [(-0.215, 0.20), (0.215, 0.20), (0.205, -0.20), (-0.205, -0.20)]
    lo, hi = [at(u, d, 0.435) for u, d in ring], [at(u * 0.96, d * 0.95, 0.485) for u, d in ring]
    G.poly("Fabric", hi, tone(M.CORAL, 0.04), 0.5, want=Z)
    G.poly("Enamel", lo, col, 0.6, want=-Z)
    for i in range(4):
        j = (i + 1) % 4
        G.poly("Fabric", [lo[i], lo[j], hi[j], hi[i]], shade(M.CORAL, 0.85), 0.5, want=(lo[i] + lo[j]) / 2 - at(0, 0, 0.435))
    ring_("Enamel", lo, 0.013, col, 0.4, 5)
    # stretchers and the bent braces
    ring_("Enamel", [at(-0.2, 0.205, 0.17), at(-0.2, -0.235, 0.17), at(0.2, -0.235, 0.17), at(0.2, 0.205, 0.17)], 0.009, col, 0.4, 5)
    for u in (-0.19, 0.19):
        tube("Enamel", [at(u, 0.20, 0.24), at(u, 0.09, 0.39), at(u, 0.0, 0.42), at(u, -0.10, 0.39), at(u, -0.215, 0.24)], 0.008, col, 0.4, 5)
    tube("Enamel", [at(-0.19, 0.20, 0.24), at(-0.09, 0.19, 0.39), at(0.0, 0.19, 0.42), at(0.09, 0.19, 0.39), at(0.19, 0.20, 0.24)], 0.008, col, 0.4, 5)
    for u, d, h in ((-0.197, 0.20, 0.235), (0.197, 0.20, 0.235), (-0.20, -0.225, 0.245), (0.20, -0.225, 0.245), (-0.197, -0.20, 0.45), (0.197, -0.20, 0.45), (-0.19, 0.19, 0.415), (0.19, 0.19, 0.415)):
        tube("Enamel", [at(u, d, h - 0.016), at(u, d, h + 0.016)], 0.0185, BINDING, 0.6, 5)      # cane bindings
    if pillow is None:
        pillow = RNG.random() < 0.88
    if pillow:
        tilt = RNG.uniform(-0.12, 0.12)
        up = Z * 0.96 - fwd * 0.25
        cushion(at(RNG.uniform(-0.02, 0.02), -0.13, 0.665), rt * math.cos(tilt) + up * math.sin(tilt), up * math.cos(tilt) - rt * math.sin(tilt), fwd, 0.44, 0.40, 0.080)


def laid_table(x, y, z=0.03, w=0.70, d=1.15, turn=0):
    """White-washed wood on black cast feet, laid: orange mats, napkins, glasses, a small plant."""
    if turn:
        w, d = d, w
    n = 5
    for k in range(n):                                                  # planks
        if turn:
            rbox("Enamel", (x - w / 2, y - d / 2 + d * k / n + 0.001, z + 0.70), (x + w / 2, y - d / 2 + d * (k + 1) / n - 0.001, z + 0.74), tone((226, 218, 202), 0.06), 0.6, 0.0025, True)
        else:
            rbox("Enamel", (x - w / 2 + w * k / n + 0.001, y - d / 2, z + 0.70), (x - w / 2 + w * (k + 1) / n - 0.001, y + d / 2, z + 0.74), tone((226, 218, 202), 0.06), 0.6, 0.0025, True)
    ends = ((-0.28, 0), (0.28, 0)) if turn else ((0, -0.28), (0, 0.28))
    for a, b in ends:
        px, py = x + a, y + b
        lathe("Enamel", (px, py), [(0.045, z + 0.02), (0.032, z + 0.10), (0.032, z + 0.64), (0.10, z + 0.70)], DARK, 0.5, 10)
        for t in range(4):
            an = PI / 4 + PI / 2 * t
            tube("Enamel", [(px, py, z + 0.09), (px + 0.14 * math.cos(an), py + 0.14 * math.sin(an), z + 0.055), (px + 0.25 * math.cos(an), py + 0.25 * math.sin(an), z + 0.012)], [0.03, 0.024, 0.018], DARK, 0.5, 6)
    zt = z + 0.742
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = (x + sy * w * 0.25, y + sx * d * 0.25) if turn else (x + sx * w * 0.25, y + sy * d * 0.25)
            a, b = (0.19, 0.14) if turn else (0.14, 0.19)
            G.poly("Enamel", [(cx - a, cy - b, zt), (cx + a, cy - b, zt), (cx + a, cy + b, zt), (cx - a, cy + b, zt)], tone((226, 112, 60), 0.05), 0.8, want=Z)
            if turn:
                rbox("Enamel", (cx - 0.12, cy - 0.022, zt), (cx + 0.12, cy + 0.022, zt + 0.022), (32, 32, 34), 0.8, 0.008)
            else:
                rbox("Enamel", (cx - 0.022, cy - 0.12, zt), (cx + 0.022, cy + 0.12, zt + 0.022), (32, 32, 34), 0.8, 0.008)
            gx_, gy_ = cx + (0.0 if turn else -sx * 0.10), cy + (-sx * 0.10 if turn else 0.13 * sy)
            lathe("Enamel", (gx_, gy_), [(0.026, zt), (0.034, zt + 0.11), (0.031, zt + 0.11), (0.024, zt + 0.02)], (168, 180, 176), 0.05, 10)
    rbox("Enamel", (x - 0.04, y - 0.04, zt), (x + 0.04, y + 0.04, zt + 0.085), (238, 238, 234), 0.4, 0.008)
    c = np.array([x, y, zt + 0.165])

    def one():
        v = K._dir()
        q = RNG.uniform(0.35, 1.0)
        return c + v * q * np.array([0.092, 0.092, 0.086]), v, 0.5 + 0.5 * q
    sprigs(one, 0.085, 40, [(78, 126, 44), (104, 150, 58), (64, 108, 38)], "small", 0.45)
    sprigs(one, 0.040, 7, [(242, 204, 66), (240, 236, 214)], "bloom", 0.3)


def straps(x, y, z, count=46, height=0.95, wide=0.034, greens=((70, 104, 36), (92, 124, 46), (56, 88, 32)), edge=(186, 190, 92)):
    """Dracaena or young agave: long arching strap leaves with pale edges."""
    for k in range(count):
        a = 2.399 * k + RNG.uniform(-0.2, 0.2)
        t_ = (k + 0.5) / count                                          # outer leaves lie lower
        out = np.array([math.cos(a), math.sin(a), 0.0])
        h = height * (0.55 + 0.5 * t_) * RNG.uniform(0.88, 1.1)
        reach = height * (1.02 - 0.72 * t_) * RNG.uniform(0.85, 1.1)
        base = np.array([x, y, z]) + out * 0.03
        side = np.cross(out, Z)
        c, e = tone(RNG.choice(greens), 0.10, 0.03), L(edge)
        pts = [base + out * reach * (0.25 * t + 0.75 * t * t) + Z * h * (1.55 * t - 0.62 * t * t * (1.6 - t_)) for t in (0.0, 0.3, 0.6, 0.85, 1.0)]
        ws = (0.7, 1.0, 0.9, 0.55, 0.02)
        for j in range(4):
            w0, w1 = wide * ws[j], wide * ws[j + 1]
            q = [pts[j] - side * w0, pts[j], pts[j] + side * w0, pts[j + 1] + side * w1, pts[j + 1], pts[j + 1] - side * w1]
            nn = np.cross(side, pts[j + 1] - pts[j])
            nn = nn / max(np.linalg.norm(nn), 1e-9)
            nn = -nn if nn[2] < 0 else nn
            for s in (1, -1):
                dz = nn * 0.0012 * (s - 1) / 2
                G.poly("Leaf", [q[0] + dz, q[1] + dz, q[4] + dz, q[5] + dz], [e, c, c, e], 0.1, want=nn * s)
                G.poly("Leaf", [q[1] + dz, q[2] + dz, q[3] + dz, q[4] + dz], [c, e, e, c], 0.1, want=nn * s)


def black_pot(x, y, z=0.03, top=0.36, foot=0.24, h=0.54):
    """A tall square tapered pot."""
    a, b = foot / 2, top / 2
    c = (36, 36, 38)
    P = lambda r, q, zz: (x + r * q[0], y + r * q[1], zz)  # noqa: E731
    sq = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for i in range(4):
        p, q = sq[i], sq[(i + 1) % 4]
        G.poly("Enamel", [P(a, p, z), P(a, q, z), P(b, q, z + h), P(b, p, z + h)], c, 0.45, want=(p[0] + q[0], p[1] + q[1], -0.1))
        G.poly("Enamel", [P(b, p, z + h), P(b, q, z + h), P(b - 0.022, q, z + h), P(b - 0.022, p, z + h)], c, 0.45, want=Z)
        G.poly("Enamel", [P(b - 0.022, p, z + h), P(b - 0.022, q, z + h), P(b - 0.022, q, z + h - 0.06), P(b - 0.022, p, z + h - 0.06)], c, 0.45, want=(-(p[0] + q[0]), -(p[1] + q[1]), 0))
    G.poly("Ground", [P(b - 0.022, p, z + h - 0.05) for p in sq], (90, 72, 54), 0.95, want=Z)


def dracaena(x, y, z=0.03, h=0.54, tall=0.8, count=38):
    black_pot(x, y, z, 0.36 if h > 0.5 else 0.31, 0.24 if h > 0.5 else 0.21, h)
    straps(x, y, z + h - 0.05, count, tall)


def tube_rims(f, u, z, metal, h=0.32):
    """The two ends of the kit's tube lamp: the rim between the metal and the glowing disc."""
    c, at = f.at(u, z, 0.10), lambda r, k, zz: (c[0] + r * math.cos(PI * k / 8), c[1] + r * math.sin(PI * k / 8), zz)
    for zz, w in ((z - h / 2, -Z), (z + h / 2, Z)):
        for k in range(16):
            G.poly("Enamel", [at(0.036, k, zz), at(0.0552, k, zz), at(0.0552, k + 1, zz), at(0.036, k + 1, zz)], metal, 0.4, want=w)


def fan(x, y, yaw, z=FL, h=1.12):
    """A black drum fan on a post."""
    f0 = np.array([math.cos(yaw), math.sin(yaw), 0.0])                   # the way it blows
    rt = np.array([-f0[1], f0[0], 0.0])
    c = np.array([x, y, z + h])
    k = (30, 30, 32)
    lathe("Enamel", (x, y), [(0.26, z), (0.26, z + 0.03), (0.05, z + 0.06), (0.025, z + 0.10), (0.022, z + h - 0.30), (0.0, z + h - 0.30)], k, 0.5, 18)
    tube("Enamel", [c - rt * 0.36, c - rt * 0.36 - Z * 0.16, c - Z * 0.37, c + rt * 0.36 - Z * 0.16, c + rt * 0.36], 0.014, k, 0.5, 6)
    ring = lambda r, d, n=22: [c + f0 * d + rt * r * math.cos(t) + Z * r * math.sin(t) for t in np.linspace(0, 2 * PI, n + 1)[:-1]]  # noqa: E731
    for r, d in ((0.33, 0.10), (0.33, -0.10), (0.22, 0.125), (0.11, 0.135)):
        tube("Enamel", ring(r, d), 0.007, k, 0.5, 5, True)
    for i in range(16):
        t = 2 * PI * i / 16
        v = rt * math.cos(t) + Z * math.sin(t)
        tube("Enamel", [c + f0 * 0.135 + v * 0.06, c + f0 * 0.12 + v * 0.24, c + f0 * 0.10 + v * 0.33, c - f0 * 0.10 + v * 0.33], 0.0035, k, 0.5, 4)
    for i in range(3):
        t = 2 * PI * i / 3 + 0.4
        v, w = rt * math.cos(t) + Z * math.sin(t), -rt * math.sin(t) + Z * math.cos(t)
        q = [c + v * 0.05 - w * 0.03, c + v * 0.29 - w * 0.08 + f0 * 0.02, c + v * 0.28 + w * 0.09 - f0 * 0.03, c + v * 0.05 + w * 0.05]
        for tri in ((0, 1, 2), (0, 2, 3)):                              # a twisted blade: front and back share one diagonal
            for s in (1, -1):
                G.poly("Enamel", [q[j] + f0 * 0.002 * s for j in tri], (62, 62, 64), 0.4, want=f0 * s)
        mid = sum(q) / 4
        for j in range(4):                                               # and its rim
            a, b = q[j], q[(j + 1) % 4]
            G.poly("Enamel", [a - f0 * 0.002, b - f0 * 0.002, b + f0 * 0.002, a + f0 * 0.002], (62, 62, 64), 0.4, want=(a + b) / 2 - mid)
    pump("Enamel", c, 0.065, k, 0.5, 10)


def old_frond(top, a, el, ln, c0):
    """A coconut frond past its best: it leaves the crown low, bends straight down, its leaflets limp."""
    o, side = np.array([math.cos(a), math.sin(a), 0.0]), np.array([-math.sin(a), math.cos(a), 0.0])
    n, rib, e = 12, [top], el
    for i in range(n):
        rib.append(rib[-1] + (o * math.cos(e) + Z * math.sin(e)) * ln / n)
        e = max(e - math.radians(9.0 * (1 - 0.55 * i / n)), math.radians(-86))
    tube("Enamel", rib, [0.024 * (1 - 0.8 * i / n) for i in range(n + 1)], (150, 130, 78), 0.6, 3)
    m = 30
    for i in range(m):
        u = 0.12 + 0.88 * (i + 0.5) / m
        j = min(n - 1, int(u * n))
        fwd = rib[j + 1] - rib[j]
        p = rib[j] + fwd * (u * n - j)
        fwd = fwd / np.linalg.norm(fwd)
        ll = 0.80 * math.sin(PI * min(1.0, 0.16 + 0.80 * u)) ** 0.6 * RNG.uniform(0.85, 1.12)
        for sg in (1, -1):
            d = side * sg * RNG.uniform(0.45, 0.75) + fwd * 0.55 - Z * 0.25
            d /= np.linalg.norm(d)
            q1 = p + d * ll * 0.5 - Z * 0.08 * ll
            q2 = q1 + (d * 0.35 - Z * 0.36) * ll
            w = np.cross(d, np.cross(d, side) + o * 0.2)
            w = fwd * 0.030 if np.linalg.norm(w) < 1e-6 else w / np.linalg.norm(w) * 0.026
            nn = np.cross(d, w)
            nn = nn / np.linalg.norm(nn)
            nn = nn if nn @ (o + Z * 0.4) > 0 else -nn
            c = tone(c0, 0.16, 0.05)
            for qd in ([p - w * 0.7, p + w * 0.7, q1 + w, q1 - w], [q1 - w, q1 + w, q2]):
                G.poly("Leaf", qd, c, 0.1, want=nn)
                G.poly("Leaf", [v - nn * 0.0012 for v in qd], c * 0.8, 0.1, want=-nn)


def palm(x, y, h, lean, fr, nuts):
    """The kit's coconut palm, with this street's almost black trunk and a bunch of nuts."""
    poly = G.poly

    def darker(kind, pts, c, alpha=0.12, **k):
        return poly(kind, pts, L(c) * np.array([0.40, 0.37, 0.35]) if kind == "Enamel" and alpha == 0.9 else c, alpha, **k)
    G.poly = darker
    try:
        coconut(x, y, h, lean, fr)
    finally:
        del G.poly
    top = np.array([x + lean[0], y + lean[1], h])
    for k in range(M.SKIRT):                                                # the old fronds hanging round the trunk, gold and brown
        old_frond(top - Z * 0.06, 2.39996 * k + 0.7, math.radians(RNG.uniform(-42, -6)), fr * RNG.uniform(0.82, 1.02),
                  RNG.choice(((166, 140, 62), (150, 112, 58), (150, 150, 58), (112, 128, 48), (140, 142, 54))))
    for k in range(11):
        a, r = 2.4 * k, 0.115 * RNG.uniform(0.85, 1.1)
        px, py, z = x + lean[0] + 0.27 * math.cos(a), y + lean[1] + 0.27 * math.sin(a), h - 0.10 - 0.13 * (k % 3) + RNG.uniform(-0.03, 0.03)
        lathe("Enamel", (px, py), [(0.0, z - r * 1.15), (r * 0.72, z - r * 0.8), (r, z), (r * 0.72, z + r * 0.8), (0.0, z + r * 1.1)], tone(nuts, 0.12, 0.05), 0.5, 9)


def bed(x0, y0, x1, y1):
    """Grey crushed stone, flush with the walk."""
    nx, ny = round((x1 - x0) / 0.22), round((y1 - y0) / 0.22)
    at = lambda i, j: (x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny, 0.0305 if i in (0, nx) or j in (0, ny) else 0.037 + 0.006 * vn(i * 1.7 + j * 2.9))  # noqa: E731
    for i in range(nx):
        for j in range(ny):
            q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
            G.poly("Ground", q, [L((126, 118, 110)) * (0.72 + 0.5 * vn(p[0] * 5.1 + p[1] * 7.3) * (0.7 + 0.3 * vn(p[0] * 17 - p[1] * 13))) for p in q], 0.95, want=Z)


def bougainvillea(c, rx, ry, rz, n=300, bloom=0.50):
    """Loose and airy: small green leaves on arching shoots, crimson bracts in bunches among them."""
    c, r = np.array(c, float), np.array([rx, ry, rz])
    shoots = []
    for k in range(15):                                                     # shoots out of the pot, over and down
        v = K._dir()
        v[2] = abs(v[2]) * 0.9 + 0.12
        tip = c + v * r * RNG.uniform(0.95, 1.38)
        foot = c - Z * (rz + 0.08) + np.array([v[0] * 0.10, v[1] * 0.04, 0.0])
        mid = (foot + tip) / 2 + np.array([v[0] * rx * 0.22, 0.0, rz * 0.42])
        q = [foot * (1 - t) ** 2 + mid * 2 * t * (1 - t) + tip * t * t for t in np.linspace(0, 1, 7)]
        tube("Enamel", q, [0.009 - 0.0011 * t for t in range(7)], (96, 78, 56), 0.8, 4, caps=False)
        shoots.append(q)

    def on():
        q = RNG.choice(shoots)
        t = RNG.random() ** 0.7 * 5.99
        p = q[int(t)] + (q[int(t) + 1] - q[int(t)]) * (t % 1)
        return p + np.array([RNG.gauss(0, 0.055), RNG.gauss(0, 0.045), RNG.gauss(0, 0.055)])

    def green():
        if RNG.random() < 0.45:
            v = K._dir()
            q = RNG.uniform(0.35, 0.95)
            return c + v * r * q, v, 0.45 + 0.5 * q
        p = on()
        return p, p - c, RNG.uniform(0.8, 1.05)
    sprigs(green, 0.17, n, [(62, 94, 38), (84, 116, 46), (48, 76, 32), (104, 130, 58)], "small", 0.5)
    bunch = [on() for _ in range(46)]

    def red():
        p = RNG.choice(bunch) + np.array([RNG.gauss(0, 0.06) for _ in range(3)])
        return p, p - c + np.array([0, -0.15, 0.05]), RNG.uniform(0.75, 1.05)
    sprigs(red, 0.125, n * bloom / (1 - bloom), [(178, 34, 70), (200, 52, 88), (150, 24, 58), (214, 84, 112)], "bloom", 0.5)


def vine(x, y0, y1, z0, z1, n):
    """Climbing round the loggia's open end, in dark uneven masses with a few red flowers."""
    for k in range(4):
        yy = y0 + (y1 - y0) * (k + 0.5) / 4
        pts = [(x + 0.03 * math.sin(k + q), yy + 0.12 * math.sin(q * 1.7 + k), z0 + (z1 - z0) * q / 6) for q in range(7)]
        tube("Enamel", pts, 0.012, (98, 78, 56), 0.8, 5)

    def one():
        while True:
            t, w = RNG.random(), RNG.random()
            fat = vn(t * 7 + x) * 0.6 + vn(t * 3.1 + w * 2.3 + x * 2) * 0.6
            if RNG.random() < 0.25 + fat:
                break
        yy = y0 + (y1 - y0) * w
        sd = RNG.choice((-1, 1))
        return (x + sd * min(0.17, abs(RNG.gauss(0, 0.05 + 0.13 * fat))), yy + RNG.gauss(0, 0.09), z0 + (z1 - z0) * t), (sd, RNG.uniform(-0.5, 0.5), 0.3), RNG.uniform(0.6, 1.0)
    sprigs(one, 0.21, n, [(50, 74, 34), (64, 90, 40), (40, 60, 28), (84, 106, 50)], "small", 0.55)
    sprigs(one, 0.12, n // 14, [(196, 40, 62), (214, 62, 84)], "bloom", 0.5)


def menu_case(x, y, yaw=0.0):
    """The tall stainless menu case: a lit food menu behind glass, on outrigger feet."""
    c, s = math.cos(yaw), math.sin(yaw)
    hw = 0.30
    f = Facet((x - hw * c, y - hw * s), (x + hw * c, y + hw * s))
    steel = (168, 160, 144)
    f.box("Enamel", 0, 2 * hw, 0.16, 1.60, -0.20, 0.0, steel, 0.35, "oilrTB")
    frm(f, 0.0, 2 * hw, 0.50, 1.60, 0.0, 0.055, 0.022, (172, 168, 158), 0.3)
    f.quad("Enamel", 0.055, 2 * hw - 0.055, 0.555, 1.555, 0.006, (240, 238, 230), 0.35)
    f.box("Enamel", 0.10, 2 * hw - 0.10, 0.32, 0.44, 0.0, 0.004, (40, 40, 42), 0.4, "olrTB")
    dishes = [(214, 126, 44), (190, 60, 40), (228, 176, 60), (120, 142, 60), (206, 92, 60), (236, 196, 110)]
    for k, (u, z) in enumerate(((0.15, 1.46), (0.40, 1.45), (0.17, 1.27), (0.42, 1.28), (0.16, 1.07), (0.43, 1.08), (0.17, 0.88), (0.42, 0.90), (0.15, 0.71), (0.40, 0.72))):
        r = 0.066 if k % 3 else 0.082
        f.poly("Enamel", [(*q, 0.008) for q in circle(u, z, r, 14)], (250, 250, 246), 0.3)
        f.poly("Enamel", [(*q, 0.0095) for q in circle(u, z, r * 0.74, 12)], dishes[k % 6], 0.4)
        f.poly("Enamel", [(*q, 0.011) for q in circle(u + 0.012, z - 0.008, r * 0.34, 8)], dishes[(k + 2) % 6], 0.4)
        f.quad("Enamel", u - 0.05, u + 0.05, z - r - 0.026, z - r - 0.016, 0.008, (96, 90, 84), 0.5)
    for u in (0.02, 2 * hw - 0.02):
        a, b = f.at(u, 0.05, 0.30), f.at(u, 0.05, -0.44)
        beam(a, b, 0.045, 0.045, "Enamel", steel, 0.35)
        beam(f.at(u, 0.07, -0.10), f.at(u, 0.20, -0.10), 0.045, 0.06, "Enamel", steel, 0.35)


def host_stand(x, y):
    """The host's pale wood station behind the menu: doors to the walk, a till and menus on top."""
    wood = (206, 172, 128)
    rbox("Enamel", (x - 0.24, y - 0.42, 0.10), (x + 0.24, y + 0.42, 0.90), wood, 0.55, 0.008)
    box("Enamel", (x - 0.21, y - 0.39, 0.03), (x + 0.21, y + 0.39, 0.10), (60, 50, 42), 0.6, "xXyY")
    rbox("Enamel", (x - 0.26, y - 0.44, 0.90), (x + 0.26, y + 0.44, 0.93), (184, 146, 102), 0.45, 0.008, True)
    for a, b, nx in (((x + 0.24, y - 0.42), (x + 0.24, y + 0.42), 1), ((x - 0.24, y - 0.42), (x + 0.24, y - 0.42), 0)):
        f = Facet(a, b)
        for k in range(2 if nx else 1):
            u0, u1 = f.L * k / (2 if nx else 1) + 0.02, f.L * (k + 1) / (2 if nx else 1) - 0.02
            f.box("Enamel", u0, u1, 0.13, 0.68, 0.0, 0.012, tone(wood, 0.04), 0.55, "olrTB")
            f.box("Enamel", u0, u1, 0.71, 0.87, 0.0, 0.012, tone(wood, 0.04), 0.55, "olrTB")
            f.tube("Enamel", [((u0 + u1) / 2 - 0.05, 0.79, 0.03), ((u0 + u1) / 2 + 0.05, 0.79, 0.03)], 0.006, (90, 90, 90), 0.3, 5)
    for k in range(5):
        rbox("Enamel", (x - 0.16 + 0.01 * k, y - 0.30, 0.93 + 0.012 * k), (x + 0.08 + 0.01 * k, y + 0.02, 0.942 + 0.012 * k), tone((230, 222, 204), 0.05), 0.6, 0.003)
    rbox("Enamel", (x - 0.10, y + 0.12, 0.93), (x + 0.12, y + 0.34, 1.16), (30, 30, 32), 0.35, 0.02)


def cafe():
    for a in M.AWNINGS:
        roller_awning(*a)
    for k, (x, r) in enumerate(M.UMBRELLAS):
        cafe_umbrella(x, M.UMBRELLA_Y - 0.04 * (k % 2), r, turn=RNG.uniform(-0.02, 0.02))
    # the sidewalk's front row (tri from A and B), and a second one against the terrace
    front = [(1.52, -3.72), (2.95, -3.68), (4.40, -3.74), (5.76, -3.70), (10.02, -3.76), (11.42, -3.80), (12.88, -3.80)]
    back = [(0.55, -2.35), (2.02, -2.35), (3.60, -2.35), (5.20, -2.35), (10.10, -2.35), (11.40, -2.35), (13.10, -2.35)]
    for row in (front, back):
        for x, y in row:
            x += RNG.uniform(-0.04, 0.04)
            laid_table(x, y, d=1.10 if row is front else 0.95)
            for sx in (-1, 1):
                for sy in (-0.27, 0.27):
                    bistro(x + sx * (0.56 + RNG.uniform(-0.02, 0.10)), y + sy, (PI if sx > 0 else 0) + RNG.uniform(-0.16, 0.16))
    for x, y, z in M.POTS:
        h = 0.54 if z > 1.25 else 0.40
        dracaena(x, y, h=h, tall=(z - h) / 1.17)
    menu_case(7.18, -3.92, 0.06)
    host_stand(7.02, -3.02)
    # up on the terrace
    for x, y in ((1.05, -0.25), (3.0, 0.15), (4.75, 0.15), (10.55, 0.15), (12.35, 0.15), (3.95, 1.95), (11.45, 1.95)):
        laid_table(x, y, FL, turn=1)
        for sy in (-1, 1):
            for sx in (-0.27, 0.27):
                if x + sx > 0.45:
                    bistro(x + sx, y + sy * 0.60, (-PI / 2 if sy > 0 else PI / 2) + RNG.uniform(-0.15, 0.15), FL)
    fan(0.62, -1.02, -1.9)
    fan(13.72, -0.95, -1.3)
    fan(9.75, 0.9, -2.0, h=1.35)
    # planting at the corner piers and beside the door
    for (x, y, z, rx, ry, rz), (sx, sy) in zip(M.BOUGAINVILLEA, M.SPIKY):
        rbox("Enamel", (x - 0.42, y - 0.17, FL), (x + 0.42, y + 0.17, FL + 0.46), (40, 40, 42), 0.5, 0.012)
        box("Ground", (x - 0.39, y - 0.14, FL + 0.461), (x + 0.39, y + 0.14, FL + 0.464), (90, 72, 54), 0.95, "Z")
        bougainvillea((x, y, z), rx, ry, rz)
        dracaena(sx, sy, FL, 0.42, 1.02, 40)
    for q in M.PALMS:
        palm(**q)
    for x in (5.86, 9.62):
        pot(x, 2.45, FL, 0.24, 0.62, (42, 40, 40), "none")
        broadleaf(x, 2.35, FL + 0.55, 2.15, 13, (44, 84, 38))
    vine(L_ + 0.02, FY + 0.56, GY + 0.02, FL + 0.1, M.ZC - 0.1, 330)
    vine(R_ - 0.02, FY + 0.56, GY + 0.02, FL + 0.1, M.ZC - 0.1, 380)
    # a second, smaller bed by the ramp's far end
    for x, y in ((16.3, 9.3), (16.35, 10.6)):
        straps(x, y, 0.05, 30, 1.15, 0.045)


# --- The ground ---------------------------------------------------------------------------------------------------
def ground():
    x0, x1 = -1.36, 16.92
    slabs = [(196, 172, 158), (190, 158, 144), (202, 183, 168), (195, 165, 151)]
    n = 12                                                              # rose and buff concrete, in panels 1.5 m wide
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        ka, kb = deco.kerb_y(M, a) + 0.15, deco.kerb_y(M, b) + 0.15
        rows = 5
        for j in range(rows):
            y = lambda x, t: (ka + (kb - ka) * (x - a) / (b - a)) * (1 - t) + M.TY * t  # noqa: E731
            t0, t1 = j / rows, (j + 1) / rows
            G.poly("Stone", [(a, y(a, t0), 0.020), (b, y(b, t0), 0.020), (b, y(b, t1), 0.020), (a, y(a, t1), 0.020)], (120, 96, 86), 0.22, want=Z)
            c, e = tone(RNG.choice(slabs), 0.03, 0.01), 0.005
            for p in range(3):
                for q in range(3):
                    v = []
                    for dx, dy in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        x = a + e + (b - a - 2 * e) * (p + dx) / 3
                        t = t0 + 0.001 + (t1 - t0 - 0.002) * (q + dy) / 3
                        v.append((x, y(x, t), 0.030))
                    G.poly("Stone", v, [dirty(c, 0.20 * vn(x * 1.1 + yy * 0.57) + 0.10 * vn(x * 3.1 - yy * 2.3 + 60), (150, 120, 108)) for x, yy, _z in v], 0.22, want=Z)
    n = 24
    for i in range(n):                                                  # the yellow kerb
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        ka, kb = deco.kerb_y(M, a), deco.kerb_y(M, b)
        c = L((214, 168, 62))
        q = [(a, ka + 0.012), (b, kb + 0.012), (b, kb + 0.151), (a, ka + 0.151)]
        cs = [dirty(c, 0.45 * streak(p[0] * 1.9 + p[1]), (150, 140, 124)) for p in q]
        G.poly("Stone", [(*p, 0.030) for p in q], cs, 0.25, want=Z)
        G.poly("Stone", [(a, ka, 0.018), (b, kb, 0.018), (b, kb + 0.012, 0.030), (a, ka + 0.012, 0.030)], c, 0.25, want=(0, -1, 1))
        G.poly("Stone", [(a, ka, -0.16), (b, kb, -0.16), (b, kb, 0.018), (a, ka, 0.018)], [dirty(c, 0.55, (90, 84, 76)), dirty(c, 0.55, (90, 84, 76)), cs[1], cs[0]], 0.3, want=(0, -1, 0))
    kx = 5.4                                                            # storm drain and manhole
    ky = deco.kerb_y(M, kx)
    box("Stone", (kx - 0.62, ky - 0.004, -0.13), (kx + 0.62, ky + 0.02, -0.02), (16, 16, 16), 0.5, "xXyZ")
    lathe("Enamel", (6.35, ky + 1.05), [(0.42, 0.031), (0.42, 0.036), (0.36, 0.037), (0.0, 0.037)], (92, 88, 84), 0.7, 28)
    lathe("Stone", (6.35, ky + 1.05), [(0.58, 0.0315), (0.42, 0.034)], (176, 158, 146), 0.3, 28)
    for b in M.BEDS:
        bed(*b)
    # signpost and orange marker post at the kerb
    px, py = 4.55, deco.kerb_y(M, 4.55) + 0.55
    tube("Enamel", [(px, py, 0.0), (px, py, 2.62)], 0.030, (142, 146, 148), 0.5, 8)
    f = Facet((px - 0.23, py - 0.034), (px + 0.23, py - 0.034))
    K.rbox("Enamel", (px - 0.23, py - 0.045, 2.02), (px + 0.23, py - 0.035, 2.62), (236, 236, 234), 0.35, 0.004, True)
    for w0, w1, z, h in ((0.06, 0.40, 2.50, 0.055), (0.05, 0.41, 2.40, 0.055), (0.13, 0.33, 2.29, 0.05), (0.12, 0.34, 2.20, 0.05)):
        f.quad("Enamel", w0, w1, z, z + h * 0.55, 0.0125, (176, 38, 44), 0.4)
    f.poly("Enamel", [(0.08, 2.115, 0.0125), (0.13, 2.09, 0.0125), (0.33, 2.09, 0.0125), (0.38, 2.115, 0.0125), (0.33, 2.14, 0.0125), (0.13, 2.14, 0.0125)], (176, 38, 44), 0.4)
    ox, oy = 4.18, deco.kerb_y(M, 4.18) + 0.45
    lathe("Enamel", (ox, oy), [(0.10, 0.03), (0.10, 0.06), (0.045, 0.09), (0.042, 1.02), (0.03, 1.05), (0.0, 1.05)], (240, 110, 40), 0.5, 12)
    # black litter bin
    bx, by = 15.93, -4.36
    rbox("Enamel", (bx - 0.24, by - 0.24, 0.03), (bx + 0.24, by + 0.24, 0.80), (34, 34, 36), 0.45, 0.025)
    rbox("Enamel", (bx - 0.26, by - 0.26, 0.80), (bx + 0.26, by + 0.26, 1.03), (40, 40, 42), 0.45, 0.07)
    box("Enamel", (bx - 0.16, by - 0.265, 0.84), (bx + 0.16, by - 0.259, 0.95), (12, 12, 12), 0.6, "xXyZz")
    # the red passage on the left, the concrete one on the right
    for a, b, c, d, col, kind_a in ((-1.36, M.TY, 0.0, 12.0, M.RED, 0.3), (-1.36, 12.0, L_, M.YB, M.RED, 0.3), (-1.36, M.YB, M.XB, D + 0.9, (170, 164, 154), 0.3), (15.79, M.TY, 16.92, 9.7, (186, 178, 166), 0.25),
                                    (R_, 9.7, 16.92, D + 0.9, (186, 178, 166), 0.25)):
        nx, ny = max(1, round((c - a) / 0.9)), max(1, round((d - b) / 1.6))
        for i in range(nx):
            for j in range(ny):
                q = [(a + (c - a) * (i + p) / nx, b + (d - b) * (j + r) / ny) for p, r in ((0, 0), (1, 0), (1, 1), (0, 1))]
                G.poly("Stone", [(*p, 0.028) for p in q], [dirty(col, 0.35 * vn(p[0] * 2.3 + p[1] * 0.9)) for p in q], kind_a, want=Z)
    G.poly("Stone", [(0.0, GY, 0.028), (L_, GY, 0.028), (L_, 12.0, 0.028), (0.0, 12.0, 0.028)], dirty(M.RED, 0.1), 0.3, want=Z)
    y1 = D + 0.9
    for x, w_ in ((x0, -1), (x1, 1)):
        ys = [deco.kerb_y(M, x), M.TY, 9.7, 20.0, 30.0, y1]
        for a, b in zip(ys[:-1], ys[1:]):
            t = 0.0195 if b <= M.TY else 0.028
            G.poly("Stone", [(x, a, -0.30), (x, b, -0.30), (x, b, t), (x, a, t)], (176, 166, 152), 0.3, want=(w_, 0, 0))
    G.poly("Stone", [(x0, y1, -0.30), (x1, y1, -0.30), (x1, y1, 0.028), (x0, y1, 0.028)], (176, 166, 152), 0.3, want=(0, 1, 0))
    G.poly("Stone", [(M.XB, D, 0.028), (R_, D, 0.028), (R_, y1, 0.028), (M.XB, y1, 0.028)], (170, 164, 154), 0.3, want=Z)
    # the low white wall beside the terrace, and the fire connection's red sign
    rbox("Stucco", (-0.24, M.TY - 0.05, 0.0), (-0.03, 3.4, 0.98), (236, 234, 226), 0.16, 0.012)
    f = Facet((0.05, M.TY - 0.012), (0.40, M.TY - 0.012))
    f.box("Enamel", 0.0, 0.30, 0.66, 0.98, 0.0, 0.012, (206, 34, 36), 0.4, "oilrTB")
    sign("FDC", f.place(0.045, 0.77, 0.0125), 0.10, 0.21, font="Arial Bold.ttf", face=(245, 245, 242), depth=0.002)


# --- Behind ----------------------------------------------------------------------------------------------------------
def back():
    """On Ocean Court (one view, scaled by the map's width): doubles at the ends, small ones between,
    three ledges over a blind strip, the garage."""
    rows = ((2.52, 4.03), (5.47, 6.98), (8.42, 9.93))
    dbl = [(bu(a), bu(b), *z) for z in rows for a, b in ((0.95, 2.72), (9.92, 11.72))]
    sm = [(bu(a), bu(b), z[1] - 1.0, z[1] - 0.02) for z in rows for a, b in ((3.60, 4.42), (7.50, 8.32))]
    door, low, gar = (bu(5.87), bu(6.75), 0.03, 2.17), (bu(7.66), bu(8.56), 0.42, 1.31), (bu(9.75), bu(12.48), 0.0, 2.05)
    wall(UP, 0.0, UP.S(1, 0.0), 0.0, 11.6, dbl + sm + [door, low, gar], M.BACK, step=(0.8, 0.8))
    for h in dbl:
        reveal(UP, h, 0.10, M.BACK)
        pair(UP.facet(h[0], h[1], -0.07), 0, h[1] - h[0], h[2], h[3])
    for h in sm + [low]:
        reveal(UP, h, 0.10, M.BACK)
        leslie_window(UP.facet(h[0], h[1], -0.07), 0, h[1] - h[0], h[2], h[3])
    for z in (3.20, 6.18, 9.15):
        ledge(UP, bu(4.66), bu(6.95), z, z + 0.17, 0.26, M.BACK, round_l=False, round_r=False)
    for u in (4.88, 6.86):                                              # the blind strip's edges
        box_s(UP, bu(u), bu(u) + 0.035, 2.3, 10.8, 0, 0.012, "Stucco", shade(M.BACK, 0.96), 0.14, "olrT")
    reveal(UP, door, 0.08, M.BACK)
    f = UP.facet(door[0], door[1], -0.05)
    f.quad("Enamel", 0, f.L, door[2], door[3], 0.0, (226, 224, 214), 0.5)
    frm(f, 0, f.L, door[2], door[3], 0, 0.05, 0.03, (214, 212, 204))
    f.tube("Enamel", [(f.L - 0.13, 1.03, 0.0), (f.L - 0.13, 1.03, 0.06), (f.L - 0.24, 1.03, 0.06)], 0.012, STEEL, 0.3, 6)
    sign("1244", UP.place(bu(6.88), 1.53, 0.003), 0.17, 0.42, font="Arial Bold Italic.ttf", face=(30, 30, 32), depth=0.006)
    # the garage: shutter half up under a blue-grey hood, bins inside
    a, b, z0, z1 = gar
    g = UP.facet(a, b, 0.0)
    w = g.L
    dk = (120, 118, 112)
    for (u, s) in ((0.0, 1), (w, -1)):
        g.poly("Stucco", [(u, z0, 0), (u, z0, -3.0), (u, z1, -3.0), (u, z1, 0)], dk, 0.2, want=(s, 0, 0))
    g.poly("Stucco", [(0, z0, -3.0), (w, z0, -3.0), (w, z1, -3.0), (0, z1, -3.0)], shade(dk, 0.7), 0.2)
    g.poly("Stucco", [(0, z1, 0), (w, z1, 0), (w, z1, -3.0), (0, z1, -3.0)], shade(dk, 0.7), 0.2, want=(0, -1, 0))
    g.poly("Stone", [(0, 0.03, 0), (w, 0.03, 0), (w, 0.03, -3.0), (0, 0.03, -3.0)], (140, 136, 128), 0.3, want=(0, 1, 0))
    for k in range(5):
        g.box("Enamel", 0.05, w - 0.05, z1 - 0.30 + 0.06 * k, z1 - 0.245 + 0.06 * k, -0.10, -0.075 + 0.008 * (k % 2), (222, 222, 218), 0.5, "oTB")
    g.box("Enamel", 0.05, w - 0.05, z1 - 0.36, z1 - 0.30, -0.11, -0.06, (206, 206, 200), 0.5, "oiTB")
    for u in (0.0, w - 0.09):
        g.box("Enamel", u, u + 0.09, 0.03, z1, -0.04, 0.05, (54, 52, 50), 0.6)
    g.poly("Enamel", [(-0.12, z1 + 0.02, 0.30), (w + 0.16, z1 + 0.02, 0.30), (w + 0.16, z1 + 0.42, 0.22), (-0.12, z1 + 0.42, 0.22)], (92, 108, 126), 0.5, want=(0, 0.1, 1))
    g.poly("Enamel", [(-0.12, z1 + 0.42, 0.22), (w + 0.16, z1 + 0.42, 0.22), (w + 0.16, z1 + 0.50, 0.0), (-0.12, z1 + 0.50, 0.0)], (176, 182, 188), 0.5, want=(0, 1, 0.3))
    g.poly("Enamel", [(-0.12, z1 + 0.02, 0.30), (w + 0.16, z1 + 0.02, 0.30), (w + 0.16, z1 + 0.02, 0.0), (-0.12, z1 + 0.02, 0.0)], (70, 80, 92), 0.5, want=(0, -1, 0))
    for u, s in ((-0.12, -1), (w + 0.16, 1)):
        g.poly("Enamel", [(u, z1 + 0.02, 0.0), (u, z1 + 0.02, 0.30), (u, z1 + 0.42, 0.22), (u, z1 + 0.50, 0.0)], (92, 108, 126), 0.5, want=(s, 0, 0))
    p = lambda u, d: g.at(u, 0, d)  # noqa: E731
    for u, d, wd, dp, h, col in ((0.62, -0.75, 0.62, 0.70, 1.45, (30, 84, 176)), (1.78, -1.15, 1.40, 1.0, 1.25, (40, 52, 74))):
        q = p(u, d)
        rbox("Enamel", (q[0] - wd / 2, q[1] - dp / 2, 0.16), (q[0] + wd / 2, q[1] + dp / 2, 0.16 + h), col, 0.5, 0.03)
        for sx in (-1, 1):
            pump("Enamel", (q[0] + sx * wd * 0.38, q[1] + dp * 0.4, 0.10), 0.07, (30, 30, 30), 0.6, 8)
    # vents, lamp, meters, conduit
    for u, z, w_, h_ in ((7.45, 4.60, 0.24, 0.16), (8.24, 4.58, 0.24, 0.16), (7.55, 7.62, 0.24, 0.16), (8.24, 7.60, 0.24, 0.16), (9.12, 1.40, 0.44, 0.28), (0.34, 1.42, 0.22, 0.26), (0.62, 1.42, 0.16, 0.20)):
        q = UP.facet(bu(u), bu(u + w_))
        q.box("Enamel", 0, w_, z, z + h_, 0, 0.02, (196, 194, 186), 0.6)
        for k in range(5):
            q.quad("Enamel", 0.02, w_ - 0.02, z + 0.02 + (h_ - 0.03) * k / 5, z + 0.02 + (h_ - 0.03) * (k + 0.45) / 5, 0.022, (92, 90, 84), 0.7)
    lamp(UP.facet(bu(6.1), bu(6.5)), 0.2, 2.55, "tube", metal=(70, 70, 72))
    tube_rims(UP.facet(bu(6.1), bu(6.5)), 0.2, 2.55, (70, 70, 72))
    for u in (5.65, 7.15, 9.55):                                        # yellow bollards
        q = UP.P(bu(u), 0, 0.72)
        lathe("Enamel", (q[0], q[1]), [(0.075, -0.05), (0.075, 0.98), (0.06, 1.03), (0.0, 1.05)], tone((222, 172, 74), 0.05), 0.55, 14)
    for u, z in ((3.86, 2.30), (7.72, 2.38)):
        q = UP.facet(bu(u), bu(u + 0.3))
        q.box("Enamel", 0, 0.29, z, z + 0.46, 0, 0.008, (240, 240, 238), 0.4)
        q.poly("Enamel", [(*c, 0.0095) for c in circle(0.145, z + 0.35, 0.07, 16)], (190, 36, 40), 0.4)
        for k in range(3):
            q.quad("Enamel", 0.05, 0.24, z + 0.07 + 0.06 * k, z + 0.10 + 0.06 * k, 0.0095, (190, 36, 40) if k else (60, 60, 62), 0.4)


# --- The roof ------------------------------------------------------------------------------------------------------------
def roof_deck():
    z = M.ZR
    pool = (4.35, 19.3, 9.65, 28.9)
    plunge = (2.1, 5.8, 5.2, 8.6)
    stair = (10.7, 9.0, 13.5, 14.6)
    inner = UP.outline(-0.24)
    xs, ys = sorted({p[0] for p in inner} | {pool[0], pool[2], stair[0], stair[2]}), sorted({p[1] for p in inner} | {pool[1], pool[3], stair[1], stair[3]})
    lo, hi = min(p[0] for p in inner), max(p[0] for p in inner)
    del xs, ys, lo, hi
    flat_poly("Stucco", [(*p, z) for p in inner], lambda x, y, _z: dirty((214, 208, 196), 0.12 * vn(x + y * 0.7)), Z, 0.3,
              holes=[[(stair[0], stair[1], z), (stair[0], stair[3], z), (stair[2], stair[3], z), (stair[2], stair[1], z)]])
    # sandy tiles round the pool, white ones at the front terrace
    keep = lambda x, y: not (pool[0] - 0.3 < x < pool[2] + 0.3 and pool[1] - 0.3 < y < pool[3] + 0.3) and not (stair[0] - 0.2 < x < stair[2] + 0.2 and stair[1] - 0.2 < y < stair[3] + 0.2)  # noqa: E731
    tiles(1.75, 9.0, 13.7, 32.6, z + 0.02, 0.9, ((214, 202, 184), (206, 194, 178)), 0.01, keep, "Stone", 0.25)
    tiles(1.75, 1.6, 13.7, 9.0, z + 0.02, 0.9, ((232, 230, 224), (226, 224, 218)), 0.01, keep, "Stone", 0.2)
    # pool: a raised rim, bright water
    for (a, b, c, d), h in ((pool, 0.22), (plunge, 0.55)):
        t = 0.32 if h < 0.3 else 0.22
        for r in (rect(a, b, c, b + t), rect(a, d - t, c, d), rect(a, b + t, a + t, d - t), rect(c - t, b + t, c, d - t)):
            prism("Stone", r, z, z + h, (232, 226, 212), 0.2)
        G.poly("Enamel", [(a + t, b + t, z + h - 0.06), (c - t, b + t, z + h - 0.06), (c - t, d - t, z + h - 0.06), (a + t, d - t, z + h - 0.06)], [(66, 182, 214), (80, 196, 222), (92, 204, 226), (72, 188, 218)], 0.03, want=Z)
    for k in range(3):                                                  # steps into the pool at its street end
        box("Stone", (pool[0] + 0.4, pool[1] + 0.32 + 0.3 * k, z + 0.10), (pool[2] - 0.4, pool[1] + 0.36 + 0.3 * k, z + 0.165), (150, 214, 226), 0.1, "xXyYZ")
    # stairwell with a rail
    a, b, c, d = stair
    dk = (188, 184, 174)
    for q, w in (([(a, b), (c, b)], (0, 1, 0)), ([(a, d), (c, d)], (0, -1, 0)), ([(a, b), (a, d)], (1, 0, 0)), ([(c, b), (c, d)], (-1, 0, 0))):
        G.poly("Stucco", [(*q[0], z - 2.9), (*q[1], z - 2.9), (*q[1], z), (*q[0], z)], dk, 0.25, want=w)
    G.poly("Stucco", [(a, b, z - 2.9), (c, b, z - 2.9), (c, d, z - 2.9), (a, d, z - 2.9)], (110, 106, 98), 0.4, want=Z)
    for k in range(14):
        box("Stone", (a + 1.5, d - 0.3 * (k + 1), z - 2.9), (c, d - 0.3 * k, z - 0.2 * (k + 1)), (176, 172, 162), 0.3, "xyYZ")
    railing([(a - 0.05, d), (a - 0.05, b - 0.05), (c + 0.05, b - 0.05)], z, 1.0, (70, 72, 74), "bars")
    # the U-shaped yellow canopy round the pool's right side and far end
    sheets = [((10.5, 15.4), (14.2, 15.4), (14.2, 32.9), (10.5, 29.2)), ((3.0, 29.2), (10.5, 29.2), (14.2, 32.9), (3.0, 32.9))]
    zl, zh = z + 2.55, z + 2.95
    col = (240, 176, 92)

    def cloth(p00, p10, p11, p01, z0, z1, n):
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            m_ = lambda p, q, t: (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)  # noqa: E731
            c = tone(col, 0.03, 0.01)
            q = [(*m_(p00, p01, t0), z0), (*m_(p10, p11, t0), z1), (*m_(p10, p11, t1), z1), (*m_(p00, p01, t1), z0)]
            G.poly("Fabric", q, c, 0.5, want=Z)
            G.poly("Fabric", [(p[0], p[1], p[2] - 0.005) for p in q], c, 0.5, want=-Z)
    cloth(*sheets[0], zl, zh, 14)
    cloth((3.0, 29.2), (3.0, 32.9), (14.2, 32.9), (10.5, 29.2), zl, zh, 9)
    white = (236, 234, 228)
    edge = [(10.5, 15.4), (10.5, 29.2), (3.0, 29.2)]
    outer = [(14.2, 15.4), (14.2, 32.9), (3.0, 32.9)]
    for line, zz in ((edge, zl), (outer, zh)):
        for p, q in zip(line[:-1], line[1:]):
            beam((*p, zz - 0.06), (*q, zz - 0.06), 0.09, 0.11, "Enamel", white, 0.4)
            ln = math.dist(p, q)
            for k in range(int(ln / 3.4) + 1):
                t = k / max(1, int(ln / 3.4))
                beam((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, z), (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, zz - 0.1), 0.09, 0.09, "Enamel", white, 0.4)
    for p, q in (((10.5, 15.4), (14.2, 15.4)), ((3.0, 29.2), (3.0, 32.9))):
        beam((*p, zl - 0.06), (*q, zh - 0.06), 0.09, 0.11, "Enamel", white, 0.4)
        for e in (0.0, 0.004):                                          # its hanging ends
            G.poly("Fabric", [(p[0] - e, p[1] - e, zl - 0.02), (q[0] - e, q[1] - e, zh - 0.02), (q[0] - e, q[1] - e, zh - 0.32), (p[0] - e, p[1] - e, zl - 0.32)], col, 0.5, want=(-1 if e else 1, -1 if e else 1, 0))
    # sunbeds behind the front parapet, by the pool, under the canopy
    def lounger(x, y, turn=0):
        c_, s_ = math.cos(turn), math.sin(turn)
        at = lambda u, v, h: (x + u * c_ - v * s_, y + u * s_ + v * c_, z + 0.02 + h)  # noqa: E731
        beam(at(0, -0.95, 0.28), at(0, 0.35, 0.28), 0.62, 0.09, "Enamel", (244, 242, 236), 0.6, 0.03)
        beam(at(0, 0.33, 0.30), at(0, 0.92, 0.62), 0.62, 0.09, "Enamel", (244, 242, 236), 0.6, 0.03)
        for u in (-0.26, 0.26):
            for v in (-0.8, 0.3):
                beam(at(u, v, 0), at(u, v, 0.25), 0.05, 0.05, "Enamel", (120, 86, 58), 0.6)
    for x in (2.6, 4.0, 5.4, 8.6, 10.0, 11.4, 12.8):
        lounger(x, 3.0, PI)
    for y in (17.4, 19.0, 20.6, 22.2, 23.8, 25.4, 27.0):
        lounger(12.9, y, -PI / 2)
    for y in (20.5, 22.1, 23.7, 25.3, 26.9):
        lounger(2.95, y, PI / 2)
    planter(2.0, 9.2, 6.4, 10.2, z + 0.02, 0.55, (226, 222, 212), plant="hedge", plant_h=0.7)
    for x in (2.5, 4.2, 5.8):
        broadleaf(x, 9.7, z + 0.55, 1.7, 9)
    # plant at the back, on kerbs, with a screen
    prism("Stucco", rect(1.4, 33.1, 13.7, 33.25), z, z + 1.5, (228, 226, 218), 0.2)
    for x, y in ((1.6, 34.0), (3.9, 34.0), (6.2, 34.0), (8.5, 34.0), (10.9, 34.0), (2.2, 36.6), (4.8, 36.6), (7.4, 36.6), (10.4, 36.6)):
        rooftop(x, y, z, 1.5, 1.0, RNG.uniform(0.8, 1.15))
    tube("Enamel", [(1.5, 35.6, z + 0.2), (13.2, 35.6, z + 0.2)], 0.07, (190, 190, 186), 0.5, 8)
    tube("Enamel", [(1.5, 35.8, z + 0.2), (13.2, 35.8, z + 0.2)], 0.05, (150, 120, 90), 0.5, 8)
    # an open concrete frame along the back parapet, glass between
    for x in np.linspace(M.XB + 0.12, R_ - 0.12, 9):
        post(x, D - 0.12, M.ZEND, M.ZEND + 1.05, 0.10, 0.14, (206, 208, 208))
    beam((M.XB, D - 0.12, M.ZEND + 1.10), (R_, D - 0.12, M.ZEND + 1.10), 0.16, 0.12, "Stucco", (206, 208, 208), 0.14)
    flag()


def flag():
    """The pole behind the crown with the Stars and Stripes, hanging in light air."""
    x, y, z0, z1 = 7.50, 2.3, M.ZR, 18.2
    lathe("Enamel", (x, y), [(0.12, z0), (0.12, z0 + 0.15), (0.05, z0 + 0.2), (0.045, z0 + 3), (0.028, z1), (0.0, z1)], (222, 222, 218), 0.35, 12)
    pump("Enamel", (x, y, z1 + 0.05), 0.07, (212, 176, 84), 0.25, 12)
    w, h, nu = 2.35, 1.42, 16
    top = z1 - 0.25

    def at(u, v):                                                       # u along the fly 0..1, v down 0..1
        sag = 1.25 * u ** 1.30
        return np.array([x + 0.05 + w * 0.70 * u, y - 0.05 + 0.12 * math.sin(u * 8.0 + v * 1.4) * u ** 0.6 - 0.18 * u, top - h * v - sag * (0.85 + 0.15 * v) + 0.03 * math.sin(u * 11 + 1)])
    for j in range(13):
        for i in range(nu):
            u0, u1, v0, v1 = i / nu, (i + 1) / nu, j / 13, (j + 1) / 13
            blue = u1 <= 0.43 and j < 7
            c = (38, 46, 92) if blue else (188, 34, 48) if j % 2 == 0 else (240, 238, 234)
            q = [at(u0, v1), at(u1, v1), at(u1, v0), at(u0, v0)]
            n = np.cross(q[1] - q[0], q[3] - q[0])
            n /= np.linalg.norm(n)
            for s in (1, -1):
                G.poly("Fabric", [p + n * 0.0015 * s for p in q], c, 0.5, want=n * s)
    for r in range(6):
        for k in range(7):
            u, v = 0.035 + 0.40 * (k + (0.5 if r % 2 else 0.12)) / 7, (r + 0.6) * 7 / 13 / 6.2
            e = 0.012
            p, a, b = at(u, v), at(u + e, v) - at(u, v), at(u, v + e * 1.6) - at(u, v)
            n = np.cross(a, b)
            n /= np.linalg.norm(n)
            for s in (1, -1):
                G.poly("Fabric", [p - a + n * 0.004 * s, p - b + n * 0.004 * s, p + a + n * 0.004 * s, p + b + n * 0.004 * s], (240, 240, 240), 0.5, want=n * s)
    tube("Enamel", [(x + 0.06, y - 0.04, z0 + 1.2), (x + 0.06, y - 0.04, z1 - 0.1)], 0.005, (210, 210, 206), 0.6, 4)


def model():
    body()
    parapets()
    eyebrows()
    bay_windows()
    moulding()
    letters()
    canopy()
    ground_floor()
    terrace()
    ramp()
    cafe()
    ground()
    back()
    roof_deck()


V = standard_views(M.W, M.H, D)
V.update(M.CAMERAS)
V["day"] = dict(eye=(12.6, -17.0, 2.1), at=(7.4, 1.0, 6.7), fov=54)
V["front"] = dict(eye=(7.7, -31.0, 3.2), at=(7.7, 0.0, 7.7), fov=34, size=(1350, 1200))
V["street"] = dict(eye=(0.1, -8.3, 1.65), at=(8.8, 0.4, 4.3), fov=64)
V["close"] = dict(eye=(11.8, -8.2, 1.65), at=(6.3, 0.6, 2.35), fov=52)
V["left"] = dict(eye=(-19, -14, 4.0), at=(6.0, 8, 5.6), fov=48)
V["right"] = dict(eye=(34, -10, 5.0), at=(9.0, 12, 5.6), fov=48)
V["back"] = dict(eye=(1.0, D + 14.0, 15.5), at=(7.6, D - 2.0, 6.6), fov=62)
V["aerial"] = dict(eye=(30, -22, 32), at=(7.5, 16, 7.0), fov=42)
V["above"] = dict(eye=(7.6, 19.0, 60), at=(7.6, 19.01, 0.0), fov=44)
V["upper"] = dict(eye=(9.4, -9.5, 4.5), at=(7.7, 1.0, 7.4), fov=50)
V["terrace"] = dict(eye=(5.6, -6.4, 1.6), at=(2.6, 0.8, 1.6), fov=58)
V["entrance"] = dict(eye=(8.2, -3.1, 1.65), at=(8.0, 2.8, 2.0), fov=64)
V["alley"] = dict(eye=(3.3, D + 6.3, 1.7), at=(7.4, D, 5.2), fov=88)
run(model, V, clear=(380861944,) if "--clear" in sys.argv else ())     # --clear: without the Carlyle, to see the right side
