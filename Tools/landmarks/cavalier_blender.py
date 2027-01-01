"""The Cavalier, 1320 Ocean Drive, in Blender: sizes and sources are in cavalier.py.

  Tools/landmarks/bl.sh cavalier [--reuse] [--draft] [--audit] --render day front street close night night_street night_close match
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cavalier as M  # noqa: E402
from deco_kit import *  # noqa: E402,F403
from deco_kit import G, RNG, deco, np, math, PI, Z  # noqa: E402

W, D, H = M.W, M.D, M.H
XL, XR = M.BAY
P, Q, GW = M.BAY_OUT, M.STRIP_OUT, M.STRIP_W
B0, SUNK, EDGE = M.SET_BACK, M.SUNK, M.CORNER
C0, C1 = M.COPING
SOLE = -0.30                                                                # the back wall's foot: the alley lies lower
begin(M, seed=1936, wall=M.WHITE, trim=M.WHITE, frame=M.FRAME, roof=(206, 204, 198), lit=0.5)

BODY = Path.plan([(0, B0), (W, B0), (W, D), (0, D)])
front = lambda x: BODY.S(0, x)  # noqa: E731
north = lambda y: BODY.S(1, y - B0)  # noqa: E731
rear = lambda x: BODY.S(2, W - x)  # noqa: E731
south = lambda y: BODY.S(3, D - y)  # noqa: E731


def flat(x0, x1, y):
    """An open path along a piece of the front."""
    return Path.plan([(x0, y), (x1, y)], closed=False)


BAY = flat(XL, XR, -P)
SIDES = ((EDGE, XL - GW, 0), (XR + GW, W - EDGE, 1))


def n2(x, y):
    """Smooth noise over a plane, 0..1."""
    i, j = math.floor(x), math.floor(y)
    f, g = x - i, y - j
    f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
    h = lambda a, b: ((math.sin(a * 127.1 + b * 311.7) * 43758.5453) % 1.0)  # noqa: E731
    return (h(i, j) * (1 - f) + h(i + 1, j) * f) * (1 - g) + (h(i, j + 1) * (1 - f) + h(i + 1, j + 1) * f) * g


def mottle(x, y):
    return 0.5 * n2(x, y) + 0.3 * n2(x * 2.3 + 7, y * 2.3 + 3) + 0.2 * n2(x * 5.1 + 1, y * 5.1 + 9)


def clip(lp, axis, at, keep_low):
    """The part of an outline on one side of a line u = at or z = at."""
    out = []
    for a, b in zip(lp, lp[1:] + lp[:1]):
        ia, ib = ((a[axis] <= at) == keep_low or a[axis] == at), ((b[axis] <= at) == keep_low or b[axis] == at)
        if ia:
            out.append(a)
        if ia != ib:
            t = (at - a[axis]) / (b[axis] - a[axis])
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def plate(f, lp, d, back, colour, worn=0.10, cell=0.10, seed=0.0, kind="Stucco", dark=(120, 104, 88)):
    """A raised, painted shape: clean edges, its face cut into cells so that the paint can be uneven."""
    c = L(colour)
    for a, b in zip(lp, lp[1:] + lp[:1]):
        area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(lp, lp[1:] + lp[:1]))
        turn = 1 if area > 0 else -1
        f.poly(kind, [(*a, back), (*b, back), (*b, d), (*a, d)], c * 0.92, 0.14, want=((b[1] - a[1]) * turn, (a[0] - b[0]) * turn, 0))
    us, zs = [p[0] for p in lp], [p[1] for p in lp]
    tint = lambda u, z: dirty(c, worn * (mottle(u * 6 + seed, z * 6) * 1.7 - 0.25), dark)  # noqa: E731
    nu, nz = max(1, round((max(us) - min(us)) / cell)), max(1, round((max(zs) - min(zs)) / cell))
    for i in range(nu):
        a, b = min(us) + (max(us) - min(us)) * i / nu, min(us) + (max(us) - min(us)) * (i + 1) / nu
        col = clip(clip(lp, 0, a, False), 0, b, True)
        for j in range(nz):
            lo, hi = min(zs) + (max(zs) - min(zs)) * j / nz, min(zs) + (max(zs) - min(zs)) * (j + 1) / nz
            q = clip(clip(col, 1, lo, False), 1, hi, True)
            q = [p for k, p in enumerate(q) if math.dist(p, q[k - 1]) > 1e-6]
            if len(q) > 2:
                f.shape(kind, [q], d, tint, 0.13)


# --- Windows -----------------------------------------------------------------------------------------------
def behind():
    style = RNG.choices(("blind", "curtain", "dark"), (56, 24, 20))[0]
    return room(False if style == "dark" else None, style)


def lites(f, u0, u1, z0, z1, d, alpha=None, w=0.06, cols=(1.0, 1.9, 1.0)):
    """The hotel's window: a white frame, an upper light over a sash, each in three panes."""
    c = tone(M.FRAME, 0.015, 0.004)
    alpha = behind() if alpha is None else alpha
    frame_(f, u0, u1, z0, z1, d - 0.016, w, 0.071, c)
    zm, a, b = (z0 + z1) / 2, u0 + w, u1 - w
    f.box("Enamel", a, b, zm - 0.024, zm + 0.024, d - 0.02, d + 0.045, c, 0.42, "oTB")
    for lo, hi, dd in ((zm + 0.024, z1 - w, d + 0.014), (z0 + w, zm - 0.024, d - 0.006)):
        pane(f, a, b, lo, hi, dd, alpha, tip=0.006)
        u = a
        for k in cols[:-1]:
            u += (b - a) * k / sum(cols)
            f.box("Enamel", u - 0.012, u + 0.012, lo, hi, dd, dd + 0.022, c, 0.42, "olr")


def surround(f, c, z0, z1):
    """A side window: three white steps in on each side, a flat soffit, a sill, the window."""
    b = (0.82, 0.743, 0.666, 0.588)
    e = (0.0, -0.045, -0.09, -0.135)
    deep = -0.165
    for s in (-1, 1):
        for i in range(3):
            cc = tone(M.JAMB, 0.012, 0.003)
            f.poly("Stucco", [(c + s * b[i], z0, e[i]), (c + s * b[i], z1, e[i]), (c + s * b[i], z1, e[i + 1]), (c + s * b[i], z0, e[i + 1])], cc * 0.96, 0.12, want=(-s, 0, 0))
            u0, u1 = sorted((c + s * b[i], c + s * b[i + 1]))
            f.quad("Stucco", u0, u1, z0, z1, e[i + 1], cc)
        f.poly("Stucco", [(c + s * b[3], z0, e[3]), (c + s * b[3], z1, e[3]), (c + s * b[3], z1, deep), (c + s * b[3], z0, deep)], M.JAMB, 0.12, want=(-s, 0, 0))
    f.poly("Stucco", [(c - b[0], z1, 0), (c + b[0], z1, 0), (c + b[0], z1, deep), (c - b[0], z1, deep)], L(M.JAMB) * 0.93, 0.12, want=(0, -1, 0))
    n = 8
    for k in range(n):                                                      # the sill, dusty, a lip under it
        u0, u1 = c - b[0] + 2 * b[0] * k / n, c - b[0] + 2 * b[0] * (k + 1) / n
        cs = [dirty(M.JAMB, 0.10 + 0.25 * streak(u * 1.7 + z0)) for u in (u0, u1)]
        f.poly("Stucco", [(u0, z0 - 0.004, 0.012), (u1, z0 - 0.004, 0.012), (u1, z0 + 0.012, deep), (u0, z0 + 0.012, deep)], [cs[0], cs[1], cs[1], cs[0]], 0.16, want=(0, 1, 0))
    f.box("Stucco", c - b[0] - 0.01, c + b[0] + 0.01, z0 - 0.035, z0 - 0.004, 0.0, 0.012, M.JAMB, 0.14, "olrB")
    lites(f, c - 0.592, c + 0.592, z0 + 0.008, z1 - 0.045, deep + 0.005)
    f.box("Stucco", c - 0.592, c + 0.592, z1 - 0.045, z1, deep, deep + 0.055, L(M.JAMB) * 0.95, 0.12, "oB")


# --- The strips of leaves -------------------------------------------------------------------------------------
def leaf_strip(f, c, z0, z1):
    """Teal leaf cups one out of another on a pale ground, between red and gold lines."""
    h = 0.193
    for u0, u1, col, d in ((-h, -h + 0.012, M.GOLD, 0.006), (-h + 0.012, -h + 0.057, M.RED, 0.012), (-h + 0.057, -h + 0.075, M.GOLD, 0.008)):
        for s in (1, -1):
            a, b = sorted((c + s * u0, c + s * u1))
            n = max(1, round((z1 - z0) / 0.25))
            for k in range(n):
                za, zb = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
                cc = dirty(col, 0.10 * mottle(k * 1.3 + c, s + u0 * 9))
                f.box("Stucco", a, b, za, zb, 0, d, cc, 0.14, "olr" + ("T" if k == n - 1 else "") + ("B" if k == 0 else ""))
    f.quad("Stucco", c - h + 0.075, c + h - 0.075, z0, z1, 0.0025, (226, 222, 214), 0.14)
    n = max(1, round((z1 - z0) / 0.153))
    p = (z1 - z0) / n
    for k in range(n):
        z, t = z0 + p * k, tone(M.TEAL, 0.05, 0.02)
        dk, lt = t * 0.62, np.minimum(t * 1.22, 1.0)
        top = min(p * 1.16, z1 - z)
        g = lambda v: min(v * p, top)  # noqa: E731
        # the middle leaf
        f.poly("Stucco", [(c - 0.047, z, 0.006), (c + 0.047, z, 0.006), (c + 0.056, z + g(0.62), 0.017), (c + 0.030, z + g(1.02), 0.021), (c, z + g(1.12), 0.022), (c - 0.030, z + g(1.02), 0.021), (c - 0.056, z + g(0.62), 0.017)],
               [dk, dk, t, lt, lt, lt, t], 0.14)
        tip = [(0.056, 0.62, 0.017), (0.030, 1.02, 0.021), (0.0, 1.12, 0.022), (-0.030, 1.02, 0.021), (-0.056, 0.62, 0.017)]
        for a, b in zip(tip[:-1], tip[1:]):
            f.poly("Stucco", [(c + a[0], z + g(a[1]), a[2]), (c + b[0], z + g(b[1]), b[2]), (c + b[0], z + g(b[1]), 0.002), (c + a[0], z + g(a[1]), 0.002)], t * 0.5, 0.16, want=(a[0] + b[0], 0.06, 0))
        for s in (1, -1):                                                   # a leaf curling out on each side
            o = [(0.047, 0.0, 0.006), (0.062, 0.36, 0.013), (0.082, 0.66, 0.020), (0.108, 0.92, 0.028), (0.114, 1.02, 0.030)]
            i = [(0.030, 0.0, 0.007), (0.040, 0.36, 0.016), (0.052, 0.62, 0.022), (0.076, 0.80, 0.027), (0.114, 1.02, 0.030)]
            for j in range(4):
                q = [o[j], o[j + 1], i[j + 1], i[j]]
                q = [(c + s * a, z + g(b), e) for a, b, e in (q if j < 3 else q[:2] + q[3:])]
                cs = [t * (0.7 + 0.5 * j / 4)] * len(q)
                f.poly("Stucco", q, cs, 0.14)
                f.poly("Stucco", [(a, b, max(e - 0.0025, 0.003)) for a, b, e in q], t * 0.45, 0.16, want=(0, 0, -1))
            for j in range(4):                                              # the inner edge, over the middle leaf
                f.poly("Stucco", [(c + s * i[j][0], z + g(i[j][1]), i[j][2]), (c + s * i[j + 1][0], z + g(i[j + 1][1]), i[j + 1][2]), (c + s * i[j + 1][0], z + g(i[j + 1][1]), 0.002), (c + s * i[j][0], z + g(i[j][1]), 0.002)],
                       t * 0.6, 0.16, want=(-s, 0.6, 0))
            for j in range(4):                                              # its edge, in shade
                f.poly("Stucco", [(c + s * o[j][0], z + g(o[j][1]), o[j][2]), (c + s * o[j + 1][0], z + g(o[j + 1][1]), o[j + 1][2]), (c + s * o[j + 1][0], z + g(o[j + 1][1]), 0.002), (c + s * o[j][0], z + g(o[j][1]), 0.002)],
                       t * 0.55, 0.16, want=(s, -0.3, 0))


# --- The carved panels -----------------------------------------------------------------------------------------
def scored(f, u0, u1, z0, z1, d, colour=None):
    """The red ground, scored with fine level lines."""
    n = round((z1 - z0) / 0.0155)
    c = L(colour or M.RED)
    for k in range(n):
        a, b = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
        t = c * (1 + 0.10 * (mottle(k * 0.37, u0 * 3) - 0.5))
        f.poly("Stucco", [(u0, a, d - 0.004), (u1, a, d - 0.004), (u1, b, d + 0.002), (u0, b, d + 0.002)], [t * 0.80, t * 0.80, t * 1.05, t * 1.05], 0.15, normals=[(0, -0.35, 1)] * 4)
        f.poly("Stucco", [(u0, b, d - 0.004), (u1, b, d - 0.004), (u1, b, d + 0.002), (u0, b, d + 0.002)], t * 0.9, 0.15, want=(0, 1, 0))


def upper_panel(f, w, seed):
    """Two teal volutes rising from fluted wings over a fan (traced from the straightened picture)."""
    zt, k, ku = M.UPPER[1], 1 / 620, w / 2 / 284
    at = lambda s, y, sg: (w / 2 + sg * s * ku, zt - (y - 50) * k)  # noqa: E731
    zz = lambda y: zt - (y - 50) * k  # noqa: E731
    G0 = -0.050
    scored(f, 0, w, zz(880), zt, G0)
    m = w / 2
    f.box("Stucco", m - 17 * ku, m + 17 * ku, zz(740), zt, G0, -0.038, M.GOLD, 0.14)
    for sg in (1, -1):
        q = lambda pts: [at(a, b, sg) for a, b in pts]  # noqa: B023,E731
        plate(f, q([(268, 118), (232, 118), (232, 172), (268, 172)]), -0.046, G0, M.JAMB, 0.1, seed=seed)
        plate(f, q([(266, 725), (266, 165), (198, 100), (160, 100), (160, 725)]), -0.041, G0, M.GOLD, 0.12, seed=seed)
        plate(f, q([(178, 292), (135, 318), (153, 337), (178, 337)]), -0.040, G0, M.GOLD, 0.12, seed=seed)
        body = [(248, 718), (248, 175), (182, 95), (150, 95), (150, 285), (178, 285), (178, 378), (25, 535), (17, 535), (17, 742), (84, 742), (104, 718)]
        plate(f, q(body), -0.030, G0, M.TEAL, 0.34, 0.07, seed + sg, dark=(206, 220, 222))
        # the volute's head: comes forward toward the middle
        rim = [(178, 90), (118, 90), (45, 160), (45, 245), (103, 310), (145, 310), (178, 275)]
        dep = lambda s: -0.029 + 0.017 * min(1.0, max(0.0, (178 - s) / 60))  # noqa: E731
        c, mid = L(M.TEAL), (112, 200)
        for a, b in zip(rim[:-1], rim[1:]):
            tri = [(*at(*a, sg), dep(a[0])), (*at(*b, sg), dep(b[0])), (*at(*mid, sg), dep(mid[0]))]
            f.poly("Stucco", tri, [dirty(c, 0.24 * mottle(p[0] * 7 + seed, p[1] * 7), (206, 220, 222)) for p in tri], 0.14)
            f.poly("Stucco", [(*at(*a, sg), dep(a[0])), (*at(*b, sg), dep(b[0])), (*at(*b, sg), G0), (*at(*a, sg), G0)], c * 0.72, 0.16, want=(sg * ((a[0] + b[0]) / 2 - mid[0]), -((a[1] + b[1]) / 2 - mid[1]), 0))
        f.poly("Stucco", [(*at(178, 275, sg), dep(178)), (*at(178, 90, sg), dep(178)), (*at(*mid, sg), dep(mid[0]))], c, 0.14)
        h = 38
        plate(f, q([(138 - h, 215), (138, 215 - h), (138 + h, 215), (138, 215 + h)]), -0.006, -0.030, (240, 242, 242), 0.06, seed=seed)
        # a cream strip of small raised squares
        plate(f, q([(20, 50), (70, 50), (70, 487), (20, 533)]), -0.043, G0, (226, 222, 230), 0.10, seed=seed)
        for j in range(17):
            y = 62 + 27 * j
            if y < 505:
                a, b = sorted((at(32, 0, sg)[0], at(57, 0, sg)[0]))
                f.box("Stucco", a, b, zz(y + 15), zz(y), -0.043, -0.036, (222, 216, 222), 0.14)
                f.quad("Stucco", (a + b) / 2 - 0.005, (a + b) / 2 + 0.005, zz(y + 11), zz(y + 4), -0.0355, (150, 140, 150), 0.2)
        for s, y0, y1 in ((218, 385, 718), (165, 435, 718), (111, 487, 745), (57, 545, 750)):        # ribs
            u = at(s, 0, sg)[0]
            r = 8.5 * ku
            c = tone(M.CREAM, 0.03, 0.01)
            for a, b, nn in ((-r, -r * 0.5, -0.8), (-r * 0.5, r * 0.5, 0.0), (r * 0.5, r, 0.8)):
                da, db = (-0.028 if abs(v) > r * 0.9 else -0.017 for v in (a, b))
                f.poly("Stucco", [(u + a, zz(y1), da), (u + b, zz(y1), db), (u + b, zz(y0), db), (u + a, zz(y0), da)], [c * 0.9, c * 0.9, c, c], 0.14, normals=[(nn, 0, 1)] * 4)
            f.poly("Stucco", [(u - r, zz(y0), -0.030), (u + r, zz(y0), -0.030), (u + r * 0.5, zz(y0), -0.017), (u - r * 0.5, zz(y0), -0.017)], c, 0.14, want=(0, 1, 0))
        # corner blocks with two sunk slots, a gold line over them
        out = q([(270, 737), (155, 737), (108, 790), (108, 880), (270, 880)])
        slots = [q([(a, 758), (b, 758), (b, 845), (a, 845)]) for a, b in ((250, 216), (201, 168))]
        f.shape("Stucco", [out] + slots, -0.026, dirty((226, 230, 240), 0.04), 0.13, back=G0 + 0.004)
        for sl in slots:
            f.shape("Stucco", [sl], -0.043, tone(M.TEAL_DEEP, 0.05), 0.14)
        plate(f, q([(270, 722), (156, 722), (98, 787), (108, 796), (160, 738), (270, 738)]), -0.024, G0, M.GOLD, 0.12, seed=seed)
    # the fan
    c0 = (m, zz(880))
    pol = lambda r, t, ry=1.0: (c0[0] + r * ku * math.cos(t), c0[1] + r * k * ry * math.sin(t))  # noqa: E731
    ang = np.linspace(0, PI, 11 * 6 + 1)
    scal = lambda t, r, e, n: r + e * abs(math.sin(t * n))  # noqa: E731
    rim = [pol(scal(t, 139, 9, 11), t, 0.97) for t in ang]
    f.shape("Stucco", [rim], -0.022, dirty(M.RED, 0.05, (240, 150, 120)), 0.14, back=G0)
    ring = np.linspace(0, PI, 13)
    for a, b in zip(ring[:-1], ring[1:]):
        t = (a + b) / 2
        c = tone(M.GOLD, 0.04, 0.01)
        for x, y in ((a, t), (t, b)):
            f.poly("Stucco", [(*pol(50, x, 0.97), -0.020 if x != t else -0.010), (*pol(118, x, 0.97), -0.020 if x != t else -0.008), (*pol(118, y, 0.97), -0.020 if y != t else -0.008), (*pol(50, y, 0.97), -0.020 if y != t else -0.010)],
                   [c * (1.05 if v == t else 0.62) for v in (x, x, y, y)], 0.14)
        f.poly("Stucco", [(*pol(118, a, 0.97), -0.020), (*pol(118, t, 0.97), -0.008), (*pol(118, b, 0.97), -0.020)], c * 0.8, 0.14, want=(math.cos(t), math.sin(t), 0))
    f.shape("Stucco", [[pol(scal(t, 48, 5, 9), t, 0.97) for t in np.linspace(0, PI, 37)]], -0.006, M.TEAL, 0.14, back=-0.022)
    f.shape("Stucco", [[pol(39, t, 0.97) for t in np.linspace(0, PI, 15)]], 0.0, M.CREAM, 0.14, back=-0.006)


def lower_panel(f, w, seed):
    """Gold stepped scrolls with teal slots, half rosettes, a lilac channel down the middle."""
    z1 = M.LOWER[1]
    k, ku = (M.LOWER[1] - M.LOWER[0]) / 983, w / 2 / 222
    zz = lambda y: z1 - (y - 45) * k  # noqa: E731
    at = lambda s, y, sg: (w / 2 + sg * s * ku, zz(y))  # noqa: E731
    G0, m = -0.050, w / 2
    scored(f, 0, w, zz(1028), z1, G0)
    f.box("Stucco", 0, w, zz(76), z1, G0, -0.034, tone(M.TEAL_DEEP, 0.03), 0.14, "oB")
    f.box("Stucco", 0, w, zz(1028), zz(1002), G0, -0.034, tone(M.TEAL_DEEP, 0.03), 0.14, "oT")
    flip = lambda pts: [(a, 1076 - b) for a, b in pts]  # noqa: E731
    for sg in (1, -1):
        q = lambda pts: [at(a, b, sg) for a, b in pts]  # noqa: B023,E731
        a, b = sorted((at(207, 0, sg)[0], at(222, 0, sg)[0]))
        f.box("Stucco", a, b, zz(1002), zz(76), G0, -0.034, tone(M.TEAL_DEEP, 0.03), 0.14, "olr")
        for up in (True, False):
            v = (lambda pts: q(pts)) if up else (lambda pts: q(flip(pts)))  # noqa: B023,E731
            plate(f, v([(206, 126), (206, 146), (160, 104), (170, 94)]), -0.038, G0, M.TEAL, 0.2, seed=seed)
            plate(f, v([(206, 158), (190, 172), (124, 104), (136, 90)]), -0.030, G0, M.CREAM, 0.1, seed=seed)
        plate(f, q([(206, 158), (189, 166), (189, 910), (206, 918)]), -0.030, G0, M.CREAM, 0.12, 0.12, seed)
        half = [(100, 78), (32, 148), (97, 213), (140, 175), (155, 200), (82, 272), (82, 365), (147, 432)]
        fig = half + [(147, 644)] + [(82, 711), (82, 804), (155, 876), (140, 901), (97, 863), (32, 928), (100, 998), (190, 911), (190, 165)]
        h = 18
        holes = [[(96 - h, y), (96, y - h), (96 + h, y), (96, y + h)] for y in (157, 919)]
        holes += [[(s1, y0), (s0, y0), (s0, y1), (s1, y1)] for s0, s1, y0, y1 in ((167, 179, 240, 836), (129, 146, 282, 385), (129, 146, 691, 794), (95, 115, 282, 355), (95, 115, 721, 794))]
        tint = lambda u, z: dirty(M.GOLD, 0.16 * mottle(u * 7 + seed, z * 4), (150, 120, 84))  # noqa: E731
        f.shape("Stucco", [q(fig)] + [q(o) for o in holes], -0.016, tint, 0.13)
        f.shape("Stucco", [q(fig)] + [q(o) for o in holes], -0.0161, L(M.GOLD) * 0.8, 0.14, back=G0)
        for o in holes:
            f.shape("Stucco", [q(o)], -0.032, tone(M.TEAL_DEEP, 0.08, 0.02), 0.14)
        # half a rosette against the gold
        ang = np.linspace(-PI / 2, PI / 2, 37)
        ros = lambda r, t: (147 - r * 0.70 * math.cos(t), 538 + r * math.sin(t))  # noqa: E731
        f.shape("Stucco", [q([ros(82 + 6 * abs(math.sin(4.5 * (t + PI / 2))), t) for t in ang])], -0.032, tone(M.TEAL_DEEP, 0.03), 0.14, back=G0)
        rays = np.linspace(-PI / 2, PI / 2, 10)
        for a, b in zip(rays[:-1], rays[1:]):
            t, c = (a + b) / 2, tone((236, 204, 184), 0.03, 0.01)
            for x, y in ((a, t), (t, b)):
                f.poly("Stucco", [(*q([ros(5, x)])[0], -0.026), (*q([ros(74, x)])[0], -0.030 if x != t else -0.020), (*q([ros(74, y)])[0], -0.030 if y != t else -0.020)], [c * 0.8, c * (1.0 if x == t else 0.6), c * (1.0 if y == t else 0.6)], 0.14)
        a, b = sorted((at(35, 0, sg)[0], at(47, 0, sg)[0]))
        f.box("Stucco", a, b, zz(1028), z1, G0, -0.024, dirty(M.CREAM, 0.05), 0.14, "olr")
    f.quad("Stucco", m - 35 * ku, m + 35 * ku, zz(1028), z1, -0.043, dirty(M.LILAC, 0.04), 0.14)
    knots = (80, 232, 385, 538, 690, 843, 996)
    for sg in (1, -1):
        for y in knots:
            f.shape("Stucco", [[at(35, y - 13, sg), at(35, y + 13, sg), at(21, y, sg)]], -0.034, L(M.TEAL_DEEP) * 0.6, 0.14, back=-0.043)
        for a, b in zip(knots[:-1], knots[1:]):
            y0, y1 = a + 15, b - 15
            arc = [(35 - 9 * math.sin(PI * t), y0 + (y1 - y0) * t) for t in np.linspace(0, 1, 9)]
            f.shape("Stucco", [[at(*p, sg) for p in arc]], -0.037, tone(M.TEAL, 0.03), 0.14, back=-0.043)


# --- The name -----------------------------------------------------------------------------------------------------
def name_panel():
    x0, x1, z0, z1 = M.NAME
    deep = 0.036
    reveal(BAY, (x0 - XL, x1 - XL, z0, z1), deep, M.WHITE)
    f = Facet((x0, -P + deep), (x1, -P + deep))
    n = 14
    for k in range(n):
        a, b = (x1 - x0) * k / n, (x1 - x0) * (k + 1) / n
        cs = [dirty(M.NAME_GROUND, 0.06 + 0.12 * streak(u * 2.1 + 3) * v, (150, 150, 146)) for u, v in ((a, 1), (b, 1), (b, 0.2), (a, 0.2))]
        f.quad("Stucco", a, b, z0, z1, 0.0, cs, 0.14)
    X = lambda p: (4.2 + p[0] / 480 - x0, 12.1 - p[1] / 480)  # noqa: E731  (from the straightened picture's pixels)
    T, c, side = 0.030, dirty(M.LETTER, 0.02), L(M.LETTER) * 0.62

    def solid(pts, d=T):
        lp = [X(p) for p in pts]
        f.shape("Stucco", [lp], d, c, 0.13)
        area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(lp, lp[1:] + lp[:1]))
        for a, b in zip(lp, lp[1:] + lp[:1]):
            t = 1 if area > 0 else -1
            f.poly("Stucco", [(*a, 0), (*b, 0), (*b, d), (*a, d)], side, 0.14, want=((b[1] - a[1]) * t, (a[0] - b[0]) * t, 0))

    def stroke(pts, w, d=T):
        p = [np.array(q, float) for q in pts]
        left, right = [], []
        for i, q in enumerate(p):
            t = p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]
            t = t / np.linalg.norm(t)
            nn = np.array([-t[1], t[0]]) * w / 2
            left.append(tuple(q + nn))
            right.append(tuple(q - nn))
        solid(left + right[::-1], d)

    def ridge(a, b, w=5):
        """The pale inline down a thick stem."""
        lp = [X((a[0] - w, a[1])), X((a[0] + w, a[1])), X((b[0] + w, b[1])), X((b[0] - w, b[1]))]
        f.shape("Stucco", [lp], T + 0.007, (238, 216, 176), 0.13, back=T)
    ell = lambda t, r: (270 + 118 * r * math.cos(t), 178 - 112 * r * math.sin(t))  # noqa: E731
    stroke([ell(t, 0.94) for t in np.linspace(math.radians(58), math.radians(318), 26)], 13)
    arc = [ell(t, 1.0) for t in np.linspace(math.radians(119), math.radians(241), 15)]
    solid(arc, T + 0.002)
    stroke([(327, 66), (311, 100), (302, 130)], 13, T + 0.002)
    stroke([(352, 262), (366, 232)], 12, T + 0.002)
    ridge((200, 92), (200, 264))
    for dx, bar in ((0, 510), (372, 880)):
        solid([(440 + dx, 68), (512 + dx, 68), (590 + dx, 287), (528 + dx, 287)])
        stroke([(474 + dx, 118), (404 + dx, 287)], 19, T - 0.001)
        stroke([(372 + dx, 215), (bar, 215)], 13, T - 0.002)
        stroke([(383 + dx, 282), (428 + dx, 282)], 11, T - 0.002)
        ridge((484 + dx, 84), (552 + dx, 276))
    solid([(575, 68), (632, 68), (704, 262), (686, 290)])
    stroke([(766, 66), (689, 276)], 17, T - 0.001)
    ridge((606, 82), (672, 250))
    solid([(997, 68), (1060, 68), (1060, 287), (997, 287)])
    stroke([(1050, 281), (1160, 281)], 13, T - 0.001)
    stroke([(1160, 287), (1166, 250)], 11, T - 0.002)
    ridge((1037, 82), (1037, 274))
    solid([(1182, 68), (1250, 68), (1250, 287), (1182, 287)])
    ridge((1222, 82), (1222, 274))
    solid([(1307, 68), (1368, 68), (1368, 287), (1307, 287)])
    for y, x in ((75, 1449), (126, 1449), (281, 1484)):
        stroke([(1360, y), (x, y)], 13, T - 0.001)
    stroke([(1478, 287), (1488, 252)], 11, T - 0.002)
    ridge((1348, 82), (1348, 274))
    solid([(1535, 68), (1598, 68), (1598, 287), (1535, 287)])
    bowl = [(1590, 75), (1650, 75), (1695, 90), (1718, 118), (1724, 146), (1712, 178), (1682, 204), (1640, 217), (1590, 219)]
    stroke(bowl, 13, T - 0.001)
    stroke([(1606, 216), (1626, 250), (1652, 276), (1690, 285), (1734, 276), (1770, 250)], 16, T - 0.002)
    ridge((1575, 82), (1575, 274))


# --- Walls ------------------------------------------------------------------------------------------------------------
def fluting(f, u0, u1, z0, z1, n=8, deep=0.017):
    """Hollow flutes with thin fillets between, closed at head and foot."""
    p = (u1 - u0) / n
    e, k = p * 0.12, 6
    for j in range(n):
        a = u0 + p * j
        for x0, x1 in ((a, a + e), (a + p - e, a + p)):
            f.quad("Stucco", x0, x1, z0, z1, 0, L(M.FLUTE) * 1.03, 0.12)
        w, m, r = p - 2 * e, a + p / 2, (p - 2 * e) / 2
        pts = [(m - r * math.cos(PI * i / k), -deep * math.sin(PI * i / k), math.cos(PI * i / k)) for i in range(k + 1)]
        for (ua, da, na), (ub, db, nb) in zip(pts[:-1], pts[1:]):
            c = L(M.FLUTE)
            sh = lambda d: c * (1 + 0.14 * d / deep)  # noqa: E731
            f.poly("Stucco", [(ua, z0, da), (ub, z0, db), (ub, z1, db), (ua, z1, da)], [sh(da) * 0.95, sh(db) * 0.95, sh(db), sh(da)], 0.13,
                   normals=[(na, 0, 1.1 - abs(na) * 0.6), (nb, 0, 1.1 - abs(nb) * 0.6), (nb, 0, 1.1 - abs(nb) * 0.6), (na, 0, 1.1 - abs(na) * 0.6)])
        for z, s in ((z1, -1), (z0, 1)):
            f.poly("Stucco", [(u, z, d) for u, d, _ in pts], L(M.FLUTE) * 0.8, 0.14, want=(0, s, 0))
        del w


def coral(path, s0, s1, z0, z1, d, cell=0.026):
    """The dado: coral stone, its black pockets gathered in patches."""
    nu, nz = max(1, round((s1 - s0) / cell)), max(1, round((z1 - z0) / cell))
    x0 = path.P(s0, 0)[0]

    def col(s, z):
        x = x0 + s
        patch = mottle(x * 1.9 + 3, z * 1.6 + 5)
        k = max(0.0, min(1.0, (0.55 * n2(x * 14 + 20, z * 13 + 4) + 0.45 * n2(x * 31 + 2, z * 29 + 9) - 0.86 + 0.55 * patch) * 8))
        return dirty(M.CORAL, 0.92 * k + 0.05 * n2(x * 6, z * 6) + 0.08 * (1 - min(z / 0.5, 1)), (34, 32, 30))
    for i in range(nu):
        a, b = s0 + (s1 - s0) * i / nu, s0 + (s1 - s0) * (i + 1) / nu
        for j in range(nz):
            lo, hi = z0 + (z1 - z0) * j / nz, z0 + (z1 - z0) * (j + 1) / nz
            G.poly("Stone", [path.P(a, lo, d), path.P(b, lo, d), path.P(b, hi, d), path.P(a, hi, d)], [col(a, lo), col(b, lo), col(b, hi), col(a, hi)], 0.2, want=(0, -1, 0))
    flat_s(path, s0, s1, 0, d, z1, "Stone", M.CORAL, 0.2)
    for s, left in ((s0, True), (s1, False)):
        end_s(path, s, z0, z1, 0, d, "Stone", L(M.CORAL) * 0.9, 0.2, left)


def worn(path, s0, s1, z0, z1, x0, much):
    """The top of a side bay, its lavender paint gone in patches to the white under it."""
    nu, nz = round((s1 - s0) / 0.065), round((z1 - z0) / 0.065)

    def col(s, z):
        k = 0.6 * n2(s * 1.3 + x0, z * 1.5) + 0.4 * n2(s * 6.0 + x0, z * 6.5)
        k = max(0.0, min(1.0, (k + 0.30 * (z - z0) / (z1 - z0) - 1.12 + much) * 6)) * min(1.0, max(0.0, (z - z0 - 0.05) / 0.45))
        return weather(L(M.LAVENDER) * (1 - k) + L((246, 246, 244)) * k, s + x0, z, False, (z1,), 1.0)
    for i in range(nu):
        a, b = s0 + (s1 - s0) * i / nu, s0 + (s1 - s0) * (i + 1) / nu
        for j in range(nz):
            lo, hi = z0 + (z1 - z0) * j / nz, z0 + (z1 - z0) * (j + 1) / nz
            G.poly("Stucco", [path.P(a, lo), path.P(b, lo), path.P(b, hi), path.P(a, hi)], [col(a, lo), col(b, lo), col(b, hi), col(a, hi)], 0.12, want=(0, -1, 0))


def blocks(path, s0, s1, first):
    """The coping: small rounded gold blocks on a cream bed."""
    top = C1
    band(path, s0, s1, [(0.0, C0), (0.020, C0 + 0.004), (0.020, top - 0.028), (0.006, top - 0.010), (-0.26, top - 0.010), (-0.26, top - 0.12)], M.JOINT, wear=0.16)
    n = int(round((s1 - s0 - first) / M.BLOCK))
    p = (s1 - s0 - first) / n
    for k in range(n):
        a, b = s0 + first + p * k + 0.018, s0 + first + p * (k + 1) - 0.018
        c = dirty(tone(M.BLOCKS, 0.05, 0.02), 0.08 * RNG.random(), (120, 96, 70))
        band(path, a, b, [(0.0, C0 - 0.004), (0.034, C0), (0.046, C0 + 0.03), (0.046, top - 0.045), (0.032, top - 0.012), (0.004, top + 0.004), (-0.262, top + 0.004), (-0.262, top - 0.06)], c, wear=0.05)


def side_bay(x0, x1, k):
    path = flat(x0, x1, 0)
    u = lambda x: x - x0  # noqa: E731
    p0, p1 = M.PALE[k]
    s0, s1 = M.SHOP[k]
    zs0, zs1 = M.SHOP[2:]
    foot, head = M.LEDGE[1], M.FLOOR3[1]
    shop = (u(s0), u(s1), zs0, zs1)
    pale = (u(p0), u(p1), foot, head)
    wall(path, 0, u(x1), 0, head, [pale, shop], M.LAVENDER, foot=False, drips=(C0, 5.7, 8.8), step=(0.30, 0.45))
    worn(path, 0, u(x1), head, C0, x0, 0.50 if k == 0 else 0.30)
    for s, left in ((0, True), (u(x1), False)):
        end_s(path, s, 0, C0, -B0, 0, "Stucco", M.LAVENDER, 0.12, left)
    reveal(path, pale, SUNK, M.LAVENDER)
    f = Facet((p0, SUNK), (p1, SUNK))
    c, cs = M.SIDE_WIN[k] - p0, (1.735, 10.70)[k] - p0
    inner = flat(p0, p1, SUNK)
    holes = [(c - 0.82, c + 0.82, *M.FLOOR2), (c - 0.82, c + 0.82, *M.FLOOR3)]
    wall(inner, 0, p1 - p0, foot, head, holes, M.PALE_WALL, foot=False, drips=(M.FLOOR3[0], M.FLOOR2[0]), step=(0.20, 0.35), dirt=1.2)
    surround(f, c, *M.FLOOR2)
    surround(f, c, *M.FLOOR3)
    leaf_strip(f, cs, foot + 0.065, M.FLOOR2[0] - 0.036)
    leaf_strip(f, cs, M.FLOOR2[1], M.FLOOR3[0] - 0.036)
    leaf_strip(Facet((p0, -0.001), (p1, -0.001)), cs, M.FLOOR3[1], C0 + 0.055)
    # the shop window under the awning
    reveal(path, shop, 0.20, M.WHITE)
    g = Facet((s0, 0.20), (s1, 0.20))
    fr = L(M.FRAME) * 0.95
    frame_(g, 0, g.L, zs0, zs1, 0, 0.065, 0.075, fr)
    g.box("Enamel", 0.065, g.L - 0.065, 2.61, 2.68, 0, 0.065, fr, 0.42, "oTB")
    inside(g, 0.065, g.L - 0.065, zs0 + 0.065, 2.61, 0.02, 2.61, [(0.35 + 0.42 * i, 2.18 - 0.10 * (i % 2), 0.028) for i in range(4)])
    inside(g, 0.065, g.L - 0.065, 2.68, zs1 - 0.065, 0.02, 2.68)
    sill(path, shop[0], shop[1], zs0, 0.045, 0.07, 0.10, (206, 202, 192), 0.03)
    # the dado, either side of the window and under it
    end0, end1 = (0, u(x1))
    for a, b, top in ((end0, shop[0] - 0.02, M.DADO), (shop[1] + 0.02, end1, M.DADO), (shop[0] - 0.02, shop[1] + 0.02, zs0 - 0.072)):
        coral(path, a, b, 0.0, top, 0.030)


def centre_bay():
    u = lambda x: x - XL  # noqa: E731
    f = Facet((XL, -P), (XR, -P))
    foot, head = M.LEDGE[1], M.MID3[1]
    cols = [(u(a), u(b), foot, head) for a, b in M.COLUMNS]
    piers = [(cols[0][1], cols[1][0], foot, head), (cols[1][1], cols[2][0], foot, head)]
    name = (u(M.NAME[0]), u(M.NAME[1]), M.NAME[2], M.NAME[3])
    door = (u(M.DOORS[0]), u(M.DOORS[1]), M.DOORS[2], M.DOORS[3])
    wall(BAY, 0, u(XR), 0, H, cols + piers + [name, door], M.WHITE, foot=False, drips=(H, 11.45, 8.0, 3.5), step=(0.24, 0.40), dirt=1.0)
    for a, b, lo, hi in piers:
        fluting(f, a, b, lo, hi)
    name_panel()
    for k, (a, b, lo, hi) in enumerate(cols):
        w = b - a
        g = Facet((XL + a, -P), (XL + b, -P))
        reveal(BAY, (a, b, lo, hi), 0.17, M.JAMB)
        for z0, z1 in (M.MID2, M.MID3):
            lites(g, 0.004, w - 0.004, z0 + 0.012, z1 - 0.045, -0.165)
            g.box("Stucco", 0, w, z1 - 0.045, M.UPPER[0] + 0.002 if z1 < 8 else z1, -0.17, -0.11, L(M.JAMB) * 0.94, 0.12, "oB")
        lower_panel(g, w, k * 3.1)
        upper_panel(g, w, k * 5.7 + 1)
        z0, z1 = M.UPPER
        g.poly("Stucco", [(0, z0, -0.17), (w, z0, -0.17), (w, z0, -0.020), (0, z0, -0.020)], (150, 146, 140), 0.16, want=(0, -1, 0))      # its foot over the window
        g.box("Stucco", 0, w, z0, z0 + 0.012, -0.066, -0.020, dirty(M.GOLD, 0.2), 0.14, "oT")
        for lo_, hi_ in ((M.LOWER[1], M.MID2[0] + 0.012), (M.UPPER[1], M.MID3[0] + 0.012)):              # the white sills
            g.box("Stucco", 0, w, lo_, hi_, -0.17, -0.004, dirty(M.JAMB, 0.05), 0.14, "oB")
            for i in range(4):
                a0, a1 = w * i / 4, w * (i + 1) / 4
                g.poly("Stucco", [(a0, hi_, -0.17), (a1, hi_, -0.17), (a1, hi_, -0.004), (a0, hi_, -0.004)], [dirty(M.JAMB, 0.12 + 0.3 * streak(v + z0)) for v in (a0, a1, a1, a0)], 0.16, want=(0, 1, 0))
        g.box("Stucco", 0, w, lo, M.LOWER[0], -0.07, -0.010, M.WHITE, 0.14, "oT")
    # gold strips beside the bay; the bay's own returns over the side bays
    for x0, x1, s in ((XL - GW, XL, -1), (XR, XR + GW, 1)):
        n = 26
        for k in range(n):
            za, zb = M.STRIP_TOP * k / n, M.STRIP_TOP * (k + 1) / n
            ca, cb = (dirty(M.STRIP, 0.05 + 0.13 * mottle(z * 1.1 + x0, x0) + 0.16 * streak(x0 * 3 + 1) * max(0, 1 - (M.STRIP_TOP - z) / 2.5), (120, 96, 66)) for z in (za, zb))
            G.poly("Stucco", [(x0, -Q, za), (x1, -Q, za), (x1, -Q, zb), (x0, -Q, zb)], [ca, ca, cb, cb], 0.13, want=(0, -1, 0))
            e = x0 if s < 0 else x1
            G.poly("Stucco", [(e, -Q, za), (e, 0.0 if zb < C1 else 0.26, za), (e, 0.0 if zb < C1 else 0.26, zb), (e, -Q, zb)], [ca, ca, cb, cb], 0.13, want=(s, 0, 0))
        box("Stucco", (x0, -Q, M.ROOF), (x1, 0.26, M.STRIP_TOP), M.STRIP, 0.14, "YZ")
        e = XL if s < 0 else XR
        G.poly("Stucco", [(e, -P, 0.29), (e, -Q, 0.29), (e, -Q, H), (e, -P, H)], M.WHITE, 0.13, want=(s, 0, 0))
        G.poly("Stucco", [(e, -Q, M.STRIP_TOP), (e, 0.26, M.STRIP_TOP), (e, 0.26, H), (e, -Q, H)], M.WHITE, 0.13, want=(s, 0, 0))
    for k in range(8):                                                      # top and inside of its parapet
        a, b = XL + (XR - XL) * k / 8, XL + (XR - XL) * (k + 1) / 8
        G.poly("Stucco", [(a, -P, H), (b, -P, H), (b, 0.26, H), (a, 0.26, H)], [dirty(M.WHITE, 0.10 + 0.2 * streak(v)) for v in (a, b, b, a)], 0.18, want=Z)
    G.poly("Stucco", [(XL, 0.26, M.ROOF), (XR, 0.26, M.ROOF), (XR, 0.26, H), (XL, 0.26, H)], dirty(M.WHITE, 0.2), 0.2, want=(0, 1, 0))
    for a, b in ((0.0, door[0]), (door[1], u(XR))):
        coral(BAY, a, b, 0.0, M.DADO, 0.030)
    coral(BAY, door[0], door[1], 0.0, 0.30, 0.030, 0.10)


def body_walls():
    """The corner strips, the side walls with their windows, the back; the parapets behind them."""
    holes, made = [], []

    def add(s0, s1, z0, z1, make, **how):
        holes.append((s0, s1, z0, z1))
        made.append(((s0, s1, z0, z1), make, how))
    fr = (214, 214, 210)
    six = dict(grid=(3, 2), lower=(1, 1), meet=0.45)
    for y0, y1, n in M.NORTH:
        for z0, z1 in ((8.85, 10.44), (5.72, 7.35), (2.60, 4.20)):
            if z0 < 3 and y0 < 5:
                continue
            if n == 0:
                add(north(y0), north(y1), z0 + 0.55, z1, hung, units=1, grid=(1, 1), meet=0.5, frame=fr)
            else:
                add(north(y0), north(y1), z0, z1, hung, units=n, frame=fr, **six)
    for y0, y1, n in M.NORTH[2:]:                                           # est: the south wall, seen only from the alley between
        for z0, z1 in ((8.85, 10.44), (5.72, 7.35), (2.60, 4.20)):
            if n == 0:
                add(south(y1 + 0.4), south(y0 + 0.4), z0 + 0.55, z1, hung, units=1, grid=(1, 1), meet=0.5, frame=fr)
            else:
                add(south(y1 + 0.4), south(y0 + 0.4), z0, z1, hung, units=n, frame=fr, **six)
    for z0, z1 in M.BACK_ROWS:
        for x0, x1 in M.BACK_PAIRS:
            add(rear(x1), rear(x0), z0, z1, hung, units=2, frame=fr, **six)
        for x0, x1 in M.BACK_SMALL:
            add(rear(x1), rear(x0), z0 + 0.68, z1, hung, units=1, grid=(1, 1), meet=0.5, frame=fr)
    x0, x1, z0, z1 = M.BACK_FROSTED
    add(rear(x1), rear(x0), z0, z1, casement, cols=((1.0, 3), (1.0, 3)), rows=2, frame=(134, 140, 142), alpha=room(False, "curtain"))
    dx0, dx1, dz0, dz1 = M.BACK_DOOR
    holes.append((rear(dx1), rear(dx0), dz0, dz1))
    step = (0.7, 0.8)
    north_top = C1
    a, b = front(0), front(EDGE)
    wall(BODY, 0, b, 0, M.SIDE_TOP, (), M.WHITE, foot=True, drips=(), dirt=0.8)
    wall(BODY, front(W - EDGE), north(0.0) if B0 <= 0 else north(B0 + 0.02), 0, M.SIDE_TOP, (), M.WHITE, foot=True, drips=(), dirt=0.8)
    n0, n1 = north(B0 + 0.02), north(M.COPING_NORTH)
    wall(BODY, n0, n1, 0, M.SIDE_TOP, holes, M.WHITE, drips=(M.SIDE_TOP, 8.85), step=(0.45, 0.6), dirt=0.6)
    wall(BODY, n1, north(D - 0.02), 0, north_top, holes, M.WHITE, drips=(north_top, 8.85, 5.72), step=step, dirt=0.65)
    wall(BODY, north(D - 0.02), rear(0.02), SOLE, 12.32, holes, (238, 241, 243), drips=(12.32, 8.76, 5.59, 2.46), step=(0.5, 0.6), dirt=1.3)
    wall(BODY, rear(0.02), south(M.COPING_NORTH), 0, north_top, holes, M.WHITE, drips=(north_top, 8.85, 5.72), step=step, dirt=0.65)
    wall(BODY, south(M.COPING_NORTH), BODY.length, 0, M.SIDE_TOP, (), M.WHITE, drips=(M.SIDE_TOP,), step=(0.45, 0.6))
    for h, make, how in made:
        reveal(BODY, h, 0.13, M.WHITE)
        for f in facets(BODY, h[0], h[1], 0.10):
            if make is hung:
                hung(f, 0, f.L, h[2], h[3], alpha=behind(), **how)
            else:
                casement(f, 0, f.L, h[2], h[3], **how)
        sill(BODY, h[0], h[1], h[2], 0.035, 0.05, 0.08, (232, 232, 228), 0.03)
    # the coping's returns: the gold blocks, set back at the corners, a white stop
    for path, x, s in ((Path.plan([(W - 0.06, -0.02), (W - 0.06, M.COPING_NORTH)], closed=False), W, 1), (Path.plan([(0.06, M.COPING_NORTH), (0.06, -0.02)], closed=False), 0.0, -1)):
        blocks(path, 0.0 if s > 0 else 0.10, path.length - (0.10 if s > 0 else 0.0), 0.0)
        y = M.COPING_NORTH
        box("Stucco", (min(x, x - s * 0.30), y - 0.10, M.SIDE_TOP - 0.02), (max(x, x - s * 0.30), y, C1 + 0.01), M.JAMB, 0.14, "xXyYZ")
        x0, x1 = sorted((x, x - s * 0.08))
        G.poly("Stucco", [(x0, 0.26, M.SIDE_TOP), (x1, 0.26, M.SIDE_TOP), (x1, y, M.SIDE_TOP), (x0, y, M.SIDE_TOP)], dirty(M.WHITE, 0.15), 0.18, want=Z)
        G.poly("Stucco", [(x - s * 0.06, -0.02, M.SIDE_TOP), (x - s * 0.06, y, M.SIDE_TOP), (x - s * 0.06, y, C0 + 0.01), (x - s * 0.06, -0.02, C0 + 0.01)], M.WHITE, 0.14, want=(s, 0, 0))
    # parapets: inside and tops
    strip(BODY, n1, south(M.COPING_NORTH), M.ROOF, north_top, -0.22, "Stucco", dirty(M.WHITE, 0.25), 0.2, out=False)
    flat_s(BODY, n1, north(D - 0.02), -0.22, 0, north_top, "Stucco", dirty(M.WHITE, 0.16), 0.18)
    flat_s(BODY, rear(0.02), south(M.COPING_NORTH), -0.22, 0, north_top, "Stucco", dirty(M.WHITE, 0.16), 0.18)
    box("Stucco", (0.02, D - 0.24, 12.30), (W - 0.02, D + 0.02, 12.45), (240, 241, 240), 0.16, "xXyYzZ")
    for x0, x1 in ((0.10, XL - GW), (XR + GW, W - 0.10)):
        G.poly("Stucco", [(x0, 0.25, M.ROOF), (x1, 0.25, M.ROOF), (x1, 0.25, C1 - 0.03), (x0, 0.25, C1 - 0.03)], dirty(M.WHITE, 0.2), 0.2, want=(0, 1, 0))
    for x, s in ((0.31, 1), (W - 0.31, -1)):
        G.poly("Stucco", [(x, 0.2, M.ROOF), (x, M.COPING_NORTH, M.ROOF), (x, M.COPING_NORTH, C1 - 0.03), (x, 0.2, C1 - 0.03)], dirty(M.WHITE, 0.2), 0.2, want=(s, 0, 0))


def top_course():
    """The gold blocks along the front."""
    a, b = flat(0.06 + 0.12, XL - GW, 0.0), flat(XR + GW, W - 0.08, 0.0)
    blocks(a, 0, a.length, 0.0)
    blocks(b, 0, b.length, 0.0)
    for x0, x1 in ((0.0, 0.18), (W - 0.08, W)):
        if x0 == 0.0:                                                       # (round the wall's eased corner)
            bend = [BODY.P(v, M.SIDE_TOP) for v in np.linspace(south(0.055), BODY.length - 1e-5, 6)] + [BODY.P(v, M.SIDE_TOP) for v in np.linspace(1e-5, front(0.03), 6)]
            ring = [(x0, 0.27, M.SIDE_TOP)] + bend + [(x1, B0, M.SIDE_TOP), (x1, 0.27, M.SIDE_TOP)]
        else:
            bend = [BODY.P(v, M.SIDE_TOP) for v in np.linspace(front(W - 0.03), north(0.055), 11)]
            ring = [(x0, 0.27, M.SIDE_TOP), (x0, B0, M.SIDE_TOP)] + bend + [(x1, 0.27, M.SIDE_TOP)]
        G.poly("Stucco", ring, dirty(M.WHITE, 0.15), 0.18, want=Z)
    for x0, x1 in ((0.05, EDGE + 0.05), (W - EDGE - 0.05, W - 0.05)):
        box("Stucco", (x0, 0.002, M.SIDE_TOP - 0.012), (x1, 0.27, C0 + 0.02), M.WHITE, 0.14)
    box("Stucco", (0.045, -0.024, M.SIDE_TOP - 0.01), (0.185, 0.27, C1 - 0.012), M.JOINT, 0.14)
    box("Stucco", (W - 0.085, -0.024, M.SIDE_TOP - 0.01), (W - 0.045, 0.27, C1 - 0.012), M.JOINT, 0.14)
    for x, w in ((0.18, -1), (W - 0.08, 1)):
        G.poly("Stucco", [(x, 0.0, C0 - 0.03), (x, 0.26, C0 - 0.03), (x, 0.26, C0 + 0.02), (x, 0.0, C0 + 0.02)], M.WHITE, 0.14, want=(w, 0, 0))


# --- Awnings, lamps, ledge ---------------------------------------------------------------------------------------------
def canopy(f, z, drop, out, valance, colour):
    """An awning of tight canvas on a pipe frame (the kit's lets its pipes through the canvas): closed
    ends, a hanging valance, dust along the seams."""
    n, m = max(2, round(f.L / 0.62)), 6
    c = L(colour)
    q = lambda t: (z - drop * t - 0.010 * math.sin(PI * t), out * t)  # noqa: E731
    tint = lambda u, t: dirty(c, 0.03 + 0.12 * mottle(u * 1.3 + f.a[0], t * 2.0) + 0.10 * streak(u * 1.9 + f.a[0]) * t, (150, 156, 160))  # noqa: E731
    for k in range(n):
        a, b = f.L * k / n, f.L * (k + 1) / n
        for j in range(m):
            t0, t1 = j / m, (j + 1) / m
            pts = [(a, *q(t1)), (b, *q(t1)), (b, *q(t0)), (a, *q(t0))]
            f.poly("Fabric", pts, [tint(a, t1), tint(b, t1), tint(b, t0), tint(a, t0)], 0.5, want=(0, out, drop))
            f.poly("Fabric", [(p[0], p[1] - 0.004, p[2]) for p in pts], c, 0.5, want=(0, -out, -drop))
        zv = z - drop
        for d, s in ((out + 0.002, 1), (out - 0.002, -1)):
            f.poly("Fabric", [(a, zv, d), (b, zv, d), (b, zv - valance, d), (a, zv - valance, d)], [tint(a, 1.0), tint(b, 1.0), tint(b, 1.3), tint(a, 1.3)], 0.5, want=(0, 0, s))
        if k:
            f.box("Fabric", a - 0.004, a + 0.004, zv - valance, zv, out + 0.002, out + 0.005, c * 0.7, 0.5, "olr")
    for u, s in ((0.0, -1), (f.L, 1)):
        for e in (0.0, 0.003):
            v = u - e * s
            f.poly("Fabric", [(v, z, 0.0), (v, z - drop - valance * 0.5, 0.0), (v, z - drop - valance, out), (v, z - drop, out)], c * 0.96, 0.5, want=(s if e == 0 else -s, 0, 0))
    pipe = (150, 152, 152)
    for u in np.linspace(0.05, f.L - 0.05, max(2, round(f.L / 1.7) + 1)):
        f.tube("Enamel", [(u, z - 0.045, 0.01), (u, z - drop - 0.045, out - 0.03), (u, z - drop - 0.045, 0.01)], 0.013, pipe, 0.4, 6)
    f.tube("Enamel", [(0.02, z - drop - 0.045, out - 0.03), (f.L - 0.02, z - drop - 0.045, out - 0.03)], 0.014, pipe, 0.4, 6)


def awnings():
    top = M.LEDGE[1]
    navy = M.NAVY
    ys = (0.0, -P, 0.0)
    for (x0, x1), y in zip(M.AWNINGS, ys):
        f = Facet((x0, y), (x1, y))
        canopy(f, M.LEDGE[1] - 0.025, 0.45, 1.59 + y, 0.185, navy)
    # the white ledge over them, broken nowhere: a lip on each wall, a flap of white canvas in the gaps
    for path, x0, x1 in ((flat(EDGE, XL - GW, 0), EDGE, XL - GW), (BAY, XL, XR), (flat(XR + GW, W - EDGE, 0), XR + GW, W - EDGE)):
        band(path, 0, x1 - x0, [(0.0, M.LEDGE[1] - 0.040), (0.045, M.LEDGE[1] - 0.036), (0.045, M.LEDGE[1] - 0.010), (0.035, M.LEDGE[1]), (-0.02, M.LEDGE[1] + 0.006)], (246, 246, 244), wear=0.2)
    for x0, x1 in ((2.96, 4.07), (8.37, 9.47)):
        f = Facet((x0, -P - 0.05), (x1, -P - 0.05))
        for s, e in ((1, 0.0), (-1, -0.004)):
            f.poly("Fabric", [(0, 3.40 + e, 0.48), (f.L, 3.40 + e, 0.48), (f.L, 3.53 + e, 0), (0, 3.53 + e, 0)], (236, 236, 232), 0.5, want=(0, s, 0.3 * s))
        f.tube("Enamel", [(-0.05, 3.40, 0.48), (f.L + 0.05, 3.40, 0.48)], 0.012, (220, 220, 216), 0.4, 6)
        f.tube("Enamel", [(-0.05, 3.28, 0.95), (f.L + 0.05, 3.28, 0.95)], 0.012, (220, 220, 216), 0.4, 6)
    # the case of the big awning, on arms; small lamps in its underside
    x0, x1, y, z = M.CASE
    rbox("Enamel", (x0, y - 0.05, z - 0.05), (x1, y + 0.05, z + 0.035), (216, 216, 212), 0.5, 0.018, True)
    for x in (0.35, 3.40, 6.20, 9.00, 12.10):
        yb = -P if XL < x < XR else 0.0
        tube("Enamel", [(x, yb, z + 0.02), (x, y + 0.05, z + 0.0)], 0.022, (232, 232, 228), 0.45, 6)
    for k in range(9):
        x = x0 + (x1 - x0) * (k + 0.5) / 9
        G.poly("Neon", [(x + 0.035 * math.cos(t), y + 0.035 * math.sin(t), z - 0.052) for t in np.linspace(0, 2 * PI, 11)[:-1]], (255, 226, 176), 0.5, want=-Z)


def floodlight(x, aqua):
    """A flat black flood on a curved arm."""
    y = -P if XL < x < XR else 0.0
    f = Facet((x - 0.5, y), (x + 0.5, y))
    lathe("Enamel", (x, y - 0.012), [(0.0, 4.02), (0.032, 4.02), (0.032, 4.10), (0.0, 4.10)], (24, 24, 26), 0.4, 10)
    arm = [(0.5, 4.06 + 0.10 * math.sin(PI * t) - 0.20 * t ** 2, 0.01 + 0.42 * t) for t in np.linspace(0, 1, 9)]
    f.tube("Enamel", arm, 0.010, (24, 24, 26), 0.4, 6)
    rbox("Enamel", (x - 0.15, y - 0.50, 3.79), (x + 0.15, y - 0.34, 3.835), (22, 22, 24), 0.4, 0.010, True)
    G.poly("Neon", [(x - 0.12, y - 0.485, 3.8352), (x + 0.12, y - 0.485, 3.8352), (x + 0.12, y - 0.355, 3.8352), (x - 0.12, y - 0.355, 3.8352)], M.AQUA if aqua else M.FLOOD, 0.5, want=Z)


def sconce(x):
    f = Facet((x - 0.5, -P), (x + 0.5, -P))
    br = (150, 112, 60)
    f.box("Bronze", 0.375, 0.625, 2.29, 2.60, 0, 0.03, br, 0.3)
    f.box("Bronze", 0.40, 0.60, 2.32, 2.57, 0.03, 0.045, br, 0.3)
    f.box("Bronze", 0.46, 0.54, 2.18, 2.30, 0.0, 0.06, br, 0.3)
    p = f.at(0.5, 0, 0.14)
    lathe("Bronze", (p[0], p[1]), [(0.0, 2.15), (0.022, 2.17), (0.030, 2.24), (0.045, 2.44), (0.075, 2.56), (0.082, 2.59), (0.0, 2.59)], br, 0.3, 14)
    f.box("Bronze", 0.475, 0.525, 2.40, 2.45, 0.04, 0.14, br, 0.3)
    lathe("Neon", (p[0], p[1]), [(0.115 * math.sin(t), 2.69 - 0.115 * math.cos(t)) for t in np.linspace(0.35, PI, 11)], (250, 240, 218), 0.5, 18)


def plaque():
    f = Facet((8.45, -P), (8.86, -P))
    f.box("Bronze", 0, 0.41, 1.54, 1.95, 0, 0.018, (150, 124, 74), 0.35)
    f.box("Bronze", 0.012, 0.398, 1.552, 1.938, 0.018, 0.020, (170, 142, 88), 0.32, "o")
    sign("CAVALIER", f.place(0.07, 1.845, 0.0202), 0.036, 0.27, "Times New Roman Bold.ttf", (60, 44, 22), depth=0.0015, kind="Enamel")
    for k, (w, h) in enumerate(((0.16, 0.012), (0.22, 0.010), (0.25, 0.010), (0.20, 0.010), (0.24, 0.010), (0.13, 0.010))):
        z = 1.80 - 0.037 * k
        f.quad("Enamel", 0.205 - w / 2, 0.205 + w / 2, z, z + h * 0.6, 0.0208, (84, 62, 32), 0.5)


# --- The doors ------------------------------------------------------------------------------------------------------------
HORSE = [
    [(365, 245), (378, 300), (378, 360), (390, 440), (415, 478), (450, 465), (480, 400), (510, 365), (525, 400), (520, 440), (480, 485), (420, 505), (350, 515)],
    [(350, 515), (325, 425), (270, 380), (180, 345), (130, 375), (95, 435), (155, 445), (165, 395), (240, 400), (285, 440), (270, 560), (270, 640), (235, 715)],
    [(190, 400), (195, 495), (240, 465), (215, 405)],
    [(420, 505), (340, 545), (280, 610), (235, 715)],
    [(235, 715), (185, 745), (172, 800), (185, 880), (230, 1020), (255, 975), (225, 910), (310, 900), (320, 885), (265, 835), (210, 865), (195, 800), (270, 740), (330, 760)],
    [(440, 185), (480, 160), (520, 130), (525, 160), (555, 120), (570, 160), (640, 170), (690, 200), (745, 270), (760, 310), (720, 370), (760, 430), (740, 500), (700, 560), (690, 600), (640, 690), (500, 680)],
    [(365, 245), (400, 215), (440, 185), (455, 150), (470, 185)],
    [(400, 260), (430, 275), (455, 262)],
    [(470, 250), (540, 245), (600, 290), (630, 360), (610, 450), (540, 530)],
    [(520, 190), (600, 215), (670, 280), (690, 350), (650, 400), (690, 460), (660, 540), (610, 600)],
    [(500, 215), (580, 235), (640, 300), (655, 370), (620, 420), (640, 480), (600, 550), (560, 610)],
    [(590, 690), (640, 760), (650, 810), (690, 870), (715, 960), (710, 1080), (680, 1190), (600, 1270), (520, 1310), (440, 1310), (370, 1270), (310, 1180), (300, 1090), (330, 1010), (400, 960), (470, 940)],
    [(560, 710), (598, 780), (610, 830), (645, 890), (668, 970), (662, 1072), (636, 1165), (572, 1230), (510, 1264), (446, 1264), (395, 1232), (352, 1165), (346, 1095), (368, 1042), (420, 1002), (490, 995)],
    [(330, 760), (420, 840), (490, 930), (540, 1000), (540, 1080), (510, 1150), (440, 1180), (380, 1140), (375, 1070), (410, 1010)],
    [(650, 790), (690, 710), (700, 650), (795, 565), (775, 690), (770, 775), (900, 820), (780, 860), (690, 855)],
    [(700, 760), (740, 690), (775, 600)], [(700, 800), (770, 810), (850, 820)],
    [(500, 680), (430, 640), (380, 700), (330, 760)],
    [(430, 720), (470, 745), (510, 720), (550, 745)], [(460, 790), (500, 812), (545, 785), (585, 805)], [(505, 860), (550, 875), (590, 850), (625, 870)],
    [(550, 930), (590, 940), (635, 915)], [(560, 1000), (600, 1005), (650, 990)], [(560, 1070), (600, 1080), (650, 1070)], [(545, 1130), (590, 1150), (630, 1155)], [(500, 1185), (530, 1215), (560, 1235)], [(440, 1205), (445, 1245)], [(385, 1175), (365, 1200)]]


def doors():
    x0, x1, z0, z1 = M.DOORS
    deep = 0.31
    reveal(BAY, (x0 - XL, x1 - XL, z0, z1), deep, M.WHITE)
    f = Facet((x0, -P + deep), (x1, -P + deep))
    u = lambda x: x - x0  # noqa: E731
    c = L(M.DOOR)
    al = lambda a, b, lo, hi, d0, d1, faces="olrTB": f.box("Enamel", a, b, lo, hi, d0, d1, c, 0.36, faces)  # noqa: E731
    for a, b in ((x0, 4.44), (5.19, 5.27), (7.15, 7.20), (7.99, x1)):
        al(u(a), u(b), z0, z1, 0, 0.085, "olr")
    al(0, u(x1), 2.62, 2.68, 0, 0.080, "oTB")
    al(0, u(x1), 3.05, z1, 0, 0.080, "oB")
    al(0, u(5.27), z0, 0.51, 0, 0.080, "oT")
    al(u(7.15), u(x1), z0, 0.51, 0, 0.080, "oT")
    al(u(5.27), u(7.15), z0, 0.478, 0, 0.09, "oT")
    for a, b in ((4.44, 5.19), (7.20, 7.99)):
        inside(f, u(a), u(b), 0.51, 2.62, 0.02, 2.62, [(u(a) + 0.22, 2.20, 0.030)])
        chair_back(f, u((a + b) / 2), 0.51)
    for a, b in ((4.44, 5.19), (5.27, 7.15), (7.20, 7.99)):
        inside(f, u(a), u(b), 2.68, 3.05, 0.02, 2.68)
    for a, b, g0, g1, inner in ((5.27, 6.206, 5.385, 6.07, 1), (6.214, 7.15, 6.345, 7.03, -1)):
        zl, zh = 0.484, 2.615
        al(u(a) + 0.004, u(g0), zl, zh, 0.0, 0.062, "olrB")
        al(u(g1), u(b) - 0.004, zl, zh, 0.0, 0.062, "olrB")
        al(u(g0), u(g1), zl, 0.69, 0.0, 0.060, "oTB")
        al(u(g0), u(g1), 2.46, zh, 0.0, 0.060, "oTB")
        for lo, hi, ua, ub in ((0.69, 0.702, g0, g1), (2.448, 2.46, g0, g1)):
            al(u(ua), u(ub), lo, hi, 0.03, 0.046, "oTB")
        inside(f, u(g0), u(g1), 0.69, 2.46, 0.028, 2.46, [(u(g0) + 0.16, 2.00, 0.026), (u(g0) + 0.50, 1.98, 0.022)])
        px = g1 + 0.055 if inner > 0 else g0 - 0.065                        # a slim pull and a lock
        f.tube("Enamel", [(u(px), 1.32, 0.062), (u(px), 1.32, 0.115), (u(px), 1.62, 0.115), (u(px), 1.62, 0.062)], 0.010, (206, 206, 202), 0.25, 8)
        hx = a if inner > 0 else b
        for z in (0.78, 1.55, 2.36):
            f.box("Enamel", u(hx) - 0.010, u(hx) + 0.010, z - 0.05, z + 0.05, 0.06, 0.092, (96, 98, 100), 0.4)
        for line in HORSE:
            pts = []
            for X, Y in line:
                x = 6.38 + (X - 92) * 0.000709
                x = x if inner < 0 else 12.42 - x
                pts.append((u(x), 1.98 - (Y - 124) * 0.000684))
            fine = pts if len(pts) < 3 else smooth(pts)
            f.tube("Enamel", [(p[0], p[1], 0.0335) for p in fine], 0.0072, (232, 200, 134), 0.35, 4)
    f.box("Enamel", u(6.190), u(6.230), 0.48, 2.62, -0.002, 0.02, (60, 62, 64), 0.6, "o")


def inside(f, u0, u1, z0, z1, d, glow, lamps=()):
    """Glass on a dark room: at night only the lit ceiling shows, over `glow`, and a few lamps."""
    dim, lit = room(False, "dark"), room(True, "dark")
    if glow < z1:
        pane(f, u0, u1, glow, z1, d, lit, tip=0.0)
    pane(f, u0, u1, z0, min(glow, z1), d, dim, tip=0.0)
    for u, z, r in lamps:
        f.poly("Neon", [(u + r * math.cos(t), z + r * math.sin(t), d + 0.0025) for t in np.linspace(0, 2 * PI, 11)[:-1]], (255, 214, 150), 0.5)


def smooth(pts):
    """A traced line, its corners eased a little."""
    out = [pts[0]]
    for a, b, c in zip(pts[:-2], pts[1:-1], pts[2:]):
        for t in (0.32, 0.68):
            p = [(1 - t) ** 2 * (a[i] * 0.35 + b[i] * 0.65) + 2 * t * (1 - t) * b[i] + t * t * (c[i] * 0.35 + b[i] * 0.65) for i in (0, 1)]
            out.append(tuple(p))
    return out + [pts[-1]]


def chair_back(f, uc, z0):
    """A tall rattan chair standing inside, behind the side light."""
    lp = [(0.17, z0 + 0.02), (0.18, 0.95), (0.30, 1.18), (0.35, 1.45), (0.345, 1.66), (0.29, 1.84), (0.18, 1.96), (0.0, 2.00)]
    lp = lp + [(-a, b) for a, b in lp[-2::-1]]
    f.shape("Enamel", [[(uc + a, b) for a, b in lp]], 0.0235, lambda u, z: dirty((104, 82, 60), 0.35 + 0.35 * mottle(u * 14, z * 14), (34, 28, 24)), 0.5)
    for q, h in ((0.80, 1.9), (0.56, 1.8), (0.30, 1.72)):
        f.tube("Enamel", [(uc + 0.30 * q * math.cos(t), 1.42 + (h - 1.42) * math.sin(t), 0.0245) for t in np.linspace(-0.5, PI + 0.5, 15)], 0.0035, (122, 96, 70), 0.6, 4)
    for a in (-0.12, 0.0, 0.12):
        f.tube("Enamel", [(uc + a * 0.8, z0 + 0.05, 0.0245), (uc + a, 1.2, 0.0245), (uc + a * 1.5, 1.85, 0.0245)], 0.0035, (122, 96, 70), 0.6, 4)


# --- Terrace and railing ---------------------------------------------------------------------------------------------------
def terrace():
    t = M.TERRACE
    z, y, (sx0, sx1), ly = t["z"], t["y"], t["steps"], t["landing"]
    top, side = (176, 168, 148), (198, 188, 168)
    ring = [(0, y), (sx0, y), (sx0, ly), (sx1, ly), (sx1, y), (W, y), (W, B0), (0, B0)]
    path = Path.plan(ring)
    cut = path.S(6, 0)
    e = 0.02
    band(path, 0, cut, [(0, 0.0), (0, z - e), (-e * 0.4, z - e * 0.3), (-e, z)], side, "Stone", caps=False, wear=0.3, alpha=0.25)
    # its floor in cast squares, worn by the door
    cell = 0.31
    for x0, x1, y0, y1 in ((e, sx0, y + e, ly), (sx1, W - e, y + e, ly), (e, W - e, ly + e, 0.02)):
        nx, ny = max(1, round((x1 - x0) / cell)), max(1, round((y1 - y0) / cell))
        for i in range(nx):
            for j in range(ny):
                a, b, c, d = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx, y0 + (y1 - y0) * j / ny, y0 + (y1 - y0) * (j + 1) / ny
                q = [(a, c), (b, c), (b, d), (a, d)]
                G.poly("Stone", [(*p, z) for p in q], [dirty(top, 0.45 * mottle(p[0] * 1.7, p[1] * 1.7 + 4) - 0.1, (110, 100, 80)) for p in q], 0.25, want=Z)
    for x0, x1 in ((e, sx0), (sx1, W - e)):                                 # between the two rows of squares
        G.poly("Stone", [(x0, ly, z), (x1, ly, z), (x1, ly + e, z), (x0, ly + e, z)], dirty(top, 0.1), 0.25, want=Z)
    ty, tz = t["tread"]
    slab(rect(sx0 + 0.002, ty, sx1 - 0.002, ly + 0.01), 0.0, tz, top, side, alpha=0.25)
    slab(rect(M.DOORS[0] + 0.004, -P - 0.035, M.DOORS[1] - 0.004, 0.165), z, t["sill"], top, side, alpha=0.25)
    iron = (26, 27, 29)
    yr = y + 0.05
    runs = [[(0.05, -0.02), (0.05, yr)], [(0.05, yr), (sx0 - 0.03, yr)], [(sx1 + 0.03, yr), (W - 0.05, yr)], [(W - 0.05, yr), (W - 0.05, -0.02)]]
    for a, b in runs:
        fence(a, b, z, M.RAIL - z, iron)
    for x in (sx0 - 0.03, sx1 + 0.03):                                      # aluminium handrails down the steps
        s = 0.07 if x < 6 else -0.07
        tube("Enamel", [(x + s, yr + 0.20, z), (x + s, yr + 0.20, z + 0.80), (x + s, yr + 0.14, z + 0.86), (x + s, yr - 0.32, z + 0.70), (x + s, yr - 0.38, z + 0.62), (x + s, yr - 0.38, 0.0)], 0.019, (186, 188, 190), 0.25, 8)


def fence(a, b, z, h, iron):
    """Black bars with pairs of little rings between some of them, high and low."""
    ln = math.dist(a, b)
    at = lambda t, zz: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, z + zz)  # noqa: E731
    t_ = np.array([(b[0] - a[0]) / ln, (b[1] - a[1]) / ln, 0.0])
    tube("Enamel", [at(0, h - 0.018), at(1, h - 0.018)], 0.021, iron, 0.4, 6)
    tube("Enamel", [at(0, 0.085), at(1, 0.085)], 0.013, iron, 0.4, 5)
    n = max(1, round(ln / 2.0))
    for k in range(n + 1):
        p = at(k / n, 0)
        box("Enamel", (p[0] - 0.024, p[1] - 0.024, z), (p[0] + 0.024, p[1] + 0.024, z + h), iron, 0.4)
    m = max(2, round(ln / 0.148))
    for k in range(1, m):
        tube("Enamel", [at(k / m, 0.085), at(k / m, h - 0.03)], 0.0075, iron, 0.4, 5, caps=False)
    for k in range(m):
        if k % 4 not in (1, 2):
            continue
        for zc in (h * 0.70, h * 0.24):
            for du, dz in ((-0.036, 0.036), (0.036, 0.036), (-0.036, -0.036), (0.036, -0.036)):
                p = np.array(at((k + 0.5) / m, zc + dz)) + t_ * du
                tube("Enamel", [p + t_ * 0.032 * math.cos(q) + Z * 0.032 * math.sin(q) for q in np.linspace(0, 2 * PI, 11)[:-1]], 0.0045, iron, 0.4, 4, True)


# --- The street ----------------------------------------------------------------------------------------------------------------
def paving():
    """Big grey concrete slabs with their joints where they are, stained; the yellow kerb on the game's line."""
    x0, x1 = M.WALKS
    p = 1.62
    xs = [x0] + [x for x in (7.70 + p * k for k in range(-8, 8)) if x0 + 0.1 < x < x1 - 0.1] + [x1]
    ky = [deco.kerb_y(M, x) for x in xs]
    good = [k for k in ky if k is not None]
    ky = [k if k is not None else good[-1] for k in ky]
    j = 0.006
    for a, b, ka, kb in zip(xs[:-1], xs[1:], ky[:-1], ky[1:]):
        back = -1.40 if a > -0.3 and b < W + 0.9 else B0
        lines = [back] + [-3.30 - p * k for k in range(0, 4) if -3.30 - p * k > max(ka, kb) + 0.6]
        for r in range(len(lines)):
            top = lines[r]
            lo = (lines[r + 1],) * 2 if r + 1 < len(lines) else (ka + 0.30, kb + 0.30)
            base = tone(M.WALK, 0.035, 0.01)
            n, m = 5, max(2, round((top - lo[0]) / 0.33))
            for i in range(n):
                for q in range(m):
                    pts = []
                    for s, t in ((i / n, q / m), ((i + 1) / n, q / m), ((i + 1) / n, (q + 1) / m), (i / n, (q + 1) / m)):
                        ja, jb = (0.0 if a == x0 else j), (0.0 if b == x1 else j)
                        x = a + ja + (b - a - ja - jb) * s
                        yl = lo[0] + (lo[1] - lo[0]) * s + j
                        pts.append((x, yl + (top - j - yl) * t, 0.030))
                    cs = []
                    for x, y, _ in pts:
                        k = 0.55 * max(0.0, mottle(x * 1.1 + 30, y * 1.1 + 11) - 0.42)
                        c = dirty(base, k, (128, 116, 104))
                        rose = 0.5 * max(0.0, 1 - (y - min(ka, kb)) / 2.2) * n2(x * 0.7, y * 0.9 + 5)
                        cs.append(dirty(c, rose, (178, 128, 118)))
                    G.poly("Stone", pts, cs, 0.2, uvo=(a * 0.37, top * 0.31), want=Z)
            G.poly("Stone", [(a, lo[0], 0.018), (b, lo[1], 0.018), (b, top, 0.018), (a, top, 0.018)], (84, 76, 68), 0.3, want=Z)
        n = 4
        for i in range(n):
            u, v = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
            yu, yv = ka + (kb - ka) * i / n, ka + (kb - ka) * (i + 1) / n
            c = dirty(tone(M.KERB, 0.05, 0.01), 0.25 * mottle(u * 2.1, 3.3), (120, 96, 60))
            G.poly("Stone", [(u, yu + 0.02, 0.030), (v, yv + 0.02, 0.030), (v, yv + 0.30, 0.032), (u, yu + 0.30, 0.032)], c, 0.2, want=Z)
            G.poly("Stone", [(u, yu, 0.012), (v, yv, 0.012), (v, yv + 0.02, 0.030), (u, yu + 0.02, 0.030)], c, 0.2, want=(0, -1, 1))
            G.poly("Stone", [(u, yu, -0.14), (v, yv, -0.14), (v, yv, 0.012), (u, yu, 0.012)], c * 0.8, 0.3, want=(0, -1, 0))
    for x, s in ((x0, -1), (x1, 1)):
        k = ky[0] if s < 0 else ky[-1]
        G.poly("Stone", [(x, k, -0.14), (x, B0, -0.14), (x, B0, 0.030), (x, k, 0.030)], M.WALK, 0.3, want=(s, 0, 0))
    # plain concrete down both sides and at the back
    for a, b, y0, y1 in ((x0, 0.0, B0, D), (W, W + 1.2, B0, D)):
        for k in range(12):
            u, v = y0 + (y1 - y0) * k / 12, y0 + (y1 - y0) * (k + 1) / 12
            G.poly("Stone", [(a, u, 0.02), (b, u, 0.02), (b, v, 0.02), (a, v, 0.02)], [dirty((172, 166, 156), 0.3 * mottle(x * 2, y), (90, 84, 74)) for x, y in ((a, u), (b, u), (b, v), (a, v))], 0.3, want=Z)
        G.poly("Stone", [(a, y1, -0.3), (b, y1, -0.3), (b, y1, 0.02), (a, y1, 0.02)], (150, 146, 138), 0.3, want=(0, 1, 0))
        e = a if a < 0 else b
        G.poly("Stone", [(e, y0, -0.3), (e, y1, -0.3), (e, y1, 0.02), (e, y0, 0.02)], (150, 146, 138), 0.3, want=(-1 if a < 0 else 1, 0, 0))
    # the palm's bed
    px, py = M.PALM[:2]
    q = rect(px - 0.62, py - 0.70, px + 0.34, py + 0.78)
    deck(q, 0.034, (146, 140, 132), "Stone", 0.3)
    lathe("Ground", (px, py), [(0.34, 0.034), (0.30, 0.046), (0.0, 0.05)], (104, 86, 66), 0.95, 14)


def rattan(x, y, yaw, z=0.03):
    """The café's chair: brown canes bound in black, a black woven seat and back, the back's hoop
    running down past the seat to its front."""
    f = Facet((x + math.sin(yaw) * 0.5, y - math.cos(yaw) * 0.5), (x - math.sin(yaw) * 0.5, y + math.cos(yaw) * 0.5))
    at = lambda u, h, d: f.at(0.5 + u, z + h, d)  # noqa: E731
    cane, weave = tone((142, 92, 62), 0.10, 0.03), tone((40, 34, 32), 0.08)
    rod = lambda pts, r=0.0135, c=cane, n=5: tube("Enamel", [at(*p) for p in pts], r, c, 0.45, n)  # noqa: E731
    ring = [(0.205 * (abs(math.cos(t)) ** 0.6) * (1 if math.cos(t) > 0 else -1), 0.20 * (abs(math.sin(t)) ** 0.6) * (1 if math.sin(t) > 0 else -1) + 0.01) for t in np.linspace(0, 2 * PI, 15)[:-1]]
    G.poly("Enamel", [at(u, 0.468, d) for u, d in ring], weave, 0.75, want=Z)
    G.poly("Enamel", [at(u, 0.435, d) for u, d in ring], weave, 0.75, want=-Z)
    for a, b in zip(ring, ring[1:] + ring[:1]):
        G.poly("Enamel", [at(a[0], 0.435, a[1]), at(b[0], 0.435, b[1]), at(b[0], 0.468, b[1]), at(a[0], 0.468, a[1])], weave, 0.7, want=f.T * (a[0] + b[0]) + f.N * (a[1] + b[1]))
    for s in (-1, 1):
        rod([(s * 0.180, 0.450, 0.170), (s * 0.205, 0.0, 0.225)])
        rod([(s * 0.190, 0.500, -0.175), (s * 0.215, 0.0, -0.275)])
        for p, q in (((s * 0.180, 0.450, 0.170), (s * 0.184, 0.38, 0.180)), ((s * 0.193, 0.45, -0.187), (s * 0.198, 0.37, -0.205))):
            rod([p, q], 0.0175, weave)
        rod([(s * 0.150, 0.880, -0.318), (s * 0.196, 0.760, -0.240), (s * 0.216, 0.610, -0.080), (s * 0.206, 0.450, 0.110)])
    hoop = [(-0.190, 0.500, -0.175), (-0.205, 0.640, -0.225), (-0.185, 0.790, -0.285), (-0.120, 0.880, -0.322), (0.0, 0.915, -0.334), (0.120, 0.880, -0.322), (0.185, 0.790, -0.285), (0.205, 0.640, -0.225), (0.190, 0.500, -0.175)]
    rod(hoop)
    c = (0.0, 0.66, -0.232)
    for a, b in zip(hoop, hoop[1:] + hoop[:1]):                             # the woven back, both sides, hollowed a little
        for s, e in ((1, 0.004), (-1, -0.004)):
            G.poly("Enamel", [at(a[0], a[1], a[2] + e), at(b[0], b[1], b[2] + e), at(c[0], c[1], c[2] - 0.012 + e)], weave, 0.75, want=f.N * s)
    rod([(-0.196, 0.24, 0.196), (0.202, 0.24, -0.222)], 0.009)
    rod([(0.196, 0.24, 0.196), (-0.202, 0.24, -0.222)], 0.009)


def marble_table(x, y, w, d, z=0.03, flowers=True):
    """A marble top on a brass column with four claw feet."""
    c = tone((218, 216, 208), 0.03, 0.01)
    n, m = 5, 5
    lo, hi = (x - w / 2, y - d / 2), (x + w / 2, y + d / 2)
    t0, t1 = z + 0.725, z + 0.752
    for i in range(n):
        for j in range(m):
            q = [(lo[0] + w * a / n, lo[1] + d * b / m) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            G.poly("Enamel", [(*p, t1) for p in q], [dirty(c, 0.55 * max(0.0, mottle(p[0] * 5 + p[1] * 3, p[1] * 7) - 0.40), (130, 134, 138)) for p in q], 0.22, want=Z)
    box("Enamel", (*lo, t0), (*hi, t1), c * 0.92, 0.3, "xXyYz")
    brass = (98, 82, 58)
    lathe("Bronze", (x, y), [(0.055, z + 0.10), (0.060, z + 0.15), (0.034, z + 0.20), (0.028, z + 0.34), (0.040, z + 0.38), (0.027, z + 0.43), (0.026, z + 0.64), (0.042, z + 0.68), (0.090, z + 0.722)], brass, 0.35, 10)
    for k in range(4):
        a = PI / 4 + PI / 2 * k
        o = np.array([math.cos(a), math.sin(a), 0.0])
        b = np.array([x, y, z])
        tube("Bronze", [b + o * 0.03 + Z * 0.13, b + o * 0.12 + Z * 0.115, b + o * 0.21 + Z * 0.05, b + o * 0.28 + Z * 0.022, b + o * 0.315 + Z * 0.020], [0.026, 0.021, 0.015, 0.020, 0.012], brass, 0.35, 6)
    if flowers:
        px, py = x + RNG.uniform(-0.06, 0.06), y + RNG.uniform(-0.08, 0.08)
        lathe("Enamel", (px, py), [(0.030, t1), (0.042, t1 + 0.075), (0.036, t1 + 0.075), (0.0, t1 + 0.068)], (28, 28, 30), 0.5, 9)
        clump((px, py, t1 + 0.12), 0.055, 0.055, 0.045, 15, 0.055, greens=[RNG.choice([(236, 232, 220), (236, 210, 214), (240, 236, 226)]), (92, 116, 66)])


def cantilever(x, y, cx, cy, half=1.22, rim=2.36, top=2.63):
    """A square taupe umbrella hung from a steel mast behind it."""
    steel = (190, 192, 192)
    rbox("Enamel", (x - 0.42, y - 0.42, 0.03), (x + 0.42, y + 0.60, 0.085), (92, 96, 98), 0.5, 0.012)
    lathe("Enamel", (x, y), [(0.10, 0.085), (0.10, 0.10), (0.05, 0.13), (0.043, 0.16), (0.043, 2.84), (0.0, 2.85)], steel, 0.25, 14)
    rbox("Enamel", (x - 0.06, y - 0.06, 1.95), (x + 0.06, y + 0.06, 2.12), (70, 72, 74), 0.4, 0.01, True)
    hub = np.array([cx, cy, rim - 0.20])
    tube("Enamel", [(x, y, 2.06), (cx, cy, rim - 0.20)], 0.024, steel, 0.3, 8)
    tube("Enamel", [(x, y, 2.78), (x + (cx - x) * 0.5, y + (cy - y) * 0.5, 2.16)], 0.015, steel, 0.3, 6)
    lathe("Enamel", (cx, cy), [(0.0, rim - 0.26), (0.05, rim - 0.25), (0.05, rim - 0.16), (0.022, rim - 0.14), (0.022, top + 0.02), (0.034, top + 0.05), (0.040, top + 0.09), (0.028, top + 0.13), (0.0, top + 0.145)], (206, 206, 204), 0.2, 12)
    corner = [(cx - half, cy - half), (cx + half, cy - half), (cx + half, cy + half), (cx - half, cy + half)]
    apex = np.array([cx, cy, top])
    for k in range(4):
        a, b = np.array([*corner[k], rim]), np.array([*corner[(k + 1) % 4], rim])
        mid = (a + b) / 2 + Z * 0.02
        for p0, p1 in ((a, mid), (mid, b)):
            c = tone(M.TAUPE, 0.02, 0.008)
            m = 5
            for i in range(m):
                t0, t1 = i / m, (i + 1) / m
                q = [e + (apex - e) * t - Z * 0.035 * math.sin(PI * t) for t, e in ((t0, p0), (t0, p1), (t1, p1), (t1, p0))]
                q = q if t1 < 1 else q[:3]
                cs = [dirty(c, 0.20 * mottle(v[0] * 2, v[1] * 2), (150, 120, 84)) for v in q]
                G.poly("Fabric", q, cs, 0.5, want=Z)
                G.poly("Fabric", [v - Z * 0.004 for v in q], c * 0.92, 0.5, want=-Z)
            o = np.array([*(p0 + p1)[:2] / 2 - np.array([cx, cy]), 0.0])
            for s in (1, -1):
                e = o / np.linalg.norm(o) * 0.002 * s
                G.poly("Fabric", [p0 + e, p1 + e, p1 + e - Z * 0.045, p0 + e - Z * 0.045], c, 0.5, want=o * s)
        for e in (a, mid):
            tube("Enamel", [e - Z * 0.012, e + (apex - e) * 0.5 - Z * 0.050, e + (apex - e) * 0.93 - Z * 0.035], 0.010, steel, 0.35, 5)
            tube("Enamel", [e + (apex - e) * 0.45 - Z * 0.055, hub], 0.008, steel, 0.35, 5)
    # a second small canopy over the vent at the top
    for k in range(4):
        a, b = (np.array([cx + (p[0] - cx) * 0.20, cy + (p[1] - cy) * 0.20, top - 0.028]) for p in (corner[k], corner[(k + 1) % 4]))
        G.poly("Fabric", [a, b, apex + Z * 0.035], tone(M.TAUPE, 0.02), 0.5, want=Z)


def fan(x, y, z, yaw):
    """A black pedestal fan in its cage."""
    ink = (26, 27, 30)
    lathe("Enamel", (x, y), [(0.23, z), (0.23, z + 0.03), (0.05, z + 0.06), (0.022, z + 0.10), (0.018, z + 1.10), (0.0, z + 1.10)], ink, 0.4, 16)
    f = Facet((x - math.cos(yaw) * 0.5, y - math.sin(yaw) * 0.5), (x + math.cos(yaw) * 0.5, y + math.sin(yaw) * 0.5))
    zc, r = z + 1.22, 0.29
    f.box("Enamel", 0.44, 0.56, zc - 0.08, zc + 0.08, -0.20, -0.04, ink, 0.4, "oilrTB")
    f.tube("Enamel", [(0.5, z + 1.08, -0.10), (0.5, zc - 0.07, -0.10)], 0.02, ink, 0.4, 6)
    for rr, d in ((r, 0.02), (r * 0.99, 0.05), (r * 0.70, 0.085), (r * 0.40, 0.10), (r * 0.99, -0.02), (r * 0.6, -0.045)):
        f.tube("Enamel", [(0.5 + rr * math.cos(t), zc + rr * math.sin(t), d) for t in np.linspace(0, 2 * PI, 29)[:-1]], 0.0055 if rr < r else 0.010, ink, 0.4, 4, True)
    for k in range(24):
        t = 2 * PI * k / 24
        f.tube("Enamel", [(0.5 + q * r * math.cos(t), zc + q * r * math.sin(t), d) for q, d in ((0.16, 0.104), (0.55, 0.095), (0.88, 0.068), (0.99, 0.03))], 0.0022, ink, 0.4, 3)
    f.shape("Enamel", [circle(0.5, zc, 0.05, 14)], 0.108, (60, 62, 66), 0.35, back=0.09)
    f.poly("Enamel", [(u, z, 0.09) for u, z in circle(0.5, zc, 0.05, 14)], (60, 62, 66), 0.35, want=(0, 0, -1))
    for k in range(3):
        t = 2 * PI * k / 3 + 0.4
        c, s = math.cos(t), math.sin(t)
        pts = [(0.03, -0.03, -0.0105), (0.24, -0.09, -0.0315), (0.26, 0.05, 0.0175), (0.05, 0.05, 0.0175)]
        q = [(0.5 + a * c - b * s, zc + a * s + b * c, 0.02 + d) for a, b, d in pts]
        for w in (1, -1):
            f.poly("Enamel", [(p[0], p[1], p[2] + 0.0002 * w) for p in q], (92, 94, 98), 0.3, want=(0, 0, w))


def menu_board(x, y):
    """The menu in its gold frame with cut corners, tipped back on a brass post."""
    f = Facet((x - 0.33, y - 0.02), (x + 0.33, y + 0.02))
    z0, z1, lean = 0.62, 1.40, 0.24
    gold, w, c = (188, 158, 102), 0.66, 0.07
    q = lambda u, v, d=0.0: f.at(u, z0 + (z1 - z0) * v - d * lean * 0.3, -lean * v + d)  # noqa: E731
    n = f.N * (z1 - z0) + Z * lean
    n = n / np.linalg.norm(n)
    oct_ = lambda e: [(e + c, e), (w - e - c, e), (w - e, e + c), (w - e, 1 - e - c), (w - e - c, 1 - e), (e + c, 1 - e), (e, 1 - e - c), (e, e + c)]  # noqa: E731
    outer, inner = oct_(0.0), oct_(0.045)
    P3 = lambda p, d: q(p[0], p[1]) + n * d  # noqa: E731
    for i in range(8):
        j = (i + 1) % 8
        G.poly("Bronze", [P3(outer[i], 0.030), P3(outer[j], 0.030), P3(inner[j], 0.0135), P3(inner[i], 0.0135)], gold, 0.25, want=n)
        m = (P3(outer[i], 0) + P3(outer[j], 0)) / 2 - q(w / 2, 0.5)
        G.poly("Bronze", [P3(outer[i], -0.02), P3(outer[j], -0.02), P3(outer[j], 0.030), P3(outer[i], 0.030)], gold, 0.3, want=m)
    G.poly("Enamel", [P3(p, 0.014) for p in inner], (240, 238, 230), 0.35, want=n)
    G.poly("Enamel", [P3(p, -0.02) for p in outer], (40, 34, 30), 0.5, want=-n)
    for col in (0, 1):                                                      # lines of type, a few small dishes
        for k in range(17):
            if RNG.random() < 0.12:
                continue
            u0 = 0.11 + col * 0.245
            u1, v = u0 + RNG.uniform(0.10, 0.20), 0.16 + k * 0.042
            G.poly("Enamel", [P3(p, 0.0155) for p in ((u0, v), (u1, v), (u1, v + 0.007), (u0, v + 0.007))], (120, 112, 102), 0.5, want=n)
    for u, v in ((0.15, 0.10), (0.31, 0.10), (0.52, 0.17), (0.53, 0.30), (0.36, 0.36), (0.54, 0.62), (0.24, 0.90), (0.52, 0.88)):
        G.poly("Enamel", [P3((u + 0.030 * math.cos(t), v + 0.038 * math.sin(t)), 0.0165) for t in np.linspace(0, 2 * PI, 9)[:-1]], RNG.choice([(196, 120, 70), (206, 158, 84), (150, 96, 70)]), 0.4, want=n)
    back = q(w / 2, 0.45) - n * 0.03
    tube("Bronze", [(back[0], back[1], 0.05), back], 0.022, gold, 0.3, 8)
    lathe("Bronze", (back[0], back[1]), [(0.20, 0.03), (0.20, 0.045), (0.03, 0.07), (0.0, 0.07)], gold, 0.3, 18)


def host_stand():
    """Dark boards between rough natural posts, green plants on top."""
    x0, x1, y0, y1, z = 5.02, 5.96, -3.46, -2.92, 0.03
    dark = (40, 32, 28)
    box("Enamel", (x0 + 0.03, y0 + 0.03, z), (x1 - 0.03, y1 - 0.03, z + 0.98), dark, 0.6, "xXyYZ")
    for k in range(9):
        u = x0 + 0.05 + (x1 - x0 - 0.10) * k / 9
        box("Enamel", (u + 0.004, y0 + 0.018, z + 0.03), (u + (x1 - x0 - 0.10) / 9 - 0.004, y0 + 0.031, z + 0.95), tone(dark, 0.15), 0.55, "xXyZ")
    for x in (x0, x1 - 0.075):
        for y in (y0, y1 - 0.075):
            rbox("Enamel", (x, y, z), (x + 0.075, y + 0.075, z + 1.0), tone((142, 92, 54), 0.12, 0.03), 0.6, 0.012)
    rbox("Enamel", (x0 - 0.02, y0 - 0.02, z + 0.98), (x1 + 0.02, y1 + 0.02, z + 1.02), (66, 48, 36), 0.5, 0.008, True)
    for x in (x0 + 0.16, x0 + 0.42):
        lathe("Enamel", (x, y1 - 0.16), [(0.045, z + 1.02), (0.06, z + 1.13), (0.05, z + 1.13), (0.0, z + 1.12)], (226, 226, 222), 0.4, 12)
        clump((x, y1 - 0.16, z + 1.22), 0.13, 0.12, 0.12, 50, 0.10, greens=[(66, 96, 46), (88, 116, 58), (54, 80, 40)], kind="broad")
    rbox("Enamel", (x1 - 0.36, y0 + 0.12, z + 1.02), (x1 - 0.10, y0 + 0.32, z + 1.06), (24, 24, 26), 0.35, 0.006)


def cafe():
    H2, S = PI / 2, 0.29
    # pairs of tables on the walk (A's own ground points), chairs along both long sides
    for x, y, n in ((8.23, -4.10, 2), (10.21, -3.80, 2), (12.18, -3.72, 2), (4.32, -4.15, 2), (2.80, -4.22, 2), (0.98, -4.24, 2), (9.86, -1.92, 1), (11.60, -2.04, 1), (2.70, -2.10, 1), (1.05, -2.16, 1)):
        for k in range(n):
            yy = y + (k - (n - 1) / 2) * 0.755
            marble_table(x, yy, 0.62, 0.75, flowers=k == 0 or RNG.random() < 0.3)
            for s in (-1, 1):
                if abs(x + s * 0.55 - 5.8) < 0.95 and yy < -2.8:
                    continue
                rattan(x + s * RNG.uniform(0.50, 0.60), yy + RNG.uniform(-0.05, 0.05), (PI if s > 0 else 0) + RNG.uniform(-0.22, 0.22))
    for x, y in ((8.28, -0.92), (10.16, -0.92), (12.02, -0.95), (2.26, -0.92), (0.72, -0.95)):
        marble_table(x, y, 0.56, 0.62, S)
        for s in (-1, 1):
            if 0.3 < x + s * 0.52 < W - 0.15:
                rattan(x + s * RNG.uniform(0.47, 0.54), y + RNG.uniform(-0.05, 0.05), (PI if s > 0 else 0) + RNG.uniform(-0.2, 0.2), S)
    cantilever(8.47, -1.86, 8.46, -3.56)
    cantilever(3.79, -1.90, 3.72, -3.58)
    for x, y in ((11.17, -3.22), (6.09, -3.76), (1.45, -3.90)):
        umbrella(x, y, 0.03, 1.40, 2.33, (246, 246, 244), 0.05, (30, 31, 33), 8, base="round", base_colour=(40, 41, 44))
    menu_board(5.62, -4.05)
    host_stand()
    fan(4.72, -1.12, S, 0.15)
    fan(12.78, -2.30, 0.03, -0.35)


def palm():
    x, y, h, lean = M.PALM
    before = {k: len(G.d.get(k, ([],))[0]) for k in ("Enamel", "Leaf")}
    coconut(x, y, h, lean, 2.9, 24)
    for k, f in (("Enamel", (0.50, 0.47, 0.45)), ("Leaf", (0.92, 0.86, 0.80))):              # (darker bark than the kit's, as here)
        c = G.d[k][2]
        for i in range(before[k], len(c)):
            c[i] = (c[i][0] * f[0], c[i][1] * f[1], c[i][2] * f[2], c[i][3])
    for a, z in ((2.6, 3.05), (0.2, 2.92)):                                 # two green lanterns, a box and its conduit
        c, s = math.cos(a), math.sin(a)
        px, py = x + c * 0.27 - 0.03, y + s * 0.27 - 0.03
        tube("Enamel", [(x - 0.03, y - 0.03, z), (px, py, z)], 0.012, (34, 60, 48), 0.5, 5)
        lathe("Enamel", (px, py), [(0.0, z - 0.12), (0.06, z - 0.11), (0.075, z + 0.05), (0.09, z + 0.07), (0.05, z + 0.12), (0.0, z + 0.13)], (36, 66, 54), 0.5, 10)
    box("Enamel", (x - 0.10, y - 0.24, 2.55), (x + 0.02, y - 0.13, 2.75), (176, 178, 176), 0.5)
    tube("Enamel", [(x - 0.04, y - 0.175, 2.56), (x - 0.03, y - 0.185, 1.3), (x - 0.02, y - 0.235, 0.04)], 0.012, (220, 220, 216), 0.5, 5)


# --- Roof, back, sides ------------------------------------------------------------------------------------------------------------
def vents(at_, zc, r=0.058):
    for off in (-0.17, 0.0, 0.17):
        s = at_ + off
        f = Facet(BODY.P(s - 0.5, 0), BODY.P(s + 0.5, 0))
        f.shape("Enamel", [circle(0.5, zc, r, 12)], 0.012, (22, 22, 24), 0.7, back=0.0)
        f.tube("Enamel", [(0.5 + r * math.cos(t), zc + r * math.sin(t), 0.012) for t in np.linspace(0, 2 * PI, 13)[:-1]], 0.010, (60, 60, 60), 0.5, 4, True)


def lettering(f, text, uc, z, h):
    w = h * 0.62 * len(text)
    sign(text, f.place(uc - w / 2, z, 0.0), h, w, "DIN Condensed Bold.ttf", (44, 46, 50), depth=0.002)


def back_and_roof():
    # the grey door with the name
    x0, x1, z0, z1 = M.BACK_DOOR
    f = Facet(BODY.P(rear(x1), 0, -0.05), BODY.P(rear(x0), 0, -0.05))
    reveal(BODY, (rear(x1), rear(x0), z0, z1), 0.06, M.WHITE)
    f.quad("Enamel", 0, f.L, z0, z1, 0, dirty((150, 156, 162), 0.1), 0.5)
    frame_(f, 0, f.L, z0, z1, 0, 0.045, 0.03, (132, 138, 144), 0.5)
    lettering(Facet(f.at(0, 0, 0.001), f.at(f.L, 0, 0.001)), "CAVALIER", f.L / 2, 1.62, 0.115)
    lettering(Facet(f.at(0, 0, 0.001), f.at(f.L, 0, 0.001)), "1320", f.L / 2, 1.45, 0.115)
    f.tube("Enamel", [(0.10, 0.82, 0.0), (0.10, 0.82, 0.06), (0.20, 0.82, 0.06)], 0.012, (196, 196, 192), 0.3, 6)
    box("Stone", (x0 - 0.15, D, SOLE), (x1 + 0.15, D + 0.35, z0), (168, 164, 156), 0.3, "xXYZ")
    b = lambda xa, xb, za, zb, out, c, kind="Enamel": box(kind, (xa, D, za), (xb, D + out, zb), c, 0.5, "xXYzZ")  # noqa: E731
    grey = (222, 224, 224)
    b(8.72, 9.40, 0.72, 1.98, 0.09, grey)                                   # the meter's board and dial
    f = Facet((9.24, D + 0.09), (8.88, D + 0.09))
    f.shape("Enamel", [circle(0.18, 1.40, 0.10, 18)], 0.09, (120, 130, 134), 0.2, back=0.0)
    for xa, xb in ((8.42, 8.72), (9.40, 9.70)):                             # bumper guards
        x = xa if xa < 9 else xb
        tube("Enamel", [(xb if xa < 9 else xa, D, 1.75), (xb if xa < 9 else xa, D + 0.36, 1.75), (x, D + 0.40, 1.72), (x, D + 0.40, 0.95), (xb if xa < 9 else xa, D + 0.36, 0.90), (xb if xa < 9 else xa, D, 0.90)], 0.03, (110, 114, 118), 0.5, 7)
        box("Enamel", (x - 0.032, D + 0.366, 1.20), (x + 0.032, D + 0.435, 1.40), (170, 50, 44), 0.5)
    b(10.24, 10.60, -0.10, 1.18, 0.12, grey)                                # a duct, a phone box, a notice
    b(11.98, 12.32, 1.02, 1.56, 0.13, (206, 208, 208))
    b(11.30, 11.76, 1.10, 1.42, 0.012, (238, 238, 234))
    f = Facet((11.76, D + 0.012), (11.30, D + 0.012))
    lettering(f, "NO TRESPASSING", 0.23, 1.33, 0.055)
    for k in range(5):
        f.quad("Enamel", 0.05, 0.41 - 0.04 * (k % 2), 1.14 + 0.032 * k, 1.152 + 0.032 * k, 0.001, (120, 120, 120), 0.6)
    for x, z in ((9.28, 6.9), (9.12, 6.4)):                                 # service conduits up to the weatherhead
        tube("Enamel", [(x, D + 0.06, 1.98), (x, D + 0.06, z - 0.1), (x, D + 0.09, z), (x, D + 0.20, z + 0.03)], 0.042, grey, 0.5, 8)
    clump_ = [(9.28 + RNG.uniform(-0.25, 0.25), D + 0.25 + RNG.uniform(-0.05, 0.15), 6.85 + RNG.uniform(-0.22, 0.15)) for _ in range(7)]
    tube("Enamel", clump_, 0.013, (30, 30, 32), 0.6, 5)
    # scars of the old outside stair
    for z in (2.95, 6.1, 9.25):
        pts = [(7.55, z), (6.55, z + 0.02), (6.05, z + 0.34), (5.0, z + 0.36)]
        for a, c in zip(pts[:-1], pts[1:]):
            tube("Stucco", [(a[0], D + 0.004, a[1]), (c[0], D + 0.004, c[1])], 0.028, (232, 234, 236), 0.2, 5)
    vents(rear(1.88), 11.55)
    vents(rear(10.89), 11.65)
    for y in M.VENTS:
        vents(north(y + 0.24), 11.44)
        vents(south(y + 1.2), 11.44)
    for s, z in ((north(M.DOWNPIPE), 12.2), (north(28.9), 12.2), (south(11.6), 12.2), (south(29.4), 12.2)):
        f = Facet(BODY.P(s - 0.5, 0), BODY.P(s + 0.5, 0))
        f.box("Enamel", 0.36, 0.64, z - 0.22, z, 0.0, 0.20, M.WHITE, 0.5, "olrTB")
        f.poly("Enamel", [(0.36, z - 0.22, 0.20), (0.64, z - 0.22, 0.20), (0.57, z - 0.38, 0.14), (0.43, z - 0.38, 0.14)], M.WHITE, 0.5, want=(0, -0.3, 1))
        for u0, u1, w in ((0.36, 0.43, -1), (0.64, 0.57, 1)):
            f.poly("Enamel", [(u0, z - 0.22, 0.0), (u0, z - 0.22, 0.20), (u1, z - 0.38, 0.14), (u1, z - 0.38, 0.0)], M.WHITE, 0.5, want=(w, -0.3, 0))
        f.tube("Enamel", [(0.5, z - 0.36, 0.075), (0.5, 0.15, 0.075), (0.5, 0.06, 0.18)], 0.055, M.WHITE, 0.5, 9)
        for zz in (2.0, 5.0, 8.0, 11.0):
            f.box("Enamel", 0.42, 0.58, zz, zz + 0.04, 0.0, 0.135, (232, 232, 228), 0.5)
    # the roof
    xa, xb, ya, yb = 0.22, W - 0.22, 0.25, D - 0.22
    nx, ny = 8, 24
    for i in range(nx):
        for j in range(ny):
            q = [(xa + (xb - xa) * p / nx, ya + (yb - ya) * r / ny) for p, r in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            G.poly("Stucco", [(*p, M.ROOF) for p in q], [dirty((212, 211, 206), 0.45 * mottle(p[0] * 0.6, p[1] * 0.6), (120, 116, 108)) for p in q], 0.25, want=Z)
    bulkhead(W - 5.5, 7.0, W - 1.2, 11.4, M.ROOF, 2.5, (240, 240, 236))
    f = Facet((W - 5.5, 7.0), (W - 1.2, 7.0))
    f.box("Enamel", 1.6, 2.5, M.ROOF + 0.02, M.ROOF + 2.05, 0, 0.03, (150, 154, 156), 0.5)
    for y in (21.5, 25.5):
        box("Stucco", (1.0, y, M.ROOF), (6.0, y + 0.45, M.ROOF + 0.55), (214, 212, 206), 0.2, "xXyYZ")
    for k, (x, y) in enumerate(((10.2, 27.0), (10.2, 29.0), (10.2, 31.0), (10.2, 33.0), (8.0, 31.0))):
        rooftop(x, y, M.ROOF, 1.1, 1.0, 0.95)
    for x, y in ((2.0, 14.0), (4.4, 16.5), (3.0, 30.0), (6.8, 34.0), (9.5, 17.0)):
        cyl("Enamel", x, y, 0.06, M.ROOF, M.ROOF + 0.45, (190, 190, 186), 0.5, sides=10)
        cyl("Enamel", x, y, 0.11, M.ROOF + 0.45, M.ROOF + 0.52, (170, 170, 168), 0.5, sides=10)
    x0, x1, zt = M.STAIR
    box("Stucco", (x0, D - 2.9, M.ROOF), (x1, D + 0.012, zt), (238, 241, 243), 0.14, "xXyY")
    G.poly("Stucco", [(x0, D + 0.012, 12.2), (x1, D + 0.012, 12.2), (x1, D + 0.012, zt), (x0, D + 0.012, zt)], [dirty((238, 241, 243), v) for v in (0.05, 0.05, 0.2, 0.2)], 0.14, want=(0, 1, 0))
    box("Stucco", (x0 - 0.05, D - 2.95, zt), (x1 + 0.05, D + 0.06, zt + 0.10), M.WHITE, 0.16)
    # flagpole and flag
    px, py, pz = M.POLE
    cyl("Enamel", px, py, 0.034, M.ROOF, pz, (226, 226, 222), 0.35, 0.022, 10)
    lathe("Bronze", (px, py), [(0.05 * math.sin(t), pz + 0.045 - 0.05 * math.cos(t)) for t in np.linspace(0, PI, 8)], (214, 172, 84), 0.3, 10)
    nu, nv = 16, 13
    ln, ht = 1.90, 1.20

    def cloth(u, v):
        """Hanging from its hoist in a light wind."""
        a = u / nu
        fold = 0.10 * math.sin(a * 8.5 + v * 0.22) * a ** 0.5
        return np.array([px + 0.03 + ln * a * 0.42, py - 0.05 - fold - 0.12 * a, pz - 0.10 - ht * v / nv * (1 - 0.12 * a) - ln * a * 0.80 * (0.55 + 0.45 * a)])
    for u in range(nu):
        for v in range(nv):
            q = [cloth(u, v + 1), cloth(u + 1, v + 1), cloth(u + 1, v), cloth(u, v)]
            blue = u < nu * 0.4 and v < 7
            c = (46, 52, 96) if blue else (178, 40, 48) if v % 2 == 0 else (236, 234, 228)
            nn = np.cross(q[1] - q[0], q[3] - q[0])
            nn = nn / np.linalg.norm(nn)
            nn = nn if nn[1] < 0 else -nn
            for s in (1, -1):
                G.poly("Fabric", [p + nn * 0.0015 * s for p in q], c, 0.5, want=nn * s)
            if blue and (u + v) % 2 == 0:
                m, e, g = sum(q) / 4, (q[1] - q[0]) * 0.22, (q[3] - q[0]) * 0.3
                for s in (1, -1):
                    G.poly("Fabric", [m - e + nn * 0.003 * s, m - g + nn * 0.003 * s, m + e + nn * 0.003 * s, m + g + nn * 0.003 * s], (236, 236, 232), 0.5, want=nn * s)


def model():
    for x0, x1, k in SIDES:
        side_bay(x0, x1, k)
    centre_bay()
    body_walls()
    top_course()
    awnings()
    for k, x in enumerate(M.FLOODS):
        floodlight(x, k in (0, 3))
    for x in M.SCONCES:
        sconce(x)
    plaque()
    doors()
    terrace()
    paving()
    cafe()
    palm()
    back_and_roof()
    n = G.count()
    print("TRIANGLES", sum(n.values()), n)


V = standard_views(W, H, D)
V["day"] = dict(eye=(-4.6, -17.0, 2.2), at=(6.9, 0.0, 5.7), fov=48)
V["front"] = dict(eye=(W / 2, -34.0, 5.4), at=(W / 2, 0, 6.6), fov=26)
V["street"] = dict(eye=(-4.2, -8.0, 1.75), at=(8.2, -0.6, 4.3), fov=62)
V["close"] = dict(eye=(7.6, -8.6, 1.70), at=(6.0, 0.0, 3.15), fov=50)
V["panels"] = dict(eye=(7.4, -7.5, 5.6), at=(6.6, 0.0, 6.3), fov=36)
V["name"] = dict(eye=(6.2, -7.5, 9.0), at=(6.2, 0.0, 11.4), fov=34)
V["left"] = dict(eye=(-11.0, -9.0, 6.0), at=(2.0, 12.0, 6.0), fov=52)
V["right"] = dict(eye=(26.0, 8.0, 16.0), at=(W, 17.0, 6.5), fov=62)
V["south"] = dict(eye=(-14.0, 14.0, 17.0), at=(0.0, 20.0, 6.5), fov=62)
V["back"] = dict(eye=(10.5, D + 5.2, 2.2), at=(5.6, D, 6.0), fov=98)
V["above"] = dict(eye=(20.0, -12.0, 27.0), at=(6.2, 14.0, 9.0), fov=50)
V["match"] = M.CAMERAS["A"]
V["match_doors"] = M.CAMERAS["A_doors"]
V["match_top"] = M.CAMERAS["A_top"]
V["match_f"] = M.CAMERAS["F"]
V["match_n"] = M.CAMERAS["N"]
run(model, V)
