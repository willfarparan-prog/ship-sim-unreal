"""The Congress Hotel, 1036 Ocean Drive, in Blender: sizes and sources are in congress.py.

  Tools/landmarks/bl.sh congress [--reuse] [--draft] [--audit] --render day front street close night night_street night_close match
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import congress as M  # noqa: E402
from deco_kit import *  # noqa: E402,F403
from deco_kit import G, RNG, deco, np, math, PI, Z, L, vn  # noqa: E402
from kit import offset_polyline  # noqa: E402

W, D, H, TOP, FL, ROOF, MID, OUT = M.W, M.D, M.H, M.TOP, M.FL, M.ROOF, M.MID, M.BAY_OUT
begin(M, seed=1036, wall=M.WALL, trim=M.WALL, frame=M.FRAME, glass=(146, 162, 166), lit=0.25, roof=(204, 188, 162), drips=(TOP, 9.95, 6.87))

BODY = Path.plan([(0, D), (0, 0), (W, 0), (W, D)])
south = lambda y: BODY.S(0, D - y)  # noqa: E731
front = lambda x: BODY.S(1, x)  # noqa: E731
north = lambda y: BODY.S(2, y)  # noqa: E731
rear = lambda x: BODY.S(3, W - x)  # noqa: E731
B0, B1 = M.BAY[0][0], M.BAY[-1][1]
BAYP = Path.plan([(B0, 0.02), (B0, -OUT), (B1, -OUT), (B1, 0.02)], closed=False)
bay = lambda x: BAYP.S(1, x - B0)  # noqa: E731
F0 = Facet((0, 0), (W, 0))              # the wings' plane: u = x
FB = Facet((0, -OUT), (W, -OUT))        # the bay's plane: u = x
WHITE, BLACK, STEEL, DARK = (243, 243, 241), (30, 30, 32), (178, 180, 182), (34, 33, 33)
V3 = lambda *q: np.array(q, float)  # noqa: E731
mirror = lambda x: 2 * MID - x  # noqa: E731


# --- Pieces ------------------------------------------------------------------------------------------------
def beam(p, q, w, h, colour, kind="Enamel", alpha=0.4, side=None):
    """A square bar from p to q, w across and h deep."""
    p, q = np.array(p, float), np.array(q, float)
    t = (q - p) / np.linalg.norm(q - p)
    s = np.array(side, float) if side is not None else (np.cross(t, Z) if abs(t[2]) < 0.95 else V3(1, 0, 0))
    s = s - t * (s @ t)
    s /= np.linalg.norm(s)
    u = np.cross(s, t)
    a = [p + s * w / 2 * i + u * h / 2 * j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    b = [v + (q - p) for v in a]
    for k in range(4):
        j = (k + 1) % 4
        G.poly(kind, [a[k], a[j], b[j], b[k]], colour, alpha, want=(a[k] + a[j]) / 2 - p)
    G.poly(kind, a, colour, alpha, want=-t)
    G.poly(kind, b, colour, alpha, want=t)


def louvre(f, u0, u1, z0, z1, d=0.0, colour=(214, 214, 210), out=0.03, n=None, deep=(52, 52, 52)):
    """A frame of slats over a dark hole."""
    f.quad("Enamel", u0, u1, z0, z1, d + 0.004, deep, 0.7)
    frame_(f, u0, u1, z0, z1, d, 0.035, out, colour, 0.5)
    for z, k in ((z0, "B"), (z1, "T")):
        f.box("Enamel", u0, u1, z, z, d, d + out, colour, 0.5, k)
    n = n or max(3, round((z1 - z0) / 0.045))
    for k in range(n):
        z = z0 + 0.035 + (z1 - z0 - 0.07) * (k + 0.2) / n
        h = (z1 - z0 - 0.07) / n * 0.68
        f.box("Enamel", u0 + 0.035, u1 - 0.035, z, z + h, d + 0.004, d + out * 0.75, colour, 0.5, "oTB")


def lightpanel(x0, y0, x1, y1, z, colour=(255, 232, 200)):
    G.poly("Neon", [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], colour, 0.5, want=-Z)


def inside(x0, y0, x1, y1, z0, z1, colour, floor=None, ceiling=None, skip="", kind="Stucco"):
    """The inner faces of a room. skip: the letters of box() for faces left open."""
    c = dirty(colour, 0.1)
    n = 5
    for f, p, q, w in (("y", (x0, y0), (x1, y0), (0, 1, 0)), ("Y", (x0, y1), (x1, y1), (0, -1, 0)), ("x", (x0, y0), (x0, y1), (1, 0, 0)), ("X", (x1, y0), (x1, y1), (-1, 0, 0))):
        if f in skip:
            continue
        for k in range(n):
            a, b = [(p[0] + (q[0] - p[0]) * t / n, p[1] + (q[1] - p[1]) * t / n) for t in (k, k + 1)]
            G.poly(kind, [(*a, z0), (*b, z0), (*b, z1), (*a, z1)], [c * 0.8, c * 0.8, c, c], 0.2, want=w)
    G.poly(kind, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], floor or (96, 86, 78), 0.2, want=Z)
    G.poly(kind, [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], ceiling or colour, 0.2, want=-Z)


def loft(kind, rings, colour, alpha=0.5, seg=10, yaw=0.0, caps=True):
    """A body through ellipses: rings [(x, y, z, rx, ry)] from the foot up, turned by yaw."""
    cy, sy = math.cos(yaw), math.sin(yaw)
    P = []
    for x, y, z, rx, ry in rings:
        P.append([V3(x + rx * math.cos(a) * cy - ry * math.sin(a) * sy, y + rx * math.cos(a) * sy + ry * math.sin(a) * cy, z) for a in np.linspace(0, 2 * PI, seg + 1)])
    for j in range(len(P) - 1):
        ca, cb = (V3(*rings[i][:3]) for i in (j, j + 1))
        for i in range(seg):
            q = [P[j][i], P[j][i + 1], P[j + 1][i + 1], P[j + 1][i]]
            ns = [v - c for v, c in zip(q, (ca, ca, cb, cb))]
            ns = [n / max(np.linalg.norm(n), 1e-9) for n in ns]
            G.poly(kind, q, colour, alpha, normals=ns, want=sum(ns))
    if caps:
        G.poly(kind, P[0][:-1], colour, alpha, want=-Z)
        G.poly(kind, P[-1][:-1], colour, alpha, want=Z)


def noise2(x, y):
    """Soft blotches, 0..1."""
    i, j = math.floor(x), math.floor(y)
    fx, fy = x - i, y - j
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    h = lambda a, b: vn(a * 37.0 + b * 101.0 + 13.0)  # noqa: E731
    return (h(i, j) * (1 - fx) + h(i + 1, j) * fx) * (1 - fy) + (h(i, j + 1) * (1 - fx) + h(i + 1, j + 1) * fx) * fy


def clipped(poly, x0, y0, x1, y1):
    """A convex plan polygon cut to a rectangle."""
    for ax, lim, s in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
        out = []
        for a, b in zip(poly, poly[1:] + poly[:1]):
            da, db = s * (a[ax] - lim), s * (b[ax] - lim)
            if da >= 0:
                out.append(a)
            if (da >= 0) != (db >= 0):
                t = da / (da - db)
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        poly = out
        if len(poly) < 3:
            return []
    return poly


# --- Windows ------------------------------------------------------------------------------------------------
STYLES = {}


def slats(f, a, b, z0, z1, d):
    """A closed blind of pale slats behind glass (as shiny as the glass before it)."""
    n = max(2, round((z1 - z0) / 0.05))
    for k in range(n):
        p, q = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
        c = tone((186, 194, 196), 0.015)
        f.poly("Enamel", [(a, p, d), (b, p, d), (b, q, d), (a, q, d)], [c * 0.78, c * 0.78, c * 1.05, c * 1.05], 0.10)


def lights4(f, z0, z1, panes, looks, lit, rows=4, d=0.0, frame=None, foot=0.07, head=0.07):
    """Broad pale posts with narrow steel lights between them, each `rows` panes high. panes: [(u0, u1)]; looks:
    one a light: a style of room(), "blind+" (slats), "open" (a hole: its leaf stands out), or (share, style, style)."""
    c = tone(frame or M.FRAME, 0.01, 0.004)
    lo, hi = z0 + foot, z1 - head
    edges = [0.0] + [q for p in panes for q in p] + [f.L]
    for k in range(0, len(edges), 2):
        a, b = edges[k], edges[k + 1]
        f.box("Enamel", a, b, z0, z1, d, d + 0.040, c, 0.42, "olr")
        if b - a > 0.09:                                                          # the leaves' meeting stiles stand on the post
            m = (a + b) / 2
            f.box("Enamel", m - 0.022, m + 0.022, z0, z1, d + 0.040, d + 0.062, c, 0.42, "olr")
            for u in (a + 0.012, b - 0.012):
                f.box("Enamel", u - 0.012, u + 0.012, lo, hi, d + 0.040, d + 0.050, c, 0.42, "olr")
    f.box("Enamel", 0, f.L, z0, lo, d, d + 0.044, c, 0.42, "oT")
    f.box("Enamel", 0, f.L, hi, z1, d, d + 0.044, c, 0.42, "oB")
    alpha = {s: room(lit, s) for s in ("dark", "curtain", "blind")}
    for (a, b), look in zip(panes, looks):
        if look == "open":
            f.quad("Enamel", a, b, lo, hi, d + 0.002, (44, 40, 40), 0.8)
            continue
        for r in range(1, rows):
            z = lo + (hi - lo) * r / rows
            f.box("Enamel", a, b, z - 0.010, z + 0.010, d, d + 0.026, c, 0.42, "oTB")
        if look == "half":
            pane(f, a, b, lo, hi, d + 0.006, alpha["dark"], tip=0.004)
            slats(f, a, b, hi - (hi - lo) * RNG.uniform(0.34, 0.52), hi, d + 0.008)
        elif look == "blind+":
            slats(f, a, b, lo, hi, d + 0.007)
        elif isinstance(look, tuple):
            m = a + (b - a) * look[0]
            for u0, u1, s in ((a, m, look[1]), (m, b, look[2])):
                pane(f, u0, u1, lo, hi, d + 0.007, alpha[s], tip=0.004)
        else:
            pane(f, a, b, lo, hi, d + 0.007, alpha[look], tip=0.005)


def leaf(p, q, z0, z1, rows=4, colour=None):
    """An open casement leaf from its hinge p to its edge q (plan points): bars with glass between, both sides."""
    c = tone(colour or (214, 214, 206), 0.02, 0.004)
    for a, b in ((p, q), (q, p)):
        f = Facet(a, b)
        frame_(f, 0, f.L, z0, z1, 0.0, 0.035, 0.014, c)
        for r in range(1, rows):
            z = z0 + (z1 - z0) * r / rows
            f.box("Enamel", 0.035, f.L - 0.035, z - 0.009, z + 0.009, 0.0, 0.010, c, 0.42, "oTB")
        pane(f, 0.035, f.L - 0.035, z0 + 0.035, z1 - 0.035, 0.002, room(False, "dark"), (150, 166, 170), tip=0.01)
    f = Facet(p, q)
    f.box("Enamel", 0, f.L, z0, z1, -0.014, 0.014, c, 0.42, "lrTB")


# the wide lights, measured on the right wing (u along the front from its first jamb; y on the side)
FRONT_PANES = ((0.089, 0.433), (0.600, 0.950), (1.083, 1.339), (1.455, 1.816), (1.955, 2.314))
SIDE_PANES = ((0.08, 0.33), (0.43, 0.73), (0.87, 1.14), (1.24, 1.44))


def corner_window(right, z0, z1, looks, side_looks, lit, opened=()):
    """Five lights to the street, a white corner post, four round the corner."""
    e = 0.10
    if right:
        h = (front(M.WING_X[1]), north(M.SIDE), z0, z1)
        a, b = Facet((M.WING_X[1], e), (W - e, e)), Facet((W - e, e), (W - e, M.SIDE))
        pa, pb = FRONT_PANES, SIDE_PANES
    else:
        h = (south(M.SIDE), front(M.WING_X[0]), z0, z1)
        a, b = Facet((e, e), (M.WING_X[0], e)), Facet((e, M.SIDE), (e, e))
        k = a.L
        pa = tuple((k - q, k - p) for p, q in reversed(FRONT_PANES))
        pb = tuple((b.L - q, b.L - p) for p, q in reversed(SIDE_PANES))
    reveal(BODY, h, e)
    lights4(a, z0, z1, pa, looks, lit)
    lights4(b, z0, z1, pb, side_looks, lit)
    x = W - e if right else e
    box("Enamel", (x - 0.075, e - 0.045, z0), (x + 0.075, e + 0.075, z1), tone(WHITE, 0.01), 0.45, "xXyY")            # the corner post
    for k, turn in opened:                                                       # leaves standing out: light k, how far (degrees)
        u0, u1 = pa[k]
        t = math.radians(turn)
        p = a.at(u0 - 0.02, 0, 0.05)
        ln = u1 - u0 + 0.05
        q = p + a.T * ln * math.cos(t) + a.N * ln * math.sin(t)
        leaf(p[:2], q[:2], z0 + 0.05, z1 - 0.05)


def bay_window(k, i, looks, lit, opened=None):
    """A pair of lights in the bay, set 15 cm back."""
    x0, x1 = M.BAY_WIN[k]
    z0, z1 = M.BAY_Z[i]
    e = 0.13
    h = (bay(x0), bay(x1), z0, z1)
    reveal(BAYP, h, e, (226, 224, 218))
    f = Facet((x0, -OUT + e), (x1, -OUT + e))
    p = ((0.085, 0.395), (f.L - 0.395, f.L - 0.085))
    lights4(f, z0, z1, p, looks, lit, foot=0.05, head=0.055)
    if opened is not None:
        a = f.at(0.05, 0, 0.05)
        t = math.radians(opened)
        q = a + f.T * 0.36 * math.cos(t) + f.N * 0.36 * math.sin(t)
        leaf(a[:2], q[:2], z0 + 0.05, z1 - 0.05)


# --- Walls ------------------------------------------------------------------------------------------------------
def walls():
    r, l_ = M.WING_X[1], M.WING_X[0]
    holes = [(front(r), north(M.SIDE), *z) for z in M.WING_Z] + [(south(M.SIDE), front(l_), *z) for z in M.WING_Z]
    s0, _, s1 = M.SHOP_Z
    holes += [(front(r + 0.03), north(M.SIDE), s0, s1), (south(M.SIDE), front(l_ + 0.06), s0, s1)]
    small, back_ = [], []
    for y0, y1, z0, z1 in M.NORTH:                                                          # measured from N
        small.append((north(y0), north(y1), z0, z1, 2))
    y0, y1, z0, _, z1 = M.NORTH_DOOR
    holes.append((north(y0), north(y1), z0, z1))
    for z0, z1 in ((5.45, 6.75), (8.50, 9.80)):                                             # est, after the same pattern
        for y in (9.6, 14.0, 18.6, 23.4, 28.2, 32.6):
            small.append((north(y), north(y + 1.25), z0, z1, 3))
        for y in (12.2, 16.8, 21.6, 26.4, 31.0):
            small.append((north(y), north(y + 0.5), z0 + 0.45, z1, 1))
        for y in (3.4, 7.8, 12.6, 17.4, 22.2, 27.0, 31.8):
            small.append((south(y + 1.25), south(y), z0, z1, 3))
        for y in (5.6, 10.4, 15.2, 20.0, 24.8, 29.6):
            small.append((south(y + 0.5), south(y), z0 + 0.45, z1, 1))
        for x0, x1 in ((0.75, 2.30), (9.55, 11.15)):                                        # the alley (A)
            back_.append((rear(x1), rear(x0), z0, z1, 4))
        back_.append((rear(7.95), rear(7.30), z0 - 1.1, z1 - 0.5, 2))
        back_.append((rear(6.65), rear(5.55), z0 + 0.6, z1 - 0.25, 3))
    for y in (13.0, 20.0, 29.0):
        small.append((north(y), north(y + 1.1), 1.75, 2.75, 2))
        small.append((south(y + 1.9), south(y + 0.8), 1.75, 2.75, 2))
    back_.append((rear(2.30), rear(0.75), 2.85, 3.85, 4))
    back_.append((rear(11.15), rear(9.55), 1.55, 2.85, 4))
    doors = [(rear(2.05), rear(1.10), 0.05, 2.15), (rear(8.75), rear(7.80), 0.05, 2.15), (north(24.6), north(25.5), 0.05, 2.15), (south(9.7), south(8.8), 0.05, 2.15)]
    holes += [w[:4] for w in small + back_] + doors
    f0, f1 = south(8.0), north(8.0)
    scored = []                                                                            # thin level lines cut beside the bay
    for a, b in ((l_ + 0.10, B0 - 0.06), (B1 + 0.10, r - 0.09)):
        for zs in ((5.62, 5.94, 6.27, 6.58), (8.64, 8.97, 9.30, 9.62)):
            scored += [(front(a), front(b), z - 0.005, z + 0.005, (222, 222, 220)) for z in zs]
    wall(BODY, f0, front(B0), 0, TOP, holes, paint=scored)
    wall(BODY, front(B1), f1, 0, TOP, holes, paint=scored)
    wall(BODY, f1, BODY.length, 0, TOP, holes, step=(1.0, 0.8))
    wall(BODY, 0, f0, 0, TOP, holes, step=(1.0, 0.8))
    strip(BODY, 0, BODY.length, -0.35, 0.001, 0.0, "Stucco", dirty(M.WALL, 0.3), 0.3)
    for w in small + back_:
        looks = RNG.choice([["dark"], ["curtain"], ["curtain"], ["blind+"], [(0.5, "curtain", "dark")]])
        reveal(BODY, w[:4], 0.10)
        f = BODY.facet(w[0], w[1], -0.10)
        n = w[4]
        post, edge = 0.09, 0.06
        q = (f.L - 2 * edge - post * (n - 1)) / n
        lights4(f, w[2], w[3], tuple((edge + (q + post) * k, edge + (q + post) * k + q) for k in range(n)), looks * n, None, rows=max(2, round((w[3] - w[2]) / 0.33)), foot=0.05, head=0.05)
        sill(BODY, w[0], w[1], w[2], 0.035, 0.05, 0.09, M.WALL, 0.03)
    for h in doors:                                                                       # white steel doors with a small hood
        reveal(BODY, h, 0.10)
        f = BODY.facet(h[0], h[1], -0.10)
        c = tone((232, 232, 228), 0.02)
        frame_(f, 0, f.L, h[2], h[3], 0, 0.05, 0.05, c, 0.5)
        f.quad("Enamel", 0.05, f.L - 0.05, h[2], h[3] - 0.05, 0.006, c, 0.5)
        f.box("Enamel", f.L - 0.17, f.L - 0.13, h[2] + 0.92, h[2] + 1.06, 0.006, 0.05, STEEL, 0.3)
        box_s(BODY, h[0] - 0.12, h[1] + 0.12, h[3] + 0.10, h[3] + 0.17, 0, 0.42, "Stucco", dirty(M.WALL, 0.08), 0.12)
    windows()


def windows():
    """The street's windows: every light its own curtain, blind or dark."""
    z = M.WING_Z
    corner_window(True, *z[0], [(0.62, "curtain", "dark"), "dark", (0.42, "curtain", "dark"), "dark", (0.45, "dark", "curtain")], ["dark", (0.5, "dark", "curtain"), "dark", "dark"], False)
    corner_window(True, *z[1], ["half", "half", (0.3, "curtain", "dark"), "half", "blind+"], ["curtain", "half", "half", "curtain"], True)
    corner_window(False, *z[0], ["dark", "dark", (0.5, "dark", "curtain"), "dark", "dark"], ["dark", "curtain", "dark", "dark"], False)
    corner_window(False, *z[1], ["dark", "open", "curtain", "open", "dark"], ["dark", "dark", "curtain", "dark"], False, ((1, 62), (3, 78)))
    bay_window(0, 0, ["dark", "dark"], False)
    bay_window(1, 0, ["dark", (0.35, "dark", "curtain")], False)
    bay_window(0, 1, ["open", "dark"], False, 74)
    bay_window(1, 1, ["half", "half"], True)
    f = Facet((M.WING_X[1], 0.10), (W - 0.10, 0.10))                                     # a printed notice in the second floor's window
    f.box("Enamel", 0.17, 0.40, 5.64, 5.99, 0.012, 0.016, (240, 240, 238), 0.4, "olrTB")
    for i in range(6):
        for j in range(6):
            if RNG.random() < 0.55:
                f.quad("Enamel", 0.215 + 0.023 * i, 0.236 + 0.023 * i, 5.67 + 0.023 * j, 5.691 + 0.023 * j, 0.018, (60, 62, 66), 0.4)
    sign("SCAN ME", f.place(0.195, 5.87, 0.017), 0.055, 0.17, "Arial Bold.ttf", face=(70, 72, 76), depth=0.002)


def eyebrows():
    """Six ledges with round corners: white under and over, a periwinkle edge."""
    q = M.LEDGE
    for z0 in M.LEDGES:
        z1 = z0 + q["thick"]
        for pts in ([(0, q["back"]), (-q["side"], q["back"], 0.50), (-q["side"], -q["out"], 0.55), (q["left"], -q["out"], 0.52), (q["left"], 0), (0, 0)],
                    [(q["right"], 0), (q["right"], -q["out"], 0.52), (W + q["side"], -q["out"], 0.55), (W + q["side"], q["back"], 0.50), (W, q["back"]), (W, 0)]):
            P = Path.plan(pts)
            e = 0.012
            wall_ = dirty(M.WALL, 0.05)
            band(P, 0, P.length, [(-e, z0), (0, z0 + e), (0, z0 + 0.024)], wall_)
            for i, a, b in P.spans(0, P.length, flat=0.35, curve=9.0):                      # the blue edge, sun-bleached in places
                na, nb = P.N(a, i), P.N(b, i)
                cs = [dirty(M.STRIPE, 0.10 * vn(s * 1.7 + z0 * 3) + 0.10 * streak(s * 1.3 + z0), (224, 232, 240)) for s in (a, b, b, a)]
                G.poly("Stucco", [P.P(a, z0 + 0.024, 0, i), P.P(b, z0 + 0.024, 0, i), P.P(b, z1 - e, 0, i), P.P(a, z1 - e, 0, i)], cs, 0.12, normals=[na, nb, nb, na], want=na + nb)
            band(P, 0, P.length, [(0, z1 - e), (-e, z1)], M.STRIPE)
            deck(P.outline(-e), z1, dirty(M.WALL, 0.22), "Stucco", 0.2)
            deck(P.outline(-e), z0, lambda x, y, z: dirty(M.WALL, 0.03 + 0.10 * noise2(x * 1.6, y * 2.1)), "Stucco", 0.12, down=True)


# --- The bay --------------------------------------------------------------------------------------------------------
def bands():
    """The pale blue sunk lines: three upright between the floors, three nested angles over the top windows."""
    out = []
    lo, hi = M.BAY_Z[0][1], M.BAY_Z[1][0]
    top = M.BAY_Z[1][1]
    for k, (x, z) in enumerate(((6.877, 11.25), (7.206, 10.91), (7.543, 10.56))):
        w = 0.075
        for a, b, c, d in ((x, x + w, lo + 0.02, hi - 0.03), (x, x + w, top + 0.02, z - w), (x, 7.72, z - w, z)):
            out += [(a, b, c, d), (mirror(b), mirror(a), c, d)]
    return out


def bay_wall():
    lines_ = [(bay(a), bay(b), c, d) for a, b, c, d in bands()]
    wins = [(bay(a), bay(b), c, d) for a, b in M.BAY_WIN for c, d in M.BAY_Z]
    r = M.DOOR["recess"]
    door = (bay(r[0]), bay(r[1]), 0, 3.60)
    foot = M.BAY[0][2]
    scored = [(bay(x) - 0.007, bay(x) + 0.007, 4.0, foot, (214, 214, 212)) for x in (M.BAY[0][1], M.BAY[-1][0])]                # the joint inside each edge
    wall(BAYP, 0, BAYP.length, 0, foot, lines_ + wins + [door], paint=scored, drips=(12.6, 3.2))
    for h in lines_:                                                                     # 2.5 cm deep, painted
        i, d = 1, 0.025
        c = dirty(M.PALE, 0.05)
        f = BAYP.facet(h[0], h[1], -d)
        f.quad("Stucco", 0, f.L, h[2], h[3], 0, c, 0.12)
        f.box("Stucco", 0, 0, h[2], h[3], 0, d, dirty(M.WALL, 0.06), 0.12, "r")
        f.box("Stucco", f.L, f.L, h[2], h[3], 0, d, dirty(M.WALL, 0.06), 0.12, "l")
        f.box("Stucco", 0, f.L, h[3], h[3], 0, d, dirty(M.WALL, 0.10), 0.12, "B")
        f.box("Stucco", 0, f.L, h[2], h[2], 0, d, dirty(M.WALL, 0.14), 0.12, "T")
        del i
    # the steps of its top, each a block 0.5 m thick
    steps_ = list(M.BAY[:3]) + list(M.CAP) + list(M.BAY[3:])
    cut = [(6.877, 7.72, 0, 0)]
    del cut
    for k, (a, b, z) in enumerate(steps_):
        y0 = -OUT
        for q0, q1 in ((foot, z),):
            if q1 - q0 > 0.01:
                n = max(1, round((b - a) / 0.35))
                for j in range(n):
                    u0, u1 = a + (b - a) * j / n, a + (b - a) * (j + 1) / n
                    cs = [weather(M.WALL, u, zz, False, (12.6, 13.2)) for u, zz in ((u0, q0), (u1, q0), (u1, q1), (u0, q1))]
                    G.poly("Stucco", [(u0, y0, q0), (u1, y0, q0), (u1, y0, q1), (u0, y0, q1)], cs, 0.12, want=(0, -1, 0))
        yb = 0.42
        G.poly("Stucco", [(a, yb, ROOF - 0.05), (b, yb, ROOF - 0.05), (b, yb, z), (a, yb, z)], dirty(M.WALL, 0.2), 0.2, want=(0, 1, 0))
        G.poly("Stucco", [(a, y0, z), (b, y0, z), (b, yb, z), (a, yb, z)], dirty(M.WALL, 0.16), 0.2, want=Z)
        for x, s, j in ((a, -1, k - 1), (b, 1, k + 1)):
            low = steps_[j][2] if 0 <= j < len(steps_) else ROOF
            if low < z:
                G.poly("Stucco", [(x, y0, low), (x, yb, low), (x, yb, z), (x, y0, z)], dirty(M.WALL, 0.08), 0.14, want=(s, 0, 0))
    for x, s in ((B0, -1), (B1, 1)):                                                     # its sides over the wings
        G.poly("Stucco", [(x, 0.0, ROOF), (x, 0.42, ROOF), (x, 0.42, foot), (x, 0.0, foot)], dirty(M.WALL, 0.1), 0.14, want=(s, 0, 0))
    fountains()


def fountains():
    """The cast plumes at the bay's upper corners, and the flutes that run down from them."""
    def leafy(X, Y):
        n = np.vectorize(noise2)
        h = (1 - np.abs(2 * n(X * 4.3 + 3.0, Y * 8.7) - 1)) ** 2 * 0.7 + 0.5 * n(X * 9.1, Y * 17.0 + 5.0)
        e = np.minimum(np.minimum(X, 1 - X) * 7, np.minimum(Y, 1 - Y) * 14).clip(0, 1)
        return (0.004 + 0.012 * h) * e
    z0, z1 = 11.20, 12.10
    h = z1 - z0
    white = dirty(M.WALL, 0.02)
    for x0, x1, flip in ((7.753, 8.638, False), (mirror(8.638), mirror(7.753), True)):
        c = x0 + 0.375 if not flip else x1 - 0.375
        for s in (-1, 1):
            q = lambda pts: [(c + s * u, z0 + z) for u, z in pts]  # noqa: E731, B023
            wide = (s > 0) != flip
            e = 0.475 if wide else 0.345
            u0, u1 = sorted((c + s * 0.12, c + s * (e - 0.03)))
            FB.relief("Stucco", u0, u1, z0 + 0.03, z0 + 0.60, leafy, 22, 40, M.WALL, 0.001, 0.12)                      # leaves in the fields
            strap(FB, q([(0.095, 0.0), (0.095, 0.62)]), 0.018, 0.012, white, alpha=0.12)
            for r, w, d in ((0.0, 0.030, 0.030), (0.052, 0.024, 0.026), (0.10, 0.020, 0.022)):                         # plumes, one inside the other
                k = 1 - r / (e * 0.95)
                pts = [(0.022, 0.02), (0.024, 0.42 - r), (0.045, 0.60 - r * 0.9), (0.10, 0.76 - r * 0.9), (0.10 + 0.40 * (e - 0.1) * k, 0.835 - r), (0.10 + 0.78 * (e - 0.1) * k, 0.80 - r), (0.10 + 0.97 * (e - 0.1) * k, 0.70 - r)]
                strap(FB, q(smooth(pts if r == 0 else pts[2:])), w, d, white, alpha=0.12)
            strap(FB, q(coil(0.10 + 0.70 * (e - 0.1), 0.655, 0.05, 60, -1.3 * s * s, 0.012)), 0.020, 0.026, white, alpha=0.12)
            strap(FB, q(coil(0.17, 0.075, 0.045, 200, -1.1, 0.012)), 0.018, 0.022, white, alpha=0.12)
        for z in (0.24, 0.40):
            strap(FB, [(c - 0.06, z0 + z), (c, z0 + z + 0.018), (c + 0.06, z0 + z)], 0.022, 0.036, white, alpha=0.12)
        out0, out1 = (x1 - 0.33, x1 - 0.004) if not flip else (x0 + 0.004, x0 + 0.33)
        FB.box("Stucco", out0, out1, 4.13, z0 + 0.02, 0, 0.018, dirty(M.WALL, 0.03), 0.12, "lr")                      # the outer strip stands 2 cm proud under it
        n = 14
        for k in range(n):
            a, b = 4.13 + (z0 + 0.02 - 4.13) * k / n, 4.13 + (z0 + 0.02 - 4.13) * (k + 1) / n
            FB.poly("Stucco", [(out0, a, 0.018), (out1, a, 0.018), (out1, b, 0.018), (out0, b, 0.018)], [weather(M.WALL, u, z, False, (11.2,)) for u, z in ((out0, a), (out1, a), (out1, b), (out0, b))], 0.12)
        FB.box("Stucco", out0, out1, z0 + 0.02, z0 + 0.035, 0, 0.030, dirty(M.WALL, 0.05), 0.12, "olrTB")
        for k in range(3):                                                                # three reeds
            u = (x0 + 0.30 + 0.085 * k) if not flip else (x1 - 0.30 - 0.085 * k)
            FB.tube("Stucco", [(u, 4.13, 0.0), (u, z0 + 0.02, 0.0)], 0.013, dirty(M.WALL, 0.03), 0.12, 6)


# --- CONGRESS and HOTEL -------------------------------------------------------------------------------------------------
def arc_(cx, cz, rx, rz, a0, a1, n=14):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cz + rz * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


SOLID = {                                                                                  # the hotel's cut-out letters, in a box 1 by 1, anticlockwise
    "C": arc_(0.5, 0.5, 0.5, 0.5, 40, 322, 26) + [(0.60, 0.56)],
    "O": arc_(0.5, 0.5, 0.5, 0.5, 0, 360, 30)[:-1],
    "N": [(0, 0), (0.27, 0.37), (1, 0), (1, 1), (0.75, 0.66), (0, 1)],
    "G": arc_(0.5, 0.5, 0.5, 0.5, 47, 366, 28) + [(0.58, 0.545)],
    "R": [(0, 0), (1, 0), (0.74, 0.43)] + arc_(0.62, 0.70, 0.38, 0.30, -48, 90, 10) + [(0, 1)],
    "E": [(0, 0), (1, 0), (0.66, 0.235), (0.99, 0.49), (0.66, 0.74), (1, 1), (0, 1)],
    "S": arc_(0.53, 0.73, 0.41, 0.27, -22, 212, 18) + [(0.30, 0.52), (0.04, 0.47)] + arc_(0.47, 0.30, 0.46, 0.30, 158, 390, 18) + [(0.72, 0.555)],
    "H": [(0, 0), (0.44, 0), (0.44, 0.35), (0.56, 0.35), (0.56, 0), (1, 0), (1, 1), (0.56, 1), (0.56, 0.62), (0.44, 0.62), (0.44, 1), (0, 1)],
    "T": [(0.25, 0), (0.75, 0), (0.75, 0.69), (1, 0.69), (1, 1), (0, 1), (0, 0.69), (0.25, 0.69)],
    "L": [(0, 0), (1, 0), (1, 0.36), (0.56, 0.36), (0.56, 1), (0, 1)]}


def cutout(f, ch, u0, u1, z0, h, d0, d1):
    """A slate letter standing off the wall on pins, its edges a shade paler."""
    pts = [(u0 + (u1 - u0) * a, z0 + h * b) for a, b in SOLID[ch]]
    face = lambda u, z, *_: dirty(M.LETTER, 0.10 * noise2(u * 5 + z0, z * 5) + 0.05 * (z - z0) / h, (120, 128, 140))  # noqa: E731
    f.shape("Enamel", [pts], d1, face, 0.45)
    c = L(M.LETTER_SIDE)
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    s = 1 if area > 0 else -1
    for a, b in zip(pts, pts[1:] + pts[:1]):
        f.poly("Enamel", [(*a, d0), (*b, d0), (*b, d1), (*a, d1)], c, 0.5, want=((b[1] - a[1]) * s, (a[0] - b[0]) * s, 0))
    g = Facet(f.at(f.L, 0, 0)[:2], f.at(0, 0, 0)[:2])
    g.shape("Enamel", [[(f.L - u, z) for u, z in pts]], -d0, c, 0.6)
    for a, b in ((0.3, 0.2), (0.3, 0.8)):                                                  # its pins
        f.tube("Enamel", [(u0 + (u1 - u0) * a, z0 + h * b, 0.0), (u0 + (u1 - u0) * a, z0 + h * b, d0 + 0.005)], 0.010, (90, 90, 90), 0.5, 5)


FINP = Path.plan([M.FIN["left"], M.FIN["prow"], M.FIN["right"]], closed=False, arris=0.012)


def fin():
    """The prow over the canopy: CONGRESS down both its faces."""
    z0, z1 = M.CANOPY["z1"] - 0.02, M.FIN["top"]
    n = FINP.length
    faint = (216, 217, 216)
    k = FINP.S(1, 0)
    paint = [(s - 0.006, s + 0.006, z0, z1, faint) for s in (0.055, k - 0.055, k + 0.055, n - 0.055)]
    wall(FINP, 0, n, z0, z1, paint=paint, foot=False, drips=(12.62, 9.8, 7.4))
    deck([M.FIN["left"], M.FIN["prow"], M.FIN["right"]], z1, dirty(M.WALL, 0.18), "Stucco", 0.2)
    ln = math.dist(M.FIN["left"], M.FIN["prow"])
    a, b = Facet(M.FIN["left"], M.FIN["prow"]), Facet(M.FIN["prow"], M.FIN["right"])
    w = M.WORD
    s0, s1 = w["s"]
    for i, ch in enumerate("CONGRESS"):
        z = w["z0"] + w["pitch"] * (7 - i)
        cutout(b, ch, s0, s1, z, w["h"], *w["d"])
        cutout(a, ch, ln - s1, ln - s0, z, w["h"], *w["d"])


def canopy_path():
    q = M.CANOPY
    r, cy, rc = q["r"], q["front"] + q["r"], 0.30
    dx = 2.42
    th = math.degrees(math.asin(dx / r))
    ex, ey = r * math.sin(math.radians(th)), cy - r * math.cos(math.radians(th))
    cxr, cyr = MID + ex - rc * math.sin(math.radians(th)), ey + rc * math.cos(math.radians(th))
    cxl = 2 * MID - cxr
    P = Path()
    P.closed = False
    P.line((cxl - rc, -OUT + 0.01), (cxl - rc, cyr))
    P.arc((cxl, cyr), rc, -90, -th)
    P.arc((MID, cy), r, -th, th)
    P.arc((cxr, cyr), rc, th, 90)
    P.line((cxr + rc, cyr), (cxr + rc, -OUT + 0.01))
    return P


CANP = canopy_path()
SOFFIT = 0.30


def canopy():
    """HOTEL's bowed fascia: a shallow white drum with a flat soffit; peeling at its right end."""
    q = M.CANOPY
    z0, z1, n = q["z0"], q["z1"], CANP.length
    wall(CANP, 0, n, z0, z1, foot=False, drips=(z1,), step=(0.22, 0.24))
    band(CANP, 0, n, [(-0.10, z0), (0.012, z0), (0.012, z0 + 0.016), (-0.03, z0 + 0.022)], M.WALL, caps=False)
    strip(CANP, 0, n, z0, z0 + SOFFIT, -0.10, "Stucco", dirty(M.WALL, 0.06), 0.12, out=False)
    band(CANP, 0, n, [(-0.03, z1 - 0.014), (0.010, z1 - 0.010), (0.010, z1), (-0.05, z1 + 0.002)], M.WALL, caps=False)
    o = CANP.outline(-0.012)
    deck(CANP.outline(-0.10), z0 + SOFFIT, lambda x, y, z: dirty(M.WALL, 0.05 + 0.13 * noise2(x * 1.9, y * 2.3)), "Stucco", 0.12, down=True)
    deck(o, z1, dirty(M.WALL, 0.2), "Stucco", 0.2)
    for s0, s1, k in ((n - 0.95, n - 0.12, 15), (0.10, 0.60, 6)):                          # patches where the paint has gone
        for _ in range(k):
            s, z, r = RNG.uniform(s0, s1), RNG.uniform(z0 + 0.05, z1 - 0.08), RNG.uniform(0.05, 0.17)
            i = CANP.seg(s)
            m = RNG.randint(6, 9)
            pts = [CANP.P(min(n, max(0, s + r * RNG.uniform(0.6, 1.2) * math.cos(a))), min(z1 - 0.03, max(z0 + 0.03, z + r * 1.3 * RNG.uniform(0.6, 1.2) * math.sin(a))), 0.0025 + 0.0004 * RNG.random()) for a in np.linspace(0, 2 * PI, m + 1)[:-1]]
            c = tone((234, 236, 234), 0.008)
            mid = sum(pts) / m
            for a, b in zip(pts, pts[1:] + pts[:1]):
                G.poly("Stucco", [mid, a, b], c, 0.2, want=CANP.N(s, i))
    e = CANP.P(n - 0.16, 0, 0.02)                                                           # the drain pipe at its right end
    tube("Enamel", [(e[0], e[1] + 0.30, z1 - 0.10), (e[0] + 0.02, e[1] + 0.05, z1 - 0.12), (e[0] + 0.03, e[1], z1 - 0.20), (e[0] + 0.03, e[1], z0 + 0.10), (e[0] + 0.02, e[1] + 0.02, z0 - 0.02)], 0.016, (222, 222, 220), 0.45, 7)
    zc, h = M.HOTEL_Z[0], M.HOTEL_Z[1] - M.HOTEL_Z[0]
    cy, r = q["front"] + q["r"], q["r"]
    at = lambda x: (x, cy - math.sqrt(r * r - (x - MID) ** 2))  # noqa: E731
    for ch, x0, x1 in M.HOTEL:
        a, b = np.array(at(x0)), np.array(at(x1))
        f = Facet(a, b)
        sag = r - math.sqrt(r * r - (f.L / 2) ** 2)
        cutout(f, ch, 0, f.L, zc, h, sag + 0.012, sag + 0.062)
    for x in (4.578, mirror(4.578)):                                                        # the two floods on short posts, looking back at the fin
        s = 1 if x < MID else -1
        y = -0.72
        for dx in (-0.09, 0.09):
            tube("Enamel", [(x + dx, y + 0.02, z1), (x + dx, y + 0.02, 4.70)], 0.009, (236, 236, 232), 0.45, 5)
        rbox("Enamel", (x - 0.15, y - 0.12, 4.68), (x + 0.15, y + 0.06, 4.92), (236, 234, 228), 0.45, 0.012, True)
        G.poly("Neon", [(x - 0.11, y + 0.062, 4.72), (x + 0.11, y + 0.062, 4.72), (x + 0.11, y + 0.062, 4.88), (x - 0.11, y + 0.062, 4.88)], (150, 158, 255), 0.5, want=(0, 1, 0))
        tube("Enamel", [(x - 0.15, y - 0.02, 4.84), (x - 0.02 * s, y - 0.12, 4.93), (x + 0.15, y - 0.02, 4.84)], 0.007, (120, 118, 112), 0.5, 5)
        tube("Enamel", [(x + 0.1 * s, y, z1 + 0.012), (x + 0.4 * s, y + 0.1, z1 + 0.012), (x + 0.6 * s, y + 0.5, z1 + 0.012)], 0.008, (70, 70, 72), 0.6, 5)
    for x in (4.362, mirror(4.362)):                                                        # lamps under it: a black box, a flat glass shade
        s = 1 if x < MID else -1
        FB.box("Enamel", x - 0.045, x + 0.045, 2.94, 3.09, 0, 0.09, BLACK, 0.4)
        beam(FB.at(x, 3.03, 0.05), FB.at(x - 0.02, 3.03, 0.20), 0.03, 0.02, BLACK)
        lathe("Enamel", tuple(FB.at(x - 0.02 * s, 0, 0.20)[:2]), [(0.0, 3.015), (0.15, 3.015), (0.155, 3.025), (0.15, 3.035), (0.0, 3.045)], (60, 60, 62), 0.35, 16)
        c = FB.at(x - 0.02 * s, 0, 0.20)
        G.poly("Neon", [(c[0] + 0.11 * math.cos(t), c[1] + 0.11 * math.sin(t), 3.012) for t in np.linspace(0, 2 * PI, 13)[:-1]], (255, 236, 206), 0.5, want=-Z)


# --- The cast panels beside the door ----------------------------------------------------------------------------------------
def strap(f, pts, w, d, colour, closed=False, alpha=0.14, taper=False):
    """A cast ribbon along pts [(u, z)], w wide, standing d proud, its edges bevelled."""
    pts = [p for k, p in enumerate(pts) if k == 0 or math.dist(p, pts[k - 1]) > 1e-4]
    if closed:
        pts = pts + [pts[0], pts[1]]
    n = len(pts)
    ks = [1.0] * n if not taper else [1.0 - 0.45 * k / (n - 1) for k in range(n)]
    nr = []
    for k in range(n):
        a, b = np.array(pts[max(0, k - 1)]), np.array(pts[min(n - 1, k + 1)])
        t = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        nr.append(np.array([-t[1], t[0]]))
    rows = ((0.5, 0.0), (0.40, d), (-0.40, d), (-0.5, 0.0))
    P = [[(*(np.array(p) + m * w * k * r), h) for r, h in rows] for p, m, k in zip(pts, nr, ks)]
    c = dirty(colour, 0.03)
    for k in range(n - 1 - (1 if closed else 0)):
        m = nr[k] + nr[k + 1]
        for j, way in ((0, (m[0], m[1], 0.4)), (1, (0, 0, 1)), (2, (-m[0], -m[1], 0.4))):
            f.poly("Stucco", [P[k][j], P[k + 1][j], P[k + 1][j + 1], P[k][j + 1]], c if j == 1 else dirty(colour, 0.12), alpha, want=way)
    if not closed:
        for k, s in ((0, -1), (n - 1, 1)):
            t = np.array(pts[min(k + 1, n - 1)]) - np.array(pts[max(k - 1, 0)])
            f.poly("Stucco", P[k], dirty(colour, 0.12), alpha, want=(t[0] * s, t[1] * s, 0.1))


def dome(f, u, z, r, d, colour, n=14, rz=None):
    """A flat boss."""
    rz = rz or r
    ring = lambda k, h: [(u + r * k * math.cos(t), z + rz * k * math.sin(t), h) for t in np.linspace(0, 2 * PI, n + 1)]  # noqa: E731
    a, b = ring(1.0, 0.0), ring(0.78, d)
    f.poly("Stucco", b[:-1], colour, 0.14)
    for i in range(n):
        f.poly("Stucco", [a[i], a[i + 1], b[i + 1], b[i]], dirty(colour, 0.12), 0.14, want=(a[i][0] - u, a[i][1] - z, 0.004))


def coil(cx, cz, r0, a0, turns, r1=0.02, n=18):
    """A spiral from radius r0 at angle a0 (degrees) winding in (turns > 0: anticlockwise)."""
    m = max(6, int(abs(turns) * n))
    return [(cx + (r0 + (r1 - r0) * k / m) * math.cos(math.radians(a0 + 360 * turns * k / m)), cz + (r0 + (r1 - r0) * k / m) * math.sin(math.radians(a0 + 360 * turns * k / m))) for k in range(m + 1)]


def cast_panel(x0, x1):
    """A flat blue frame, and in it scrolls, a long tongue, bead rows, volutes, arches with rosettes, a lotus."""
    z0, z1 = M.RELIEF_Z
    b, w, p = M.CAST, 0.095, M.PINK
    shade = lambda c, u, z: dirty(c, 0.10 * noise2(u * 3.1, z * 2.2), (232, 240, 244))  # noqa: E731
    f = Facet((x0, -OUT), (x1, -OUT))
    n = f.L
    for a, c, lo, hi in ((0, w, z0, z1), (n - w, n, z0, z1), (w, n - w, z1 - w, z1)):               # painted flat on the wall, 6 mm thick
        k = max(1, round((hi - lo) / 0.3))
        for i in range(k):
            q0, q1 = lo + (hi - lo) * i / k, lo + (hi - lo) * (i + 1) / k
            f.poly("Stucco", [(a, q0, 0.006), (c, q0, 0.006), (c, q1, 0.006), (a, q1, 0.006)], [shade(b, a, q0), shade(b, c, q0), shade(b, c, q1), shade(b, a, q1)], 0.12)
        f.box("Stucco", a, c, lo, hi, 0, 0.006, b, 0.12, "lrTB")
    f.quad("Stucco", w, n - w, z0, z1 - w, 0.0015, (246, 246, 243), 0.12)
    c = n / 2
    pale = (226, 238, 240)
    d = 0.030
    # the tongue
    tz = 2.70
    t = [(c - 0.108, 1.90), (c - 0.108, tz - 0.07)] + arc_(c, tz - 0.07, 0.108, 0.07, 180, 0, 12) + [(c + 0.108, 1.90)]
    strap(f, t, 0.040, d, b)
    f.shape("Stucco", [[(c - 0.09, 1.95), (c, 1.86), (c + 0.09, 1.95), (c + 0.09, tz - 0.07)] + arc_(c, tz - 0.07, 0.09, 0.055, 0, 180, 12)], 0.008, (244, 244, 241), 0.12)
    drop = [(-0.21, 1.93), (-0.21, 1.72), (-0.165, 1.72), (-0.165, 1.685), (-0.115, 1.685), (-0.115, 1.65), (-0.06, 1.65), (-0.06, 1.61), (0.06, 1.61), (0.06, 1.65), (0.115, 1.65), (0.115, 1.685), (0.165, 1.685), (0.165, 1.72),
            (0.21, 1.72), (0.21, 1.93), (0.13, 1.93), (0.0, 1.86), (-0.13, 1.93)]
    f.shape("Stucco", [[(c + u * 0.62, z) for u, z in drop]], d, b, 0.13, back=0.0)
    for s in (-1, 1):
        q = lambda pts: [(c + s * u, z) for u, z in pts]  # noqa: E731, B023
        for u in (0.165, 0.205, 0.245):                                              # flutes from the curls to the arm
            strap(f, q([(u, 2.06 - (u - 0.165) * 0.4), (u, 2.40 - (u - 0.165) * 1.2)]), 0.016, d * 0.5, (240, 244, 244))
        # curls down the side
        strap(f, q(coil(0.335, 2.56, 0.135, -80, 1.45, 0.022)[::-1] + [(0.352, 2.36)]), 0.060, d, (198, 224, 238))
        strap(f, q([(0.285, 2.06), (0.285, 2.22)] + coil(0.375, 2.29, 0.095, 200, -1.15, 0.022)), 0.042, d * 0.8, pale)
        strap(f, q(coil(0.475, 2.15, 0.075, 20, 0.95, 0.024)[::-1] + [(0.40, 2.03)]), 0.076, d, b, taper=True)
        strap(f, q([(0.40, 2.18), (0.40, 2.00)]), 0.045, d * 0.8, b)
        strap(f, q(coil(0.49, 1.985, 0.058, 30, 0.95, 0.018)), 0.052, d, b)
        # the big volute with its beads
        outer = [(0.125, 2.045), (0.205, 2.035), (0.30, 2.01), (0.40, 1.965), (0.49, 1.90), (0.555, 1.82), (0.570, 1.74), (0.545, 1.665), (0.485, 1.615), (0.41, 1.605), (0.335, 1.635), (0.295, 1.695), (0.305, 1.765), (0.355, 1.805), (0.415, 1.80), (0.448, 1.755), (0.43, 1.71), (0.385, 1.70)]
        strap(f, q(smooth(outer)), 0.070, d * 1.15, b)
        strap(f, q(smooth([(0.125, 1.92), (0.205, 1.905), (0.27, 1.885), (0.33, 1.855), (0.375, 1.82)])), 0.034, d, b)
        for u, z in ((0.175, 1.975), (0.255, 1.963), (0.332, 1.930), (0.405, 1.875)):
            dome(f, c + s * u, z, 0.034, 0.028, (246, 236, 226))
        # small white scrolls, the arch and its rosette
        strap(f, q(coil(0.40, 1.51, 0.062, 100, -0.95, 0.018) + []), 0.040, d * 0.8, pale)
        strap(f, q(smooth([(0.15, 1.44), (0.25, 1.475), (0.36, 1.45), (0.46, 1.43)]) + coil(0.51, 1.455, 0.048, -120, 0.9, 0.016)), 0.038, d * 0.8, pale)
        ac, az, r = 0.365, 1.19, 0.215
        strap(f, q([(ac - r, 0.90), (ac - r, az)] + arc_(ac, az, r, r, 180, 0, 18) + [(ac + r, az - 0.05), (ac + r - 0.03, az - 0.13), (ac + r - 0.09, az - 0.17)]), 0.044, d, b)
        dome(f, c + s * ac, az, 0.135, 0.012, (246, 243, 240), 18)
        for pts, w in ((arc_(ac, az + 0.005, 0.088, 0.085, 28, 152, 9), 0.026), (smooth([(ac, az - 0.055), (ac - 0.035, az + 0.005), (ac - 0.075, az + 0.012), (ac - 0.105, az - 0.012)]), 0.034),
                       (smooth([(ac, az - 0.055), (ac + 0.035, az + 0.005), (ac + 0.075, az + 0.012), (ac + 0.105, az - 0.012)]), 0.034), ([(ac, az - 0.06), (ac, az + 0.055)], 0.020)):
            strap(f, [(c + s * u, z) for u, z in pts], w, 0.024, p)                              # an open flower, cut in lines
        strap(f, [(c + s * u, z) for u, z in arc_(ac, az, 0.132, 0.132, 0, 360, 22)[:-1]], 0.012, 0.018, (246, 232, 228), closed=True)
        strap(f, q(coil(0.485, 0.965, 0.062, 40, 0.95, 0.018)), 0.034, d, b)
        strap(f, q([(0.43, 1.01), (0.43, 0.84)]), 0.026, d * 0.7, b)
        strap(f, q([(0.40, 0.835), (0.56, 0.835)]), 0.018, d * 0.7, pale)
        for u in (0.45, 0.52):
            strap(f, q([(u, 0.82), (u, 0.46)]), 0.016, d * 0.5, pale)
        # the lotus: bowls and petals, all white, a hint of blue in the hollows
        soft = (238, 243, 243)
        strap(f, q(smooth([(0.004, 0.575), (0.06, 0.578), (0.115, 0.615), (0.155, 0.70)])), 0.030, d, soft)
        strap(f, q(smooth([(0.235, 0.71), (0.25, 0.64), (0.31, 0.590), (0.44, 0.580)])), 0.030, d, soft)
        strap(f, q([(0.232, 0.70), (0.232, 0.42)]), 0.016, d * 0.6, soft)
        strap(f, q(smooth([(0.03, 0.36), (0.12, 0.45), (0.24, 0.50), (0.40, 0.49)])), 0.034, d, soft, taper=True)
        strap(f, q(smooth([(0.20, 0.33), (0.27, 0.40), (0.35, 0.425), (0.43, 0.41)])), 0.030, d * 0.9, soft, taper=True)
        strap(f, q([(0.0, 0.865), (0.052, 0.80), (0.105, 0.80), (0.152, 0.855)]), 0.022, d * 0.9, soft)              # a little crown over it
        dome(f, c + s * 0.152, 0.872, 0.020, 0.024, soft, 8)
    for z, r in ((1.335, 0.135), (1.08, 0.12)):                                  # scallops between the arches
        strap(f, arc_(c, z - 0.04, r, 0.075, 165, 15, 10), 0.018, 0.016, (240, 226, 222))
    for k in range(5):                                                                    # its open bud, ribbed
        u = c + 0.034 * (k - 2)
        strap(f, smooth([(c + 0.012 * (k - 2), 0.60), (u, 0.66), (u + 0.006 * (k - 2), 0.735 - 0.012 * abs(k - 2))]), 0.022, 0.020, (240, 244, 243))
    f.box("Stucco", w, n - w, z0, z0 + 0.035, 0, 0.012, pale, 0.13, "oT")


def smooth(pts, n=4):
    """Catmull-Rom through pts."""
    P = [np.array(p, float) for p in pts]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for k in range(1, len(P) - 2):
        a, b, c, d = P[k - 1:k + 3]
        for i in range(n):
            t = i / n
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return out + [tuple(P[-2])]


# --- Shop dummies, clothes ------------------------------------------------------------------------------------------------------
SKIN = ((206, 160, 126), (178, 128, 96), (120, 84, 64), (222, 182, 150))


def dummy(x, y, z, yaw, h=1.75, top=(236, 236, 232), low=(120, 160, 206), hat=None, dress=False, skin=None, hair=None, long=False):
    """A dressed shop dummy looking along yaw (0: to -y)."""
    k = h / 1.75
    skin = skin or RNG.choice(SKIN)
    c, s = math.cos(yaw), math.sin(yaw)
    at = lambda u, v, w: (x + (u * c + v * s) * k, y + (u * s - v * c) * k, z + w * k)  # noqa: E731  u: to its left, v: forward
    ring = lambda u, v, w, a, b: (*at(u, v, w), a * k, b * k)  # noqa: E731
    lp = lambda kind, rings, col, al=0.55, seg=10: loft(kind, rings, col, al, seg, yaw)  # noqa: E731
    for sd in (-1, 1):
        lp("Enamel", [ring(0.09 * sd, 0.05, 0.0, 0.040, 0.10), ring(0.09 * sd, 0.0, 0.06, 0.036, 0.05), ring(0.09 * sd, -0.01, 0.30, 0.050, 0.055), ring(0.085 * sd, 0, 0.50, 0.050, 0.055), ring(0.085 * sd, 0, 0.85, 0.075, 0.08)], skin, 0.5, 8)
        lp("Enamel", [ring(0.27 * sd, 0.05, 0.76, 0.022, 0.030), ring(0.255 * sd, 0.02, 0.98, 0.030, 0.032), ring(0.215 * sd, -0.01, 1.22, 0.040, 0.042), ring(0.175 * sd, 0, 1.40, 0.050, 0.05)], skin, 0.5, 7)
    lp("Enamel", [ring(0, 0, 1.36, 0.06, 0.055), ring(0, 0.01, 1.50, 0.045, 0.048)], skin, 0.5, 8)
    lp("Enamel", [ring(0, 0.02, 1.49, 0.035, 0.05), ring(0, 0.025, 1.55, 0.062, 0.075), ring(0, 0.02, 1.64, 0.072, 0.088), ring(0, 0.0, 1.72, 0.055, 0.07), ring(0, 0, 1.755, 0.015, 0.02)], skin, 0.45, 10)
    if hair:
        lp("Enamel", [ring(0, -0.055, 1.36, 0.075, 0.03), ring(0, -0.05, 1.55, 0.085, 0.06), ring(0, -0.02, 1.70, 0.080, 0.085), ring(0, -0.01, 1.775, 0.03, 0.04)], hair, 0.7, 9)
    if hat:
        lathe("Enamel", at(0, 0.01, 0)[:2], [(0.0, z + 1.655 * k), (0.185 * k, z + 1.648 * k), (0.19 * k, z + 1.66 * k), (0.10 * k, z + 1.68 * k), (0.095 * k, z + 1.78 * k), (0.06 * k, z + 1.81 * k), (0, z + 1.80 * k)], hat, 0.8, 16)
    if dress:
        foot = 0.12 if long else 0.62
        lp("Enamel", [ring(0, 0, foot, 0.235, 0.20), ring(0, 0, 0.80, 0.19, 0.15), ring(0, 0, 0.98, 0.170, 0.125), ring(0, 0, 1.10, 0.135, 0.105), ring(0, 0.01, 1.28, 0.165, 0.125), ring(0, 0, 1.40, 0.15, 0.09), ring(0, 0, 1.44, 0.08, 0.06)], top, 0.8, 14)
    else:
        lp("Enamel", [ring(0, 0, 0.92, 0.175, 0.125), ring(0, 0, 1.10, 0.150, 0.115), ring(0, 0.01, 1.28, 0.172, 0.13), ring(0, 0, 1.40, 0.165, 0.09), ring(0, 0, 1.44, 0.08, 0.06)], top, 0.8, 14)
        for sd in (-1, 1):
            lp("Enamel", [ring(0.22 * sd, 0, 1.18, 0.062, 0.062), ring(0.185 * sd, 0, 1.38, 0.060, 0.06), ring(0.15 * sd, 0, 1.43, 0.045, 0.05)], top, 0.8, 8)
            end = 0.10 if long else 0.55
            lp("Enamel", [ring(0.095 * sd, 0, end, 0.085, 0.085), ring(0.09 * sd, 0, 0.80, 0.088, 0.095), ring(0.075 * sd, 0, 0.95, 0.10, 0.115)], low, 0.8, 10)


def rack(x0, x1, y, z, high=1.55, yaw=0, colours=None):
    """A rail of clothes along x (or y if yaw): thin upright hangings."""
    colours = colours or [(150, 70, 76), (206, 204, 196), (74, 104, 124), (176, 150, 100), (78, 116, 112), (44, 46, 56), (168, 112, 126)]
    p = (lambda t, o, w: (t, y + o, w)) if not yaw else (lambda t, o, w: (y + o, t, w))
    tube("Enamel", [p(x0, 0, z + high), p(x1, 0, z + high)], 0.014, STEEL, 0.3, 6)
    for t in (x0 + 0.03, x1 - 0.03):
        tube("Enamel", [p(t, 0, z), p(t, 0, z + high)], 0.014, STEEL, 0.3, 6)
    n = int((x1 - x0 - 0.12) / 0.055)
    for k in range(n):
        t = x0 + 0.06 + 0.055 * k
        c = tone(colours[(k // 3) % len(colours)], 0.10)
        ln = RNG.uniform(0.55, 0.80)
        w = RNG.uniform(0.19, 0.24)
        a, b = p(t, -w, z + high - 0.05 - ln), p(t + 0.035, w, z + high - 0.05)
        box("Enamel", tuple(min(q) for q in zip(a, b)), tuple(max(q) for q in zip(a, b)), c, 0.85, "xXyYzZ")


# --- The shop's corner windows ------------------------------------------------------------------------------------------------------------
SHOP_FRONT = ((0.094, 0.417), (0.598, 0.924), (1.062, 1.309), (1.487, 1.773), (1.956, 2.286))              # its panes, u from 9.65
SHOP_SIDE = ((0.08, 0.30), (0.40, 0.74), (0.88, 1.20), (1.30, 1.45))


def glazing(f, panes, z0, zt, z1):
    """Tall lights in broad pale frames, a grid of small panes over them; left open to the display behind."""
    c = tone((236, 238, 236), 0.01, 0.003)
    lo, hi = z0 + 0.085, zt - 0.06
    edges = [0.0] + [q for p in panes for q in p] + [f.L]
    for k in range(0, len(edges), 2):
        a, b = edges[k], edges[k + 1]
        f.box("Enamel", a, b, z0, zt, -0.035, 0.035, c, 0.42, "oilr")
        for u, s in ((a, -1), (b, 1)):                                              # moulded frame round each light
            if 0.01 < u < f.L - 0.01:
                f.box("Enamel", min(u, u - s * 0.05), max(u, u - s * 0.05), lo - 0.05, hi + 0.05, 0.035, 0.052, c, 0.42, "olrTB")
    for a, b in panes:
        for p, q in ((z0, lo), (hi, zt)):
            f.box("Enamel", a, b, p, q, -0.035, 0.035, c, 0.42, "oiTB")
        f.box("Enamel", a - 0.05, b + 0.05, lo - 0.05, lo, 0.035, 0.052, c, 0.42, "oTB")
        f.box("Enamel", a - 0.05, b + 0.05, hi, hi + 0.05, 0.035, 0.052, c, 0.42, "oTB")
    f.box("Enamel", 0, f.L, zt, zt + 0.06, -0.035, 0.048, c, 0.42, "oiTB")
    p, q = zt + 0.06, z1
    mids = [(panes[k][1] + panes[k + 1][0]) / 2 for k in range(len(panes) - 1)]
    for u in [0.022] + mids + [f.L - 0.022]:
        f.box("Enamel", u - 0.022, u + 0.022, p, q, -0.02, 0.03, c, 0.42, "oilr")
    f.box("Enamel", 0, f.L, q - 0.05, q, -0.02, 0.03, c, 0.42, "oiB")
    z = p + (q - p) * 0.56
    f.box("Enamel", 0, f.L, z - 0.012, z + 0.012, -0.015, 0.025, c, 0.42, "oiTB")


def shop_window(right):
    z0, zt, z1 = M.SHOP_Z
    e = 0.08
    x0, x1 = (M.WING_X[1] + 0.03, W) if right else (0.0, M.WING_X[0] + 0.06)
    if right:
        h = (front(x0), north(M.SIDE), z0, z1)
        a, b = Facet((x0, e), (W - e, e)), Facet((W - e, e), (W - e, M.SIDE))
        pa, pb = SHOP_FRONT, SHOP_SIDE
    else:
        h = (south(M.SIDE), front(x1), z0, z1)
        a, b = Facet((e, e), (x1, e)), Facet((e, M.SIDE), (e, e))
        pa = tuple((a.L - q, a.L - p) for p, q in reversed(SHOP_FRONT))
        pb = tuple((b.L - q, b.L - p) for p, q in reversed(SHOP_SIDE))
    reveal(BODY, h, e)
    glazing(a, pa, z0, zt, z1)
    glazing(b, pb, z0, zt, z1)
    x = W - e if right else e
    box("Enamel", (x - 0.06, e - 0.05, z0), (x + 0.06, e + 0.06, z1), tone(WHITE, 0.01), 0.45, "xXyY")
    # behind it
    i0, i1 = (x0, W - e) if right else (e, x1)
    inside(i0, e, i1, M.SIDE, z0, z1, (142, 128, 116) if right else (150, 154, 156), (206, 200, 190), (92, 90, 88), "y" + ("X" if right else "x"))
    back = M.SIDE - 0.03
    lightpanel(i0 + 0.25, 0.45, i1 - 0.25, 0.75, z1 - 0.02, (255, 236, 212))
    for k in range(6):                                                                 # spots along the ceiling
        u = i0 + 0.25 + (i1 - i0 - 0.5) * k / 5
        cyl("Enamel", u, 0.34 + 0.12 * (k % 2), 0.035, z1 - 0.26, z1 - 0.12, (222, 222, 218), 0.4, None, 9)
        tube("Enamel", [(u, 0.34 + 0.12 * (k % 2), z1 - 0.12), (u, 0.34 + 0.12 * (k % 2), z1)], 0.006, BLACK, 0.4, 4)
        G.poly("Neon", [(u + 0.030 * math.cos(t), 0.34 + 0.12 * (k % 2) + 0.030 * math.sin(t), z1 - 0.262) for t in np.linspace(0, 2 * PI, 9)[:-1]], (255, 240, 216), 0.5, want=-Z)
    if right:
        z = z0 + 0.02
        X = lambda k: x0 + (SHOP_FRONT[k][0] + SHOP_FRONT[k][1]) / 2  # noqa: E731
        dummy(X(0) + 0.02, 0.42, z, 0.1, 1.12, (240, 240, 236), dress=True, hat=(226, 176, 160), hair=(70, 48, 36), skin=SKIN[3])
        dummy(X(0) - 0.05, 0.92, z, 0.0, 1.62, (70, 74, 78), (240, 238, 232), hat=(156, 158, 156), skin=SKIN[2])
        dummy(X(1), 0.55, z, -0.1, 1.72, (58, 58, 60), (196, 190, 180), hat=(206, 176, 110), long=True, skin=SKIN[1])
        dummy(X(2), 0.60, z, 0.0, 1.70, (74, 92, 128), (128, 164, 214), hat=(206, 206, 204), long=True, skin=SKIN[1])
        dummy(X(3) + 0.05, 0.40, z, -0.2, 1.18, (242, 242, 238), (238, 238, 234), hair=(196, 158, 96), skin=SKIN[3])
        dummy(X(3) - 0.04, 0.98, z, 0.0, 1.66, (104, 108, 112), (120, 160, 206), hat=(120, 150, 164), skin=SKIN[2])
        dummy(X(4) - 0.06, 0.50, z, 0.3, 1.70, (150, 154, 158), (76, 96, 190), hair=(48, 34, 28), skin=SKIN[1])
        dummy(X(4) + 0.10, 0.95, z, 1.2, 1.60, (236, 236, 232), (222, 120, 128), hat=(226, 214, 180), skin=SKIN[0])
        for u, c in ((x0 + 0.62, (200, 90, 90)), (x0 + 1.18, (244, 244, 240)), (x0 + 1.25, (80, 170, 190))):           # sandals, bags on the floor
            rbox("Enamel", (u, 0.20, z), (u + 0.16, 0.32, z + 0.10), c, 0.6, 0.03)
        rack(x0 + 0.1, i1 - 0.2, back - 0.28, z, 1.30, colours=[(60, 62, 68), (120, 116, 110), (70, 84, 96), (96, 74, 72)])
        box("Enamel", (x0 + 0.05, back - 0.42, z + 1.62), (i1 - 0.1, back, z + 1.66), (150, 146, 140), 0.5, "xXyYZz")
        for k in range(7):                                                                 # straw hats on the shelf
            hu = x0 + 0.25 + 0.27 * k
            lathe("Enamel", (hu, back - 0.24), [(0.0, z + 1.665), (0.15, z + 1.665), (0.155, z + 1.675), (0.085, z + 1.69), (0.08, z + 1.78), (0.05, z + 1.80), (0, z + 1.80)], RNG.choice([(196, 170, 120), (208, 196, 170), (120, 120, 118), (150, 112, 84)]), 0.8, 14)
    else:                                                                                  # printed panels of bathers behind the glass, boards over them
        z = z0 + 0.02
        who = ((1, (222, 96, 100), (60, 58, 62)), (3, (104, 94, 82), (80, 72, 64)), (2, (196, 206, 206), (212, 214, 210)), (0, (72, 66, 62), (150, 140, 120)), (3, (222, 88, 94), (56, 54, 58)))
        for k, (p, q) in enumerate(pa):
            f = Facet((e + p - 0.07, 0.62), (e + q + 0.07, 0.62))
            sand, sea, sky = tone((206, 190, 164), 0.03), tone((146, 176, 182), 0.04), tone((204, 214, 216), 0.02)
            levels = ((z0 + 0.02, sand * 0.8), (z0 + 0.45, sand), (z0 + 0.62, sea), (z0 + 0.95, sea * 1.1), (z0 + 1.0, sky), (zt - 0.02, sky * 1.05))
            for (za, ca), (zb, cb) in zip(levels[:-1], levels[1:]):
                f.poly("Enamel", [(0, za, 0), (f.L, za, 0), (f.L, zb, 0), (0, zb, 0)], [ca, ca, cb, cb], 0.35)
                f.poly("Enamel", [(0, za, -0.012), (f.L, za, -0.012), (f.L, zb, -0.012), (0, zb, -0.012)], (206, 206, 200), 0.6, want=(0, 0, -1))
            f.box("Enamel", 0, f.L, z0 + 0.02, zt - 0.02, -0.012, 0, (206, 206, 200), 0.6, "lrTB")
            i, skirt, bra = who[k]
            u = e + (p + q) / 2
            bather(u + (0.03 if k % 2 else -0.02), 0.40, z, 0.25 * (-1) ** k, (1.42, 1.50, 1.05, 1.46, 1.30)[k], skirt, bra, SKIN[i], net=k in (1, 3))
        f = Facet((e + 0.05, 0.22), (x1 - 0.62, 0.22))
        for k in range(4):
            f.box("Enamel", f.L * k / 4 + 0.01, f.L * (k + 1) / 4 - 0.01, zt + 0.40, z1 - 0.03, -0.01, 0, tone((178, 186, 180), 0.02), 0.35, "oilrTB")
        rack(i0 + 0.3, i1 - 0.1, back - 0.28, z0 + 0.02, 1.3)
    # three white rails across the small panes, bent back to the wall
    o = 0.19
    for z in (3.10, 2.965, 2.805):
        if right:
            line = [(x0 - 0.12, 0.0), (x0 - 0.12, -o), (W + o, -o), (W + o, M.SIDE + 0.12), (W, M.SIDE + 0.12)]
        else:
            line = [(0, M.SIDE + 0.12), (-o, M.SIDE + 0.12), (-o, -o), (x1 + 0.17, -o), (x1 + 0.17, 0.0)]
        tube("Enamel", [(*p, z) for p in bend(line, 0.055)], 0.021, (240, 240, 238), 0.35, 8)
    for x_ in ((x0 + 0.52, x0 + 1.4) if right else (0.75, 1.95)):
        tube("Enamel", [(x_, 0.03, 3.10), (x_, -o, 3.10), (x_, -o, 2.80)], 0.009, (232, 232, 230), 0.4, 5)
    for x_ in ((x0 + 0.36, x0 + 1.88) if right else (0.72, 2.20)):                           # work lamps under the ledge, a cable between
        zl = M.LEDGES[0]
        box("Enamel", (x_ - 0.13, -0.36, zl - 0.075), (x_ + 0.13, -0.20, zl - 0.03), (46, 46, 48), 0.5, "xXyYzZ")
        tube("Enamel", [(x_ - 0.10, -0.28, zl - 0.03), (x_ - 0.10, -0.28, zl)], 0.008, (90, 90, 90), 0.5, 5)
        tube("Enamel", [(x_ + 0.10, -0.28, zl - 0.03), (x_ + 0.10, -0.28, zl)], 0.008, (90, 90, 90), 0.5, 5)
        G.poly("Neon", [(x_ - 0.10, -0.34, zl - 0.0755), (x_ + 0.10, -0.34, zl - 0.0755), (x_ + 0.10, -0.22, zl - 0.0755), (x_ - 0.10, -0.22, zl - 0.0755)], (255, 238, 214), 0.5, want=-Z)
    a_, b_ = (x0 - 0.2, x0 + 1.9) if right else (0.6, x1 + 0.2)
    tube("Enamel", [(a_ + (b_ - a_) * k / 8, -0.18, M.LEDGES[0] - 0.012 - 0.012 * (k % 2)) for k in range(9)], 0.007, (196, 190, 180), 0.6, 5)


def bend(line, r):
    """A plan line with its corners rounded."""
    out = [line[0]]
    for a, b, c in zip(line[:-2], line[1:-1], line[2:]):
        a, b, c = (np.array(q, float) for q in (a, b, c))
        u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        p, q = b + u * r, b + v * r
        out += [tuple(p * (1 - t) ** 2 + b * 2 * t * (1 - t) + q * t * t) for t in (0, 0.2, 0.4, 0.6, 0.8, 1)]
    return out + [line[-1]]


def bather(x, y, z, yaw, h, skirt, top, skin, net=False):
    """A figure in a bikini top and a long wrap, dark hair down the back."""
    dummy(x, y, z, yaw, h, skin, skin, hair=(46, 34, 30), skin=skin)
    k = h / 1.75
    ring = lambda w, a, b: (x, y, z + w * k, a * k, b * k)  # noqa: E731
    foot = 0.22 if not net else 0.40
    loft("Enamel", [ring(foot, 0.215, 0.18), ring(0.60, 0.205, 0.165), ring(0.86, 0.190, 0.150), ring(1.02, 0.165, 0.128)], skirt, 0.8, 16, yaw)
    loft("Enamel", [ring(1.22, 0.182, 0.140), ring(1.27, 0.186, 0.150), ring(1.33, 0.180, 0.135)], top, 0.8, 14, yaw)
    if net:                                                                       # a net dress: pale cords over it
        for i in range(12):
            for s in (1, -1):
                pts = []
                for j in range(7):
                    t, w = 2 * PI * i / 12 + s * j * 0.22, 0.40 + 0.62 * j / 6
                    r = 0.218 - 0.05 * j / 6
                    a, b = r * math.cos(t), r * 0.83 * math.sin(t)
                    pts.append((x + (a * math.cos(yaw) - b * math.sin(yaw)) * k, y + (a * math.sin(yaw) + b * math.cos(yaw)) * k, z + w * k))
                tube("Enamel", pts, 0.0032, (206, 196, 176), 0.7, 3)


# --- The door ------------------------------------------------------------------------------------------------------------------------------
WAVE = [(0, 0), (0.40, 0), (0.43, 0.10), (0.50, 0.28), (0.60, 0.42), (0.72, 0.52), (0.80, 0.55), (0.75, 0.42), (0.735, 0.27), (0.76, 0.12), (0.83, 0.03), (0.92, 0.0), (1.0, 0.08), (1.0, 0.90), (0.93, 0.98), (0.80, 1.0), (0.68, 0.97),
        (0.58, 0.86), (0.50, 0.70), (0.41, 0.56), (0.30, 0.47), (0.16, 0.43), (0, 0.42)]


def wave_logo(f, u, z, w, h, d, blue=(96, 152, 194), size=1.0):
    f.shape("Enamel", [[(u + a * w, z + b * h) for a, b in WAVE]], d, blue, 0.4)


def pegs(x0, x1, y, z0, z1):
    """A dark board hung with rows of small packets."""
    box("Enamel", (x0, y, z0 - 0.2), (x1, y + 0.05, z1 + 0.1), (44, 46, 50), 0.7, "xXyYzZ")
    cs = [(70, 140, 144), (168, 66, 74), (92, 110, 132), (190, 184, 170), (58, 62, 70), (120, 154, 150), (176, 124, 96)]
    n, m = int((x1 - x0) / 0.105), int((z1 - z0) / 0.17)
    for j in range(m):
        c = RNG.choice(cs)
        for i in range(n):
            u, z = x0 + 0.03 + 0.105 * i, z0 + 0.17 * j
            box("Enamel", (u, y - 0.045, z), (u + 0.082, y - 0.004, z + 0.135), tone(c if RNG.random() < 0.8 else RNG.choice(cs), 0.10), 0.45, "xXyYzZ")


def doorway():
    r0, r1 = M.DOOR["recess"]
    o0, o1 = M.DOOR["open"]
    y, head = M.DOOR["y"], M.DOOR["head"]
    top = M.CANOPY["z0"] + SOFFIT
    white = dirty(M.WALL, 0.05)
    for x, s in ((r0, 1), (r1, -1)):                                                     # the recess's cheeks
        G.poly("Stucco", [(x, -OUT, FL), (x, y + 0.05, FL), (x, y + 0.05, top + 0.02), (x, -OUT, top + 0.02)], white, 0.12, want=(s, 0, 0))
    G.poly("Stucco", [(r0, -OUT, top + 0.01), (r1, -OUT, top + 0.01), (r1, y + 0.05, top + 0.01), (r0, y + 0.05, top + 0.01)], white, 0.12, want=-Z)
    f = Facet((r0, y), (r1, y))
    n = f.L
    sg, metal = tone(M.SIGN, 0.01), tone(M.METAL, 0.01)
    k = 6                                                                                   # the shop's sign, grey lavender, screwed to the wall
    for i in range(k):
        a, b = n * i / k, n * (i + 1) / k
        f.poly("Enamel", [(a, head + 0.10, 0.045), (b, head + 0.10, 0.045), (b, top, 0.045), (a, top, 0.045)], [dirty(sg, 0.06 * noise2(q * 3, z * 3) + 0.03) for q, z in ((a, 2.5), (b, 2.5), (b, 3.4), (a, 3.4))], 0.45)
    f.box("Enamel", 0, n, head + 0.10, head + 0.10, 0, 0.045, sg, 0.45, "B")
    f.box("Enamel", 0, n, head + 0.075, head + 0.105, 0.0, 0.055, (120, 116, 116), 0.4, "oTB")
    u = n / 2 - 0.42
    blue = (112, 164, 202)
    wave_logo(f, u, 2.865, 0.84, 0.43, 0.048, blue)
    sign("SURF STYLE", f.place(u + 0.01, 2.68, 0.046), 0.155, 0.82, "Arial Black.ttf", face=blue, depth=0.004)
    sign("1036 OCEAN DRIVE", f.place(n / 2 - 0.55, 2.555, 0.046), 0.085, 1.10, "Arial.ttf", face=(136, 172, 200), depth=0.003)
    # the frame, and two leaves standing open over the porch
    a, b = o0 - r0, o1 - r0
    for p, q in ((0.0, a), (b, n)):
        f.box("Enamel", p, q, FL, head + 0.08, -0.03, 0.03, metal, 0.35, "oilr")
    f.box("Enamel", a, b, head, head + 0.08, -0.03, 0.03, metal, 0.35, "oiB")
    f.box("Enamel", 0, n, FL, FL + 0.02, -0.12, 0.03, (170, 168, 160), 0.35, "oT")
    for hinge, tip in (((o0 + 0.02, y - 0.03), (o0 - 0.09, y - 0.93)), ((o1 - 0.02, y - 0.03), (o1 + 0.075, y - 0.95))):
        for p, q in ((hinge, tip), (tip, hinge)):
            g = Facet(p, q)
            w, c = g.L, metal
            z0, z1 = FL + 0.02, head - 0.01
            for u0, u1, v0, v1 in ((0, 0.075, z0, z1), (w - 0.075, w, z0, z1), (0.075, w - 0.075, z1 - 0.10, z1), (0.075, w - 0.075, z0, z0 + 0.19)):
                g.box("Enamel", u0, u1, v0, v1, 0, 0.022, c, 0.35, "olrTB")
            for zz in (1.02, 1.07, 1.12):                                              # triple push bars
                g.tube("Enamel", [(0.055, zz, 0.022), (0.075, zz, 0.055), (w - 0.075, zz, 0.055), (w - 0.055, zz, 0.022)], 0.011, (150, 152, 150), 0.28, 6)
        g = Facet(hinge, tip)
        g.box("Enamel", 0, g.L, FL + 0.02, head - 0.01, -0.022, 0.022, c, 0.35, "lrTB")
    # the shop
    x0, x1, y1, zc = 3.3, 9.0, 8.0, 2.95
    yi = y + 0.031
    inside(x0, yi, x1, y1, FL, zc, (120, 104, 94), (132, 116, 100), (106, 98, 92), "y")
    for p, q in ((x0, o0), (o1, x1)):
        G.poly("Stucco", [(p, yi, FL), (q, yi, FL), (q, yi, zc), (p, yi, zc)], (128, 118, 110), 0.3, want=(0, 1, 0))
    G.poly("Stucco", [(o0, yi, head), (o1, yi, head), (o1, yi, zc), (o0, yi, zc)], (128, 118, 110), 0.3, want=(0, 1, 0))
    for yy in (1.5, 3.4, 5.4):
        for xa in (4.4, 6.9):
            lightpanel(xa, yy, xa + 1.1, yy + 0.18, zc - 0.03, (255, 238, 214))
    rbox("Enamel", (4.98, 0.74, FL), (5.60, 1.45, FL + 1.80), (150, 30, 38), 0.35, 0.03)                         # a drinks machine
    fr = Facet((5.07, 0.735), (5.53, 0.735))
    fr.box("Enamel", 0.0, 0.34, FL + 0.70, FL + 1.70, 0, 0.012, (120, 18, 26), 0.25, "olrTB")
    fr.shape("Enamel", [[(0.02, FL + 0.95), (0.10, FL + 1.02), (0.20, FL + 1.20), (0.32, FL + 1.36), (0.32, FL + 1.47), (0.18, FL + 1.30), (0.09, FL + 1.10), (0.02, FL + 1.04)]], 0.014, (240, 236, 232), 0.3)
    for i in range(4):
        fr.box("Enamel", 0.38, 0.44, FL + 0.95 + 0.12 * i, FL + 1.03 + 0.12 * i, 0, 0.014, (170, 160, 120), 0.4, "olrTB")
    fr.box("Enamel", 0.02, 0.44, FL + 0.18, FL + 0.42, 0, 0.012, (32, 30, 30), 0.4, "olrTB")
    dummy(6.36, 0.80, FL, 0.12, 1.80, (206, 218, 222), (150, 176, 206), hat=(190, 178, 146), skin=SKIN[0], long=True)
    pegs(4.0, 5.95, 2.45, FL + 0.25, FL + 2.3)
    pegs(6.6, 8.4, 2.45, FL + 0.25, FL + 2.3)
    fr = Facet((6.05, 0.33), (6.27, 0.33))
    fr.box("Enamel", 0, fr.L, FL + 1.30, FL + 1.48, -0.01, 0.01, (206, 44, 54), 0.4, "oilrTB")
    sign("ATM", fr.place(0.03, FL + 1.35, 0.01), 0.09, 0.16, "Arial Black.ttf", face=(244, 240, 238), depth=0.002)
    for x in (6.16, 6.74):                                                                  # the gate that beeps
        rbox("Enamel", (x - 0.035, 0.34, FL), (x + 0.035, 0.74, FL + 0.42), (206, 200, 186), 0.45, 0.02)
        for yy in (0.37, 0.71):
            tube("Enamel", [(x, yy, FL + 0.40), (x, yy, FL + 1.50)], 0.018, (226, 226, 222), 0.35, 7)
        tube("Enamel", [(x, 0.37, FL + 1.50), (x, 0.54, FL + 1.56), (x, 0.71, FL + 1.50)], 0.018, (226, 226, 222), 0.35, 7)
        tube("Enamel", [(x, 0.37, FL + 0.95), (x, 0.71, FL + 0.95)], 0.010, (226, 226, 222), 0.35, 5)
    G.poly("Enamel", [(5.55, 0.20, FL + 0.008), (6.95, 0.20, FL + 0.008), (6.95, 1.05, FL + 0.008), (5.55, 1.05, FL + 0.008)], (46, 44, 46), 0.9, want=Z)
    sign("SURF STYLE", lambda u, v, d=0.0: V3(5.75 + u, 0.32 + v, FL + 0.010 + d), 0.16, 1.0, "Arial Black.ttf", face=(190, 46, 54), depth=0.002, alpha=0.9)
    for y_, h in ((1.8, 1.35), (3.4, 1.5), (4.6, 1.5)):
        rack(4.0, 5.75, y_, FL, h)
        rack(6.75, 8.6, y_, FL, h)
    rack(4.2, 8.4, 6.2, FL, 1.45)
    rack(4.2, 8.4, 6.2, FL, 2.35)
    for y_ in np.linspace(1.2, 6.8, 12):                                                       # towels and boards along both walls
        for x, s in ((x0 + 0.03, 1), (x1 - 0.03, -1)):
            c = tone(RNG.choice([(60, 150, 170), (222, 84, 90), (240, 196, 84), (236, 236, 230), (110, 180, 120), (70, 90, 150)]), 0.08)
            box("Enamel", (min(x, x + 0.06 * s), y_, FL + 1.0), (max(x, x + 0.06 * s), y_ + 0.36, FL + 2.45), c, 0.8, "xXyYzZ")


def numbers():
    """1036 twice, a notice, a white meter at the left corner of the bay."""
    f = F0
    for u, ch, w in ((2.838, "1", 0.040), (2.965, "0", 0.072), (3.105, "3", 0.066), (3.245, "6", 0.070)):
        sign(ch, f.place(u, 1.925, 0.006), 0.128, w, "Times New Roman Bold.ttf", face=(44, 50, 50), side=(60, 64, 64), depth=0.012)
    sign("1036", f.place(9.053, 1.985, 0.006), 0.155, 0.345, "DIN Condensed Bold.ttf", face=(150, 156, 160), side=(140, 144, 148), depth=0.010)
    u, z = 9.035, 1.11
    f.box("Enamel", u, u + 0.42, z, z + 0.265, 0.0, 0.004, (244, 244, 242), 0.4, "olrTB")
    sign("NO TRESPASSING", f.place(u + 0.015, z + 0.205, 0.004), 0.050, 0.39, "Arial Black.ttf", face=(60, 62, 66), depth=0.002)
    for i in range(5):
        f.quad("Enamel", u + 0.03 + 0.02 * (i % 2), u + 0.39 - 0.03 * (i % 3), z + 0.092 + 0.020 * i, z + 0.100 + 0.020 * i, 0.006, (120, 122, 126), 0.4)
    f.quad("Enamel", u + 0.01, u + 0.41, z + 0.015, z + 0.065, 0.006, (72, 82, 104), 0.4)
    sign("POLICE", f.place(u + 0.03, z + 0.026, 0.006), 0.026, 0.11, "Arial Black.ttf", face=(236, 236, 236), depth=0.001)


# --- The porch --------------------------------------------------------------------------------------------------------------------------------
IRON = (240, 240, 238)


def rail_panel(f, u0, u1, z, h):
    """Two rings, half rings at head and foot, and two bows across them."""
    c, w = (u0 + u1) / 2, u1 - u0
    zc = z + h * 0.475
    t = lambda pts, r=0.0092, cl=False: f.tube("Enamel", [(u, q, 0.0) for u, q in pts], r, IRON, 0.4, 4, cl)  # noqa: E731
    t(arc_(c, zc, 0.225, 0.225, 0, 360, 26)[:-1], cl=True)
    t(arc_(c, zc, 0.128, 0.128, 0, 360, 20)[:-1], cl=True)
    t(arc_(c, z + h - 0.01, 0.145, 0.145, 180, 360, 12))
    t(arc_(c, z, 0.145, 0.145, 0, 180, 12))
    for s, q0 in ((-1, z + h - 0.02), (1, z + 0.0)):
        t([(u0 + w * k / 14, q0 + s * 0.265 * h / 0.75 * math.sin(PI * k / 14)) for k in range(15)])


def rail_x(f, u0, u1, z, h):
    for a, b in ((z, z + h - 0.02), (z + h - 0.02, z)):
        f.tube("Enamel", [(u0, a, 0.0), (u1, b, 0.0)], 0.0088, IRON, 0.4, 4)


def rails():
    h = 0.75
    for y, xs in (M.RAIL_L, M.RAIL_R):
        f = Facet((0, y), (W, y))
        for x in xs:
            f.box("Enamel", x - 0.013, x + 0.013, FL, FL + h, -0.013, 0.013, IRON, 0.4, "oilr")
            f.box("Enamel", x - 0.03, x + 0.03, FL, FL + 0.006, -0.03, 0.03, IRON, 0.5, "oilrT")
        f.box("Enamel", xs[0] - 0.02, xs[-1] + 0.02, FL + h, FL + h + 0.014, -0.024, 0.024, IRON, 0.4, "oilrTB")
        for k in range(len(xs) - 1):
            (rail_x if xs[k + 1] - xs[k] < 0.5 else rail_panel)(f, xs[k], xs[k + 1], FL, h)
    for x, y, s in ((M.RAIL_L[1][0], M.RAIL_L[0], 1), (M.RAIL_R[1][-1], M.RAIL_R[0], 1)):               # back to the wall at both ends
        f = Facet((x, y), (x, -0.02))
        f.box("Enamel", 0, f.L, FL + h, FL + h + 0.014, -0.024, 0.024, IRON, 0.4, "oilrTB")
        m = 0.34
        f.box("Enamel", m - 0.013, m + 0.013, FL, FL + h, -0.013, 0.013, IRON, 0.4, "oilr")
        f.box("Enamel", f.L - 0.026, f.L, FL, FL + h, -0.013, 0.013, IRON, 0.4, "oilr")
        rail_x(f, 0, m, FL, h)
        rail_x(f, m, f.L - 0.026, FL, h)
        del s


def porch():
    yf = M.PORCH
    a, b, y0, y1 = M.STEP
    P = Path.plan([(-0.0, 0.0), (-0.0, yf), (W + 0.02, yf), (W + 0.02, 0.0)], closed=False)
    at = lambda x: P.S(1, x)  # noqa: E731
    wall(P, 0, P.length, -0.02, FL - 0.03, [(at(a), at(b), -0.03, FL)], step=(0.3, 0.1), drips=(FL,), dirt=1.6)
    for s0, s1 in ((0, at(a)), (at(b), P.length)):
        band(P, s0, s1, [(0, FL - 0.03), (0.012, FL - 0.03), (0.012, FL - 0.006), (0.0, FL)], M.WALL, wear=0.25)
    # diagonal beige tiles, one by one, on a darker bed
    parts = ((0.0, a, yf), (a, b, y0 + 0.28), (b, W + 0.02, yf))
    for u0, u1, v in parts:
        G.poly("Stone", [(u0, v, FL - 0.012), (u1, v, FL - 0.012), (u1, 0.0, FL - 0.012), (u0, 0.0, FL - 0.012)], (150, 132, 112), 0.3, want=Z)
    for x, w in ((a, 1), (b, -1)):                                                        # the platform's ends at the steps
        G.poly("Stucco", [(x, yf, -0.02), (x, y0 + 0.3, -0.02), (x, y0 + 0.3, FL), (x, yf, FL)], dirty(M.WALL, 0.25), 0.2, want=(w, 0, 0))
    q, e = 0.31, 0.004
    r2 = q / math.sqrt(2)
    for i in range(-1, int((W + 0.4) / (2 * r2)) + 2):
        for j in range(-1, 8):
            for ox in (0, 1):
                cx, cy = i * 2 * r2 + ox * r2, yf + j * 2 * r2 + ox * r2
                k = r2 - e
                c = dirty(tone(M.TILE, 0.05, 0.02), 0.10 + 0.22 * noise2(cx * 0.9, cy * 1.7), (150, 126, 100))
                uvo = (RNG.random(), RNG.random())
                for u0, u1, v in parts:
                    pts = clipped([(cx - k, cy), (cx, cy - k), (cx + k, cy), (cx, cy + k)], u0, v, u1, -0.0)
                    if pts:
                        G.poly("Stone", [(*p, FL) for p in pts], c, 0.2, uvo=uvo, want=Z)
    G.poly("Stone", [(M.DOOR["recess"][0], -OUT, FL + 0.001), (M.DOOR["recess"][1], -OUT, FL + 0.001), (M.DOOR["recess"][1], 0.20, FL + 0.001), (M.DOOR["recess"][0], 0.20, FL + 0.001)], (206, 188, 160), 0.2, want=Z)
    # two worn stone steps
    stone = (228, 214, 188)
    for x0, x1, yb, ya, z0, z1 in ((a + 0.004, b - 0.004, y0 + 0.30, y0, 0.0, FL + 0.004), (a + 0.004, b - 0.004, y0 + 0.02, y1, 0.0, 0.135)):
        n = 9
        for k in range(n):
            u0, u1 = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
            prof = [(ya + 0.022, z0), (ya + 0.022, z1 - 0.055), (ya, z1 - 0.040), (ya, z1 - 0.014), (ya + 0.014, z1), (yb, z1)]
            for (p0, q0), (p1, q1) in zip(prof[:-1], prof[1:]):
                cs = [dirty(stone, 0.06 + 0.30 * vn(u * 5.1 + z * 3) * (1.0 if z < z1 - 0.03 else 0.5), (120, 108, 92)) for u, z in ((u0, q0), (u1, q0), (u1, q1), (u0, q1))]
                G.poly("Stone", [(u0, p0, q0), (u1, p0, q0), (u1, p1, q1), (u0, p1, q1)], cs, 0.25, want=(0, -1, 0.05) if q1 - q0 > 0.01 and p1 <= p0 + 0.001 else (0, -0.6, 1) if q1 >= q0 and p1 != p0 and q1 - q0 > 0 else Z)
        for x, s in ((x0, -1), (x1, 1)):
            G.poly("Stone", [(x, yb, z1), (x, ya + 0.014, z1), (x, ya, z1 - 0.014), (x, ya, z1 - 0.04), (x, ya + 0.022, z1 - 0.055), (x, ya + 0.022, z0), (x, yb, z0)], dirty(stone, 0.4), 0.3, want=(s, 0, 0))
    rails()
    # on it, at the left: a tied umbrella on its side post, a wooden box, a counter
    x, y = 1.33, -0.97
    n = 18
    prof = [(0.21, 1.10), (0.235, 1.22), (0.20, 1.55), (0.155, 1.86), (0.13, 1.92), (0.175, 2.02), (0.165, 2.22), (0.10, 2.62), (0.045, 2.84), (0.0, 2.87)]
    for i in range(n):
        a0, a1 = 2 * PI * i / n, 2 * PI * (i + 1) / n
        k0, k1 = (1.0 if j % 2 else 0.60 for j in (i, i + 1))
        m = (a0 + a1) / 2
        c = tone((226, 216, 200), 0.04)
        for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
            tilt = lambda z: (x + 0.05 * (1 - z / 2.8), y)  # noqa: E731, B023
            q_ = [(tilt(zz)[0] + rr * kk * math.cos(t), tilt(zz)[1] + rr * kk * math.sin(t), zz + (0.05 * math.sin(3 * t) if zz < 1.2 else 0)) for rr, zz, t, kk in ((r0, z0, a0, k0), (r0, z0, a1, k1), (r1, z1, a1, k1), (r1, z1, a0, k0))]
            q_ = q_ if r1 else q_[:3]
            nn = np.array([math.cos(m), math.sin(m), 0.15])
            G.poly("Fabric", q_, c, 0.5, want=nn)
            G.poly("Fabric", [np.array(p) - nn * 0.003 for p in q_], c * 0.7, 0.5, want=-nn)
    strapz = 1.90
    lathe("Fabric", (x + 0.016, y), [(0.137, strapz - 0.02), (0.142, strapz), (0.137, strapz + 0.02)], (206, 194, 176), 0.5, 16)
    dark = (44, 54, 50)
    px, py = 1.68, -0.82
    beam((px, py, FL + 0.06), (px, py, 2.78), 0.075, 0.075, dark)
    beam((px - 0.02, py, 2.05), (px - 0.16, py - 0.02, 2.70), 0.035, 0.035, dark)
    beam((px, py, 2.76), (x + 0.03, y, 2.90), 0.045, 0.045, dark)
    rbox("Enamel", (px - 0.10, py - 0.10, FL + 0.05), (px + 0.10, py + 0.10, FL + 0.42), (38, 44, 42), 0.5, 0.02)
    for s in ((-0.42, 0), (0.42, 0), (0, -0.30), (0, 0.42)):
        beam((px, py, FL + 0.03), (px + s[0], py + s[1], FL + 0.03), 0.07, 0.05, dark, side=(-s[1], s[0], 0) if s[1] else (0, 1, 0))
    wood = (102, 68, 60)
    bx0, bx1, by0, by1, bz = 2.20, 3.41, -1.10, -0.60, 0.815                                  # the box
    for k in range(6):
        u0, u1 = bx0 + (bx1 - bx0) * k / 6, bx0 + (bx1 - bx0) * (k + 1) / 6
        G.poly("Enamel", [(u0, by0, FL + 0.03), (u1, by0, FL + 0.03), (u1, by0, bz), (u0, by0, bz)], [dirty(wood, 0.30 * noise2(u * 3, z * 7), (146, 112, 98)) for u, z in ((u0, 0.3), (u1, 0.3), (u1, 0.8), (u0, 0.8))], 0.5, want=(0, -1, 0))
    box("Enamel", (bx0, by0, FL + 0.03), (bx1, by1, bz), tone(wood, 0.05), 0.55, "xXYZ")
    for u in (bx0 + 0.03, bx1 - 0.03):
        for z in (0.36, 0.55, 0.76):
            FB.shape("Enamel", [[(u + 0.007 * math.cos(t), z + 0.007 * math.sin(t)) for t in np.linspace(0, 2 * PI, 7)[:-1]]], -by0 - OUT + 0.002, (206, 200, 190), 0.3)
    box("Enamel", (3.62, -1.08, FL + 0.065), (4.67, -0.60, 0.965), (240, 240, 238), 0.4, "xXyYZ")            # a white chest on black feet
    box("Enamel", (3.64, -1.06, FL), (4.65, -0.62, FL + 0.065), (34, 34, 36), 0.6, "xXyY")
    box("Enamel", (3.60, -1.10, 0.945), (4.69, -0.58, 0.985), (196, 196, 194), 0.4)
    cx0, cx1, cy0, cy1, cz = 3.36, 4.70, -0.92, -0.42, 1.125                                       # behind it a steel table
    for u in (cx0, cx1 - 0.045):
        for v in (cy0, cy1 - 0.045):
            box("Enamel", (u, v, FL), (u + 0.045, v + 0.045, cz - 0.05), (178, 180, 178), 0.35, "xXyY")
    box("Enamel", (cx0 - 0.02, cy0 - 0.02, cz - 0.055), (cx1 + 0.02, cy1 + 0.02, cz), (190, 191, 188), 0.35)
    f = Facet((0.10, M.RAIL_L[0] - 0.02), (0.50, M.RAIL_L[0] - 0.02))                               # FDC
    f.box("Enamel", 0.0, 0.37, FL + 0.36, FL + 0.64, 0, 0.012, (236, 236, 234), 0.4, "oilrTB")
    sign("FDC", f.place(0.035, FL + 0.415, 0.012), 0.17, 0.30, "Arial Black.ttf", face=(200, 48, 58), depth=0.002)


# --- Things on the sidewalk -----------------------------------------------------------------------------------------------------------------------
def bin_(x, y):
    """The city's green slatted bin, flaring at its rim."""
    g = (34, 86, 62)
    n = 30
    lathe("Enamel", (x, y), [(0.20, 0.06), (0.215, 0.10), (0.225, 0.95), (0.218, 0.955), (0.206, 0.94), (0.200, 0.72), (0.0, 0.64)], (30, 32, 32), 0.7, 24)
    for k in range(n):
        a = 2 * PI * k / n
        o, s = V3(math.cos(a), math.sin(a), 0), V3(-math.sin(a), math.cos(a), 0)
        pts = [(0.235, 0.05), (0.262, 0.30), (0.270, 0.72), (0.285, 0.90), (0.325, 1.02)]
        c = tone(g, 0.06)
        for (r0, z0), (r1, z1) in zip(pts[:-1], pts[1:]):
            p = [V3(x, y, z0) + o * r0 - s * 0.017, V3(x, y, z0) + o * r0 + s * 0.017, V3(x, y, z1) + o * r1 + s * 0.017, V3(x, y, z1) + o * r1 - s * 0.017]
            G.poly("Enamel", p, c, 0.4, want=o)
            q = [v - o * 0.006 for v in p]
            G.poly("Enamel", q, c * 0.7, 0.4, want=-o)
            G.poly("Enamel", [p[0], p[3], q[3], q[0]], c, 0.4, want=-s)
            G.poly("Enamel", [p[1], p[2], q[2], q[1]], c, 0.4, want=s)
    for z, r, h in ((0.05, 0.245, 0.05), (0.62, 0.277, 0.10)):
        lathe("Enamel", (x, y), [(r, z), (r + 0.006, z + 0.01), (r + 0.006, z + h - 0.01), (r, z + h), (r - 0.002, z + h), (r - 0.002, z), (r, z)], g, 0.4, 30)
    tube("Enamel", [(x + 0.325 * math.cos(t), y + 0.325 * math.sin(t), 1.025) for t in np.linspace(0, 2 * PI, 31)[:-1]], 0.013, g, 0.35, 6, closed=True)


def valet(x, y, tall=False, lean=0.03):
    """An orange post with a green VALET sleeve; at the left with the rate board over it."""
    org, green = (232, 120, 84), (40, 132, 98)
    p = lambda z: V3(x + lean * z, y, z)  # noqa: E731
    lathe("Enamel", (x, y), [(0.10, 0.0), (0.10, 0.02), (0.05, 0.05), (0.0, 0.05)], (70, 66, 62), 0.6, 14)
    tube("Enamel", [p(0.03), p(0.52)], 0.036, org, 0.5, 10)
    tube("Enamel", [p(0.52), p(1.06)], 0.041, green, 0.5, 10)
    tube("Enamel", [p(1.06), p(1.13)], 0.036, org, 0.5, 10)
    for k, ch in enumerate("VALET"):
        for s in (1, -1):
            a = p(0.94 - 0.095 * k)
            f = Facet((a[0] - 0.022 * s, a[1] - 0.043 * s), (a[0] + 0.022 * s, a[1] - 0.043 * s))
            sign(ch, f.place(0.002, a[2], 0.0), 0.062, 0.040, "Arial Bold.ttf", face=(238, 240, 238), depth=0.002)
    if not tall:
        return
    tube("Enamel", [(x + 0.07, y, 0.02), (x + 0.07, y, 2.44)], 0.022, STEEL, 0.4, 8)
    f = Facet((x - 0.10, y - 0.03), (x + 0.24, y - 0.03))
    w, z0, z1, r = f.L, 1.93, 2.42, 0.035
    o = arc_(w - r, z0 + r, r, r, -90, 0, 4) + arc_(w - r, z1 - r, r, r, 0, 90, 4) + arc_(r, z1 - r, r, r, 90, 180, 4) + arc_(r, z0 + r, r, r, 180, 270, 4)
    red = (208, 74, 84)
    f.shape("Enamel", [o], 0.002, red, 0.4, back=-0.002)
    k = 0.012
    f.shape("Enamel", [[(k + (u) * (w - 2 * k) / w, z0 + k + (z - z0) * (z1 - z0 - 2 * k) / (z1 - z0)) for u, z in o]], 0.004, (242, 242, 240), 0.4)
    Facet((x + 0.24, y - 0.027), (x - 0.10, y - 0.027)).shape("Enamel", [o], 0.0, (170, 172, 172), 0.4)
    for t, z, h, ln in (("VALET", 2.315, 0.060, 0.20), ("PARKING", 2.225, 0.060, 0.27), ("24 HOURS", 2.150, 0.045, 0.23), ("15 MIN MAX", 2.085, 0.040, 0.25), ("TOW-AWAY ZONE", 1.955, 0.022, 0.24)):
        sign(t, f.place((w - ln) / 2, z, 0.0045), h, ln, "Arial Bold.ttf", face=red, depth=0.0015)
    f.shape("Enamel", [[(0.09, 2.017), (0.20, 2.017), (0.20, 1.998), (0.255, 2.027), (0.20, 2.056), (0.20, 2.037), (0.09, 2.037)]], 0.006, red, 0.4)


def palms():
    for k, (x, y, h, lean, fr) in enumerate(M.PALMS):
        coconut(x, y, h, lean, fr, 20)
        b, t = V3(x, y, 0), V3(x + lean[0], y + lean[1], h)
        n = 13 if k else 9                                                                 # strings of small lamps wound up the trunk
        pts = []
        for i in range(n * 8 + 1):
            u = 0.10 + 0.72 * i / (n * 8)
            r = 0.135 + 0.17 * math.exp(-u * h / 0.45)
            c = b + (t - b) * u + V3(lean[0], lean[1], 0) * (-0.55 * u * (1 - u))
            a = 2 * PI * i / 8
            pts.append(c + V3(r * math.cos(a), r * math.sin(a), 0))
        tube("Enamel", pts, 0.006, (32, 40, 36), 0.6, 3)
        for p in pts[::4]:
            box("Enamel", tuple(p - 0.012), tuple(p + 0.012), (206, 206, 196), 0.4, "xXyYzZ")
        if k:                                                                                 # two green spots clamped to the taller one, a conduit up to them
            z = 3.35
            c = b + (t - b) * (z / h)
            for s in (-1, 1):
                a = c + V3(0.11 * s, -0.05, 0)
                q = c + V3(0.42 * s, -0.12, 0.0)
                tube("Enamel", [a, q], 0.016, (46, 84, 72), 0.5, 6)
                d = V3(0.22 * s, 0.0, 0.42 if s < 0 else -0.40)
                d = d / np.linalg.norm(d)
                tube("Enamel", [q - d * 0.10, q - d * 0.07, q + d * 0.04, q + d * 0.16], [0.035, 0.06, 0.075, 0.105], (58, 112, 92), 0.45, 12)
            rbox("Enamel", (c[0] + 0.12, c[1] - 0.10, z - 0.42), (c[0] + 0.27, c[1] + 0.02, z - 0.24), (190, 194, 190), 0.5, 0.01, True)
            tube("Enamel", [(x + 0.16, y - 0.14, 0.0), (c[0] + 0.15, c[1] - 0.12, 1.5), (c[0] + 0.16, c[1] - 0.10, z - 0.42)], 0.017, (176, 180, 178), 0.5, 6)


# --- Passages, sides, alley --------------------------------------------------------------------------------------------------------------------------
def sides():
    # the north side's glazed door with its small panes over it, a grey plate, a letter box
    y0, y1, z0, zt, z1 = M.NORTH_DOOR
    h = (north(y0), north(y1), z0, z1)
    reveal(BODY, h, 0.10)
    f = BODY.facet(h[0], h[1], -0.10)
    c = (214, 216, 212)
    frame_(f, 0, f.L, z0, z1, 0, 0.055, 0.05, c)
    f.box("Enamel", 0, f.L, zt, zt + 0.06, 0, 0.05, c, 0.42, "oTB")
    pane(f, 0.055, f.L - 0.055, zt + 0.06, z1 - 0.055, 0.008, room(True, "dark"))
    for i in range(1, 4):
        f.box("Enamel", 0.055 + (f.L - 0.11) * i / 4 - 0.01, 0.055 + (f.L - 0.11) * i / 4 + 0.01, zt + 0.06, z1 - 0.055, 0, 0.03, c, 0.42, "olr")
    for i in range(1, 3):
        z = zt + 0.06 + (z1 - zt - 0.115) * i / 3
        f.box("Enamel", 0.055, f.L - 0.055, z - 0.01, z + 0.01, 0, 0.026, c, 0.42, "oTB")
    glass_doors(f, 0.055, f.L - 0.055, z0 + 0.02, zt, 1, 0.0, (206, 208, 204), alpha=room(True, "dark"))
    box("Stone", (W, y0 - 0.15, 0.0), (W + 0.62, y1 + 0.15, 0.20), (186, 180, 170), 0.3, "XyYZ")
    box("Stone", (W, y0 - 0.15, 0.0), (W + 0.32, y1 + 0.15, z0), (190, 184, 174), 0.3, "XyYZ")
    g = Facet((W, 0), (W, D))
    g.box("Enamel", 2.30, 2.66, 1.49, 1.94, 0, 0.02, (128, 134, 140), 0.4, "olrTB")
    wave_logo(g, 2.38, 1.68, 0.20, 0.16, 0.022, (52, 116, 170))
    for i in range(3):
        g.quad("Enamel", 2.36, 2.60, 1.54 + 0.035 * i, 1.555 + 0.035 * i, 0.022, (220, 224, 226), 0.4)
    g.box("Enamel", 2.18, 2.30, 1.50, 1.80, 0, 0.09, (232, 232, 228), 0.45, "olrTB")
    g.box("Enamel", 2.55, 2.67, 2.10, 2.42, 0, 0.10, (222, 220, 212), 0.45, "olrTB")
    for y, z in ((7.3, 2.95), (15.2, 3.0), (26.2, 2.9)):                                         # lamps
        lamp(g, y, z, "globe")
    # pipes, meters and air conditioners (est)
    s = Facet((0, D), (0, 0))
    U = lambda y: D - y  # noqa: E731
    for y in (4.9, 11.6, 21.2, 30.9):
        s.tube("Enamel", [(U(y), 0.05, 0.06), (U(y), TOP - 0.7, 0.06)], 0.045, tone((226, 226, 222), 0.02), 0.5, 8)
    for y in (8.9, 19.4, 30.3):
        g.tube("Enamel", [(y, 0.05, 0.06), (y, TOP - 0.7, 0.06)], 0.045, tone((226, 226, 222), 0.02), 0.5, 8)
    for y, z in ((7.0, 5.0), (13.9, 8.0), (18.6, 5.0), (23.6, 8.0), (28.4, 5.0)):
        ac_unit(s, U(y), z)
    for y, z in ((11.2, 8.0), (20.6, 5.0), (30.2, 8.0)):
        ac_unit(g, y, z)
    for y, z0_, z1_ in ((3.0, 2.2, 2.75), (6.4, 2.2, 2.75), (16.6, 2.1, 2.7), (25.2, 2.1, 2.7)):
        louvre(s, U(y) - 0.45, U(y) + 0.45, z0_, z1_, 0.0, (226, 226, 220), 0.03)
    for y in np.arange(2.2, 37.5, 2.4):                                                           # rows of vent holes under the parapet
        for ff, u in ((s, U(y)), (g, y)):
            for i in range(4):
                ff.shape("Enamel", [[(u + 0.09 * i + 0.022 * math.cos(t), 11.25 + 0.022 * math.sin(t)) for t in np.linspace(0, 2 * PI, 9)[:-1]]], 0.003, (70, 68, 64), 0.8)
    # standpipe and bin at the mouth of the left passage
    red = (204, 48, 44)
    px, py = -0.24, 0.62
    tube("Enamel", [(px, py, 0.0), (px, py, 0.98)], 0.055, red, 0.45, 12)
    tube("Enamel", [(px, py, 0.98), (px, py + 0.10, 1.10), (px, py + 0.55, 1.10), (px + 0.2, py + 0.6, 1.10)], 0.055, red, 0.45, 12)
    for sx in (-1, 1):
        tube("Enamel", [(px, py, 0.86), (px + 0.10 * sx, py - 0.13, 0.84)], 0.045, red, 0.45, 10)
        tube("Enamel", [(px + 0.10 * sx, py - 0.13, 0.84), (px + 0.125 * sx, py - 0.165, 0.833)], 0.055, (192, 188, 180), 0.3, 12)
    x0, y0_ = -0.98, 1.35
    rbox("Enamel", (x0, y0_, 0.10), (x0 + 0.62, y0_ + 0.72, 1.02), (32, 34, 36), 0.55, 0.05)
    rbox("Enamel", (x0 - 0.02, y0_ - 0.04, 1.02), (x0 + 0.64, y0_ + 0.76, 1.10), (38, 40, 42), 0.5, 0.03)
    for dy in (0.1, 0.62):
        for x in (x0 - 0.02, x0 + 0.64):
            tube("Enamel", [(x - 0.03, y0_ + dy, 0.13), (x + 0.03, y0_ + dy, 0.13)], 0.12, (24, 24, 26), 0.7, 12)
    # the alley
    b = Facet((W, D), (0, D))
    R = lambda x: W - x  # noqa: E731
    b.box("Enamel", R(4.0), R(3.35), 0.9, 2.1, 0, 0.18, (232, 232, 228), 0.45, "olrTB")
    b.box("Enamel", R(4.75), R(4.25), 1.1, 1.8, 0, 0.14, (206, 206, 200), 0.45, "olrTB")
    b.tube("Enamel", [(R(11.6), 4.35, 0.05), (R(4.1), 4.35, 0.05), (R(3.7), 4.25, 0.05), (R(3.7), 2.1, 0.05)], 0.022, (208, 208, 202), 0.45, 7)
    for x in (3.55, 3.85):
        b.tube("Enamel", [(R(x), 2.1, 0.06), (R(x), TOP - 0.3, 0.06)], 0.025, (214, 214, 210), 0.45, 7)
    for x, z in ((1.6, 2.75), (8.3, 2.75), (6.1, 4.2)):
        lamp(b, R(x), z, "globe")
    for u in (R(9.2), R(5.0), R(2.4)):
        for i in range(4):
            b.shape("Enamel", [[(u + 0.09 * i + 0.022 * math.cos(t), 11.3 + 0.022 * math.sin(t)) for t in np.linspace(0, 2 * PI, 9)[:-1]]], 0.003, (70, 68, 64), 0.8)
    for x in (3.1, 4.95, 7.3, 9.2):                                                                  # yellow bollards
        tube("Enamel", [(x, D + 0.55, 0.0), (x, D + 0.55, 0.98)], 0.07, (226, 184, 48), 0.5, 12)
    b.box("Enamel", R(9.3), R(9.12), 3.3, 3.42, 0, 0.16, (230, 230, 228), 0.4, "olrTB")


def wavy(path, s0, s1, z, w=0.032, a=0.016, ln=0.62, colour=None):
    """A thin wavy painted line."""
    n = max(2, int((s1 - s0) / 0.075))
    for k in range(n):
        p, q = s0 + (s1 - s0) * k / n, s0 + (s1 - s0) * (k + 1) / n
        i = path.seg((p + q) / 2)
        if not path.segs[i].line:
            continue
        zp, zq = (z + a * math.sin(2 * PI * s / ln) for s in (p, q))
        G.poly("Stucco", [path.P(p, zp - w / 2, 0.004, i), path.P(q, zq - w / 2, 0.004, i), path.P(q, zq + w / 2, 0.004, i), path.P(p, zp + w / 2, 0.004, i)], dirty(M.PALE, 0.10 * vn(p * 2)), 0.12, want=path.N((p + q) / 2, i))


def top():
    """Parapets, roof, stair house, machines (roof est, from the satellite)."""
    for s0, s1 in ((0, front(B0)), (front(B1), BODY.length)):
        strip(BODY, s0, s1, ROOF, TOP, -0.22, "Stucco", dirty(M.WALL, 0.22), 0.2, out=False)
        band(BODY, s0, s1, [(0.0, TOP - 0.085), (0.028, TOP - 0.080), (0.028, TOP - 0.048)], M.COPING, caps=False)                    # the thin brown line
        band(BODY, s0, s1, [(0.028, TOP - 0.048), (0.030, TOP - 0.010), (0.018, TOP), (-0.24, TOP), (-0.24, TOP - 0.05)], M.WALL)
    for s0, s1 in ((south(7.5), front(B0)), (front(B1), north(7.5))):
        for z in (TOP - 0.17, TOP - 0.275):
            wavy(BODY, s0 + 0.03, s1 - 0.03, z)
    n, m = 8, 22
    x0, x1, y0, y1 = 0.2, W - 0.2, 0.2, D - 0.2
    for i in range(n):
        for j in range(m):
            a, b, c, d = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n, y0 + (y1 - y0) * j / m, y0 + (y1 - y0) * (j + 1) / m
            G.poly("Stucco", [(a, c, ROOF), (b, c, ROOF), (b, d, ROOF), (a, d, ROOF)], [dirty(STYLE.roof, 0.05 + 0.42 * noise2(x * 0.45, y * 0.38)) for x, y in ((a, c), (b, c), (b, d), (a, d))], 0.3, want=Z)
    for j in range(1, 12):                                                                               # felt laps
        y = D * j / 12
        box("Stucco", (0.25, y - 0.03, ROOF), (W - 0.25, y + 0.03, ROOF + 0.008), (176, 160, 134), 0.35, "yYZ")
    bulkhead(7.4, 32.2, 11.7, 37.9, ROOF, 2.55, M.WALL)
    bulkhead(8.6, 9.0, 10.9, 11.3, ROOF, 1.7, M.WALL)
    q = Facet((7.4, 32.2), (11.7, 32.2))
    frame_(q, 0.7, 1.6, ROOF + 0.05, ROOF + 2.1, 0, 0.05, 0.05, (226, 226, 222))
    q.quad("Enamel", 0.75, 1.55, ROOF + 0.05, ROOF + 2.05, 0.02, (222, 222, 218), 0.5)
    for i, (x, y) in enumerate(((1.4, 29.6), (2.9, 29.8), (4.4, 29.5), (1.5, 31.8), (3.1, 32.0), (4.7, 31.9), (1.6, 34.2), (3.3, 34.3), (5.0, 34.1), (6.2, 28.4))):
        rooftop(x - 0.45, y - 0.45, ROOF, 0.9 + 0.12 * (i % 3), 0.9, 0.85 + 0.1 * (i % 2))
    for x in (0.62, 0.86, 1.05):
        tube("Enamel", [(x, 4.0, ROOF + 0.14), (x, 29.0 + x, ROOF + 0.14)], 0.032, (206, 204, 198), 0.5, 7)
    for y in np.arange(5.0, 29.0, 3.0):
        box("Stucco", (0.52, y, ROOF), (1.16, y + 0.12, ROOF + 0.105), (120, 104, 84), 0.4, "xXyYZ")
    for x, y in ((5.2, 6.8), (3.4, 14.5), (7.6, 18.2), (4.2, 23.6), (9.8, 26.0)):
        cyl("Enamel", x, y, 0.09, ROOF, ROOF + 0.55, (198, 196, 190), 0.5, None, 10)
        cyl("Enamel", x, y, 0.15, ROOF + 0.55, ROOF + 0.63, (188, 186, 180), 0.5, None, 12)
    for x, y in ((6.8, 13.0), (4.6, 19.6)):
        rbox("Enamel", (x, y, ROOF), (x + 0.9, y + 0.9, ROOF + 0.45), (214, 212, 206), 0.5, 0.02)
        lathe("Enamel", (x + 0.45, y + 0.45), [(0.30, ROOF + 0.45), (0.34, ROOF + 0.70), (0.20, ROOF + 0.82), (0, ROOF + 0.84)], (196, 198, 196), 0.35, 14)


# --- The ground -------------------------------------------------------------------------------------------------------------------------------------------
def slabs(x0, x1, ya, yb, nx, ny, colour, z=0.03, low=None, stain=0.22, cut=3):
    """Scored concrete, each slab its own tone, blotched. ya, yb: the near and far edges, numbers or f(x)."""
    fa, fb = (q if callable(q) else (lambda x, q=q: q) for q in (ya, yb))
    pt = lambda i, j: ((lambda x: (x, fa(x) + (fb(x) - fa(x)) * j))(x0 + (x1 - x0) * i))  # noqa: E731
    for i in range(nx):
        for j in range(ny):
            c = tone(colour, 0.045, 0.012)
            bed = [pt((i + a) / nx, (j + b) / ny) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
            G.poly("Stone", [(*p, z - 0.010) for p in bed], L(colour) * 0.32, 0.35, want=Z)
            uvo = (RNG.random(), RNG.random())
            e = 0.0035
            for a in range(cut):
                for b in range(cut):
                    q = []
                    for u, v in ((a, b), (a + 1, b), (a + 1, b + 1), (a, b + 1)):
                        x, y = pt((i + u / cut) / nx, (j + v / cut) / ny)
                        x += e if u == 0 else -e if u == cut else 0
                        y += (e if v == 0 else -e if v == cut else 0) * (1 if fb(x) > fa(x) else -1)
                        q.append((x, y))
                    cs = [dirty(c, stain * max(0.0, noise2(x * 0.7, y * 0.7) * 0.9 + noise2(x * 2.7 + 9, y * 2.7) * 0.6 - 0.42), low or (120, 84, 76)) for x, y in q]
                    G.poly("Stone", [(*p, z) for p in q], cs, 0.22, uvo=uvo, want=Z)


KW = 0.27                                                                                               # the kerb's width


def grounds():
    x0, _, x1, y1 = M.LOT
    ky = lambda x: float(deco.kerb_y(M, x) or -8.9)  # noqa: E731
    slabs(x0, x1, lambda x: ky(x) + KW, M.PORCH, 11, 6, M.WALK, cut=5, stain=0.75, low=(204, 140, 112))
    grey = (196, 184, 172)
    slabs(x0, 0.0, M.PORCH, D, 1, 24, grey, low=(110, 98, 86))
    slabs(W + 0.02, x1, M.PORCH, D, 1, 24, grey, low=(110, 98, 86))
    slabs(x0, x1, D, y1 + 0.9, 8, 1, (168, 162, 152), low=(96, 90, 84)) if y1 > D else None
    n = 30
    for k in range(n):                                                                                       # the kerb, painted yellow, scuffed
        a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
        ka, kb = ky(a), ky(b)
        cs = [dirty(tone(M.KERB, 0.04), 0.05 + 0.50 * max(0, noise2(x * 1.7, 3.3 + w) - 0.40), (160, 124, 84)) for x, w in ((a, 0), (b, 0), (b, 2), (a, 2))]
        G.poly("Stone", [(a, ka, 0.03), (b, kb, 0.03), (b, kb + KW, 0.03), (a, ka + KW, 0.03)], cs, 0.2, want=Z)
        G.poly("Stone", [(a, ka, -0.14), (b, kb, -0.14), (b, kb, 0.03), (a, ka, 0.03)], [c * 0.86 for c in cs], 0.3, want=(0, -1, 0))
        G.poly("Stone", [(a, ka + KW, 0.0), (b, kb + KW, 0.0), (b, kb + KW, 0.03), (a, ka + KW, 0.03)], (120, 96, 80), 0.3, want=(0, 1, 0))
    for (x, y, *_), (a, b) in zip(M.PALMS, ((-1.62, 0.0), (13.10, 14.52))):                                 # the palms' beds: packed grit
        for i in range(4):
            for j in range(4):
                u0, u1, v0, v1 = a + (b - a) * i / 4, a + (b - a) * (i + 1) / 4, y - 0.75 + 0.375 * j, y - 0.75 + 0.375 * (j + 1)
                G.poly("Stone", [(u0, v0, 0.036), (u1, v0, 0.036), (u1, v1, 0.036), (u0, v1, 0.036)], [dirty((142, 136, 126), 0.5 * noise2(u * 3, v * 3), (98, 92, 84)) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], 0.45, want=Z)
    lathe("Stone", (4.4, -4.1), [(0.28, 0.031), (0.265, 0.035), (0.0, 0.0355)], (128, 112, 104), 0.35, 22)              # covers in the walk
    G.poly("Stone", [(9.4, -6.9, 0.034), (9.95, -6.9, 0.034), (9.95, -6.45, 0.034), (9.4, -6.45, 0.034)], (150, 128, 118), 0.35, want=Z)
    dark = (150, 142, 132)
    for x, s in ((x0, -1), (x1, 1)):
        k = ky(x)
        G.poly("Stone", [(x, k, -0.14), (x, y1, -0.14), (x, y1, 0.017), (x, k, 0.017)], dark, 0.3, want=(s, 0, 0))
    for a, b in ((x0, 0.0), (W, x1)):
        G.poly("Stone", [(a, y1, -0.14), (b, y1, -0.14), (b, y1, 0.017), (a, y1, 0.017)], dark, 0.3, want=(0, 1, 0))


def street():
    bin_(0.26, -5.46)
    valet(-0.13, -5.83, True)
    valet(5.66, -5.66, lean=-0.05)


def model():
    parts = (walls, eyebrows, bay_wall, fin, canopy, lambda: cast_panel(*M.RELIEF[0]), lambda: cast_panel(*M.RELIEF[1]), doorway, lambda: shop_window(False), lambda: shop_window(True),
             numbers, porch, sides, top, street, palms, grounds)
    for part in parts:
        part()
        if os.environ.get("BL_COUNT"):
            print("COUNT", part.__name__, G.count())


V = standard_views(W, H, D)
V["day"] = dict(eye=(W + 1.0, -19.5, 1.75), at=(6.6, 0.0, 6.0), fov=46)
V["front"] = dict(eye=(W / 2, -36.0, 4.2), at=(W / 2, 0, 6.5), fov=26)
V["street"] = dict(eye=(-3.6, -11.6, 1.7), at=(6.6, -1.0, 4.9), fov=66)
V["close"] = dict(eye=(4.4, -8.0, 1.65), at=(7.4, 0.0, 2.7), fov=56)
V["left"] = dict(eye=(-15.0, -16.0, 9.0), at=(4.0, 8.0, 6.0), fov=50)
V["north"] = dict(eye=(W + 20.0, 6.0, 8.0), at=(W, 16.0, 5.0), fov=72)
V["south"] = dict(eye=(-20.0, 10.0, 8.0), at=(0.0, 18.0, 5.0), fov=72)
V["aerial"] = dict(eye=(W + 16.0, -22.0, 28.0), at=(W * 0.5, 9.0, 6.0), fov=42)
V["above"] = dict(eye=(W * 0.5 - 14.0, 12.0, 42.0), at=(W * 0.5, 16.0, 6.0), fov=52)
V["back"] = dict(eye=(W * 0.5 + 5.0, D + 14.0, 6.0), at=(W * 0.5, D, 5.0), fov=62)
V["door"] = dict(eye=(6.3, -6.6, 1.65), at=(6.2, 0.0, 1.75), fov=46)
V["fin"] = dict(eye=(9.8, -9.0, 5.5), at=(6.2, 0.0, 9.0), fov=52)
V["shop"] = dict(eye=(11.6, -6.2, 1.6), at=(10.8, 0.4, 2.1), fov=46)
V["shopl"] = dict(eye=(0.6, -7.2, 1.6), at=(2.2, 0.0, 1.8), fov=46)
V["corner"] = dict(eye=(W + 8.5, -7.5, 1.7), at=(W - 0.4, 1.0, 5.2), fov=56)
V["porch"] = dict(eye=(1.0, -6.0, 2.6), at=(3.6, -0.9, 0.8), fov=50)
V["z_cast"] = dict(eye=(8.0, -4.4, 1.65), at=(7.98, 0.0, 1.55), fov=36)
V["z_bin"] = dict(eye=(0.6, -8.2, 1.7), at=(0.26, -5.46, 0.6), fov=36)
V["z_lip"] = dict(eye=(9.6, -6.0, 1.7), at=(7.6, -0.6, 3.6), fov=40)
V["z_shopl"] = dict(eye=(-5.0, -1.0, 1.8), at=(0.3, 0.8, 2.1), fov=40)
V["z_shopr"] = dict(eye=(W + 5.0, -1.6, 1.8), at=(W - 0.3, 0.8, 2.1), fov=40)
V["z_step"] = dict(eye=(4.6, -4.2, 1.6), at=(6.95, -1.3, 0.2), fov=26)
V["match"] = M.CAMERAS["MO"]
V["match_s"] = M.CAMERAS["SO"]
V["match_n"] = M.CAMERAS["NO"]
for k_, c_ in M.CAMERAS.items():
    if k_ not in ("MO", "SO", "NO"):
        V["match_" + k_] = c_

run(model, V, clear={i for i, *_ in deco.neighbours(M, 90)} if os.environ.get("BL_CLEAR") else ())
