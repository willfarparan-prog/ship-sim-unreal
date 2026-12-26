"""The Starlite Hotel, 750 Ocean Drive, in Blender: sizes and sources are in starlite.py.

  Tools/landmarks/bl.sh starlite [--reuse] [--draft] [--audit] --render day front street close night night_street night_close match
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import starlite as M  # noqa: E402
from deco_kit import *  # noqa: E402,F403
from deco_kit import G, RNG, deco, np, math, PI, Z, _dense, _lay_out, _trim, tube_loops  # noqa: E402

W, D, H, TOP = M.W, M.D, M.H, M.TOP
T, B, LG, GR = M.TOWER, M.BOX, M.LEDGE, M.GROUND
FL, HEAD, SHOP_HEAD = M.FLOOR, M.HEAD, 2.42
R1, R2 = M.ROOF, M.ROOF + 0.35
begin(M, seed=1952, wall=M.WALL, trim=M.WALL, frame=M.FRAME, glass=(112, 126, 134), lit=0.28, roof=(206, 205, 198),
      drips=(TOP, M.BANDS[2][0], M.BANDS[1][0], M.BANDS[0][0]))

BODY = Path.plan([(0, D), (0, 0), (W, 0), (W, D)])
south = lambda y: BODY.S(0, D - y)  # noqa: E731
front = lambda x: BODY.S(1, x)  # noqa: E731
north = lambda y: BODY.S(2, y)  # noqa: E731
rear = lambda x: BODY.S(3, W - x)  # noqa: E731
F0 = Facet((0, 0), (W, 0))              # the front's plane: u = x
WHITE, STEEL, BLACK = (240, 241, 239), (178, 180, 182), (30, 30, 32)


# --- Pieces ------------------------------------------------------------------------------------------------
def cut(r, holes):
    """A rectangle (a, b, c, d) less the holes: what is left, in rectangles."""
    out = [r]
    for h in holes:
        nxt = []
        for a, b, c, d in out:
            x0, x1, z0, z1 = max(a, h[0]), min(b, h[1]), max(c, h[2]), min(d, h[3])
            if x0 >= x1 - 1e-6 or z0 >= z1 - 1e-6:
                nxt.append((a, b, c, d))
                continue
            nxt += [q for q in ((a, x0, c, d), (x1, b, c, d), (x0, x1, c, z0), (x0, x1, z1, d)) if q[1] - q[0] > 0.012 and q[3] - q[2] > 0.012]
        out = nxt
    return out


def tiled(ss, zs, colour, holes=(), joint=0.016, proud=0.012, path=BODY, spread=0.02):
    """Square-edged tiles standing on their painted joints: at the lines ss along the path, zs up."""
    e = joint / 2
    for a, b in zip(ss[:-1], ss[1:]):
        for c, d in zip(zs[:-1], zs[1:]):
            col = tone(colour, spread, 0.006)
            for q in cut((a + e, b - e, c + e, d - e), holes):
                m = weather(col, (q[0] + q[1]) / 2, (q[2] + q[3]) / 2, amount=0.8)
                box_s(path, *q, 0.0, proud, "Stucco", m, 0.12)


def slider(f, u0, u1, z0, z1, d=0.0, alpha=None, style=None, frame=None, posts=2):
    """A white aluminium sliding window: two sashes, one behind the other."""
    c = tone(frame or M.FRAME, 0.015, 0.004)
    a = room(None, style or RNG.choices(("dark", "blind", "curtain"), (60, 18, 22))[0]) if alpha is None else alpha
    w, t = 0.04, 0.034
    frame_(f, u0, u1, z0, z1, d, w, 0.075, c, 0.35)
    m = (u0 + u1) / 2
    for lo, hi, dd in ((u0 + w, m + t / 2, d + 0.036), (m - t / 2, u1 - w, d + 0.010)):
        frame_(f, lo, hi, z0 + w, z1 - w, dd, t, 0.024, c, 0.35)
        pane(f, lo + t, hi - t, z0 + w + t, z1 - w - t, dd + 0.008, a, tip=0.006)


def louvre(f, u0, u1, z0, z1, d=0.0, colour=(214, 214, 210), out=0.03, n=None):
    """A grille of slats over a dark hole."""
    f.quad("Enamel", u0, u1, z0, z1, d + 0.004, (52, 52, 52), 0.7)
    frame_(f, u0, u1, z0, z1, d, 0.025, out, colour, 0.5)
    for a, b in ((u0, u0 + 0.025), (u1 - 0.025, u1)):                         # (the kit's frame leaves its corners open above and below)
        f.box("Enamel", a, b, z0, z1, d, d + out, colour, 0.5, "TB")
    n = n or max(3, round((z1 - z0) / 0.045))
    for k in range(n):
        z = z0 + 0.025 + (z1 - z0 - 0.05) * (k + 0.25) / n
        h = (z1 - z0 - 0.05) / n * 0.55
        f.box("Enamel", u0 + 0.025, u1 - 0.025, z, z + h, d + 0.004, d + out * 0.75, colour, 0.5, "oTB")


def bends(loop, r=0.02):
    """A closed loop with its corners rounded, as glass is bent (the kit's tube cannot turn a sharp one)."""
    loop = [q for k, q in enumerate(loop) if math.dist(q, loop[k - 1]) > 1e-4]
    out, n = [], len(loop)
    for k in range(n):
        a, b, c = (np.array(loop[(k + j) % n]) for j in (-1, 0, 1))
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


def channel(ch, place, h, w, sw=0.21, depth=0.08, colour=M.RED, r=0.0115, back=False, face=(212, 214, 216), side=(228, 230, 231)):
    """An open channel letter with a glass tube following its outline from inside."""
    sign(ch, place, h, w, face=face, side=side, depth=depth, sw=sw, rim=(216, 218, 220), back=back, alpha=0.35)
    glyphs, width = _lay_out(ch, sw, 0.16, 0.78)
    sx = w / width
    for off, strokes in glyphs:
        for line, closed in strokes:
            for lp in tube_loops(line, closed, sw):
                lp = _trim([tuple(q) for q in lp[:-1]], sw * 0.17, 1 - sw * 0.17)
                pts = bends([((q[0] + off) * sx, q[1] * h) for q in lp], 0.018)
                if len(pts) > 2:
                    neon([place(u, v, depth + 0.018) for u, v in pts], colour, r, True, 5)


def prismed(outline, z0, z1, colour, kind="Stucco", e=0.012, wear=0.12, under=None, top=None, alpha=0.12):
    """A slab over a plan outline, its edges eased, its faces streaked."""
    P = Path.plan(outline, arris=0.012)
    band(P, 0, P.length, [(-e, z0), (0, z0 + e), (0, z1 - e), (-e, z1)], colour, kind, wear=wear, alpha=alpha)
    deck(P.outline(-e), z1, dirty(top or colour, 0.14), kind, 0.2)
    deck(P.outline(-e), z0, under or colour, kind, alpha, down=True)


# --- The walls --------------------------------------------------------------------------------------------------
TX = [front(T["inner"] + (T["right"] - T["inner"]) * k / 6) for k in range(7)]
TZ = [T["top"] - M.TILE * k for k in range(25, -1, -1)]              # joints, from below the walk to the frame
TY = [north(0.10 + (T["strip"] - 0.10) * k / 6) for k in range(7)]


def walls():
    holes, make = [], []
    look = iter(((False, "dark"), (False, "dark"), (False, "dark"), (True, "dark"), (False, "dark"), (True, "dark")))
    for (b0, b1), (g0, g1) in zip(M.BANDS, M.GLASS):                       # the front's windows (dark by day; two lit in the night pictures)
        for a, b in M.WINDOWS:
            h = (front(a), front(b), g0, g1)
            holes.append(h)
            make.append((h, 0.065, room(*next(look))))
    for i, base in enumerate(M.NORTH_FLOORS):                              # the north side's
        for y0, y1, lo, hi, ac in M.NORTH:
            h = (north(y0), north(y1), base + lo, base + hi)
            holes.append(h)
            make.append((h, 0.10, None))
            if ac and RNG.random() < 0.85:
                f = Facet((W, ac - 0.6), (W, ac + 0.1))
                ac_unit(f, 0.35, base - 0.42, 0.62, 0.36, 0.16)
        for y0, y1, lo, hi in ((3.4, 5.2, 0, 1.05), (8.0, 9.8, 0, 1.05), (12.4, 13.1, 0.45, 1.05), (15.0, 16.8, 0, 1.05), (19.6, 21.4, 0, 1.05), (24.6, 25.3, 0.45, 1.05), (27.4, 29.2, 0, 1.05), (33.4, 35.2, 0, 1.05)):
            h = (south(y1), south(y0), base + lo, base + hi)               # the south side: est, the Boulevard hides it
            holes.append(h)
            make.append((h, 0.10, None))
            if hi - lo > 1 and RNG.random() < 0.8:
                louvre(BODY.facet(south((y0 + y1) / 2 + 0.36), south((y0 + y1) / 2 - 0.36)), 0, 0.72, base - 0.50, base - 0.12)
        # the alley: a column of wide sliders each side, the stair's between them half a floor off (A1, A2)
        for x0, x1, z0, z1 in ((1.1, 2.95, base, base + 1.05), (8.9, 10.7, base, base + 1.05), (3.9, 4.5, base + 0.4, base + 1.0), (7.75, 8.2, base + 0.4, base + 1.0), (5.55, 6.75, base - 1.45, base - 0.40)):
            h = (rear(x1), rear(x0), z0, z1)
            holes.append(h)
            make.append((h, 0.10, None))
    for y0, y1, lo, hi in ((11.9, 13.4, 1.35, 2.3), (20.2, 21.9, 1.35, 2.3), (29.2, 30.9, 1.35, 2.3)):
        h = (north(y0), north(y1), lo, hi)
        holes.append(h)
        make.append((h, 0.10, None))
    for y0, y1 in ((5.0, 6.5), (13.0, 14.4), (22.0, 23.5)):
        h = (south(y1), south(y0), 1.25, 2.3)
        holes.append(h)
        make.append((h, 0.10, None))
    h = (rear(3.0), rear(1.0), 1.0, 2.25)
    holes.append(h)
    make.append((h, 0.10, None))
    doors = [(north(5.15), north(6.10), 0.05, 2.25), (north(18.2), north(19.1), 0.46, 2.55),
             (south(3.1), south(2.2), 0.05, 2.15), (rear(5.0), rear(4.0), 0.05, 2.25), (rear(8.0), rear(7.1), 0.05, 2.2), (rear(9.3), rear(8.4), 0.05, 2.2)]
    shops = [(front(GR["shop"][0]), front(GR["shop"][1]), FL, SHOP_HEAD), (front(GR["narrow"][0]), front(GR["leaf"][1]), FL, SHOP_HEAD), (front(GR["gwin1"][0]), front(GR["gwin2"][1]), FL, HEAD)]
    holes += doors + shops

    paint = [(TX[0], TX[-1], 0, H, M.JOINT), (north(0.0), TY[-1], 0, H, M.JOINT), (0, 0, 0, 0, M.WALL),
             (front(0.0), front(T["inner"]), 0, LG["z0"], M.MJOINT)]
    for (g0, g1), (b0, b1) in zip(M.GLASS, M.BANDS):
        paint.append((front(M.BAND_X), front(T["x0"]), g0, g1, M.JOINT))
    paint = [p for p in paint if p[1] > p[0]]
    f0, f1 = front(-0.02), north(T["back"])
    wall(BODY, f0, f1, 0, TOP, holes, paint=paint)
    wall(BODY, f1, BODY.length, 0, TOP, holes, step=(0.8, 0.8))
    wall(BODY, 0, f0, 0, TOP, holes, step=(0.8, 0.8))
    strip(BODY, 0, BODY.length, -0.35, 0.001, 0.0, "Stucco", dirty(M.WALL, 0.3), 0.3)       # below the walk, wherever that lies
    wall(BODY, front(T["x0"]), f1, TOP, H, (), paint=[(TX[0], TY[-1], TOP, H, M.JOINT)], foot=False)
    wall(BODY, f1, BODY.length, TOP, M.TOP_BACK, (), foot=False, step=(1.2, 0.6))
    wall(BODY, 0, south(M.TERRACE), TOP, M.TOP_BACK, (), foot=False, step=(1.2, 0.6))
    for h, deep, st in make:
        reveal(BODY, h, deep)
        f = BODY.facet(h[0], h[1], -deep)
        slider(f, 0, f.L, h[2], h[3], 0.0, st)
        if deep > 0.08:
            sill(BODY, h[0], h[1], h[2], 0.04, 0.05, 0.08, M.WALL, 0.03)
    # service doors
    for k, h in enumerate(doors):
        reveal(BODY, h, 0.12)
        f = BODY.facet(h[0], h[1], -0.11)
        if k == 3:                                                                # an open doorway on the alley
            f.quad("Stucco", 0, f.L, h[2], h[3], 0, (34, 32, 30), 0.4)
            continue
        c = tone((196, 200, 200), 0.03)
        frame_(f, 0, f.L, h[2], h[3], -0.005, 0.05, 0.06, c, 0.5)
        f.quad("Enamel", 0.05, f.L - 0.05, h[2], h[3] - 0.05, 0.004, c, 0.5)
        f.box("Enamel", f.L - 0.17, f.L - 0.13, h[2] + 0.9, h[2] + 1.05, 0.004, 0.05, STEEL, 0.3)
        if k == 4:
            f.box("Enamel", 0.25, 0.65, 1.55, 1.75, 0.004, 0.012, (36, 80, 160), 0.4)


def bands():
    """The turquoise: a frame round each row of windows, and the tower's."""
    for (b0, b1), (g0, g1), k in zip(M.BANDS, M.GLASS, range(3)):
        a, e = front(M.BAND_X), front(T["x0"])
        band(BODY, a, e, [(0, g1), (0.045, g1), (0.045, b1 - 0.012), (0.033, b1), (0, b1 + 0.003)], M.TURQ, wear=0.16)
        band(BODY, a, e, [(0, b0), (0.045, b0), (0.045, g0 - 0.012), (0.033, g0), (-0.05, g0 + 0.003)], M.TURQ, wear=0.16)
        box_s(BODY, a, front(M.WINDOWS[0][0]), g0, g1, 0, 0.045, "Stucco", tone(M.TURQ, 0.01), 0.12, "olr")
        zm = g0 + (g1 - g0) * 0.5
        for cols in M.PANEL_COLS:                                                # the lilac tiles between the windows
            tiled([front(x) for x in cols], [g0 + 0.004, zm, g1 - 0.002], M.LILAC, proud=0.014)
    sides = [(front(T["x0"]), TX[0], LG["z1"] - 0.02, H), (TX[-1], TY[0], 0.0, H), (TY[-1], north(T["back"]), 0.0, H)]
    for a, b, z0, z1 in sides:
        wall(BODY, a, b, z0, z1, (), M.TURQ, d=0.045, drips=(H,), step=(0.4, 0.55))
        end_s(BODY, a, z0, z1, 0, 0.045, "Stucco", M.TURQ, left=True)
        end_s(BODY, b, z0, z1, 0, 0.045, "Stucco", M.TURQ, left=False)
    for a, b in ((TX[0], TX[-1]), (TY[0], TY[-1])):
        wall(BODY, a, b, T["top"], H, (), M.TURQ, d=0.045, drips=(H,), foot=False, step=(0.4, 0.4))
        flat_s(BODY, a, b, 0, 0.045, T["top"], "Stucco", L(M.TURQ) * 0.92, down=True)
    # the tower's tiles
    x = [(front(B["x0"]), north(B["back"]), z0 + 0.02, z1 - 0.02) for z0, z1 in M.BOX_Z]
    tiled(TX, [z for z in TZ if z > HEAD - 0.05], M.LILAC, x + [(front(GR["gwin1"][0]), front(GR["gwin2"][1]), 0, HEAD)])
    grilles = [(north(0.34), north(1.12), z0 - 0.56, z0 - 0.16) for z0, _ in M.BOX_Z]
    tiled(TY, [0.012] + [z for z in TZ if z > 0.2], M.LILAC, x + grilles)
    for a, b, z0, z1 in grilles:
        louvre(BODY.facet(a, b), 0, b - a, z0, z1, 0.0, (206, 206, 202), 0.05)


def box_windows():
    """Three pink boxes that step off the tower's corner, glazed on two sides."""
    x0, x1, p, yb, (y0, y1) = B["x0"], B["x1"], B["out"], B["back"], B["side"]
    for (z0, z1), how in zip(M.BOX_Z, ((False, "dark"), (True, "dark"), (True, "dark"))):
        def ell(e):
            return [(x0 - e, 0.0), (x0 - e, -p - e), (x1 + e, -p - e), (x1 + e, yb + e), (W, yb + e), (W, 0.0)]
        lo, hi = z0 + 0.15, z1 - 0.10
        prismed(ell(0.035), z0, lo, M.PINK, wear=0.10)
        prismed(ell(0.025), hi, z1, M.PINK, wear=0.16)
        c = tone(M.PINK, 0.01)
        box("Stucco", (x0, -p, lo - 0.01), (x0 + 0.085, 0.0, hi + 0.01), c, 0.12, "xXy")
        box("Stucco", (W, y1, lo - 0.01), (x1, yb, hi + 0.01), c, 0.12, "XyY")
        post = tone(WHITE, 0.01)
        box("Enamel", (x1 - 0.075, -p, lo - 0.01), (x1, y0, hi + 0.01), post, 0.35, "xXyY")
        a = room(*how)
        f = Facet((x0 + 0.085, -p + 0.075), (x1 - 0.075, -p + 0.075))
        slider(f, 0, f.L, lo, hi, 0.0, a)
        f = Facet((x1 - 0.085, y0), (x1 - 0.085, y1))
        slider(f, 0, f.L, lo, hi, 0.0, a)


# --- Ledge and signs --------------------------------------------------------------------------------------------------
def ledge_():
    x0, x1, p, z0, z1 = LG["x0"], LG["x1"], LG["out"], LG["z0"], LG["z1"]
    out = [(x0, 0.30), (x0, -p), (x1, -p), (x1, 0.0), (0.0, 0.0), (0.0, 0.30)]
    prismed(out, z0, z1, M.LEDGE_PINK, wear=0.22, under=(236, 234, 230))
    inn = [(x0 + 0.10, 0.20), (x0 + 0.10, -p + 0.13), (x1 - 0.10, -p + 0.13), (x1 - 0.10, 0.0), (0.0, 0.0), (0.0, 0.20)]
    P = Path.plan(inn, arris=0.0)
    strip(P, 0, P.length, z0 - 0.045, z0 + 0.002, 0, "Stucco", (232, 230, 226))
    deck(inn, z0 - 0.045, (238, 236, 232), "Stucco", 0.12, down=True)
    zs = z0 - 0.045
    for x in (1.15, 3.55, 5.55, 7.45):                                             # small floods and spots under it
        f = Facet((x - 0.11, -p + 0.32), (x + 0.11, -p + 0.32))
        f.box("Enamel", 0, 0.22, zs - 0.15, zs - 0.03, -0.09, 0.0, (60, 60, 62), 0.5, "oilrTB")
        f.quad("Enamel", 0.02, 0.20, zs - 0.135, zs - 0.045, 0.002, (206, 208, 204), 0.2)
        tube("Enamel", [f.at(0.11, zs, -0.05), f.at(0.11, zs - 0.03, -0.05)], 0.012, (60, 60, 62), 0.5, 6)
    for x in (0.7, 2.4, 4.6, 6.4, 6.75, 7.95):
        lathe("Enamel", (x, -0.45), [(0.0, zs - 0.16), (0.05, zs - 0.16), (0.055, zs - 0.08), (0.03, zs - 0.04), (0.03, zs)], WHITE, 0.4, 10)
        lathe("Neon", (x, -0.45), [(0.0, zs - 0.163), (0.04, zs - 0.162)], (255, 236, 214), 0.5, 10)
    tube("Enamel", [(0.1, -0.10, zs - 0.012), (4.0, -0.10, zs - 0.014), (7.9, -0.10, zs - 0.012), (8.25, -0.06, zs - 0.10)], 0.012, (150, 150, 152), 0.5, 6)


def star(f, u, z, r, d, colour):
    pts = [(u + (r if k % 2 == 0 else r * 0.42) * math.sin(PI * k / 5), z + (r if k % 2 == 0 else r * 0.42) * math.cos(PI * k / 5)) for k in range(10)]
    neon([f.at(q[0], q[1], d) for q in bends(pts, 0.015)], colour, 0.010, True, 5)


def signs():
    # STARLITE HOTEL on the ledge
    q = M.SIGN
    f = Facet((0, q["y"] + 0.08), (W, q["y"] + 0.08))
    for ch, a, b in q["letters"]:
        channel(ch, f.place(a, q["z"]), q["h"], b - a, 0.21 if ch != "I" else 0.21, back=True)
        for u in (a + 0.05, b - 0.05):
            tube("Enamel", [f.at(u, LG["z1"] - 0.01, -0.02), f.at(u, q["z"] + 0.10, -0.02)], 0.008, STEEL, 0.4, 5)
        tube("Enamel", [f.at((a + b) / 2, LG["z1"], -0.02), f.at((a + b) / 2, LG["z1"] + 0.04, -0.06), f.at((a + b) / 2, LG["z1"] + 0.012, -0.22)], 0.006, (70, 70, 72), 0.6, 5)
    a, b = q["letters"][9][1:]
    f.tube("Enamel", [((a + b) / 2, q["z"] + 0.26, 0.085), ((a + b) / 2 + 0.01, q["z"] + 0.41, 0.085)], 0.013, (206, 208, 206), 0.3, 6)
    box("Enamel", (1.0, -0.96, LG["z1"]), (7.2, -0.90, LG["z1"] + 0.045), (188, 186, 184), 0.5, "xXyYZ")       # the raceway behind them
    # the blade
    b = M.BLADE
    X, hw, out, z0, z1 = b["x"], b["half"], b["out"], b["z0"], b["z1"]
    shape = [(0.03, z0 - 0.02), (0.30, z0), (out - 0.05, z0 + 0.03), (out, z0 + 0.10), (out, z1 - 0.10), (out - 0.05, z1), (0.03, z1)]
    left, right = Facet((X - hw, 0), (X - hw, -out)), Facet((X + hw, -out), (X + hw, 0))
    c, shade = tone((140, 214, 212), 0.01), tone(M.TURQ, 0.01)
    left.shape("Enamel", [shape], 0.0, c, 0.4)
    right.shape("Enamel", [[(out - u, z) for u, z in shape][::-1]], 0.0, c, 0.4, back=-2 * hw)
    for face, at in ((left, lambda u: u), (right, lambda u: out - u)):
        for u in (0.045, out - 0.012):                                               # the cabinet's raised rims
            face.tube("Enamel", [(at(u), z0 + 0.12, 0.004), (at(u), z1 - 0.12, 0.004)], 0.010, shade, 0.4, 6)
        for u in (0.44, 0.545):
            face.box("Enamel", at(u) - 0.018, at(u) + 0.018, 5.66, 8.08, 0.0, 0.006, (58, 124, 214), 0.35)
            face.tube("Neon", [(at(u), 5.68, 0.045), (at(u), 8.06, 0.045)], 0.014, M.BLUE, 1.0, 7)
            for z in (5.70, 6.28, 6.87, 7.46, 8.04):
                face.tube("Enamel", [(at(u), z, 0.0), (at(u), z, 0.045)], 0.007, (226, 230, 230), 0.2, 5)
        star(face, at(0.50), 8.26, 0.135, 0.045, (120, 170, 255))
        for k, ch in enumerate("STARLITE"):
            w = 0.075 if ch == "I" else 0.235
            u = at(0.215) - w / 2
            channel(ch, face.place(u, 8.235 - 0.362 * k), 0.265, w, 0.22, 0.05, (255, 70, 110), 0.0085, face=(232, 230, 232), side=(238, 240, 240))
    box("Enamel", (X - hw - 0.012, -out + 0.03, z1 - 0.004), (X + hw + 0.012, -0.02, z1 + 0.05), BLACK, 0.5, "xXyYzZ")
    for z in (5.75, 7.0, 8.3):                                                       # its arms to the wall
        box("Enamel", (X - 0.03, -0.05, z), (X + 0.03, 0.02, z + 0.06), (150, 190, 190), 0.5, "xXyzZ")
    f = Facet((X - 0.05, -0.035), (X + 0.05, -0.035))
    G.poly("Enamel", [(X - 0.09, -0.045, z0 + 0.02), (X, -0.045, z0 - 0.42), (X + 0.09, -0.045, z0 + 0.02)], shade, 0.4, want=(0, -1, 0))
    for sg in (-1, 1):
        G.poly("Enamel", [(X + 0.09 * sg, -0.045, z0 + 0.02), (X, -0.045, z0 - 0.42), (X, -0.24, z0 + 0.0)], shade, 0.4, want=(sg, -0.2, -0.4))
    tube("Enamel", [(X, -0.07, z0 - 0.35), (X, -0.07, 3.75), (X, -0.09, 3.60), (X, -0.09, LG["z1"])], 0.016, tone(M.TURQ, 0.02) * 0.92, 0.4, 7)
    box("Enamel", (X - 0.05, -0.12, 3.56), (X + 0.05, -0.045, 3.72), tone(M.TURQ, 0.02), 0.4, "xXyzZ")
    # on the mauve band
    gold, orange = (206, 184, 140), (204, 116, 44)
    sign("BARUCCI", F0.place(1.24, 2.625, 0.014), 0.30, 1.87, "Times New Roman Bold.ttf", face=gold, side=(150, 122, 84), depth=0.045, alpha=0.4)
    for t, a, b_ in (("750", 5.09, 5.44), ("CAFE", 5.90, 6.32), ("750", 6.77, 7.14)):
        sign(t, F0.place(a, 2.882, 0.014), 0.086, b_ - a, "Arial Bold.ttf", face=orange, side=(140, 74, 30), depth=0.03, alpha=0.4)
    sign("STARLITE HOTEL", F0.place(5.02, 2.47, 0.014), 0.36, 2.08, "DIN Condensed Bold.ttf", face=orange, side=(140, 74, 30), depth=0.04, alpha=0.4)
    # MAMALISA GELATO on the tower: teal faces, red-pink sides, and her round portrait
    teal, rose = (70, 196, 204), (206, 52, 92)
    for t, a, b_ in (("MAMALISA", 8.50, 10.34), ("GELATO", 10.42, 11.49)):
        sign(t, F0.place(a, 2.60, 0.05), 0.30, b_ - a, "Arial Black.ttf", face=teal, side=rose, depth=0.075, alpha=0.4, tube_colour=(214, 236, 255), tube_r=0.007)
        for u in np.arange(a + 0.12, b_, 0.30):
            tube("Enamel", [F0.at(u, 2.72, 0.0), F0.at(u, 2.72, 0.055)], 0.008, STEEL, 0.4, 5)
    F0.shape("Neon", [circle(10.01, 3.18, 0.262, 30)], 0.092, (236, 240, 248), 0.4)
    medal(F0, 10.01, 3.18, 0.25, 0.10)
    # cables, cameras, bell and notices
    pts = [(8.30, 3.33), (8.9, 3.20), (9.6, 3.36), (10.6, 3.34), (11.40, 3.36), (11.62, 3.16), (11.90, 3.05)]
    F0.tube("Enamel", [(u, z, 0.06) for u, z in pts], 0.010, (52, 70, 72), 0.6, 5)
    F0.tube("Enamel", [(u, z - 0.05, 0.055) for u, z in pts], 0.007, (110, 150, 150), 0.6, 5)
    tube("Enamel", [(W + 0.03, -0.05, 3.05), (W + 0.05, 0.8, 2.9), (W + 0.04, 2.6, 3.0), (W + 0.05, 5.0, 2.86), (W + 0.12, 9.0, 3.05)], 0.012, (60, 70, 72), 0.6, 5)
    for u, z in ((11.44, 3.12), (11.72, 2.98), (0.12, 2.80)):
        F0.box("Enamel", u - 0.05, u + 0.05, z - 0.02, z + 0.09, 0.01, 0.07, WHITE, 0.4)
        F0.tube("Enamel", [(u, z, 0.05), (u + 0.02, z - 0.06, 0.20)], 0.032, WHITE, 0.4, 10)
    for x, z, lines_ in ((0.24, 2.14, 3), (11.64, 2.10, 3), (8.02, 2.06, 2), (4.12, 2.06, 2)):           # blue access signs
        F0.box("Enamel", x - 0.11, x + 0.11, z - 0.15, z + 0.15, 0.05, 0.062, (28, 92, 176), 0.4)
        F0.shape("Enamel", [circle(x, z + 0.07, 0.042, 12)], 0.064, (244, 246, 248), 0.4)
        for k in range(lines_):
            F0.quad("Enamel", x - 0.08, x + 0.08 - 0.03 * (k % 2), z - 0.03 - 0.045 * k, z - 0.005 - 0.045 * k, 0.064, (240, 244, 248), 0.4)
    F0.box("Enamel", 11.53, 11.75, 1.74, 1.88, 0.05, 0.062, (238, 236, 232), 0.4)
    sign("F D", F0.place(11.565, 1.77, 0.062), 0.08, 0.15, "Arial Bold.ttf", face=(196, 40, 44), depth=0.003)
    c0 = np.array([11.70, -0.05, 2.46])
    for r0, d0, r1, d1, cc in ((0.0, 0.17, 0.05, 0.17, (120, 92, 58)), (0.05, 0.17, 0.05, 0.13, (120, 92, 58)), (0.05, 0.13, 0.115, 0.12, (170, 132, 82)), (0.115, 0.12, 0.13, 0.08, (188, 148, 92)), (0.13, 0.08, 0.125, 0.0, (150, 116, 72))):       # the brass bell
        for k in range(18):
            t0, t1 = 2 * PI * k / 18, 2 * PI * (k + 1) / 18
            at = lambda r, d, t: c0 + np.array([r * math.cos(t), -d, r * math.sin(t)])  # noqa: E731
            q = [at(r0, d0, t0), at(r1, d1, t0), at(r1, d1, t1), at(r0, d0, t1)]
            m = (t0 + t1) / 2
            G.poly("Bronze", q if r0 > 0 else q[1:3] + [q[0]], cc, 0.4, want=(math.cos(m) * (r1 >= 0.05), -0.4 if r1 != r0 else 0, math.sin(m) * (r1 >= 0.05)))
    F0.box("Enamel", 7.86, 8.04, 1.62, 1.92, 0.014, 0.10, (176, 180, 180), 0.4)      # keypad and telephone box
    F0.quad("Enamel", 7.89, 8.01, 1.76, 1.88, 0.102, (70, 78, 82), 0.3)


def medal(f, u, z, r, d):
    """Mamalisa: pink hair, teal shirt, an ice cream; white disc."""
    if d > 0.03:
        f.shape("Enamel", [circle(u, z, r, 30)], d, (246, 246, 244), 0.35, back=0.0)
    else:
        f.shape("Enamel", [circle(u, z, r, 24)], d, (246, 246, 244), 0.35)
    k, hair, face_, teal = r / 0.25, (214, 44, 104), (244, 160, 176), (52, 170, 178)
    for i, (cx, cz, a, b, c) in enumerate(((0.015, 0.075, 0.085, 0.075, hair), (0.055, 0.03, 0.055, 0.085, hair), (0.005, 0.035, 0.058, 0.070, face_), (0.02, -0.12, 0.10, 0.075, teal), (0.015, -0.055, 0.028, 0.045, face_), (-0.085, -0.045, 0.030, 0.050, teal), (-0.085, 0.005, 0.034, 0.030, (250, 214, 130)))):
        f.shape("Enamel", [[(u + k * (cx + a * math.cos(t)), z + k * (cz + b * math.sin(t))) for t in np.linspace(0, 2 * PI, 17)[:-1]]], d + 0.0015 * (i + 1), c, 0.4)


# --- Ground floor ------------------------------------------------------------------------------------------------------------
def interior(x0, x1, y1, z1, floor=(206, 192, 172), wall_=(222, 218, 210), back=None, y0=0.0):
    """A shop's room seen through its front: floor, ceiling, three walls, two light panels."""
    G.poly("Stone", [(x0, y0, FL), (x1, y0, FL), (x1, y1, FL), (x0, y1, FL)], floor, 0.3, want=Z)
    G.poly("Stucco", [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (236, 234, 228), 0.2, want=-Z)
    G.poly("Stucco", [(x0, y1, FL), (x1, y1, FL), (x1, y1, z1), (x0, y1, z1)], back or wall_, 0.2, want=(0, -1, 0))
    G.poly("Stucco", [(x0, y0, FL), (x0, y1, FL), (x0, y1, z1), (x0, y0, z1)], wall_, 0.2, want=(1, 0, 0))
    G.poly("Stucco", [(x1, y0, FL), (x1, y1, FL), (x1, y1, z1), (x1, y0, z1)], wall_, 0.2, want=(-1, 0, 0))


def lightpanel(x0, y0, x1, y1, z, colour=(255, 240, 220)):
    G.poly("Neon", [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], colour, 0.5, want=-Z)


SKIN = (232, 222, 212)


def mannequin(x, y, z, yaw, wear, colour, second=None, hat=None, h=1.0, pose=0):
    """A shop dummy: legs, body, arms (pose 1: a hand on the hip) and what it wears (romper, long, set, dress)."""
    c, s = math.cos(yaw), math.sin(yaw)
    P = lambda u, v, w: (x + (u * -s + v * c) * h, y + (u * c + v * s) * h, z + w * h)  # noqa: E731
    lathe("Enamel", (x, y), [(0.15, z), (0.15, z + 0.012), (0.0, z + 0.014)], (206, 208, 210), 0.2, 14)
    for sg in (-1, 1):
        k = 0.05 if sg > 0 else -0.02
        tube("Enamel", [P(0.075 * sg, k + 0.10, 0.03), P(0.07 * sg, k + 0.01, 0.05), P(0.072 * sg, k, 0.12), P(0.078 * sg, k - 0.02, 0.34), P(0.082 * sg, k + 0.015, 0.50), P(0.088 * sg, 0.01, 0.72), P(0.08 * sg, 0, 0.90)],
             [0.022 * h, 0.034 * h, 0.027 * h, 0.046 * h, 0.044 * h, 0.066 * h, 0.082 * h], SKIN, 0.35, 9)
        if pose and sg == pose:
            arm = [P(0.15 * sg, 0, 1.40), P(0.19 * sg, 0, 1.36), P(0.30 * sg, -0.06, 1.13), P(0.20 * sg, 0.05, 0.98), P(0.14 * sg, 0.08, 0.96)]
        else:
            arm = [P(0.15 * sg, 0, 1.40), P(0.19 * sg, 0, 1.36), P(0.225 * sg, -0.03, 1.12), P(0.235 * sg, 0.06, 0.90), P(0.225 * sg, 0.10, 0.80)]
        tube("Enamel", arm, [0.036 * h, 0.041 * h, 0.031 * h, 0.023 * h, 0.018 * h], SKIN, 0.35, 8)
    lathe("Enamel", (x, y), [(r * h, z + w * h) for r, w in ((0.13, 0.86), (0.155, 0.94), (0.135, 1.02), (0.105, 1.12), (0.125, 1.24), (0.14, 1.32), (0.13, 1.40), (0.055, 1.455), (0.045, 1.53))], SKIN, 0.35, 16)
    lathe("Enamel", (x, y), [(r * h, z + w * h) for r, w in ((0.0, 1.50), (0.045, 1.51), (0.072, 1.58), (0.080, 1.66), (0.068, 1.73), (0.035, 1.765), (0.0, 1.77))], SKIN, 0.35, 16)
    top_ = ((0.150, 0.99), (0.122, 1.11), (0.140, 1.22), (0.156, 1.31), (0.120, 1.325))
    parts = {"romper": [((0.26, 0.70), (0.20, 0.86)), ((0.245, 0.82), (0.17, 0.99)), top_], "long": [((0.34, 0.03), (0.30, 0.25), (0.25, 0.52), (0.20, 0.80), (0.150, 0.99)), top_],
             "dress": [((0.25, 0.62), (0.20, 0.84), (0.150, 0.99)), top_], "set": [((0.20, 0.72), (0.175, 0.86), (0.16, 0.99)), ((0.21, 0.92), (0.165, 1.06), (0.165, 1.22), (0.175, 1.33), (0.125, 1.40), (0.075, 1.445))]}[wear]
    n = 26
    for prof in parts:                                                                 # cloth in folds, prints in small flowers
        rows = []
        for (r0, w0), (r1, w1) in zip(prof[:-1], prof[1:]):
            m = max(1, round((w1 - w0) / 0.055)) if second else 1
            rows += [(r0 + (r1 - r0) * i / m, w0 + (w1 - w0) * i / m) for i in range(m)]
        rows.append(prof[-1])
        for (r0, w0), (r1, w1) in zip(rows[:-1], rows[1:]):
            for i in range(n):
                q = []
                for a, r, w in ((i, r0, w0), (i + 1, r0, w0), (i + 1, r1, w1), (i, r1, w1)):
                    f = 0.10 * max(0.0, min(1.0, (r - 0.15) / 0.1))
                    rr = (r + 0.010) * h * (1 + (f if a % 2 else -f))
                    t = 2 * PI * a / n
                    q.append((x + rr * math.cos(t), y + rr * math.sin(t), z + w * h))
                t_ = RNG.choice((0.0, 0.0, 0.0, 0.15, 0.3, 0.6)) if second else 0.0
                col = L(second) * t_ + L(colour) * (1 - t_) if t_ else colour
                m = 2 * PI * (i + 0.5) / n
                G.poly("Enamel", q, tone(col, 0.05), 0.9, want=(math.cos(m), math.sin(m), 0.05))
                if w0 < 1.0:
                    q = [(x + (v[0] - x) * 0.965, y + (v[1] - y) * 0.965, v[2]) for v in q]
                    G.poly("Enamel", q, L(colour) * 0.55, 0.9, want=(-math.cos(m), -math.sin(m), -0.05))
    if wear != "set":
        for sg in (-1, 1):                                                             # straps
            tube("Enamel", [P(0.07 * sg, 0.150, 1.30), P(0.065 * sg, 0.10, 1.42), P(0.06 * sg, -0.02, 1.47), P(0.07 * sg, -0.14, 1.32)], 0.010 * h, tone(colour, 0.03), 0.9, 5)
    if hat:
        lathe("Enamel", (x, y), [(0.0, z + 1.70 * h), (0.10 * h, z + 1.70 * h), (0.20 * h, z + 1.655 * h), (0.205 * h, z + 1.665 * h), (0.10 * h, z + 1.72 * h), (0.09 * h, z + 1.81 * h), (0.05 * h, z + 1.83 * h), (0.0, z + 1.83 * h)], hat, 0.85, 18)
        lathe("Enamel", (x, y), [(0.103 * h, z + 1.72 * h), (0.100 * h, z + 1.755 * h)], (60, 50, 44), 0.8, 18)


def rail_of_clothes(x0, x1, y, z, colours, drop=1.05, along="x"):
    """Dresses on a rail: shoulders on their hangers, skirts falling in folds."""
    a = lambda t, yy: (t, yy) if along == "x" else (yy, t)  # noqa: E731
    tube("Enamel", [(*a(x0 - 0.04, y), z), (*a(x1 + 0.04, y), z)], 0.012, STEEL, 0.3, 6)
    t = x0
    while t < x1:
        w, d, c = RNG.uniform(0.05, 0.085), drop * RNG.uniform(0.75, 1.0), tone(RNG.choice(colours), 0.08)
        pts = [(-0.19, -0.13), (0.0, -0.05), (0.19, -0.13), (0.15, -0.42), (0.24, -d), (0.12, -d + 0.02), (0.0, -d), (-0.12, -d + 0.02), (-0.24, -d), (-0.15, -0.42)]
        for sg in (1, -1):
            q = [(*a(t + w * 0.4 * sg * (0.35 if v > -0.2 else 1.0), y + u), z + v) for u, v in pts]
            for i, j, k, m in ((0, 1, 2, None), (0, 2, 3, 9), (9, 3, 4, 8)):
                g = [q[i], q[j], q[k]] + ([q[m]] if m is not None else [])
                G.poly("Enamel", g, c * (1.0 if sg > 0 else 0.9), 0.92, want=(*a(sg, 0), 0))
        for i, j in ((1, 0), (0, 9), (9, 8), (2, 1), (3, 2), (4, 3)):                       # its edge, seen from the front
            p0, p1 = pts[i], pts[j]
            g = [(*a(t + w * 0.4 * sg * (0.35 if v > -0.2 else 1.0), y + u), z + v) for sg, (u, v) in ((-1, p0), (1, p0), (1, p1), (-1, p1))]
            G.poly("Enamel", g, c, 0.92, want=(*a(0, (p0[0] + p1[0]) / 2), 0.02))
        tube("Enamel", [(*a(t, y), z + 0.01), (*a(t, y), z - 0.06)], 0.004, STEEL, 0.4, 4)
        t += w


def leaf(p, q, z0, z1, handle=True, colour=WHITE):
    """An open glazed door's frame, hinged at p, seen from both sides (its glass is left clear)."""
    v = np.array(q, float) - np.array(p, float)
    v /= np.linalg.norm(v)
    n = np.array([v[1], -v[0]]) * 0.02
    f = Facet(np.array(p) - n, np.array(q) - n)
    for u0, u1, a, b in ((0, 0.06, z0, z1), (f.L - 0.06, f.L, z0, z1), (0.06, f.L - 0.06, z0, z0 + 0.14), (0.06, f.L - 0.06, z1 - 0.07, z1)):
        f.box("Enamel", u0, u1, a, b, 0, 0.04, colour, 0.35, "oilrTB")
    if handle:
        for d0, d1 in ((0.04, 0.09), (0.0, -0.05)):
            f.tube("Enamel", [(f.L - 0.10, z0 + 0.82, d0), (f.L - 0.10, z0 + 0.84, d1), (f.L - 0.10, z0 + 1.20, d1), (f.L - 0.10, z0 + 1.22, d0)], 0.012, (214, 216, 218), 0.25, 7)


def posts_(xs, z0, z1, y=0.03, w=0.05, deep=0.10, head=True):
    """The white aluminium uprights and rails of an open-glazed shopfront."""
    for x in xs:
        box("Enamel", (x - w / 2, y, z0), (x + w / 2, y + deep, z1), WHITE, 0.35, "xXyY")
    if head:
        box("Enamel", (xs[0], y + 0.004, z1 - 0.07), (xs[-1], y + deep - 0.004, z1), WHITE, 0.35, "yYz")


def ground_floor():
    # tiles: the mauve band under the ledge, the piers
    zs = [SHOP_HEAD, (SHOP_HEAD + LG["z0"]) / 2, LG["z0"]]
    n = 14
    tiled([front(0.004 + (T["x0"] - 0.0) * k / n) for k in range(n + 1)], zs, M.MAUVE, proud=0.012)
    tiled([front(T["x0"] + 0.004), front(8.28)], zs, M.MAUVE, proud=0.012)
    rows = [FL, 0.72, 1.14, 1.57, 1.99, SHOP_HEAD]
    white = (238, 237, 240)
    for (a, b), c in ((GR["pier1"], M.LILAC), (GR["pier2"], white), (GR["pier3"], white)):
        tiled([front(a + 0.004), front(b - 0.004)], rows, c, proud=0.014)
    # the dress shop
    x0, x1 = GR["shop"]
    interior(x0, x1, 3.2, SHOP_HEAD, (222, 208, 186), (240, 236, 228), (214, 206, 196))
    d0, d1 = GR["doors"]
    posts_([x0 + 0.025, d0, d1, x1 - 0.025], FL, SHOP_HEAD)
    for a, b in ((x0, d0), (d1, x1)):
        box("Enamel", (a, 0.034, FL), (b, 0.126, FL + 0.07), WHITE, 0.35, "yYZ")
        box("Stucco", (a, 0.13, FL), (b, 0.95, FL + 0.09), (226, 220, 210), 0.2, "yYZxX")
    leaf((d0 + 0.03, 0.13), (d0 + 0.24, 0.92), FL + 0.01, SHOP_HEAD - 0.08)
    leaf((d1 - 0.03, 0.13), (d1 - 0.24, 0.92), FL + 0.01, SHOP_HEAD - 0.08)
    lightpanel(1.0, 0.9, 1.9, 1.2, SHOP_HEAD - 0.005)
    lightpanel(2.4, 0.9, 3.3, 1.2, SHOP_HEAD - 0.005)
    lightpanel(1.0, 2.2, 3.3, 2.5, SHOP_HEAD - 0.005)
    cream, leafy = (240, 234, 222), (104, 140, 96)
    dz = FL + 0.09
    mannequin(0.80, 0.48, dz, -1.6, "long", cream, (120, 150, 112), pose=1)
    mannequin(1.12, 0.66, dz, -1.5, "long", (240, 226, 206), (222, 150, 120))
    mannequin(1.74, 0.72, FL, -1.5, "romper", (178, 190, 74), pose=-1)
    mannequin(1.98, 1.30, FL, -1.4, "set", (238, 232, 218))
    mannequin(2.27, 0.80, FL, -1.6, "set", (240, 242, 246), (34, 70, 168), (206, 180, 140), pose=1)
    mannequin(3.32, 0.50, dz, -1.6, "long", (220, 36, 40), pose=-1)
    mannequin(3.64, 0.72, dz, -1.5, "dress", (226, 232, 220), leafy)
    tube("Enamel", [(3.27, 0.335, dz + 1.33), (3.32, 0.33, dz + 1.10), (3.37, 0.335, dz + 1.33)], 0.012, (206, 160, 70), 0.4, 6)        # gold at the neck
    pastel = [(232, 214, 190), (196, 180, 214), (240, 226, 206), (214, 226, 232), (236, 196, 190), (244, 240, 234), (206, 214, 170), (250, 214, 120), (120, 160, 200)]
    rail_of_clothes(2.45, 2.98, 1.55, 1.75, pastel)
    rail_of_clothes(0.75, 3.7, 2.9, 1.95, pastel + [(60, 60, 70), (200, 60, 80)])
    rail_of_clothes(1.2, 2.6, 0.82, 1.80, pastel, along="y")
    rail_of_clothes(1.2, 2.6, 3.56, 1.80, pastel, along="y")
    for k in range(9):                                                                  # shoes, bags and books on the window floor
        x = RNG.choice((RNG.uniform(0.62, 1.25), RNG.uniform(3.1, 3.75)))
        rbox("Enamel", (x, 0.20 + 0.05 * (k % 3), dz), (x + 0.13, 0.32 + 0.05 * (k % 3), dz + RNG.uniform(0.05, 0.13)), tone(RNG.choice([(60, 130, 170), (230, 120, 60), (240, 240, 236), (220, 60, 90), (120, 170, 90)]), 0.1), 0.6)
    F0.box("Enamel", 3.10, 3.42, 1.05, 1.30, -0.05, -0.04, (240, 242, 240), 0.4)
    for k in range(4):
        F0.quad("Enamel", 3.15, 3.37 - 0.03 * (k % 2), 1.235 - 0.045 * k, 1.25 - 0.045 * k, -0.038, (70, 74, 76), 0.5)
    # the narrow window
    a, b = GR["narrow"]
    interior(a, b, 0.95, SHOP_HEAD, back=(206, 208, 204))
    posts_([a + 0.025, b - 0.025], FL, SHOP_HEAD)
    box("Enamel", (a, 0.034, FL), (b, 0.126, FL + 0.07), WHITE, 0.35, "yYZ")
    lightpanel(a + 0.15, 0.45, b - 0.15, 0.6, SHOP_HEAD - 0.005)
    mannequin(4.74, 0.50, FL + 0.01, -1.6, "set", (244, 244, 238), (150, 176, 150))
    # the cafe's door: a leaf either side of the open middle
    a, b, c, d = GR["door"][0], GR["door"][1], GR["open"][1], GR["leaf"][1]
    interior(GR["narrow"][1] + 0.004, d, 3.0, SHOP_HEAD, (206, 190, 168), (232, 228, 220), (196, 186, 172), y0=0.0)
    f = Facet((a - 0.06, 0.12), (d, 0.12))
    U = lambda x: x - a + 0.06  # noqa: E731
    f.box("Enamel", 0, 0.06, FL, SHOP_HEAD, -0.05, 0.118, WHITE, 0.35, "olr")
    f.box("Enamel", f.L - 0.03, f.L, FL, SHOP_HEAD, -0.05, 0.118, WHITE, 0.35, "olr")
    f.box("Enamel", 0.0, f.L, SHOP_HEAD - 0.06, SHOP_HEAD, -0.05, 0.08, WHITE, 0.35, "oB")
    for u0, u1, side in ((U(a), U(b), 1), (U(c), U(d), -1)):
        w = 0.09
        f.box("Enamel", u0, u0 + w, FL + 0.01, SHOP_HEAD - 0.06, -0.02, 0.05, WHITE, 0.35, "olr")
        f.box("Enamel", u1 - w, u1, FL + 0.01, SHOP_HEAD - 0.06, -0.02, 0.05, WHITE, 0.35, "olr")
        for z0, z1 in ((FL + 0.01, FL + 0.20), (1.52, 1.60), (SHOP_HEAD - 0.17, SHOP_HEAD - 0.06)):
            f.box("Enamel", u0 + w, u1 - w, z0, z1, -0.02, 0.05, WHITE, 0.35, "oTB")
        u = u1 - 0.05 if side > 0 else u0 + 0.05
        f.tube("Enamel", [(u, 1.14, 0.05), (u, 1.16, 0.11), (u, 1.52, 0.11), (u, 1.54, 0.05)], 0.013, (206, 208, 210), 0.25, 7)
    # its counter: red top, panels of red and white squares
    y, c0, c1 = 0.62, b - 0.06, d - 0.04
    box("Enamel", (c0, y, FL), (c1, y + 0.55, FL + 0.98), (244, 242, 238), 0.4, "xy")
    box("Enamel", (c0 - 0.04, y - 0.05, FL + 0.98), (c1, y + 0.60, FL + 1.03), (212, 34, 40), 0.3, "xyzZ")
    m = (c1 - c0 - 0.08) / 3
    for i in range(3):
        u0 = c0 + 0.03 + i * (m + 0.02)
        frame_(Facet((u0, y), (u0 + m, y)), 0, m, FL + 0.06, FL + 0.94, 0.0, 0.035, 0.014, (236, 234, 230), 0.4)
        for r in range(9):
            for s in range(5):
                q = (u0 + 0.05 + (m - 0.10) * s / 5, u0 + 0.05 + (m - 0.10) * (s + 1) / 5, FL + 0.14 + 0.08 * r, FL + 0.14 + 0.08 * (r + 1))
                G.poly("Enamel", [(q[0], y - 0.004, q[2]), (q[1], y - 0.004, q[2]), (q[1], y - 0.004, q[3]), (q[0], y - 0.004, q[3])], (214, 40, 46) if (r + s) % 2 else (246, 244, 240), 0.35, want=(0, -1, 0))
    for k in range(8):                                                                # what stands on it and behind it
        x = c0 + 0.08 + 0.20 * k
        if k % 3 == 1:
            lathe("Enamel", (x + 0.05, y + 0.2), [(0.055, FL + 1.03), (0.06, FL + 1.22), (0.03, FL + 1.25), (0.0, FL + 1.26)], tone((206, 210, 212), 0.05), 0.2, 12)
        else:
            rbox("Enamel", (x, y + 0.1, FL + 1.03), (x + 0.13, y + 0.25, FL + RNG.uniform(1.10, 1.30)), tone(RNG.choice([(200, 196, 190), (60, 60, 62), (190, 60, 50), (230, 200, 120), (236, 236, 232)]), 0.05), 0.35)
    rbox("Enamel", (c0 + 0.55, 2.30, FL + 0.9), (c0 + 1.15, 2.75, FL + 1.32), (190, 194, 198), 0.25, 0.015)              # the espresso machine
    box("Enamel", (c0 + 0.1, 2.25, FL), (c1, 2.98, FL + 0.9), (150, 116, 82), 0.6, "xyZ")
    for zz in (1.72, 2.05):
        box("Enamel", (a + 0.02, 2.72, zz), (d - 0.05, 2.98, zz + 0.03), (150, 112, 76), 0.6, "yzZ")
        for k in range(22):
            x = a + 0.08 + 0.112 * k
            if x < d - 0.1:
                lathe("Enamel", (x, 2.84), [(0.03, zz + 0.03), (0.03, zz + 0.17), (0.012, zz + 0.21), (0.012, zz + 0.26), (0.0, zz + 0.26)], tone(RNG.choice([(60, 100, 60), (170, 90, 40), (220, 210, 190), (150, 40, 40), (90, 130, 160)]), 0.1), 0.2, 7)
    rbox("Enamel", (a + 0.05, 1.5, FL), (a + 0.62, 2.1, FL + 0.55), (232, 230, 224), 0.6, 0.02)                                  # the reception's bench and a picture
    G.poly("Enamel", [(a + 0.12, 2.985, 1.0), (a + 0.72, 2.985, 1.0), (a + 0.72, 2.985, 1.62), (a + 0.12, 2.985, 1.62)], (92, 150, 170), 0.4, want=(0, -1, 0))
    lightpanel(a + 0.2, 1.3, a + 0.6, 1.7, SHOP_HEAD - 0.005, (255, 236, 210))
    lightpanel(b + 0.2, 1.3, c - 0.2, 1.6, SHOP_HEAD - 0.005, (255, 236, 210))
    # the gelato shop
    x0, x1 = GR["gwin1"][0], GR["gwin2"][1]
    d0, d1 = GR["gdoors"]
    interior(x0, x1, 2.8, HEAD, (220, 214, 206), (240, 240, 238), (226, 230, 232))
    posts_([x0 + 0.025, d0, d1, x1 - 0.025], FL, HEAD, w=0.07)
    for a, b in ((x0, d0), (d1, x1)):
        box("Enamel", (a, 0.034, FL), (b, 0.126, FL + 0.08), WHITE, 0.35, "yYZ")
    m = (d0 + d1) / 2
    leaf((d0 + 0.035, 0.10), (m - 0.004, 0.10), FL + 0.01, HEAD - 0.07)
    leaf((d1 - 0.035, 0.06), (m + 0.004, 0.06), FL + 0.01, HEAD - 0.07)
    for z in (0.96,):
        box("Enamel", (x0 + 0.05, 1.10, FL), (x1 - 0.05, 1.12, FL + z), (120, 78, 46), 0.6, "yZ")
    for k in range(8):                                                                # the slatted counter, the tubs behind their glass
        box("Enamel", (x0 + 0.05, 1.075, FL + 0.06 + 0.112 * k), (x1 - 0.05, 1.10, FL + 0.145 + 0.112 * k), tone((168, 112, 66), 0.08), 0.6, "yzZ")
    box("Enamel", (x0 + 0.05, 1.04, FL + 0.96), (x1 - 0.05, 1.70, FL + 1.0), (236, 236, 234), 0.3, "yzZ")
    for k in range(14):
        x = x0 + 0.17 + 0.205 * k
        lathe("Enamel", (x, 1.30), [(0.085, FL + 1.0), (0.088, FL + 1.035), (0.065, FL + 1.07), (0.045, FL + 1.066), (0.03, FL + 1.09), (0.0, FL + 1.10)], tone(RNG.choice([(246, 226, 180), (238, 130, 150), (120, 74, 48), (170, 206, 140), (250, 240, 226), (150, 200, 220), (236, 170, 70)]), 0.05), 0.6, 10)
    box("Enamel", (x0 + 0.05, 1.06, FL + 1.24), (x1 - 0.05, 1.40, FL + 1.26), (206, 210, 210), 0.2, "yzZ")
    for x in np.linspace(x0 + 0.08, x1 - 0.10, 5):
        box("Enamel", (x, 1.08, FL + 1.0), (x + 0.02, 1.10, FL + 1.24), STEEL, 0.3, "xXy")
    for k, c in enumerate(((52, 170, 178), (240, 240, 236), (222, 70, 110), (240, 240, 236))):             # the menus on the back wall
        x = x0 + 0.15 + 0.72 * k
        G.poly("Neon", [(x, 2.78, 1.62), (x + 0.62, 2.78, 1.62), (x + 0.62, 2.78, 2.12), (x, 2.78, 2.12)], tone(c, 0.02), 0.3, want=(0, -1, 0))
    lightpanel(8.7, 0.6, 9.7, 0.85, HEAD - 0.005, (240, 244, 255))
    lightpanel(10.0, 0.6, 11.0, 0.85, HEAD - 0.005, (240, 244, 255))
    # stickers on its panes
    pink, blue, white = (226, 84, 132), (86, 176, 216), (246, 246, 244)
    for u, z in ((8.67, 2.00), (8.67, 0.78), (11.02, 2.00), (9.36, 0.95), (10.34, 0.95)):
        medal(F0, u, z, 0.155 if z > 1.5 or u < 9 else 0.10, -0.02)
    for u, z, c in ((8.67, 1.72, pink), (8.67, 1.55, pink), (8.67, 1.25, (130, 90, 190)), (11.02, 1.72, (120, 130, 200)), (11.02, 1.50, blue)):
        F0.box("Enamel", u - 0.18, u + 0.18, z - 0.045, z + 0.045, -0.022, -0.018, c, 0.35, "oilrTB")
        for k in range(3):
            F0.quad("Enamel", u - 0.14 + 0.10 * k, u - 0.06 + 0.10 * k, z - 0.012, z + 0.014, -0.016, white, 0.4)
    sign("Coffee", F0.place(10.87, 1.58, -0.02), 0.075, 0.30, "Brush Script.ttf", face=(92, 60, 36), depth=0.002)
    F0.box("Enamel", 10.92, 11.10, 1.24, 1.42, -0.022, -0.018, white, 0.35, "oilrTB")
    # the ice cream on its stand
    lathe("Enamel", (10.86, 0.38), [(0.0, FL + 0.10), (0.05, FL + 0.10), (0.14, FL + 0.62), (0.15, FL + 0.66), (0.0, FL + 0.66)], (222, 170, 104), 0.7, 16)
    lathe("Enamel", (10.86, 0.38), [(0.0, FL + 0.64), (0.16, FL + 0.66), (0.19, FL + 0.74), (0.17, FL + 0.86), (0.09, FL + 0.95), (0.0, FL + 0.98)], (240, 120, 160), 0.5, 18)
    # the plinth
    c = (214, 200, 184)
    tiles(-0.05, M.PLINTH, 12.0, -0.001, FL, (0.75, 0.665), (c, (220, 206, 190)), kind="Stone", spread=0.03, joint=0.005)
    for k in range(16):
        a, b = -0.05 + 12.05 * k / 16, -0.05 + 12.05 * (k + 1) / 16
        G.poly("Stone", [(a, M.PLINTH, -0.1), (b, M.PLINTH, -0.1), (b, M.PLINTH, FL), (a, M.PLINTH, FL)], [dirty(c, 0.55), dirty(c, 0.55), dirty(c, 0.22), dirty(c, 0.22)], 0.3, want=(0, -1, 0))
    G.poly("Stone", [(12.0, M.PLINTH, -0.1), (12.0, 0.0, -0.1), (12.0, 0.0, FL), (12.0, M.PLINTH, FL)], dirty(c, 0.35), 0.3, want=(1, 0, 0))
    G.poly("Stone", [(W, 0.0, -0.1), (12.0, 0.0, -0.1), (12.0, 0.0, FL), (W, 0.0, FL)], dirty(c, 0.35), 0.3, want=(0, 1, 0))
    G.poly("Stone", [(-0.05, M.PLINTH, -0.1), (-0.05, 0.0, -0.1), (-0.05, 0.0, FL), (-0.05, M.PLINTH, FL)], dirty(c, 0.35), 0.3, want=(-1, 0, 0))
    G.poly("Stone", [(-0.05, 0.0, -0.1), (0.0, 0.0, -0.1), (0.0, 0.0, FL), (-0.05, 0.0, FL)], dirty(c, 0.35), 0.3, want=(0, 1, 0))


# --- Roof -----------------------------------------------------------------------------------------------------------------------
def top():
    pale = dirty(M.WALL, 0.10)
    t = 0.22
    f0, f1, sx, nx = front(T["x0"]), north(T["back"]), south(M.TERRACE), BODY.length
    parapet(BODY, sx, f0, R1, TOP, t, M.WALL, pale, capped=False)
    # the tower's screen: thin, open behind (G3)
    strip(BODY, f0, f1, R1, H, -t, "Stucco", dirty(M.WALL, 0.16), 0.2, out=False)
    flat_s(BODY, f0, f1, -t, 0.045, H, "Stucco", dirty(M.TURQ, 0.12), 0.2)
    end_s(BODY, f0, TOP - 0.02, H, -t, 0.045, "Stucco", M.TURQ, left=True)
    end_s(BODY, f1, TOP, H, -t, 0.045, "Stucco", M.TURQ, left=False)
    parapet(BODY, f1, nx, R1, M.TOP_BACK, t, M.WALL, pale, capped=False)
    parapet(BODY, 0, sx, R1, M.TOP_BACK, t, M.WALL, pale, capped=False)
    # decks: white edge, green turf in front, blue behind (satellite 2026)
    yt = M.TERRACE
    deck(rect(0.2, 0.2, W - 0.2, yt), R1, (212, 212, 206))
    deck(rect(0.2, yt, W - 0.2, D - 0.2), R2, (214, 214, 210))
    G.poly("Stucco", [(0.2, yt, R1), (W - 0.2, yt, R1), (W - 0.2, yt, R2), (0.2, yt, R2)], (220, 218, 212), 0.2, want=(0, -1, 0))
    box("Stucco", (0.75, 0.75, R1), (W - 0.7, yt - 0.5, R1 + 0.02), (104, 136, 78), 0.8, "xXyYZ")
    n = 30
    for k in range(n):                                                                # the painted blue boards
        y0, y1 = 13.0 + 24.6 * k / n, 13.0 + 24.6 * (k + 1) / n
        box("Stucco", (0.9, y0 + 0.004, R2), (W - 0.9, y1 - 0.004, R2 + 0.035), tone((118, 156, 186), 0.07), 0.5, "xXyYZ")
    # the railing along the front terrace: posts, thin bars with a knob at half height (F, G3)
    c = (236, 236, 234)
    line = [(0.10, yt - 0.1), (0.10, 0.10), (T["x0"] - 0.02, 0.10)]
    railing(line, TOP, M.RAIL, c, "bars", 1.30, 0.017)
    for (a0, b0), (a1, b1) in zip(line[:-1], line[1:]):
        ln = math.hypot(a1 - a0, b1 - b0)
        m = round(ln / 0.23)
        for k in range(m):
            x, y = a0 + (a1 - a0) * (k + 0.5) / m, b0 + (b1 - b0) * (k + 0.5) / m
            lathe("Enamel", (x, y), [(0.0, TOP + 0.29), (0.022, TOP + 0.325), (0.0, TOP + 0.36)], c, 0.35, 6)
    # loungers, the stair house, plant
    for x, y in ((2.2, 2.0), (3.6, 2.1), (5.6, 1.9)):
        z = R1 + 0.02
        for a in (x, x + 0.60):
            tube("Enamel", [(a, y, z + 0.32), (a, y + 1.25, z + 0.32), (a, y + 1.85, z + 0.68)], 0.018, WHITE, 0.4, 6)
            for yy in (y + 0.1, y + 1.2):
                tube("Enamel", [(a, yy, z), (a, yy, z + 0.32)], 0.016, WHITE, 0.4, 6)
        for q in ([(x, y, z + 0.33), (x + 0.6, y, z + 0.33), (x + 0.6, y + 1.25, z + 0.33), (x, y + 1.25, z + 0.33)], [(x, y + 1.25, z + 0.33), (x + 0.6, y + 1.25, z + 0.33), (x + 0.6, y + 1.85, z + 0.69), (x, y + 1.85, z + 0.69)]):
            G.poly("Fabric", q, (232, 236, 238), 0.5, want=Z)
            G.poly("Fabric", [(p[0], p[1], p[2] - 0.004) for p in q], (232, 236, 238), 0.5, want=-Z)
    bulkhead(7.2, 8.4, 10.6, 12.2, R2, 2.3, M.WALL)
    f = Facet((7.6, 8.38), (8.5, 8.38))
    f.box("Enamel", 0, 0.9, R2, R2 + 2.0, 0, 0.03, (196, 200, 200), 0.5)
    for x, y, w, d, h in ((1.3, 9.0, 1.3, 1.0, 1.0), (3.1, 9.1, 1.3, 1.0, 1.0), (4.9, 9.0, 1.1, 0.9, 0.9), (1.4, 11.2, 1.5, 1.0, 1.1)):
        rooftop(x, y, R2, w, d, h)
    for x, y in ((3.4, 11.6), (6.2, 12.0), (0.6, 20.0), (11.3, 27.0)):
        cyl("Enamel", x, y, 0.06, R2, R2 + 0.55, (190, 190, 186), 0.6, sides=10)
    lathe("Enamel", (0.45, D - 0.6), [(0.0, 14.05), (0.12, 14.07), (0.26, 14.16), (0.33, 14.28), (0.33, 14.285), (0.25, 14.18), (0.0, 14.09)], (206, 206, 202), 0.5, 18)        # a dish on the alley corner
    tube("Enamel", [(0.45, D - 0.6, R2), (0.45, D - 0.6, 14.06)], 0.025, STEEL, 0.5, 7)
    railing([(0.10, D - 0.10), (5.0, D - 0.10)], M.TOP_BACK, 0.55, c, "pipes", 1.6)


# --- Sides and back ------------------------------------------------------------------------------------------------------------------
def condenser(x, y, z, w=0.9, d=0.36, h=0.72, bracket=True):
    """An air conditioner's outdoor half on the north wall: w along the wall, its fan looking out."""
    c = tone((214, 210, 196), 0.03)
    rbox("Enamel", (x, y, z), (x + d, y + w, z + h), c, 0.5, 0.015, True)
    f = Facet((x + d, y), (x + d, y + w))
    for r in (0.26, 0.20, 0.14, 0.08):
        f.tube("Enamel", [(w * 0.42 + r * math.cos(t), z + h / 2 + r * math.sin(t), 0.012) for t in np.linspace(0, 2 * PI, 19)[:-1]], 0.006, (150, 150, 144), 0.5, 4, True)
    f.shape("Enamel", [circle(w * 0.42, z + h / 2, 0.27, 18)], 0.003, (76, 76, 74), 0.6)
    g = Facet((x, y), (x + d, y))
    for k in range(9):
        g.box("Enamel", 0.05, d - 0.04, z + 0.08 + 0.065 * k, z + 0.105 + 0.065 * k, 0, 0.008, (150, 148, 138), 0.6, "oTB")
    if bracket:
        for yy in (y + 0.12, y + w - 0.12):
            tube("Enamel", [(W, yy, z - 0.03), (x + d, yy, z - 0.03), (W, yy, z - 0.42)], 0.018, (190, 188, 180), 0.6, 6)


def sides():
    c = tone((232, 230, 224), 0.02)
    for y in M.PIPES:                                                                      # downpipes with their hoppers
        tube("Enamel", [(W + 0.07, y, TOP - 0.55), (W + 0.07, y, 0.15), (W + 0.16, y, 0.05)], 0.052, c, 0.5, 9)
        box("Stucco", (W, y - 0.13, TOP - 0.6), (W + 0.16, y + 0.13, TOP - 0.32), c, 0.3, "XyYzZ")
        for z in (2.6, 5.9, 8.8, 11.6):
            box("Enamel", (W, y - 0.07, z), (W + 0.125, y + 0.07, z + 0.035), c, 0.5, "XyYzZ")
    tube("Enamel", [(W + 0.03, 6.75, 11.5), (W + 0.03, 6.75, 2.6)], 0.014, (170, 170, 168), 0.6, 6)
    condenser(W + 0.12, 9.3, 2.72)
    condenser(W + 0.12, 10.5, 2.72, 0.8, 0.32, 0.6)
    condenser(W + 0.10, 17.6, 2.10, 1.0, 0.42, 0.8)
    condenser(W + 0.12, 23.2, 2.7)
    for a, b in (((9.0, 3.1), (8.3, 2.9)), ((9.0, 3.2), (7.3, 3.3))):                         # the hoses gathered by the pipe
        tube("Enamel", [(W + 0.2, a[0] + 0.4, a[1]), (W + 0.10, a[0], a[1] + 0.05), (W + 0.07, b[0], b[1]), (W + 0.05, b[0] - 0.3, b[1] + 0.2)], 0.028, (206, 206, 200), 0.7, 7)
    for k, y in enumerate((7.55, 7.95, 8.45)):                                              # meters and conduit by the door
        box("Enamel", (W, y - 0.12, 1.30), (W + 0.12, y + 0.12, 1.75), tone((176, 178, 176), 0.04), 0.5, "XyYzZ")
        tube("Enamel", [(W + 0.05, y, 1.75), (W + 0.05, y, 2.55 + 0.08 * k)], 0.014, (176, 176, 172), 0.6, 6)
    f = Facet((W, 4.35), (W, 4.75))
    f.box("Enamel", 0, 0.34, 1.45, 1.85, 0, 0.008, (240, 240, 238), 0.4)
    for k in range(5):
        f.quad("Enamel", 0.05, 0.29, 1.50 + 0.065 * k, 1.525 + 0.065 * k, 0.010, (80, 80, 84), 0.5)
    # the ramp up the passage, with its pipe rail (G2)
    x0, x1, ya, yb, zt = W + 0.02, 13.35, 6.6, 17.0, 0.45
    grey = (178, 174, 166)
    for k in range(8):
        a, b = ya + (yb - ya) * k / 8, ya + (yb - ya) * (k + 1) / 8
        za, zb = 0.032 + (zt - 0.032) * k / 8, 0.032 + (zt - 0.032) * (k + 1) / 8
        G.poly("Stone", [(x0, a, za), (x1, a, za), (x1, b, zb), (x0, b, zb)], tone(grey, 0.03), 0.3, want=Z)
        G.poly("Stone", [(x1, a, -0.1), (x1, b, -0.1), (x1, b, zb), (x1, a, za)], tone(grey, 0.03) * 0.8, 0.3, want=(1, 0, 0))
    box("Stone", (x0, yb, -0.1), (x1, 22.0, zt), grey, 0.3, "XYZ")
    G.poly("Stone", [(x0, ya, -0.1), (x1, ya, -0.1), (x1, ya, 0.032), (x0, ya, 0.032)], grey, 0.3, want=(0, -1, 0))
    zz = lambda y: 0.032 + (zt - 0.032) * min(1.0, max(0.0, (y - ya) / (yb - ya)))  # noqa: E731
    g = (164, 168, 170)
    for h in (0.86, 0.46):
        tube("Enamel", [(x1 - 0.06, ya - 0.05, zz(ya) + h), (x1 - 0.06, yb, zt + h), (x1 - 0.06, 21.9, zt + h)], 0.021, g, 0.4, 8)
    arc = [(x1 - 0.06, ya - 0.05 - 0.20 * math.sin(t), zz(ya) + 0.66 + 0.20 * math.cos(t)) for t in np.linspace(0, PI, 9)]
    tube("Enamel", arc, 0.021, g, 0.4, 8)
    for y in np.linspace(ya + 0.05, 21.8, 11):
        tube("Enamel", [(x1 - 0.06, y, zz(y)), (x1 - 0.06, y, zz(y) + 0.86)], 0.019, g, 0.4, 8)
    # the south side's pipes
    for y in (6.9, 18.2, 31.5):
        tube("Enamel", [(-0.07, y, TOP - 0.4), (-0.07, y, 0.1)], 0.05, c, 0.5, 9)
    # the alley: fat pipes, conduit, the service head (A1, A2)
    R = lambda x, z, d=0.08: (x, D + d, z)  # noqa: E731
    for x, r, zt_ in ((3.35, 0.06, 12.9), (7.35, 0.075, 12.4), (11.2, 0.055, 12.9)):
        tube("Enamel", [R(x, zt_, 0.09), R(x, 0.1, 0.09)], r, c, 0.5, 9)
        for z in (2.5, 5.7, 8.8, 11.8):
            box("Enamel", (x - 0.1, D, z), (x + 0.1, D + 0.10, z + 0.03), c, 0.5, "xXYzZ")
    for pts in ([(3.7, 2.7), (3.7, 7.2), (4.2, 7.5)], [(6.95, 2.45), (6.95, 3.3), (3.4, 3.3)], [(8.35, 2.6), (8.35, 4.0), (11.0, 4.0)]):
        tube("Enamel", [R(x, z, 0.025) for x, z in pts], 0.018, (196, 196, 190), 0.6, 6)
    lathe("Enamel", (4.2, D + 0.10), [(0.03, 7.4), (0.05, 7.5), (0.07, 7.6), (0.04, 7.7), (0.0, 7.72)], (150, 150, 148), 0.6, 10)
    for x, z in ((3.55, 1.0), (3.55, 1.6), (9.7, 1.2), (10.1, 1.2)):
        box("Enamel", (x - 0.14, D, z), (x + 0.14, D + 0.16, z + 0.45), tone((186, 188, 186), 0.03), 0.5, "xXYzZ")


# --- The terrace --------------------------------------------------------------------------------------------------------------------------
CANE = (194, 144, 80)


def armchair(x, y, yaw, z=0.03):
    """A cane bistro armchair: bamboo frame, round woven back, bowed arms."""
    c, s = math.cos(yaw), math.sin(yaw)
    P = lambda u, v, w: np.array([x + v * c - u * s, y + v * s + u * c, z + w])  # noqa: E731
    k = tone(CANE, 0.06, 0.02)
    for sg in (-1, 1):
        tube("Enamel", [P(0.23 * sg, 0.24, 0), P(0.225 * sg, 0.21, 0.44), P(0.265 * sg, 0.19, 0.64)], 0.015, k, 0.55, 6)
        tube("Enamel", [P(0.21 * sg, -0.27, 0), P(0.195 * sg, -0.20, 0.44)], 0.015, k, 0.55, 6)
        tube("Enamel", [P(0.265 * sg, 0.21, 0.645), P(0.285 * sg, 0.02, 0.665), P(0.27 * sg, -0.15, 0.665), P(0.215 * sg, -0.245, 0.67)], 0.016, k, 0.55, 6)
        tube("Enamel", [P(0.22 * sg, 0.21, 0.20), P(0.20 * sg, -0.235, 0.20)], 0.010, k, 0.55, 5)
    tube("Enamel", [P(-0.225, 0.22, 0.24), P(0.225, 0.22, 0.24)], 0.010, k, 0.55, 5)
    arch = [P(-0.195, -0.20, 0.42), P(-0.215, -0.235, 0.62), P(-0.195, -0.265, 0.78), P(-0.12, -0.29, 0.885), P(0, -0.30, 0.92), P(0.12, -0.29, 0.885), P(0.195, -0.265, 0.78), P(0.215, -0.235, 0.62), P(0.195, -0.20, 0.42)]
    tube("Enamel", arch, 0.016, k, 0.55, 6)
    rows = [(0.47, 0.19, -0.205), (0.57, 0.205, -0.225), (0.68, 0.20, -0.245), (0.78, 0.185, -0.265), (0.86, 0.13, -0.283), (0.905, 0.05, -0.295)]
    fw = P(0, 1, 0) - P(0, 0, 0)
    ring = [P(0.135 * math.sin(t), -0.254 - 0.045 * math.cos(t) * 0.8, 0.70 + 0.125 * math.cos(t)) + fw * 0.012 for t in np.linspace(0, 2 * PI, 17)[:-1]]
    for d in (0.0, -0.036):
        tube("Enamel", [p + fw * d for p in ring], 0.007, (150, 100, 54), 0.6, 4, True)
    weave = lambda i, j: tone((200, 150, 87) if (i + j) % 2 else (172, 122, 68), 0.05)  # noqa: E731
    zs, m = [r[0] for r in rows], 9
    at = lambda q: [float(np.interp(q, zs, [r[c] for r in rows])) for c in (1, 2)]  # noqa: E731
    lines = [zs[0] + (zs[-1] - zs[0]) * j / 10 for j in range(11)]
    for j, (z0, z1) in enumerate(zip(lines[:-1], lines[1:])):                         # close-woven cane, light over dark
        (h0, d0), (h1, d1) = at(z0), at(z1)
        for i in range(m):
            t0, t1 = -1 + 2 * i / m, -1 + 2 * (i + 1) / m
            q = [P(h0 * t0, d0, z0), P(h0 * t1, d0, z0), P(h1 * t1, d1, z1), P(h1 * t0, d1, z1)]
            G.poly("Enamel", q, weave(i, j), 0.8, want=fw)
            G.poly("Enamel", [p - fw * 0.012 for p in q], weave(i, j), 0.8, want=-fw)
    n = 8
    for i in range(n):
        for j in range(n):
            f = lambda a, b: P((0.20 + 0.025 * b / n) * (-1 + 2 * a / n), -0.205 + 0.42 * b / n, 0.465)  # noqa: E731
            G.poly("Enamel", [f(i, j), f(i + 1, j), f(i + 1, j + 1), f(i, j + 1)], weave(i, j), 0.8, want=Z)
    rim = [P(-0.20, -0.205, 0.465), P(0.20, -0.205, 0.465), P(0.225, 0.215, 0.465), P(-0.225, 0.215, 0.465)]
    mid = sum(rim) / 4
    G.poly("Enamel", [p - Z * 0.04 for p in rim], k * 0.7, 0.7, want=-Z)
    for a, b in zip(rim, rim[1:] + rim[:1]):
        G.poly("Enamel", [a, b, b - Z * 0.04, a - Z * 0.04], k, 0.6, want=(a + b) / 2 - mid)


def bistro(x, y, chairs, z=0.03, along=True):
    """A white table on a red iron foot, laid: black napkins, a white cube of flowers."""
    a, b = (0.40, 0.33) if along else (0.33, 0.40)
    rbox("Enamel", (x - a, y - b, z + 0.72), (x + a, y + b, z + 0.75), tone((232, 230, 226), 0.02), 0.4, 0.008, True)
    red = tone((206, 32, 36), 0.05)
    lathe("Enamel", (x, y), [(0.0, z + 0.075), (0.075, z + 0.08), (0.06, z + 0.13), (0.032, z + 0.17), (0.045, z + 0.26), (0.030, z + 0.30), (0.030, z + 0.60), (0.045, z + 0.63), (0.06, z + 0.70), (0.15, z + 0.72)], red, 0.35, 12)
    for k in range(4):
        t = PI / 4 + PI / 2 * k
        o = np.array([math.cos(t), math.sin(t), 0])
        tube("Enamel", [np.array([x, y, z + 0.10]) + o * 0.03, np.array([x, y, z + 0.085]) + o * 0.16, np.array([x, y, z + 0.025]) + o * 0.30], [0.03, 0.024, 0.020], red, 0.35, 7)
    vx, vy = x + RNG.uniform(-0.08, 0.08), y + RNG.uniform(-0.05, 0.05)
    rbox("Enamel", (vx - 0.05, vy - 0.05, z + 0.75), (vx + 0.05, vy + 0.05, z + 0.86), (244, 244, 242), 0.3, 0.006)
    clump((vx, vy, z + 0.91), 0.07, 0.07, 0.06, 26, 0.055, greens=[RNG.choice([(240, 110, 60), (238, 96, 130), (246, 206, 96), (246, 240, 236)]), (244, 130, 90), (92, 124, 60)])
    lathe("Enamel", (vx + 0.12, vy + 0.03), [(0.02, z + 0.75), (0.022, z + 0.80), (0.012, z + 0.83), (0.0, z + 0.835)], (200, 202, 204), 0.2, 7)
    for t in chairs:
        t = math.radians(t) + RNG.uniform(-0.10, 0.10)
        o = np.array([math.cos(t), math.sin(t)])
        r = (a if abs(o[0]) > 0.7 else b) + 0.30 + RNG.uniform(-0.05, 0.10)
        armchair(x + o[0] * r, y + o[1] * r, t + PI + RNG.uniform(-0.18, 0.18), z)
        px, py = x + o[0] * (a - 0.13), y + o[1] * (b - 0.13)
        lathe("Enamel", (px, py), [(0.0, z + 0.752), (0.085, z + 0.753), (0.10, z + 0.762), (0.0, z + 0.760)], (246, 246, 244), 0.25, 14)
        w, h = (0.045, 0.12) if abs(o[0]) > 0.7 else (0.12, 0.045)
        qx, qy = px + (0 if abs(o[0]) > 0.7 else 0.0), py
        rbox("Enamel", (qx - w, qy - h, z + 0.762), (qx + w, qy + h, z + 0.785), (30, 30, 32), 0.85, 0.006)


def tapered(x0, y0, x1, y1, h, e=0.05, z=0.03):
    """A tall white planter, narrower at its foot."""
    lo = [(x0 + e, y0 + e), (x1 - e, y0 + e), (x1 - e, y1 - e), (x0 + e, y1 - e)]
    hi = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    inn = [(x0 + 0.035, y0 + 0.035), (x1 - 0.035, y0 + 0.035), (x1 - 0.035, y1 - 0.035), (x0 + 0.035, y1 - 0.035)]
    c = (240, 240, 238)
    m = np.array([(x0 + x1) / 2, (y0 + y1) / 2, 0])
    for k in range(4):
        j = (k + 1) % 4
        w = np.array([hi[k][0] + hi[j][0], hi[k][1] + hi[j][1], 0]) / 2 - m
        G.poly("Enamel", [(*lo[k], z), (*lo[j], z), (*hi[j], z + h), (*hi[k], z + h)], [dirty(c, 0.16), dirty(c, 0.16), L(c), L(c)], 0.45, want=w)
        G.poly("Enamel", [(*hi[k], z + h), (*hi[j], z + h), (*inn[j], z + h), (*inn[k], z + h)], c, 0.45, want=Z)
        G.poly("Enamel", [(*inn[k], z + h), (*inn[j], z + h), (*inn[j], z + h - 0.06), (*inn[k], z + h - 0.06)], c, 0.45, want=-w)
    G.poly("Ground", [(*q, z + h - 0.05) for q in inn], (112, 88, 66), 0.95, want=Z)


FERN = [(66, 108, 44), (88, 132, 56), (56, 92, 40)]
PINKS = [(236, 84, 128), (244, 128, 160), (226, 60, 110), (250, 236, 236)]
CROTON = [(196, 170, 52), (150, 60, 44), (92, 116, 44), (206, 96, 52), (120, 140, 56)]


def flowers(x0, y0, x1, y1, z, h=0.30, blooms=PINKS, full=1.0):
    """Ferns spilling over a planter's rim with heads of blossom among them."""
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    area = rx * ry * 4
    bush((cx, cy, z + 0.02), (rx * 0.98, ry * 0.98, h * 0.75), FERN, 0.16, "small", 1.8, low=-0.1, heart=0.8)

    def spill():
        t = RNG.uniform(0, 2 * PI)
        o = np.array([math.cos(t), math.sin(t), 0])
        q = np.array([cx + rx * max(-1, min(1, 1.35 * o[0])), cy + ry * max(-1, min(1, 1.35 * o[1])), z + RNG.uniform(-0.08, 0.10)])
        return q + o * RNG.uniform(0.0, 0.10), o + Z * RNG.uniform(-0.2, 0.7), RNG.uniform(0.7, 1.0)
    sprigs(spill, 0.30, int(70 * full * (area + 0.25)), FERN, "frond", 0.4)
    n = int(20 * full * (area + 0.15))
    for _ in range(n):
        p = (cx + rx * RNG.uniform(-0.95, 0.95), cy + ry * RNG.uniform(-0.95, 0.95), z + h * RNG.uniform(0.6, 1.0))
        clump(p, 0.075, 0.075, 0.065, 20, 0.055, greens=[RNG.choice(blooms)])


def croton(x, y, z, r=0.26, h=0.42):
    bush((x, y, z + h * 0.45), (r, r, h * 0.55), CROTON, 0.21, "broad", 2.4, low=-0.7, heart=0.62)


def rope(p, q, sag=0.28, colour=(24, 26, 34)):
    p, q = np.array(p, float), np.array(q, float)
    tube("Enamel", [p + (q - p) * t - Z * sag * 4 * t * (1 - t) for t in np.linspace(0, 1, 11)], 0.016, colour, 0.8, 6)


def stanchion(x, y, z):
    lathe("Enamel", (x, y), [(0.15, z), (0.15, z + 0.025), (0.03, z + 0.05), (0.022, z + 0.07), (0.022, z + 0.92), (0.034, z + 0.95), (0.02, z + 0.985), (0.0, z + 0.99)], (150, 152, 156), 0.22, 14)


def parasol(x, y, h, colour, pole, base, sag):
    """A square market umbrella: taut on four corner ribs, its hem hanging in a bow between them, a small vent
    at the top, a wooden pole in a round iron foot. h: to the ridge."""
    r, zr, zt, n, m = 1.46, 0.03 + h - 0.37, 0.03 + h + 0.12, 10, 7
    c = tone(colour, 0.02, 0.006)

    def at(k, a, p):
        """Side k; a -1..1 along the hem; p 0 at the hem, 1 at the top."""
        t = PI / 2 * k
        o, s = np.array([math.cos(t), math.sin(t), 0]), np.array([-math.sin(t), math.cos(t), 0])
        q = r * (1 - p)
        bow = (1 - a * a) * (1 - p) ** 1.5
        dip = 0.055 * math.sin(PI * p) + sag * bow
        return np.array([x, y, 0]) + o * (q - 0.10 * bow) + s * q * a + Z * (zr + (zt - zr) * p - dip)
    for k in range(4):
        ps = [0, 0.12, 0.28, 0.45, 0.62, 0.80, 0.93, 1.0]
        for p0, p1 in zip(ps[:-1], ps[1:]):
            f = lambda a, p: at(k, a, p)  # noqa: E731
            for i in range(n):
                a0, a1 = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
                q = [f(a0, p0), f(a1, p0), f(a1, p1), f(a0, p1)] if p1 < 1 else [f(a0, p0), f(a1, p0), f(a0, 1.0)]
                nn = []
                for a, p in ((a0, p0), (a1, p0), (a1, p1), (a0, p1)):
                    p = min(p, 0.98)
                    v = np.cross(f(a + 0.01, p) - f(a - 0.01, p), f(a, p + 0.01) - f(a, p - 0.01))
                    nn.append(v / np.linalg.norm(v) * (1 if v[2] > 0 else -1))
                sh = c * (1.0 - 0.10 * (1 - p0) * RNG.uniform(0.0, 0.5))
                G.poly("Fabric", q, sh, 0.5, normals=nn[: len(q)], want=Z)
                G.poly("Fabric", [v - Z * 0.004 for v in q], sh, 0.5, normals=[-v for v in nn[: len(q)]], want=-Z)
        for i in range(n):                                                                # the hem, turned down
            q0, q1 = at(k, -1 + 2 * i / n, 0), at(k, -1 + 2 * (i + 1) / n, 0)
            t = PI / 2 * k
            o = np.array([math.cos(t), math.sin(t), 0])
            for sg in (1, -1):
                e = o * 0.002 * sg
                G.poly("Fabric", [q0 + e, q1 + e, q1 + e - Z * 0.045, q0 + e - Z * 0.045], c * 0.96, 0.5, want=o * sg)
        for i in range(4):                                                                # the vent: a second small top a finger above
            a0, a1 = -1 + 2 * i / 4, -1 + 2 * (i + 1) / 4
            up = Z * 0.022
            q = [at(k, a0, 0.78) + up, at(k, a1, 0.78) + up, at(k, 0, 1.0) + up]
            G.poly("Fabric", q, c * 1.0, 0.5, want=Z)
            G.poly("Fabric", [v - Z * 0.004 for v in q], c, 0.5, want=-Z)
        rib = [at(k, 1, p) - Z * 0.016 for p in (0.01, 0.25, 0.5, 0.75, 0.97)]
        tube("Enamel", rib, 0.011, pole, 0.6, 5)
        mid = at(k, 0, 0.0)
        tube("Enamel", [at(k, 0, p) - Z * 0.016 for p in (0.02, 0.25, 0.5, 0.75, 0.97)], 0.010, pole, 0.6, 5)
        for a in (0, 1):
            tube("Enamel", [at(k, a, 0.52) - Z * 0.02, (x, y, zr - 0.14)], 0.009, pole, 0.6, 5)
        del mid
    lathe("Enamel", (x, y), [(0.026, 0.06), (0.026, zr - 0.20), (0.045, zr - 0.18), (0.045, zr - 0.10), (0.024, zr - 0.08), (0.024, zt)], pole, 0.55, 12)
    lathe("Enamel", (x, y), [(0.0, zt + 0.010), (0.07, zt + 0.018), (0.075, zt + 0.035), (0.03, zt + 0.055), (0.0, zt + 0.06)], (240, 240, 236), 0.4, 14)
    lathe("Enamel", (x, y), [(0.27, 0.03), (0.27, 0.07), (0.12, 0.10), (0.045, 0.14), (0.042, 0.34), (0.0, 0.34)], base, 0.6, 20)


def lantern(x, y, top_, z):
    """A small square basket of brown cane on a cord, a rosy lamp inside."""
    tube("Enamel", [(x, y, top_), (x + 0.004, y, z + 0.20)], 0.006, (60, 46, 36), 0.7, 5)
    a = 0.075
    box("Neon", (x - a * 0.62, y - a * 0.62, z + 0.02), (x + a * 0.62, y + a * 0.62, z + 0.17), (255, 104, 92), 0.35, "xXyYzZ")
    cane = (156, 92, 52)
    for k in range(6):
        zz = z + 0.037 * k
        box("Enamel", (x - a, y - a, zz), (x + a, y + a, zz + 0.015), tone(cane, 0.10), 0.85, "xXyYzZ")
    for u in (-1, -0.33, 0.33, 1):
        for q in ((x + a * u, y - a), (x + a * u, y + a), (x - a, y + a * u), (x + a, y + a * u)):
            box("Enamel", (q[0] - 0.007, q[1] - 0.007, z), (q[0] + 0.007, q[1] + 0.007, z + 0.20), tone(cane, 0.10), 0.85, "xXyYZz")


def terrace():
    wood, dark = (168, 132, 98), (62, 60, 60)
    for i, (x, y, c, h) in enumerate(M.UMBRELLAS):
        parasol(x, y, h, c, wood, dark, 0.075 if i < 4 else 0.13)
        for dx, dy in ((-0.42, 0.30), (0.62, 0.42), (0.35, -0.55))[: 3 if i % 2 else 2]:
            lantern(x + dx, y + dy, 0.03 + h - 0.05 - 0.30 * max(abs(dx), abs(dy)), 1.50 + 0.05 * ((i + (dx > 0)) % 3))
    sets = [(0, 180), (0, 180), (0, 180), (0, 180), (0, 180), (0, 180), (0, 180), (0, 180, 90), (0, 180), (0, 180), (0, 180, 90), (0, 180), (90, 180), (0, 180)]
    for (x, y), ch in zip(M.TABLES, sets):
        bistro(x, y, ch)
    # planters
    for x0, y0, x1, y1, h, kind in ((6.42, -6.25, 7.32, -5.78, 0.66, 1), (-0.85, -5.45, -0.10, -4.95, 0.66, 1), (-0.70, -4.70, 0.05, -4.22, 0.52, 1),
                                    (12.92, -6.20, 13.47, -5.68, 0.36, 2), (13.62, -5.98, 14.10, -5.52, 0.64, 1), (13.15, -4.35, 13.62, -3.88, 0.46, 2)):
        tapered(x0, y0, x1, y1, h)
        if kind == 1:
            flowers(x0, y0, x1, y1, h + 0.0)
        else:
            croton((x0 + x1) / 2, (y0 + y1) / 2, h - 0.02, (x1 - x0) * 0.50)
    clump((-0.30, -4.45, 1.00), 0.26, 0.22, 0.30, 170, 0.10, greens=FERN)                       # bougainvillea at the left end
    clump((-0.30, -4.45, 1.06), 0.30, 0.26, 0.32, 150, 0.055, greens=PINKS[:3] + [(248, 206, 90)])
    lathe("Enamel", (8.72, -5.72), [(0.12, 0.03), (0.135, 0.05), (0.19, 0.44), (0.20, 0.47), (0.175, 0.47), (0.165, 0.43), (0.0, 0.42)], (240, 240, 238), 0.4, 20)
    paddles(8.72, -5.72, 0.42)
    # the menu board
    x, y = 7.16, -1.50
    box("Enamel", (x - 0.035, y - 0.03, 0.03), (x + 0.035, y + 0.03, 1.0), (176, 132, 84), 0.7, "xXyY")
    box("Enamel", (x - 0.20, y - 0.16, 0.03), (x + 0.20, y + 0.16, 0.07), (150, 110, 70), 0.7, "xXyYZ")
    f = Facet((x - 0.27, y - 0.035), (x + 0.27, y - 0.035))
    f.box("Enamel", 0, 0.54, 0.86, 1.60, -0.02, 0.02, (232, 200, 110), 0.5, "oilrTB")
    f.quad("Enamel", 0.03, 0.51, 0.89, 1.57, 0.022, (246, 242, 232), 0.4)
    for r in range(6):
        for c in range(2):
            u = 0.07 + 0.22 * c
            f.quad("Enamel", u, u + 0.085, 0.93 + 0.095 * r, 0.985 + 0.095 * r, 0.024, tone(RNG.choice([(196, 120, 66), (206, 160, 84), (150, 80, 50), (214, 90, 60)]), 0.1), 0.4)
            f.quad("Enamel", u + 0.10, u + RNG.uniform(0.15, 0.19), 0.955 + 0.095 * r, 0.967 + 0.095 * r, 0.024, (90, 84, 78), 0.5)
    f.quad("Enamel", 0.12, 0.42, 1.51, 1.535, 0.024, (206, 60, 50), 0.4)
    # the black fan on its bin
    x, y = 7.92, -1.05
    rbox("Enamel", (x - 0.24, y - 0.17, FL), (x + 0.24, y + 0.17, FL + 0.30), (34, 34, 36), 0.6, 0.02)
    tube("Enamel", [(x, y, FL + 0.28), (x, y, 1.60)], 0.022, (34, 34, 36), 0.4, 8)
    f = Facet((x - 0.3, y - 0.02), (x + 0.3, y - 0.02))
    for d in (0.05, 0.15):
        for rr in (0.30, 0.22, 0.14, 0.06):
            f.tube("Enamel", [(0.3 + rr * math.cos(t), 1.62 + rr * math.sin(t), d) for t in np.linspace(0, 2 * PI, 25)[:-1]], 0.005 if rr < 0.3 else 0.010, (34, 34, 36), 0.4, 5, True)
        for t in np.linspace(0, 2 * PI, 17)[:-1]:
            f.tube("Enamel", [(0.3 + 0.03 * math.cos(t), 1.62 + 0.03 * math.sin(t), d), (0.3 + 0.30 * math.cos(t), 1.62 + 0.30 * math.sin(t), d - (0.015 if d > 0.1 else 0))], 0.0035, (34, 34, 36), 0.4, 4)
    for k in range(4):
        t = PI / 2 * k + 0.4
        q = [(0.3, 1.62, 0.09), (0.3 + 0.25 * math.cos(t), 1.62 + 0.25 * math.sin(t), 0.09), (0.3 + 0.25 * math.cos(t + 0.75), 1.62 + 0.25 * math.sin(t + 0.75), 0.11)]
        mu, mz = sum(v[0] for v in q) / 3, sum(v[1] for v in q) / 3
        r_ = [(mu + (u - mu) * 0.96, mz + (z - mz) * 0.96, d - 0.001) for u, z, d in q]
        f.poly("Enamel", q, (70, 70, 72), 0.4)
        f.poly("Enamel", r_, (70, 70, 72), 0.4, want=(0, 0, -1))
    # chrome posts and ropes
    for a, b in (((4.55, -1.15), (5.0, -0.45)), ((-0.28, -1.0), (-0.62, -0.1))):
        zf = FL if a[0] > 0 else 0.03
        for p in (a, b):
            stanchion(*p, zf)
        rope((*a, zf + 0.90), (*b, zf + 0.90))


def paddles(x, y, z):
    """The dark broad-leaved plant in the white pot: a few upright paddles."""
    for k, (lean, hh, w) in enumerate(((0.10, 0.72, 0.13), (0.28, 0.60, 0.12), (0.22, 0.50, 0.11), (0.38, 0.44, 0.11), (0.06, 0.84, 0.12))):
        a = 2.4 * k + 0.5
        o, s = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
        b = np.array([x, y, z]) + o * 0.03
        tube("Enamel", [b, b + Z * hh * 0.45 + o * lean * hh * 0.3], 0.010, (70, 104, 50), 0.6, 5)
        rib = [b + Z * hh * (0.40 + 0.68 * t) + o * lean * hh * (0.3 + 1.1 * t * t) for t in np.linspace(0, 1, 7)]
        c = tone((38, 74, 40), 0.12)
        for i in range(6):
            w0, w1 = (w * math.sin(PI * min(1, j / 6 * 0.9 + 0.08)) ** 0.7 for j in (i, i + 1))
            for sg in (1, -1):
                q = [rib[i], rib[i] + s * sg * w0 + o * w0 * 0.2, rib[i + 1] + s * sg * w1 + o * w1 * 0.2, rib[i + 1]]
                n = np.cross(q[1] - q[0], q[3] - q[0])
                n /= max(np.linalg.norm(n), 1e-9)
                n = -n if n @ o > 0 else n
                G.poly("Leaf", q, c, 0.1, want=n)
                G.poly("Leaf", [p - n * 0.0015 for p in q], c * 0.8, 0.1, want=-n)


def palm():
    """The coconut palm at the kerb before the passage, wound with lights, a green lamp and a grey box on it."""
    x, y, h, lean, fr = M.PALM
    coconut(x, y, h, lean, fr, 26)
    at = lambda z: np.array([x + lean[0] * z / h * (1 - 0.55 * (1 - z / h)), y + lean[1] * z / h * (1 - 0.55 * (1 - z / h)), z])  # noqa: E731
    r = lambda z: (0.17 * math.exp(-z / 0.45) + 0.125 - 0.035 * z / h) * (0.9 + 0.025 * h) + 0.012  # noqa: E731
    n, turns, top_ = 300, 22, 6.6
    pts = []
    for k in range(n + 1):
        z = 0.25 + top_ * k / n
        t = 2 * PI * turns * k / n
        pts.append(at(z) + np.array([math.cos(t), math.sin(t), 0]) * r(z))
    tube("Enamel", pts, 0.0055, (28, 40, 32), 0.7, 4)
    for k in range(0, n, 2):                                                             # the bulbs: small cool-white beads
        p = pts[k]
        z = p[2]
        o = p - at(z)
        o /= np.linalg.norm(o)
        c = p + o * 0.012
        s = np.cross(o, Z)
        tip = c + o * 0.022
        ring = [c + (s * math.cos(a) + Z * math.sin(a)) * 0.014 for a in (0, PI / 2, PI, 3 * PI / 2)]
        for i in range(4):
            q = [ring[i], ring[(i + 1) % 4], tip]
            G.poly("Neon", q, (236, 242, 255), 1.0, want=o + (ring[i] + ring[(i + 1) % 4]) / 2 - c)
    wire = [at(z) + np.array([0.16, -0.10, 0]) * (r(z) / 0.17) for z in np.linspace(0.1, 6.4, 12)]
    tube("Enamel", wire, 0.013, (226, 226, 222), 0.6, 6)
    p = at(3.30) + np.array([-0.20, -0.16, 0])                                                # the green lamp
    green = (74, 134, 108)
    lathe("Enamel", (p[0], p[1]), [(0.0, 2.92), (0.05, 2.94), (0.07, 3.02), (0.10, 3.06), (0.12, 3.20), (0.155, 3.24), (0.155, 3.28), (0.11, 3.36), (0.0, 3.40)], green, 0.45, 16)
    p = at(2.75) + np.array([0.05, -0.24, 0])
    rbox("Enamel", (p[0] - 0.11, p[1] - 0.06, 2.60), (p[0] + 0.11, p[1] + 0.06, 2.90), (196, 196, 190), 0.5, 0.012, True)
    q = at(2.95) + np.array([0.16, -0.18, 0])
    lathe("Enamel", (q[0], q[1]), [(0.0, 2.90), (0.05, 2.91), (0.06, 3.02), (0.02, 3.10), (0.0, 3.10)], green, 0.45, 12)


# --- The ground ---------------------------------------------------------------------------------------------------------------------------------
def grounds():
    x0, _, x1, y1 = M.LOT
    yb = M.PLINTH
    split = 8.0
    tan, rose = M.WALK2, M.WALK
    walk_to_kerb(x0, split, yb, tan, 1.05, kerb=False)
    walk_to_kerb(split, x1, yb, rose, 0.82, kerb=False)
    dark = (52, 50, 48)
    cx, cy = 12.0, -4.6                                                                   # the patch of green mosaic round a cover (G2)
    lathe("Stone", (10.35, -6.15), [(0.42, 0.032), (0.0, 0.0325)], (150, 146, 118), 0.3, 24)
    for a, b, c, d, col, s in ((x0, yb, -0.05, y1, tan, 1.2), (12.0, yb, x1, 6.6, rose, 0.82), (13.35, 6.6, x1, y1, tan, 1.2)):
        tiles(a, b, c, d, 0.03, s, (col,), 0.005, spread=0.05)
    tiles(-0.05, 0.0, 0.0, y1, 0.03, (0.05, 1.2), (tan,), 0.0)
    tiles(W, 0.0, 12.0, 6.6, 0.03, (0.09, 1.2), (tan,), 0.0)
    tiles(W, 22.0, 13.35, y1, 0.03, 1.2, (tan,), 0.005)
    # the kerb: yellow, with a storm drain cut in it (G2, G3)
    yellow = (238, 184, 78)
    ky = lambda x: float(deco.kerb_y(M, x) or -8.8)  # noqa: E731
    n = 20
    drain = (10.7, 12.0)
    ss = sorted([x0 + (x1 - x0) * k / n for k in range(n + 1)] + list(drain))
    for a, b in zip(ss[:-1], ss[1:]):
        if b - a < 1e-4:
            continue
        ka, kb = ky(a), ky(b)
        m = (a + b) / 2
        c = dirty(tone(yellow, 0.05), RNG.uniform(0.05, 0.22))
        G.poly("Stone", [(a, ka, 0.03), (b, kb, 0.03), (b, kb + 0.15, 0.03), (a, ka + 0.15, 0.03)], c, 0.2, want=Z)
        G.poly("Stone", [(a, ka + 0.15, 0.0), (b, kb + 0.15, 0.0), (b, kb + 0.15, 0.03), (a, ka + 0.15, 0.03)], c * 0.8, 0.3, want=(0, 1, 0))
        if drain[0] < m < drain[1]:
            G.poly("Stone", [(a, ka, -0.02), (b, kb, -0.02), (b, kb, 0.03), (a, ka, 0.03)], c * 0.9, 0.3, want=(0, -1, 0))
            G.poly("Stone", [(a, ka + 0.12, -0.14), (b, kb + 0.12, -0.14), (b, kb + 0.12, 0.0), (a, ka + 0.12, 0.0)], (22, 20, 18), 0.4, want=(0, -1, 0))
            G.poly("Stone", [(a, ka, -0.02), (b, kb, -0.02), (b, kb + 0.12, -0.02), (a, ka + 0.12, -0.02)], (40, 38, 34), 0.4, want=-Z)
        else:
            G.poly("Stone", [(a, ka, -0.14), (b, kb, -0.14), (b, kb, 0.03), (a, ka, 0.03)], c * 0.9, 0.3, want=(0, -1, 0))
    for x, s in ((drain[0], 1), (drain[1], -1)):
        k = ky(x)
        G.poly("Stone", [(x, k, -0.14), (x, k + 0.12, -0.14), (x, k + 0.12, 0.0), (x, k, 0.0)], (120, 100, 50), 0.4, want=(s, 0, 0))
    for x, s in ((x0, -1), (x1, 1)):                                                        # the ends of the paving
        k = ky(x)
        G.poly("Stone", [(x, k, -0.14), (x, y1, -0.14), (x, y1, 0.017), (x, k, 0.017)], (150, 142, 132), 0.3, want=(s, 0, 0))
    for a, b in ((x0, 0.0), (W, x1)):
        G.poly("Stone", [(a, y1, -0.14), (b, y1, -0.14), (b, y1, 0.017), (a, y1, 0.017)], (150, 142, 132), 0.3, want=(0, 1, 0))
    del dark, cx, cy


def model():
    for part in (walls, bands, box_windows, ledge_, signs, ground_floor, top, sides, terrace, palm, grounds):
        part()
        if os.environ.get("ST_COUNT"):
            print("COUNT", part.__name__, G.count())


V = standard_views(W, H, D)
V["day"] = dict(eye=(-1.2, -19.0, 1.75), at=(6.9, 0.0, 6.7), fov=50)
V["front"] = dict(eye=(W / 2, -36.0, 4.2), at=(W / 2, 0, 7.0), fov=27)
V["street"] = dict(eye=(-3.6, -10.4, 1.7), at=(6.4, -1.2, 4.6), fov=66)
V["close"] = dict(eye=(1.6, -8.3, 1.65), at=(7.3, 0.4, 3.0), fov=58)
V["right"] = dict(eye=(W + 9.5, -15.0, 1.8), at=(8.6, 1.0, 6.4), fov=56)
V["left"] = dict(eye=(-15.0, -16.0, 9.0), at=(4.0, 8.0, 6.0), fov=50)
V["north"] = dict(eye=(W + 20.0, 6.0, 8.0), at=(W, 16.0, 6.0), fov=72)
V["south"] = dict(eye=(-20.0, 10.0, 8.0), at=(0.0, 18.0, 6.0), fov=72)
V["aerial"] = dict(eye=(W + 16.0, -22.0, 28.0), at=(W * 0.5, 9.0, 6.0), fov=42)
V["above"] = dict(eye=(W * 0.5 - 14.0, 12.0, 42.0), at=(W * 0.5, 16.0, 6.0), fov=52)
V["back"] = dict(eye=(W * 0.5 + 5.0, D + 14.0, 6.0), at=(W * 0.5, D, 6.0), fov=62)
V["passage"] = dict(eye=(13.7, 34.0, 4.0), at=(12.6, 8.0, 4.0), fov=60)
V["south_near"] = dict(eye=(-9.0, 2.0, 5.0), at=(0.0, 16.0, 5.0), fov=70)
V["grille"] = dict(eye=(W + 1.6, 0.0, 6.9), at=(W, 0.75, 6.75), fov=40)
V["sign"] = dict(eye=(2.4, -6.2, 4.4), at=(5.2, 0.0, 4.6), fov=52)
V["blade"] = dict(eye=(11.2, -4.2, 5.4), at=(8.3, 0.0, 7.0), fov=56)
V["shops"] = dict(eye=(3.6, -3.9, 1.65), at=(3.9, 0.6, 1.6), fov=62)
V["gelato"] = dict(eye=(9.9, -3.9, 1.65), at=(9.8, 0.4, 1.8), fov=58)
V["terrace_top"] = dict(eye=(6.0, -9.5, 7.5), at=(6.2, -3.6, 0.6), fov=74)
V["match"] = M.CAMERAS["G3"]
V["match_wide"] = M.CAMERAS["G3_wide"]
V["match_right"] = M.CAMERAS["G2"]
V["match_right_wide"] = M.CAMERAS["G2_wide"]
V["match_front"] = M.CAMERAS["F"]
# ST_CLEAR=1 leaves the neighbours out, for looking at the sides and the back
run(model, V, clear={i for i, *_ in deco.neighbours(M, 90)} if os.environ.get("ST_CLEAR") else ())
