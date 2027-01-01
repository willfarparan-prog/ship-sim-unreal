"""Hotel Victor, 1144 Ocean Drive, in Blender: sizes and sources are in victor.py.

  Tools/landmarks/bl.sh victor [--reuse] [--draft] [--audit] --render day front street close night night_street night_close match
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import victor as M  # noqa: E402
from deco_kit import *  # noqa: E402,F403
from deco_kit import G, RNG, deco, np, math, PI, Z  # noqa: E402

W, D, H = M.W, M.D, M.H
WHITE, GREY = M.WALL, M.GREY
STEEL, BLACK, FRAME = (178, 180, 182), (28, 28, 30), (240, 241, 240)
begin(M, seed=1937, wall=WHITE, trim=WHITE, frame=FRAME, glass=(108, 132, 134), lit=0.34, roof=(206, 206, 202), drips=(25.7, 22.0, 18.9, 15.9, 13.0, 10.0, 7.1))
V3 = lambda *q: np.array(q, float)  # noqa: E731

TX0, TX1, BX0, BX1, BY = M.PYLON["x0"], W, M.BAY["x0"], M.BAY["x1"], M.BAY["y"]
PY = M.PYLON["y0"]
WX0, WXP, WX1, WY, WYP, OUT = M.WING["x0"], M.WING["pier"], M.WING["x1"], M.WING["y"], M.WING["ypier"], M.WING["out"]
EDGE, BACK = M.COURT["edge"], M.COURT["wall"]
# the tower: south side, pylon, its return, bay, its return, the plain strip, north side, rear
T = Path.plan([(TX0, D), (TX0, PY), (BX0, PY), (BX0, BY), (BX1, BY), (BX1, 0.0), (TX1, 0.0), (TX1, D)])
UP = Path.plan([(BX0, D), (BX0, 0.0), (TX1, 0.0), (TX1, D)])                                 # its set-back top floor
# the wing and the back: south side, pier, its return, bay, court side, the back's front, (hidden), rear
U = Path.plan([(WX0, D), (WX0, WYP), (WXP, WYP), (WXP, WY), (WX1, WY), (WX1, BACK), (TX0, BACK), (TX0, D)])
tS, tN = (lambda y: T.S(0, D - y)), (lambda y: T.S(6, y))
uS, uC = (lambda y: U.S(0, D - y)), (lambda y: U.S(4, y - WY))


# --- Pieces (the first few as in boulevard_blender.py and tides_blender.py) ----------------------------------------------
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
            f.tube("Enamel", [P(rr, t, d + (0.02 * (1 - rr / r) if d else -0.02 * (1 - rr / r))) for t in np.linspace(0, 2 * PI, 17)[:-1]], 0.009 if k == 0 else 0.0035, ink, 0.4, 3, True)
        for t in np.linspace(0, 2 * PI, 15)[:-1]:
            f.tube("Enamel", [P(r * 0.18, t, d + (0.017 if d else -0.017)), P(r, t, d)], 0.003, ink, 0.4, 3)
    for k in range(5):
        t = 2 * PI / 5 * k + 0.4
        q = [P(0.03, t, 0.055), P(r * 0.86, t, 0.045), P(r * 0.88, t + 0.55, 0.075), P(0.03, t + 0.9, 0.075)]
        for v in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
            f.poly("Enamel", v, (70, 72, 74), 0.4)
            f.poly("Enamel", [(u, z, d - 0.0015) for u, z, d in v], (70, 72, 74), 0.4, want=(0, 0, -1))
    f.tube("Enamel", [(r, zc, -0.10), (r, zc, 0.09)], 0.055, ink, 0.4, 9)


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
    fronds(at(1.0), 13, 2.15, 82, 4, 98, 0.60, 0.047, 17, [(112, 152, 58), (136, 172, 70), (98, 136, 52), (150, 180, 82)])


def panel(p, q, z0, z1, colour, kind="Stucco", alpha=0.12, back=False):
    """An upright sheet from plan point p to q, seen from its right-hand side (outside of a path p to q)."""
    d = V3(q[0] - p[0], q[1] - p[1], 0)
    n = V3(d[1], -d[0], 0)
    a = [(p[0], p[1], z0), (q[0], q[1], z0), (q[0], q[1], z1), (p[0], p[1], z1)]
    G.poly(kind, a, colour, alpha, want=n)
    if back:
        G.poly(kind, a, colour, alpha, want=-n)


def mass(x0, y0, x1, y1, z0, z1, colour=None, top=True, cap=0.0):
    """A plain rendered block, weathered; cap: a parapet that much higher round a flat roof."""
    P = Path.plan(rect(x0, y0, x1, y1))
    wall(P, 0, P.length, z0, z1, colour=colour, step=(1.4, 1.2), foot=False)
    if cap:
        deck(P.outline(-0.2), z1 - cap, dirty((206, 206, 202), 0.2))
        parapet(P, 0, P.length, z1 - cap, z1, 0.2)
    elif top:
        deck(P.outline(0), z1, dirty(colour or WHITE, 0.25))
    return P


def ell(cx, cz, rx, rz, a0, a1, n):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cz + rz * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def glyph(ch, w, h, t, e=0.0):
    """The hotel's own letters as outlines (anticlockwise; a hole after its outline), stroke t; e: drawn that much
    inside themselves."""
    x0, x1, z0, z1, s = e, w - e, e, h - e, t
    a = t - 2 * e                                                                   # what is left of a stroke
    m = h / 2
    if ch == "H":
        return [[[(x0, z0), (x0 + a, z0), (x0 + a, m - a / 2), (x1 - a, m - a / 2), (x1 - a, z0), (x1, z0), (x1, z1), (x1 - a, z1), (x1 - a, m + a / 2), (x0 + a, m + a / 2), (x0 + a, z1), (x0, z1)]]]
    if ch == "I":
        return [[rect(x0, z0, x1, z1)]]
    if ch == "T":
        c = w / 2
        return [[[(c - a / 2, z0), (c + a / 2, z0), (c + a / 2, z1 - a), (x1, z1 - a), (x1, z1), (x0, z1), (x0, z1 - a), (c - a / 2, z1 - a)]]]
    if ch == "L":
        return [[[(x0, z0), (x1, z0), (x1, z0 + a), (x0 + a, z0 + a), (x0 + a, z1), (x0, z1)]]]
    if ch == "V":
        c, b = w / 2, a * 1.12
        return [[[(c - b * 0.42, z0), (c + b * 0.42, z0), (x1, z1), (x1 - b, z1), (c, z0 + a * 1.5), (x0 + b, z1), (x0, z1)]]]
    if ch == "O":
        o = ell(w / 2, m, w / 2 - e, m - e, 0, 360, 32)[:-1]
        return [[o, ell(w / 2, m, w / 2 - s + e, m - s + e, 360, 0, 32)[:-1]]]
    if ch in "CE":
        lp = ell(x1, m, x1 - x0, m - e, 90, 270, 18) + ell(x1, m, w - s, m - s + e, 270, 90, 18)
        return [[lp]] + ([[rect(x0 + a * 0.98, m - a / 2, x1, m + a / 2)]] if ch == "E" else [])
    if ch == "R":                                                                   # a stem, a bowl that runs on into the leg
        q = 0.40 * h
        bowl = [(x0 + a + 0.018, z1 - a), (x0 + a + 0.018, z1)][::-1]
        r1, r0 = (z1 - q) / 2 + 0.0, (z1 - q) / 2 - a
        cz = q + r1
        xr = x1 - r1
        lp = [(x0 + a + 0.02, q), (xr, q)] + ell(xr, cz, r1, r1, -90, 90, 12)[1:] + [(x0 + a + 0.02, z1), (x0 + a + 0.02, z1 - a)] + ell(xr, cz, r0, r0, 90, -90, 12) + [(x0 + a + 0.02, q + a)]
        del bowl
        leg = [(x1 - a * 1.08, z0), (x1, z0), (xr + a * 0.55, q + 0.004), (xr - a * 0.55, q + 0.004)]
        return [[rect(x0, z0, x0 + a, z1)], [lp], [leg]]
    raise KeyError(ch)


def letter(f, u, z, ch, w, h, t, d0, d1, glow, face=(248, 247, 243), side=(98, 100, 104), back=False):
    """One letter on facet f from depth d0 out to d1: a white body, grey sides, its face lit by night."""
    for loops in glyph(ch, w, h, t):
        ls = [[(u + p[0], z + p[1]) for p in lp] for lp in loops]
        f.shape("Enamel", ls, d1, face, 0.4)
        f.shape("Enamel", ls, d1 - 0.0004, side, 0.45, back=d0)
        if back:
            g = Facet((f.at(f.L, 0, 0)[0], f.at(f.L, 0, 0)[1]), (f.at(0, 0, 0)[0], f.at(0, 0, 0)[1]))
            g.shape("Enamel", [[(f.L - p[0], p[1]) for p in lp][::-1] for lp in ls], -d0, side, 0.45)
    for loops in glyph(ch, w, h, t, 0.026):
        f.shape("Neon", [[(u + p[0], z + p[1]) for p in lp] for lp in loops], d1 + 0.004, glow, 0.5)


# --- Windows ------------------------------------------------------------------------------------------------------------------
def looks(n, every=6):
    """What hangs behind n panes: rooms of `every` panes, each with its curtains drawn to some way, lit or not."""
    out = []
    while len(out) < n:
        lit = RNG.random() < 0.36
        if not lit and RNG.random() < 0.74:                                    # by day most show pale sheers behind blue-green glass
            out += [None] * every
            continue
        kind = RNG.choice(("open", "half", "open", "half", "open", "drawn", "sheer"))
        a = {s: room(lit, s) for s in ("dark", "curtain", "blind")}
        k = RNG.randint(1, max(1, every // 2))
        for i in range(every):
            s = {"drawn": "curtain", "open": "curtain" if i in (0, every - 1) else "dark", "half": "curtain" if i < k or i >= every - k // 2 else "dark", "sheer": "curtain", "blind": "blind"}[kind]
            out.append((a[s], (146, 178, 178) if s != "dark" else (112, 150, 156)))
    return out[:n]


def ribbon(path, s0, s1, z0, z1, widths, depth=0.10, frame=FRAME, bar=0.040, every=6, low=None, split=0.0):
    """A run of steel windows round the corners of the path: panes of the given widths (repeated), white bars.
    split: a top light that high over the others."""
    h = (s0, s1, z0, z1)
    reveal(path, h, depth)
    for f in facets(path, s0, s1, depth):
        c = tone(frame, 0.01, 0.003)
        cuts, k = [0.0], 0
        while cuts[-1] < f.L - 0.05:
            cuts.append(cuts[-1] + widths[k % len(widths)])
            k += 1
        cuts = [q * f.L / cuts[-1] for q in cuts]
        for z, w in ((z0, 0.045), (z1 - 0.04, 0.04)):
            f.box("Enamel", 0, f.L, z, z + w, 0, 0.055, c, 0.4, "oTB")
        a0, a1 = z0 + 0.045, z1 - 0.04
        for i, q in enumerate(cuts):
            w = bar if 0 < i < len(cuts) - 1 else bar * 0.8
            q = min(max(q, w / 2), f.L - w / 2)
            f.box("Enamel", q - w / 2, q + w / 2, a0, a1, 0, 0.05 if i % 3 else 0.062, c, 0.4, "olr")
        if split:
            f.box("Enamel", 0, f.L, a1 - split - 0.03, a1 - split, 0, 0.045, c, 0.4, "oTB")
        for (a, b), look in zip(zip(cuts[:-1], cuts[1:]), looks(len(cuts) - 1, every)):
            if look:
                pane(f, a + 0.01, b - 0.01, a0, a1, 0.012, *look, 0.006)
                continue
            c0, n = tone((158, 184, 187), 0.07, 0.02), 4
            for k in range(n):
                p, q = a + 0.01 + (b - a - 0.02) * k / n, a + 0.01 + (b - a - 0.02) * (k + 1) / n
                e = RNG.uniform(0.84, 1.10)
                f.poly("Enamel", [(p, a0, 0.012), (q, a0, 0.012), (q, a1, 0.012), (p, a1, 0.012)], [c0 * e * 0.80, c0 * e * 0.86, c0 * e * 1.10, c0 * e * 1.04], 0.07)


def bars(f, u0, u1, z0, z1, cols, d=0.0, frame=FRAME, lit=None, style=None, rows=1, w=0.05, t=0.055):
    """Tall glazing: cols shares, equal rows, one room behind it with its curtain to one side."""
    lit = RNG.random() < 0.38 if lit is None else lit
    c = tone(frame, 0.012, 0.003)
    frame_(f, u0, u1, z0, z1, d, w, t, c)
    tot, u = sum(cols), u0 + w
    a = {s: room(lit, s) for s in ("dark", "curtain", "blind")}
    side = RNG.choice((0, len(cols) - 1, -1))
    for k, q in enumerate(cols):
        e = u + (u1 - u0 - 2 * w) * q / tot
        s = style or ("curtain" if k == side or RNG.random() < 0.18 else "dark")
        for r in range(rows):
            p0, p1 = z0 + w + (z1 - z0 - 2 * w) * r / rows, z0 + w + (z1 - z0 - 2 * w) * (r + 1) / rows
            pane(f, u, e, p0, p1, d + 0.012, a[s], (112, 142, 142) if s != "dark" else (86, 106, 108), 0.006)
            if r:
                f.box("Enamel", u, e, p0 - 0.018, p0 + 0.018, d, d + 0.045, c, 0.4, "oTB")
        if k:
            f.box("Enamel", u - 0.022, u + 0.022, z0 + w, z1 - w, d, d + 0.05, c, 0.4, "olr")
        u = e


def punched(path, h, small=False, depth=0.12):
    """The sides' windows: two or three sashes in a white frame, or a small one."""
    reveal(path, h, depth)
    f = path.facet(h[0], h[1], -depth)
    if small:
        bars(f, 0, f.L, h[2], h[3], (1,), rows=2, w=0.045)
    else:
        bars(f, 0, f.L, h[2], h[3], RNG.choice(((1, 1.1, 1), (1, 1), (1, 1.1, 1))), rows=1, w=0.045)
        if RNG.random() < 0.8:
            f.box("Enamel", 0.05, f.L - 0.05, h[2] + (h[3] - h[2]) * 0.30, h[2] + (h[3] - h[2]) * 0.30 + 0.035, 0, 0.05, tone(FRAME, 0.01), 0.4, "oTB")
    sill(path, h[0], h[1], h[2], 0.04, 0.05, 0.08, WHITE, 0.03)


# --- The tower ---------------------------------------------------------------------------------------------------------------------
def tower():
    sh = []                                                                          # south side's holes
    for i, (z0, z1) in enumerate(M.SOUTH_Z):
        for y0, y1, small in M.SOUTH:
            if i == 6 and y0 > 18.3:                                                           # (lower there)
                continue
            q0, q1 = (z1 - 0.95, z1) if small else (z0, z1)
            sh.append((tS(y1), tS(y0), q0, q1, small))
    holes = [q[:4] for q in sh]
    split = D - 18.3
    wall(T, 0, T.S(0, split), 0, 24.95, holes, step=(1.4, 1.1), foot=False, dirt=1.4)
    wall(T, T.S(0, split), T.S(0, D - PY) - 0.0, 0, 27.2, holes, step=(1.1, 0.9), foot=False, dirt=1.4)
    for a, b, z0, z1, small in sh:
        punched(T, (a, b, z0, z1), small)
    for k, z in enumerate(M.SOUTH_LEDGE):
        end = 36.7 if k < 6 else 18.2
        ledge(T, tS(end), tS(2.55), z - 0.26, z, 0.46)
    # the pylon: three grooves up its front, a grey pier under the canopy
    p = lambda x: T.S(1, x - TX0)  # noqa: E731
    g = [(p(a), p(b), 4.05, 26.95) for a, b in M.PYLON["grooves"]]
    wall(T, T.S(1, 0), T.S(2, 0.03), 3.70, M.PYLON["top"], g, foot=False)
    for a, b, z0, z1 in g:
        reveal(T, (a, b, z0, z1), 0.085, (196, 197, 198))
        strip(T, a, b, z0, z1, -0.085, "Stucco", GREY, 0.14)
    wall(T, T.S(1, 0), T.S(2, 0.03), 0.0, 3.80, colour=(158, 158, 157))
    strip(T, tS(1.9), T.S(1, 0), 0.0, 3.80, 0.004, "Stucco", (158, 158, 157), 0.14)
    zt = M.PYLON["top"]
    panel((BX0, PY + 0.03), (BX0, 2.5), 3.9, zt, WHITE)
    panel((BX0, PY + 0.03), (BX0, 2.12), 0.0, 3.9, (158, 158, 157))
    G.poly("Stucco", [(TX0 - 0.004, PY + 0.012, 0), (TX0 + 0.02, PY + 0.012, 0), (TX0 + 0.02, PY + 0.012, 3.8), (TX0 - 0.004, PY + 0.012, 3.8)], (158, 158, 157), 0.14, want=(0, -1, 0))
    panel((BX0, 2.5), (TX0, 2.5), 24.6, zt, WHITE)
    G.poly("Stucco", [(TX0, PY, zt), (BX0, PY, zt), (BX0, 2.5, zt), (TX0, 2.5, zt)], dirty(WHITE, 0.25), 0.2, want=Z)
    panel((TX0, 2.5), (TX0, PY), 27.18, zt, WHITE)
    for y in (1.21, 0.70, 0.22):
        rbox("Stucco", (TX0 - 0.0, y - 0.05, zt - 0.01), (BX0, y + 0.05, zt + 0.13), WHITE, 0.14, 0.02)
    # the bay: ribbons between spandrels, two leftmost panes to the corner
    b0, b1 = T.S(3, 0.05), T.S(4, 0.60)
    rb = [(b0, b1, z0, z1) for z0, z1 in M.BAND]
    low = (T.S(3, 0.05), T.S(3, BX1 - BX0 - 0.13), *M.LOW)
    wall(T, T.S(3, 0), T.S(5, 0), 3.70, 22.0, rb + [low], step=(0.6, 0.6), foot=False)
    for h in rb:
        ribbon(T, *h, (0.4995,), 0.10, every=6)
    ribbon(T, *low, (0.98,), 0.08, every=9)
    for (z0, z1) in M.EYEBROW:
        prismed([(BX0, 0.03), (BX0, M.EYEBROW_Y), (M.EYEBROW_X, M.EYEBROW_Y, 0.47), (M.EYEBROW_X, 0.03)], z0, z1, WHITE, e=0.014)
        for x0, x1 in ((33.4, 36.2), (36.3, 39.1), (39.2, 42.0)):                                    # the light strips that lie on them
            box("Enamel", (x0, -1.06, z1), (x1, -0.99, z1 + 0.035), (206, 206, 202), 0.5, "xXyYZ")
            G.poly("Neon", [(x0, -1.05, z1 + 0.036), (x1, -1.05, z1 + 0.036), (x1, -1.0, z1 + 0.036), (x0, -1.0, z1 + 0.036)], M.AMBER, 0.5, want=Z)
    # the plain strip with its discs
    wall(T, T.S(5, 0), T.S(6, 0), 3.70, 22.0, foot=False)
    f = Facet((BX1, 0.0), (TX1, 0.0))
    r = M.RINGS
    for z in r["z"]:
        u = r["x"] - BX1
        f.shape("Enamel", [ell(u, z, r["r"], r["r"], 0, 360, 36)[:-1], ell(u, z, r["r"] - 0.075, r["r"] - 0.075, 360, 0, 36)[:-1]], 0.10, (246, 246, 244), 0.35, back=0.0)
        f.shape("Enamel", [ell(u, z, r["r"] - 0.075, r["r"] - 0.075, 0, 360, 30)[:-1]], 0.020, (222, 224, 224), 0.35)
        f.shape("Enamel", [ell(u, z, 0.20, 0.20, 0, 360, 24)[:-1]], 0.065, (244, 244, 242), 0.35, back=0.02)
        f.shape("Neon", [ell(u, z, 0.165, 0.165, 0, 360, 24)[:-1]], 0.068, (255, 246, 232), 0.5)
    # north side
    nh = []
    for i, (z0, z1) in enumerate(M.NORTH_Z):
        for y0, y1, small in M.NORTH:
            nh.append((tN(y0), tN(y1), z1 - 0.72 if small else z0, z1, small))
        for y0, y1 in M.NORTH_SMALL[:1 if i == 0 else 3]:
            nh.append((tN(y0), tN(y1), z1 - 0.88, z1 + 0.10, 1))
    for y0, y1 in ((12.58, 14.33), (16.00, 17.74)):
        nh.append((tN(y0), tN(y1), 24.40, 24.97, 0))
    nh.append((tN(11.13), tN(11.62), 24.42, 24.96, 1))
    for y0, y1 in M.NORTH_SMALL:
        nh.append((tN(y0), tN(y1), 24.14, 25.12, 1))
    nh += [(tN(y0), tN(y1), 1.5, 3.1, 0) for y0, y1 in ((29.79, 31.58), (33.95, 35.72))]
    holes = [q[:4] for q in nh]
    for y0, y1, z in ((0.0, 2.3, 25.2), (2.3, 6.4, 26.65), (6.4, 10.9, 28.38), (10.9, 18.6, 27.25), (18.6, D, 25.65)):
        wall(T, T.S(6, y0), T.S(6, y1), 0, z, holes, step=(1.3, 1.0), foot=y0 > 26, dirt=1.4)
    for a, b, z0, z1, small in nh:
        punched(T, (a, b, z0, z1), small)
    for z in M.NORTH_LEDGE:
        ledge(T, tN(10.64), tN(35.9), z - 0.24, z, 0.44)
    ledge(T, tN(10.64), tN(18.5), 25.12, 25.36, 0.44)
    # floor 8, set back behind the bay, under its roof slab
    x = lambda q: UP.S(1, q - BX0)  # noqa: E731
    top = [(x(a), x(b), *M.TOP_FLOOR["z"]) for a, b in M.TOP_FLOOR["x"]]
    wall(UP, UP.S(1, 0), UP.S(1, W - BX0) + 0.02, 21.95, 25.2, top, foot=False)
    for h in top:
        window(UP, h, fixed, 0.10, cols=2, rows=1)
    s = M.ROOF_SLAB
    prismed([(BX0, 2.3), (BX0, s["y"]), (s["x1"], s["y"], 0.50), (s["x1"], 2.3)], *s["z"], WHITE, e=0.02)
    # rear
    r_ = []
    for z0, z1 in M.NORTH_Z + [(23.2, 24.45)]:
        for a, b in ((1.4, 3.1), (5.0, 6.7), (9.0, 10.7)):
            r_.append((T.S(7, a), T.S(7, b), z0, z1, 0))
        r_.append((T.S(7, 7.6), T.S(7, 8.1), z1 - 0.8, z1, 1))
    r_.append((T.S(7, 7.4), T.S(7, 8.4), 0.05, 2.2, 2))
    wall(T, T.S(7, 0), T.length, 0, 25.0, [q[:4] for q in r_], step=(1.7, 1.3), dirt=1.5)
    for a, b, z0, z1, small in r_:
        if small == 2:
            steel_door(T, (a, b, z0, z1))
        else:
            punched(T, (a, b, z0, z1), small)
    tower_top()


def steel_door(path, h, colour=(204, 206, 204)):
    reveal(path, h, 0.10)
    f = path.facet(h[0], h[1], -0.10)
    frame_(f, 0, f.L, h[2], h[3], 0.0, 0.05, 0.06, colour, 0.5)
    f.quad("Enamel", 0.05, f.L - 0.05, h[2], h[3] - 0.05, 0.004, tone(colour, 0.03), 0.5)
    f.box("Enamel", f.L - 0.17, f.L - 0.13, h[2] + 0.9, h[2] + 1.05, 0.004, 0.05, STEEL, 0.3)


def tower_top():
    """Roofs, parapets, lift house, stacks. Outlines seen from the street; what lies between is a guess."""
    zr = 24.55
    tar = (204, 204, 200)
    zf, ym = 25.22, 18.45                                                        # over the top floor; lower behind it
    G.poly("Stucco", [(TX0, ym, zr), (TX1, ym, zr), (TX1, D, zr), (TX0, D, zr)], dirty(tar, 0.15), 0.3, want=Z)
    G.poly("Stucco", [(TX0, 0.0, zf), (TX1, 0.0, zf), (TX1, ym, zf), (TX0, ym, zf)], dirty(tar, 0.15), 0.3, want=Z)
    panel((TX1, ym), (TX0, ym), zr, zf, WHITE)
    x = 37.2
    # the south block, behind its parapet; the north blocks step up to the lift house and down again
    for x0, y0, x1, y1, z in ((x, 2.3, TX1, 6.4, 26.65), (x + 1.2, 6.4, TX1, 10.9, 28.38), (x, 10.9, TX1, 18.6, 27.25)):
        panel((x0, y1), (x0, y0), zr, z, WHITE)
        panel((x0, y0), (x1, y0), zr, z, WHITE)
        panel((x1, y1), (x0, y1), zr, z, WHITE)
        G.poly("Stucco", [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], dirty(tar, 0.2), 0.3, want=Z)
        for a, b in (((x0, y1), (x0, y0)), ((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1))):
            beam((*a, z + 0.03), (*b, z + 0.03), 0.22, 0.08, WHITE, "Stucco", 0.15)
    z = 27.2
    panel((TX0 + 0.25, 2.5), (TX0 + 0.25, 18.3), zr, z, WHITE)
    panel((TX0 + 0.25, 18.3), (TX0, 18.3), zr, z, WHITE)
    beam((TX0 + 0.125, 2.5, z + 0.03), (TX0 + 0.125, 18.3, z + 0.03), 0.30, 0.08, WHITE, "Stucco", 0.15)
    panel((TX0 + 0.22, 18.3), (TX0 + 0.22, D), zr, 24.95, WHITE)
    beam((TX0 + 0.11, 18.3, 24.98), (TX0 + 0.11, D, 24.98), 0.28, 0.08, WHITE, "Stucco", 0.15)
    panel((TX1 - 0.22, D), (TX1 - 0.22, 18.6), zr, 25.65, WHITE)
    beam((TX1 - 0.11, 18.6, 25.68), (TX1 - 0.11, D, 25.68), 0.28, 0.08, WHITE, "Stucco", 0.15)
    panel((TX0, D - 0.22), (TX1, D - 0.22), zr, 25.0, WHITE)
    panel((TX1, D), (TX1 - 0.22, D), 25.0, 25.65, WHITE)
    beam((TX0, D - 0.11, 25.03), (TX1, D - 0.11, 25.03), 0.28, 0.08, WHITE, "Stucco", 0.15)
    G.poly("Stucco", [(BX0, 0.0, 25.695), (TX1, 0.0, 25.695), (TX1, 2.3, 25.695), (BX0, 2.3, 25.695)], tar, 0.3, want=Z)
    mass(31.95, 29.6, 33.25, 32.1, zr, 29.35)
    mass(42.35, 35.87, TX1 + 0.02, 37.40, zr, 28.6)
    mass(38.3, 33.2, 42.0, 38.0, zr, 27.7)
    for a, b, c, d, zz in ((31.95, 29.6, 33.25, 32.1, 29.35), (42.35, 35.87, TX1 + 0.02, 37.4, 28.6)):
        rbox("Stucco", (a - 0.08, b - 0.08, zz), (c + 0.08, d + 0.08, zz + 0.12), WHITE, 0.15, 0.02, True)
    for xx, y in ((34.2, 20.4), (34.2, 23.6), (38.2, 21.2), (38.2, 24.8), (34.4, 34.6)):
        rooftop(xx, y, zr, 1.9, 1.2, 1.2)
    for xx, y in ((33.0, 5.0), (33.2, 8.4), (33.0, 12.0), (34.6, 15.4)):
        rooftop(xx, y, zf, 1.4, 1.0, 1.0)
    for k in range(5):
        tube("Enamel", [(36.4, 20.0 + 3.6 * k, zr), (36.4, 20.0 + 3.6 * k, zr + 0.7)], 0.06, (190, 190, 186), 0.5, 8)
    tube("Enamel", [(35.6, 19.4, zr + 0.18), (35.6, 36.0, zr + 0.18)], 0.09, (200, 200, 196), 0.5, 8)
    tube("Enamel", [(43.0, 10.98, 28.38), (43.0, 10.98, 31.6)], [0.05, 0.02], (188, 190, 190), 0.4, 6)
    for zz in (30.2, 30.8, 31.3):
        tube("Enamel", [(42.6, 10.98, zz), (43.4, 10.98, zz)], 0.012, (188, 190, 190), 0.4, 4)


def name():
    """HOTEL VICTOR on the canopy's edge, VICTOR down the pylon and on the north side."""
    q = M.LETTERS
    f = Facet((BX0, q["y0"]), (W, q["y0"]))
    for ch, a, b in q["x"]:
        letter(f, a - BX0, q["z"], ch, b - a, q["h"], 0.150, 0.0, q["y0"] - q["y1"], M.LETTER_GLOW, back=True)
        for u in (a + 0.12, b - 0.12):
            box("Enamel", (u - 0.012, -2.02, 3.98), (u + 0.012, -1.97, q["z"] + 0.02), (150, 150, 150), 0.4, "xXyY")
    for x, (yc, zs), way in ((TX0, M.SIDE_NAME["south"], -1), (W, M.SIDE_NAME["north"], 1)):
        for ch, z in zip("VICTOR", zs):
            w, h = (0.17 if ch == "I" else 0.62), 0.86
            f = Facet((x, yc - way * w / 2), (x, yc + way * w / 2))
            letter(f, 0.0, z - h / 2, ch, w, h, 0.150, 0.05, 0.16, M.LETTER_GLOW)
            for zz in (z - h / 4, z + h / 4):
                f.box("Enamel", w / 2 - 0.02, w / 2 + 0.02, zz - 0.02, zz + 0.02, 0, 0.055, (150, 150, 150), 0.4, "lrTB")


# --- The south wing and the back ---------------------------------------------------------------------------------------------------
def boards(path, s0, s1, z0, z1, n=None):
    """Lapped boards: each one's foot stands proud of the one below, with a shadow line drawn under it
    (the 3 cm lips alone break into specks in the game)."""
    n = n or round((z1 - z0) / 0.185)
    h = (z1 - z0) / n
    for i, a, b in path.spans(s0, s1, flat=1.6):
        for k in range(n):
            z = z0 + h * k
            ca, cb = (dirty(WHITE, 0.03 + 0.12 * streak(s * 1.3 + 3)) for s in (a, b))
            m, dm = z + h - 0.026, 0.010 + 0.020 * 0.026 / h
            G.poly("Stucco", [path.P(a, z, 0.030, i), path.P(b, z, 0.030, i), path.P(b, m, dm, i), path.P(a, m, dm, i)], [ca, cb, cb, ca], 0.12, want=path.N((a + b) / 2, i))
            G.poly("Stucco", [path.P(a, m, dm, i), path.P(b, m, dm, i), path.P(b, z + h, 0.010, i), path.P(a, z + h, 0.010, i)], dirty(WHITE, 0.62), 0.2, want=path.N((a + b) / 2, i))
            G.poly("Stucco", [path.P(a, z, 0.0, i), path.P(b, z, 0.0, i), path.P(b, z, 0.030, i), path.P(a, z, 0.030, i)], dirty(WHITE, 0.25), 0.12, want=-Z)
    end_s(path, s1, z0, z1, 0, 0.02, "Stucco", WHITE, 0.12, False)
    end_s(path, s0, z0, z1, 0, 0.02, "Stucco", WHITE, 0.12, True)


BAYS = ((2.70, 6.45), (7.00, 10.95), (11.75, 15.45), (16.20, 19.95), (20.70, 24.70))                       # the rooms along the court, y
BACKS = ((12.35, 16.55), (17.45, 21.65), (22.05, 26.25), (26.9, 30.7))                                       # and across its end, x


def wing():
    wz, lz = M.WING_Z, M.WING_LEDGE
    top, ptop = M.WING["top"], M.WING["pier_top"]
    zr = 16.20
    # south side
    sh = []
    for i, (z0, z1) in enumerate(wz):
        sh.append((uS(3.7), uS(0.45), z0, z1, 3))
        for y0, y1, small in ((6.2, 8.2, 0), (10.6, 12.6, 0), (14.2, 14.8, 1), (16.4, 18.4, 0), (21.0, 23.0, 0), (25.0, 25.6, 1), (27.6, 29.6, 0), (33.0, 35.0, 0)):
            sh.append((uS(y1), uS(y0), z0 + (0.25 if small else 0), z1, small))
    wall(U, 0, U.S(1, 0), 0, zr + 0.75, [q[:4] for q in sh], step=(1.5, 1.2), dirt=1.4)
    for a, b, z0, z1, small in sh:
        if small == 3:
            ribbon(U, a, b, z0, z1, (0.45, 0.95), every=4)
        else:
            punched(U, (a, b, z0, z1), small)
    for z0, z1 in lz:
        ledge(U, uS(4.2), uS(0.25), z0 + 0.04, z1, 0.62, round_l=False, round_r=False)
    # the pier, plain
    wall(U, U.S(1, 0), U.S(2, 0) + 0.02, 0, ptop)
    wall(U, U.S(2, 0), U.S(3, 0), 0, top)
    panel((WX0, 3.0), (WX0, WYP), zr + 0.7, ptop, WHITE)
    panel((WXP, WYP), (WXP, 3.0), top - 0.9, ptop, WHITE)
    panel((WXP, 3.0), (WX0, 3.0), zr, ptop, WHITE)
    G.poly("Stucco", [(WX0, WYP, ptop), (WXP, WYP, ptop), (WXP, 3.0, ptop), (WX0, 3.0, ptop)], dirty(WHITE, 0.25), 0.2, want=Z)
    # the bay: ribbons that turn the corner into the court, boards between them
    a, b, e = U.S(3, 0.05), uC(1.61), uC(2.55)
    f0 = U.S(3, 0)
    rb = [(a, b, z0, z1) for z0, z1 in wz]
    court = []
    for i, (z0, z1) in enumerate(lz[:3]):                                                       # floors 3 to 5: doors on to the balconies
        court += [(uC(p), uC(q), z1 + 0.02, wz[i + 1][1] - 0.02) for p, q in BAYS]
    court += [(uC(p), uC(q), M.COURT["deck"] + 0.12, 6.62) for p, q in ((2.45, 3.15), (3.65, 5.6), (7.4, 9.0), (10.4, 12.8), (14.0, 14.8), (15.4, 17.9), (20.8, 23.0))]
    ground = [(U.S(3, 0.03), uC(1.9), 0.76, 3.34)]
    wall(U, f0, uC(BACK), 0, top - 0.6, rb + court + ground, step=(1.1, 1.0), foot=False)
    wall(U, f0, uC(3.0), top - 0.6, top)
    panel((WX1, 3.0), (WXP, 3.0), zr, top, WHITE)
    G.poly("Stucco", [(WXP, WY, top), (WX1, WY, top), (WX1, 3.0, top), (WXP, 3.0, top)], dirty(WHITE, 0.25), 0.2, want=Z)
    for h in rb:
        ribbon(U, *h, (0.44, 0.95), 0.09, every=4)
    for z0, z1 in ((3.98, wz[0][0] - 0.03), (lz[0][1], wz[1][0] - 0.03), (lz[1][1], wz[2][0] - 0.03), (lz[2][1], wz[3][0] - 0.03)):
        boards(U, f0, e, z0, z1)
    for k, h in enumerate(court):
        reveal(U, h, 0.10)
        f = U.facet(h[0], h[1], -0.10)
        if h[1] - h[0] < 1.0:
            bars(f, 0, f.L, h[2], h[3], (1,), frame=(196, 208, 206), style="dark", w=0.09)
        else:
            bars(f, 0, f.L, h[2], h[3], (1, 1.15, 1.15, 1) if f.L > 2.6 else (1, 1.2, 1), rows=1)
            f.box("Enamel", 0.05, f.L - 0.05, h[3] - 0.42, h[3] - 0.38, 0, 0.05, tone(FRAME, 0.01), 0.4, "oTB")
    # the back's front, looking over the pool
    bx = lambda x: U.S(5, x - WX1)  # noqa: E731
    bh = [(bx(p), bx(q), z1 + 0.02, wz[i + 1][1] - 0.02) for i, (z0, z1) in enumerate(lz[:3]) for p, q in BACKS]
    bh += [(bx(p), bx(q), M.COURT["deck"] + 0.12, 6.62) for p, q in BACKS]
    wall(U, U.S(5, 0), U.S(6, 0), 0, top - 0.6, bh, step=(1.4, 1.2), foot=False)
    for h in bh:
        reveal(U, h, 0.10)
        f = U.facet(h[0], h[1], -0.10)
        bars(f, 0, f.L, h[2], h[3], (1, 1.15, 1.15, 1))
        f.box("Enamel", 0.05, f.L - 0.05, h[3] - 0.42, h[3] - 0.38, 0, 0.05, tone(FRAME, 0.01), 0.4, "oTB")
    # ledges that run on as the balconies' floors; the roof's thick edge
    lx, ly = M.WING["ledge_x"], M.WING["ledge_y"]
    line = [(lx, WYP + 0.03), (lx, ly), (OUT, ly), (OUT, EDGE), (TX0, EDGE), (TX0, BACK + 0.05), (WX1 - 0.05, BACK + 0.05), (WX1 - 0.05, WYP + 0.03)]
    for k, (z0, z1) in enumerate(lz):
        prismed(line, z0, z1, WHITE, e=0.014)
        x0, x1 = 4.3, 10.3
        for p, q in ((x0, 6.25), (6.32, 8.27), (8.34, x1)):
            box("Enamel", (p, -1.20, z1), (q, -1.13, z1 + 0.035), (206, 206, 202), 0.5, "xXyYZ")
            G.poly("Neon", [(p, -1.19, z1 + 0.036), (q, -1.19, z1 + 0.036), (q, -1.14, z1 + 0.036), (p, -1.14, z1 + 0.036)], M.AMBER, 0.5, want=Z)
        if k < 3:
            balcony(z1)
    prismed([(WX1 - 0.02, 1.7), (OUT, 1.7), (OUT, EDGE), (TX0, EDGE), (TX0, BACK + 0.05), (WX1 - 0.02, BACK + 0.05)], lz[3][1] - 0.02, zr + 0.18, WHITE, e=0.02)
    # rear
    r_ = []
    for z0, z1 in wz:
        for u in (1.6, 6.2, 10.8, 15.4, 20.0, 24.6, 27.6):
            r_.append((U.S(7, u), U.S(7, u + 1.75), z0, z1, 0))
        for u in (4.3, 13.6, 22.9):
            r_.append((U.S(7, u), U.S(7, u + 0.5), z0 + 0.3, z1, 1))
    r_ += [(U.S(7, u), U.S(7, u + 1.0), 0.05, 2.2, 2) for u in (3.0, 12.4, 25.0)] + [(U.S(7, 17.0), U.S(7, 20.2), 0.05, 2.9, 3)]
    wall(U, U.S(7, 0), U.length, 0, zr + 0.75, [q[:4] for q in r_], step=(1.7, 1.3), dirt=1.5)
    for a, b, z0, z1, small in r_:
        if small == 2:
            steel_door(U, (a, b, z0, z1))
        elif small == 3:
            reveal(U, (a, b, z0, z1), 0.15)
            f = U.facet(a, b, -0.15)
            for k in range(24):
                z = z0 + (z1 - z0) * k / 24
                f.box("Enamel", 0, f.L, z + 0.006, z + (z1 - z0) / 24, 0, 0.02, tone((190, 192, 190), 0.02), 0.5, "oTB")
        else:
            punched(U, (a, b, z0, z1), small)
    wing_top(zr)


def balcony(z):
    """Rails, and what stands behind them."""
    pale = (214, 216, 214)
    x, y = OUT - 0.06, EDGE + 0.06
    railing([(WX1 + 0.05, 2.62), (x, 2.62), (x, y), (TX0 - 0.05, y)], z, 0.95, pale, "pipes", 1.9, 0.013)
    for yy in (6.72, 11.35, 15.82, 20.32):                                                             # screens between the rooms
        box("Stucco", (WX1, yy - 0.05, z), (WX1 + 0.75, yy + 0.05, z + 1.75), WHITE, 0.14, "XyYZ")
    for y0, y1 in BAYS:
        for q in ((y0 + y1) / 2 - 0.75, (y0 + y1) / 2 + 0.55):
            if RNG.random() < 0.8:
                chair(WX1 + 0.62, q, RNG.uniform(-0.5, 0.5), z, (176, 128, 80), (212, 164, 112), "cafe")
    for x0, x1 in BACKS:
        if RNG.random() < 0.8:
            chair((x0 + x1) / 2 - 0.6, BACK - 0.7, -PI / 2 + RNG.uniform(-0.4, 0.4), z, (176, 128, 80), (212, 164, 112), "cafe")


def wing_top(zr):
    tar = (214, 214, 210)
    zt = zr + 0.75
    G.poly("Stucco", [(WX0, 0.0, zr), (WX1 + 0.0, 0.0, zr), (WX1, D, zr), (WX0, D, zr)], tar, 0.3, want=Z)
    G.poly("Stucco", [(WX1, BACK, zr), (TX0, BACK, zr), (TX0, D, zr), (WX1, D, zr)], tar, 0.3, want=Z)
    for a, b in (((WX0 + 0.2, 3.0), (WX0 + 0.2, D)), ((WX0, D - 0.2), (TX0, D - 0.2))):
        panel(a, b, zr, zt, WHITE)
    ct = M.WING["top"] - 0.6                                                                    # the court's walls, from the roof
    panel((TX0, BACK + 0.2), (WX1 - 0.2, BACK + 0.2), zr, ct, WHITE)
    panel((WX1 - 0.2, BACK + 0.2), (WX1 - 0.2, 3.0), zr, ct, WHITE)
    G.poly("Stucco", [(WX1 - 0.2, BACK, ct), (TX0, BACK, ct), (TX0, BACK + 0.2, ct), (WX1 - 0.2, BACK + 0.2, ct)], WHITE, 0.2, want=Z)
    G.poly("Stucco", [(WX1 - 0.2, 3.0, ct), (WX1, 3.0, ct), (WX1, BACK, ct), (WX1 - 0.2, BACK, ct)], WHITE, 0.2, want=Z)
    beam((WX0 + 0.1, 3.0, zt + 0.02), (WX0 + 0.1, D, zt + 0.02), 0.26, 0.07, WHITE, "Stucco", 0.15)
    beam((WX0, D - 0.1, zt + 0.02), (TX0, D - 0.1, zt + 0.02), 0.26, 0.07, WHITE, "Stucco", 0.15)
    # the ribbed white block over the corridor and the stair house at the corner
    x0, x1, y0, y1, z1 = 7.3, 10.25, 15.6, 24.6, 18.45
    P = mass(x0, y0, x1, y1, zr, z1)
    for k in range(19):
        y = y0 + 0.4 + (y1 - y0 - 0.8) * k / 18
        box("Stucco", (x1, y - 0.055, zr), (x1 + 0.10, y + 0.055, z1 + 0.03), WHITE, 0.13, "XyYZ")
    del P
    mass(6.6, 13.9, 10.2, 15.6, zr, 18.75)
    mass(7.6, 24.6, 11.2, 27.6, zr, 19.45)
    mass(24.0, 30.5, 27.5, 34.0, zr, 18.6)
    for k in range(5):                                                                           # round-fan units in two rows (satellite)
        for x in (3.4, 5.1):
            y = 8.0 + 1.75 * k + (14.5 if x > 4 else 14.5)
            rbox("Enamel", (x, y, zr + 0.12), (x + 0.95, y + 0.95, zr + 1.05), (206, 208, 206), 0.5, 0.02)
            lathe("Enamel", (x + 0.475, y + 0.475), [(0.38, zr + 1.05), (0.38, zr + 1.10), (0.34, zr + 1.10), (0.0, zr + 1.07)], (70, 72, 74), 0.5, 16)
    for x, y in ((14.0, 33.5), (17.5, 33.5), (20.6, 35.2), (3.2, 5.4)):
        rooftop(x, y, zr, 1.9, 1.2, 1.2)
    tube("Enamel", [(2.6, 6.5, zr + 0.2), (2.6, 30.0, zr + 0.2), (22.0, 31.6, zr + 0.2)], 0.07, (196, 198, 196), 0.5, 6)
    f = Facet((WXP, WY), (WX1, WY))
    for x in (5.67, 8.79):                                                                        # the two floodlights on the bay
        tube("Enamel", [(x, -0.5, 17.14), (x, -0.62, 17.45)], 0.03, (170, 172, 172), 0.4, 6)
        beam((x, -0.62, 17.52), (x, -1.02, 17.72), 0.42, 0.30, (206, 208, 206), alpha=0.4, side=(1, 0, 0))
        G.poly("Enamel", [(x - 0.18, -1.025, 17.60), (x + 0.18, -1.025, 17.60), (x + 0.18, -1.025, 17.85), (x - 0.18, -1.025, 17.85)], (120, 128, 130), 0.1, want=(0, -1, 0.3))
    del f


# --- The ground floor under the wing -----------------------------------------------------------------------------------------------
def pizza():
    """Forno No 9: glass to the corner, blinds, a grey fascia with its name under the long thin canopy."""
    for (a, b, cols), sd in ((((WXP + 0.03, WY + 0.05), (WX1, WY + 0.05), (1.0, 1.25, 1.25, 1.25, 1.25, 1.0)), 0), (((WX1 - 0.05, WY), (WX1 - 0.05, 1.9), (1, 1.1, 1)), 1)):
        f = Facet(a, b)
        z0, z1 = 0.76, 3.34
        f.quad("Stucco", 0, f.L, 0.0, z0, 0.05, dirty(WHITE, 0.15), 0.14)
        f.box("Stucco", 0, f.L, z0 - 0.06, z0, 0.0, 0.10, WHITE, 0.14, "oTB")
        frame_(f, 0, f.L, z0, z1, 0, 0.06, 0.07, FRAME)
        u, tot = 0.06, sum(cols)
        for k, q in enumerate(cols):
            e = u + (f.L - 0.12) * q / tot
            if k:
                f.box("Enamel", u - 0.035, u + 0.035, z0 + 0.06, z1 - 0.06, 0, 0.065, FRAME, 0.4, "olr")
            zb = z0 + 0.06 + (1.45 if k % 3 else 1.1)
            pane(f, u, e, zb, z1 - 0.06, 0.012, room(True, "curtain"), (196, 222, 206), 0.005)
            m = 22
            for j in range(m):                                                             # pale green blinds behind the glass
                p0, p1 = z0 + 0.06 + (zb - z0 - 0.06) * j / m, z0 + 0.06 + (zb - z0 - 0.06) * (j + 1) / m
                c = tone((190, 226, 204), 0.02)
                f.poly("Enamel", [(u, p0, 0.013), (e, p0, 0.013), (e, p1, 0.013), (u, p1, 0.013)], [c * 0.80, c * 0.80, c * 1.03, c * 1.03], 0.10)
            u = e
        f.box("Enamel", 0, f.L, 3.34, 3.80, 0.0, 0.10, (164, 164, 162), 0.5, "olrTB")
    f = Facet((WXP, WY - 0.05), (WX1, WY - 0.05))
    sign("ITALIAN PIZZA & SUBS", f.place(5.62 - WXP, 3.43, 0.0), 0.27, 3.86, "Arial Bold.ttf", face=(246, 246, 244), side=(120, 122, 124), depth=0.06)
    f.shape("Enamel", [ell(0.98, 3.57, 0.42, 0.17, 0, 180, 18) + [(0.56, 3.45), (1.40, 3.45)]], 0.02, (70, 72, 74), 0.4, back=0.0)
    f.shape("Enamel", [ell(0.98, 3.57, 0.36, 0.13, 0, 180, 18) + [(0.62, 3.48), (1.34, 3.48)]], 0.024, (240, 240, 238), 0.4)
    sign("FORNO", f.place(0.76, 3.52, 0.026), 0.09, 0.44, "Arial Bold.ttf", face=(60, 62, 64), depth=0.003)
    # the long canopy: the wing's, then the shops'
    prismed([(3.35, WYP + 0.02), (3.35, -1.49), (11.07, -1.29), (27.45, -0.35), (28.05, 1.95), (WX1, 1.95), (WX1, WYP + 0.02)], 3.80, 3.97, WHITE, e=0.014, under=(176, 176, 174), top=(222, 222, 218))
    for x, y in ((4.9, -1.1), (6.6, -1.1), (8.3, -1.1), (10.0, -1.1)) + tuple((12.4 + 1.72 * k, 0.45) for k in range(9)):
        G.poly("Neon", [(x + 0.055 * math.cos(t), y + 0.055 * math.sin(t), 3.796) for t in np.linspace(0, 2 * PI, 11)[:-1]], (255, 226, 180), 0.5, want=-Z)
    f = Facet((2.6, WYP), (WXP, WYP))
    f.box("Enamel", 0.42, 0.72, 1.55, 1.75, 0, 0.02, (222, 60, 52), 0.4, "olrTB")                                       # the fire plate
    sign("FDC", f.place(0.46, 1.60, 0.021), 0.10, 0.22, "Arial Bold.ttf", face=(250, 246, 242), depth=0.002)
    # low white wall with a black rail, the planter at its left
    P = Path.plan([(4.5, -1.65), (4.5, -1.90), (12.1, -1.80), (12.1, -1.55)])
    wall(P, 0, P.length, 0.0, 0.84)
    deck(P.outline(0.0), 0.84, dirty(WHITE, 0.2))
    railing([(4.6, -1.42), (12.0, -1.32)], 0.42, 0.98, BLACK, "pipes", 1.5, 0.014)
    tiles(4.2, -1.75, 12.1, WY, 0.42, 0.6, ((176, 168, 156),), 0.005)
    planter(3.45, -4.75, 4.20, -4.0, 0.03, 0.62, (240, 240, 238), "Stucco", "none")
    clump((3.82, -4.38, 1.02), 0.42, 0.40, 0.42, 260, 0.13, greens=[(176, 178, 66), (122, 142, 54), (206, 196, 90), (92, 120, 48)], kind="lance")


def shops():
    """The court: steps, terrace, three small shops under the pool deck."""
    z0, y0, yb = 0.48, M.COURT["shop"], 2.62
    grey, dark = (186, 184, 176), (120, 122, 118)
    tiles(WX1 + 0.02, -1.0, 28.0, yb, z0, 0.6, ((172, 166, 156), (164, 158, 148)), 0.005)
    steps(12.15, 13.95, -1.0, z0, 3, 0.30, 0.03, (182, 178, 168), True)
    for x in (12.12, 13.98):
        tube("Enamel", [(x, -1.80, 0.03), (x, -1.80, 0.90), (x, -0.95, 1.36), (x, -0.95, z0)], 0.018, BLACK, 0.35, 7)
    P = Path.plan([(14.05, -1.45), (14.05, -1.72), (18.27, -1.72), (18.27, -1.0), (18.02, -1.0), (18.02, -1.45)])
    wall(P, 0, P.length, 0.0, 0.80)
    deck(P.outline(0.0), 0.80, dirty(WHITE, 0.2))
    for a, b in ((WX1, 12.15), (13.95, 14.1), (18.2, 28.0)):
        panel((a, -1.0), (b, -1.0), 0.0, z0, dirty(WHITE, 0.2))
    # shop fronts
    f = Facet((WX1, yb), (28.0, yb))
    U_ = lambda x: x - WX1  # noqa: E731
    f.quad("Enamel", 0, f.L, z0, 3.12, -0.02, dark, 0.5)
    for x0, x1, kind in ((10.65, 14.10, "w"), (14.65, 16.33, "d"), (16.95, 18.75, "w"), (19.30, 20.98, "d"), (21.45, 22.55, "w"), (23.10, 23.75, "w"), (23.85, 25.35, "d"), (25.45, 26.75, "w")):
        if kind == "d":
            glass_doors(f, U_(x0), U_(x1), z0, 3.08, 2, 0.28, (232, 234, 232), alpha=room(x0 < 20, "dark"))
        else:
            f.quad("Stucco", U_(x0), U_(x1), z0, z0 + 0.32, 0.03, (206, 204, 198), 0.2)
            bars(f, U_(x0), U_(x1), z0 + 0.32, 3.08, (1,) * max(1, round((x1 - x0) / 1.15)), frame=(226, 228, 226), lit=RNG.random() < 0.5, style="dark", rows=1)
            for k in range(2 if x1 - x0 > 1 else 1):                                  # pictures of food and a price list on the glass
                u, w_ = U_(x0) + 0.22 + 1.0 * k, 0.42 + 0.12 * (k % 2)
                f.box("Enamel", u, u + w_, 1.05, 1.72, 0.014, 0.022, tone(((246, 236, 214), (206, 60, 46), (236, 176, 70), (70, 120, 130))[(k + int(x0)) % 4], 0.05), 0.35)
                for j in range(3):
                    f.shape("Enamel", [ell(u + w_ * 0.5, 1.20 + 0.19 * j, 0.11, 0.065, 0, 360, 11)[:-1]], 0.024, tone(RNG.choice([(206, 130, 70), (190, 70, 50), (226, 184, 80), (240, 236, 226)]), 0.1), 0.35)
    for x in (14.38, 16.64, 19.02, 21.22, 22.82, 27.0):                                                  # canted grey piers, gold lamps on them
        a, b, c = (x - 0.24, yb), (x + 0.24, yb), 0.42
        panel((x - 0.24, yb), (x - 0.12, yb - c), z0, 3.12, grey)
        panel((x - 0.12, yb - c), (x + 0.12, yb - c), z0, 3.12, grey)
        panel((x + 0.12, yb - c), (x + 0.24, yb), z0, 3.12, grey)
        del a, b
        if x != 14.38:
            lathe("Enamel", (x, yb - c - 0.07), [(0.06, 2.62), (0.06, 2.98)], (206, 172, 92), 0.35, 12)
            for zz, s in ((2.625, -1), (2.975, 1)):
                G.poly("Neon", [(x + 0.055 * math.cos(t), yb - c - 0.07 + 0.055 * math.sin(t), zz) for t in np.linspace(0, 2 * PI, 11)[:-1]], (255, 214, 150), 0.5, want=Z * s)
    box("Stucco", (WX1, y0, 3.10), (27.92, yb + 0.1, 3.82), (196, 193, 184), 0.16, "xXyzZ")                               # the fascia
    g = Facet((WX1, y0), (27.05, y0))
    sign("REDHEAD BURGER", g.place(U_(13.15), 3.36, 0.02), 0.30, 3.45, "Arial Black.ttf", face=(214, 44, 40), side=(120, 24, 24), depth=0.05, alpha=0.4)
    g.shape("Enamel", [ell(U_(12.72), 3.50, 0.25, 0.25, 0, 360, 22)[:-1]], 0.03, (204, 52, 40), 0.4, back=0.0)
    g.shape("Enamel", [ell(U_(12.72), 3.46, 0.13, 0.16, 0, 360, 18)[:-1]], 0.034, (244, 214, 190), 0.4)
    sign("Mella", g.place(U_(18.06), 3.34, 0.02), 0.36, 1.26, "Comic Sans MS Bold.ttf", face=(250, 250, 248), side=(110, 110, 108), depth=0.06, slant=0.12)
    sign("ICE CREAM &", g.place(U_(19.46), 3.55, 0.02), 0.13, 1.16, "Arial Bold.ttf", face=(248, 248, 246), side=(150, 150, 148), depth=0.03)
    sign("FROZEN YOGURT", g.place(U_(19.40), 3.35, 0.02), 0.13, 1.45, "Arial Bold.ttf", face=(248, 248, 246), side=(150, 150, 148), depth=0.03)
    sign("DAIQUIRI DOGS", g.place(U_(22.31), 3.35, 0.02), 0.32, 3.34, "Arial Black.ttf", face=(232, 226, 212), side=(110, 104, 94), depth=0.06)
    # over the canopy: the deck's edge, glass, the white wall at its right
    panel((WX1, y0 + 0.05), (27.92, y0 + 0.05), 3.80, 4.78, WHITE)
    box("Stucco", (WX1, y0 + 0.02, 4.74), (27.05, y0 + 0.26, 4.82), WHITE, 0.14, "xXyYZz")
    glass_rail([(WX1 + 0.1, 2.12), (26.85, 2.06)], 4.82, 0.86)
    q = Path.plan(rect(26.85, 1.85, 27.10, 10.2))
    wall(q, 0, q.length, 3.95, 5.66, foot=False)
    deck(q.outline(0), 5.66, dirty(WHITE, 0.2))
    for k in range(8):                                                                          # the dark red slats over the passage
        z = 5.72 + 0.115 * k
        box("Enamel", (27.18, 3.0, z), (27.22, 10.2, z + 0.07), tone((112, 48, 38), 0.05), 0.6)
    for y in (3.0, 5.4, 7.8, 10.15):
        box("Enamel", (27.12, y - 0.04, 4.6), (27.18, y + 0.04, 6.64), (92, 40, 32), 0.6)
    for x, a in ((11.2, 0.3), (17.5, 0.2)):
        small_set(x, 0.6, z0, 2, a, (232, 230, 224), (60, 60, 62), (150, 104, 66))
    for x in (22.75, 24.55, 26.30):
        thatch(x, 0.35, z0)
    for x, y, a in ((22.0, 0.2, 0.4), (23.7, 0.5, 1.2), (25.4, 0.3, 0.1)):
        small_set(x, y - 0.35, z0, 2, a, (206, 176, 130), (120, 80, 48), (170, 120, 72))
    # menu boards before the arch
    for x, y, s in ((19.0, -1.35, 0.0), (20.9, -2.75, 0.05), (23.6, -2.75, -0.05)):
        board(x, y, s)


def glass_rail(line, z, h):
    """Frameless clear glass: all that shows of it is its bright green edge, the joints and the steel clamps."""
    for (x0, y0), (x1, y1) in zip(line[:-1], line[1:]):
        f = Facet((x0, y0), (x1, y1))
        n = max(1, round(f.L / 1.5))
        for k in range(n):
            a, b = f.L * k / n + 0.010, f.L * (k + 1) / n - 0.010
            f.box("Enamel", a, b, z + h - 0.004, z + h + 0.016, -0.009, 0.009, (206, 230, 222), 0.12, "oilrTB")
            for u in (a, b):
                f.box("Enamel", u - 0.004, u + 0.004, z, z + h, -0.007, 0.007, (176, 208, 200), 0.12, "oilr")
            for u in (a + 0.25, b - 0.25):
                f.box("Enamel", u - 0.03, u + 0.03, z, z + 0.12, -0.03, 0.03, STEEL, 0.3, "oilrT")


def thatch(x, y, z):
    """A straw parasol."""
    zt = z + 2.62
    lathe("Enamel", (x, y), [(0.03, z), (0.03, zt)], (120, 84, 54), 0.6, 8)
    lathe("Enamel", (x, y), [(0.24, z), (0.24, z + 0.06), (0.04, z + 0.10)], (110, 104, 98), 0.6, 14)
    n = 26
    for j, (r0, h0, r1, h1) in enumerate(((1.0, 2.00, 0.70, 2.23), (0.74, 2.20, 0.40, 2.43), (0.44, 2.40, 0.0, 2.62))):
        for i in range(n):
            a0, a1 = 2 * PI * i / n, 2 * PI * (i + 1) / n
            w, w1 = (1 + 0.04 * (((k % n) * 7 + j) % 3 - 1) for k in (i, i + 1))
            q = [(x + r * math.cos(a), y + r * math.sin(a), z + h) for r, h, a in ((r0 * w, h0, a0), (r0 * w1, h0, a1), (r1, h1, a1), (r1, h1, a0))]
            q = q if r1 else q[:3]
            c = tone(((178, 148, 108), (172, 141, 101), (184, 154, 115))[(i * 5 + j) % 3], 0.04)
            m = (a0 + a1) / 2
            G.poly("Enamel", q, [c * 0.93, c * 0.93, c, c][:len(q)], 0.9, want=(math.cos(m), math.sin(m), 1.4))
            G.poly("Enamel", [(p[0], p[1], p[2] - 0.004) for p in q], c * 0.6, 0.9, want=(-math.cos(m), -math.sin(m), -1.4))
            G.poly("Enamel", [q[0], q[1], (q[1][0], q[1][1], q[1][2] - 0.10), (q[0][0], q[0][1], q[0][2] - 0.10)], c * 0.85, 0.9, want=(math.cos(m), math.sin(m), 0))
            G.poly("Enamel", [(x + (p[0] - x) * 0.997, y + (p[1] - y) * 0.997, p[2]) for p in (q[0], q[1], (q[1][0], q[1][1], q[1][2] - 0.10), (q[0][0], q[0][1], q[0][2] - 0.10))], c * 0.6, 0.9, want=(-math.cos(m), -math.sin(m), 0))


def board(x, y, yaw):
    """A picture menu in a glazed white case on two feet."""
    f = Facet((x - 0.42 * math.cos(yaw), y - 0.42 * math.sin(yaw)), (x + 0.42 * math.cos(yaw), y + 0.42 * math.sin(yaw)))
    f.box("Enamel", 0, 0.84, 0.62, 1.72, -0.05, 0.05, (232, 232, 228), 0.4, "oilrTB")
    for u in (0.08, 0.76):
        f.box("Enamel", u - 0.025, u + 0.025, 0.03, 0.62, -0.025, 0.025, (150, 152, 150), 0.4, "oilr")
        f.box("Enamel", u - 0.03, u + 0.03, 0.03, 0.06, -0.24, 0.24, (150, 152, 150), 0.4, "oilrT")
    f.quad("Enamel", 0.05, 0.79, 0.67, 1.67, 0.052, (246, 240, 226), 0.2)
    for r in range(4):
        for k in range(3):
            u, z = 0.18 + 0.24 * k, 1.42 - 0.24 * r
            f.shape("Enamel", [ell(u, z, 0.085, 0.06, 0, 360, 11)[:-1]], 0.054, tone(RNG.choice([(206, 130, 70), (190, 70, 50), (226, 184, 80), (120, 150, 70), (160, 96, 60)]), 0.12), 0.3)
            f.quad("Enamel", u - 0.07, u + 0.05, z - 0.095, z - 0.083, 0.054, (110, 96, 88), 0.4)
    f.quad("Enamel", 0.10, 0.74, 1.55, 1.63, 0.054, (196, 52, 44), 0.3)
    f.quad("Neon", 0.05, 0.79, 1.672, 1.69, 0.052, (255, 236, 206), 0.5)


def moongate():
    """The arch with its round hole, the slotted white wall, the passage and its awning."""
    cx, y0, y1, w, zt, r, zc = 22.93, -2.42, -1.85, 1.22, 2.40, 0.88, 0.95
    n = 40
    outer = ell(cx, zt - w, w, w, 0, 180, 24) + [(cx - w, 0.0), (cx + w, 0.0)]
    hole = ell(cx, zc, r, r, 360, 0, n)[:-1]
    f = Facet((0.0, y0), (30.0, y0))
    g = Facet((30.0, y1), (0.0, y1))
    f.shape("Stucco", [outer, hole], 0.0, (170, 170, 167), 0.16)
    ring = ell(cx, zc, r + 0.13, r + 0.13, 0, 360, n)[:-1]
    f.shape("Stucco", [ring, hole], 0.03, WHITE, 0.14, back=0.0)
    g.shape("Stucco", [[(30.0 - p[0], p[1]) for p in outer][::-1], [(30.0 - p[0], p[1]) for p in hole][::-1]], 0.0, (190, 190, 187), 0.16)
    for a, b in zip(outer, outer[1:] + outer[:1]):
        m = ((a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - (zt - w))
        if a[1] or b[1]:
            G.poly("Stucco", [(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])], (204, 204, 200), 0.16, want=(m[0], 0, m[1] if m[1] > 0 else 0))
    for a, b in zip(hole, hole[1:] + hole[:1]):
        m = ((a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - zc)
        G.poly("Stucco", [(a[0], y0 - 0.03, a[1]), (b[0], y0 - 0.03, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])], WHITE, 0.16, want=(-m[0], 0, -m[1]))
    tiles(cx - 0.55, y1, cx + 0.55, -1.0, 0.10, 0.5, ((172, 166, 156),), 0.005)
    # slotted wall and its return along the passage
    P = Path.plan([(24.15, -1.98), (24.15, -2.2), (28.0, -2.2), (28.0, 1.9), (27.78, 1.9), (27.78, -1.98)])
    slots = [(P.S(1, 0.10 + 0.62 * k), P.S(1, 0.23 + 0.62 * k), 0.25, 0.92) for k in range(6)]
    wall(P, 0, P.length, 0.0, 1.38, slots)
    for s in slots:
        reveal(P, s, 0.19)
        strip(P, s[0], s[1], s[2], s[3], -0.19, "Stucco", (96, 100, 92), 0.3)
    deck(P.outline(0.0), 1.38, dirty(WHITE, 0.2))
    for a, b in ((18.27, 21.75),):                                                        # a white box of red flowers left of the arch
        planter(a + 0.2, -1.95, b - 0.1, -1.45, 0.03, 0.62, (240, 240, 238), "Stucco", "flowers", 0.42)
    # the passage: ramp plate, steps, side walls, doors at its end
    x0, x1, z0, ye = 28.05, TX0, 0.45, 15.0
    steps(28.05, 30.45, -0.85, z0, 3, 0.32, 0.03, (186, 182, 174), True)
    tiles(x0, -0.85, x1, ye, z0, 0.6, ((184, 180, 170), (174, 170, 160)), 0.005)
    panel((30.45, -0.85), (x1, -0.85), 0.0, z0, (150, 148, 142))
    G.poly("Enamel", [(28.25, -2.45, 0.05), (29.25, -2.45, 0.05), (29.25, -0.85, z0 + 0.03), (28.25, -0.85, z0 + 0.03)], (120, 122, 122), 0.45, want=Z)
    for x in (28.12, 30.40):
        tube("Enamel", [(x, -1.85, 0.03), (x, -1.85, 0.93), (x, -0.80, 1.36), (x, 1.6, 1.36), (x, 1.6, z0)], 0.018, BLACK, 0.35, 7)
        tube("Enamel", [(x, -1.85, 0.52), (x, -0.80, 0.95), (x, 1.6, 0.95)], 0.012, BLACK, 0.35, 6)
    panel((27.9, 1.9), (27.9, ye), z0, 4.7, (222, 214, 200))
    panel((27.88, ye), (27.88, 1.9), 0.0, 4.7, (186, 184, 176))                                                   # its shops' side
    panel((27.86, 1.9), (27.92, 1.9), 0.0, 4.7, (186, 184, 176))
    f = Facet((x0 - 0.15, ye), (x1, ye))
    f.quad("Stucco", 0, f.L, z0, 4.7, 0, (190, 180, 162), 0.3)
    glass_doors(f, 0.9, 2.7, z0, 2.9, 2, 0.35, (150, 146, 136), alpha=room(True, "dark"))
    G.poly("Stucco", [(27.9, 2.0, 3.45), (x1, 2.0, 3.45), (x1, ye, 3.45), (27.9, ye, 3.45)], (214, 208, 196), 0.3, want=-Z)
    panel((27.9, 2.0), (x1, 2.0), 3.45, 4.72, (196, 193, 184))
    for y in (4.0, 7.5, 11.0):
        lathe("Neon", (29.6, y), [(0.0, 3.25), (0.10, 3.27), (0.10, 3.42), (0.0, 3.44)], (255, 206, 140), 0.5, 10)
        for xx in (28.05, x1 - 0.12):
            rbox("Enamel", (xx - 0.05, y + 1.0, 2.0), (xx + 0.05, y + 1.12, 2.4), (206, 172, 92), 0.4, 0.01)
    tan = (206, 186, 152)
    for k in range(6):                                                                     # the tan awning, wall to pylon
        a, b = 27.7 + (x1 - 27.7) * k / 6, 27.7 + (x1 - 27.7) * (k + 1) / 6
        q = [V3(a, -0.10, 3.55), V3(b, -0.10, 3.55), V3(b, 2.0, 4.42), V3(a, 2.0, 4.42)]
        c = tone(tan, 0.02)
        G.poly("Fabric", q, c, 0.5, want=(0, -1, 2))
        G.poly("Fabric", [p - Z * 0.005 for p in q], c, 0.5, want=(0, 1, -2))
        for s in (1, -1):
            G.poly("Fabric", [(a, -0.10 - 0.002 * s, 3.36), (b, -0.10 - 0.002 * s, 3.36), (b, -0.10 - 0.002 * s, 3.55), (a, -0.10 - 0.002 * s, 3.55)], c, 0.5, want=(0, -s, 0))
    for x in (27.75, 29.5, x1 - 0.06):
        tube("Enamel", [(x, -0.09, 3.54), (x, 1.98, 4.40)], 0.018, (150, 146, 140), 0.5, 6)


def pooldeck():
    """The roof garden over the shops: pool, loungers, parasols, palms (satellite and S3; its middle is a guess)."""
    z = M.COURT["deck"]
    cx, cy, ax, ay = 19.1, 14.6, 3.2, 6.2
    scallop = lambda e: [(cx + (ax + e) * math.cos(t) * (1 + 0.07 * abs(math.cos(4 * t))), cy + (ay + e) * math.sin(t) * (1 + 0.05 * abs(math.cos(4 * t)))) for t in np.linspace(0, 2 * PI, 49)[:-1]]  # noqa: E731
    out, inn = scallop(0.32), scallop(0.0)
    inside = lambda x, y: ((x - cx) / (ax + 0.35)) ** 2 + ((y - cy) / (ay + 0.35)) ** 2 < 1.0  # noqa: E731
    tiles(WX1, 2.0, TX0, BACK, z, 0.75, ((206, 200, 188), (198, 192, 180)), 0.006, keep=lambda x, y: not inside(x, y))
    n = len(out)
    under = scallop(1.25)
    for k in range(n):
        G.poly("Stone", [(*under[k], z - 0.006), (*under[(k + 1) % n], z - 0.006), (*out[(k + 1) % n], z - 0.006), (*out[k], z - 0.006)], (196, 190, 178), 0.2, want=Z)
        a, b, c, d = out[k], out[(k + 1) % n], inn[(k + 1) % n], inn[k]
        G.poly("Stone", [(*a, z + 0.05), (*b, z + 0.05), (*c, z + 0.05), (*d, z + 0.05)], tone((232, 230, 222), 0.03), 0.2, want=Z)
        m = V3(a[0] - cx, a[1] - cy, 0)
        G.poly("Stone", [(*a, z - 0.02), (*b, z - 0.02), (*b, z + 0.05), (*a, z + 0.05)], (222, 220, 212), 0.2, want=m)
        G.poly("Enamel", [(*c, z - 0.12), (*d, z - 0.12), (*d, z + 0.05), (*c, z + 0.05)], (120, 178, 196), 0.2, want=-m)
    m = 12
    for i in range(m):                                                                    # water: rippled in its normals
        for j in range(n):
            a, b = inn[j], inn[(j + 1) % n]
            q = [(cx + (p[0] - cx) * t, cy + (p[1] - cy) * t) for p, t in ((a, i / m), (a, (i + 1) / m), (b, (i + 1) / m), (b, i / m))]
            q = q if i else q[1:3] + [(cx, cy)]
            nn = [(0.035 * math.sin(3.1 * p[0] + 1.7 * p[1]), 0.035 * math.sin(2.3 * p[1] - 2.1 * p[0]), 1.0) for p in q]
            c = L((84, 176, 196)) * (0.92 + 0.16 * vn(q[0][0] * 1.3 + q[0][1] * 2.1))
            G.poly("Enamel", [(*p, z - 0.10) for p in q], c, 0.05, normals=nn, want=Z)
    for k in range(8):
        lounger(12.75 + 1.72 * k, 3.75, z, blue=k % 4 != 3)
    for k in range(4):
        lounger(24.4, 9.2 + 1.9 * k, z, PI / 2, blue=True)
    for x, y in ((15.8, 3.95), (19.65, 3.85), (23.0, 4.2)):
        parasol(x, y, z, 2.42, open_=x != 19.65)
    for (x, y, h, l) in ((13.5, 6.4, 4.3, 0.2), (13.7, 8.6, 5.0, -0.15), (13.2, 11.0, 4.0, 0.1), (27.0, 23.0, 4.4, -0.2)):
        planter(x - 0.45, y - 0.45, x + 0.45, y + 0.45, z, 0.5, (238, 238, 234), "Stucco", "hedge", 0.22)
        slender_palm((x, y, z + 0.5), (x + l, y - l, z + 0.5 + h), 0.75)
    for y0, y1 in ((3.0, 5.2), (12.2, 15.0), (16.2, 19.4)):                                             # planters along the rooms
        planter(OUT + 0.05, y0, OUT + 0.55, y1, z, 0.45, (238, 238, 234), "Stucco", "hedge", 0.55)
        broadleaf(OUT + 0.30, (y0 + y1) / 2, z + 0.45, 1.0, 7)
    cream = (232, 222, 200)                                                                  # the cream shade by the tower
    for x, y in ((25.6, 9.6), (30.6, 9.6), (25.6, 19.4), (30.6, 19.4)):
        beam((x, y, z), (x, y, z + 2.6), 0.10, 0.10, (240, 240, 238))
    for k in range(8):
        a, b = 25.4 + 5.4 * k / 8, 25.4 + 5.4 * (k + 1) / 8
        s = lambda y_, xx: z + 2.62 - 0.12 * math.sin(PI * (xx - 25.4) / 5.4) - 0.0 * y_  # noqa: E731
        q = [V3(a, 9.4, s(0, a)), V3(b, 9.4, s(0, b)), V3(b, 19.6, s(0, b)), V3(a, 19.6, s(0, a))]
        G.poly("Fabric", q, tone(cream, 0.02), 0.5, want=Z)
        G.poly("Fabric", [p - Z * 0.005 for p in q], cream, 0.5, want=-Z)
    for x, y in ((27.0, 11.5), (28.6, 16.4)):
        small_set(x, y, z, 2, 0.4, (236, 234, 228), (212, 206, 194))


def lounger(x, y, z, yaw=0.0, blue=True):
    """A sun lounger, its head toward the street, a striped towel on it."""
    c, s = math.cos(yaw), math.sin(yaw)
    P = lambda u, v, w: V3(x + u * c - v * s, y + u * s + v * c, z + w)  # noqa: E731
    fr = (238, 238, 236)
    prof = [(1.30, 0.30), (0.05, 0.30), (-0.62, 0.70)]
    for sg in (-0.31, 0.31):
        tube("Enamel", [P(sg, *q) for q in prof], 0.018, fr, 0.4, 6)
        for v in (1.15, 0.0):
            tube("Enamel", [P(sg, v, 0.30), P(sg, v, 0.0)], 0.018, fr, 0.4, 6)
    n = 9
    up = P(0, 0, 1) - P(0, 0, 0)
    for (v0, w0), (v1, w1) in zip(prof[:-1], prof[1:]):
        nn = np.cross(P(1, 0, 0) - P(0, 0, 0), P(0, v0, w0) - P(0, v1, w1))
        nn = nn if nn @ up > 0 else -nn
        for k in range(n):
            a, b = -0.30 + 0.60 * k / n, -0.30 + 0.60 * (k + 1) / n
            col = ((62, 112, 196) if blue else (226, 224, 216)) if k % 2 == 0 else (246, 246, 244)
            q = [P(a, v0, w0 + 0.03), P(b, v0, w0 + 0.03), P(b, v1, w1 + 0.03), P(a, v1, w1 + 0.03)]
            G.poly("Enamel", q, tone(col, 0.02), 0.85, want=nn)
            G.poly("Enamel", [p - Z * 0.002 for p in q], (220, 220, 216), 0.85, want=-nn)


def shade(x, y, z, r, h, colour, valance, pole, sides=8):
    """The kit's umbrella with its ribs in the cloth's colour (they break through the canvas), its pole over it."""
    umbrella(x, y, z, r, h, colour, valance, colour, sides)
    lathe("Enamel", (x, y), [(0.027, z + 0.3), (0.027, z + h - 0.16), (0.045, z + h - 0.10)], pole, 0.4, 12)
    lathe("Enamel", (x, y), [(0.05, z + h + 0.16), (0.03, z + h + 0.26), (0.0, z + h + 0.29)], pole, 0.4, 10)


def parasol(x, y, z, h, open_=True, colour=(214, 196, 164), r=1.35):
    """A beige market umbrella, open or tied up."""
    if open_:
        shade(x, y, z, r, h - 0.26, colour, 0.18, (150, 112, 74))
        return
    lathe("Enamel", (x, y), [(0.024, z), (0.024, z + h)], (170, 172, 170), 0.4, 10)
    rbox("Enamel", (x - 0.32, y - 0.32, z), (x + 0.32, y + 0.32, z + 0.07), (96, 96, 98), 0.6, 0.012)
    n = 16
    prof = [(0.13, 0.86), (0.155, 1.05), (0.14, 1.45), (0.105, 1.62), (0.125, 1.75), (0.09, 2.15), (0.03, h - 0.02), (0.0, h + 0.03)]
    prof = [(a, q * h / 2.45 if q < 2.2 else q) for a, q in prof]
    for i in range(n):
        a0, a1 = 2 * PI * i / n, 2 * PI * (i + 1) / n
        k0, k1 = (1.0 if j % 2 else 0.66 for j in (i, i + 1))
        m = (a0 + a1) / 2
        for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
            q = [(x + rr * kk * math.cos(a), y + rr * kk * math.sin(a), z + zz) for rr, zz, a, kk in ((r0, z0, a0, k0), (r0, z0, a1, k1), (r1, z1, a1, k1), (r1, z1, a0, k0))]
            G.poly("Fabric", q if r1 else q[:3], tone(colour, 0.03), 0.5, want=(math.cos(m), math.sin(m), 0.2))
    lathe("Enamel", (x, y), [(0.11, z + 1.60 * h / 2.45), (0.118, z + 1.61 * h / 2.45), (0.118, z + 1.65 * h / 2.45), (0.11, z + 1.66 * h / 2.45)], tone(colour, 0.02) * 0.8, 0.6, 14)


# --- The hotel's front door, porch and terrace -----------------------------------------------------------------------------------
FL = 0.82                                                             # the porch's floor
QUARRY, WOOD = (168, 100, 80), (172, 116, 68)


def canopy():
    c = M.CANOPY
    line = [(c["x0"], c["yl"]), (c["x0"], c["y"] + 0.07, 0.06), (c["x1"], c["y"], 0.28), (c["x1"], c["yr"]), (W - 0.03, c["yr"]), (W - 0.03, 2.16), (TX0 + 0.05, 2.16), (TX0 + 0.05, c["yl"])]
    prismed(line, c["z0"], c["z1"], WHITE, e=0.016, under=(204, 204, 202), top=(224, 224, 220))
    for x in np.linspace(33.9, 43.0, 7):
        for y in (-1.45, 0.9):
            G.poly("Neon", [(x + 0.06 * math.cos(t), y + 0.06 * math.sin(t), c["z0"] - 0.004) for t in np.linspace(0, 2 * PI, 13)[:-1]], (255, 222, 172), 0.5, want=-Z)
            G.poly("Enamel", [(x + 0.09 * math.cos(t), y + 0.09 * math.sin(t), c["z0"] - 0.002) for t in np.linspace(0, 2 * PI, 13)[:-1]], (226, 226, 222), 0.4, want=-Z)


def porch():
    """The recessed ground floor: white doors, limestone panels, French windows; the raised deck and its steps."""
    y = 2.10
    f = Facet((BX0, y), (41.93, y))
    U_ = lambda x: x - BX0  # noqa: E731
    stone = (222, 209, 186)
    wins = ((37.05, 38.46), (39.39, 40.86), (41.12, 41.90))
    f.quad("Stucco", 0, f.L, 0, 3.77, -0.03, (150, 148, 144), 0.2)
    # limestone, laid in panels
    cuts = [35.18, 35.80, 36.42, 37.05]
    spans = [(a, b, FL, 3.72) for a, b in zip(cuts[:-1], cuts[1:])] + [(38.46, 38.92, FL, 3.72), (38.92, 39.39, FL, 3.72), (40.86, 41.12, FL, 3.72)]
    for a, b, z0, z1 in spans:
        n = 5
        for k in range(n):
            p, q = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
            f.box("Stone", U_(a) + 0.004, U_(b) - 0.004, p + 0.004, q - 0.004, -0.02, 0.03, tone(stone, 0.07, 0.02), 0.22, "olrTB")
    f.quad("Enamel", 0.0, 0.19, FL, 3.77, 0.0, GREY, 0.4)
    # doors, a dark light over them, a sign board
    f.box("Enamel", U_(33.18), U_(35.14), 3.12, 3.40, -0.02, 0.05, (238, 238, 236), 0.4, "olrTB")
    bars(f, U_(33.20), U_(35.12), 3.40, 3.77, (1,), frame=(120, 122, 122), lit=True, style="dark")
    glass_doors(f, U_(33.22), U_(35.10), FL, 3.12, 2, 0, (244, 245, 243), alpha=room(False, "dark"), kick=0.12)
    f.box("Enamel", U_(35.30), U_(35.62), 2.05, 2.25, 0.03, 0.045, (40, 42, 44), 0.4)
    sign("1144", f.place(U_(35.34), 2.10, 0.046), 0.10, 0.24, "Arial Bold.ttf", face=(238, 238, 236), depth=0.003)
    for a, b in wins:                                                          # French windows: a tall middle, side lights in three
        z0, z1 = FL + 0.02, 3.70
        f.box("Enamel", U_(a), U_(b), z0, z1, -0.02, 0.02, (240, 241, 238), 0.4, "olrTB")
        w = b - a
        parts = ((0.05, 0.27), (0.33, w - 0.33), (w - 0.27, w - 0.05)) if w > 1.2 else ((0.05, 0.27), (0.33, w - 0.04))
        for k, (p, q) in enumerate(parts):
            rows = 1 if k == 1 else 4
            bars(f, U_(a) + p, U_(a) + q, z0 + 0.62, z1 - 0.06, (1,), 0.02, (240, 241, 238), True, "dark", rows, 0.035, 0.035)
            f.box("Enamel", U_(a) + p + 0.03, U_(a) + q - 0.03, z0 + 0.10, z0 + 0.52, 0.02, 0.035, (228, 230, 226), 0.4)
    for x in (35.76, 38.92):                                                      # brass lamps
        f.box("Enamel", U_(x) - 0.05, U_(x) + 0.05, 2.70, 2.98, 0.03, 0.13, (196, 164, 92), 0.35, "olr")
        for z, s in ((2.70, -1), (2.98, 1)):
            G.poly("Neon", [f.at(U_(x) + a, z, 0.03 + b) for a, b in ((-0.045, 0.005), (0.045, 0.005), (0.045, 0.095), (-0.045, 0.095))], (255, 214, 150), 0.5, want=Z * s)
    for x in (36.72, 38.72, 40.98):                                               # hanging baskets
        for k in range(3):
            a = 2.1 * k
            tube("Enamel", [(x + 0.13 * math.cos(a), 1.2 + 0.13 * math.sin(a), 3.0), (x, 1.2, 3.76)], 0.004, (60, 60, 60), 0.5, 3)
        clump((x, 1.2, 2.98), 0.25, 0.25, 0.24, 130, 0.12, greens=[(74, 118, 52), (98, 142, 60), (60, 98, 46)])
    # the grey pier at the right with its red sign
    grey = (156, 156, 155)
    x0, y0 = 41.90, -0.80
    panel((x0, y), (x0, y0), 0, 3.80, grey)
    panel((x0, y0), (W, y0), 0, 3.80, grey)
    panel((W, y0), (W, 0.02), 0, 3.80, grey)
    g = Facet((x0, y0), (W, y0))
    sign("ITALIAN CUISINE", g.place(0.16, 3.02, 0.03), 0.17, 1.28, "Arial Bold.ttf", face=(222, 56, 40), side=(120, 28, 20), depth=0.03)
    for k in range(2):
        g.tube("Neon", [(0.14, 2.965 + 0.27 * k, 0.045), (1.46, 2.965 + 0.27 * k, 0.045)], 0.006, (255, 70, 40), 1.0, 5)
    g.box("Enamel", 0.76, 0.86, 2.36, 2.70, 0, 0.11, (60, 60, 62), 0.4, "olrTB")
    for z in (1.35, 1.95):                                                        # plant shelves
        g.box("Enamel", 0.95, 1.66, z, z + 0.04, 0, 0.24, (96, 64, 42), 0.5)
        for u in (1.08, 1.30, 1.52):
            p = g.at(u, z + 0.04, 0.12)
            lathe("Enamel", (p[0], p[1]), [(0.055, p[2]), (0.075, p[2] + 0.13), (0.06, p[2] + 0.13), (0.0, p[2] + 0.11)], tone((186, 98, 66), 0.08), 0.7, 10)
            clump((p[0], p[1], p[2] + 0.22), 0.11, 0.10, 0.12, 40, 0.08)
    # deck, door landing, four quarry-tile steps, the mat
    tiles(35.2, -2.05, 43.95, 0.0, FL, 0.42, ((150, 124, 104), (138, 112, 92)), 0.006)
    tiles(BX0, -1.1, 35.2, 0.0, FL, 0.30, (QUARRY, (158, 92, 74)), 0.006)
    tiles(BX0, 0.0, 41.90, y, FL, 0.42, ((150, 124, 104), (138, 112, 92)), 0.006)
    white = dirty(WHITE, 0.2)
    panel((35.2, -2.05), (43.95, -2.05), 0.0, FL, (146, 144, 142))
    panel((35.2, -1.1), (35.2, -2.05), 0.0, FL, (146, 144, 142))
    panel((43.95, -2.05), (43.95, 0.0), 0.0, FL, (146, 144, 142))
    box("Enamel", (35.18, -2.09, FL - 0.24), (43.99, -2.03, FL + 0.01), (74, 76, 78), 0.5, "xXyZz")
    rise, tread, s0, s1 = FL / 4, 0.30, 33.25, 35.17
    for k in range(4):
        yy, z = -2.0 + tread * k, rise * (k + 1)
        for j in range(8):                                                       # brick-red tiles, a rounded nosing
            a, b = s0 + (s1 - s0) * j / 8 + 0.003, s0 + (s1 - s0) * (j + 1) / 8 - 0.003
            c = tone(QUARRY, 0.10, 0.03)
            G.poly("Stone", [(a, yy, z - rise + 0.03), (b, yy, z - rise + 0.03), (b, yy, z - 0.02), (a, yy, z - 0.02)], c, 0.3, want=(0, -1, 0))
            if k < 3:
                G.poly("Stone", [(a, yy, z), (b, yy, z), (b, yy + tread, z), (a, yy + tread, z)], tone(QUARRY, 0.10, 0.03), 0.3, want=Z)
        G.poly("Stone", [(s0, yy + 0.003, z - rise - 0.03), (s1, yy + 0.003, z - rise - 0.03), (s1, yy + 0.003, z), (s0, yy + 0.003, z)], (84, 60, 52), 0.4, want=(0, -1, 0))
        box("Stone", (s0, yy - 0.012, z - 0.045), (s1, yy + 0.04, z + 0.003), tone((180, 110, 88), 0.05), 0.3, "xXyZz")
    rbox("Enamel", (33.42, -0.95, FL), (35.0, 0.35, FL + 0.014), (40, 38, 44), 0.95, 0.004)
    sign("HOTEL VICTOR", lambda u, v, d: V3(33.62 + u, -0.60 + v, FL + 0.015 + d), 0.17, 1.18, "Arial.ttf", face=(214, 212, 208), depth=0.001)
    for x in (33.22, 35.17):
        for h in (0.92, 0.50):
            tube("Enamel", [(x, -2.02, h), (x, -1.05, h + FL), (x, -0.45, h + FL)], 0.020 if h > 0.9 else 0.013, BLACK, 0.35, 7)
        for yy, z in ((-2.02, 0.03), (-1.05, FL), (-0.45, FL)):
            tube("Enamel", [(x, yy, z), (x, yy, z + 0.90)], 0.020, BLACK, 0.35, 7)
    # terrace rail: black posts, thin bars, a wooden top
    line = [(35.26, -1.12), (35.26, -2.0), (43.88, -2.0), (43.88, -0.85)]
    for (xa, ya), (xb, yb) in zip(line[:-1], line[1:]):
        ln = math.hypot(xb - xa, yb - ya)
        n = max(1, round(ln / 1.35))
        for h in (0.18, 0.40):
            tube("Enamel", [(xa, ya, FL + h), (xb, yb, FL + h)], 0.010, BLACK, 0.4, 5)
        beam((xa, ya, FL + 0.70), (xb, yb, FL + 0.70), 0.085, 0.045, (126, 84, 54), alpha=0.55)
        for k in range(n + 1):
            x_, y_ = xa + (xb - xa) * k / n, ya + (yb - ya) * k / n
            box("Enamel", (x_ - 0.02, y_ - 0.02, FL), (x_ + 0.02, y_ + 0.02, FL + 0.68), BLACK, 0.4, "xXyY")
    # the way up at the right, along the side
    steps_side = [(44.0, 45.27)]
    for a, b in steps_side:
        for k in range(4):
            z = rise * (k + 1)
            y_ = -1.0 + 0.32 * k
            slab(rect(a, y_, b, 7.0 if k == 3 else y_ + 0.36), z - rise if k else 0.0, z, (186, 182, 174))
        for x in (a + 0.03, b - 0.03):
            tube("Enamel", [(x, -1.02, 0.03), (x, -1.02, 0.95), (x, 0.05, 1.72), (x, 1.5, 1.72), (x, 1.5, FL)], 0.018, BLACK, 0.35, 7)
    mass(45.3, -1.75, 46.2, -0.9, 0.0, 1.50)
    rbox("Stucco", (45.25, -1.80, 1.48), (46.25, -0.85, 1.56), WHITE, 0.14, 0.015)
    del white


def doorway():
    """Left of the steps: the round white planter with its hedge and stone, the sign on the grey pier."""
    P = Path.plan([(30.72, -1.12), (30.72, -2.45, 0.45), (32.92, -2.45, 0.45), (32.92, -1.12)])
    wall(P, 0, P.length, 0.0, 1.05)
    deck(P.outline(0.0), 1.05, dirty(WHITE, 0.2))
    deck(P.outline(-0.10), 1.052, (110, 88, 66), "Ground", 0.95)
    hedge(30.80, -2.36, 32.84, -1.18, 1.05, 0.62, 230, 0.11, greens=[(86, 128, 48), (106, 148, 56), (70, 108, 42), (124, 160, 68)])
    f = Facet((TX0, PY - 0.004), (BX0, PY - 0.004))
    u, z = 0.72, 3.14
    f.shape("Enamel", [ell(u, z, 0.53, 0.29, 0, 360, 32)[:-1]], 0.050, (238, 238, 236), 0.4, back=0.0)                  # Mercato Mare: black oval, white rim
    f.shape("Enamel", [ell(u, z, 0.48, 0.245, 0, 360, 32)[:-1]], 0.054, (34, 34, 38), 0.35)
    for s in (1, -1):
        f.shape("Enamel", [ell(u, z + s * 0.27, 0.22, 0.09, 0, 360, 18)[:-1]], 0.047, (238, 238, 236), 0.4, back=0.0)
    f.box("Enamel", u - 0.55, u + 0.55, z - 0.085, z + 0.085, 0.05, 0.062, (240, 240, 238), 0.4)
    f.box("Enamel", u - 0.53, u + 0.53, z - 0.068, z + 0.068, 0.062, 0.064, (34, 34, 38), 0.35)
    sign("MERCATO MARE", f.place(u - 0.47, z - 0.045, 0.065), 0.09, 0.94, "Arial Bold.ttf", face=(244, 244, 242), depth=0.003)
    f.box("Enamel", 1.05, 1.38, 1.86, 2.10, 0.0, 0.02, (236, 236, 232), 0.4)
    f.quad("Enamel", 1.08, 1.35, 1.90, 2.06, 0.022, (110, 112, 114), 0.4)
    lathe("Stone", (31.98, -1.62), [(0.0, 1.62), (0.13, 1.66), (0.20, 1.82), (0.18, 2.00), (0.08, 2.10), (0.0, 2.11)], (206, 172, 118), 0.3, 18)       # the painted stone
    x, y = 30.35, -5.75                                                             # the valet's orange post
    beam((x, y, 0.03), (x, y, 1.0), 0.09, 0.09, (232, 112, 48), alpha=0.6)
    g = Facet((x - 0.075, y - 0.05), (x + 0.075, y - 0.05))
    g.box("Enamel", 0, 0.15, 0.78, 1.72, -0.01, 0.01, (48, 128, 84), 0.5, "oilrTB")
    for k, ch in enumerate("VALET"):
        sign(ch, g.place(0.035, 1.56 - 0.175 * k, 0.011), 0.12, 0.08, "Arial Bold.ttf", face=(244, 244, 240), depth=0.002)


def gingham(x, y, z=0.03, r=0.42, yaw=0.0, white=True, colour=(98, 118, 200)):
    """A table under a blue checked cloth, a white one laid over it cornerwise, set for lunch."""
    n, rows = 22, 6                          # checks of 3.8 cm, as on the real cloths
    s = 2 * r / n
    cy, sy = math.cos(yaw), math.sin(yaw)
    P = lambda u, v, w: V3(x + u * cy - v * sy, y + u * sy + v * cy, z + w)  # noqa: E731
    c0 = L(colour)
    pal = [L((246, 246, 246)), (L((246, 246, 246)) + c0) / 2, c0]
    t_ = 0.745
    for i in range(n):
        for j in range(n):
            a, b = -r + s * i, -r + s * j
            if white and max(abs(a), abs(a + s)) + max(abs(b), abs(b + s)) < r - 0.01:
                continue                                                                   # under the white cloth
            G.poly("Enamel", [P(a, b, t_), P(a + s, b, t_), P(a + s, b + s, t_), P(a, b + s, t_)], pal[i % 2 + j % 2], 0.85, want=Z)
    for k in range(4):
        t = PI / 2 * k
        o, q = (math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t))
        for i in range(n):
            wv = lambda i_: 0.026 * math.sin(i_ * 22.8 / n + k) * math.sin(PI * i_ / n)  # noqa: E731
            for j in range(rows):
                a0, a1 = -r + s * i, -r + s * (i + 1)
                e0, e1 = r + 0.036 * j / rows, r + 0.036 * (j + 1) / rows
                w0, w1 = 0.75 * j / rows, 0.75 * (j + 1) / rows
                pts = [(a0 * e0 / r, e0 + wv(i) * w0, t_ - s * j), (a1 * e0 / r, e0 + wv(i + 1) * w0, t_ - s * j), (a1 * e1 / r, e1 + wv(i + 1) * w1, t_ - s * (j + 1)), (a0 * e1 / r, e1 + wv(i) * w1, t_ - s * (j + 1))]
                pts = [(a, e + 0.0, w) for a, e, w in pts]
                qq = [P(o[0] * e + q[0] * a, o[1] * e + q[1] * a, w) for a, e, w in pts]
                nn = V3(o[0] * cy - o[1] * sy, o[0] * sy + o[1] * cy, 0.1)
                G.poly("Enamel", qq, pal[i % 2 + j % 2], 0.85, want=nn)
                if j >= rows - 3:
                    G.poly("Enamel", [p - nn * 0.01 for p in qq], pal[i % 2 + j % 2] * 0.8, 0.85, want=-nn)
    if white:
        w = L((248, 248, 246))
        G.poly("Enamel", [P(r, 0, t_ + 0.004), P(0, r, t_ + 0.004), P(-r, 0, t_ + 0.004), P(0, -r, t_ + 0.004)], w, 0.8, want=Z)
        for k in range(4):                                                             # its corners hang
            t = PI / 2 * k
            o, q = V3(math.cos(t), math.sin(t), 0), V3(-math.sin(t), math.cos(t), 0)
            R_ = lambda v: P(v[0], v[1], t_ + v[2])  # noqa: E731
            e = 0.40 * r
            G.poly("Enamel", [R_(o * r + Z * 0.004), R_(o * (r - e) + q * e + Z * 0.004), R_(o * (r - e) - q * e + Z * 0.004)], w, 0.8, want=Z)
            pts = [o * (r + 0.008) + q * e + Z * 0.002, o * (r + 0.008) - q * e + Z * 0.002, o * (r + 0.060) - Z * e * 0.95]
            nn = R_(o) - R_(o * 0)
            G.poly("Enamel", [R_(v) for v in pts], w * 0.96, 0.8, want=nn)
            G.poly("Enamel", [R_(o * r + q * e + Z * 0.004), R_(o * r - q * e + Z * 0.004), R_(o * (r + 0.008) - q * e + Z * 0.002), R_(o * (r + 0.008) + q * e + Z * 0.002)], w, 0.8, want=Z)
            G.poly("Enamel", [R_(o * (r - e) + q * e + Z * 0.0045), R_(o * r + q * e + Z * 0.0045), R_(o * r + Z * 0.0045)], w, 0.8, want=Z)
            G.poly("Enamel", [R_(o * (r - e) - q * e + Z * 0.0045), R_(o * r - q * e + Z * 0.0045), R_(o * r + Z * 0.0045)], w, 0.8, want=Z)
    lathe("Enamel", (x, y), [(0.22, z), (0.22, z + 0.02), (0.05, z + 0.06), (0.035, z + 0.10), (0.035, z + 0.70)], (40, 38, 38), 0.5, 10)
    for k in range(2):
        u, v = (-0.2, 0.05) if k else (0.2, -0.05)
        p = P(u, v, 0.752)
        lathe("Enamel", (p[0], p[1]), [(0.0, p[2]), (0.09, p[2] + 0.001), (0.115, p[2] + 0.012), (0.11, p[2] + 0.014), (0.0, p[2] + 0.007)], (246, 246, 244), 0.25, 14)
        p = P(u * 0.6, v + 0.17 * (1 if k else -1), 0.752)
        lathe("Enamel", (p[0], p[1]), [(0.028, p[2]), (0.034, p[2] + 0.11), (0.030, p[2] + 0.11), (0.0, p[2] + 0.02)], (206, 214, 218), 0.06, 7)
    p = P(0, 0.02, 0.752)
    lathe("Enamel", (p[0], p[1]), [(0.03, p[2]), (0.035, p[2] + 0.08), (0.0, p[2] + 0.082)], (70, 100, 150), 0.3, 8)
    clump((p[0], p[1], p[2] + 0.12), 0.06, 0.06, 0.05, 16, 0.055, greens=[(92, 124, 60), (240, 236, 226), (110, 142, 70)])


def around(x, y, z, angles, colour=WOOD, seat=(204, 176, 132), r=0.68, style="cafe"):
    for a in angles:
        t = math.radians(a + RNG.uniform(-8, 8))
        q = r + RNG.uniform(-0.03, 0.07)
        chair(x + q * math.cos(t), y + q * math.sin(t), t + PI + RNG.uniform(-0.18, 0.18), z, colour, seat, style)


def small_set(x, y, z, chairs, yaw, top=(236, 234, 228), colour=WOOD, seat=(204, 176, 132)):
    """A plain square table with a menu and two glasses, chairs at it."""
    a = 0.34
    rbox("Enamel", (x - a, y - a, z + 0.715), (x + a, y + a, z + 0.75), tone(top, 0.02), 0.4, 0.007, True)
    lathe("Enamel", (x, y), [(0.22, z), (0.22, z + 0.02), (0.035, z + 0.05), (0.03, z + 0.715)], (52, 52, 54), 0.45, 9)
    for k in range(2):
        lathe("Enamel", (x + (0.17 if k else -0.15), y + (0.1 if k else -0.12)), [(0.028, z + 0.75), (0.034, z + 0.86), (0.0, z + 0.80)], (206, 214, 218), 0.06, 7)
    box("Enamel", (x - 0.05, y - 0.01, z + 0.75), (x + 0.05, y + 0.01, z + 0.90), tone((206, 74, 56), 0.2), 0.4, "xXyYZ")
    around(x, y, z, [math.degrees(yaw) + 360.0 * k / chairs for k in range(chairs)], colour, seat, 0.64)


def marble(x, y, z=0.03):
    """The wing's square tables: a pale top with a gold rim on black iron."""
    a = 0.36
    rbox("Enamel", (x - a, y - a, z + 0.705), (x + a, y + a, z + 0.745), (196, 158, 92), 0.35, 0.006, True)
    G.poly("Marble" if False else "Enamel", [(x - a + 0.02, y - a + 0.02, z + 0.7462), (x + a - 0.02, y - a + 0.02, z + 0.7462), (x + a - 0.02, y + a - 0.02, z + 0.7462), (x - a + 0.02, y + a - 0.02, z + 0.7462)], tone((238, 236, 232), 0.015), 0.22, want=Z)
    lathe("Enamel", (x, y), [(0.035, z + 0.02), (0.035, z + 0.70), (0.16, z + 0.703)], (34, 34, 36), 0.45, 10)
    for k in range(4):
        t = PI / 4 + PI / 2 * k
        tube("Enamel", [(x, y, z + 0.09), (x + 0.30 * math.cos(t), y + 0.30 * math.sin(t), z + 0.018)], [0.028, 0.018], (34, 34, 36), 0.45, 6)


def terrace():
    """The hotel's tables under the three blue umbrellas, the wing's under tied cream ones."""
    for x, y in ((37.15, -4.05), (39.42, -4.15), (41.66, -3.86)):
        shade(x, y, 0.03, 1.52, 2.38, M.BLUE, 0.15, (206, 206, 202))
    ang = {0: (178, 2), 1: (90, 270), 2: (180, 0, 90)}
    for k, (x, y) in enumerate(((36.0, -3.05), (38.25, -3.05), (40.5, -3.0), (42.6, -3.0), (36.15, -5.05), (38.3, -5.1), (40.55, -5.05), (42.75, -5.0))):
        gingham(x, y, 0.03, 0.42, RNG.uniform(-0.06, 0.06), k % 3 != 2)
        black = k in (4, 6)
        around(x, y, 0.03, ang[k % 3], (40, 40, 42) if black else WOOD, (52, 52, 54) if black else (104, 128, 150))
    gingham(32.25, -3.45, 0.03, 0.42, 0.03, False)
    around(32.25, -3.45, 0.03, (180, 0), (40, 40, 42), (52, 52, 54))
    for k, x in enumerate((36.3, 38.0, 39.7, 41.4)):
        gingham(x, -1.15, FL, 0.40, 0.0, k % 2 == 0)
        around(x, -1.15, FL, (180, 0), WOOD, (196, 180, 150))
    for x in (37.7,):
        gingham(x, 0.95, FL, 0.40, 0.0, False)
        around(x, 0.95, FL, (180, 0), WOOD, (196, 180, 150))
    fan(35.80, -1.62, 2.10, FL, 0.30, 0.15)
    fan(35.80, -1.62, 1.50, FL, 0.30, -0.25)
    for x, y in ((6.62, -3.84), (9.37, -4.29), (14.75, -3.75), (15.15, -4.15)):
        parasol(x, y, 0.03, 2.62, False, (226, 218, 204))
    spots = ((5.87, -4.81, (90, 270)), (5.86, -3.10, (180, 0)), (8.23, -5.10, (180, 0)), (8.06, -3.30, (180, 0)), (10.6, -5.01, (180, 0)), (10.75, -3.15, (90, 270)), (13.5, -5.01, (180, 0)),
             (13.6, -3.1, (180, 0)), (17.32, -2.55, (180, 0)), (16.93, -4.97, (180, 0)))
    for x, y, a in spots:
        marble(x, y)
        around(x, y, 0.03, a, (40, 40, 42), (150, 112, 76), 0.64)
    for k, x in enumerate((5.6, 7.7, 9.8)):
        marble(x, -1.35, 0.42)
    for x, y, c in ((20.75, -4.9, (34, 36, 40)),):                                                    # the valet's stand under its black umbrella
        shade(x, y, 0.03, 1.15, 2.25, c, 0.16, (60, 60, 62))
        rbox("Enamel", (x - 0.28, y + 0.25, 0.03), (x + 0.28, y + 0.65, 1.08), (44, 46, 50), 0.5, 0.01)
        sign("VALET", Facet((x - 0.4, y - 1.066), (x + 0.4, y - 1.066)).place(0.12, 1.845, 0.004), 0.10, 0.56, "Arial Bold.ttf", face=(240, 240, 238), depth=0.002)
        g = Facet((x - 1.05, y - 0.55), (x - 0.45, y - 0.50))
        g.box("Enamel", 0, 0.60, 0.06, 1.16, -0.03, 0.03, (240, 240, 236), 0.4, "oilrTB")
        for t_, z_, h_, u0, w_ in (("VICTOR HOTEL", 0.98, 0.055, 0.09, 0.42), ("VALET", 0.62, 0.15, 0.06, 0.48), ("PARKING", 0.44, 0.11, 0.06, 0.48)):
            sign(t_, g.place(u0, z_, 0.031), h_, w_, "Times New Roman Bold.ttf", face=(44, 50, 78), depth=0.002)
        sign("VALET", Facet((x - 0.28, y + 0.248), (x + 0.28, y + 0.248)).place(0.10, 0.78, 0.0), 0.10, 0.36, "Arial Bold.ttf", face=(238, 238, 234), depth=0.004)


# --- The cafe garden at the corner (Cafe Americano, the hotel's too) ----------------------------------------------------------------
def cafe():
    ex = lambda y: 59.80 - 0.043 * (y + 1.45)  # noqa: E731
    # the white garden wall with its slots, round the corner and back along 12th Street
    t = 0.24
    P = Path.plan([(46.2, -1.45 + t), (46.2, -1.45), (50.42, -1.45), (50.42, -1.45 + t)])
    Q = Path.plan([(52.98, -1.45 + t), (52.98, -1.45), (59.80, -1.45, 0.25), (ex(D), D), (ex(D) - t, D), (59.80 - t, -1.45 + t)])
    def slotted(path, k, u0, n, pitch=0.62):
        s = [(path.S(k, u0 + pitch * j), path.S(k, u0 + 0.13 + pitch * j), 0.24, 0.90) for j in range(n)]
        return s
    sp = slotted(P, 1, 0.45, 6)
    wall(P, 0, P.length, 0.0, 1.38, sp)
    sq = slotted(Q, 1, 0.5, 9) + slotted(Q, 2, 1.0, 40, 0.70)
    wall(Q, 0, Q.length, 0.0, 1.38, sq, step=(1.4, 0.8))
    for path, ss in ((P, sp), (Q, sq)):
        for s in ss:
            reveal(path, s, 0.2)
            strip(path, s[0], s[1], s[2], s[3], -0.2, "Stucco", (104, 110, 98), 0.3)
        deck(path.outline(0.0), 1.38, dirty(WHITE, 0.2))
    # its moon gate
    cx, w, zt, r, y0, y1 = 51.70, 1.28, 2.50, 0.88, -1.62, -1.18
    outer = ell(cx, zt - w, w, w, 0, 180, 22) + [(cx - w, 0.0), (cx + w, 0.0)]
    n = 30
    zc = 1.22
    arc = ell(cx, zc, r, r, 0, 180, n)
    path_ = [(cx + w, 0.0), (cx + r, 0.0)]
    del path_
    f, g = Facet((0.0, y0), (70.0, y0)), Facet((70.0, y1), (0.0, y1))
    shape = ell(cx, zt - w, w, w, 0, 180, 22) + [(cx - w, 0.0), (cx - r, 0.0)] + arc[::-1] + [(cx + r, 0.0), (cx + w, 0.0)]
    f.shape("Stucco", [shape], 0.0, WHITE, 0.14)
    g.shape("Stucco", [[(70.0 - a, b) for a, b in shape][::-1]], 0.0, WHITE, 0.14)
    for a, b in zip(shape, shape[1:] + shape[:1]):
        if a[1] or b[1]:
            d = (b[0] - a[0], b[1] - a[1])
            G.poly("Stucco", [(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])], WHITE, 0.14, want=(d[1], 0, -d[0]))
    del outer
    # the pavilion: dark base, white grids, a ledge, a pale parapet with planting on it
    B = Path.plan([(45.5, 27.2), (45.5, 7.0), (57.35, 7.0, 1.6), (56.45, 27.2)])
    dark = (158, 158, 156)
    s1 = lambda x: B.S(1, x - 45.5)  # noqa: E731
    s2 = lambda y: B.S(2, (y - 7.0) * 1.001)  # noqa: E731
    holes = [(s1(46.1), s1(48.6), 0.05, 3.5), (s1(49.0), s1(52.0), 0.9, 3.5), (s1(52.4), s1(55.3), 0.9, 3.5), (s2(13.0), s2(17.85), 1.55, 3.5), (s2(18.7), s2(23.05), 1.55, 3.5), (s2(24.2), s2(26.35), 0.05, 3.45)]
    wall(B, 0, B.length, 0.0, 4.0, holes, colour=dark, foot=False, step=(1.2, 1.2))
    wall(B, 0, B.length, 4.0, 5.55, colour=(212, 208, 200), foot=False, step=(1.0, 0.8))
    for h in holes:
        reveal(B, h, 0.10, dark)
        q = B.facet(h[0], h[1], -0.10)
        bars(q, 0, q.L, h[2], h[3], (1,) * max(2, round(q.L / 0.75)), rows=3 if h[2] > 0.5 else 4, frame=(238, 240, 238), lit=True, style="dark")
    ledge(B, B.S(1, 0.1), B.S(2, 20.0), 3.98, 4.16, 0.55, (240, 240, 236))
    parapet(B, 0, B.length, 4.95, 5.55, 0.25, (212, 208, 200))
    deck(B.outline(-0.2), 4.95, (180, 160, 136))
    F = Facet((45.5, 7.0), (57.0, 7.0))
    sign("CAFE AMERICANO", F.place(1.70, 4.98, 0.02), 0.40, 2.70, "Arial Black.ttf", face=(34, 34, 36), depth=0.05)
    G2 = B.facet(s2(12.4), s2(17.2), 0.0)
    sign("CAFE AMERICANO", G2.place(0.2, 4.28, 0.02), 0.36, 4.2, "Arial Black.ttf", face=(34, 34, 36), depth=0.05)
    for a, b, c, d in ((45.8, 7.25, 55.6, 7.75), (56.25, 9.4, 56.8, 17.0)):
        hedge(a, b, c - (0.35 if d > 10 else 0), d, 5.0, 1.35, 90, 0.14)
    # a tan shade sail over the roof tables, on poles
    tips = [V3(44.36, 5.4, 7.0), V3(51.28, 7.65, 8.80), V3(55.2, 14.5, 8.0), V3(47.0, 19.5, 8.3)]
    for p in tips[1:]:
        tube("Enamel", [(p[0], p[1], 4.9), p + Z * 0.12], 0.06, (214, 214, 210), 0.4, 10)
    tube("Enamel", [(W, 5.4, 7.1), tips[0]], 0.02, STEEL, 0.4, 6)
    m = 8
    at = lambda i, j: (tips[0] * (1 - i / m) + tips[1] * i / m) * (1 - j / m) + (tips[3] * (1 - i / m) + tips[2] * i / m) * j / m - Z * 0.55 * math.sin(PI * i / m) * math.sin(PI * j / m)  # noqa: E731
    pull = lambda i, j: at(m / 2 + (i - m / 2) * (1 - 0.16 * math.sin(PI * j / m)), m / 2 + (j - m / 2) * (1 - 0.16 * math.sin(PI * i / m)))  # noqa: E731
    for i in range(m):
        for j in range(m):
            q = [pull(i, j), pull(i + 1, j), pull(i + 1, j + 1), pull(i, j + 1)]
            for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                G.poly("Fabric", tri, (206, 180, 138), 0.5, want=Z)
                G.poly("Fabric", [p - Z * 0.006 for p in tri], (206, 180, 138), 0.5, want=-Z)
    # the low block behind
    C = Path.plan(rect(45.5, 27.2, 56.4, D - 0.1))
    ch = [(C.S(2, 2.2), C.S(2, 3.3), 0.05, 2.25), (C.S(2, 6.0), C.S(2, 7.6), 1.5, 2.7)]
    wall(C, 0, C.length, 0, 6.3, ch, colour=(186, 185, 182), step=(1.5, 1.3), dirt=1.5)
    steel_door(C, ch[0], (146, 146, 144))
    punched(C, ch[1], False)
    parapet(C, 0, C.length, 5.75, 6.3, 0.22)
    deck(C.outline(-0.2), 5.75, (206, 204, 198))
    rooftop(48.0, 30.0, 5.75, 1.9, 1.2, 1.1)
    rooftop(52.0, 32.0, 5.75, 1.9, 1.2, 1.1)
    # garden: tables, planting; lime umbrellas on the walk
    lime = M.LIME
    for x, y in ((46.75, -4.55), (49.05, -4.4), (51.4, -4.5), (53.7, -4.4), (56.0, -4.45)):
        shade(x, y, 0.03, 1.42, 2.40, lime, 0.16, (206, 206, 202))
        for dx in (-0.55, 0.62):
            small_set(x + dx, y + (0.75 if dx > 0 else -0.72), 0.03, 2, RNG.choice((0.0, 0.1, 1.5)), (244, 244, 240), (176, 134, 82), (206, 170, 112))
    for x, y in ((47.6, 1.6), (50.0, 3.8), (54.6, 2.0), (52.2, 5.0)):
        small_set(x, y, 0.03, 2, RNG.uniform(0, 3.1), (244, 244, 240), (176, 134, 82), (206, 170, 112))
    for x, y in ((54.6, 2.8), (49.0, 2.7)):
        shade(x, y, 0.03, 1.6, 2.5, lime, 0.16, (206, 206, 202))
    for a, b, c, d in ((46.5, -1.15, 48.9, -0.65), (53.4, -1.15, 56.2, -0.65), (57.8, -1.1, 59.2, -0.5)):
        hedge(a, b, c, d, 0.05, 1.55, 130, 0.15, greens=[(74, 116, 48), (94, 138, 56), (60, 98, 42)])
    for y in (1.0, 5.0, 9.0, 13.0, 17.0, 21.0):
        clump((ex(y) - 0.85, y, 0.85), 0.55, 1.7, 0.85, 130, 0.21, greens=[(74, 116, 48), (94, 138, 56), (60, 98, 42)])
    broadleaf(58.6, 6.6, 0.05, 2.6, 10)
    broadleaf(58.2, 15.4, 0.05, 2.9, 10)
    for x, y, r_ in ((59.35, -3.70, 0.62), (60.25, -2.95, 0.50), (58.2, -2.55, 0.46)):                           # full pots at the corner
        ribbed(x, y, 0.03, 0.36, 0.52, (150, 138, 124), 0.78)
        bush((x, y, 0.85), (r_, r_ * 0.95, r_ * 0.85), [(118, 154, 66), (98, 136, 56), (140, 172, 82)], 0.22, "small", 1.9)
    bush((56.4, -7.35, 0.30), (1.25, 0.62, 0.62), [(82, 122, 48), (98, 138, 56), (70, 106, 42)], 0.20, "small", 1.7, 0.0)
    rbox("Enamel", (45.30, -3.72, 0.03), (45.84, -3.30, 1.05), (96, 62, 42), 0.5, 0.012)
    menu_stand(45.4, -4.7, 0.1)


# --- Planting, ground ---------------------------------------------------------------------------------------------------------------
KERB_PALMS = [(31.18, -6.30, 9.8, (-0.25, 0.10), 3.1), (-0.55, -6.45, 9.2, (-0.45, 0.35), 2.9), (52.6, -7.35, 9.0, (0.30, -0.25), 2.9)]


def palms():
    for x, y, h, lean, fr in KERB_PALMS:
        coconut(x, y, h, lean, fr, 18 if 30 < x < 40 else 14)
    for base, heart in (((1.95, -1.45, 0.05), (1.75, -1.75, 6.6)), ((2.75, -1.25, 0.05), (2.95, -1.40, 7.5)), ((3.55, -1.55, 0.05), (3.80, -1.95, 6.2))):
        slender_palm(base, heart, 0.85)
    x, y, h, lean, _ = KERB_PALMS[0]                                                    # lights wound on the trunk
    at = lambda z: V3(x + lean[0] * z / h * (1 - 0.55 * (1 - z / h)), y + lean[1] * z / h * (1 - 0.55 * (1 - z / h)), z)  # noqa: E731
    r = lambda z: (0.17 * math.exp(-z / 0.45) + 0.125 - 0.035 * z / h) * (0.9 + 0.025 * h) + 0.014  # noqa: E731
    n = 150
    pts = [at(0.3 + 4.6 * i / n) + V3(math.cos(0.5 * i), math.sin(0.5 * i), 0) * r(0.3 + 4.6 * i / n) for i in range(n + 1)]
    tube("Enamel", pts, 0.006, (30, 44, 34), 0.7, 3)
    for i in range(0, n, 4):
        o = pts[i] - at(pts[i][2])
        o /= np.linalg.norm(o)
        s = np.cross(o, Z)
        c = pts[i] + o * 0.010
        ring = [c + (s * math.cos(a) + Z * math.sin(a)) * 0.014 for a in (0, PI / 2, PI, 3 * PI / 2)]
        for j in range(4):
            G.poly("Neon", [ring[j], ring[(j + 1) % 4], c + o * 0.022], (255, 226, 170), 1.0, want=o)


def grounds():
    x0, _, x1, y1 = M.LOT
    walk_round(x0, y1, -1.0, 57.9, True, 2.6, M.WALK, 1.52, paint=(232, 178, 74), painted=60.0)
    grey = (176, 172, 164)
    tiles(x0, -1.0, WX0, y1, 0.03, 1.1, (grey,), 0.005)
    tiles(WX0, -1.0, 4.5, WYP, 0.03, 1.1, ((206, 200, 190),), 0.005)
    tiles(W, -1.0, 57.9, 7.0, 0.03, 0.8, ((192, 184, 170), (184, 176, 162)), 0.005)
    tiles(W, 7.0, 45.5, y1, 0.03, 0.9, (grey,), 0.005)
    tiles(56.3, 7.0, 57.9, y1, 0.03, 0.8, (grey,), 0.005)
    clump((2.7, -1.45, 0.22), 1.1, 0.35, 0.22, 150, 0.14)
    lathe("Stone", (24.6, -6.9), [(0.31, 0.032), (0.29, 0.034), (0.0, 0.0345)], (120, 100, 90), 0.35, 22)
    for a, b in ((14.0, -7.4), (37.6, -7.3)):
        G.poly("Stone", [(a, b, 0.034), (a + 0.6, b, 0.034), (a + 0.6, b + 0.4, 0.034), (a, b + 0.4, 0.034)], (140, 124, 112), 0.35, want=Z)
    for px, py, *_ in KERB_PALMS:
        G.poly("Ground", [(px - 0.55, py - 0.6, 0.035), (px + 0.55, py - 0.6, 0.035), (px + 0.55, py + 0.6, 0.035), (px - 0.55, py + 0.6, 0.035)], (112, 92, 70), 0.95, want=Z)
        for _ in range(12):
            a, r = RNG.uniform(0, 6.28), RNG.uniform(0.22, 0.45)
            clump((px + r * math.cos(a), py + r * math.sin(a), 0.08), 0.07, 0.07, 0.06, 7, 0.09, greens=[(92, 132, 56), (120, 150, 70)])
    G.poly("Stone", [(x0, y1, -0.14), (57.9, y1, -0.14), (57.9, y1, 0.017), (x0, y1, 0.017)], (150, 142, 132), 0.3, want=(0, 1, 0))
    G.poly("Stone", [(x0, -1.0, -0.14), (x0, y1, -0.14), (x0, y1, 0.017), (x0, -1.0, 0.017)], (150, 142, 132), 0.3, want=(-1, 0, 0))


def model():
    for part in (tower, name, wing, pizza, shops, moongate, pooldeck, canopy, porch, doorway, terrace, cafe, palms, grounds):
        part()
        if os.environ.get("BL_COUNT"):
            print("COUNT", part.__name__, G.count())


V = standard_views(W, H, D)
V["day"] = dict(eye=(52.0, -31.0, 1.8), at=(24.5, 2.0, 11.0), fov=52)
V["front"] = dict(eye=(24.0, -62.0, 7.0), at=(24.0, 0.0, 12.6), fov=30)
V["street"] = dict(eye=(12.0, -10.4, 1.7), at=(33.0, -0.5, 7.6), fov=62)
V["close"] = dict(eye=(39.8, -9.6, 1.65), at=(36.0, 0.0, 3.3), fov=54)
V["left"] = dict(eye=(-34.0, 6.0, 17.0), at=(6.0, 18.0, 10.0), fov=56)
V["north"] = dict(eye=(92.0, 8.0, 15.0), at=(43.0, 17.0, 11.0), fov=46)
V["south"] = dict(eye=(-24.0, -20.0, 13.0), at=(18.0, 12.0, 9.0), fov=54)
V["aerial"] = dict(eye=(66.0, -40.0, 44.0), at=(26.0, 12.0, 8.0), fov=46)
V["above"] = dict(eye=(20.0, -16.0, 74.0), at=(27.0, 17.0, 4.0), fov=44)
V["back"] = dict(eye=(14.0, D + 42.0, 20.0), at=(24.0, D, 11.0), fov=50)
V["court"] = dict(eye=(19.0, -11.0, 2.4), at=(19.5, 6.0, 5.2), fov=62)
V["deck"] = dict(eye=(27.5, -4.0, 13.5), at=(17.0, 16.0, 6.0), fov=60)
V["door"] = dict(eye=(34.0, -7.6, 1.7), at=(34.2, 1.0, 2.6), fov=56)
V["letters"] = dict(eye=(34.0, -9.5, 2.6), at=(37.3, -1.5, 5.4), fov=42)
V["corner"] = dict(eye=(70.0, -16.0, 2.0), at=(48.0, 6.0, 7.0), fov=52)
V["wing"] = dict(eye=(7.0, -11.6, 1.8), at=(7.6, 0.0, 4.6), fov=70)
V["match"] = M.CAMERAS["S3"]
for k_, v_ in M.CAMERAS.items():
    V["match_" + k_] = v_
run(model, V, clear={i for i, *_ in deco.neighbours(M, 90)} if os.environ.get("BL_CLEAR") else ())
