"""The Boulevard Hotel, 740 Ocean Drive, in Blender: sizes and sources are in boulevard.py.

  Tools/landmarks/bl.sh boulevard [--reuse] [--draft] [--audit] --render day front street close night night_street night_close match
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boulevard as M  # noqa: E402
from deco_kit import *  # noqa: E402,F403
from deco_kit import G, RNG, deco, np, math, PI, Z, _font_shapes, _lay_out  # noqa: E402
from kit import offset_polyline  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.geometry import tessellate_polygon  # noqa: E402

W, D, H, TOP, FL, ROOF = M.W, M.D, M.H, M.TOP, M.FL, M.ROOF
begin(M, seed=1941, wall=M.WALL, trim=M.WALL, frame=M.FRAME, glass=(120, 134, 134), lit=0.22, roof=(208, 208, 204), drips=(TOP, 8.05, 4.95))

BODY = Path.plan([(0, D), (0, 0), (W, 0), (W, D)])
south = lambda y: BODY.S(0, D - y)  # noqa: E731
front = lambda x: BODY.S(1, x)  # noqa: E731
north = lambda y: BODY.S(2, y)  # noqa: E731
rear = lambda x: BODY.S(3, W - x)  # noqa: E731
F0 = Facet((0, 0), (W, 0))              # the front's plane: u = x
WHITE, STEEL, BLACK, BRONZE = (242, 242, 240), (178, 180, 182), (28, 28, 30), (92, 82, 68)
V3 = lambda *q: np.array(q, float)  # noqa: E731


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


def prismed(outline, z0, z1, colour, kind="Stucco", e=0.012, wear=0.12, under=None, top=None, alpha=0.12):
    """A slab over a plan outline, its edges eased, its faces streaked."""
    P = Path.plan(outline, arris=0.012)
    band(P, 0, P.length, [(-e, z0), (0, z0 + e), (0, z1 - e), (-e, z1)], colour, kind, wear=wear, alpha=alpha)
    deck(P.outline(-e), z1, dirty(top or colour, 0.14), kind, 0.2)
    deck(P.outline(-e), z0, under or colour, kind, alpha, down=True)


def bends(loop, r=0.02, closed=True):
    """A line with its corners rounded, as glass is bent (the kit's tube cannot turn a sharp one)."""
    loop = [tuple(q) for q in loop]
    loop = [q for k, q in enumerate(loop) if (k == 0 and not closed) or math.dist(q, loop[k - 1]) > 1e-4]
    out, n = [], len(loop)
    for k in range(n):
        b = np.array(loop[k])
        if not closed and k in (0, n - 1):
            out.append(tuple(b))
            continue
        a, c = np.array(loop[k - 1]), np.array(loop[(k + 1) % n])
        u, v = a - b, c - b
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        turn = math.pi - math.acos(max(-1, min(1, u @ v / (lu * lv))))
        if turn < 0.5:
            out.append(tuple(b))
            continue
        e = min(r, 0.45 * lu, 0.45 * lv)
        p, q = b + u / lu * e, b + v / lv * e
        for t in ((0, 0.33, 0.67, 1) if turn > 1.2 else (0, 0.5, 1)):
            out.append(tuple(p * (1 - t) ** 2 + b * 2 * t * (1 - t) + q * t * t))
    return out


def inset(loop, d):
    """A closed loop moved d into the letter, point for point."""
    q = offset_polyline(list(loop) + [loop[0], loop[1]], d)[1:-1]
    return [tuple(v) for v in q[-1:] + q[:-1]]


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


# --- Windows ------------------------------------------------------------------------------------------------
def lights3(f, units, z0, z1, looks, lit, frame=None, d=0.0, rows=3):
    """White frames of three lights one over the other. units: the panes' (u0, u1); looks, one a unit: a style
    of room(), "white" (a closed pale blind) or (share, left style, right style); a "+" before it: a white strip
    of blind in the top light."""
    c = tone(frame or M.FRAME, 0.012, 0.004)
    L_ = f.L
    lo, hi = z0 + 0.065, z1 - 0.065
    edges = [0.0] + [q for u in units for q in u] + [L_]
    for k in range(0, len(edges), 2):
        f.box("Enamel", edges[k], edges[k + 1], z0, z1, d, d + 0.055, c, 0.4, "olr")
    alpha = {s: room(lit, s) for s in ("dark", "curtain", "blind")}
    for (a, b), look in zip(units, looks):
        for p, q in ((z0, lo), (hi, z1)):
            f.box("Enamel", a, b, p, q, d, d + 0.055, c, 0.4, "oTB")
        w = 0.024                                                                    # the sash, set back in its frame
        for p, q in ((a, a + w), (b - w, b)):
            f.box("Enamel", p, q, lo, hi, d, d + 0.034, c, 0.4, "olr")
        for p, q in ((lo, lo + w), (hi - w, hi)):
            f.box("Enamel", a + w, b - w, p, q, d, d + 0.034, c, 0.4, "oTB")
        a, b, p, q = a + w, b - w, lo + w, hi - w
        for r in range(1, rows):
            z = p + (q - p) * r / rows
            f.box("Enamel", a, b, z - 0.012, z + 0.012, d, d + 0.03, c, 0.4, "oTB")
        strip_ = isinstance(look, str) and look.startswith("+")
        look = look[1:] if strip_ else look
        split = p + (q - p) * 0.70 if strip_ else q
        if strip_:
            slats(f, a, b, split, q, d + 0.007)
        if look == "white":
            slats(f, a, b, p, split, d + 0.007)
        elif isinstance(look, tuple):
            m = a + (b - a) * look[0]
            for u0, u1, s in ((a, m, look[1]), (m, b, look[2])):
                pane(f, u0, u1, p, split, d + 0.007, alpha[s], tip=0.004)
        else:
            pane(f, a, b, p, split, d + 0.007, alpha[look], tip=0.004)


def slats(f, a, b, z0, z1, d):
    """A closed blind of pale slats behind glass (as shiny as the glass before it)."""
    n = max(2, round((z1 - z0) / 0.05))
    for k in range(n):
        p, q = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
        c = tone((186, 194, 196), 0.015)
        f.poly("Enamel", [(a, p, d), (b, p, d), (b, q, d), (a, q, d)], [c * 0.78, c * 0.78, c * 1.05, c * 1.05], 0.10)


def even(n, L_, edge=0.075, post=0.13):
    w = (L_ - 2 * edge - post * (n - 1)) / n
    return [(edge + (w + post) * k, edge + (w + post) * k + w) for k in range(n)]


# --- Walls ------------------------------------------------------------------------------------------------------
def walls():
    holes, make = [], []

    def add(h, deep, units, looks, lit, sill_=True):
        holes.append(h)
        make.append((h, deep, units, looks, lit, sill_))
    front_looks = [(["+curtain", "curtain", "curtain"], False), ([(0.5, "curtain", "dark"), "dark", (0.42, "dark", "curtain")], False),
                   (["+curtain", "+curtain", "curtain"], True), (["white", "white", "white"], False)]
    for i, (z0, z1) in enumerate(M.WIN_Z):
        for j, (x0, x1) in enumerate(M.WINDOWS):
            looks, lit = front_looks[2 * i + j]
            add((front(x0), front(x1), z0, z1), 0.10, [(a - x0, b - x0) for a, b in M.UNITS[j]], looks, lit)
    for z0, z1 in M.BOX_Z:
        holes.append((front(M.BOX["open"][0]), front(M.BOX["open"][1]), z0 + 0.185, z1 - 0.175))
    any_look = lambda: RNG.choice(["dark", "curtain", "+curtain", "+dark", "white", "curtain"])  # noqa: E731

    def side(at, y0, y1, z0, z1, small=False):
        a, b = sorted((at(y0), at(y1)))
        n = 1 if small or b - a < 1.0 else 2
        k = any_look()
        add((a, b, z0, z1), 0.10, even(n, b - a), [k] * n, None)
    for y0, y1, z0, z1 in M.NORTH:                                                       # measured from N
        side(north, y0, y1, z0, z1)
    lows = ((5.04, 6.33), (8.14, 9.45))
    for z0, z1 in lows:                                                                   # est, after the same pattern
        for y0, y1 in ((9.2, 10.9), (13.4, 15.1), (18.4, 20.1), (23.0, 24.7), (27.6, 29.3), (31.8, 33.5), (35.4, 36.9)):
            side(north, y0, y1, z0, z1)
        for y in (11.9, 16.4, 21.5, 26.1, 30.4):
            side(north, y, y + 0.5, z0 + 0.36, z1 - 0.12, True)
        for y0, y1 in ((1.15, 2.65), (9.0, 10.6), (13.6, 15.2), (18.6, 20.2), (22.6, 24.2), (27.0, 28.6), (31.0, 32.5), (34.5, 36.0)):
            side(south, y0, y1, z0, z1)
        for y in (4.4, 11.8, 16.8, 25.4, 29.6):
            side(south, y, y + 0.5, z0 + 0.36, z1 - 0.12, True)
        for x0, x1 in ((1.85, 2.70), (5.95, 7.05), (9.0, 10.4)):                             # the alley (A1, A2)
            side(rear, x0, x1, z0, z1)
        side(rear, 7.75, 8.40, z0 + 0.95, z1 + 0.65, True)
    for y0, y1 in ((12.0, 13.6), (19.0, 20.6), (28.0, 29.6)):
        side(north, y0, y1, 1.6, 2.75)
        side(south, y0 + 0.8, y1 + 0.8, 1.6, 2.75)
    side(rear, 1.85, 2.70, 1.9, 3.35)
    for y0, y1, z0, z1 in M.BLOCKS:
        holes.append((north(y0), north(y1), z0, z1))
    # doors: north, south, alley
    doors = [(north(7.9), north(8.85), 0.05, 2.25, (206, 208, 206)), (north(25.0), north(25.95), 0.05, 2.25, (206, 208, 206)), (south(8.2), south(7.2), 0.05, 2.2, (206, 208, 206)),
             (rear(8.7), rear(7.9), 0.05, 2.15, (238, 238, 236)), (rear(7.1), rear(5.7), 0.05, 2.35, (112, 136, 160)), (rear(5.6), rear(4.9), 0.05, 2.2, (224, 222, 214)), (rear(11.4), rear(9.05), 0.05, 2.6, None)]
    holes += [q[:4] for q in doors]
    holes += [(front(M.SHOP[0]), front(M.SHOP[1]), FL, 3.10), (front(M.DOOR[0]), front(M.DOOR[1]), FL, 3.0)]
    joint = (212, 206, 203)
    f0, f1 = south(M.TERRACE), north(M.TERRACE)
    wall(BODY, f0, f1, 0, TOP, holes, paint=[(front(0.30), front(7.78), 4.826, 4.835, joint)])
    wall(BODY, f1, BODY.length, 0, TOP, holes, step=(1.0, 0.8))
    wall(BODY, 0, f0, 0, TOP, holes, step=(1.0, 0.8))
    strip(BODY, 0, BODY.length, -0.35, 0.001, 0.0, "Stucco", dirty(M.WALL, 0.3), 0.3)
    for h, deep, units, looks, lit, sill_ in make:
        reveal(BODY, h, deep)
        f = BODY.facet(h[0], h[1], -deep)
        lights3(f, units, h[2], h[3], looks, lit)
        sill(BODY, h[0], h[1], h[2], 0.035, 0.05, 0.09, M.WALL, 0.03)
    for y0, y1, z0, z1 in M.BLOCKS:
        h = (north(y0), north(y1), z0, z1)
        reveal(BODY, h, 0.05)
        block_wall(BODY.facet(h[0], h[1], -0.05), 0, h[1] - h[0], z0, z1, 0.19, (206, 218, 214))
    for k, h in enumerate(doors):
        reveal(BODY, h, 0.12)
        f = BODY.facet(h[0], h[1], -0.11)
        c = h[4]
        if c is None:                                                                 # the open loading bay
            f.quad("Stucco", 0, f.L, h[2], h[3], 0, (30, 29, 28), 0.4)
            for u in np.linspace(0.12, f.L - 0.12, 12):
                f.box("Enamel", u - 0.008, u + 0.008, h[2], h[3], 0.03, 0.05, (90, 92, 92), 0.5, "olr")
            continue
        c = tone(c, 0.03)
        frame_(f, 0, f.L, h[2], h[3], -0.005, 0.05, 0.06, c, 0.5)
        f.quad("Enamel", 0.05, f.L - 0.05, h[2], h[3] - 0.05, 0.004, c, 0.5)
        f.box("Enamel", f.L - 0.17, f.L - 0.13, h[2] + 0.9, h[2] + 1.05, 0.004, 0.05, STEEL, 0.3)
        if k == 4:
            f.box("Enamel", f.L / 2 - 0.01, f.L / 2 + 0.01, h[2], h[3] - 0.05, 0.004, 0.012, (70, 84, 100), 0.5)
            sign("ENTRANCE", f.place(0.28, 1.72, 0.006), 0.10, f.L - 0.56, "Arial Bold.ttf", face=(238, 240, 240), depth=0.004)


def box_windows():
    """The bay's two windows: a red frame standing out on a white box, a deep white cheek round the glass."""
    b = M.BOX
    x0, x1, out, (o0, o1) = b["x0"], b["x1"], b["out"], b["open"]
    white = tone(M.WALL, 0.004)
    for (z0, z1), looks, lit, chair_ in zip(M.BOX_Z, ([(0.62, "curtain", "dark"), (0.40, "dark", "curtain")], [(0.45, "curtain", "dark"), "white"]), (False, True), (True, False)):
        p0, p1 = z0 + 0.185, z1 - 0.175
        lo = z0 - 0.085
        box_s(BODY, front(x0 + 0.012), front(x1 - 0.012), lo, z1 - 0.012, 0, out - 0.045, "Stucco", white, 0.12, "TBlr")
        box_s(BODY, front(x0 + 0.012), front(x1 - 0.012), lo, z0 + 0.02, 0, out - 0.045, "Stucco", white, 0.12, "o")
        c = tone(M.CORAL, 0.01)
        n = 5
        for u0, u1, q0, q1 in ((x0, o0, z0, z1), (o1, x1, z0, z1), (o0, o1, z0, p0), (o0, o1, p1, z1)):      # the red face, a little uneven
            for k in range(n):
                a, d_ = (q0 + (q1 - q0) * k / n, q0 + (q1 - q0) * (k + 1) / n) if q1 - q0 > 0.5 else (q0, q1)
                ua, ub = (u0, u1) if q1 - q0 > 0.5 else (u0 + (u1 - u0) * k / n, u0 + (u1 - u0) * (k + 1) / n)
                cs = [dirty(c, 0.02 + 0.10 * streak(u * 1.7 + z * 0.4), (244, 200, 196)) for u, z in ((ua, a), (ub, a), (ub, d_), (ua, d_))]
                F0.poly("Stucco", [(ua, a, out), (ub, a, out), (ub, d_, out), (ua, d_, out)], cs, 0.12)
        F0.box("Stucco", x0, x1, z0, z1, out - 0.06, out, c, 0.12, "lrTB")
        for u, s in ((o0, 1), (o1, -1)):                                                  # the cheeks: red to the wall's face, then white
            F0.poly("Stucco", [(u, p0, -0.10), (u, p0, out), (u, p1, out), (u, p1, -0.10)], white, 0.12, want=(s, 0, 0))
        for z, s, w in ((p0, 1, 0.10), (p1, -1, 0.0)):
            F0.poly("Stucco", [(o0, z, -0.10), (o1, z, -0.10), (o1, z, out), (o0, z, out)], dirty(white, w), 0.12, want=(0, s, 0))
        f = Facet((o0, 0.10), (o1, 0.10))
        lights3(f, [(a - o0, q - o0) for a, q in b["units"]], p0, p1, looks, lit)
        if chair_:                                                                      # the wicker headboard behind the glass
            gold, uc, zb = (158, 122, 56), 10.40 - o0, p0 + 0.10
            for rx, rz, r in ((0.62, 0.30, 0.009), (0.52, 0.235, 0.006), (0.30, 0.13, 0.007)):
                arc = [(uc + rx * math.cos(t), zb + rz * math.sin(t), 0.010) for t in np.linspace(0, PI, 15)]
                f.tube("Enamel", arc, r, gold, 0.3, 4)
            for t in np.linspace(0.12, PI - 0.12, 17):
                f.tube("Enamel", [(uc + 0.30 * math.cos(t), zb + 0.13 * math.sin(t), 0.010), (uc + 0.52 * math.cos(t), zb + 0.235 * math.sin(t), 0.010)], 0.004, gold, 0.3, 4)


# --- The bay's neon and its ship ------------------------------------------------------------------------------------
def trough():
    """The worn metal channel that climbs both sides of the bay and follows its steps, two tubes in it."""
    s = M.BAY
    e, t = 0.095, 0.115
    xl = [s[0][0] + 0.155, s[0][1] + e, s[1][1] + e]
    xr = [s[2][1] - e, s[3][1] - e, s[4][1] - 0.12]
    zt = [q[2] - t for q in s]
    line = [(xl[0], 3.42), (xl[0], zt[0]), (xl[1], zt[0]), (xl[1], zt[1]), (xl[2], zt[1]), (xl[2], zt[2]), (xr[0], zt[2]), (xr[0], zt[3]), (xr[1], zt[3]), (xr[1], zt[4]), (xr[2], zt[4]), (xr[2], 3.42)]
    pts = [line[0]]
    for a, b in zip(line[:-1], line[1:]):
        n = max(1, round(math.dist(a, b) / 0.42))
        pts += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n + 1)]
    w, deep = 0.056, 0.062
    at = lambda d: offset_polyline(pts, d)  # noqa: E731
    rails = {d: at(d) for d in (w, w - 0.012, -w + 0.012, -w)}

    def worn(q, k=0.0):
        v = vn(q[0] * 3.1 + q[1] * 2.3 + 40) * 0.6 + vn(q[0] * 9 + q[1] * 7.1) * 0.4
        c = L(M.TROUGH) * (1 - 0.55 * max(0.0, v - 0.35 + k)) + L((222, 204, 200)) * 0.55 * max(0.0, v - 0.35 + k)
        return dirty(c, 0.5 * max(0.0, vn(q[1] * 5.3 + 7) - 0.72), (110, 62, 48))

    def run_(a, b, da, db, want, k=0.0):
        for i in range(len(pts) - 1):
            q = [(*a[i], da), (*a[i + 1], da), (*b[i + 1], db), (*b[i], db)]
            ln = np.array(pts[i + 1]) - np.array(pts[i])
            nn = np.array([-ln[1], ln[0]]) / np.linalg.norm(ln)
            ww = (0, 0, 1) if want == 0 else (nn[0] * want, nn[1] * want, 0)
            F0.poly("Enamel", q, [worn(p, k) for p in q], 0.6, want=ww)
    run_(rails[w - 0.012], rails[-w + 0.012], 0.014, 0.014, 0, 0.1)
    for o, i, sg in ((w, w - 0.012, 1), (-w, -w + 0.012, -1)):
        run_(rails[o], rails[o], 0.0, deep, sg, 0.35)
        run_(rails[o], rails[i], deep, deep, 0, 0.4)
        run_(rails[i], rails[i], deep, 0.014, -sg)
    for d in (0.022, -0.022):
        q = bends(offset_polyline(line, d), 0.05, False)
        n = len(q)
        neon([F0.at(u, z, 0.045) for u, z in q], (255, 52, 72), 0.0105, False, 6)
        for k in range(0, len(pts), 3):                                                    # glass feet
            p = at(d)[k]
            F0.tube("Enamel", [(p[0], p[1], 0.012), (p[0], p[1], 0.045)], 0.005, (214, 212, 208), 0.2, 4)
        del n
    for x in (xl[0], xr[2]):
        F0.box("Enamel", x - 0.05, x + 0.05, 3.405, 3.50, 0.012, 0.075, (216, 210, 204), 0.6)


def ship():
    """The liner over the bay: a white plate cut to its outline, its glass dark today."""
    f, d = F0, 0.12
    pts = [tuple(p) for p in M.SHIP]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    f.shape("Stucco", [pts if area > 0 else pts[::-1]], d, (247, 246, 244), 0.15, back=0.02)
    grey, dark = (196, 190, 188), (84, 80, 80)
    glass = lambda line, r=0.0055: f.tube("Enamel", [(u, z, d + 0.028) for u, z in line], r, grey, 0.22, 5)  # noqa: E731
    word, w = _lay_out("BOULEVARD", 0.2, 0.22, 0.78)
    for off, strokes in word:
        for line, closed in strokes:
            q = [(9.19 + (p[0] + off) * 1.37 / w, 11.11 + p[1] * 0.19) for p in line]
            q = bends(q + ([q[0]] if closed else []), 0.02, False)
            glass(q)
    sign("Hotel", f.place(9.80, 10.90, d), 0.13, 0.42, "Brush Script.ttf", face=grey, side=grey, depth=0.02, alpha=0.3)
    glass([(9.72, 10.905), (10.0, 10.895), (10.36, 10.945)])
    glass([(8.90, 11.17), (9.35, 11.345), (9.86, 11.40), (10.42, 11.385)])                    # deck and hull
    glass([(8.90, 11.14), (9.05, 11.07), (9.17, 10.92)])
    for k, (u, z, h) in enumerate(((9.80, 11.47, 0.40), (9.95, 11.44, 0.36), (10.09, 11.42, 0.31))):            # three raked funnels
        q = [(u, z), (u + 0.105, z), (u + 0.145, z + h), (u + 0.03, z + h + 0.03)]
        f.shape("Stucco", [q], d + 0.03, (243, 242, 240), 0.15, back=d)
        f.tube("Enamel", [(*p, d + 0.045) for p in q], 0.006, grey, 0.22, 4, True)
    for a, b in (((8.95, 11.235), (9.72, 11.43)), ((9.02, 11.215), (9.72, 11.39)), ((10.22, 11.45), (10.50, 11.53)), ((10.30, 11.42), (10.40, 11.45))):       # its speed
        glass([a, b], 0.006)
    glass([(9.93, 11.95), (10.05, 11.90), (10.16, 11.80)])
    for u, z in ((8.93, 11.16), (9.18, 11.07), (9.33, 10.98), (9.34, 10.74), (9.80, 11.40), (9.86, 11.03), (10.02, 11.03), (10.02, 11.96), (10.09, 11.97), (10.25, 11.52), (10.17, 11.35), (10.34, 11.09), (10.47, 11.24), (9.72, 11.30)):
        f.tube("Enamel", [(u, z, d), (u, z, d + 0.05)], 0.013, dark, 0.4, 6)


# --- BOULEVARD HOTEL ---------------------------------------------------------------------------------------------------
def letters():
    q = M.SIGN
    y, deep, floor, lip = q["y"], q["deep"], 0.035, 0.009
    f = Facet((0, y + deep), (W, y + deep))
    FONT = "Verdana Bold.ttf"
    for ch, a, b, z, h in q["letters"]:
        _, loops, w = _font_shapes(ch, FONT)
        fat = 0.013                                                                   # (the real strokes are heavier than the font's)
        sx, sz = (b - a - 2 * fat) / w, (h - 2 * fat)
        plain = [[(a + fat + p[0] * sx, z + fat + p[1] * sz) for p in lp] for lp in loops]
        plain.sort(key=lambda lp: -abs(sum(p[0] * r[1] - r[0] * p[1] for p, r in zip(lp, lp[1:] + lp[:1]))))
        loops = [inset(lp, -fat) for lp in plain]
        face, side = tone(M.LETTER, 0.03, 0.01), tone(M.LETTER_SIDE, 0.03, 0.01)
        pts = [p for lp in loops for p in lp]
        for t in tessellate_polygon([[Vector((*p, 0)) for p in lp] for lp in plain]):                # (cut up before it is fattened: the B's waist would cross itself)
            f.poly("Enamel", [(*pts[i], floor) for i in t], face, 0.55)
            f.poly("Enamel", [(*pts[i], 0.0) for i in t], side * 0.8, 0.6, want=(0, 0, -1))
        for lp in loops:
            inn = inset(lp, lip)
            for k in range(len(lp)):
                j = (k + 1) % len(lp)
                p, r, s, t = lp[k], lp[j], inn[j], inn[k]
                n = (r[1] - p[1], p[0] - r[0], 0)
                if math.hypot(*n[:2]) < 1e-6:
                    continue
                f.poly("Enamel", [(*p, 0), (*r, 0), (*r, deep), (*p, deep)], side, 0.5, want=n)
                f.poly("Enamel", [(*p, deep), (*r, deep), (*s, deep), (*t, deep)], face * 0.86, 0.5)
                f.poly("Enamel", [(*t, floor), (*s, floor), (*s, deep), (*t, deep)], face * 0.92, 0.55, want=(-n[0], -n[1], 0))
            tube_ = bends(inset(lp, 0.046), 0.022)
            if len(tube_) > 2:
                neon([f.at(u, v, deep - 0.030) for u, v in tube_], M.NEON_RED, 0.0085, True, 6)
                for k in range(0, len(tube_), max(3, len(tube_) // 5)):
                    f.tube("Enamel", [(*tube_[k], floor), (*tube_[k], deep - 0.03)], 0.007, (206, 200, 196), 0.3, 4)
    a, z, h = q["letters"][0][1], q["letters"][0][3], q["letters"][0][4]                          # the B's two small serifs
    for z0, z1, tip in ((z + h - 0.135, z + h, -0.085), (z, z + 0.09, -0.035)):
        f.shape("Enamel", [[(a + tip, (z0 + z1) / 2 - 0.02), (a + 0.004, z0), (a + 0.004, z1), (a + tip + 0.03, z1)]], deep, M.LETTER_SIDE, 0.5, back=0.0)
    # the white frame they hang on: rails, posts to the ledge, stays back to the wall
    c, yb, zl = (238, 238, 236), y + deep + 0.022, M.LEDGE["z1"]
    for x0, x1, zz in ((1.16, 6.90, 4.60), (1.16, 6.90, 4.16), (8.26, 11.24, 4.68), (8.26, 11.24, 4.20)):
        beam((x0, yb, zz), (x1, yb, zz), 0.035, 0.035, c)
    for x in (1.24, 2.38, 3.40, 4.22, 5.22, 6.00, 6.72, 8.66, 10.00, 11.02):
        top_ = 4.62 if x < 8 else 4.70
        beam((x, yb, zl - 0.01), (x, yb, top_), 0.032, 0.032, c)
        beam((x + 0.02, yb, 4.18), (x + 0.12, -0.16, zl - 0.005), 0.026, 0.026, c)
    for x in (2.0, 4.6, 6.5, 8.6, 10.7):                                                 # feeds
        z0 = 4.2
        tube("Enamel", [(x, yb + 0.02, z0), (x + 0.03, yb + 0.10, 3.75), (x + 0.10, yb + 0.22, 3.42)], 0.007, (60, 58, 58), 0.6, 4)
    for x, w in ((1.1, 0.12), (2.6, 0.10), (4.2, 0.13), (8.55, 0.10), (11.3, 0.12), (5.6, 0.1)):          # small floods lying on the ledge
        rbox("Enamel", (x, -0.46, zl), (x + w, -0.36, zl + 0.06), (44, 42, 40), 0.6, 0.008)
    clump((2.95, -0.30, zl + 0.10), 0.07, 0.05, 0.10, 18, 0.07, greens=[(120, 160, 70), (96, 136, 56)])                    # the weed that grows there
    box("Enamel", (7.0, -0.06, 3.40), (7.45, -0.01, 3.455), (170, 160, 150), 0.6, "xXyzZ")


# --- Ledge, canopy, awnings ------------------------------------------------------------------------------------------------
def canopies():
    g = M.LEDGE
    z0, z1 = g["z0"], g["z1"]
    prismed([(g["x0"], 0.30), (g["x0"], -g["p0"]), (g["x1"], -g["p1"]), (g["x1"], 0.0), (0.0, 0.0), (0.0, 0.30)], z0, z1, M.RED, wear=0.20, under=(238, 234, 230), top=(206, 120, 116))
    c = M.CANOPY
    prismed([(g["x1"] + 0.003, 0.0)] + list(c) + [(W, 0.45), (W, 0.0)], z0 - 0.01, z1 + 0.004, M.RED, wear=0.18, under=(238, 234, 230), top=(206, 120, 116))
    P = Path.plan([(g["x1"] + 0.05, 0.0)] + [(x * 0.97 + 0.30, y * 0.90) for x, y in c[1:-2]] + [(W, 0.0)], arris=0.0)                 # the soffit's raised field
    strip(P, 0, P.length, z0 - 0.045, z0 - 0.008, 0, "Stucco", (236, 232, 228))
    deck(P.outline(), z0 - 0.045, (240, 237, 233), "Stucco", 0.12, down=True)
    # the flood under its edge
    f = Facet((8.62, -1.46), (8.78, -1.46))
    f.box("Enamel", 0, 0.16, 2.98, 3.13, -0.10, 0.0, (34, 34, 36), 0.5, "oilrTB")
    f.quad("Enamel", 0.02, 0.14, 2.995, 3.115, 0.002, (84, 88, 90), 0.15)
    tube("Enamel", [(8.70, -1.41, 3.12), (8.70, -1.41, z0 - 0.04)], 0.012, (34, 34, 36), 0.5, 6)
    tube("Enamel", [(8.70, -1.41, z0 - 0.05), (8.9, -0.9, z0 - 0.055), (9.6, -0.5, z0 - 0.052), (11.9, -0.42, z0 - 0.055)], 0.008, (70, 66, 64), 0.6, 4)
    # the left awning, wound out: faded cloth to a white bar that hangs a little askew
    n, m = 34, 7
    tl, tr = V3(-0.60, -0.60, 3.225), V3(7.05, -0.62, 3.225)
    bl, br = V3(-1.12, -1.56, 2.90), V3(7.38, -1.54, 2.71)

    def cloth(u, v):
        a, b = tl + (tr - tl) * u, bl + (br - bl) * u
        rip = 0.012 * math.sin(u * 57 + 1.3 * v) * v * (0.5 + 0.5 * vn(u * 9))
        return a + (b - a) * v - Z * (0.035 * math.sin(PI * v) * (0.7 + 0.6 * vn(u * 5 + 3)) + rip)
    for i in range(n):
        for j in range(m):
            q = [cloth(u, v) for u, v in ((i / n, j / m), ((i + 1) / n, j / m), ((i + 1) / n, (j + 1) / m), (i / n, (j + 1) / m))]
            cs = [dirty(tone(M.FADED, 0.012, 0.004), 0.22 * vn(p[0] * 2.7 + 5) + 0.10 * vn(p[1] * 8), (214, 150, 146)) for p in q]
            nn = np.cross(q[1] - q[0], q[3] - q[0])
            G.poly("Fabric", q, cs, 0.5, want=Z)
            G.poly("Fabric", [p - Z * 0.004 for p in q], cs, 0.5, want=-Z)
            del nn
    beam(bl, br, 0.075, 0.10, (246, 246, 244), alpha=0.3)
    for i in range(n):                                                                    # its short valance
        u0, u1 = i / n, (i + 1) / n
        a, b = bl + (br - bl) * u0, bl + (br - bl) * u1
        w0, w1 = (0.012 * math.sin(u * 60) for u in (u0, u1))
        q = [a + V3(0, 0.02, -0.05), b + V3(0, 0.02, -0.05), b + V3(0, 0.02 + w1, -0.20), a + V3(0, 0.02 + w0, -0.20)]
        cc = tone((166, 40, 46), 0.03)
        G.poly("Fabric", q, cc, 0.5, want=(0, -1, 0))
        G.poly("Fabric", [p + V3(0, 0.004, 0) for p in q], cc, 0.5, want=(0, 1, 0))
    for x, s in ((0.6, 1), (5.9, -1)):                                                       # folding arms
        e = cloth(0.5, 0.5)[2] - 0.12
        p0, p1, p2 = V3(x, -0.30, 3.16), V3(x + 0.75 * s, -0.95, e), V3(x + 0.05 * s, -1.50, 2.74)
        beam(p0, p1, 0.05, 0.035, WHITE)
        beam(p1, p2, 0.045, 0.03, WHITE)
        lathe("Enamel", (p1[0], p1[1]), [(0.0, p1[2] - 0.04), (0.035, p1[2] - 0.04), (0.035, p1[2] + 0.04), (0.0, p1[2] + 0.04)], STEEL, 0.4, 10)
    tube("Enamel", [(-0.55, -0.50, 3.205), (7.66, -0.50, 3.205)], 0.045, (196, 74, 78), 0.7, 10)                     # the roller, its cloth showing at the right
    beam((7.10, -0.50, 3.14), (7.62, -0.50, 3.14), 0.09, 0.05, WHITE)
    tube("Enamel", [(7.62, -0.50, 3.17), (7.66, -0.62, 3.02), (7.60, -0.66, 2.90), (7.70, -0.60, 2.98)], 0.012, (206, 206, 204), 0.5, 5)
    # the right awning, nearly wound in
    tube("Enamel", [(7.85, -0.72, 3.17), (12.05, -0.62, 3.17)], 0.05, (150, 30, 36), 0.7, 10)
    a, b = V3(7.80, -1.04, 3.12), V3(12.10, -0.96, 3.12)
    k = 18
    for i in range(k):
        p, q = a + (b - a) * i / k, a + (b - a) * (i + 1) / k
        cc = tone((172, 28, 36), 0.02)
        r = [p, q, q + V3(0, 0.32, 0.09), p + V3(0, 0.32, 0.09)]
        G.poly("Fabric", r, cc, 0.5, want=Z)
        G.poly("Fabric", [v - Z * 0.004 for v in r], cc, 0.5, want=-Z)
        r = [p + V3(0, 0.0, -0.03), q + V3(0, 0.0, -0.03), q + V3(0, 0.008 * math.sin(i + 1), -0.20), p + V3(0, 0.008 * math.sin(i), -0.20)]
        G.poly("Fabric", r, cc, 0.5, want=(0, -1, 0))
        G.poly("Fabric", [v + V3(0, 0.004, 0) for v in r], cc, 0.5, want=(0, 1, 0))
    beam(a, b, 0.075, 0.08, (246, 246, 244), alpha=0.3)
    beam((10.3, -0.62, 3.12), (11.4, -0.80, 3.10), 0.05, 0.035, WHITE)
    beam((11.4, -0.80, 3.10), (10.6, -0.95, 3.08), 0.045, 0.03, WHITE)


# --- Ground floor ------------------------------------------------------------------------------------------------------------
def coach(u, z):
    """A black coach lantern on the wall."""
    f = Facet((u - 0.09, -0.12), (u + 0.09, -0.12))
    tube("Enamel", [(u, 0.0, z + 0.24), (u, -0.10, z + 0.32), (u, -0.12, z + 0.30)], 0.010, BLACK, 0.5, 5)
    F0.box("Enamel", u - 0.04, u + 0.04, z + 0.10, z + 0.30, 0.0, 0.02, BLACK, 0.5)
    del f
    c = V3(u, -0.12, 0)
    lathe("Enamel", (u, -0.12), [(0.0, z - 0.04), (0.02, z - 0.02), (0.035, z), (0.06, z + 0.01), (0.0, z + 0.012)], BLACK, 0.5, 6)
    lathe("Neon", (u, -0.12), [(0.042, z + 0.012), (0.064, z + 0.19), (0.0, z + 0.192)], (255, 206, 140), 0.4, 6)
    for k in range(6):
        t = 2 * PI * k / 6
        o = V3(math.cos(t), math.sin(t), 0)
        tube("Enamel", [c + o * 0.046 + Z * (z + 0.01), c + o * 0.070 + Z * (z + 0.20)], 0.005, BLACK, 0.5, 4)
    lathe("Enamel", (u, -0.12), [(0.0, z + 0.19), (0.092, z + 0.19), (0.05, z + 0.26), (0.022, z + 0.29), (0.012, z + 0.33), (0.0, z + 0.34)], BLACK, 0.5, 6)


def check_table(x, y, z, r=0.38, yaw=0.0):
    """A table under a yellow checked cloth."""
    n = 8
    s = 2 * r / n
    cy, sy = math.cos(yaw), math.sin(yaw)
    P = lambda u, v, w: V3(x + u * cy - v * sy, y + u * sy + v * cy, z + w)  # noqa: E731
    pal = [(244, 236, 206), (236, 206, 112), (222, 172, 40)]
    for i in range(n):
        for j in range(n):
            a, b = -r + s * i, -r + s * j
            G.poly("Enamel", [P(a, b, 0.755), P(a + s, b, 0.755), P(a + s, b + s, 0.755), P(a, b + s, 0.755)], pal[i % 2 + j % 2], 0.85, want=Z)
    for k in range(4):
        t = PI / 2 * k
        o, q = (math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t))
        for i in range(n):
            for j in range(3):
                a0, a1 = -r + s * i, -r + s * (i + 1)
                e0, e1 = r + 0.004 + 0.012 * j, r + 0.004 + 0.012 * (j + 1)
                g0, g1 = (e0 / r if j else 1.0), e1 / r
                e0 = e0 if j else r
                pts = [(a0 * g0, e0, 0.755 - s * j), (a1 * g0, e0, 0.755 - s * j), (a1 * g1, e1, 0.755 - s * (j + 1)), (a0 * g1, e1, 0.755 - s * (j + 1))]
                G.poly("Enamel", [P(o[0] * e + q[0] * a, o[1] * e + q[1] * a, w) for a, e, w in pts], pal[i % 2 + j % 2], 0.85, want=(o[0] * cy - o[1] * sy, o[0] * sy + o[1] * cy, 0.1))
    lathe("Enamel", (x, y), [(0.22, z), (0.22, z + 0.02), (0.05, z + 0.06), (0.035, z + 0.10), (0.035, z + 0.70)], (40, 38, 38), 0.5, 12)
    lathe("Enamel", (x + 0.05, y), [(0.035, z + 0.756), (0.04, z + 0.85), (0.0, z + 0.852)], (236, 236, 232), 0.3, 8)
    clump((x + 0.05, y, z + 0.89), 0.06, 0.06, 0.05, 18, 0.055, greens=[(246, 200, 50), (250, 214, 90), (92, 124, 60)])
    for dx, dy in ((-0.2, 0.12), (0.22, -0.14)):
        lathe("Enamel", (x + dx, y + dy), [(0.03, z + 0.756), (0.036, z + 0.86), (0.032, z + 0.86), (0.0, z + 0.77)], (206, 212, 214), 0.08, 7)


def booth(x0, y0, x1, y1, z, colour=(176, 112, 62)):
    """A tan leather booth back, round shouldered, with its seat before it."""
    n = 7
    pts = [(x0, z)] + [(x0 + 0.12 - 0.12 * math.cos(t), z + 0.98 + 0.12 * math.sin(t)) for t in np.linspace(0, PI / 2, n)] + [(x1 - 0.12 + 0.12 * math.sin(t), z + 0.98 + 0.12 * math.cos(t)) for t in np.linspace(0, PI / 2, n)] + [(x1, z)]
    f = Facet((x0, y0), (x1, y0))
    pts = [(u - x0, v) for u, v in pts]
    f.shape("Enamel", [pts[::-1] if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) < 0 else pts], 0.0, colour, 0.45, back=y0 - y1)
    rbox("Enamel", (x0 + 0.02, y1 - 0.02, z), (x1 - 0.02, y1 + 0.46, z + 0.46), tone(colour, 0.06), 0.45, 0.03)


def ground_floor():
    """The open restaurant on the left, the door in its recess, the white wall with its shutters."""
    x0, x1 = M.SHOP
    yg, zc = 1.20, 3.10
    white, dim = (244, 241, 238), (74, 52, 40)
    # the deep porch behind the front wall
    for x, s in ((x0, 1), (x1, -1)):
        G.poly("Stucco", [(x, 0, FL), (x, yg, FL), (x, yg, zc), (x, 0, zc)], white, 0.12, want=(s, 0, 0))
    G.poly("Stucco", [(x0, 0, zc), (x1, 0, zc), (x1, yg, zc), (x0, yg, zc)], (232, 228, 222), 0.15, want=-Z)
    # the glazed screen: a steel frame, two greenish panes, the rest folded away
    g = (126, 138, 126)
    for a, b in ((0.85, 0.93), (2.20, 2.28), (3.98, 4.18), (5.72, 5.80), (7.02, 7.10)):
        box("Enamel", (a, yg - 0.05, FL), (b, yg + 0.05, zc), g, 0.45, "xXyY")
    box("Enamel", (x0, yg - 0.045, 2.62), (x1, yg + 0.045, 2.72), g, 0.45, "yYzZ")
    f = Facet((x0, yg), (x1, yg))
    for a, b in ((0.93, 2.20), (5.80, 7.02)):
        pane(f, a - x0, b - x0, FL + 0.08, 2.62, 0.0, room(True, "dark"), (96, 128, 110))
        G.poly("Glass", [(a, yg + 0.01, FL + 0.08), (b, yg + 0.01, FL + 0.08), (b, yg + 0.01, 2.62), (a, yg + 0.01, 2.62)], (96, 128, 110), room(True, "dark"), want=(0, 1, 0))
        box("Enamel", (a, yg - 0.04, FL), (b, yg + 0.04, FL + 0.08), g, 0.45, "yYZ")
    for a, b in ((0.93, 2.20), (2.28, 3.98), (4.18, 5.72), (5.80, 7.02)):
        pane(f, a - x0, b - x0, 2.72, zc, 0.0, room(True, "dark"), (96, 128, 110))
    for k in range(3):                                                                      # the white shutters, folded against the left cheek
        x, y = 0.87 + 0.05 * k, 0.12 + 0.17 * k
        box("Enamel", (x, y, FL + 0.02), (x + 0.42, y + 0.03, 2.66), (232, 230, 226), 0.5)
        louvre(Facet((x, y), (x + 0.42, y)), 0, 0.42, FL + 0.02, 2.66, 0, WHITE, 0.035, 26, (200, 198, 194))
    # the room
    y1 = 7.0
    G.poly("Stone", [(x0, yg, FL), (x1, yg, FL), (x1, y1, FL), (x0, y1, FL)], (120, 92, 70), 0.35, want=Z)
    G.poly("Stucco", [(x0, yg, zc), (x1, yg, zc), (x1, y1, zc), (x0, y1, zc)], (150, 138, 124), 0.2, want=-Z)
    G.poly("Stucco", [(x0, y1, FL), (x1, y1, FL), (x1, y1, zc), (x0, y1, zc)], (150, 96, 60), 0.2, want=(0, -1, 0))
    for x, s in ((x0, 1), (x1, -1)):
        G.poly("Stucco", [(x, yg, FL), (x, y1, FL), (x, y1, zc), (x, yg, zc)], (128, 84, 58), 0.2, want=(s, 0, 0))
        for k in range(3):                                                                   # pictures on it
            ya = 2.0 + 1.6 * k
            G.poly("Enamel", [(x + 0.012 * s, ya, 1.55), (x + 0.012 * s, ya + 0.8, 1.55), (x + 0.012 * s, ya + 0.8, 2.25), (x + 0.012 * s, ya, 2.25)], tone(RNG.choice([(190, 140, 70), (70, 120, 130), (180, 60, 50)]), 0.1), 0.4, want=(s, 0, 0))
    box("Enamel", (1.6, 5.6, FL), (6.4, 6.0, FL + 1.05), dim, 0.45, "xXy")                             # the bar, its shelves of bottles
    box("Enamel", (1.5, 5.5, FL + 1.05), (6.5, 6.05, FL + 1.11), (96, 62, 40), 0.25, "xXyzZ")
    for zz in (1.70, 2.12, 2.54):
        box("Enamel", (1.7, 6.72, zz), (6.3, 6.98, zz + 0.03), (110, 76, 50), 0.5, "yzZ")
        G.poly("Neon", [(1.7, 6.985, zz - 0.02), (6.3, 6.985, zz - 0.02), (6.3, 6.985, zz + 0.0), (1.7, 6.985, zz + 0.0)], (255, 190, 110), 0.3, want=(0, -1, 0))
        for k in range(26):
            lathe("Enamel", (1.85 + 0.17 * k, 6.85), [(0.035, zz + 0.03), (0.035, zz + 0.19), (0.013, zz + 0.24), (0.013, zz + 0.29), (0.0, zz + 0.29)], tone(RNG.choice([(60, 100, 60), (170, 90, 40), (220, 210, 190), (150, 40, 40), (90, 130, 160)]), 0.1), 0.2, 6)
    for x in (2.1, 3.1, 4.1, 5.1, 6.0):
        tube("Enamel", [(x, 4.0, zc), (x, 4.0, 2.55)], 0.006, BLACK, 0.6, 4)
        lathe("Enamel", (x, 4.0), [(0.02, 2.56), (0.06, 2.52), (0.13, 2.38), (0.125, 2.38), (0.05, 2.50), (0.0, 2.52)], (150, 96, 40), 0.5, 12)
        lathe("Neon", (x, 4.0), [(0.0, 2.38), (0.045, 2.41), (0.03, 2.46), (0.0, 2.47)], (255, 202, 130), 0.5, 8)
    for a, b in ((1.05, 2.15), (3.10, 4.30), (5.0, 6.2)):
        booth(a, 2.55, b, 2.75, FL)
    for x, y in ((1.60, 1.95), (3.00, 1.80), (4.95, 1.85), (6.40, 1.95), (3.7, 3.7), (5.6, 3.7)):
        check_table(x, y, FL)
    for x in (2.2, 3.55, 5.5):
        for s in (-1, 1):
            rattan(x + 0.0, 1.85, PI / 2 + s * PI / 2 + 0.1 * s, FL, plain=True)
    box("Enamel", (3.44, yg + 0.10, 1.70), (4.05, yg + 0.12, 2.10), (24, 20, 20), 0.5, "xXyzZ")         # CAFE in small red neon by the post
    sign("CAFE", Facet((3.50, yg + 0.10), (4.0, yg + 0.10)).place(0.0, 1.78, 0.0), 0.19, 0.46, face=(30, 24, 24), depth=0.006, tube_colour=(255, 60, 44), tube_r=0.007)
    # the door: a recess with cut corners, white frames, one leaf open
    a, b = M.DOOR
    yd, top_ = 0.72, 3.0
    q = [(a, 0), (a, yd)], [(b, yd), (b, 0)]
    for ln, s in zip(q, (1, -1)):
        G.poly("Stucco", [(*ln[0], FL), (*ln[1], FL), (*ln[1], top_), (*ln[0], top_)], white, 0.12, want=(s, 0, 0))
    G.poly("Stucco", [(a, 0, top_), (b, 0, top_), (b, yd, top_), (a, yd, top_)], (230, 226, 220), 0.12, want=-Z)
    for x, xc, s in ((a, 8.51, 1), (b, 9.32, -1)):
        F0.poly("Stucco", [(x, 2.72, 0.0), (xc, top_, 0.0), (x, top_, 0.0)], white, 0.12)
        F0.poly("Stucco", [(x, 2.72, 0.0), (xc, top_, 0.0), (xc, top_, -yd), (x, 2.72, -yd)], white, 0.12, want=(s, -1, 0))
    f = Facet((a, yd), (b, yd))
    f.box("Stucco", 0, 0.155, FL, top_, -0.02, 0.02, white, 0.12, "olr")
    f.box("Stucco", f.L - 0.06, f.L, FL, top_, -0.02, 0.02, white, 0.12, "olr")
    f.box("Stone", 0, f.L, FL, 0.565, -0.20, 0.10, (214, 206, 196), 0.3, "oT")
    c = (240, 240, 238)
    u0, u1, um = 0.155, f.L - 0.06, 0.955
    for p, r in ((u0, u0 + 0.06), (u1 - 0.06, u1)):
        f.box("Enamel", p, r, 0.565, 2.70, -0.03, 0.05, c, 0.35, "oilr")
    f.box("Enamel", u0 + 0.06, u1 - 0.06, 2.63, 2.70, -0.03, 0.05, c, 0.35, "oiTB")
    f.box("Enamel", 0, f.L, 2.955, 3.0, -0.03, 0.03, c, 0.35, "oB")
    pane(f, 0.0, f.L, 2.70, 2.96, 0.0, room(False, "dark"), (90, 100, 100))
    sign("Hotel", f.place(0.42, 2.76, 0.004), 0.13, 0.70, "Brush Script.ttf", face=(196, 200, 198), depth=0.003, alpha=0.7)
    for p, r, z0, z1 in ((um, um + 0.08, 0.575, 2.63), (u1 - 0.14, u1 - 0.06, 0.575, 2.63), (um + 0.08, u1 - 0.14, 0.575, 0.75), (um + 0.08, u1 - 0.14, 2.53, 2.63)):          # the closed right leaf
        f.box("Enamel", p, r, z0, z1, -0.02, 0.03, c, 0.35, "oilrTB")
    f.tube("Enamel", [(um + 0.045, 1.35, 0.03), (um + 0.045, 1.37, 0.08), (um + 0.045, 1.68, 0.08), (um + 0.045, 1.70, 0.03)], 0.012, STEEL, 0.25, 6)
    h0, h1 = (a + u0 + 0.07, yd + 0.02), (a + u0 + 0.10, yd + 0.78)                            # the open left one, seen edge on
    for s0, s1, z0, z1 in ((0, 0.08, 0.575, 2.62), (0.68, 0.76, 0.575, 2.62), (0.08, 0.68, 0.575, 0.75), (0.08, 0.68, 2.52, 2.62)):
        Facet(h0, h1).box("Enamel", s0, s1, z0, z1, -0.02, 0.02, c, 0.35, "oilrTB")
    Facet(h0, h1).tube("Enamel", [(0.70, 1.30, -0.02), (0.70, 1.32, -0.07), (0.70, 1.68, -0.07), (0.70, 1.70, -0.02)], 0.012, STEEL, 0.25, 6)
    # the lobby behind it
    lx0, lx1, ly = 7.45, 10.3, 5.0
    zf = 0.565
    G.poly("Stone", [(lx0, yd, zf), (lx1, yd, zf), (lx1, ly, zf), (lx0, ly, zf)], (150, 130, 110), 0.3, want=Z)
    G.poly("Stucco", [(lx0, yd, 2.95), (lx1, yd, 2.95), (lx1, ly, 2.95), (lx0, ly, 2.95)], (190, 182, 170), 0.2, want=-Z)
    G.poly("Stucco", [(lx0, ly, zf), (lx1, ly, zf), (lx1, ly, 2.95), (lx0, ly, 2.95)], (120, 96, 78), 0.2, want=(0, -1, 0))
    for x, s in ((lx0, 1), (lx1, -1)):
        G.poly("Stucco", [(x, yd, zf), (x, ly, zf), (x, ly, 2.95), (x, yd, 2.95)], (130, 110, 92), 0.2, want=(s, 0, 0))
    for p, r in ((lx0, a), (b, lx1)):                                                       # the front wall's back
        G.poly("Stucco", [(p, yd + 0.02, zf), (r, yd + 0.02, zf), (r, yd + 0.02, 2.95), (p, yd + 0.02, 2.95)], (190, 182, 170), 0.2, want=(0, 1, 0))
    box("Enamel", (7.7, 3.4, zf), (9.6, 3.9, zf + 1.08), (70, 46, 34), 0.4, "xXyZ")
    for k in range(9):
        lathe("Enamel", (7.9 + 0.19 * k, 3.6), [(0.035, zf + 1.08), (0.035, zf + 1.27), (0.013, zf + 1.32), (0.013, zf + 1.37), (0.0, zf + 1.37)], tone(RNG.choice([(60, 100, 60), (170, 90, 40), (220, 210, 190)]), 0.1), 0.2, 6)
    lightpanel(8.2, 1.2, 9.2, 1.5, 2.945)
    sign("MOJITO BAR", Facet((7.84, 1.60), (8.95, 1.60)).place(0.0, 1.95, 0.0), 0.12, 1.08, face=(20, 30, 24), depth=0.006, tube_colour=(60, 255, 140), tube_r=0.006, sw=0.12)
    # the right wall: shutters, lanterns, a grey box, conduit
    for k in range(2):
        louvre(F0, 10.51 + 0.445 * k, 10.945 + 0.445 * k, 1.30, 2.50, 0.0, (240, 239, 236), 0.045, 24, (214, 212, 208))
    F0.box("Enamel", 10.44, 11.46, 1.24, 1.30, 0.0, 0.06, WHITE, 0.4)
    coach(7.75, 2.60)
    coach(9.94, 2.60)
    F0.box("Enamel", 9.93, 10.19, 1.76, 2.00, 0.0, 0.10, (238, 236, 232), 0.5)
    F0.quad("Enamel", 9.97, 10.15, 1.80, 1.96, 0.102, (222, 220, 214), 0.5)
    F0.tube("Enamel", [(10.06, 2.0, 0.03), (10.06, 2.7, 0.03), (10.6, 2.9, 0.03), (12.1, 2.9, 0.03)], 0.012, (232, 230, 226), 0.5, 6)
    F0.box("Enamel", 7.30, 7.52, 1.55, 1.85, 0.0, 0.015, (32, 40, 60), 0.4)                                                         # a small notice on the pier
    F0.quad("Enamel", 7.32, 7.50, 1.57, 1.83, 0.017, (232, 230, 222), 0.4)
    for k in range(6):
        F0.quad("Enamel", 7.34, 7.48 - 0.02 * (k % 3), 1.60 + 0.034 * k, 1.612 + 0.034 * k, 0.019, (90, 88, 86), 0.5)


# --- Chairs, tables, umbrellas ---------------------------------------------------------------------------------------------------
CANE = (212, 162, 90)
STRIPES = [(204, 50, 42), (232, 116, 48), (170, 52, 44), (238, 160, 80), (214, 70, 44)]


def rattan(x, y, yaw, z=0.03, pillow=False, dark=False, plain=False):
    """A bamboo chair with a tall round woven back, a green cushion and perhaps a striped pillow."""
    c, s = math.cos(yaw), math.sin(yaw)
    P = lambda u, v, w: V3(x + v * c - u * s, y + v * s + u * c, z + w)  # noqa: E731
    k = tone((150, 96, 52) if dark else CANE, 0.06, 0.02)
    joint = k * 0.55
    n5 = 4 if plain else 5
    for sg in (-1, 1):
        for a, b in ((P(0.235 * sg, 0.255, 0), P(0.215 * sg, 0.20, 0.43)), (P(0.225 * sg, -0.30, 0), P(0.20 * sg, -0.20, 0.43))):
            tube("Enamel", [a, b], 0.0155, k, 0.5, n5 + 1, caps=False)
            if not plain:
                for t in (0.36, 0.80):
                    m = a + (b - a) * t
                    tube("Enamel", [m - (b - a) * 0.016, m + (b - a) * 0.016], 0.0175, joint, 0.6, n5, caps=False)
        tube("Enamel", [P(0.225 * sg, 0.225, 0.20), P(0.212 * sg, -0.25, 0.20)], 0.010, k, 0.55, n5, caps=False)
        if not plain:                                                                     # bowed braces under the seat
            tube("Enamel", [P(0.224 * sg, 0.225, 0.22), P(0.218 * sg, 0.12, 0.38), P(0.214 * sg, -0.08, 0.38), P(0.212 * sg, -0.235, 0.22)], 0.008, k, 0.55, 4, caps=False)
    if not plain:
        tube("Enamel", [P(-0.225, 0.225, 0.22), P(-0.10, 0.212, 0.38), P(0.10, 0.212, 0.38), P(0.225, 0.225, 0.22)], 0.008, k, 0.55, 4, caps=False)
        tube("Enamel", [P(-0.212, -0.24, 0.20), P(0.212, -0.24, 0.20)], 0.010, k, 0.55, 5, caps=False)
    arch = [P(-0.20, -0.20, 0.42), P(-0.225, -0.255, 0.62), P(-0.215, -0.295, 0.77), P(-0.145, -0.325, 0.875), P(0, -0.335, 0.91), P(0.145, -0.325, 0.875), P(0.215, -0.295, 0.77), P(0.225, -0.255, 0.62), P(0.20, -0.20, 0.42)]
    tube("Enamel", arch, 0.0165, k, 0.5, n5 + 1, caps=False)
    rows = [(0.46, 0.19, -0.212), (0.58, 0.212, -0.245), (0.70, 0.212, -0.277), (0.79, 0.19, -0.30), (0.86, 0.14, -0.32), (0.90, 0.05, -0.333)]
    fw = P(0, 1, 0) - P(0, 0, 0)
    pal = ((126, 62, 40), (96, 44, 30)) if dark else ((206, 158, 92), (172, 122, 64))
    weave = lambda i, j: tone(pal[(i + j) % 2], 0.05)  # noqa: E731
    zs = [r[0] for r in rows]
    at = lambda q: [float(np.interp(q, zs, [r[c_] for r in rows])) for c_ in (1, 2)]  # noqa: E731
    nl, m = (5, 5) if plain else (9, 8)
    lines = [zs[0] + (zs[-1] - zs[0]) * j / nl for j in range(nl + 1)]
    for j, (z0, z1) in enumerate(zip(lines[:-1], lines[1:])):
        (h0, d0), (h1, d1) = at(z0), at(z1)
        for i in range(m):
            t0, t1 = -1 + 2 * i / m, -1 + 2 * (i + 1) / m
            q = [P(h0 * t0, d0, z0), P(h0 * t1, d0, z0), P(h1 * t1, d1, z1), P(h1 * t0, d1, z1)]
            G.poly("Enamel", q, weave(i, j), 0.8, want=fw)
            G.poly("Enamel", [p - fw * 0.012 for p in q], weave(i, j), 0.8, want=-fw)
    rim = [P(-0.205, -0.205, 0.455), P(0.205, -0.205, 0.455), P(0.225, 0.215, 0.455), P(-0.225, 0.215, 0.455)]
    mid = sum(rim) / 4
    G.poly("Enamel", [p - Z * 0.035 for p in rim], k * 0.7, 0.7, want=-Z)
    G.poly("Enamel", rim, k, 0.7, want=Z)
    for a, b in zip(rim, rim[1:] + rim[:1]):
        G.poly("Enamel", [a, b, b - Z * 0.035, a - Z * 0.035], k, 0.6, want=(a + b) / 2 - mid)
    if plain:
        return
    green = tone((170, 192, 84), 0.05, 0.01)
    puff(P(0, 0.005, 0.492), P(1, 0, 0) - P(0, 0, 0), P(0, 1, 0) - P(0, 0, 0), 0.215, 0.215, 0.036, lambda u, v: green, 5)
    if pillow:
        up = P(0, -0.30, 1.0) - P(0, 0, 0) - (P(0, 0, 0) * 0)
        up = V3(0, 0, 1) * 0.93 - fw * 0.34
        up /= np.linalg.norm(up)
        a = RNG.uniform(-0.18, 0.18)
        rt = P(1, 0, 0) - P(0, 0, 0)
        u1, v1 = rt * math.cos(a) + up * math.sin(a), up * math.cos(a) - rt * math.sin(a)
        tilt = RNG.sample(STRIPES, 5)
        puff(P(RNG.uniform(-0.03, 0.03), -0.125, 0.715), u1, v1, 0.20, 0.19, 0.062, lambda u, v: tilt[min(4, int((v + 1) * 2.5))], 5)


def puff(c, u, v, a, b, t, colour, n=6):
    """A stuffed cushion: a square pillow of half sizes a and b, t thick each way at its middle."""
    w = np.cross(u, v)
    prof = lambda q: max(0.0, 1 - abs(q) ** 3.2) ** 0.55  # noqa: E731

    def at(i, j, s):
        p, q = -1 + 2 * i / n, -1 + 2 * j / n
        pinch = 1 - 0.05 * (1 - abs(p)) * abs(q) ** 6 - 0.05 * (1 - abs(q)) * abs(p) ** 6
        return c + u * a * p * pinch + v * b * q * pinch + w * s * t * prof(p) * prof(q)
    for i in range(n):
        for j in range(n):
            col = tone(colour(-1 + 2 * (i + 0.5) / n, -1 + 2 * (j + 0.5) / n), 0.03)
            for s in (1, -1):
                q = [at(i, j, s), at(i + 1, j, s), at(i + 1, j + 1, s), at(i, j + 1, s)]
                nn = []
                for di, dj in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                    g = np.cross(at(min(n, di + 0.5), dj, s) - at(max(0, di - 0.5), dj, s), at(di, min(n, dj + 0.5), s) - at(di, max(0, dj - 0.5), s)) * s
                    nn.append(g / max(np.linalg.norm(g), 1e-9))
                if (i, j) in ((n - 1, 0), (0, n - 1)):                                      # (cut across the corner, or the two skins would meet)
                    q, nn = q[1:] + q[:1], nn[1:] + nn[:1]
                G.poly("Enamel", q, col, 0.9, normals=nn, want=w * s)


def iron_table(x, y, z=0.03):
    """A white square top on a black iron column with four toes, laid."""
    a = 0.36
    rbox("Enamel", (x - a, y - a, z + 0.715), (x + a, y + a, z + 0.75), tone((240, 238, 230), 0.015), 0.35, 0.007, True)
    ink = tone((34, 33, 34), 0.05)
    lathe("Enamel", (x, y), [(0.0, z + 0.05), (0.085, z + 0.06), (0.075, z + 0.12), (0.040, z + 0.16), (0.050, z + 0.20), (0.034, z + 0.25), (0.030, z + 0.58), (0.045, z + 0.62), (0.055, z + 0.68), (0.17, z + 0.70), (0.17, z + 0.715)], ink, 0.45, 12)
    for k in range(4):
        t = PI / 4 + PI / 2 * k
        o = V3(math.cos(t), math.sin(t), 0)
        b = V3(x, y, 0)
        tube("Enamel", [b + o * 0.04 + Z * (z + 0.11), b + o * 0.15 + Z * (z + 0.085), b + o * 0.25 + Z * (z + 0.035), b + o * 0.31 + Z * (z + 0.022)], [0.034, 0.026, 0.020, 0.024], ink, 0.45, 6)
    vx, vy = x + RNG.uniform(-0.05, 0.05), y + RNG.uniform(0.02, 0.10)
    rbox("Enamel", (vx - 0.038, vy - 0.038, z + 0.75), (vx + 0.038, vy + 0.038, z + 0.855), (246, 246, 244), 0.3, 0.005)
    clump((vx, vy, z + 0.905), 0.07, 0.07, 0.055, 30, 0.055, greens=[(248, 204, 40), (250, 218, 80), (244, 186, 30), (96, 132, 60)])
    for k, sx in enumerate((-1, 1)):                                                     # a plate, a glass and a knife each side
        px, py = x + sx * 0.22, y - 0.03 * sx
        cc = RNG.choice([(96, 146, 150), (206, 96, 56), (96, 146, 150), (226, 224, 218)])
        lathe("Enamel", (px, py), [(0.0, z + 0.752), (0.08, z + 0.753), (0.10, z + 0.763), (0.095, z + 0.765), (0.0, z + 0.759)], tone(cc, 0.05), 0.3, 14)
        gx, gy = x + sx * 0.10, y - sx * 0.17
        lathe("Enamel", (gx, gy), [(0.026, z + 0.751), (0.032, z + 0.85), (0.028, z + 0.85), (0.0, z + 0.765)], (208, 214, 216), 0.06, 8)


def seats(x, y, spots, z=0.03):
    """Chairs drawn up round a table: (angle in degrees, pillow, dark)."""
    for t, pil, dk in spots:
        t = math.radians(t + RNG.uniform(-7, 7))
        o = V3(math.cos(t), math.sin(t), 0)
        r = 0.62 + RNG.uniform(-0.03, 0.06)
        rattan(x + o[0] * r, y + o[1] * r, t + PI + RNG.uniform(-0.16, 0.16), z, pil, dk)


def bench(x, y, yaw, z=0.03):
    """A short rattan settee with a rolled top."""
    c, s = math.cos(yaw), math.sin(yaw)
    P = lambda u, v, w: V3(x + v * c - u * s, y + v * s + u * c, z + w)  # noqa: E731
    k = tone((186, 124, 62), 0.04)
    for u in (-0.50, 0.50):
        for v0, v1 in ((0.24, 0.22), (-0.27, -0.22)):
            tube("Enamel", [P(u, v0, 0), P(u, v1, 0.44)], 0.017, k, 0.5, 6)
    fw = P(0, 1, 0) - P(0, 0, 0)
    n, m = 18, 8
    top_ = lambda u: 0.86 + 0.05 * math.cos(u * PI / 1.06)  # noqa: E731
    for i in range(n):
        for j in range(m):
            q = []
            for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                u = -0.53 + 1.06 * a / n
                w = 0.45 + (top_(u) - 0.45) * b / m
                q.append(P(u, -0.22 - 0.10 * b / m, w))
            cc = tone(((196, 134, 70), (156, 100, 50))[(i + j) % 2], 0.05)
            G.poly("Enamel", q, cc, 0.8, want=fw)
            G.poly("Enamel", [p - fw * 0.02 for p in q], cc, 0.8, want=-fw)
    tube("Enamel", [P(-0.53, -0.22, 0.42)] + [P(-0.53 + 1.06 * a / 12, -0.325, top_(-0.53 + 1.06 * a / 12)) for a in range(13)] + [P(0.53, -0.22, 0.42)], 0.022, k, 0.5, 6)
    rbox_ = [P(-0.52, -0.22, 0.45), P(0.52, -0.22, 0.45), P(0.52, 0.23, 0.45), P(-0.52, 0.23, 0.45)]
    G.poly("Enamel", rbox_, k, 0.7, want=Z)
    G.poly("Enamel", [p - Z * 0.05 for p in rbox_], k * 0.7, 0.7, want=-Z)
    mid = sum(rbox_) / 4
    for a, b in zip(rbox_, rbox_[1:] + rbox_[:1]):
        G.poly("Enamel", [a, b, b - Z * 0.05, a - Z * 0.05], k, 0.6, want=(a + b) / 2 - mid)
    g = tone((170, 192, 84), 0.04)
    puff(P(0, 0.01, 0.49), P(1, 0, 0) - P(0, 0, 0), fw, 0.50, 0.215, 0.04, lambda u, v: g, 8)


def shade(xc, k):
    """One of the square red umbrellas: eight ribs, a taut top with a small cap, a deep valance, carried by a
    white post at its back that leans in to the crown."""
    yc, r = -3.255, 1.47
    zr, zt, val = 2.215, 2.735, 0.225
    base = tone(M.CLOTH, 0.02, 0.004)
    ps = [0, 0.15, 0.35, 0.55, 0.75, 1.0]

    def at(side, a, p):
        t = PI / 2 * side
        o, s = V3(math.cos(t), math.sin(t), 0), V3(-math.sin(t), math.cos(t), 0)
        q = r * (1 - p)
        sag = 0.022 * math.sin(PI * p) + 0.030 * abs(math.sin(PI * a)) * (1 - p) * (0.4 + 0.6 * p)
        return V3(xc, yc, 0) + o * q + s * q * a + Z * (zr + (zt - zr) * p - sag)
    n = 8
    for side in range(4):
        shade_ = base * (1 + 0.02 * (side % 2))
        for p0, p1 in zip(ps[:-1], ps[1:]):
            for i in range(n):
                a0, a1 = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
                q = [at(side, a0, p0), at(side, a1, p0), at(side, a1, p1), at(side, a0, p1)] if p1 < 1 else [at(side, a0, p0), at(side, a1, p0), at(side, 0, 1.0)]
                cs = [dirty(shade_, 0.05 + 0.13 * vn(v[0] * 2.1 + 31 * k) * vn(v[1] * 2.7 + 9), (232, 110, 112)) for v in q]
                G.poly("Fabric", q, cs, 0.5, want=Z)
                G.poly("Fabric", [v - Z * 0.004 for v in q], cs, 0.5, want=-Z)
        t = PI / 2 * side
        o, s = V3(math.cos(t), math.sin(t), 0), V3(-math.sin(t), math.cos(t), 0)
        m = 14
        for i in range(m):                                                              # the valance: straight, barely rippled
            a0, a1 = -1 + 2 * i / m, -1 + 2 * (i + 1) / m
            q0, q1 = V3(xc, yc, zr) + o * r + s * r * a0, V3(xc, yc, zr) + o * r + s * r * a1
            w0, w1 = (0.014 * math.sin(a * 11 + side + k) - 0.02 for a in (a0, a1))
            q = [q0 + o * w0 - Z * (val + 0.006 * math.sin(a0 * 9)), q1 + o * w1 - Z * (val + 0.006 * math.sin(a1 * 9)), q1, q0]
            cc = tone(shade_ * 0.97, 0.012)
            for sg in (1, -1):
                G.poly("Fabric", [v + o * 0.002 * sg for v in q], cc, 0.5, want=o * sg)
        q = [V3(xc, yc, 0) + o * 0.25 + s * 0.25 * a + Z * (zt - 0.062) for a in (-1, 1)] + [V3(xc, yc, zt + 0.032)]           # the cap
        G.poly("Fabric", q, shade_, 0.5, want=Z)
        G.poly("Fabric", [v - Z * 0.004 for v in q], shade_, 0.5, want=-Z)
        for i in range(2):
            G.poly("Fabric", [q[0] + o * 0.002 * (1 - 2 * i), q[1] + o * 0.002 * (1 - 2 * i), q[1] + o * 0.002 * (1 - 2 * i) - Z * 0.03, q[0] + o * 0.002 * (1 - 2 * i) - Z * 0.03], shade_, 0.5, want=o * (1 - 2 * i))
        for a in (0, 1):                                                                # ribs and their struts
            tube("Enamel", [at(side, a, p) - Z * 0.02 for p in (0.01, 0.3, 0.6, 0.95)], 0.012, (232, 232, 230), 0.4, 5)
            tube("Enamel", [at(side, a, 0.55) - Z * 0.03, (xc, yc, 2.30)], 0.008, (232, 232, 230), 0.4, 4)
        e = V3(xc, yc, zr) + o * r + s * r
        box("Enamel", tuple(e - 0.016), tuple(e + 0.016), (242, 242, 240), 0.4)
    lathe("Enamel", (xc, yc), [(0.0, 2.26), (0.05, 2.27), (0.05, 2.36), (0.022, 2.38), (0.022, zt)], (232, 232, 230), 0.4, 10)
    lathe("Enamel", (xc, yc), [(0.0, zt + 0.027), (0.055, zt + 0.028), (0.05, zt + 0.048), (0.0, zt + 0.055)], (232, 228, 224), 0.4, 10)
    p0, p1, p2 = (xc, -1.94, 0.03), (xc, -1.96, 1.90), (xc, yc + 0.02, 2.62)                              # the post, its knee and arm
    beam(p0, p1, 0.075, 0.095, (240, 240, 238), side=(1, 0, 0))
    beam(p1, p2, 0.062, 0.085, (240, 240, 238), side=(1, 0, 0))
    beam((xc, -1.965, 1.42), (xc, -2.42, 2.12), 0.035, 0.045, (226, 226, 224), side=(1, 0, 0))
    box("Enamel", (xc - 0.05, -2.02, 1.82), (xc + 0.05, -1.89, 1.94), (222, 222, 220), 0.4)
    rbox("Enamel", (xc - 0.28, -2.18, 0.03), (xc + 0.28, -1.70 - 0.02, 0.085), (60, 60, 62), 0.6, 0.012)


def gutter(x0, x1, k):
    """The grey strip buttoned between two umbrellas, sagging."""
    ya, yb, z = -4.70, -1.80, 2.19
    c, red = tone((158, 152, 146), 0.03), tone(M.CLOTH, 0.02)
    n, m = 7, 8
    at = lambda i, j: V3(x0 + (x1 - x0) * i / n, ya + (yb - ya) * j / m, z - (0.15 + 0.03 * math.sin(j * 1.7 + k)) * math.sin(PI * i / n) ** 0.8)  # noqa: E731
    for i in range(n):
        for j in range(m):
            q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
            G.poly("Fabric", q, c, 0.5, want=Z)
            G.poly("Fabric", [p - Z * 0.004 for p in q], red if j == 0 else c, 0.5, want=-Z)
        a, b = at(i, 0), at(i + 1, 0)
        for s in (1, -1):
            G.poly("Fabric", [a - Z * 0.07 + V3(0, -0.002 * s, 0), b - Z * 0.07 + V3(0, -0.002 * s, 0), b + V3(0, -0.002 * s, 0), a + V3(0, -0.002 * s, 0)], red, 0.5, want=(0, -s, 0))


# --- Plants and things ------------------------------------------------------------------------------------------------------------------
def paddles(x, y, z, h, n=6, w=0.17, greens=((74, 112, 68), (98, 138, 78), (60, 94, 62))):
    """A white bird of paradise: upright stalks with big paddle leaves."""
    for k in range(n):
        a = 2.4 * k + RNG.uniform(-0.3, 0.3)
        o, s = V3(math.cos(a), math.sin(a), 0), V3(-math.sin(a), math.cos(a), 0)
        hh = h * (1.0 - 0.11 * k) * RNG.uniform(0.94, 1.04)
        lean = 0.05 + 0.05 * k
        b = V3(x, y, z) + o * 0.04
        f = lambda t: b + Z * hh * t + o * lean * hh * (0.35 * t + 0.9 * t * t)  # noqa: E731
        t0 = 0.44
        tube("Enamel", [f(0), f(t0 * 0.5), f(t0)], [0.016, 0.013, 0.010], (108, 142, 66), 0.6, 5, caps=False)
        c = tone(RNG.choice(greens), 0.10)
        m, twist = 8, RNG.uniform(-0.7, 0.7)
        sd = s * math.cos(twist) + o * math.sin(twist)
        fc = np.cross(sd, Z)
        rib = [f(t0 + (1 - t0) * i / m) for i in range(m + 1)]
        ww = [w * math.sin(PI * min(1, (i / m) * 0.93 + 0.05)) ** 0.62 for i in range(m + 1)]
        for i in range(m):
            for sg in (1, -1):
                e0, e1 = rib[i] + sd * sg * ww[i] + fc * ww[i] * 0.32, rib[i + 1] + sd * sg * ww[i + 1] + fc * ww[i + 1] * 0.32
                q = [rib[i], e0, e1, rib[i + 1]]
                nn = np.cross(q[1] - q[0], q[3] - q[0]) + np.cross(q[2] - q[1], q[3] - q[2])
                nn /= max(np.linalg.norm(nn), 1e-9)
                nn = nn if nn @ fc > 0 else -nn
                cc = [c * 1.12, c, c, c * 1.12]
                G.poly("Leaf", q, cc, 0.1, want=nn)
                G.poly("Leaf", [p - nn * 0.0015 for p in q], [v * 0.8 for v in cc], 0.1, want=-nn)
        tube("Enamel", rib, [0.007 * (1 - 0.8 * i / m) for i in range(m + 1)], (176, 196, 112), 0.6, 3, caps=False)


def swords(x, y, z, h, n=16, r=0.10):
    """Mother-in-law's tongue: stiff upright blades."""
    for k in range(n):
        a = 2.4 * k
        rr = r * math.sqrt((k + 0.5) / n)
        o, s = V3(math.cos(a), math.sin(a), 0), V3(-math.sin(a), math.cos(a), 0)
        b = V3(x, y, z) + o * rr
        hh = h * RNG.uniform(0.65, 1.05)
        c = tone(RNG.choice([(86, 124, 66), (110, 146, 78), (72, 104, 60)]), 0.08)
        pts = [b + Z * hh * t + o * (0.10 * t * t * hh * (0.5 + rr * 8)) for t in (0, 0.3, 0.6, 0.85, 1.0)]
        ww = [0.018, 0.026, 0.026, 0.018, 0.001]
        for i in range(4):
            q = [pts[i] - s * ww[i], pts[i] + s * ww[i], pts[i + 1] + s * ww[i + 1], pts[i + 1] - s * ww[i + 1]]
            G.poly("Leaf", q, c, 0.1, want=o)
            G.poly("Leaf", [p - o * 0.0015 for p in q], c * 0.85, 0.1, want=-o)


def ribbed(x, y, z, r, h, colour, foot=0.72, soil=True):
    """A round pot, fluted, narrower at its foot."""
    n = 28
    for i in range(n):
        q = []
        for a, (rr, zz) in ((i, (r * foot, z)), (i + 1, (r * foot, z)), (i + 1, (r, z + h)), (i, (r, z + h))):
            t = 2 * PI * a / n
            f = 1.0 if a % 2 else 0.965
            q.append(V3(x + rr * f * math.cos(t), y + rr * f * math.sin(t), zz))
        t = 2 * PI * (i + 0.5) / n
        G.poly("Enamel", q, [dirty(colour, 0.18), dirty(colour, 0.18), L(colour), L(colour)], 0.45, want=(math.cos(t), math.sin(t), 0))
    lathe("Enamel", (x, y), [(r * 0.99, z + h), (r * 0.985, z + h + 0.004), (r * 0.90, z + h + 0.004), (r * 0.89, z + h - 0.05)], colour, 0.45, n)
    if soil:
        lathe("Ground", (x, y), [(r * 0.90, z + h - 0.04), (0.0, z + h - 0.035)], (112, 88, 66), 0.95, 16)


def fan(x, y, zc, zf, r=0.31, yaw=0.0, wall_=False):
    """A black drum-cage fan on its post."""
    ink = (34, 34, 36)
    if not wall_:
        tube("Enamel", [(x, y + 0.08, zf + 0.03), (x, y + 0.08, zc)], 0.021, ink, 0.4, 7)
        lathe("Enamel", (x, y + 0.08), [(0.24, zf), (0.24, zf + 0.03), (0.05, zf + 0.06), (0.0, zf + 0.06)], ink, 0.5, 16)
    c, s = math.cos(yaw), math.sin(yaw)
    f = Facet((x - r * c, y - r * s), (x + r * c, y + r * s))
    P = lambda a, q, d: (r + a * math.cos(q), zc + a * math.sin(q), d)  # noqa: E731
    for d in (0.0, 0.13):
        for k, rr in enumerate((r, r * 0.80, r * 0.60, r * 0.40, r * 0.18)):
            f.tube("Enamel", [P(rr, t, d + (0.02 * (1 - rr / r) if d else -0.02 * (1 - rr / r))) for t in np.linspace(0, 2 * PI, 23)[:-1]], 0.009 if k == 0 else 0.0035, ink, 0.4, 4, True)
        for t in np.linspace(0, 2 * PI, 19)[:-1]:
            f.tube("Enamel", [P(r * 0.18, t, d + (0.017 if d else -0.017)), P(r, t, d)], 0.003, ink, 0.4, 3)
    for k in range(5):
        t = 2 * PI / 5 * k + 0.4
        q = [P(0.03, t, 0.055), P(r * 0.86, t, 0.045), P(r * 0.88, t + 0.55, 0.075), P(0.03, t + 0.9, 0.075)]
        for v in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
            f.poly("Enamel", v, (70, 72, 74), 0.4)
            f.poly("Enamel", [(u, z, d - 0.0015) for u, z, d in v], (70, 72, 74), 0.4, want=(0, 0, -1))
    f.tube("Enamel", [(r, zc, -0.10), (r, zc, 0.09)], 0.055, ink, 0.4, 9)


def menu():
    """The lit menu on castors, before the door: a steel frame, a picture menu both sides."""
    x0, x1, y, z0, z1 = 7.09, 7.88, -4.05, 0.14, 1.83
    steel = (188, 190, 186)
    rbox("Enamel", (x0, y - 0.07, z0), (x1, y + 0.07, z1), steel, 0.32, 0.01, True)
    for x in (x0 + 0.08, x1 - 0.08):
        beam((x, y - 0.24, 0.115), (x, y + 0.24, 0.115), 0.05, 0.05, steel)
        for s in (-0.21, 0.21):
            f = Facet((x, y + s - 0.03), (x, y + s + 0.03))
            f.tube("Enamel", [(0.03, 0.065, -0.02), (0.03, 0.065, 0.02)], 0.035, (40, 40, 42), 0.6, 10)
    w = x1 - x0
    for back_, f in enumerate((Facet((x0, y - 0.07), (x1, y - 0.07)), Facet((x1, y + 0.07), (x0, y + 0.07)))):
        a, b, p, q = 0.10, w - 0.10, 0.26, 1.72
        f.box("Enamel", a - 0.012, b + 0.012, p - 0.012, q + 0.012, 0, 0.004, (150, 152, 148), 0.4)
        f.quad("Enamel", a, b, p, q, 0.006, (246, 236, 212), 0.3)
        for u0, u1, v0, v1 in ((a, a + 0.012, p, q), (b - 0.012, b, p, q), (a, b, p, p + 0.012), (a, b, q - 0.012, q)):          # lit from its edges
            f.quad("Neon", u0, u1, v0, v1, 0.0075, (255, 240, 214), 0.3)
        d = 0.008
        for k in range(6):                                                                   # palm fronds in the corners, a title
            for s in (-1, 1):
                u = a + 0.03 if s < 0 else b - 0.03
                t = 0.3 + 0.35 * k
                f.poly("Enamel", [(u, q - 0.03, d), (u - s * 0.15 * math.cos(t), q - 0.03 - 0.15 * math.sin(t), d), (u - s * 0.13 * math.cos(t + 0.16), q - 0.03 - 0.13 * math.sin(t + 0.16), d)], (238, 156, 150), 0.5)
        sign("HAVANA", f.place(w / 2 - 0.085, q - 0.115, d), 0.045, 0.17, "Arial Bold.ttf", face=(150, 34, 36), depth=0.002)
        sign("BREAKFAST", f.place(w / 2 - 0.20, q - 0.205, d), 0.062, 0.40, "Arial Bold.ttf", face=(196, 48, 40), depth=0.002)
        zz = q - 0.28
        for row in range(6):
            if not back_:
                sign(("PANCAKES", "WAFFLES", "TOAST", "BURGERS", "EGGS", "SMOOTHIES")[row], f.place(w / 2 - 0.065, zz, d), 0.024, 0.13, "Arial Bold.ttf", face=(206, 90, 60), depth=0.001)
            for k in range(3):
                u, z = a + 0.11 + (b - a - 0.22) * k / 2, zz - 0.085
                f.shape("Enamel", [[(u + 0.062 * math.cos(t), z + 0.036 * math.sin(t)) for t in np.linspace(0, 2 * PI, 13)[:-1]]], d, (250, 250, 248), 0.4)
                f.shape("Enamel", [[(u + 0.043 * math.cos(t), z + 0.006 + 0.026 * math.sin(t)) for t in np.linspace(0, 2 * PI, 9)[:-1]]], d + 0.0015, tone(RNG.choice([(206, 140, 60), (190, 96, 50), (222, 176, 70), (150, 80, 44), (120, 150, 60)]), 0.1), 0.4)
                f.shape("Enamel", [[(u + 0.015 + 0.016 * math.cos(t), z + 0.018 + 0.012 * math.sin(t)) for t in np.linspace(0, 2 * PI, 7)[:-1]]], d + 0.003, tone(RNG.choice([(206, 50, 50), (250, 236, 210), (90, 130, 60)]), 0.1), 0.4)
                for j in range(2):
                    f.quad("Enamel", u - 0.055, u + 0.055 - 0.02 * j, z - 0.058 - 0.016 * j, z - 0.050 - 0.016 * j, d, (120, 100, 90), 0.5)
            zz -= 0.222


def host_stand(x, y):
    """The waiter's brown desk."""
    c = (96, 58, 38)
    rbox("Enamel", (x - 0.27, y - 0.20, 0.03), (x + 0.27, y + 0.20, 1.02), c, 0.5, 0.012)
    f = Facet((x - 0.27, y - 0.20), (x + 0.27, y - 0.20))
    frame_(f, 0.05, 0.49, 0.12, 0.94, 0.0, 0.05, 0.012, (110, 68, 44), 0.5)
    G.poly("Enamel", [(x - 0.30, y - 0.24, 1.03), (x + 0.30, y - 0.24, 1.03), (x + 0.30, y + 0.22, 1.13), (x - 0.30, y + 0.22, 1.13)], (120, 76, 48), 0.4, want=Z)
    G.poly("Enamel", [(x - 0.30, y - 0.24, 1.015), (x + 0.30, y - 0.24, 1.015), (x + 0.30, y + 0.22, 1.015), (x - 0.30, y + 0.22, 1.015)], c, 0.4, want=-Z)
    G.poly("Enamel", [(x - 0.30, y - 0.24, 1.015), (x + 0.30, y - 0.24, 1.015), (x + 0.30, y - 0.24, 1.03), (x - 0.30, y - 0.24, 1.03)], c, 0.4, want=(0, -1, 0))
    G.poly("Enamel", [(x - 0.30, y + 0.22, 1.015), (x + 0.30, y + 0.22, 1.015), (x + 0.30, y + 0.22, 1.13), (x - 0.30, y + 0.22, 1.13)], c, 0.4, want=(0, 1, 0))
    for s in (-1, 1):
        G.poly("Enamel", [(x + 0.30 * s, y - 0.24, 1.015), (x + 0.30 * s, y + 0.22, 1.015), (x + 0.30 * s, y + 0.22, 1.13), (x + 0.30 * s, y - 0.24, 1.03)], c, 0.4, want=(s, 0, 0))
    rbox("Enamel", (x - 0.12, y - 0.10, 1.07), (x + 0.10, y + 0.12, 1.14), (238, 236, 230), 0.5, 0.004)


def pipe_rail(line, z):
    """The porch's bronze pipe rail: a top and a middle bar, round posts with collars."""
    c = BRONZE
    pts = [V3(*p, 0) for p in line]
    for h, r in ((0.895, 0.026), (0.45, 0.021)):
        tube("Enamel", [p + Z * (z + h) for p in pts], r, c, 0.32, 8)
    for a, b in zip(pts[:-1], pts[1:]):
        n = max(1, round(np.linalg.norm(b - a) / 1.55))
        for k in range(n + (1 if b is pts[-1] else 0)):
            p = a + (b - a) * k / n
            tube("Enamel", [p + Z * z, p + Z * (z + 0.895)], 0.022, c, 0.32, 8)
            lathe("Enamel", (p[0], p[1]), [(0.045, z), (0.045, z + 0.012), (0.024, z + 0.02)], c, 0.32, 10)
            for h in (0.45, 0.895):
                lathe("Enamel", (p[0], p[1]), [(0.024, z + h - 0.035), (0.031, z + h - 0.028), (0.031, z + h + 0.028), (0.022, z + h + 0.036), (0.0, z + h + 0.04)], c, 0.32, 8)


ROSE = [(214, 52, 74), (232, 84, 110), (196, 36, 58)]


def rosebush(x, y, z, h, w=0.34):
    """Bougainvillea trained along the rail: thin stems, small leaves, red-pink bloom."""
    for k in range(5):
        a = 1.3 * k
        tube("Enamel", [(x, y, z), (x + 0.10 * math.cos(a), y + 0.06 * math.sin(a), z + h * 0.5), (x + w * 0.7 * math.cos(a), y + 0.10 * math.sin(a), z + h * 0.9)], 0.007, (96, 78, 54), 0.7, 4, caps=False)
    clump((x, y, z + h * 0.74), w, w * 0.55, h * 0.30, 130, 0.075, greens=[(64, 98, 46), (84, 120, 56), (52, 82, 42)])
    clump((x, y, z + h * 0.78), w * 1.05, w * 0.62, h * 0.32, 60, 0.055, greens=ROSE)


def porch():
    """The raised porch: tiled floor, steps to the door, rail, tables, fans, pots."""
    y0, x0, x1 = M.PORCH, -0.90, 12.35
    s0, s1, tread, rise = 7.95, 9.80, 0.30, FL / 3
    ys = y0 + 2 * tread
    tan = (206, 184, 158)
    cols = (tan, (198, 174, 148))
    for a, b, c, d in ((x0, s0, y0, 0.0), (s1, x1, y0, 0.0), (s0, s1, ys, 0.0), (M.SHOP[0], M.SHOP[1], 0.0, 1.20), (M.DOOR[0], M.DOOR[1], 0.0, 0.62)):
        tiles(a, c, b, d, FL, 0.42, cols, 0.006, spread=0.04)
    for a, b, y, s in ((x0, s0, y0, -1), (s1, x1, y0, -1)):                                 # its white-painted front, scuffed
        n = 12
        for k in range(n):
            p, q = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
            cc = [dirty((226, 214, 200), t) for t in (0.50, 0.50, 0.18, 0.18)]
            G.poly("Stucco", [(p, y, -0.1), (q, y, -0.1), (q, y, FL), (p, y, FL)], cc, 0.25, want=(0, s, 0))
    for x, s in ((x0, -1), (x1, 1)):
        G.poly("Stucco", [(x, y0, -0.1), (x, 0.0, -0.1), (x, 0.0, FL), (x, y0, FL)], dirty((226, 214, 200), 0.35), 0.25, want=(s, 0, 0))
    G.poly("Stucco", [(x0, 0.0, -0.1), (0.0, 0.0, -0.1), (0.0, 0.0, FL), (x0, 0.0, FL)], dirty((226, 214, 200), 0.35), 0.25, want=(0, 1, 0))
    G.poly("Stucco", [(W, 0.0, -0.1), (x1, 0.0, -0.1), (x1, 0.0, FL), (W, 0.0, FL)], dirty((226, 214, 200), 0.35), 0.25, want=(0, 1, 0))
    dark = (94, 78, 66)
    for k in range(3):                                                                     # three risers, dark tiles, worn nosings
        y, z = y0 + tread * k, rise * (k + 1)
        G.poly("Stone", [(s0, y, z - rise - (0.1 if k == 0 else 0)), (s1, y, z - rise - (0.1 if k == 0 else 0)), (s1, y, z), (s0, y, z)], dark, 0.3, want=(0, -1, 0))
        if k < 2:
            tiles(s0, y, s1, y + tread, z, (0.37, 0.30), (dark, (104, 86, 72)), 0.004, spread=0.05)
        box("Enamel", (s0, y - 0.004, z - 0.014), (s1, y + 0.035, z + 0.004), (168, 152, 120), 0.4, "yZ")
    for x, s in ((s0, 1), (s1, -1)):
        for k in range(2):
            y = y0 + tread * k
            G.poly("Stucco", [(x, y, rise * (k + 1)), (x, y + tread, rise * (k + 1)), (x, y + tread, FL), (x, y, FL)], (226, 214, 200), 0.25, want=(s, 0, 0))
    rbox("Enamel", (8.25, -0.98, FL), (9.45, -0.12, FL + 0.014), (34, 38, 34), 0.95, 0.004)             # the mat
    ry = -1.61
    pipe_rail([(-0.80, -0.06), (-0.80, ry), (7.88, ry), (7.88, -1.16)], FL)
    pipe_rail([(9.86, -1.16), (9.86, ry), (12.26, ry), (12.26, -0.06)], FL)
    for x, ch in ((0.35, (0, 180)), (2.10, (0, 180)), (3.75, (0, 180)), (5.40, (0, 180)), (6.95, (180,)), (10.95, (0, 180))):
        check_table(x, -0.72, FL, 0.36)
        for t in ch:
            t = math.radians(t + RNG.uniform(-9, 9))
            rattan(x + 0.62 * math.cos(t), -0.72 + 0.62 * math.sin(t), t + PI, FL, plain=True, dark=RNG.random() < 0.4)
    for x, h in ((1.15, 1.05), (4.95, 1.10), (5.45, 0.95)):
        rosebush(x, -1.48, FL + 0.02, h)
    for x, y, z in ((1.30, -0.95, 2.28), (3.55, -0.85, 2.36), (6.35, -0.95, 2.26), (10.70, -0.80, 2.36), (11.75, -0.85, 2.26)):         # cane lampshades hung from the soffit
        tube("Enamel", [(x, y, 3.24), (x, y, z + 0.22)], 0.006, (70, 54, 40), 0.7, 4)
        k = 14
        for j, (r0, q0, r1, q1) in enumerate(((0.21, 0.0, 0.215, 0.06), (0.215, 0.06, 0.19, 0.13), (0.19, 0.13, 0.12, 0.19), (0.12, 0.19, 0.03, 0.22))):
            for i in range(k):
                a0, a1 = 2 * PI * i / k, 2 * PI * (i + 1) / k
                q = [(x + r * math.cos(a), y + r * math.sin(a), z + w) for r, w, a in ((r0, q0, a0), (r0, q0, a1), (r1, q1, a1), (r1, q1, a0))]
                cc = tone((150, 98, 56) if (i + j) % 2 else (110, 70, 42), 0.08)
                m = (a0 + a1) / 2
                G.poly("Enamel", q, cc, 0.85, want=(math.cos(m), math.sin(m), 0.5))
                G.poly("Enamel", [(x + (p[0] - x) * 0.97, y + (p[1] - y) * 0.97, p[2] - 0.004 * (p[2] > z + 0.01)) for p in q], cc, 0.85, want=(-math.cos(m), -math.sin(m), -0.5))
                if j == 0:                                                                  # its rim
                    G.poly("Enamel", [q[0], q[1]] + [(x + (p[0] - x) * 0.97, y + (p[1] - y) * 0.97, p[2]) for p in (q[1], q[0])], cc, 0.85, want=(0, 0, -1))
        lathe("Neon", (x, y), [(0.0, z + 0.03), (0.035, z + 0.05), (0.03, z + 0.10), (0.0, z + 0.12)], (255, 196, 120), 0.5, 8)
    fan(7.62, -1.00, 1.86, FL, 0.31, 0.10)
    fan(12.78, -1.58, 1.48, 0.03, 0.33, 0.12)
    fan(7.95, -2.02, 1.08, 0.03, 0.33, -0.55)
    fan(-0.42, -0.55, 1.95, FL, 0.32, -0.15)
    # pots by the door and at the right end
    lathe("Enamel", (9.36, 0.38), [(0.13, FL), (0.14, FL + 0.03), (0.175, FL + 0.55), (0.185, FL + 0.84), (0.165, FL + 0.84), (0.155, FL + 0.78), (0.0, FL + 0.77)], (150, 152, 148), 0.6, 20)
    swords(9.36, 0.38, FL + 0.76, 0.50)
    paddles(9.33, 0.34, FL + 0.76, 1.35, 4, 0.10, ((44, 84, 42), (36, 70, 38)))
    ribbed(12.02, -0.60, FL, 0.24, 0.70, (62, 64, 64), 0.86)
    broadleaf(12.02, -0.60, FL + 0.66, 1.10, 13, (44, 92, 46))
    ribbed(11.05, -1.98, 0.03, 0.19, 0.40, (226, 222, 214))
    rosebush(11.05, -1.98, 0.40, 0.85, 0.30)


def terrace():
    for k, x in enumerate(M.UMBRELLAS):
        shade(x, k)
    edges = [(a + 1.47, b - 1.47) for a, b in zip(M.UMBRELLAS[:-1], M.UMBRELLAS[1:])]
    for k, (a, b) in enumerate(edges):
        gutter(a, b, k)
    spots = [[(184, 1, 0), (2, 1, 0)], [(180, 1, 0), (4, 1, 0)], [(176, 1, 1), (0, 1, 0)], [(180, 1, 0), (0, 0, 0)], [(178, 1, 0), (0, 1, 0)], [(182, 1, 0), (4, 1, 0)]]
    back = [[(180, 0, 0), (0, 1, 0)], [(180, 1, 1), (0, 1, 1)], [(180, 0, 1), (0, 1, 1)], [(182, 1, 0)], [(180, 1, 0), (0, 1, 1)], [(180, 1, 0)]]
    for (x, y), s in zip(M.FRONT + M.SECOND, spots + back):
        iron_table(x, y)
        seats(x, y, s)
    bench(6.50, -2.72, PI + 0.1)
    bench(12.46, -2.55, PI)
    for x, y, h in ((0.85, -4.23, 1.36), (5.06, -4.26, 1.18)):
        ribbed(x, y, 0.03, 0.165, 0.38, (240, 239, 236), 0.74)
        paddles(x, y, 0.36, h)
    if os.environ.get("BL_COUNT"):
        print("COUNT before the menu", G.count())
    menu()
    host_stand(7.78, -2.86)
    # the parking sign on its post
    x, y = 12.80, -5.70
    beam((x, y, 0.0), (x, y, 2.58), 0.055, 0.03, (150, 152, 150), alpha=0.45)
    a = math.radians(66)
    f = Facet((x - 0.15 * math.cos(a), y - 0.15 * math.sin(a) - 0.02), (x + 0.15 * math.cos(a), y + 0.15 * math.sin(a) - 0.02))
    f.box("Enamel", 0, 0.30, 2.12, 2.58, -0.003, 0.003, (240, 240, 238), 0.4, "oilrTB")
    for t, z, h in (("NO", 2.47, 0.065), ("PARKING", 2.38, 0.060), ("ANY", 2.29, 0.060), ("TIME", 2.20, 0.060)):
        w = 0.045 * len(t) if t != "PARKING" else 0.25
        sign(t, f.place(0.15 - w / 2, z, 0.0032), h, w, "Arial Bold.ttf", face=(196, 30, 36), depth=0.001)


def palm(k):
    """A coconut palm at the kerb, its trunk wound with lights, ripe nuts under the crown."""
    x, y, h, lean, fr = M.PALMS[k]
    was = {kind: len(e[0]) for kind, e in G.d.items()}
    coconut(x, y, h, lean, fr, 24)
    top = V3(x + lean[0], y + lean[1], h)                                              # the real ones hang lower: bend the fronds down
    for kind, e in G.d.items():
        for i in range(was.get(kind, 0), len(e[0])):
            p = np.asarray(e[0][i], float)
            r_ = math.hypot(p[0] - top[0], p[1] - top[1])
            if p[2] > h - 3.2 and r_ > 0.35:
                k_ = 1 - 0.022 * (r_ - 0.35) ** 2
                e[0][i] = V3(top[0] + (p[0] - top[0]) * k_, top[1] + (p[1] - top[1]) * k_, p[2] - 0.095 * (r_ - 0.35) ** 2)
    at = lambda z: V3(x + lean[0] * z / h * (1 - 0.55 * (1 - z / h)), y + lean[1] * z / h * (1 - 0.55 * (1 - z / h)), z)  # noqa: E731
    r = lambda z: (0.17 * math.exp(-z / 0.45) + 0.125 - 0.035 * z / h) * (0.9 + 0.025 * h) + 0.012  # noqa: E731
    n, turns, top_ = 220, 15, 5.6
    pts = []
    for i in range(n + 1):
        z = 0.25 + top_ * i / n
        t = 2 * PI * turns * i / n
        pts.append(at(z) + V3(math.cos(t), math.sin(t), 0) * r(z))
    tube("Enamel", pts, 0.0055, (28, 40, 32), 0.7, 3)
    for i in range(0, n, 3):
        p = pts[i]
        o = p - at(p[2])
        o /= np.linalg.norm(o)
        c, s = p + o * 0.012, np.cross(o, Z)
        ring = [c + (s * math.cos(a) + Z * math.sin(a)) * 0.014 for a in (0, PI / 2, PI, 3 * PI / 2)]
        for j in range(4):
            G.poly("Neon", [ring[j], ring[(j + 1) % 4], c + o * 0.022], (255, 226, 170), 1.0, want=o + (ring[j] + ring[(j + 1) % 4]) / 2 - c)
    crown = at(h)
    for i in range(9):
        a = 2.4 * i
        p = crown + V3(math.cos(a) * 0.24, math.sin(a) * 0.24, -0.20 - 0.10 * (i % 3))
        lathe("Enamel", (p[0], p[1]), [(0.0, p[2] - 0.13), (0.07, p[2] - 0.09), (0.095, p[2]), (0.07, p[2] + 0.09), (0.0, p[2] + 0.13)], tone([(214, 146, 48), (196, 120, 40), (150, 150, 60)][i % 3], 0.08), 0.45, 9)
        tube("Enamel", [p + Z * 0.12, crown + V3(math.cos(a) * 0.08, math.sin(a) * 0.08, 0.05)], 0.010, (170, 140, 60), 0.6, 4)
    if k == 0:                                                                          # the green lamp and grey box strapped to it
        p, green = at(3.05) + V3(0.05, -0.25, 0), (112, 134, 118)
        tube("Enamel", [p + V3(0, 0.05, 0.06), p + V3(0.02, -0.20, -0.06)], [0.06, 0.13], green, 0.5, 12)
        tube("Enamel", [at(3.05), p], 0.02, green, 0.5, 6)
        lathe("Enamel", tuple(at(3.27)[:2]), [(r(3.25) + 0.004, 3.20), (r(3.25) + 0.010, 3.20), (r(3.25) + 0.010, 3.25), (r(3.25) + 0.004, 3.25)], (130, 132, 128), 0.4, 14)
        p = at(2.90) + V3(0.21, -0.02, 0)
        rbox("Enamel", (p[0] - 0.05, p[1] - 0.08, 2.76), (p[0] + 0.07, p[1] + 0.08, 3.02), (150, 158, 150), 0.5, 0.01, True)


# --- Sides, back ---------------------------------------------------------------------------------------------------------------------------
def sides():
    c = tone((236, 234, 230), 0.02)
    f = Facet((W, 0), (W, 40.0))                                                             # north: u = y
    g = Facet((0, 40.0), (0, 0))                                                           # south: u = 40 - y
    for y, z in ((3.18, 4.40), (3.18, 7.53), (10.05, 4.40), (10.05, 7.53), (14.25, 4.40), (19.25, 7.53), (23.85, 4.40), (23.85, 7.53), (28.45, 4.40), (32.65, 7.53)):
        ac_unit(f, y, z, 0.66, 0.44, 0.26)
        for s in (-0.22, 0.22):
            tube("Enamel", [(W, y + s, z - 0.02), (W + 0.24, y + s, z - 0.02), (W, y + s, z - 0.26)], 0.010, (190, 188, 182), 0.6, 4)
    for y, z in ((9.8, 4.40), (14.4, 7.53), (19.4, 4.40), (23.4, 7.53), (27.8, 4.40), (31.75, 7.53)):
        ac_unit(g, 40.0 - y, z, 0.66, 0.44, 0.26)
    for y in (4.05, 17.2, 34.4):                                                              # downpipes with rain heads
        tube("Enamel", [(W + 0.07, y, TOP - 0.62), (W + 0.07, y, 0.18), (W + 0.18, y, 0.06)], 0.05, c, 0.5, 8)
        box("Stucco", (W, y - 0.14, TOP - 0.70), (W + 0.17, y + 0.14, TOP - 0.40), c, 0.3, "XyYzZ")
        for z in (2.6, 5.9, 8.8):
            box("Enamel", (W, y - 0.07, z), (W + 0.125, y + 0.07, z + 0.035), c, 0.5, "XyYzZ")
    tube("Enamel", [(W + 0.03, 5.6, 10.2), (W + 0.03, 5.6, 2.9), (W + 0.03, 9.4, 2.75), (W + 0.03, 24.6, 2.75)], 0.014, (176, 176, 174), 0.6, 5)
    for y in (6.9, 21.2, 33.4):
        tube("Enamel", [(-0.07, y, TOP - 0.4), (-0.07, y, 0.1)], 0.055, c, 0.5, 8)
    tube("Enamel", [(0.02, 17.6, 3.1), (-0.24, 17.6, 3.2), (-0.24, 17.6, 12.6), (-0.10, 17.9, 13.2), (0.25, 18.3, 13.2)], 0.17, (206, 208, 206), 0.4, 14)       # the kitchen's flue (S)
    for z in (4.6, 7.4, 10.2, 12.2):
        lathe("Enamel", (-0.24, 17.6), [(0.172, z), (0.182, z), (0.182, z + 0.05), (0.172, z + 0.05)], (186, 188, 186), 0.4, 14)
    tube("Enamel", [(-0.05, 3.4, 2.4), (-0.05, 3.4, 9.8)], 0.028, c, 0.5, 6)
    tube("Enamel", [(-0.05, 3.6, 2.2), (-0.05, 3.6, 7.6), (-0.05, 6.0, 7.8)], 0.020, c, 0.5, 6)
    # the white lattice that closes the left passage, and what stands behind it
    y, z0, z1, a, b = 0.24, 0.10, 2.18, -1.62, -0.02
    f = Facet((a, y), (b, y))
    ln = b - a
    for p, q, r, s in ((0, 0.05, z0, z1), (ln - 0.05, ln, z0, z1), (0.05, ln - 0.05, z0, z0 + 0.05), (0.05, ln - 0.05, z1 - 0.05, z1)):
        f.box("Enamel", p, q, r, s, -0.02, 0.02, WHITE, 0.5, "oilrTB")
    step, wd = 0.13, 0.026
    hh = z1 - z0
    k = -int(hh / step)
    while k * step < ln:                                                                 # laths both ways, cut to the frame
        for way in (1, -1):
            u0, u1 = max(0.0, k * step), min(ln, k * step + hh)
            if u1 - u0 > 0.06:
                p0, p1 = (u0, z0 + u0 - k * step), (u1, z0 + u1 - k * step)
                if way < 0:
                    p0, p1 = (ln - p0[0], p0[1]), (ln - p1[0], p1[1])
                nx = wd / 1.414
                pts = [(p0[0] - nx / 2, p0[1] + nx / 2), (p0[0] + nx / 2, p0[1] - nx / 2), (p1[0] + nx / 2, p1[1] - nx / 2), (p1[0] - nx / 2, p1[1] + nx / 2)]
                if way < 0:
                    pts = [(p0[0] - nx / 2, p0[1] - nx / 2), (p1[0] - nx / 2, p1[1] - nx / 2), (p1[0] + nx / 2, p1[1] + nx / 2), (p0[0] + nx / 2, p0[1] + nx / 2)]
                d = 0.006 * way
                f.poly("Enamel", [(*p, d) for p in pts], WHITE, 0.5)
                f.poly("Enamel", [(*p, d - 0.0004) for p in pts], WHITE, 0.5, want=(0, 0, -1))
        k += 1
    broadleaf(-1.15, -0.35, 0.03, 1.75, 9, (58, 120, 50))
    ribbed(-1.15, -0.35, 0.03, 0.17, 0.34, (62, 60, 58))
    for x, y, h in ((13.0, 1.3, 0.34), (13.45, 2.3, 0.40), (12.75, 3.2, 0.30)):                     # pots along the right passage
        lathe("Enamel", (x, y), [(h * 0.36, 0.03), (h * 0.5, 0.03 + h), (h * 0.44, 0.03 + h), (0.0, h)], tone((176, 96, 66), 0.08), 0.8, 14)
        clump((x, y, h + 0.22), 0.22, 0.22, 0.24, 90, 0.10)
    # the alley: pipes, service gear, bins (A1, A2)
    R = lambda x, z, d=0.08: (x, D + d, z)  # noqa: E731
    for x, r, zt in ((3.05, 0.06, 10.8), (7.45, 0.075, 10.9), (11.75, 0.055, 10.8), (8.75, 0.05, 9.8)):
        tube("Enamel", [R(x, zt, 0.09), R(x, 0.1, 0.09)], r, c, 0.5, 8)
        for z in (2.7, 5.7, 8.8):
            box("Enamel", (x - 0.1, D, z), (x + 0.1, D + 0.10, z + 0.03), c, 0.5, "xXYzZ")
    rbox("Enamel", (3.55, D, 5.4), (4.85, D + 0.30, 7.0), (196, 198, 194), 0.5, 0.015, True)                        # the transformer's box and its fat conduits
    for x in (3.75, 4.05, 4.35, 4.65):
        tube("Enamel", [R(x, 5.42, 0.14), R(x, 3.2, 0.14), R(x + 0.05, 3.0, 0.10), R(x + 0.05, 0.05, 0.10)], 0.055, (238, 238, 236), 0.5, 8)
    tube("Enamel", [R(4.2, 7.0, 0.12), R(4.2, 8.4, 0.12), R(4.2, 8.6, 0.30)], 0.045, (200, 200, 196), 0.5, 8)
    for x, z in ((8.95, 1.1), (3.35, 1.1), (3.35, 1.7)):
        box("Enamel", (x - 0.14, D, z), (x + 0.14, D + 0.16, z + 0.45), tone((186, 188, 186), 0.03), 0.5, "xXYzZ")
    for x in (1.2, 2.9):                                                                  # two blue bins
        blue = tone((44, 84, 142), 0.05)
        box("Enamel", (x - 0.65, D + 0.25, 0.18), (x + 0.65, D + 1.15, 1.12), blue, 0.5, "xXyYz")
        G.poly("Enamel", [(x - 0.68, D + 0.22, 1.32), (x + 0.68, D + 0.22, 1.32), (x + 0.68, D + 1.20, 1.13), (x - 0.68, D + 1.20, 1.13)], (34, 36, 40), 0.6, want=Z)
        for s in (-1, 1):
            G.poly("Enamel", [(x + 0.65 * s, D + 0.25, 1.12), (x + 0.65 * s, D + 1.15, 1.12), (x + 0.65 * s, D + 0.25, 1.30)], blue, 0.5, want=(s, 0, 0))
        G.poly("Enamel", [(x - 0.65, D + 0.25, 1.12), (x + 0.65, D + 0.25, 1.12), (x + 0.65, D + 0.25, 1.30), (x - 0.65, D + 0.25, 1.30)], blue, 0.5, want=(0, -1, 0))
        sign("740", Facet((x + 0.3, D + 1.15), (x - 0.3, D + 1.15)).place(0.1, 0.5, 0.0), 0.24, 0.40, "Arial Bold.ttf", face=(238, 238, 236), depth=0.003)
        for dx in (-0.5, 0.5):
            for y in (D + 0.38, D + 1.02):
                lathe("Enamel", (x + dx, y), [(0.0, 0.03), (0.05, 0.03), (0.05, 0.17), (0.0, 0.18)], (40, 40, 42), 0.6, 8)
    F = Facet((W, D), (0, D))
    F.box("Enamel", W - 6.9, W - 5.9, 2.62, 2.92, 0.0, 0.02, (112, 136, 160), 0.5)


# --- Roof --------------------------------------------------------------------------------------------------------------------------------------
def top():
    pale, t = dirty(M.WALL, 0.10), 0.22
    a, b = front(M.BAY[0][0]), front(M.BAY[-1][1])
    parapet(BODY, 0, a, ROOF, TOP, t, M.WALL, pale, capped=False)
    parapet(BODY, b, BODY.length, ROOF, TOP, t, M.WALL, pale, capped=False)
    stepped(BODY, [(front(p), front(q), z - 0.022) for p, q, z in M.BAY], TOP, ROOF, M.WALL, t, cap=0.022, cap_colour=(250, 249, 247))
    yt = M.TERRACE
    deck(rect(0.2, 0.2, W - 0.2, yt), ROOF, (170, 168, 164))
    deck(rect(0.2, yt, W - 0.2, D - 0.2), ROOF + 0.10, (222, 222, 218))
    G.poly("Stucco", [(0.2, yt, ROOF), (W - 0.2, yt, ROOF), (W - 0.2, yt, ROOF + 0.10), (0.2, yt, ROOF + 0.10)], (214, 212, 208), 0.2, want=(0, -1, 0))
    n = 44
    for k in range(n):                                                                     # dark boards
        y0, y1 = 0.55 + 7.1 * k / n, 0.55 + 7.1 * (k + 1) / n
        box("Stucco", (0.45, y0 + 0.004, ROOF), (W - 0.45, y1 - 0.004, ROOF + 0.03), tone((106, 90, 76), 0.10), 0.7, "xXyYZ")
    c = (238, 238, 236)
    line = [(0.10, yt - 0.1), (0.10, 0.09), (7.76, 0.09)]
    for (x0, y0), (x1, y1) in zip(line[:-1], line[1:]):                                       # the white rail: three pipes
        for z, r in ((11.36, 0.013), (11.58, 0.013), (11.80, 0.019)):
            tube("Enamel", [(x0, y0, z), (x1, y1, z)], r, c, 0.4, 6)
        m = max(1, round(math.hypot(x1 - x0, y1 - y0) / 1.27))
        for k in range(m + 1):
            p = (x0 + (x1 - x0) * k / m, y0 + (y1 - y0) * k / m)
            tube("Enamel", [(*p, TOP - 0.01), (*p, 11.80)], 0.018, c, 0.4, 6)
    for y in np.linspace(0.6, yt - 0.1, 6):                                                    # the right side's, a green hedge inside it
        tube("Enamel", [(W - 0.10, y, TOP), (W - 0.10, y, 11.80)], 0.018, c, 0.4, 6)
    for z in (11.50, 11.80):
        tube("Enamel", [(W - 0.10, 0.6, z), (W - 0.10, yt - 0.1, z)], 0.016, c, 0.4, 6)
    hedge(W - 0.75, 3.7, W - 0.30, 5.8, ROOF + 0.35, 1.05, 70, 0.13)
    box("Stucco", (W - 0.78, 3.65, ROOF + 0.03), (W - 0.27, 5.85, ROOF + 0.38), (226, 224, 218), 0.3, "xXyYZ")
    # a camera on the parapet, light strings on two poles
    rbox("Enamel", (4.81, -0.02, TOP), (4.92, 0.08, TOP + 0.05), WHITE, 0.4, 0.008)
    tube("Enamel", [(4.865, 0.02, TOP - 0.015), (4.865, -0.14, TOP - 0.035)], 0.035, WHITE, 0.35, 9)
    lathe("Enamel", (4.865, -0.11), [(0.0, TOP - 0.115), (0.045, TOP - 0.10), (0.058, TOP - 0.055), (0.0, TOP - 0.05)], (40, 40, 42), 0.2, 10)
    p1, p2 = V3(2.64, 0.35, 12.79), V3(5.20, 0.35, 12.84)
    tube("Enamel", [(2.44, 0.35, ROOF), p1], 0.016, (70, 70, 72), 0.5, 6)
    tube("Enamel", [(5.20, 0.35, ROOF), p2], 0.016, (70, 70, 72), 0.5, 6)
    for a_, b_, sag in ((p1, V3(0.4, 5.6, 12.6), 0.25), (p1, p2, 0.16), (p2, V3(8.85, 0.12, 12.46), 0.18), (p2, V3(10.0, 5.9, 12.7), 0.3), (V3(0.4, 5.6, 12.6), V3(10.0, 5.9, 12.7), 0.4)):
        q = [a_ + (b_ - a_) * t_ - Z * sag * 4 * t_ * (1 - t_) for t_ in np.linspace(0, 1, 13)]
        tube("Enamel", q, 0.005, (40, 40, 42), 0.6, 3)
        for p in q[1:-1]:
            lathe("Neon", (p[0], p[1]), [(0.0, p[2] - 0.085), (0.026, p[2] - 0.06), (0.018, p[2] - 0.025), (0.0, p[2] - 0.02)], (255, 220, 160), 0.4, 6)
    for p in (V3(0.4, 5.6, 0), V3(10.0, 5.9, 0)):
        tube("Enamel", [p + Z * ROOF, p + Z * (12.7)], 0.018, (70, 70, 72), 0.5, 6)
    # loungers and umbrellas of the sun terrace (satellite)
    red = (188, 40, 48)
    for x, y in ((1.2, 1.6), (2.3, 1.6), (3.9, 1.7), (5.0, 1.7), (7.0, 2.0), (8.1, 2.0)):
        z = ROOF + 0.03
        for u in (x, x + 0.62):
            tube("Enamel", [(u, y, z + 0.30), (u, y + 1.25, z + 0.30), (u, y + 1.82, z + 0.66)], 0.018, WHITE, 0.4, 5)
            for yy in (y + 0.1, y + 1.2):
                tube("Enamel", [(u, yy, z), (u, yy, z + 0.30)], 0.016, WHITE, 0.4, 5)
        cc = tone(red, 0.05)
        for q in ([(x, y, 0.33), (x + 0.62, y, 0.33), (x + 0.62, y + 1.25, 0.33), (x, y + 1.25, 0.33)], [(x, y + 1.25, 0.33), (x + 0.62, y + 1.25, 0.33), (x + 0.62, y + 1.82, 0.69), (x, y + 1.82, 0.69)]):
            G.poly("Fabric", [(p[0], p[1], p[2] + z) for p in q], cc, 0.5, want=Z)
            G.poly("Fabric", [(p[0], p[1], p[2] + z - 0.004) for p in q], cc, 0.5, want=-Z)
    for x, y, cc in ((3.3, 4.6, red), (6.2, 4.9, (44, 42, 44)), (9.0, 5.0, red)):
        umbrella(x, y, ROOF + 0.03, 1.25, 2.05, cc, 0.14, WHITE)
        table(x, y + 0.0, ROOF + 0.03, 0.32, (240, 240, 238), (60, 60, 62), set_=False)
    # behind: two blocks under pale metal roofs, air conditioners, vents
    rz = ROOF + 0.10
    for x0, y0, x1, y1, h in ((2.0, 8.6, 5.6, 14.4, 2.35), (7.2, 9.2, 10.8, 13.2, 2.15)):
        bulkhead(x0, y0, x1, y1, rz, h, M.WALL)
        m = round((x1 - x0) / 0.42)
        for k in range(m):
            u0, u1 = x0 - 0.10 + (x1 - x0 + 0.20) * k / m, x0 - 0.10 + (x1 - x0 + 0.20) * (k + 1) / m
            box("Enamel", (u0, y0 - 0.12, rz + h + 0.10), (u1 - 0.02, y1 + 0.12, rz + h + 0.14), tone((204, 208, 210), 0.03), 0.45, "xXyYZ")
            box("Enamel", (u1 - 0.03, y0 - 0.12, rz + h + 0.14), (u1 - 0.01, y1 + 0.12, rz + h + 0.18), (194, 198, 200), 0.45, "xXyYZ")
        box("Enamel", (x0 - 0.10, y0 - 0.12, rz + h + 0.085), (x1 + 0.10, y1 + 0.12, rz + h + 0.10), (176, 180, 182), 0.5, "xXyYz")
        f = Facet((x0 + 0.6, y0 - 0.02), (x0 + 1.5, y0 - 0.02))
        f.box("Enamel", 0, 0.9, rz, rz + 2.0, 0, 0.03, (200, 204, 204), 0.5)
    for x, y, w, d, h in ((1.4, 16.5, 1.5, 1.1, 1.1), (3.6, 16.6, 1.3, 1.0, 1.0), (7.6, 15.4, 1.6, 1.2, 1.2), (9.9, 15.8, 1.2, 1.0, 0.9), (2.2, 25.0, 1.3, 1.0, 1.0), (8.8, 27.0, 1.3, 1.0, 1.0)):
        rooftop(x, y, rz, w, d, h)
    for x, y in ((6.2, 17.5), (4.2, 21.5), (9.6, 22.0), (6.4, 26.5), (2.8, 31.0), (8.4, 32.5), (5.6, 35.5)):
        cyl("Enamel", x, y, 0.07, rz, rz + 0.55, (190, 190, 186), 0.6, sides=10)
        lathe("Enamel", (x, y), [(0.12, rz + 0.55), (0.10, rz + 0.62), (0.0, rz + 0.66)], (180, 180, 176), 0.6, 10)
    for y in (20.0, 24.0, 28.5, 33.5):                                                       # seams of the white membrane
        box("Stucco", (0.3, y, rz), (W - 0.3, y + 0.12, rz + 0.008), (206, 206, 200), 0.3, "xXyYZ")


# --- Ground ---------------------------------------------------------------------------------------------------------------------------------------
def grounds():
    x0, _, x1, y1 = M.LOT
    yb = M.PORCH
    walk_to_kerb(x0, x1, yb, M.WALK, 1.52, kerb=False)
    tan = (206, 196, 182)
    for a, b, c, d in ((x0, yb, -0.90, y1), (12.35, yb, x1, y1)):
        tiles(a, b, c, d, 0.03, 1.2, (tan,), 0.005, spread=0.05)
    tiles(-0.90, 0.0, 0.0, y1, 0.03, (0.9, 1.2), (tan,), 0.005)
    tiles(W, 0.0, 12.35, y1, 0.03, (0.16, 1.2), (tan,), 0.0)
    lathe("Stone", (4.4, -7.35), [(0.31, 0.032), (0.29, 0.034), (0.0, 0.0345)], (120, 112, 100), 0.35, 22)                       # covers in the walk
    G.poly("Stone", [(9.9, -7.9, 0.033), (10.5, -7.9, 0.033), (10.5, -7.5, 0.033), (9.9, -7.5, 0.033)], (150, 142, 128), 0.35, want=Z)
    for px, py, *_ in M.PALMS:                                                                  # the palms' beds
        G.poly("Ground", [(max(px - 0.42, x0 + 0.02), py - 0.5, 0.034), (min(px + 0.42, x1 - 0.02), py - 0.5, 0.034), (min(px + 0.42, x1 - 0.02), py + 0.5, 0.034), (max(px - 0.42, x0 + 0.02), py + 0.5, 0.034)], (112, 92, 70), 0.95, want=Z)
        for _ in range(16):
            a, r = RNG.uniform(0, 6.28), RNG.uniform(0.18, 0.34)
            clump((px + r * math.cos(a), py + r * math.sin(a), 0.07), 0.06, 0.06, 0.05, 7, 0.08, greens=[(92, 132, 56), (120, 150, 70)])
    yellow = (232, 178, 74)
    ky = lambda x: float(deco.kerb_y(M, x) or -8.9)  # noqa: E731
    n = 22
    for k in range(n):
        a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
        ka, kb = ky(a), ky(b)
        c = dirty(tone(yellow, 0.05), RNG.uniform(0.05, 0.28))
        G.poly("Stone", [(a, ka, 0.03), (b, kb, 0.03), (b, kb + 0.15, 0.03), (a, ka + 0.15, 0.03)], c, 0.2, want=Z)
        G.poly("Stone", [(a, ka, -0.14), (b, kb, -0.14), (b, kb, 0.03), (a, ka, 0.03)], c * 0.9, 0.3, want=(0, -1, 0))
        G.poly("Stone", [(a, ka + 0.15, 0.0), (b, kb + 0.15, 0.0), (b, kb + 0.15, 0.03), (a, ka + 0.15, 0.03)], c * 0.8, 0.3, want=(0, 1, 0))
    for x, s in ((x0, -1), (x1, 1)):
        k = ky(x)
        G.poly("Stone", [(x, k, -0.14), (x, y1, -0.14), (x, y1, 0.017), (x, k, 0.017)], (150, 142, 132), 0.3, want=(s, 0, 0))
    for a, b in ((x0, 0.0), (W, x1)):
        G.poly("Stone", [(a, y1, -0.14), (b, y1, -0.14), (b, y1, 0.017), (a, y1, 0.017)], (150, 142, 132), 0.3, want=(0, 1, 0))


def model():
    parts = (walls, box_windows, trough, ship, letters, canopies, ground_floor, porch, terrace, lambda: palm(0), lambda: palm(1), sides, top, grounds)
    for part in parts:
        part()
        if os.environ.get("BL_COUNT"):
            print("COUNT", part.__name__, G.count())


V = standard_views(W, H, D)
V["day"] = dict(eye=(W + 2.2, -19.5, 1.75), at=(6.0, 0.0, 6.0), fov=48)
V["front"] = dict(eye=(W / 2, -36.0, 4.2), at=(W / 2, 0, 6.2), fov=25)
V["street"] = dict(eye=(-4.2, -10.6, 1.7), at=(6.6, -1.0, 4.3), fov=66)
V["close"] = dict(eye=(3.0, -8.4, 1.65), at=(8.2, 0.2, 3.2), fov=58)
V["left"] = dict(eye=(-15.0, -16.0, 9.0), at=(4.0, 8.0, 6.0), fov=50)
V["north"] = dict(eye=(W + 20.0, 6.0, 8.0), at=(W, 16.0, 5.0), fov=72)
V["south"] = dict(eye=(-20.0, 10.0, 8.0), at=(0.0, 18.0, 5.0), fov=72)
V["aerial"] = dict(eye=(W + 16.0, -22.0, 28.0), at=(W * 0.5, 9.0, 6.0), fov=42)
V["above"] = dict(eye=(W * 0.5 - 14.0, 12.0, 42.0), at=(W * 0.5, 16.0, 6.0), fov=52)
V["back"] = dict(eye=(W * 0.5 + 5.0, D + 14.0, 6.0), at=(W * 0.5, D, 5.0), fov=62)
V["sign"] = dict(eye=(3.0, -7.6, 3.6), at=(5.6, 0.0, 4.6), fov=50)
V["bay"] = dict(eye=(11.6, -8.5, 7.5), at=(9.9, 0.0, 9.8), fov=44)
V["door"] = dict(eye=(9.6, -7.2, 1.65), at=(9.2, 0.2, 1.75), fov=50)
V["shop"] = dict(eye=(3.6, -7.4, 1.65), at=(3.8, 0.6, 1.5), fov=54)
V["terrace_top"] = dict(eye=(6.0, -10.5, 7.5), at=(6.2, -3.6, 0.6), fov=74)
V["passage"] = dict(eye=(-6.5, 5.5, 3.2), at=(-0.4, 0.3, 1.1), fov=40)
V["roof"] = dict(eye=(-4.0, -7.0, 19.0), at=(6.5, 5.0, 10.6), fov=52)
V["match"] = M.CAMERAS["M276"]
V["match_low"] = M.CAMERAS["M272"]
V["match_left"] = M.CAMERAS["S310"]
V["match_shop"] = M.CAMERAS["S305"]
V["match_right"] = M.CAMERAS["N252"]
V["match_right_low"] = M.CAMERAS["N248"]
V["match_sign"] = M.CAMERAS["Mblv"]
V["match_hotel"] = M.CAMERAS["Mhot"]
# BL_CLEAR=1 leaves the neighbours out, for looking at the sides and the back
run(model, V, clear={i for i, *_ in deco.neighbours(M, 90)} if os.environ.get("BL_CLEAR") else ())
