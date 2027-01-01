"""The Tides, 1220 Ocean Drive, in Blender (tides.py has the sources, sizes and colours).

  Tools/landmarks/bl.sh tides [--reuse] [--draft] [--audit] --render day front street close night night_street match
"""
import os
import random
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import letters  # noqa: E402
import tides as M  # noqa: E402
from deco_kit import *  # noqa: E402,F403
import deco_kit  # noqa: E402


def room(lit=None, style=None):
    """The hotel's rooms: mostly dark glass by day, some drawn curtains, a few blinds."""
    return _room(lit, style or RNG.choices(("dark", "curtain", "blind"), (72, 17, 11))[0])


_room, deco_kit.room = deco_kit.room, room
_pane, _window = deco_kit.pane, deco_kit.window
WR = random.Random(1220)                                      # (its own dice: the windows stay as they are when plants change)


_deck = []


def awake():
    """Is this room lit: dealt from a small shuffled pack, so that lit windows neither line up nor crowd."""
    if not _deck:
        _deck.extend([k < round(M.LIT * 11) for k in range(11)])
        WR.shuffle(_deck)
    return _deck.pop()


class Look(float):
    """What one window shows, as the Glass alpha of each part of it: open glass, curtains drawn part
    of the way, a blind let down part of the way, and against a lit room the dark shapes of what
    stands in it. It is also the alpha of the open glass, for whatever wants a plain number."""

    def __new__(cls, z, lit=None, kind=None, u=None, low=None, things=None):
        lit = awake() if lit is None else lit
        kind = kind or WR.choices(("curtain", "blind", "drapes", "lowered", "open"), (23, 38, 23, 13, 3) if lit else (7, 5, 11, 7, 70))[0]
        me = super().__new__(cls, _room(lit, kind if kind in ("curtain", "blind") else "dark"))
        me.z, me.u, me.kind, me.left, me.right, me.drop, me.shapes = z, u, kind, 0.0, 0.0, 0.0, []
        me.cloth, me.slats, me.dark = _room(lit, "curtain"), _room(lit, "blind"), _room(False, "dark")
        if kind == "drapes":
            me.left, me.right = WR.choice(((0.38, 0.36), (0.30, 0.44), (0.44, 0.33), (0.18, 0.60), (0.62, 0.16), (0.33, 0.34)) if lit else ((0.30, 0.30), (0.22, 0.24), (0.36, 0.33), (0.14, 0.52), (0.55, 0.12), (0.17, 0.16)))
            me.left, me.right = me.left + WR.uniform(-0.05, 0.05), me.right + WR.uniform(-0.05, 0.05)
        elif kind == "lowered":
            me.drop = WR.uniform(0.45, 0.82) if lit else WR.uniform(0.28, 0.72)
        if lit and kind not in ("curtain", "blind"):
            low = WR.uniform(0.10, 0.24) if low is None else low
            me.shapes = [(0.0, 1.0, low)]
            for _ in range(WR.choice((1, 1, 2)) if things is None else things):       # a headboard, a lamp, a chair, somebody
                a = WR.uniform(0.12, 0.74)
                me.shapes.append((a, a + WR.uniform(0.07, 0.20), low + WR.uniform(0.08, 0.34)))
        return me

    def cuts(self):
        return [self.left, 1 - self.right] + [q for a, b, _ in self.shapes for q in (a, b)], [1 - self.drop] + [h for _, _, h in self.shapes]

    def at(self, p, q):
        if p < self.left or p > 1 - self.right:
            return self.cloth
        if q > 1 - self.drop:
            return self.slats
        return self.dark if any(a < p < b and q < h for a, b, h in self.shapes) else float(self)


def pane(f, u0, u1, z0, z1, d, alpha, colour=None, tip=0.010):
    """The toolkit's sheet of glass, in parts where a Look says that its parts differ."""
    if not isinstance(alpha, Look):
        return _pane(f, u0, u1, z0, z1, d, alpha, colour, tip)
    (a0, a1), (b0, b1) = alpha.u or (0.0, f.L), alpha.z
    cu, cz = alpha.cuts()
    n = [(WR.uniform(-tip, tip), WR.uniform(-tip, tip), 1)] * 4
    us = sorted({u0, u1} | {a0 + c * (a1 - a0) for c in cu if u0 + 0.004 < a0 + c * (a1 - a0) < u1 - 0.004})
    zs = sorted({z0, z1} | {b0 + c * (b1 - b0) for c in cz if z0 + 0.004 < b0 + c * (b1 - b0) < z1 - 0.004})
    for p, q in zip(us[:-1], us[1:]):
        run = []                                              # cells one over another that show the same are one sheet
        for lo, hi in zip(zs[:-1], zs[1:]):
            v = alpha.at(((p + q) / 2 - a0) / (a1 - a0), ((lo + hi) / 2 - b0) / (b1 - b0))
            if run and run[-1][2] == v:
                run[-1][1] = hi
            else:
                run.append([lo, hi, v])
        for lo, hi, v in run:
            f.poly("Glass", [(p, lo, d), (q, lo, d), (q, hi, d), (p, hi, d)], colour or M.GLASS, v, normals=n)


def window(path, h, make=None, alpha=None, **k):
    return _window(path, h, make or casement, alpha=Look((h[2], h[3])) if alpha is None else alpha, **k)


deco_kit.pane = pane
BARS = (170, 177, 172)


def casement(f, u0, u1, z0, z1, cols=((1.0, 1), (1.72, 2), (1.0, 1)), rows=5, alpha=None, d=0.0, bar=0.008, edge=0.034, post=0.026):
    """The hotel's steel windows as they look: white posts, thin grey glazing bars set back in the light."""
    c, g = tone(M.FRAME, 0.03, 0.005), tone(BARS, 0.04, 0.005)
    alpha = Look((z0, z1), u=(u0, u1)) if alpha is None else alpha
    if isinstance(cols, int):
        cols = [(1.0, 1)] * cols
    frame_(f, u0, u1, z0, z1, d, edge, 0.050, c)
    total = sum(w for w, _ in cols)
    u, span = u0 + edge, u1 - u0 - 2 * edge
    lo, hi = z0 + edge, z1 - edge
    for k, (w, panes) in enumerate(cols):
        a, b = u, u + span * w / total
        u = b
        pane(f, a, b, lo, hi, d + 0.006, alpha, tip=0.016)
        if k:
            f.box("Enamel", a - post, a + post, lo, hi, d, d + 0.046, c, 0.42, "olr")
        for p in range(1, panes):
            x = a + (b - a) * p / panes
            f.box("Enamel", x - bar, x + bar, lo, hi, d, d + 0.022, g, 0.42, "olr")
        for r in range(1, rows):
            z = lo + (hi - lo) * r / rows
            f.box("Enamel", a, b, z - bar, z + bar, d, d + 0.020, g, 0.42, "oTB")


def table(x, y, z=0.03, r=0.36, top=(236, 234, 228), leg=(60, 60, 62), square=False, set_=True):
    """The toolkit's table, laid with folded napkins, a flower and stemmed glasses that have an inside."""
    _table(x, y, z, r, top, leg, square, False)
    if not set_:
        return
    t = z + 0.751
    for sx, sy in ((-1, 0), (1, 0)):
        a, b = x + sx * r * 0.55, y + sy * r * 0.55
        rbox("Fabric", (a - 0.05, b - 0.09, t), (a + 0.05, b + 0.09, t + 0.016), (240, 238, 230), 0.5, 0.006)
        gx, gy = a + 0.02, b + 0.15 * (1 if sx > 0 else -1)
        lathe("Enamel", (gx, gy), [(0.030, t), (0.030, t + 0.003), (0.004, t + 0.008), (0.004, t + 0.075), (0.030, t + 0.105), (0.036, t + 0.135), (0.030, t + 0.180), (0.027, t + 0.180), (0.032, t + 0.135), (0.026, t + 0.110), (0.0, t + 0.088)],
              (206, 216, 218), 0.08, 9)
    lathe("Enamel", (x, y), [(0.028, t), (0.036, t + 0.04), (0.022, t + 0.08), (0.0, t + 0.075)], (232, 230, 222), 0.3, 10)
    clump((x, y, t + 0.12), 0.05, 0.05, 0.045, 18, 0.045, greens=[(214, 70, 96), (240, 200, 90), (92, 124, 60)])


_table, deco_kit.table = deco_kit.table, table
_H2 = np.random.RandomState(36).rand(256, 256)


def vn2(x, y):
    """Value noise in two directions, 0..1."""
    i, j = math.floor(x), math.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    h = lambda a, b: _H2[(i + a) & 255, (j + b) & 255]  # noqa: E731
    return (h(0, 0) * (1 - u) + h(1, 0) * u) * (1 - v) + (h(0, 1) * (1 - u) + h(1, 1) * u) * v

begin(M, seed=1936, wall=M.WALL, trim=M.WALL, frame=M.FRAME, glass=M.GLASS, grime=(120, 106, 86), roof=(176, 168, 152), iron=M.BRONZE,
      lit=M.LIT, drips=(30.8, 28.12, 33.42, 12.68, 6.49))
W, DT, MID, CX, CP = M.W, M.DT, M.MID, M.CX, M.CP
CX0, CX1 = MID - CX, MID + CX
ROWS = [M.ROW0 + M.STOREY * k for k in range(-2, 5)]          # window heads, from the portal's row up to the fifth over the ledge
SPAN = M.STOREY - M.WIN_H                                     # wall between a head and the next sill
COLS = [MID - M.COL, MID, MID + M.COL]
LAND, TERR = M.LANDING, M.TERRACE
E1, E2 = 0.012, 0.026                                         # the columns' double step

PW = Path.plan(rect(0, 0, W, DT))                             # the wings' block
PC = Path.plan([(CX0, -CP), (CX1, -CP), (CX1, DT + M.CP_BACK), (CX0, DT + M.CP_BACK)])
grow = lambda d: Path.plan([(CX0 - d, -CP - d), (CX1 + d, -CP - d), (CX1 + d, DT + M.CP_BACK + d), (CX0 - d, DT + M.CP_BACK + d)])  # noqa: E731
line = lambda a, b: Path.plan([a, b], closed=False, arris=0)  # noqa: E731


def plane(y, back=False):
    """A straight front at depth y whose distance along is x (or W - x on the back)."""
    return line((W, y), (0, y)) if back else line((0, y), (W, y))


def near(c, spread=0.015):
    """A plain sRGB colour a shade lighter or darker (deco_kit's band() takes no arrays)."""
    k = 1 + RNG.uniform(-spread, spread)
    return tuple(min(255.0, v * k) for v in c)


# --- Pieces -----------------------------------------------------------------------------------------------
def hole(s, head, w=M.WIN_W, h=M.WIN_H):
    return (s - w / 2, s + w / 2, head - h, head)


def win(path, h, rows=5, cols=((1.0, 1), (1.72, 2), (1.0, 1)), depth=0.105, sill_=True, **k):
    window(path, h, casement, depth=depth, with_sill=False, cols=cols, rows=rows, **k)
    if sill_:
        sill(path, h[0], h[1], h[2], out=0.025, h=0.035, over=0.0, back=depth - 0.02)


def raised(path, s0, s1, z0, z1, d=0.04, ends=(True, True)):
    """A raised flat band, its lower edge dark with dust as on the building."""
    wall(path, s0, s1, z0, z1, d=d, foot=False, drips=(z1 + 0.02,), step=(0.45, 0.75))
    flat_s(path, s0, s1, 0, d, z1, "Stucco", dirty(M.WALL, 0.35), 0.2)
    flat_s(path, s0, s1, 0, d, z0, "Stucco", dirty(M.WALL, 0.5), 0.2, down=True)
    for s, left, on in ((s0, True, ends[0]), (s1, False, ends[1])):
        if on:
            end_s(path, s, z0, z1, 0, d, "Stucco", dirty(M.WALL, 0.12), 0.12, left)


def channel(path, s, z0, z1, holes, step=(0.45, 0.6)):
    """The shallow double step round a column of windows; returns the hole to leave in the wall."""
    (b, a) = M.CHAN
    for lo, hi in ((s - a, s - b), (s + b, s + a)):
        wall(path, lo, hi, z0, z1, d=-E1, foot=False, step=(1, 0.8))
    wall(path, s - b, s + b, z0, z1, [h for h in holes], d=-E2, foot=False, step=step)
    for u, d0, d1 in ((a, -E1, 0.0), (b, -E2, -E1)):
        end_s(path, s - u, z0, z1, d0, d1, "Stucco", dirty(M.WALL, 0.16), 0.12, False)
        end_s(path, s + u, z0, z1, d0, d1, "Stucco", dirty(M.WALL, 0.16), 0.12, True)
        lo, hi = (s - u, s + u)
        flat_s(path, lo, hi, d0, d1, z1, "Stucco", dirty(M.WALL, 0.42), 0.2, down=True)
        flat_s(path, lo, hi, d0, d1, z0, "Stucco", dirty(M.WALL, 0.3), 0.2)
    return (s - a, s + a, z0, z1)


def fins(path, s, z0, z1, n=4, half=0.93, split=0.055, out=0.030):
    """A spandrel: two stacks of flat courses with a thin dark groove under each."""
    h = (z1 - z0) / n
    gap = 0.020
    for a, b in ((s - half, s - split), (s + split, s + half)):
        strip(path, a, b, z0, z1, 0.002, "Stucco", dirty(M.WALL, 0.55), 0.2)
        for k in range(n):
            f, t = z0 + h * k + (gap if k else 0.0), z0 + h * (k + 1)
            band(path, a, b, [(0.0, f), (out - 0.004, f), (out, f + 0.004), (out, t - 0.004), (out - 0.004, t), (0.0, t)], near(M.WALL, 0.008), wear=0.10)


def small(path, s, head, w=0.92, h=1.06, depth=0.10):
    window(path, (s - w / 2, s + w / 2, head - h, head), casement, depth=depth, with_sill=False, cols=((1.0, 3),), rows=3)


FINE = 2.9                                                    # the keystone scan laid this much finer: its lumps read as big grey veins at 1


def stone(path, s0, s1, z0, z1, courses, d=0.0, length=1.9, colour=M.KEYSTONE, grid=0.092, lichen=1.0, off=0.0, joint=0.004, alpha=0.2):
    """Slabs of keystone: courses = heights from z0 up (or a number), each slab its own shade, blotched
    with dark lichen that thickens upward and under ledges."""
    if isinstance(courses, int):
        courses = [z0 + (z1 - z0) * k / courses for k in range(courses + 1)]
    strip(path, s0, s1, z0, z1, d - 0.010, "Stone", L(colour) * 0.30, 0.3)
    top = courses[-1]
    for j, (a, b) in enumerate(zip(courses[:-1], courses[1:])):
        cuts = [s0]
        x = s0 + length * (0.5 if j % 2 else 1.0) + off
        while x < s1 - length * 0.35:
            cuts.append(x)
            x += length * RNG.uniform(0.92, 1.08)
        cuts.append(s1)
        for u, v in zip(cuts[:-1], cuts[1:]):
            c = np.minimum(1.0, tone(colour, 0.05, 0.014))
            uvo = (RNG.random() * 3, RNG.random() * 3)
            u0, v0 = u + (joint / 2 if u > s0 else 0), v - (joint / 2 if v < s1 else 0)
            z_0, z_1 = a + (joint / 2 if j else 0), b - (joint / 2 if j < len(courses) - 2 else 0)
            nu, nz = max(1, round((v0 - u0) / grid)), max(1, round((z_1 - z_0) / grid))

            def shade(p, z):
                pits = vn2(p * 13.0 + 11, z * 13.0 + 5) * 0.4 + vn2(p * 27.0, z * 27.0 + 70) * 0.6
                k = max(0.0, pits - 0.40) * (0.40 + 1.0 * max(0.0, vn2(p * 1.5 + 40, z * 1.5) - 0.25)) * lichen * 0.42                       # (faint: on a 9 cm mesh more of it runs into diagonal veins)
                k += 0.07 * lichen * max(0.0, vn2(p * 1.9 + 71, z * 1.9 + 3) - 0.35)
                k += 0.10 * lichen * max(0.0, 1 - (top - z) / 0.30) * vn2(p * 4.1, z * 2.0 + 9)
                return dirty(c, min(0.34, k), (150, 135, 110))
            us = sorted([u0 + (v0 - u0) * i / nu for i in range(nu + 1)] + [q for g in path.segs for q in (g.s, g.s + g.ln) if u0 + 1e-4 < q < v0 - 1e-4])
            us = [q for k, q in enumerate(us) if k == 0 or q - us[k - 1] > 1e-5]
            for p0, p1 in zip(us[:-1], us[1:]):
                for m in range(nz):
                    q0, q1 = z_0 + (z_1 - z_0) * m / nz, z_0 + (z_1 - z_0) * (m + 1) / nz
                    g = path.seg((p0 + p1) / 2)
                    n = path.N((p0 + p1) / 2, g, (p0 + p1) / 2)
                    G.poly("Stone", [path.P(p0, q0, d, g), path.P(p1, q0, d, g), path.P(p1, q1, d, g), path.P(p0, q1, d, g)],
                           [shade(p0, q0), shade(p1, q0), shade(p1, q1), shade(p0, q1)], alpha, want=n, uv=[(u_ * FINE + uvo[0], v_ * FINE + uvo[1]) for u_, v_ in ((p0, q0), (p1, q0), (p1, q1), (p0, q1))])


def travertine(x0, x1, y, z0, z1, back, along=1.45, nose=0.022, front=True):
    """One step: long blocks, each with its own shade, a nosing with a shadow under it, a tread."""
    n = max(1, round((x1 - x0) / along))
    cuts = [x0] + [x0 + (x1 - x0) * (k + RNG.uniform(-0.18, 0.18)) / n for k in range(1, n)] + [x1]
    lip = 0.045
    for a, b in zip(cuts[:-1], cuts[1:]):
        c = tone(M.TRAVERTINE, 0.055, 0.016)
        a, b = a + 0.0015, b - 0.0015
        f = Facet((a, y), (b, y))
        w = b - a
        zs = [z0, z0 + 0.045, z1 - lip]
        for k in range(2):
            f.poly("Stone", [(0, zs[k], -nose), (w, zs[k], -nose), (w, zs[k + 1], -nose), (0, zs[k + 1], -nose)], [dirty(c, 0.34 if k == 0 else 0.10)] * 2 + [dirty(c, 0.08)] * 2, 0.2)
        f.poly("Stone", [(0, z1 - lip, -nose), (w, z1 - lip, -nose), (w, z1 - lip, 0), (0, z1 - lip, 0)], dirty(c, 0.6), 0.2, want=(0, -1, 0))
        f.poly("Stone", [(0, z1 - lip, 0), (w, z1 - lip, 0), (w, z1 - 0.012, 0), (0, z1 - 0.012, 0)], dirty(c, 0.05), 0.2)
        f.poly("Stone", [(0, z1 - 0.012, 0), (w, z1 - 0.012, 0), (w, z1, -0.012), (0, z1, -0.012)], c, 0.2, want=(0, 1, 1))
        G.poly("Stone", [(a, y + 0.012, z1), (b, y + 0.012, z1), (b, back, z1), (a, back, z1)], [dirty(c, 0.06)] * 2 + [dirty(c, 0.20)] * 2, 0.2, want=Z, uvo=(RNG.random(), RNG.random()))
    if n > 1:
        m = L(M.TRAVERTINE) * 0.3
        G.poly("Stone", [(x0, y + nose + 0.004, z0), (x1, y + nose + 0.004, z0), (x1, y + nose + 0.004, z1 - 0.004), (x0, y + nose + 0.004, z1 - 0.004)], m, 0.3, want=(0, -1, 0))
        G.poly("Stone", [(x0, y + 0.004, z1 - lip), (x1, y + 0.004, z1 - lip), (x1, y + 0.004, z1 - 0.008), (x0, y + 0.004, z1 - 0.008)], m, 0.3, want=(0, -1, 0))
        G.poly("Stone", [(x0, y + 0.012, z1 - 0.004), (x1, y + 0.012, z1 - 0.004), (x1, back, z1 - 0.004), (x0, back, z1 - 0.004)], m, 0.3, want=Z)
    for x, s in ((x0, -1), (x1, 1)):
        G.poly("Stone", [(x, y + nose, z0), (x, back, z0), (x, back, z1), (x, y + nose, z1)], dirty(M.TRAVERTINE, 0.12), 0.2, want=(s, 0, 0))
        G.poly("Stone", [(x, y, z1 - lip), (x, y + nose, z1 - lip), (x, y + nose, z1), (x, y, z1 - 0.012)], dirty(M.TRAVERTINE, 0.12), 0.2, want=(s, 0, 0))


# --- The tower --------------------------------------------------------------------------------------------------
def wings():
    """The four outer faces of the lower mass, with their windows and raised bands."""
    outer = [MID - M.A_X, MID + M.A_X]
    inner = [MID - M.B_X, MID + M.B_X]
    z_roof = M.TW
    # front: outer bays on PW, inner bays in their channels on a plane 56 mm in
    cz = (6.80, 29.30)
    pin = plane(E2)
    flat = plane(0.0)
    for x0, x1, xa, xb in ((0.0, CX0, outer[0], inner[0]), (CX1, W, outer[1], inner[1])):
        ha = [hole(PW.S(0, xa), z) for z in ROWS]
        hb = [hole(xb, z) for z in ROWS]
        ch = channel(flat, xb, *cz, hb)
        extra = ground_holes(x0 < 1)
        xc = MID + (-1 if x0 < 1 else 1) * M.CAP_WIN[3]
        wall(PW, PW.S(0, x0) if x0 > 0 else 0.0, PW.S(0, x1) if x1 < W else PW.S(0, W - 0.02), 0.0, z_roof,
             ha + [(PW.S(0, xc - M.CAP_WIN[2]), PW.S(0, xc + M.CAP_WIN[2]), M.CAP_WIN[0], z_roof)] + [(PW.S(0, ch[0]), PW.S(0, ch[1]), ch[2], ch[3])] + [(PW.S(0, a), PW.S(0, b), c, d) for a, b, c, d in extra])
        for h in ha:
            win(PW, h)
        for h in hb:
            win(pin, h)
    # the sides and the back
    north, south, back = PW.S(1, 0), PW.S(3, 0), PW.S(2, 0)
    corner = [(0.35, 2.21), (14.70, 16.50)]
    sides = {"n": [], "s": []}
    for z in ROWS:
        for a, b in corner:
            sides["n"].append((north + a, north + b, z - M.WIN_H, z))
            sides["s"].append((south + DT - b, south + DT - a, z - M.WIN_H, z))
    big = {k: list(v) for k, v in sides.items()}
    ns = [(5.65 + 0.46, 0.0, ROWS[:-1]), (10.40 + 0.46, 0.0, ROWS)]
    ss = [(5.78 + 0.46, 0.0, ROWS), (8.41, 0.5, [r - 1.47 for r in ROWS]), (10.14 + 0.46, 0.0, ROWS)]
    tiny = [(north + y, z) for y, _, zs in ns for z in zs] + [(south + DT - y, z) for y, q, zs in ss if not q for z in zs]
    th = [(s - 0.46, s + 0.46, z - 1.06, z) for s, z in tiny]
    # the shallow recess that runs up the south wall with the stair's windows, and the north's twin
    rec = [(south + DT - 9.02, south + DT - 7.95, 0.0, 30.72), (north + 7.29, north + 9.02, 0.0, 30.72)]
    stair = [(south + DT - 8.485 - 0.44, south + DT - 8.485 + 0.44, z - 1.06, z) for z in ss[1][2]]
    low = [(north + y - 0.6, north + y + 0.6, 2.2, 3.7) for y in (3.4, 13.0)] + [(south + DT - y - 0.6, south + DT - y + 0.6, 2.2, 3.7) for y in (3.6, 6.2, 12.6)]
    wall(PW, PW.S(1, 0.0), PW.S(2, 0.0), 0, z_roof, big["n"] + th + rec + low, step=(0.6, 0.8))
    wall(PW, PW.S(3, 0.0), PW.length, 0, z_roof, big["s"] + th + rec + low, step=(0.6, 0.8))
    wall(PW, PW.S(0, W - 0.02), PW.S(1, 0.0), 0, z_roof)
    for h in big["n"] + big["s"]:
        win(PW, h)
    for h in th:
        window(PW, h, casement, depth=0.10, with_sill=False, cols=((1.0, 3),), rows=3)
    for h in low:
        window(PW, h, hung, depth=0.10, grid=(2, 2))
    pr = Path.plan(rect(0.05, 0.05, W - 0.05, DT - 0.05))
    for r in rec:
        wall(PW, r[0], r[1], 0, r[3], stair if r is rec[0] else (), d=-0.05, step=(0.6, 0.9))
        end_s(PW, r[0], 0, r[3], -0.05, 0, "Stucco", dirty(M.WALL, 0.2), 0.12, False)
        end_s(PW, r[1], 0, r[3], -0.05, 0, "Stucco", dirty(M.WALL, 0.2), 0.12, True)
        flat_s(PW, r[0], r[1], -0.05, 0, r[3], "Stucco", M.WALL, down=True)
    for h in stair:
        k = pr.S(3, 0) - PW.S(3, 0) - 0.05
        window(pr, (h[0] + k, h[1] + k, h[2], h[3]), casement, depth=0.08, with_sill=False, cols=((1.0, 3),), rows=3)
    # the back of the wings
    rear = [(1.24, 5.41), (W - 5.41, W - 1.24)]
    hs = [(back + W - x - M.WIN_W / 2, back + W - x + M.WIN_W / 2, z - M.WIN_H, z) for pair in rear for x in pair for z in ROWS]
    for x0, x1 in ((CX1, W), (0.0, CX0)):
        wall(PW, back + W - x1, back + W - x0, 0, z_roof, hs, step=(0.6, 0.8))
    for h in hs:
        win(PW, h)
    # raised bands between the rows, round the four corners
    for z in ROWS:
        a, b = z, z + SPAN - 0.02 if z < ROWS[-1] else z + 1.40
        raised(PW, PW.S(0, W - M.BAND_IN), PW.S(1, M.BAND_SIDE), a, b)
        raised(PW, PW.S(1, 12.75), back + 6.95, a, b)
        raised(PW, back + W - 6.95, PW.S(3, DT - 12.75), a, b)
        raised(PW, PW.S(3, DT - M.BAND_SIDE), PW.length - 0.032, a, b, ends=(True, False))      # (the path starts at the south-east corner)
        raised(PW, PW.length - 0.032, PW.length, a, b, ends=(False, False))
        raised(PW, 0.0, PW.S(0, M.BAND_IN), a, b, ends=(False, True))


def centre_columns(back=False):
    """The middle's three columns of windows between plain pilasters, front or back."""
    y = DT + M.CP_BACK if back else -CP
    f = plane(y, back)
    pin = plane(y - E2 if back else y + E2, back)
    c = [W - x for x in reversed(COLS)] if back else COLS
    lo, hi = (W - CX1, W - CX0) if back else (CX0, CX1)
    z0 = M.LEDGE[1] if not back else 6.0
    top = M.CROWN[0]
    zt = 33.18
    chans = []
    for s in c:
        hs = [hole(s, z) for z in (ROWS[2:] if not back else ROWS)] + [(s - M.WIN_W / 2, s + M.WIN_W / 2, M.TALL[0], M.TALL[2])]
        chans.append(channel(f, s, z0, zt, hs))
        for h in hs[:-1]:
            win(pin, h)
        a, b, sill_, head = hs[-1]
        reveal(pin, hs[-1], 0.105)                           # the tall row: a strip of low lights under the common window
        g = pin.facet(a, b, -0.105)
        r = Look((sill_, head))
        casement(g, 0, M.WIN_W, M.TALL[1] + 0.05, head, cols=((1.0, 1), (1.72, 2), (1.0, 1)), rows=5, alpha=r)
        casement(g, 0, M.WIN_W, sill_, M.TALL[1] - 0.05, cols=((1.0, 1), (1.72, 1), (1.0, 1)), rows=1, alpha=r)
        g.box("Enamel", 0, M.WIN_W, M.TALL[1] - 0.055, M.TALL[1] + 0.055, 0, 0.075, M.FRAME, 0.42, "oTB")
        sill(pin, a, b, sill_, out=0.025, h=0.035, over=0.0, back=0.085)
        if not back:
            fins(pin, s, M.LEDGE[1], ROWS[2] - M.WIN_H - 0.035, 4 if ROWS[2] - M.WIN_H - M.LEDGE[1] > 1.2 else 3)
            for z in ROWS[2:-1]:
                fins(pin, s, z, z + SPAN - 0.035)
            fins(pin, s, ROWS[-1], M.TALL[0] - 0.035)
    ends = [PC.S(0, lo - CX0), PC.S(0, hi - CX0)] if not back else [PC.S(2, 0.0), PC.S(2, 2 * CX)]
    k = ends[0] - lo
    wall(PC, ends[0] + (0.02 if not back else 0.0), ends[1] - (0.02 if not back else 0.0), z0 if back else 0.0, top, [(h[0] + k, h[1] + k, h[2], h[3]) for h in chans] +
         ([] if back else front_low_holes(k)), step=(0.4, 0.62))
    if not back:
        wall(PC, ends[1] - 0.02, PC.S(1, 0.0), 0.0, top)
    # the short returns where it stands out from the wings, and its sides over their roofs
    for s0, s1 in (((PC.S(1, 0.0), PC.S(1, CP)), (PC.S(3, DT + M.CP_BACK), PC.length)) if not back else ((PC.S(1, DT + CP), PC.S(2, 0.0)), (PC.S(3, 0.0), PC.S(3, M.CP_BACK)))):
        wall(PC, s0, s1, 0.0, top, step=(0.4, 0.8))


def front_low_holes(k):
    """The row between the portal's top and the ledge, and the portal's three bays."""
    hs = [(x - M.WIN_W / 2 + k, x + M.WIN_W / 2 + k, M.PORTAL_TOP - 0.1, ROWS[1]) for x in COLS]
    return hs + [(MID - M.PORTAL + 0.5 + k, MID + M.PORTAL - 0.5 + k, TERR, M.LINTEL)]


def over_portal():
    f = plane(-CP)
    for x in COLS:
        h = (x - M.WIN_W / 2, x + M.WIN_W / 2, M.PORTAL_TOP - 0.1, ROWS[1])
        reveal(f, h, 0.105)
        casement(f.facet(h[0], h[1], -0.105), 0, M.WIN_W, ROWS[1] - M.WIN_H, ROWS[1], cols=((1.0, 1), (1.72, 2), (1.0, 1)), rows=5)
    # the wall between them stands a little prouder above a line at 11.80
    cuts = [CX0] + [v for x in COLS for v in (x - M.WIN_W / 2 - 0.02, x + M.WIN_W / 2 + 0.02)] + [CX1]
    for a, b in zip(cuts[0::2], cuts[1::2]):
        sa, sb = PC.S(0, a - CX0), PC.S(0, b - CX0)
        end = b == CX1
        if end:
            sb = PC.S(1, CP)
        raised(PC, sa, sb, 11.80, M.LEDGE[0], 0.03, ends=(a != CX0, not end))
        if a == CX0:
            raised(PC, PC.S(3, DT + M.CP_BACK), PC.length, 11.80, M.LEDGE[0], 0.03, ends=(False, False))
    # the ledge that carries the floods
    z0, z1, y, half = M.LEDGE
    x0, x1 = MID - half, MID + half
    P = Path.plan([(x0, 0.02), (x0, -y), (x1, -y), (x1, 0.02)], closed=False, arris=0.012)
    band(P, 0, P.length, [(-0.012, z0), (0, z0 + 0.012), (0, z1 - 0.012), (-0.012, z1)], M.WALL, wear=0.25)
    flat_poly("Stucco", [(x0 + 0.01, -y + 0.01, z0), (x1 - 0.01, -y + 0.01, z0), (x1 - 0.01, 0, z0), (x0 + 0.01, 0, z0)], dirty(M.WALL, 0.10), -Z)
    flat_poly("Stucco", [(x0 + 0.012, -y + 0.012, z1), (x1 - 0.012, -y + 0.012, z1), (x1 - 0.012, 0, z1), (x0 + 0.012, 0, z1)], dirty(M.WALL, 0.4), Z, 0.2)
    for k in (-1.445, -0.5, 0.5, 1.445):
        flood(MID + M.COL * k, -0.60, z1)
    for s in (-1, 1):
        flood(MID + s * 6.75, -0.72, M.LEDGE1[1])


def flood(x, y, z):
    """A floodlight as they stand on the ledge: a gear box with a drum-shaped head on it, pale blue-grey."""
    c = (142, 156, 164)
    rbox("Enamel", (x - 0.085, y - 0.075, z + 0.012), (x + 0.085, y + 0.075, z + 0.20), dirty(c, 0.12), 0.5, 0.012)
    for u in (-0.07, 0.07):
        box("Enamel", (x + u - 0.018, y - 0.06, z), (x + u + 0.018, y + 0.06, z + 0.014), c, 0.5, "xXyYZ")
    lathe("Enamel", (x, y), [(0.05, z + 0.20), (0.05, z + 0.225), (0.095, z + 0.235), (0.115, z + 0.27), (0.115, z + 0.37), (0.122, z + 0.375), (0.122, z + 0.405), (0.108, z + 0.41), (0.102, z + 0.385), (0.0, z + 0.385)], c, 0.42, 20)
    for k in range(3):                                                     # cooling ribs
        lathe("Enamel", (x, y), [(0.115, z + 0.285 + 0.028 * k), (0.121, z + 0.288 + 0.028 * k), (0.121, z + 0.296 + 0.028 * k), (0.115, z + 0.299 + 0.028 * k)], c, 0.42, 20)
    G.poly("Neon", [(x + 0.10 * math.cos(t), y + 0.10 * math.sin(t), z + 0.388) for t in np.linspace(0, 2 * PI, 17)[:-1]], (255, 214, 150), 0.5, want=Z)


def crown():
    """The plain top: a foot line, small windows in splayed recesses, a high fascia; the same behind."""
    z0, zs, zh = M.CROWN
    P4, P8 = grow(0.035), grow(0.075)
    D4 = DT + M.CP_BACK
    half = 1.52
    side_win = []
    for k, off in ((1, 0.0), (3, None)):
        for y0, y1 in ((0.10, 1.96), (D4 - 2.10, D4 - 0.24)):
            s = P4.S(1, y0 + CP + 0.035) if k == 1 else P4.S(3, D4 + 0.035 - y1)
            side_win.append((s, s + y1 - y0, zs, zh))
    recs = [(P4.S(0, x - CX0 + 0.035), 0) for x in COLS] + [(P4.S(2, CX1 + 0.035 - x), 2) for x in COLS]
    holes = side_win + [(s - half, s + half, zs, zh) for s, _ in recs]
    wall(P4, 0, P4.length, z0, zh, holes, foot=False, step=(0.5, 0.6))
    flat_s(PC, 0, PC.length, 0, 0.035, z0, "Stucco", dirty(M.WALL, 0.4), down=True)
    wall(P8, 0, P8.length, zh, M.TC, foot=False, drips=(M.TC,), step=(0.5, 0.5))
    flat_s(P4, 0, P4.length, 0, 0.04, zh, "Stucco", dirty(M.WALL, 0.4), down=True)
    for h in side_win:
        window(P4, h, casement, depth=0.13, with_sill=False, cols=((1.0, 1), (1.72, 2), (1.0, 1)), rows=5)
    for s, _ in recs:
        f = Facet(P4.P(s - half, 0), P4.P(s + half, 0))
        d, a, b = -M.CROWN_IN, half - M.WIN_W / 2 - 0.02, half + M.WIN_W / 2 + 0.02
        f.poly("Stucco", [(0, zs, 0), (a, zs, d), (a, zh, d), (0, zh, 0)], dirty(M.WALL, 0.10), want=(1, 0, 0.6))
        f.poly("Stucco", [(2 * half, zs, 0), (b, zs, d), (b, zh, d), (2 * half, zh, 0)], dirty(M.WALL, 0.10), want=(-1, 0, 0.6))
        f.poly("Stucco", [(0, zs, 0), (2 * half, zs, 0), (b, zs, d), (a, zs, d)], dirty(M.WALL, 0.38), want=(0, 1, 0))
        f.poly("Stucco", [(0, zh, 0.04), (2 * half, zh, 0.04), (2 * half, zh, 0), (b, zh, d), (a, zh, d), (0, zh, 0)], dirty(M.WALL, 0.16), want=(0, -1, 0))
        r = Look((zs, zh), u=(a, b))
        for u0, u1 in ((a, half - 0.035), (half + 0.035, b)):
            casement(f, u0, u1, zs, zh, cols=((1.0, 1), (1.0, 1)), rows=5, d=d, alpha=r)
        f.box("Enamel", half - 0.04, half + 0.04, zs, zh, d, d + 0.07, M.FRAME, 0.42, "olr")
    parapet(P8, 0, P8.length, 36.70, M.TC, 0.24, capped=False)
    roof(P8, 36.70, 0.22)
    for x, y, w, d, h in ((9.0, 9.4, 2.3, 1.2, 1.25), (12.2, 9.4, 2.3, 1.2, 1.25), (15.4, 9.4, 2.3, 1.2, 1.25), (10.0, 12.6, 1.4, 1.0, 1.0), (14.6, 12.6, 1.4, 1.0, 1.0)):
        rooftop(x, y, 36.70, w, d, h)
    tiles(CX0 + 0.3, 0.1, CX1 - 0.3, 7.6, 36.735, 0.61, ((206, 186, 156), (198, 178, 148), (212, 194, 166)), bond=0.0, spread=0.04)
    railing([(CX0 + 0.3, 7.75), (CX1 - 0.3, 7.75)], 36.7, 1.05, (196, 196, 190))
    for x in (10.6, 13.6):
        pot(x, 0.75, 36.74, 0.3, 0.55, M.POT, "grass")


def small_things():
    f = plane(-0.04).facet(0.0, W)
    f.box("Enamel", 25.02, 25.38, 29.64, 29.74, 0, 0.012, (70, 66, 60), 0.6, "olrTB")


def roofs():
    """The wings' roofs, the blocks over B and F, the raised north wall, the tower with its tiled hat."""
    zr = 30.0
    parapet(PW, 0, PW.S(0, MID - M.CAP_X), zr, M.TW, 0.20, capped=False)
    parapet(PW, PW.S(0, MID + M.CAP_X), PW.S(2, W - CX1), zr, M.TW, 0.20, capped=False)
    parapet(PW, PW.S(2, W - CX0), PW.length, zr, M.TW, 0.20, capped=False)
    for x0, x1 in ((0.15, CX0), (CX1, W - 0.15)):
        G.poly("Stucco", [(x0, 0.15, zr), (x1, 0.15, zr), (x1, DT - 0.15, zr), (x0, DT - 0.15, zr)], (176, 168, 152), 0.25, want=Z)
    # the centre's sides over the wings' roofs
    wall(PC, PC.S(1, CP), PC.S(1, DT + CP), zr - 0.05, M.CROWN[0], foot=False, step=(0.8, 0.8))
    wall(PC, PC.S(3, M.CP_BACK), PC.S(3, DT + M.CP_BACK), zr - 0.05, M.CROWN[0], foot=False, step=(0.8, 0.8))
    tiles(0.35, 0.35, CX0 - 0.1, 6.2, zr + 0.03, 0.61, ((206, 186, 156), (198, 178, 148), (212, 194, 166)), spread=0.04, keep=lambda x, y: not (x > 4.0 and y < 2.8))
    tiles(CX1 + 0.1, 0.35, W - 0.35, 4.2, zr + 0.03, 0.61, ((206, 186, 156), (198, 178, 148), (212, 194, 166)), spread=0.04)
    s0, s1, hw, _ = M.CAP_WIN
    for side, top, deep in ((-1, M.CAP_B, 2.6), (1, M.CAP_F, M.TOWER[2])):
        x0, x1 = (MID - M.CAP_X, CX0) if side < 0 else (CX1, MID + M.CAP_X)
        c = MID + side * M.CAP_WIN[3]
        P = Path.plan([(x0, 0), (x1, 0), (x1, deep), (x0, deep)])
        h = (P.S(0, c - x0 - hw), P.S(0, c - x0 + hw), s0, s1)
        # (its front below the wings' parapet is the wing's own wall; the window cuts both)
        wall(P, 0, P.S(1, 0), M.TW, top, [(h[0], h[1], M.TW, h[3])], foot=False, drips=(top, 31.83), step=(0.5, 0.5))
        wall(P, P.S(1, 0), P.length, zr, top, foot=False, drips=(top, 31.83), step=(0.5, 0.5))
        reveal(P, h, 0.11)
        f = P.facet(h[0], h[1], -0.11)
        r = Look((s0, s1))
        for a, b in ((0.0, hw - 0.05), (hw + 0.05, 2 * hw)):
            casement(f, a, b, s0 + 0.36, s1, cols=((1.0, 1),) * 3, rows=3, alpha=r)
            casement(f, a, b, s0, s0 + 0.36, cols=1, rows=1, alpha=r)
        f.box("Enamel", hw - 0.06, hw + 0.06, s0, s1, 0, 0.08, M.FRAME, 0.42, "olr")
        # two flat mouldings over it, and the cap
        for z in (31.83, 32.28 if side > 0 else 32.16):
            band(P, 0, P.length, [(0, z - 0.40), (0.05, z - 0.40), (0.06, z - 0.02), (0.10, z - 0.015), (0.10, z + 0.03), (0, z + 0.045)] if z < 32 else
                 [(0, z - 0.38), (0.03, z - 0.38), (0.035, z - 0.02), (0.075, z - 0.015), (0.075, z + 0.03), (0, z + 0.045)], M.WALL, wear=0.2)
        band(P, 0, P.length, [(0, top - 0.10), (0.05, top - 0.09), (0.05, top - 0.01), (0.04, top), (-0.3, top - 0.002)], M.WALL, wear=0.25)
        deck(P.outline(-0.295), top - 0.0021)
        if side > 0:
            railing([(x0 + 0.1, 0.12), (x1 - 0.12, 0.12), (x1 - 0.12, deep - 0.1)], top, 0.93, (206, 208, 204), "pipes", post=1.0, r=0.016)
            g = P.facet(P.S(0, 1.02), P.S(0, 1.86), 0)
            g.box("Enamel", 0, 0.84, 32.95, 33.47, 0, 0.02, (150, 150, 146), 0.6, "olrTB")
            for k in range(9):
                g.box("Enamel", 0.03, 0.81, 32.98 + 0.053 * k, 33.0 + 0.053 * k, 0.02, 0.035, (168, 168, 162), 0.6, "olrTB")
    # the raised north wall
    x0, x1, y0, y1, z = M.NORTH_BLOCK
    P = Path.plan(rect(x0, y0, x1, y1))
    for k in range(4):
        wall(P, P.S(k, 0) if k else 0.0, P.S(k + 1, 0) if k < 3 else P.length, M.TW if k == 1 else zr, z, foot=False, step=(0.6, 0.8))
    deck(P.outline(), z, (182, 172, 152))
    x0, x1, y0, y1, z = M.TOWER
    P = Path.plan(rect(x0, y0, x1, y1), arris=0.015)
    wall(P, 0, P.length, zr, z - 0.32, foot=False, drips=(z - 0.3,), step=(0.5, 0.7))
    band(P, 0, P.length, [(0, z - 0.32), (0.05, z - 0.30), (0.05, z - 0.20), (0.14, z - 0.16), (0.16, z - 0.13), (0.16, z - 0.01), (0.14, z), (-0.2, z - 0.002)], M.WALL, wear=0.35)
    deck(P.outline(-0.195), z - 0.0021)
    for k in range(1, 6):                                                    # shallow upright lines on its north face
        s = P.S(1, 0.9 + 0.62 * k)
        box_s(P, s - 0.035, s + 0.035, zr + 2.4, z - 0.34, 0, 0.015, "Stucco", dirty(M.WALL, 0.05), 0.12, "olr")
    for f, u, w, h in ((P.facet(P.S(0, 0), P.S(0, x1 - x0)), 1.6, 1.05, 0.72), (P.facet(P.S(1, 0), P.S(1, y1 - y0)), 3.4, 1.12, 0.78)):
        f.box("Enamel", u, u + w, z - 1.5, z - 1.5 + h, 0, 0.02, (128, 124, 116), 0.6, "olrTB")
        for k in range(10):
            f.box("Enamel", u + 0.03, u + w - 0.03, z - 1.47 + (h - 0.06) * k / 10, z - 1.45 + (h - 0.06) * k / 10, 0.02, 0.04, (150, 146, 136), 0.6, "olrTB")
    railing([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], z, 1.15, (190, 190, 184), "bars", post=1.8, r=0.018)
    # the pavilion: plain walls, a hipped roof of grey-green tile with a ball
    a0, a1, b0, b1, ze, za = M.PAVILION
    Q = Path.plan(rect(a0, b0, a1, b1))
    wall(Q, 0, Q.length, z, ze, foot=False, step=(0.8, 0.8))
    f = Q.facet(Q.S(1, 0), Q.S(1, b1 - b0))
    f.box("Enamel", 0.76, 1.24, z + 1.55, z + 2.0, 0, 0.03, (96, 98, 96), 0.6, "olrTB")
    o, cx, cy, tile = 0.16, (a0 + a1) / 2, (b0 + b1) / 2, (142, 150, 138)
    e = [(a0 - o, b0 - o, ze - 0.1), (a1 + o, b0 - o, ze - 0.1), (a1 + o, b1 + o, ze - 0.1), (a0 - o, b1 + o, ze - 0.1)]
    for i in range(4):
        p, q = np.array(e[i], float), np.array(e[(i + 1) % 4], float)
        c = np.array([cx, cy, za - 0.05])
        t = 0.985
        tiled_slope(p, q, q + (c - q) * t, p + (c - p) * t, tile)
        tube("Stucco", [p + Z * 0.03, c + Z * 0.03], 0.085, dirty(tile, 0.1), 0.4, 8)
    flat_poly("Stucco", [(q[0], q[1], ze - 0.1) for q in e], dirty(M.WALL, 0.2), -Z)
    lathe("Enamel", (cx, cy), [(0.30, za - 0.32), (0.26, za + 0.02), (0.10, za + 0.12), (0.08, za + 0.22), (0.21, za + 0.36), (0.23, za + 0.48), (0.18, za + 0.60), (0.05, za + 0.68), (0.04, za + 0.80), (0.0, za + 1.0)], (72, 78, 72), 0.5, 14)
    # the tall square flue on its north side
    x0, x1, y0, y1, top = M.CHIMNEY
    P = Path.plan(rect(x0, y0, x1, y1))
    wall(P, 0, P.length, M.NORTH_BLOCK[4] - 0.1, top, foot=False, drips=(top,), step=(0.6, 0.8))
    box("Stucco", (x0 + 0.02, y0 + 0.02, top - 0.01), (x1 - 0.02, y1 - 0.02, top), (60, 56, 50), 0.4, "Z")
    band(P, 0, P.length, [(0, top - 0.14), (0.03, top - 0.12), (0.03, top - 0.01), (0, top), (-0.10, top)], M.WALL)
    tube("Enamel", [(x0 + 0.2, y0 + 0.2, top), (x0 + 0.2, y0 + 0.2, top + 2.2)], 0.012, (170, 170, 168), 0.4, 6)
    # the pipe frame over the north-west corner, and the south wing's steel stair up to the crown
    c = (192, 192, 186)
    for y in (12.2, 14.4, 16.7):
        tube("Enamel", [(27.25, y, M.TW), (27.25, y, 32.4), (23.4, y, 32.4), (23.4, y, zr)], 0.03, c, 0.4, 6)
    for x, z in ((27.25, 32.4), (23.4, 32.4), (25.3, 32.4), (27.25, 31.6)):
        tube("Enamel", [(x, 12.2, z), (x, 16.7, z)], 0.026, c, 0.4, 6)
    roof_stair(zr)
    for x, y in ((21.2, 13.4), (4.4, 13.2)):
        rooftop(x, y, zr, 1.5, 1.0, 1.0)


def roof_stair(zr):
    """The steel stair from the south wing's roof up to the crown's."""
    c = (188, 188, 182)
    x0, x1 = 6.2, 7.3
    z2 = 35.0
    n = 22
    y0, y1 = 14.6, 9.6
    for x in (x0, x1):
        tube("Enamel", [(x, y0, zr), (x, y1, z2), (x, 6.6, z2)], 0.05, c, 0.45, 6)
        tube("Enamel", [(x, y0, zr + 0.95), (x, y1, z2 + 0.95), (x, 6.6, z2 + 0.95)], 0.024, c, 0.45, 6)
        for k in range(0, 6):
            y, z = y0 + (y1 - y0) * k / 5, zr + (z2 - zr) * k / 5
            tube("Enamel", [(x, y, z), (x, y, z + 0.95)], 0.02, c, 0.45, 6)
    for k in range(1, n):
        y, z = y0 + (y1 - y0) * k / n, zr + (z2 - zr) * k / n
        box("Enamel", (x0, y - 0.13, z - 0.02), (x1, y + 0.13, z + 0.02), (150, 130, 104), 0.7)
    box("Enamel", (x0 - 0.05, 6.6, z2 - 0.06), (x1 + 0.4, y1, z2), (150, 130, 104), 0.7)
    for y in (6.6, 9.6):
        tube("Enamel", [(x0, y, zr), (x0, y, z2 + 0.95)], 0.04, c, 0.45, 6)
    tube("Enamel", [(x0, 6.6, z2 + 0.95), (x1, 6.6, z2 + 0.95)], 0.024, c, 0.45, 6)


# --- The portal -----------------------------------------------------------------------------------------------------
JAMB = [(1.50, -1.13), (1.135, -0.44), (1.135, -0.385), (1.02, -0.385), (1.02, -0.30)]     # one side of a bay in plan, from its middle


def _letters(ch, sw, wide, old=deco_kit._more_letters):
    """The hotel's D has a straight back with round corners, not a bow; the arms of T and E run their full width."""
    h, w = sw / 2, wide
    if ch == "T":
        return w, [([(0.0, 1 - h), (w, 1 - h)], False), ([(w / 2, 1 - sw), (w / 2, h)], False)]             # (strokes meet edge to edge: no two faces in one place)
    if ch == "H":
        return w, [([(h, h), (h, 1 - h)], False), ([(w - h, h), (w - h, 1 - h)], False), ([(sw, 0.51), (w - sw, 0.51)], False)]
    if ch == "S":
        a, b = w / 2 - h, (0.5 - h) / 2
        return w, [(letters.ellipse(w / 2, 0.5 + b, a, b, 2, 270) + letters.ellipse(w / 2, 0.5 - b, a, b, 90, -178)[1:], False)]
    if ch == "E":
        return w, [([(w, 1 - h), (h, 1 - h), (h, h), (w, h)], False), ([(sw, 0.51), (w - 0.02, 0.51)], False)]
    if ch != "D":
        return old(ch, sw, wide)
    a, b = w * 0.52 - h, 0.20                                            # the corners' half-axes
    x = w - h - a
    q = np.linspace(0, PI / 2, 8)
    return w, [([(h, h), (h, 1 - h), (x, 1 - h)] + [(x + a * math.sin(t), 1 - h - b + b * math.cos(t)) for t in q[1:]] + [(x + a * math.cos(t), h + b - b * math.sin(t)) for t in q[:-1]] + [(x, h)], True)]


deco_kit._more_letters = _letters


def letter(f, ch, x, z, w, h):
    """One letter at its own measured place and width, its strokes never stretched."""
    sw = M.LETTER_SW
    if ch == "I":
        x, wide = x - 0.25 * sw * h, 0.5
    else:
        wide = w / h
    sign(ch, f.place(x, z, 0.035), h, face=M.LETTER, side=(214, 212, 204), depth=0.085, sw=sw, wide=wide, alpha=0.5)


def portal():
    y, top, lin = M.PORTAL_Y, M.PORTAL_TOP, M.LINTEL
    half = M.PORTAL
    x0, x1 = MID - half, MID + half
    P = Path.plan([(x0, 0.0), (x0, -y), (x1, -y), (x1, 0.0)], closed=False, arris=0.012)
    at = lambda x: P.S(1, x - x0)                                                       # noqa: E731
    # the lintel, three courses of long slabs, running round to the wall
    stone(P, 0, P.length, lin, top, 3, length=2.05)
    G.poly("Stone", [(x0, -y, top), (x1, -y, top), (x1, 0, top), (x0, 0, top)], dirty(M.KEYSTONE, 0.45), 0.2, want=Z)
    inner = [MID - M.BAY, MID, MID + M.BAY]
    # piers: from the terrace up; the outer ones half smooth, half staggered quoins
    for x in (MID - M.BAY / 2, MID + M.BAY / 2):
        stone(P, at(x - M.PIER), at(x + M.PIER), TERR + STEP, lin, [TERR + STEP] + [lin - 1.17 * k for k in range(6, 0, -1)] + [lin], length=5, off=5)
    blocks = [TERR, 2.02, 2.80, 3.60, 4.50, 5.35, 6.20, 7.13, 8.10, 8.94, lin]
    for s in (-1, 1):
        a, b = sorted((MID + s * (M.BAY + M.BAY_W), MID + s * half))
        stone(P, 0 if s < 0 else at(a), at(b) if s < 0 else P.length, TERR, lin, 7, length=9, off=9)
        for k, (z0, z1) in enumerate(zip(blocks[:-1], blocks[1:])):
            w = (0.70, 0.56, 0.66, 0.60)[k % 4]
            if s < 0:
                box_p(P, at(x0) - 0.30, at(x0 + w), z0, z1)
            else:
                box_p(P, at(x1 - w), at(x1) + 0.30, z0, z1)
    # the bays
    for x in inner:
        bay(x, y, lin)
    # the letters
    z0, h, ln = M.LETTERS
    f = Facet((0.0, -y), (W, -y))
    for ch, x, w in M.LETTER_X:
        letter(f, ch, x, z0, w, h)



STEP = M.STEP_H


def box_p(P, s0, s1, z0, z1, d=0.018):
    """A quoin: a rougher block just proud of the pier."""
    j = 0.006
    stone(P, s0, s1, z0 + j, z1 - j, 1, d=d, length=9, off=9, lichen=1.35, joint=0.0)
    box_s(P, s0, s1, z0 + j, z1 - j, 0, d, "Stone", dirty(M.KEYSTONE, 0.45), 0.2, "TBlr")


def bay(xm, y, lin):
    """One recess: splayed tan sides, door, lower shelf, pink panel with a round window, upper shelf, window."""
    f = plane(-CP)
    z0 = TERR + STEP
    pts = {s: [(xm + s * a, b) for a, b in JAMB] for s in (-1, 1)}
    for s in (-1, 1):
        q = pts[s]
        for a, b in zip(q[:-1], q[1:]):
            p = line(a, b) if s < 0 else line(b, a)
            wall(p, 0, p.length, z0, lin, foot=True, drips=(lin, M.SHELF[0], M.SHELF2[0]), step=(0.3, 0.45))
    plan = pts[-1] + pts[1][::-1]
    flat_poly("Stucco", [(*p, lin) for p in plan], dirty(M.WALL, 0.10), -Z)
    # the back wall
    w, hw = 1.02, M.WIN_W / 2
    win_ = (xm - hw, xm + hw, *M.P_WIN)
    door = (xm - M.DOOR[2] / 2, xm + M.DOOR[2] / 2, z0, M.DOOR[1])
    port = (xm - 0.62, xm + 0.62, M.HOLE_Z - 0.62, M.HOLE_Z + 0.62)
    wall(f, xm - w, xm + w, z0, lin, [win_, door, (xm - w, xm + w, M.SHELF2[1] - 0.05, M.SHELF[0] + 0.05)], step=(0.4, 0.5))
    win(f, win_)
    stone_panel(f, xm, w, port)
    round_window(f, xm)
    doors(f, door)
    for (zb, zt, bow), lipped in ((M.SHELF, True), (M.SHELF2, True)):
        shelf(xm, y, zb, zt, bow, pts)
    # the small round downlight
    p = (xm, -0.86)
    G.poly("Neon", [(p[0] + 0.05 * math.cos(t), p[1] + 0.05 * math.sin(t), M.SHELF2[0] - 0.006) for t in np.linspace(0, 2 * PI, 17)[:-1]], (255, 226, 178), 0.5, want=-Z)
    lathe("Enamel", p, [(0.05, M.SHELF2[0] - 0.007), (0.068, M.SHELF2[0] - 0.010), (0.072, M.SHELF2[0])], (232, 230, 224), 0.4, 18)


def stone_panel(f, xm, w, port):
    z0, z1 = M.SHELF2[1] - 0.05, M.SHELF[0] + 0.05
    a, b = xm - w, xm + w
    kw = dict(colour=M.PINK, length=9, off=9, grid=0.095, lichen=1.3)
    stone(f, a, port[0], z0, z1, 1, **kw)
    stone(f, port[1], b, z0, z1, 1, **kw)
    stone(f, port[0], port[1], z0, port[2], 1, **kw)
    stone(f, port[0], port[1], port[3], z1, 1, **kw)
    m = 0.62
    disc = circle(m, M.HOLE_Z, M.HOLE_R, 40)
    g = f.facet(port[0], port[1])
    grain, STYLE.grain = STYLE.grain, FINE
    g.shape("Stone", [[(0, port[2]), (2 * m, port[2]), (2 * m, port[3]), (0, port[3])], disc], 0.0, lambda u, v: dirty(M.PINK, 0.05 + 0.10 * vn2(u * 13, v * 13), (158, 142, 116)), 0.2)
    STYLE.grain = grain


def round_window(f, xm):
    """Frosted glass deep in a tan ring."""
    m, z, r = 0.62, M.HOLE_Z, M.HOLE_R
    g = f.facet(xm - m, xm + m)
    o, i, k = circle(m, z, r, 40), circle(m, z, r - 0.055, 40), circle(m, z, r - 0.075, 40)
    c = dirty(M.WALL, 0.08)
    for a in range(40):
        b = (a + 1) % 40
        want = (m - (o[a][0] + o[b][0]) / 2, z - (o[a][1] + o[b][1]) / 2, 0)
        g.poly("Stucco", [(*o[a], 0), (*o[b], 0), (*o[b], -0.10), (*o[a], -0.10)], c, want=want)
        g.poly("Stucco", [(*o[a], -0.10), (*o[b], -0.10), (*i[b], -0.10), (*i[a], -0.10)], c)
        g.poly("Enamel", [(*i[a], -0.10), (*i[b], -0.10), (*i[b], -0.135), (*i[a], -0.135)], M.FRAME, 0.42, want=want)
        g.poly("Enamel", [(*i[a], -0.135), (*i[b], -0.135), (*k[b], -0.135), (*k[a], -0.135)], M.FRAME, 0.42, want=(0, 0, 1))
    g.poly("Block", [(*q, -0.139) for q in i], (186, 202, 202), 0.4)


_doors_done = []


def doors(f, h):
    """Mahogany double doors: each leaf one tall light over three low ones."""
    s0, s1, z0, z1 = h
    reveal(f, h, 0.10)
    g = f.facet(s0, s1, -0.10)
    w = s1 - s0
    c = tone(M.MAHOGANY, 0.05, 0.01)
    frame = 0.075
    g.box("Enamel", 0, frame, z0, z1, 0, 0.09, c, 0.30, "olr")
    g.box("Enamel", w - frame, w, z0, z1, 0, 0.09, c, 0.30, "olr")
    g.box("Enamel", frame, w - frame, z1 - 0.13, z1, 0, 0.09, c, 0.30, "oB")
    g.quad("Enamel", 0, w, z0, z1, 0.0, (20, 15, 13), 0.7)
    a = Look((z0, z1), True, "open", low=0.15, things=WR.choice((4, 5, 6)))
    k = len(_doors_done)
    _doors_done.append(h)
    a.shapes += (((0.10, 0.19, 0.66), (0.62, 0.90, 0.42), (0.955, 1.0, 1.0)), ((0.30, 0.38, 0.62), (0.40, 0.47, 0.57), (0.72, 0.95, 0.36), (0.0, 0.05, 1.0)), ((0.06, 0.34, 0.47), (0.78, 0.86, 0.64), (0.55, 0.60, 1.0)))[k % 3]      # somebody in the lobby, a desk, a palm in a pot, a column
    a.drop = WR.uniform(0.17, 0.24)                                  # (the lobby's ceiling, dimmer than its lamps)
    zt = z1 - 0.13
    leaf = (w - 2 * frame) / 2
    G.poly("Stone", [g.at(0, z0, 0), g.at(w, z0, 0), g.at(w, z0, 0.10), g.at(0, z0, 0.10)], dirty(M.TRAVERTINE, 0.3), 0.2, want=Z)
    rails = [z0 + 0.03, z0 + 0.03 + 0.16, z0 + 0.57, z0 + 0.90, z0 + 1.22, zt - 0.02]           # foot, three bars (read off the picture), head
    for k in (0, 1):
        u0 = frame + leaf * k + 0.004
        u1 = u0 + leaf - 0.008
        st = 0.115
        for p, q in ((u0, u0 + st), (u1 - st, u1)):
            g.box("Enamel", p, q, rails[0], rails[-1], 0, 0.055, c, 0.30, "olr")
            g.box("Enamel", p + 0.03, q - 0.03, rails[1], rails[-1] - 0.12, 0.055, 0.062, c, 0.30, "olrTB")
        g.box("Enamel", u0 + st, u1 - st, rails[0], rails[1], 0, 0.055, c, 0.30, "oTB")
        g.box("Enamel", u0 + st, u1 - st, rails[-1] - 0.11, rails[-1], 0, 0.055, c, 0.30, "oB")
        for z in rails[2:5]:
            g.box("Enamel", u0 + st, u1 - st, z - 0.017, z + 0.017, 0, 0.045, c, 0.30, "oTB")
        for lo, hi in zip([rails[1]] + rails[2:5], rails[2:5] + [rails[-1] - 0.11]):
            pane(g, u0 + st, u1 - st, lo, hi, 0.02, a, (40, 50, 52), 0.006)
        x = u1 - 0.055 if k == 0 else u0 + 0.055
        g.tube("Bronze", [(x, z0 + 1.02, 0.055), (x, z0 + 1.02, 0.115), (x, z0 + 1.36, 0.115), (x, z0 + 1.36, 0.055)], 0.012, (150, 116, 70), 0.3, 8)
        G.poly("Enamel", [g.at(u0, rails[0], 0.02), g.at(u1, rails[0], 0.02), g.at(u1, z0, 0.02), g.at(u0, z0, 0.02)], (24, 18, 16), 0.6, want=(0, -1, 0))
    g.quad("Enamel", w / 2 - 0.006, w / 2 + 0.006, z0, zt, 0.01, (18, 12, 10), 0.6)


def shelf(xm, y, z0, z1, bow, pts):
    """A shelf bowed out between the piers, a thin lip along its top."""
    n = 18
    half = M.BAY_W - 0.004
    r = (half * half + bow * bow) / (2 * bow)
    arc = []
    for k in range(n + 1):
        u = -half + 2 * half * k / n
        arc.append((xm + u, -(y - 0.02) - (math.sqrt(r * r - u * u) - (r - bow))))
    front = Path()
    for a, b in zip(arc[:-1], arc[1:]):
        front.line(a, b)
    front.closed = False
    c = L(M.WALL)
    norm = [np.array([p[0] - xm, p[1] + (y - 0.02) + bow - r, 0.0]) for p in arc]
    norm = [q / np.linalg.norm(q) for q in norm]
    rows = [(z0, 0.0), (z0 + 0.012, 0.012), (z1 - 0.055, 0.012), (z1 - 0.050, 0.030), (z1 - 0.010, 0.030), (z1, 0.020)]
    for i in range(n):
        for (za, da), (zb, db) in zip(rows[:-1], rows[1:]):
            q = [np.array([*arc[j], z]) + norm[j] * d for j, z, d in ((i, za, da), (i + 1, za, da), (i + 1, zb, db), (i, zb, db))]
            s0, s1 = i * 2 * half / n, (i + 1) * 2 * half / n
            cs = [dirty(c, 0.05 + 0.30 * streak(s + xm * 3) * (0.4 + 0.6 * (z - z0) / (z1 - z0))) for s, z in ((s0, za), (s1, za), (s1, zb), (s0, zb))]
            level = abs(zb - za) > 0.02
            G.poly("Stucco", q, cs, 0.12, normals=[norm[i], norm[i + 1], norm[i + 1], norm[i]] if level else None, want=norm[i] + Z * (1.5 if zb == z1 else -1.0 if da < db else 0))
    for i, sx in ((0, -1), (n, 1)):                                       # its two ends, where the lip stands a finger's breadth proud of the piers
        G.poly("Stucco", [np.array([*arc[i], z]) + norm[i] * d for z, d in [(z0, -0.03)] + rows + [(z1, -0.03)]], dirty(c, 0.2), 0.12, want=(sx, 0, 0))
    back = [p for p in pts[1]][:0:-1][::-1] + [p for p in pts[-1]][:0:-1]
    outline, over = [[tuple(np.array(a) + b[:2] * o) for a, b in zip(arc, norm)] + back for o in (0.0, 0.020)]
    flat_poly("Stucco", [(*p, z0) for p in outline], dirty(c, 0.10), -Z)
    flat_poly("Stucco", [(*p, z1) for p in over], dirty(c, 0.35), Z, 0.2)


# --- The ground floor beside it ---------------------------------------------------------------------------------------------
def ground_holes(left):
    if left:
        return [(c - a, c + a, M.BAY_Z[0], M.BAY_Z[3]) for c, a, _ in M.BAYS]
    out = [(c - w / 2, c + w / 2, *M.SMALL_Z) for c, w in M.SMALL]
    return out + [(c - w / 2, c + w / 2, M.HUNG_Z[0], M.HUNG_Z[2]) for c, w in M.SMALL]


def corner_ledge(left, z0, z1, out, along):
    """A slab over the ground floor from the portal round the corner and a little way back."""
    e = 0.012
    if left:
        P = Path.plan([(0.0, along), (0.0, 0.0), (MID - M.PORTAL, 0.0)], closed=False, arris=0)
        o = out - e
        pts = [(0.0, along), (-o, along), (-o, -o), (MID - M.PORTAL, -o), (MID - M.PORTAL, 0.0), (0.0, 0.0)]
    else:
        P = Path.plan([(MID + M.PORTAL, 0.0), (W, 0.0), (W, along)], closed=False, arris=0)
        o = out - e
        pts = [(MID + M.PORTAL, 0.0), (MID + M.PORTAL, -o), (W + o, -o), (W + o, along), (W, along), (W, 0.0)]
    band(P, 0, P.length, [(out - e, z0), (out, z0 + e), (out, z1 - e), (out - e, z1)], M.WALL, wear=0.28)
    flat_poly("Stucco", [(*p, z0) for p in pts], dirty(M.WALL, 0.14), -Z)
    flat_poly("Stucco", [(*p, z1) for p in pts], dirty(M.WALL, 0.42), Z, 0.2)
    x = -out if left else W
    box("Stucco", (x, along - 0.001, z0), (x + out, along, z1), M.WALL, 0.12, "Y")


def ground_floor():
    corner_ledge(True, *M.LEDGE1[:2], M.LEDGE1[2], 2.6)
    corner_ledge(False, *M.LEDGE1[:2], M.LEDGE1[2], 2.6)
    corner_ledge(False, *M.LEDGE2[:2], M.LEDGE2[2], 2.6)
    f = plane(0.0)
    for h in ground_holes(False):
        if h[2] > 5:
            window(f, h, casement, depth=0.10, with_sill=False, cols=((1.0, 1), (1.0, 1)), rows=4)
        else:
            window(f, h, hung, depth=0.10, grid=(2, 2), lower=(2, 2), meet=(M.HUNG_Z[1] - M.HUNG_Z[0]) / (M.HUNG_Z[2] - M.HUNG_Z[0]))
    c = M.FRAME
    zb, z1, z2, zt = M.BAY_Z
    for xc, a, b in M.BAYS:
        P = Path.plan([(xc - a, 0.0), (xc - b, -M.BAY_Y), (xc + b, -M.BAY_Y), (xc + a, 0.0)], closed=False, arris=0)
        for k in range(3):
            r = Look((zb, zt), True, "open", low=(0.20, 0.17, 0.22)[k], things=(2, 5, 2)[k])       # the restaurant: tables and people in front of its lamps
            r.left, r.right = (((1.0, 0.0), (0.20, 0.13), (0.0, 0.40)) if xc == M.BAYS[0][0] else ((1.0, 0.0), (0.27, 0.25), (0.0, 0.45)))[k]      # sheers at their sides
            g = P.facet(P.S(k, 0), P.S(k + 1, 0) if k < 2 else P.length, -0.06)
            u1 = g.L
            mid = k == 1
            fixed(g, 0.02, u1 - 0.02, z2 + 0.05, zt, cols=2 if mid else 1, rows=1, alpha=_room(True, "blind") if k != (2 if xc == M.BAYS[0][0] else 0) else _room(True, "curtain"), edge=0.06, bar=0.05)
            if mid:
                for q in (0, 1):
                    casement(g, 0.02 + (u1 / 2 - 0.02) * q, u1 / 2 + (u1 / 2 - 0.02) * q, z1 + 0.05, z2 - 0.05, cols=((1.0, 2),), rows=4, alpha=r, bar=0.012)
                casement(g, 0.02, u1 - 0.02, zb + 0.04, z1 - 0.05, cols=((1.0, 1), (1.6, 2), (1.0, 1)), rows=5, alpha=r, bar=0.012)
            else:
                casement(g, 0.02, u1 - 0.02, z1 + 0.05, z2 - 0.05, cols=((1.0, 1),), rows=4, alpha=r, bar=0.012)
                casement(g, 0.02, u1 - 0.02, zb + 0.04, z1 - 0.05, cols=((1.0, 1),), rows=5, alpha=r, bar=0.012)
        for x in (xc - a, xc + a):                                     # posts against the wall
            box("Enamel", (x - 0.05, -0.035, zb), (x + 0.05, 0.10, zt), c, 0.42, "xXy")
        for s in (P.S(1, 0), P.S(2, 0)):                               # corner posts
            p = P.P(s, 0)
            lathe("Enamel", (p[0], p[1] + 0.045), [(0.055, zb), (0.055, zt)], c, 0.42, 8)
        e = 0.09 * (a - b) / M.BAY_Y
        PE = Path.plan([(xc - a - e, 0.09), (xc - b, -M.BAY_Y), (xc + b, -M.BAY_Y), (xc + a + e, 0.09)], closed=False, arris=0)
        for z, h, o in ((z1, 0.055, 0.03), (z2, 0.055, 0.03), (zt - 0.03, 0.04, 0.03), (zb + 0.02, 0.025, 0.045)):
            band(PE, 0.0, PE.length, [(-0.09, z - h), (o, z - h), (o + 0.012, z), (o, z + h), (-0.09, z + h)], c, "Enamel", wear=0.12, alpha=0.42)
        # its base down to the ground and the little roof under the ledge
        B = Path.plan([(xc - a - 0.02 - e, 0.09), (xc - b - 0.01, -M.BAY_Y - 0.03), (xc + b + 0.01, -M.BAY_Y - 0.03), (xc + a + 0.02 + e, 0.09)], closed=False, arris=0)
        wall(B, 0, B.length, 0.0, zb, step=(0.35, 0.4))
        flat_poly("Stucco", [(*p, zb) for p in B.outline()], dirty(M.WALL, 0.25), Z, 0.2)
        flat_poly("Stucco", [(*p, zt) for p in P.outline(0.03)], M.WALL, Z)


# --- The terrace -------------------------------------------------------------------------------------------------------------------
PAVE = ((206, 190, 164), (198, 182, 156), (212, 198, 174), (202, 188, 166))


def terrace():
    F1, F2 = M.FLIGHT1, M.FLIGHT2
    sx = M.STAIR_X
    dl, dr = M.DRUMS
    pl, pr = M.PEDS
    y_bal = M.BALUSTER[0]
    # the lower flight: the first step passes a little in front of the drums
    travertine(dl + 0.72, dr - 0.32, F1[0], 0.0, STEP, F1[1] + 0.03)
    travertine(dl + 0.30, dr - 0.30, F1[1], STEP, 2 * STEP, F1[2] + 0.03)
    box("Stone", (dl + 0.30, F1[1] + 0.024, 0.0), (dl + 0.74, F1[2], STEP + 0.002), dirty(M.TRAVERTINE, 0.2), 0.2, "yx")
    travertine(dl + 0.10, dr - 0.10, F1[2], 2 * STEP, 3 * STEP, F1[2] + 0.36)
    # the landing and the two side yards, level with it
    keep = lambda x, y: not (y < F1[2] + 0.36 and dl - 0.2 < x < dr + 0.2) and not (y > F2[0] and pl - 0.2 < x < pr + 0.2)  # noqa: E731
    tiles(M.BAL_X[0], y_bal + 0.28, W + 0.5, -0.0, LAND, (0.61, 0.61), PAVE, 0.006, lambda x, y: keep(x, y) and not bed(x, y))
    beds()
    for a, b, c, d in ((M.BAL_X[0] + 0.1, y_bal + 0.1, dl, -0.0), (dr, y_bal + 0.1, W + 0.6, -0.0)):
        G.poly("Ground", [(a, b, LAND - 0.034), (c, b, LAND - 0.034), (c, d, LAND - 0.034), (a, d, LAND - 0.034)], (96, 80, 62), 0.95, want=Z)
    # the upper flight and the terrace
    travertine(pl - 0.42, pr + 0.60, F2[0], LAND, LAND + STEP, F2[1] + 0.03)
    travertine(pl + 0.10, pr + 0.36, F2[1], LAND + STEP, LAND + 2 * STEP, F2[2] + 0.03)
    travertine(pl - 0.20, pr + 0.20, F2[2], LAND + 2 * STEP, LAND + 3 * STEP, F2[3] + 0.03)
    travertine(pl - 0.20, pr + 0.20, F2[3], LAND + 3 * STEP, TERR, F2[3] + 0.36)
    tiles(pl - 0.35, F2[3] + 0.36, pr + 0.25, 0.0, TERR, (0.61, 0.61), PAVE, 0.006, lambda x, y: y < M.DOORSTEP + 0.4 or not MID - M.PORTAL < x < MID + M.PORTAL)
    travertine(MID - M.BAY - M.BAY_W - 0.05, MID + M.BAY + M.BAY_W + 0.05, M.DOORSTEP, TERR, TERR + STEP, -0.18)
    # low walls either side of the upper terrace, from the pedestals back to the front
    for x0, x1, inside in ((pl - 0.45, pl - 0.17, 1), (pr + 0.15, pr + 0.43, -1)):
        P = Path.plan(rect(x0, M.PED_Y, x1, 0.0))
        wall(P, 0, P.length, LAND, 1.58, step=(0.5, 0.4))
        coping(P, 0, P.length, 1.66, 0.14, 0.08, 0.02, M.WALL)
    for x in (pl, pr):
        pedestal(x)
    for x in (dl, dr):
        drum(x)
    balustrade(dr + 0.40, M.BAL_X[1], True)
    balustrade(M.BAL_X[0], dl - 0.40, False)
    # the yards' own edge walls: beside the south wing, and under the hedge on the north boundary
    for x0, x1, y0 in ((M.BAL_X[0], M.BAL_X[0] + 0.2, y_bal + 0.30), (W + 0.5, W + 0.7, y_bal + 0.32)):
        P = Path.plan(rect(x0, y0, x1, -M.LEDGE1[2] * 0 - 0.02))
        wall(P, 0, P.length, -0.1, 1.0, step=(0.6, 0.4))
        coping(P, 0, P.length, 1.08, 0.2, 0.08, 0.02, M.WALL)
    # rails, big pots, troughs
    for x in M.RAIL_X:
        handrail(x - 0.05, [(F1[0] - 0.24, 0.0), (F1[0] + 0.06, STEP)], [(F1[2] + 0.18, LAND), (F1[2] + 0.44, LAND)], 0.86, 0.92)
        handrail(x + 0.06, [(F2[0] - 0.42, LAND), (F2[0] - 0.16, LAND)], [(F2[3] + 0.10, TERR), (F2[3] + 0.36, TERR)], 0.87, 0.90)
    for x in (12.42, 14.72):
        handrail(x, [(M.DOORSTEP - 0.36, TERR)], [(M.DOORSTEP + 0.10, TERR + STEP)], 0.84, 0.90)
    big_pot(12.60, -9.98, LAND, 0.525, 0.74, palm=True)
    big_pot(15.70, -9.86, LAND, 0.525, 0.74)
    big_pot(12.20, -2.30, TERR, 0.54, 0.80)
    big_pot(15.30, -2.10, TERR, 0.54, 0.80)
    trough(9.02, -4.05, 1.22, 0.56)
    trough(10.36, -3.42, 1.40, 0.50)
    trough(19.35, -5.55, 1.30, 1.45)


BEDS = ((0.8, -11.0, 6.4, -9.9), (21.6, -11.0, 26.6, -9.9), (26.6, -11.0, W + 0.5, -0.5), (21.6, -1.5, 26.5, -0.35), (4.7, -7.2, 6.1, -5.8), (23.5, -4.7, 24.9, -3.3), (3.2, -9.7, 4.2, -8.7), (22.95, -9.2, 23.95, -8.2))


def bed(x, y):
    return any(a < x < c and b < y < d for a, b, c, d in BEDS)


y_front = M.BALUSTER[0] + 0.05


def beds():
    """Planting: low cover behind the balustrade, the clipped hedge on the north side, shrubs by the wall."""
    for k, (a, b, c, d) in enumerate(BEDS):
        box("Ground", (a, b, LAND - 0.03), (c, d, LAND - 0.012), (110, 92, 72), 0.95, "Z")
    low = [(52, 82, 38), (68, 98, 46), (84, 114, 54), (46, 72, 34)]
    hedge(0.9, -10.98, 6.3, -10.15, LAND - 0.05, 0.30, 95, 0.09, low)
    hedge(21.7, -10.98, 26.5, -10.35, LAND - 0.05, 0.28, 95, 0.09, low)
    # the clipped hedge on the boundary, 1.6 m over the yard (W's view), and where it spills to the sidewalk past the balustrade
    green = [(80, 110, 44), (102, 132, 50), (124, 150, 60), (62, 92, 38)]
    for y0, y1, h, x0 in ((-11.05, -7.9, 1.60, 26.72), (-8.0, -4.4, 1.50, 26.62), (-4.5, -0.7, 1.56, 26.70)):
        hedge(x0, y0, W + 0.47, y1, LAND, h, 125, 0.085, green, kind="broad")
    bush((27.52, -11.16, 0.86), (0.60, 0.36, 0.90), green, 0.19, "broad", 3.2, low=-1.0)
    bush((27.72, -11.26, 0.36), (0.46, 0.30, 0.44), green, 0.18, "broad", 3.2, low=-0.9)
    G.poly("Ground", [(26.9, y_front, 0.0), (W + 0.5, y_front, 0.0), (W + 0.5, -10.95, LAND - 0.012), (26.9, -10.95, LAND - 0.012)], (96, 80, 62), 0.95, want=(0, -1, 1))
    G.poly("Ground", [(W + 0.5, y_front, 0.0), (W + 0.5, -10.95, 0.0), (W + 0.5, -10.95, LAND - 0.012)], (96, 80, 62), 0.95, want=(1, 0, 0))
    for x, h, w in ((22.0, 0.52, 0.40), (23.3, 0.70, 0.36), (25.3, 0.62, 0.46), (26.1, 0.50, 0.34)):       # loose shrubs by the wall
        for q in (0.0, 0.35, -0.3):
            tube("Enamel", [(x + q * 0.1, -0.95, LAND - 0.05), (x + q * w, -0.95 + q * 0.2, LAND + h)], [0.013, 0.007], (96, 84, 62), 0.9, 5, caps=False)
        clump((x, -0.95, LAND + h + 0.12), w, 0.34, h * 0.72, 210, 0.115, [(70, 104, 44), (96, 130, 56), (54, 84, 36), (120, 146, 66)], "broad")
    slender_palm((3.98, -9.20, LAND - 0.10), (3.49, -9.88, 5.66), 1.15)      # stem and heart laid on W's two views of them
    slender_palm((23.35, -8.70, LAND - 0.10), (23.31, -8.69, 5.62), 0.90)
    for a, b, c, d in BEDS[4:]:
        grass(a + 0.08, b + 0.08, c - 0.08, d - 0.08, LAND, 45, 0.30)


def drum(x):
    """A round drum at the foot of the stairs with a wide low urn and its sago palm."""
    y, r = M.DRUM_Y, M.DRUM_R
    n = 40
    P = [(r, 0.0), (r, 0.25), (r, 0.7), (r, 1.165), (r - 0.012, 1.172), (r - 0.012, 1.185), (r + 0.018, 1.192), (r + 0.018, 1.285), (r + 0.006, 1.30), (0.0, 1.31)]
    lathe("Stucco", (x, y), P, M.WALL, 0.14, n)
    c = (214, 205, 184)
    lathe("Stucco", (x, y), [(0.245, 1.30), (0.25, 1.335), (0.33, 1.385), (0.43, 1.455), (0.452, 1.485), (0.445, 1.51), (0.408, 1.535), (0.404, 1.665), (0.411, 1.672), (0.411, 1.735), (0.40, 1.745), (0.355, 1.745), (0.35, 1.70), (0.0, 1.69)], c, 0.14, n)
    if x < MID:
        sago(x, y, 1.70, 1.10, 66)                                     # (the south one is half as big again)
    else:
        sago(x, y, 1.68, 0.84, 52)


def fronds(top, n, ln, first, last, bend, leaf, wide, m, colours, up=0.30, drop=0.35, start=0.10, stalk=(140, 156, 74)):
    """A crown of feathered fronds: the youngest stand at `first` degrees, the oldest at `last`; each bends over
    by `bend` along its length, its leaflets (leaf long, wide) in a shallow V, their tips hanging."""
    for k in range(n):
        t = k / (n - 1)
        a = 2.39996 * k + RNG.uniform(-0.18, 0.18)
        o, side = np.array([math.cos(a), math.sin(a), 0.0]), np.array([-math.sin(a), math.cos(a), 0.0])
        el, f = math.radians(first + (last - first) * t ** 0.8 + RNG.uniform(-5, 5)), ln * RNG.uniform(0.88, 1.08) * (0.85 if k < 2 else 1.0)
        rib, j = [np.array(top, float)], 12
        for i in range(j):
            rib.append(rib[-1] + (o * math.cos(el) + Z * math.sin(el)) * f / j)
            el -= math.radians(bend) / j * (0.55 + 0.9 * i / j)
        tube("Enamel", rib[::2], [max(0.007, wide * 0.42) * (1 - 0.8 * i / j) for i in range(0, j + 1, 2)], stalk, 0.6, 4, caps=False)
        c0 = colours[k % len(colours)]
        for i in range(m):
            u = start + (1 - start) * (i + 0.5) / m
            q = min(j - 1, int(u * j))
            p, fwd = rib[q] + (rib[q + 1] - rib[q]) * (u * j - q), rib[q + 1] - rib[q]
            fwd = fwd / np.linalg.norm(fwd)
            top_ = np.cross(fwd, side)
            top_ = top_ if np.dot(top_, Z * math.cos(el) + o * 0.3) > 0 else -top_
            size = leaf * math.sin(PI * min(1.0, 0.20 + 0.76 * u)) ** 0.6 * RNG.uniform(0.88, 1.1)
            for sg in (1, -1):
                d = side * sg * 0.84 + fwd * 0.50 + top_ * up
                d /= np.linalg.norm(d)
                q1, q2 = p + d * size * 0.52, p + d * size - Z * size * drop * RNG.uniform(0.8, 1.2)
                w = fwd * wide
                nn = np.cross(d, fwd)
                nn = nn / np.linalg.norm(nn)
                nn = nn if nn[2] > 0 else -nn
                c = tone(c0, 0.10, 0.03)
                for qd in ([p - w * 0.6, p + w * 0.6, q1 + w, q1 - w], [q1 - w, q1 + w, q2]):
                    G.poly("Leaf", qd, c, 0.1, want=nn)
                    G.poly("Leaf", [v - nn * 0.0012 for v in qd], c * 0.85, 0.1, want=-nn)


def slender_palm(base, heart, shaft):
    """A Christmas palm: one smooth grey stem on a swollen foot, a green crownshaft, a dozen arched fronds."""
    b, h = np.array(base, float), np.array(heart, float)
    at = lambda t: b + (h - b) * t + np.array([h[0] - b[0], h[1] - b[1], 0]) * (-0.4 * t * (1 - t))  # noqa: E731
    ln = h[2] - b[2]
    n = round((ln - shaft) / 0.17)
    e = 1 - shaft / ln
    for k in range(n):                                               # ringed: a pale length, a dark scar
        t0, t1 = e * k / n, e * (k + 1) / n
        rad = lambda t: 0.072 + 0.075 * math.exp(-t * ln / 0.32)  # noqa: E731
        g = RNG.uniform(0.94, 1.06)
        tube("Enamel", [at(t0), at(t0 + (t1 - t0) * 0.82)], [rad(t0), rad(t1)], (150 * g, 142 * g, 128 * g), 0.9, 9, caps=False)
        tube("Enamel", [at(t0 + (t1 - t0) * 0.82), at(t0 + (t1 - t0) * 0.91), at(t1)], [rad(t1), rad(t1) * 1.05, rad(t1)], (112 * g, 104 * g, 92 * g), 0.9, 9, caps=False)
    tube("Enamel", [at(e - 0.01), at(e + 0.03), at(e + (1 - e) * 0.35), at(e + (1 - e) * 0.75), at(1.0) + Z * 0.05], [0.074, 0.105, 0.098, 0.070, 0.035], (132, 158, 78), 0.45, 10)
    fronds(at(1.0), 14, 2.15, 82, 4, 98, 0.60, 0.031, 28, [(74, 112, 42), (92, 130, 50), (66, 100, 40), (108, 142, 58)])


def pot_palm(x, y, z):
    """The pygmy date palm that stood in the big pot by the stairs in May 2017: a rough stem, a fine arching crown."""
    top = z + 1.30
    tube("Enamel", [(x, y, z - 0.03), (x + 0.02, y, z + 0.10), (x + 0.05, y, z + 0.65), (x + 0.02, y, top)], [0.105, 0.075, 0.062, 0.070], (116, 96, 72), 0.92, 9)
    for k in range(32):                                              # the stubs of old leaves
        t, a = (k + 0.5) / 32, 2.39996 * k
        o = np.array([math.cos(a), math.sin(a), 0.0])
        b = np.array([x + 0.02 + 0.05 * math.sin(PI * t) * 0.8, y, z + 0.08 + 1.20 * t]) + o * 0.055
        tube("Enamel", [b, b + o * 0.035 + Z * 0.035], [0.018, 0.009], (134, 112, 84), 0.92, 4)
    fronds((x + 0.02, y, top), 24, 0.98, 84, -14, 82, 0.21, 0.0075, 26, [(70, 98, 48), (88, 114, 56), (62, 88, 44), (100, 124, 66)], up=0.22, drop=0.22, start=0.16)


def sago(x, y, z, h, n):
    """A sago palm: a shaggy trunk and a rosette of stiff feathered fronds."""
    lathe("Leaf", (x, y), [(0.13, z), (0.17, z + 0.10), (0.15, z + 0.26), (0.06, z + 0.34), (0.0, z + 0.36)], (74, 58, 40), 0.1, 12)
    for k in range(26):
        a, zz = RNG.uniform(0, 2 * PI), z + RNG.uniform(0.02, 0.28)
        o = np.array([math.cos(a), math.sin(a), 0.6])
        b = np.array([x + 0.14 * math.cos(a), y + 0.14 * math.sin(a), zz])
        s = np.array([-math.sin(a), math.cos(a), 0]) * 0.02
        for w in (1, -1):
            G.poly("Leaf", [b - s, b + s, b + o * 0.07], (98, 78, 52), 0.1, want=np.array([math.cos(a), math.sin(a), 0]) * w)
    for k in range(n):
        a = 2.39996 * k + RNG.uniform(-0.15, 0.15)
        rise = 1.32 - 1.22 * (k / n) + RNG.uniform(-0.08, 0.08)                   # inner fronds stand, outer ones lie almost flat
        out = np.array([math.cos(a), math.sin(a), 0.0])
        side = np.array([-out[1], out[0], 0.0])
        ln = h * RNG.uniform(0.85, 1.05)
        m = 17
        pts = []
        p, ang = np.array([x, y, z + 0.30]) + out * 0.05, rise
        for i in range(m + 1):
            pts.append(p.copy())
            p = p + (out * math.cos(ang) + Z * math.sin(ang)) * ln / m
            ang -= 0.030 + 0.012 * (1.3 - rise)
        c = tone(RNG.choice([(72, 98, 40), (86, 112, 46), (60, 86, 36), (104, 124, 54)]), 0.12, 0.03)
        for i in range(2, m):
            t = i / m
            w = ln * 0.17 * math.sin(PI * min(1.0, 0.14 + 0.82 * t)) ** 0.6
            d = (pts[i + 1] - pts[i]) / np.linalg.norm(pts[i + 1] - pts[i])
            up = np.cross(side, d)
            up = -up if up[2] < 0 else up
            for sg in (1, -1):
                for half in (0.0, 0.5):
                    b = pts[i] + d * ln / m * half
                    tip = b + side * sg * w + d * w * 0.75 + up * w * 0.42
                    q = [b, b + d * ln / m * 0.34, tip]
                    G.poly("Leaf", q, [c * 0.8, c * 0.8, c * 1.15], 0.1, want=up)
                    G.poly("Leaf", [v - up * 0.0012 for v in q], c * 0.75, 0.1, want=-up)
        tube("Leaf", pts[::4], 0.007, (118, 132, 66), 0.1, 4, caps=False)


def pedestal(x):
    """A pedestal with a round front and the big lantern on it."""
    y, r = M.PED_Y, M.PED_R
    pts = [(x + r, y + 0.55), (x - r, y + 0.55), (x - r, y)] + [(x - r * math.cos(t), y - r * math.sin(t)) for t in np.linspace(0, PI, 21)[1:-1]] + [(x + r, y)]
    P = Path()
    for a, b in zip(pts, pts[1:] + pts[:1]):
        P.line(a, b)
    P.closed = True

    def ring(z0, z1, d, c):
        for i in range(len(pts)):
            a, b = np.array(pts[i]), np.array(pts[(i + 1) % len(pts)])
            na, nb = (np.array([p[0] - x, p[1] - y]) / r if p[1] < y + 0.001 else None for p in (a, b))
            t = (b - a) / np.linalg.norm(b - a)
            fl = np.array([t[1], -t[0]])
            na, nb = (fl if na is None or i < 3 or i == len(pts) - 1 else na), (fl if nb is None or i < 2 or i == len(pts) - 1 else nb)
            off = lambda k, m: np.array({0: (d, d), 1: (-d, d), 2: (-d, 0), len(pts) - 1: (d, 0)}.get(k % len(pts), tuple(m * d)))  # noqa: E731,B023
            A, B = a + off(i, na), b + off(i + 1, nb)
            G.poly("Stucco", [(*A, z0), (*B, z0), (*B, z1), (*A, z1)], [weather(c, i * 0.14, z - LAND) for z in (z0, z0, z1, z1)], 0.14, normals=[(*na, 0), (*nb, 0), (*nb, 0), (*na, 0)], want=(*fl, 0))
    c = M.WALL
    ring(LAND, 0.9, 0, c)
    ring(0.9, 1.72, 0, c)
    ring(1.715, 1.80, 0.02, c)
    e = 0.0199
    big = [(p[0] + q[0], p[1] + q[1]) for p, q in zip(pts, [(e, e), (-e, e), (-e, 0)] + [((p[0] - x) / r * e, (p[1] - y) / r * e) for p in pts[3:-1]] + [(e, 0)])]
    flat_poly("Stucco", [(*p, 1.80) for p in big], dirty(c, 0.2), Z, 0.2)
    flat_poly("Stucco", [(*p, 1.715) for p in big], dirty(c, 0.4), -Z, 0.2)
    lantern(x, y - 0.02, 1.80)


def lantern(x, y, z):
    """Bronze frame, alabaster panes, two tiers and a stepped cap."""
    c, pale = (98, 70, 48), [(232, 218, 188), (222, 202, 164), (238, 228, 206), (214, 196, 166)]
    box("Bronze", (x - 0.31, y - 0.31, z), (x + 0.31, y + 0.31, z + 0.045), c, 0.4, "xXyYZz")

    def tier(h, z0, z1, posts):
        i = h - 0.02
        for (a, b) in (((x - i, y - i), (x + i, y - i)), ((x + i, y - i), (x + i, y + i)), ((x + i, y + i), (x - i, y + i)), ((x - i, y + i), (x - i, y - i))):
            f = Facet(a, b)
            for k in range(posts):
                for q in range(3):
                    f.quad("Neon", 2 * i * k / posts, 2 * i * (k + 1) / posts, z0 + (z1 - z0) * q / 3, z0 + (z1 - z0) * (q + 1) / 3, 0, RNG.choice(pale), 0.5)
                if k:
                    f.box("Bronze", 2 * i * k / posts - 0.010, 2 * i * k / posts + 0.010, z0, z1, 0, 0.02, c, 0.4, "olr")
            f.box("Bronze", -0.012, 2 * i + 0.012, z0, z0 + 0.025, 0, 0.022, c, 0.4, "oTB")
            f.box("Bronze", -0.012, 2 * i + 0.012, z1 - 0.025, z1, 0, 0.022, c, 0.4, "oTB")
        for sx in (-1, 1):
            for sy in (-1, 1):
                box("Bronze", (x + sx * h - 0.014, y + sy * h - 0.014, z0), (x + sx * h + 0.014, y + sy * h + 0.014, z1), c, 0.4, "xXyY")
    tier(0.225, z + 0.045, z + 0.76, 2)
    box("Bronze", (x - 0.25, y - 0.25, z + 0.76), (x + 0.25, y + 0.25, z + 0.79), c, 0.4)
    tier(0.185, z + 0.79, z + 1.13, 2)
    box("Bronze", (x - 0.21, y - 0.21, z + 1.13), (x + 0.21, y + 0.21, z + 1.155), c, 0.4)
    lathe("Bronze", (x, y), [(0.20, z + 1.155), (0.17, z + 1.18), (0.085, z + 1.215), (0.085, z + 1.25), (0.185, z + 1.255), (0.19, z + 1.27), (0.10, z + 1.325), (0.075, z + 1.33), (0.075, z + 1.355),
                             (0.135, z + 1.36), (0.135, z + 1.375), (0.06, z + 1.43), (0.03, z + 1.44), (0.034, z + 1.475), (0.0, z + 1.50)], c, 0.4, 20)


def balustrade(x0, x1, right):
    """Solid base, short reeded posts, a flat rail; an end block with the number on the right."""
    y, gap, w = M.BALUSTER
    t = 0.30
    c = M.WALL
    P = Path.plan(rect(x0, y, x1, y + t))
    wall(P, 0, P.length, 0.0, 0.56, step=(0.5, 0.3))
    flat_s(P, 0, P.length, 0, 0.025, 0.565, "Stucco", dirty(c, 0.6), down=True)
    band(P, 0, P.length, [(0.025, 0.565), (0.03, 0.572), (0.03, 0.655), (0.015, 0.67), (-0.152, 0.675)], c, wear=0.3)
    strip(P, 0, P.length, 0.555, 0.566, 0.0, "Stucco", L(c) * 0.3)
    a, b = (x0 + 0.37, x1 - 0.95) if right else (x0 + 0.60, x1 - 0.37)
    for u0, u1 in ((x0, a), (b, x1)):                                    # solid ends
        Q = Path.plan(rect(u0, y, u1, y + t))
        wall(Q, 0, Q.length, 0.66, 1.145, step=(0.5, 0.3), foot=False)
    n = int(round((b - a) / gap))
    g = (b - a) / n
    for k in range(n):
        xm = a + g * (k + 0.5)
        lo, hi = 0.675, 1.145
        box("Stucco", (xm - w / 2, y + 0.06, lo), (xm + w / 2, y + t - 0.06, hi), dirty(c, 0.12), 0.14, "xXyY")
        for s, yy in ((-1, y + 0.06), (1, y + t - 0.06)):
            for q in range(4):
                u = xm + (q - 1.5) * w / 4
                lathe("Stucco", (u, yy), [(w / 8.6, lo), (w / 8.6, hi)], tone(c, 0.02, 0.004), 0.14, 8)
    band(P, 0, P.length, [(0.012, 1.142), (0.018, 1.155), (0.018, 1.245), (0.006, 1.26), (-0.152, 1.262)], c, wear=0.35)
    flat_s(P, 0, P.length, -0.152, 0.012, 1.142, "Stucco", dirty(c, 0.3), down=True)
    if right:
        f = Facet((x1 - 0.95, y), (x1, y))
        sign("1220", f.place(0.22, 0.99, 0.0), 0.11, 0.34, font="Futura.ttc", face=(112, 104, 92), depth=0.008, kind="Enamel", alpha=0.6)
        # the fire department's twin inlet and its small sign
        c = (108, 124, 132)
        g = lambda u, z, d: f.at(u, z, d)  # noqa: E731
        f.tube("Enamel", [(0.44, 0.80, 0.0), (0.44, 0.80, 0.07)], 0.085, c, 0.45, 18)
        for k in (-1, 1):
            tube("Enamel", [g(0.44 + 0.02 * k, 0.80, 0.05), g(0.44 + 0.11 * k, 0.79, 0.13)], 0.045, c, 0.4, 14)
            tube("Enamel", [g(0.44 + 0.105 * k, 0.79, 0.125), g(0.44 + 0.125 * k, 0.788, 0.145)], 0.054, (150, 116, 64), 0.35, 14)
        f.box("Enamel", 0.36, 0.60, 0.42, 0.52, 0, 0.006, (232, 226, 220), 0.5, "olrTB")
        sign("FDC", f.place(0.39, 0.44, 0.006), 0.06, 0.18, font="Futura.ttc", face=(190, 44, 52), depth=0.002, kind="Enamel", alpha=0.6)


def handrail(x, low, high, h0, h1):
    """A bronze rail on paired posts, its foot turned level."""
    c, r = (104, 78, 54), 0.017
    z0, z1 = low[0][1] + h0, high[0][1] + h1
    for y, z in low:
        top = z0
        tube("Bronze", [(x, y, z), (x, y, top)], r, c, 0.4, 8)
        lathe("Bronze", (x, y), [(0.034, z), (0.034, z + 0.05), (0.018, z + 0.065)], c, 0.4, 10)
    for y, z in high:
        tube("Bronze", [(x, y, z), (x, y, z1)], r, c, 0.4, 8)
        lathe("Bronze", (x, y), [(0.034, z), (0.034, z + 0.05), (0.018, z + 0.065)], c, 0.4, 10)
    a, b = low[0][0], high[-1][0]
    ya, yb = low[-1][0] + 0.04, high[0][0] - 0.04
    path = [(x, a - 0.05, z0 - 0.07), (x, a - 0.03, z0 - 0.012), (x, a + 0.03, z0), (x, ya, z0), (x, yb, z1), (x, b + 0.01, z1), (x, b + 0.05, z1 - 0.02), (x, b + 0.06, z1 - 0.07)]
    tube("Bronze", path, 0.026, c, 0.36, 10)


def big_pot(x, y, z, r, h, palm=False):
    """A blue-grey bowl with wide flutes on a saucer, a low plant in it."""
    n, flutes = 90, 18
    prof = [(0.56, 0.0), (0.66, 0.08), (0.78, 0.22), (0.88, 0.42), (0.95, 0.65), (0.99, 0.86), (1.0, 1.0)]
    lathe("Enamel", (x, y), [(r * 0.80, z), (r * 0.82, z + 0.02), (r * 0.80, z + 0.035), (0.0, z + 0.035)], dirty(M.POT, 0.2), 0.5, 30)
    P = {}
    for i, (q, t) in enumerate(prof):
        for k in range(n):
            a = 2 * PI * k / n
            deep = 0.055 * abs(math.sin(flutes * a / 2)) ** 0.75
            rr = r * (q - 0.055 + deep)
            P[i, k] = np.array([x + rr * math.cos(a), y + rr * math.sin(a), z + 0.03 + h * t - 0.02])
    for i in range(len(prof) - 1):
        for k in range(n):
            j = (k + 1) % n
            a = 2 * PI * (k + 0.5) / n
            shade = 0.16 * (1 - abs(math.sin(flutes * a / 2))) + 0.10 * vn(k * 0.31 + i) + (0.12 if i == 0 else 0)
            G.poly("Enamel", [P[i, k], P[i, j], P[i + 1, j], P[i + 1, k]], dirty(M.POT, shade, (84, 92, 96)), 0.5, want=(math.cos(a), math.sin(a), -0.2))
    m = len(prof) - 1
    zt = P[m, 0][2]
    rr = r * 0.955
    for k in range(n):
        j = (k + 1) % n
        ia, ib = [np.array([x + (rr - 0.055) * math.cos(2 * PI * q / n), y + (rr - 0.055) * math.sin(2 * PI * q / n), zt]) for q in (k, k + 1)]
        G.poly("Enamel", [P[m, k], P[m, j], ib, ia], M.POT, 0.5, want=Z)
        G.poly("Enamel", [ia, ib, ib - Z * 0.09, ia - Z * 0.09], dirty(M.POT, 0.3), 0.5, want=(x - ia[0], y - ia[1], 0))
    box_top = [(x + (rr - 0.055) * math.cos(t), y + (rr - 0.055) * math.sin(t), zt - 0.07) for t in np.linspace(0, 2 * PI, 25)[:-1]]
    G.poly("Ground", box_top, (92, 74, 56), 0.95, want=Z)
    if palm:
        for _ in range(44):                                              # dark pebbles round its foot
            a, q, e = RNG.uniform(0, 2 * PI), (rr - 0.10) * RNG.random() ** 0.5, RNG.uniform(0.018, 0.034)
            px, py = x + q * math.cos(a), y + q * math.sin(a)
            lathe("Enamel", (px, py), [(e * 1.1, zt - 0.072), (e * 1.25, zt - 0.060), (e * 0.75, zt - 0.072 + e), (0.0, zt - 0.068 + e * 1.1)], tone((92, 92, 90), 0.2), 0.7, 5)
        pot_palm(x, y, zt - 0.07)
        return
    leafy = [(66, 98, 44), (84, 118, 54), (104, 134, 66), (52, 80, 38)]
    bush((x, y, zt - 0.04), (rr * 0.84, rr * 0.84, 0.27), leafy, 0.15, "small", 2.8, low=0.0)
    for k in range(7):                                                   # shoots that lean out over the rim
        a = 2 * PI * k / 7 + RNG.uniform(-0.3, 0.3)
        clump((x + rr * 0.72 * math.cos(a), y + rr * 0.72 * math.sin(a), zt + RNG.uniform(0.04, 0.16)), 0.17, 0.17, 0.11, 26, 0.066, leafy)


def trough(x, y, ln, yaw, w=0.42, h=0.36):
    """A flared blue-grey trough standing askew on the terrace, low planting in it."""
    z = TERR
    t, n = np.array([math.cos(yaw), math.sin(yaw)]), np.array([-math.sin(yaw), math.cos(yaw)])
    at = lambda a, b: np.array([x, y]) + t * a + n * b  # noqa: E731
    ring_ = lambda a, b: [at(-a, -b), at(a, -b), at(a, b), at(-a, b)]  # noqa: E731
    lo, hi, inner = ring_(ln / 2 - 0.09, w * 0.36), ring_(ln / 2, w / 2), ring_(ln / 2 - 0.035, w / 2 - 0.035)
    for i in range(4):
        j = (i + 1) % 4
        o = (hi[i] + hi[j]) / 2 - np.array([x, y])
        G.poly("Enamel", [(*lo[i], z), (*lo[j], z), (*hi[j], z + h), (*hi[i], z + h)], [dirty(M.POT, 0.25)] * 2 + [L(M.POT)] * 2, 0.5, want=(*o, 0))
        G.poly("Enamel", [(*hi[i], z + h), (*hi[j], z + h), (*inner[j], z + h), (*inner[i], z + h)], M.POT, 0.5, want=Z)
        G.poly("Enamel", [(*inner[i], z + h), (*inner[j], z + h), (*inner[j], z + h - 0.08), (*inner[i], z + h - 0.08)], dirty(M.POT, 0.3), 0.5, want=(*-o, 0))
    G.poly("Ground", [(*q, z + h - 0.05) for q in inner], (92, 74, 56), 0.95, want=Z)
    m = max(2, round(ln / 0.3))
    for k in range(m):
        c = at(-ln / 2 + ln * (k + 0.5) / m, 0.0)
        clump((c[0], c[1], z + h + 0.02), ln / m * 0.60, w * 0.42, RNG.uniform(0.11, 0.17), 130, 0.060, [(66, 98, 44), (84, 118, 54), (104, 134, 66), (52, 80, 38)])


# --- The cafe, as in May 2017 ---------------------------------------------------------------------------------------------------------
def cafe():
    dark, metal = (62, 44, 32), (38, 38, 40)
    pole = (190, 190, 186)
    for x, y, z, r in ((9.75, -8.95, LAND, 1.5), (18.35, -8.95, LAND, 1.5), (2.9, -6.0, LAND, 1.6)):
        umbrella(x, y, z, r, 2.42, M.CANVAS, 0.10, pole, square=True)
        box("Stone", (x - 0.36, y - 0.36, z), (x + 0.36, y + 0.36, z + 0.07), (196, 190, 178), 0.2, "xXyYZ")
        bulbs(x, y, z + 2.10, r * 0.8)
    for x, y, n in ((8.75, -9.35, 4), (10.75, -9.35, 4), (8.75, -8.2, 2), (17.35, -9.35, 4), (19.2, -9.3, 4), (18.3, -8.25, 2)):
        cafe_set(x, y, LAND, n, 0.0, dark, metal, metal, "cafe", 0.36, True)
    for x, y, n in ((1.9, -7.0, 4), (3.7, -7.0, 4), (1.9, -4.9, 4), (3.8, -4.7, 4), (21.9, -7.9, 2), (25.5, -6.9, 4), (22.1, -4.6, 4), (25.6, -3.0, 2)):
        cafe_set(x, y, LAND, n, 0.3, dark, metal, metal, "cafe", 0.38, True)
    for x, y in ((8.95, -1.80), (19.15, -2.10)):                         # striped sofas on the upper terrace, low tables before them
        sofa(x, y, TERR)
        rbox("Enamel", (x - 0.45, y - 1.10, TERR + 0.32), (x + 0.45, y - 0.60, TERR + 0.37), dark, 0.4, 0.01, True)
        for a in (-0.38, 0.38):
            for b in (y - 1.03, y - 0.67):
                box("Enamel", (x + a - 0.02, b - 0.02, TERR), (x + a + 0.02, b + 0.02, TERR + 0.32), metal, 0.5, "xXyY")
    menu_stand(16.70, -8.05, 0.1, LAND, (74, 54, 40))


def bulbs(x, y, z, r):
    """A string of warm bulbs under the canvas."""
    n = 28
    pts = [(x + r * max(-0.7071, min(0.7071, math.cos(t))) * 1.35, y + r * max(-0.7071, min(0.7071, math.sin(t))) * 1.35, z - 0.06 * abs(math.sin(4 * t))) for t in np.linspace(0, 2 * PI, n + 1)[:-1]]
    tube("Enamel", pts, 0.004, (30, 30, 30), 0.6, 4, True)
    for p in pts[::2]:
        lathe("Neon", (p[0], p[1]), [(0.0, p[2] - 0.075), (0.022, p[2] - 0.055), (0.02, p[2] - 0.03), (0.008, p[2] - 0.012)], (255, 214, 150), 0.5, 8)


def sofa(x, y, z):
    """A long low seat with striped cushions facing the sea."""
    w = 1.9
    dark = (66, 48, 36)
    box("Enamel", (x - w / 2, y - 0.38, z + 0.12), (x + w / 2, y + 0.42, z + 0.24), dark, 0.5)
    for a in (-1, 1):
        for b in (-0.33, 0.37):
            box("Enamel", (x + a * (w / 2 - 0.06) - 0.03, y + b - 0.03, z), (x + a * (w / 2 - 0.06) + 0.03, y + b + 0.03, z + 0.13), dark, 0.5, "xXyY")
    m = 26
    for k in range(m):
        a, b = x - w / 2 + 0.03 + (w - 0.06) * k / m, x - w / 2 + 0.03 + (w - 0.06) * (k + 1) / m
        c = ((214, 200, 170), (92, 84, 72), (184, 150, 96), (92, 84, 72))[k % 4]
        G.poly("Fabric", [(a, y - 0.38, z + 0.24), (b, y - 0.38, z + 0.24), (b, y - 0.38, z + 0.36), (a, y - 0.38, z + 0.36)], c, 0.5, want=(0, -1, 0))
        G.poly("Fabric", [(a, y - 0.38, z + 0.36), (b, y - 0.38, z + 0.36), (b, y - 0.33, z + 0.40), (a, y - 0.33, z + 0.40)], c, 0.5, want=(0, -1, 1))
        G.poly("Fabric", [(a, y - 0.33, z + 0.40), (b, y - 0.33, z + 0.40), (b, y + 0.20, z + 0.40), (a, y + 0.20, z + 0.40)], c, 0.5, want=Z)
        G.poly("Fabric", [(a, y + 0.20, z + 0.40), (b, y + 0.20, z + 0.40), (b, y + 0.28, z + 0.80), (a, y + 0.28, z + 0.80)], c, 0.5, want=(0, -1, 0.2))
        G.poly("Fabric", [(a, y + 0.28, z + 0.80), (b, y + 0.28, z + 0.80), (b, y + 0.40, z + 0.80), (a, y + 0.40, z + 0.80)], c, 0.5, want=Z)
        G.poly("Fabric", [(a, y + 0.42, z + 0.24), (b, y + 0.42, z + 0.24), (b, y + 0.40, z + 0.80), (a, y + 0.40, z + 0.80)], c, 0.5, want=(0, 1, 0))
    for s in (-1, 1):
        xx = x + s * (w / 2 - 0.03)
        G.poly("Fabric", [(xx, y - 0.38, z + 0.24), (xx, y - 0.38, z + 0.36), (xx, y - 0.33, z + 0.40), (xx, y + 0.20, z + 0.40), (xx, y + 0.28, z + 0.80), (xx, y + 0.40, z + 0.80), (xx, y + 0.42, z + 0.24)], (184, 168, 138), 0.5, want=(s, 0, 0))


# --- The podium behind, on Ocean Court ----------------------------------------------------------------------------------------------------
def podium():
    y0, y1, top, deckz, xs = DT, M.D, M.PODIUM, 5.92, -1.2
    B = Path.plan([(W, y0 - 0.03), (W, y1), (xs, y1), (xs, y0)], closed=False, arris=0.02)
    s = B.S(1, 0)                                                     # along the back from its north end
    z0, zm, z1 = M.OPEN_Z
    open_ = [(s + W - b, s + W - a, z0, z1) for a, b in M.OPENINGS]
    door = [(s + W - 10.18, s + W - 6.05, 0.0, 2.75), (s + W - 14.9, s + W - 13.7, 0.0, 2.2), (s + W - 21.6, s + W - 18.6, 0.0, 3.3)]
    wall(B, s, B.length, 0.0, top, open_ + door, step=(0.6, 0.7), drips=(top, 5.8))
    band(B, s, B.length, [(0, top), (0.02, top + 0.005), (0.02, top + 0.06), (0.01, top + 0.07), (-0.25, top + 0.07), (-0.25, top), (-0.24, top)], M.WALL, wear=0.3)
    ins = line((xs + 0.24, y1 - 0.24), (W - 0.24, y1 - 0.24))          # its inner face, over the pool deck
    k = xs + 0.24
    wall(ins, 0, ins.length, deckz - 0.05, top, [(a - k, b - k, z0, z1) for a, b in M.OPENINGS], foot=False, step=(0.6, 0.7), dirt=0.6)
    sh = line((xs, y0), (0.03, y0))                                     # the shoulder where it stands out past the tower's side
    wall(sh, 0, sh.length, 0.0, top, step=(0.6, 0.7))
    box("Stucco", (xs + 0.002, y0 + 0.002, deckz), (0.03, y0 + 0.24, top + 0.069), M.WALL, 0.12, "XYZ")      # its parapet's inner face, top and end
    box("Stucco", (xs, y0, top - 0.001), (0.0, y0 + 0.2, top + 0.069), M.WALL, 0.12, "xyX")
    strip(B, B.S(2, 0.02), B.length, deckz - 0.05, top, -0.24, "Stucco", dirty(M.WALL, 0.2), 0.2, out=False)
    # the north side is lower, under an open concrete beam on posts (view C)
    wall(B, 0.0, s, 0.0, 7.5, step=(0.6, 0.7), drips=(7.5,))
    strip(B, 0.0, s, deckz - 0.05, 7.5, -0.24, "Stucco", dirty(M.WALL, 0.2), 0.2, out=False)
    flat_s(B, 0.0, s, -0.24, 0.0, 7.5, "Stucco", dirty(M.WALL, 0.35), 0.2)
    box("Stucco", (W - 0.32, y0 + 0.12, 8.62), (W, 25.6, 9.10), dirty(M.WALL, 0.12), 0.12)
    for y in (18.6, 22.0, 25.2):
        box("Stucco", (W - 0.30, y, 7.5), (W - 0.02, y + 0.35, 8.62), dirty(M.WALL, 0.12), 0.12, "xXyY")
    box("Stucco", (W - 0.24, y1 - 0.24, 7.5), (W - 0.003, y1 - 0.003, top + 0.06), M.WALL, 0.12, "XxyYZ")
    green = (34, 58, 48)
    for n_, h in enumerate(open_):
        reveal(B, h, 0.24)
        f = B.facet(h[0], h[1], -0.12)
        w = f.L
        bars = [(0, 0.07, z0, z1), (w - 0.07, w, z0, z1), (0, w, z0, z0 + 0.07), (0, w, z1 - 0.07, z1), (0, w, zm - 0.04, zm + 0.04)]
        for a, b, c, d in bars + ([(w / 2 - 0.04, w / 2 + 0.04, z0, z1)] if n_ else []):
            f.box("Enamel", a, b, c, d, -0.02, 0.03, green, 0.5, "oilrTB")
        n, m = round(w / 0.16), round((z1 - z0) / 0.16)
        for k in range(1, n):
            f.tube("Enamel", [(w * k / n, z0, 0), (w * k / n, z1, 0)], 0.005, (52, 58, 54), 0.5, 4)
        for k in range(1, m):
            f.tube("Enamel", [(0, z0 + (z1 - z0) * k / m, 0), (w, z0 + (z1 - z0) * k / m, 0)], 0.005, (52, 58, 54), 0.5, 4)
    for h, c in zip(door, ((166, 154, 134), (112, 106, 96), (150, 146, 138))):
        reveal(B, h, 0.22 if h is not door[0] else 0.9)
        f = B.facet(h[0], h[1], -0.22 if h is not door[0] else -0.9)
        f.quad("Enamel", 0, f.L, h[2], h[3], 0, c, 0.6)
        n = 12 if 2.5 < f.L < 4 else 0
        for k in range(n):
            f.box("Enamel", 0, f.L, h[2] + h[3] * k / n, h[2] + h[3] * k / n + 0.02, 0, 0.02, c, 0.6, "oTB")
        if not n:
            f.box("Enamel", f.L / 2 - 0.01, f.L / 2 + 0.01, h[2], h[3] - 0.45, 0, 0.012, (70, 64, 56), 0.6, "olr")
            f.box("Enamel", 0, f.L, h[3] - 0.46, h[3] - 0.44, 0, 0.012, (110, 100, 86), 0.6, "oTB")
    f = B.facet(s, s + W)
    pipe = (176, 166, 146)
    f.tube("Enamel", [(0.2, 3.52, 0.07), (22.4, 3.49, 0.07)], 0.06, pipe, 0.6, 8)
    f.tube("Enamel", [(22.34, 3.5, 0.05), (22.34, 5.42, 0.05), (28.2, 5.47, 0.05)], 0.022, pipe, 0.6, 6)
    f.tube("Enamel", [(17.0, 5.62, 0.05), (28.2, 5.66, 0.05)], 0.016, pipe, 0.6, 6)
    for u in (26.5, 12.2, 3.0):
        f.box("Enamel", u, u + 0.45, 5.0, 5.22, 0, 0.30, (198, 196, 188), 0.5, "oilrT")
        G.poly("Neon", [f.at(a, 4.998, d) for a, d in ((u + 0.04, 0.04), (u + 0.41, 0.04), (u + 0.41, 0.26), (u + 0.04, 0.26))], (255, 226, 178), 0.5, want=-Z)
    # the pool deck
    px0, px1, py0, py1 = M.POOL
    zd = deckz
    for a, b, c, d in ((xs + 0.24, y0, W - 0.24, py0), (xs + 0.24, py1, W - 0.24, y1 - 0.24), (xs + 0.24, py0, px0, py1), (px1, py0, W - 0.24, py1)):
        tiles(a, b, c, d, zd, 0.6, PAVE, 0.006, spread=0.04)
    slab_edge = Path.plan(rect(px0, py0, px1, py1))
    band(slab_edge, 0, slab_edge.length, [(0.0, zd), (0.0, zd + 0.03), (-0.02, zd + 0.045), (-0.34, zd + 0.045), (-0.36, zd - 0.12)], (228, 222, 208), "Stone", alpha=0.2)
    G.poly("Enamel", [(px0 + 0.3, py0 + 0.3, zd - 0.08), (px1 - 0.3, py0 + 0.3, zd - 0.08), (px1 - 0.3, py1 - 0.3, zd - 0.08), (px0 + 0.3, py1 - 0.3, zd - 0.08)], (58, 160, 178), 0.06, want=Z)
    for k in range(7):                                                      # loungers and the cabana at the south end
        x = 8.3 + 1.85 * k
        for y in (26.3,):
            rbox("Enamel", (x, y - 0.95, zd + 0.24), (x + 0.65, y + 0.85, zd + 0.34), (238, 236, 228), 0.7, 0.02, True)
            q = [np.array(v) for v in ((x, y + 0.35, zd + 0.30), (x + 0.65, y + 0.35, zd + 0.30), (x + 0.65, y + 0.95, zd + 0.68), (x, y + 0.95, zd + 0.68))]
            up = np.array([0, -0.535, 0.845]) * 0.06
            t = [v + up for v in q]
            for pts, want in ((t, up), (q, -up), ((q[0], q[1], t[1], t[0]), (0, -1, -0.5)), ((q[2], q[3], t[3], t[2]), (0, 1, 0.5)), ((q[1], q[2], t[2], t[1]), (1, 0, 0)), ((q[3], q[0], t[0], t[3]), (-1, 0, 0))):
                G.poly("Enamel", list(pts), (238, 236, 228), 0.7, want=want)
            for u, v in ((0.08, -0.85), (0.57, -0.85), (0.08, 0.3), (0.57, 0.3)):
                box("Enamel", (x + u - 0.02, y + v - 0.02, zd), (x + u + 0.02, y + v + 0.02, zd + 0.25), (190, 188, 180), 0.5, "xXyY")
    C_ = Path.plan(rect(1.0, 18.6, 4.6, 23.6))
    wall(C_, 0, C_.length, zd, zd + 2.7, foot=False, step=(0.9, 0.9))
    band(C_, 0, C_.length, [(0, zd + 2.62), (0.18, zd + 2.64), (0.18, zd + 2.8), (-0.2, zd + 2.82)], (232, 228, 216))
    deck(C_.outline(-0.15), zd + 2.81, (236, 234, 226))
    for y in (18.95, 21.4):
        f = C_.facet(C_.S(1, y - 18.6), C_.S(1, y - 18.6 + 1.8), 0.01)
        fixed(f, 0, 1.8, zd + 0.05, zd + 2.2, 2, 1)


def walk():
    """The public sidewalk: 5 ft squares, grey and rose, out to the game's kerb, painted yellow."""
    y0 = M.BALUSTER[0]
    x0, x1 = -0.7, W + 0.7
    n = round((x1 - x0) / 1.524)
    ks = [deco.kerb_y(M, x0 + (x1 - x0) * i / n) for i in range(n + 1)]
    ks = [k if k is not None else -18.8 for k in ks]
    m = 5
    z = 0.0
    for x, k, sx in ((x0, ks[0], -1), (x1, ks[-1], 1)):                    # the slab's two ends
        G.poly("Stone", [(x, k, -0.16), (x, y0 + 0.06, -0.16), (x, y0 + 0.06, z - 0.0102), (x, k, z - 0.0102)], dirty(M.WALK[0], 0.4), 0.22, want=(sx, 0, 0))
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        for j in range(m):
            q = [(x, k + 0.15 + (y0 + 0.06 - k - 0.15) * t) for x, k, t in ((a, ks[i], j / m), (b, ks[i + 1], j / m), (b, ks[i + 1], (j + 1) / m), (a, ks[i], (j + 1) / m))]
            c = tone(M.WALK[2 + RNG.randrange(2) if vn2(i * 0.45 + 3, j * 0.6 + 8) > 0.52 else RNG.randrange(2)], 0.04, 0.012)
            cx, cy = (a + b) / 2, sum(p[1] for p in q) / 4
            G.poly("Stone", [(*p, z - 0.010) for p in q], (128, 114, 98), 0.22, want=Z)
            e = 0.005
            q = [np.array([p[0] + (e if p[0] < cx else -e), p[1] + (e if p[1] < cy else -e)]) for p in q]
            g = 3
            for u in range(g):                                                       # mottled, walked-on concrete
                for v in range(g):
                    pt = lambda s, t: q[0] * (1 - s) * (1 - t) + q[1] * s * (1 - t) + q[2] * s * t + q[3] * (1 - s) * t  # noqa: E731
                    qq = [pt(u / g, v / g), pt((u + 1) / g, v / g), pt((u + 1) / g, (v + 1) / g), pt(u / g, (v + 1) / g)]
                    G.poly("Stone", [(*p, z) for p in qq], [dirty(c, 0.20 * vn(p[0] * 1.3 + p[1] * 0.7) + 0.10 * vn(p[1] * 2.9 - p[0] * 0.8 + 50)) for p in qq], 0.22, want=Z)
        c = tone((206, 158, 62), 0.05)
        G.poly("Stone", [(a, ks[i], z), (b, ks[i + 1], z), (b, ks[i + 1] + 0.15, z), (a, ks[i] + 0.15, z)], c, 0.2, want=Z)
        G.poly("Stone", [(a, ks[i], -0.16), (b, ks[i + 1], -0.16), (b, ks[i + 1], z), (a, ks[i], z)], [dirty(c, 0.4)] * 2 + [dirty(c, 0.1)] * 2, 0.2, want=(0, -1, 0))


def model():
    wings()
    centre_columns()
    centre_columns(True)
    over_portal()
    crown()
    roofs()
    small_things()
    portal()
    ground_floor()
    terrace()
    cafe()
    podium()
    walk()


C = M.CAMERAS
S = (1491, 812)
VIEWS = {
    "day": dict(eye=(37.0, -33.0, 2.2), at=(13.2, 0.0, 17.3), fov=66, size=(1200, 1500)),
    "front": dict(eye=(MID, -74.0, 9.0), at=(MID, 0, 21.3), fov=39, size=(1200, 1500)),
    "street": dict(eye=(1.2, -18.4, 1.7), at=(16.0, -1.6, 6.9), fov=62),
    "close": dict(eye=(17.4, -13.6, 1.75), at=(12.6, -1.0, 4.9), fov=64),
    "terrace": dict(eye=(22.6, -10.2, 2.3), at=(9.0, -4.2, 1.9), fov=60),
    "aerial": dict(eye=(58.0, -48.0, 62.0), at=(13.5, 8.0, 20.0), fov=40),
    "back": dict(eye=(-16.0, 58.0, 34.0), at=(13.7, 20.0, 17.0), fov=44),
    "north": dict(eye=(66.0, 8.0, 26.0), at=(20.0, 10.0, 20.0), fov=46),
    "south": dict(eye=(-40.0, 6.0, 26.0), at=(8.0, 10.0, 20.0), fov=46),
    "above": dict(eye=(13.7, 10.0, 105.0), yaw=0.0, pitch=-1.5705, fov=32),
    "crown": dict(eye=(34.0, -26.0, 42.0), at=(15.0, 2.0, 36.0), fov=38),
    "match": dict(C["A75"], size=S),
    "match_portal": dict(C["AL12"], size=S),
    "match_sign": dict(C["Asg"], size=S),
    "match_high": dict(C["A55"], size=S),
    "match_side": dict(C["AL38"], size=S),
    "match_low": dict(C["AL10"], size=S),
    "match_step": dict(C["A8"], size=S),
    "match_door": dict(C["A12"], size=S),
    "match_park": dict(C["P60"], size=S),
    "match_north": dict(C["N30"], size=S),
    "match_south": dict(C["S22"], size=S),
    "match_back": dict(C["C35"], size=S),
}
run(model, VIEWS, bare=("match_portal", "match_sign", "match_door", "match_low", "match_step", "match_high", "match_side"))
