"""The Avalon Hotel in Blender: sizes, cameras, colours and lights are in avalon.py.

  Tools/landmarks/bl.sh avalon [--reuse] [--draft] [--audit] [--save] [--render day front street close side7 night match ...]
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import avalon as M  # noqa: E402
from deco_kit import *  # noqa: E402,F403
import deco_kit as kit  # noqa: E402
from kit import offset_polyline, stroke_outline  # noqa: E402
from letters import ellipse  # noqa: E402

begin(M, seed=1941, wall=M.WALL, trim=M.TRIM, frame=(240, 240, 236), drips=(M.LEDGE2, M.LEDGE3, M.PARAPET), lit=0.5)

W, D = M.W, M.D
GREEN, YELLOW, PANEL, CREAM, CANVAS = M.GREEN, M.YELLOW, M.PANEL, M.CREAM, M.CANVAS
GREY_FRAME = (212, 213, 208)
F = M.FLOOR
BASE = 3.85                     # where the upper walls start, over the porch
YB = 35.4, 32.2, 29.2           # the bays' east faces on 7th Street
XB = -1.75, 0.0, 2.59, 3.54     # the bays' and the wing's south faces
BODY = Path.plan([(XB[0], D), (XB[0], YB[0]), (XB[1], YB[0]), (XB[1], YB[1]), (XB[2], YB[1]), (XB[2], YB[2]), (XB[3], YB[2]), (XB[3], M.BLOCK),
                  (0, M.BLOCK), (0, 0), (W, 0), (W, D)])
Y0 = {0: D, 2: YB[0], 4: YB[1], 6: YB[2], 8: M.BLOCK}
X0 = {1: XB[0], 3: XB[1], 5: XB[2]}


def south(k, y):                # the walls that look onto 7th Street; k: 0, 2, 4 the bays, 6 the wing, 8 the main block
    return BODY.S(k, Y0[k] - y)


def east(k, x):                 # the bays' faces toward the ocean
    return BODY.S(k, x - X0[k])


def west(x):
    return BODY.S(7, XB[3] - x)


def front(x):
    return BODY.S(9, x)


def north(y):
    return BODY.S(10, y)


def back(x):
    return BODY.S(11, W - x)


def s_at(path, p):
    """The distance along a path of straight sides of the plan point nearest p."""
    best = (1e9, 0.0)
    for g in path.segs:
        if g.line:
            v = np.array(p[:2]) - g.a
            u = min(max(float(v @ g.t), 0.0), g.ln)
            best = min(best, (float(np.linalg.norm(v - g.t * u)), g.s + u))
    return best[1]


# --- Windows ----------------------------------------------------------------------------------------------
def shade(f, a, b, z0, z1, d, lit):
    """The top of a light with a cream roller shade down behind the glass."""
    if lit:
        pane(f, a, b, z0, z1, d, room(True, "curtain"), (158, 162, 152))
    else:
        e = RNG.uniform(-0.01, 0.01)
        f.poly("Enamel", [(a, z0, d), (b, z0, d), (b, z1, d), (a, z1, d)], tone((206, 206, 194), 0.04), 0.16, normals=[(e, RNG.uniform(-0.01, 0.01), 1)] * 4)


def steel(f, u0, u1, z0, z1, alpha=None, units=2, rows=4, frame=None, d=0.0):
    """Side-by-side lights with three thin bars each, a cream shade drawn down behind the top row."""
    c = tone(frame or STYLE.frame, 0.02, 0.004)
    lit = RNG.random() < STYLE.lit
    style = RNG.choices(("curtain", "dark"), (58, 42))[0]
    frame_(f, u0, u1, z0, z1, d, 0.05, 0.05, c)
    lo, hi = z0 + 0.05, z1 - 0.05
    w = (u1 - u0 - 0.10) / units
    drop = RNG.choice((1, 1, 1, 1, 2)) if rows > 2 else 1
    for k in range(units):
        a, b = u0 + 0.05 + w * k, u0 + 0.05 + w * (k + 1)
        zs = hi - (hi - lo) * drop / rows
        shade(f, a, b, zs, hi, d + 0.006, lit)
        pane(f, a, b, lo, zs, d + 0.006, room(lit, style))
        if k:
            f.box("Enamel", a - 0.045, a + 0.045, lo, hi, d, d + 0.045, c, 0.42, "olr")
        for r in range(1, rows):
            z = lo + (hi - lo) * r / rows
            f.box("Enamel", a, b, z - 0.012, z + 0.012, d, d + 0.024, c, 0.42, "oTB")


def tall(f, u0, u1, z0, z1, alpha=None, units=2, drop=0.42, frame=(226, 226, 221), head=0.26, d=0.0, lit=None):
    """The ground floor's big lights: a ribbed shutter box over them, a shade half way down."""
    c = tone(frame, 0.02, 0.004)
    lit = RNG.random() < 0.8 if lit is None else lit
    for k in range(3):
        za = z1 - head + head * k / 3
        f.poly("Enamel", [(u0, za, d + 0.055), (u1, za, d + 0.055), (u1, za + head / 3, d + 0.030), (u0, za + head / 3, d + 0.030)], c, 0.5, want=(0, 0.2, 1))
        f.poly("Enamel", [(u0, za, d + 0.0), (u1, za, d + 0.0), (u1, za, d + 0.055), (u0, za, d + 0.055)], dirty(c, 0.3), 0.5, want=(0, -1, 0))
    z1 -= head
    frame_(f, u0, u1, z0, z1, d, 0.06, 0.06, c)
    lo, hi = z0 + 0.06, z1 - 0.06
    w = (u1 - u0 - 0.12) / units
    for k in range(units):
        a, b = u0 + 0.06 + w * k, u0 + 0.06 + w * (k + 1)
        zs = hi - (hi - lo) * drop
        if drop:
            shade(f, a, b, zs, hi, d + 0.006, lit)
        pane(f, a, b, lo, zs, d + 0.006, room(lit, "dark"))
        if k:
            f.box("Enamel", a - 0.05, a + 0.05, lo, hi, d, d + 0.055, c, 0.42, "olr")


def opening(path, s0, s1, z0, z1):
    return (min(s0, s1), max(s0, s1), z0, z1)


# --- Mouldings ----------------------------------------------------------------------------------------------
def brow(path, s0, s1, top, proj=M.LEDGE, h=0.145, colour=None):
    """A ledge with square ends and a green edge."""
    ledge(path, s0, s1, top - h, top, proj, colour or (240, 236, 226), edge=GREEN, edge_h=h - 0.014, round_l=False, round_r=False)


def sill_line(path, s0, s1, top, d=0.0):
    band(path, s0, s1, [(d, top - 0.105), (d + 0.05, top - 0.105), (d + 0.05, top - 0.012), (d + 0.038, top), (d, top)], GREEN, wear=0.12)
    band(path, s0, s1, [(d, top - 0.150), (d + 0.014, top - 0.150), (d + 0.014, top - 0.132), (d, top - 0.132)], (226, 222, 210), wear=0.2)


def clapboards(path, s0, s1, z0, z1, n, d=0.0):
    """White boards, each leaning out at its foot."""
    h = (z1 - z0) / n
    prof = []
    for k in range(n):
        prof += [(d + 0.034, z0 + h * k), (d + 0.008, z0 + h * (k + 1) - 0.001)]
    band(path, s0, s1, [(d, z0)] + prof + [(d, z1)], (238, 239, 238), wear=0.07)


def slots(f, uc, z, n=6):
    """The attic's row of little vent holes."""
    for k in range(n):
        u = uc + (k - (n - 1) / 2) * 0.128
        f.quad("Enamel", u - 0.045, u + 0.045, z - 0.022, z + 0.022, 0.002, (34, 34, 34), 0.95)
        f.box("Stucco", u - 0.05, u + 0.05, z + 0.022, z + 0.034, 0, 0.008, M.WALL, 0.12, "oTB")


def plaque(f, uc):
    """A green reeded tile in a cream U on the parapet."""
    z0, z1 = 12.03, 12.96
    for a, b, lo, hi in ((uc - 0.46, uc - 0.31, z0, z1), (uc + 0.31, uc + 0.46, z0, z1), (uc - 0.31, uc + 0.31, z0, z0 + 0.13)):
        f.box("Stucco", a, b, lo, hi, 0, 0.035, tone(CREAM, 0.02), 0.14)
    f.box("Stucco", uc - 0.21, uc + 0.21, 12.27, 12.88, 0, 0.018, GREEN, 0.14)
    for k in range(5):
        u = uc - 0.21 + 0.42 * (k + 0.5) / 5
        q = [(u + 0.036 * math.sin(t), 0.018 + 0.026 * math.cos(t), math.sin(t), math.cos(t)) for t in np.linspace(-PI / 2, PI / 2, 5)]
        for zz, w in ((12.29, -1), (12.86, 1)):
            f.poly("Stucco", [(v[0], zz, v[1]) for v in q], GREEN, 0.14, want=(0, w, 0))
        for a, b in zip(q[:-1], q[1:]):
            f.poly("Stucco", [(a[0], 12.29, a[1]), (b[0], 12.29, b[1]), (b[0], 12.86, b[1]), (a[0], 12.86, a[1])], tone(GREEN, 0.03), 0.14,
                   normals=[(a[2], 0, a[3] + 1e-3), (b[2], 0, b[3] + 1e-3), (b[2], 0, b[3] + 1e-3), (a[2], 0, a[3] + 1e-3)])


# --- The body ---------------------------------------------------------------------------------------------------
Z2, Z3 = (5.72, M.LEDGE2 - 0.15), (8.83, M.LEDGE3 - 0.15)
ZW = (2.66, 4.31), (5.75, M.LEDGE2 - 0.16), (8.85, M.LEDGE3 - 0.16)
FRONT_WINDOWS = [(4.53, 6.36), (7.77, 9.59), (11.08, 12.90), (14.37, 16.20), (17.70, 19.51)]
SOUTH_WINDOWS = [(12.52, 10.62, 2), (8.62, 7.88, 1), (6.57, 5.88, 1)]
WING_WINDOWS = [(28.41, 26.60), (25.05, 23.25), (21.75, 19.98), (18.45, 16.66), (15.17, 13.42)]


def body():
    holes, grey, make = [], [], []

    def add(h, **how):
        holes.append(h)
        make.append((h, how))
    for z0, z1 in (Z2, Z3):
        for a, b in FRONT_WINDOWS:
            add((front(a), front(b), z0, z1))
            for c, d in ((a - 0.38, a), (b, b + 0.37)):
                grey.append((max(front(c), front(M.TOWER_X)), front(d), z0 - 0.03, z1, PANEL))
        for a, b, n in SOUTH_WINDOWS:
            add((south(8, a), south(8, b), z0, z1), units=n, frame=GREY_FRAME)
            for c, d in (((b, b - 0.33),) if n == 2 else ((a + 0.35, a), (b, b - 0.42))):
                grey.append((south(8, c), south(8, d), z0 - 0.03, z1, PANEL))
        add((west(1.10), west(0.18), z0, z1), units=1, frame=GREY_FRAME)
    for k, (z0, z1) in enumerate(ZW):
        for a, b in WING_WINDOWS[:4 if k == 0 else 5]:
            add((south(6, a), south(6, b), z0, z1), frame=GREY_FRAME)
        add((south(0, 37.60), south(0, 35.62), z0 - (0.16, 0.10, 0.07)[k], z1 - (0.13, 0.08, 0.05)[k]), frame=GREY_FRAME)
        add((east(1, -1.50), east(1, -0.62), z0, z1), units=1, frame=GREY_FRAME)
        add((south(2, 33.35), south(2, 32.45), z0, z1), units=1, frame=GREY_FRAME)
        add((east(3, 0.27), east(3, 2.15), z0, z1), frame=GREY_FRAME)
        add((south(4, 31.05), south(4, 29.42), z0, z1), frame=GREY_FRAME)
        add((east(5, 2.78), east(5, 3.38), z0, z1), units=1, frame=GREY_FRAME)
    alley = []
    for z in (2.7, 5.8, 8.9):                               # Ocean Court, about right from Street View
        for x0, x1 in ((3.3, 3.85), (8.0, 9.5), (10.1, 10.6), (12.2, 13.7), (16.2, 17.7)):
            alley.append((back(x1), back(x0), z, z + (1.5 if x1 - x0 > 1 else 1.25)))
    for z in (4.5, 7.6, 11.0):
        alley.append((back(5.85), back(5.05), z, z + 1.3))
    for y in (3.0, 6.4, 9.8, 15.0, 18.6, 22.2, 25.8, 29.4, 33.0):
        for z in (2.7, 5.8, 8.9):
            alley.append((north(y), north(y + 1.5), z, z + 1.5))
    bins = (back(10.6), back(7.8), 0.0, 2.2)
    every = holes + alley + [bins]
    wall(BODY, 0, BODY.S(7, 0), 0, M.WING, every)
    wall(BODY, BODY.S(7, 0), BODY.S(8, 0), 0, M.PARAPET, every)
    wall(BODY, BODY.S(8, 0), south(8, M.TOWER_Y), BASE, M.PARAPET, every, paint=grey, foot=False, step=(0.5, 0.7))
    wall(BODY, front(M.TOWER_X), BODY.S(10, 0), BASE, M.PARAPET, every, paint=grey, foot=False, step=(0.5, 0.7))
    wall(BODY, BODY.S(10, 0), north(M.BLOCK), 0, M.PARAPET, every, step=(0.9, 0.9))
    wall(BODY, north(M.BLOCK), BODY.S(11, 0), 0, M.WING, every, step=(0.9, 0.9))
    wall(BODY, BODY.S(11, 0), back(6.4), 0, M.WING, every, step=(0.6, 0.8))
    wall(BODY, back(6.4), back(4.4), 0, 14.3, every, step=(0.6, 0.8))
    wall(BODY, back(4.4), BODY.length, 0, M.WING, every, step=(0.6, 0.8))
    for h, how in make:
        window(BODY, h, steel, depth=0.085, with_sill=False, **{"units": 2, **how})
    for h in alley:
        window(BODY, h, hung, depth=0.09, units=2 if h[1] - h[0] > 1 and h[0] > BODY.S(11, 0) else 1, grid=(2, 2) if h[0] > BODY.S(11, 0) else (1, 2), frame=GREY_FRAME)
    for x in (2.3, 8.75, 12.95):
        for z in (3.75, 6.95, 10.1) if x == 2.3 else (2.2, 5.3, 8.4):
            f = BODY.facet(back(x + 1), back(x - 1))
            ac_unit(f, 1.0, z)
    reveal(BODY, bins, 0.9, (150, 148, 142))
    f = BODY.facet(bins[0], bins[1], -0.9)
    f.quad("Stucco", 0, f.L, 0, 2.2, 0, (70, 70, 70), 0.4)
    # ledges and sill lines
    for z in (M.LEDGE2, M.LEDGE3):
        brow(BODY, front(4.13), front(19.86), z)
        brow(BODY, west(1.63), south(8, 5.28), z)
    for z in (M.SILL2, M.SILL3):
        sill_line(BODY, front(M.TOWER_X), front(19.93), z)
        sill_line(BODY, west(1.30), south(8, M.TOWER_Y), z)
    for z, end in ((4.46, 16.35), (M.LEDGE2 - 0.01, 13.15), (M.LEDGE3 - 0.01, 13.15)):
        brow(BODY, south(0, 37.75), BODY.S(2, 0) - 1e-3, z)
        brow(BODY, south(2, 33.84), south(6, end), z)
    # the attic's vents and the parapet's plaques
    for a, b in ((5.19, 5.96), (8.34, 9.09), (11.62, 12.39), (14.91, 15.69), (18.32, 19.11)):
        f = BODY.facet(front(a), front(b))
        slots(f, f.L / 2, M.VENTS)
    for y in (11.0, 8.2, 6.0):
        slots(BODY.facet(south(8, y + 0.5), south(8, y - 0.5)), 0.5, M.VENTS)
    for y in (26.9, 23.7, 20.5, 17.4, 14.2):
        slots(BODY.facet(south(6, y + 0.5), south(6, y - 0.5)), 0.5, 10.93)
    slots(BODY.facet(south(4, 31.2), south(4, 30.2)), 0.5, 10.93)
    slots(BODY.facet(south(0, 37.2), south(0, 36.2)), 0.5, 10.93)
    for x in (7.17, 10.39, 13.68, 16.94):
        plaque(BODY.facet(front(x - 0.6), front(x + 0.6)), 0.6)
    for y in (10.56, 7.33):
        plaque(BODY.facet(south(8, y + 0.6), south(8, y - 0.6)), 0.6)
    # small things on the wing's wall: a grille, a meter box, pipes
    f = BODY.facet(south(6, 16.4), south(6, 13.4))
    f.box("Enamel", 1.05, 1.45, 4.05, 4.28, 0, 0.03, (196, 196, 190), 0.6)
    for k in range(4):
        f.box("Enamel", 1.08, 1.42, 4.08 + 0.05 * k, 4.095 + 0.05 * k, 0.03, 0.045, (150, 150, 146), 0.6, "olrTB")
    f.box("Enamel", 0.05, 0.42, 3.1, 3.75, 0, 0.14, (120, 120, 116), 0.6)
    f.tube("Enamel", [(0.55, 0.0, 0.03), (0.55, 4.2, 0.03)], 0.03, (232, 232, 226), 0.5, 8)
    # roofs
    main = Path.plan(rect(0, 0, W, M.BLOCK))
    parapet(main, 0, main.length, M.ROOF, M.PARAPET, 0.24, capped=False)
    wall(main, main.S(2, 0), main.S(2, W - XB[3]), M.ROOF - 0.05, M.PARAPET, foot=False, step=(0.9, 0.9))
    deck(main.outline(-0.23), M.ROOF, (206, 205, 200))
    wing = Path.plan([(XB[0], D), (XB[0], YB[0]), (XB[1], YB[0]), (XB[1], YB[1]), (XB[2], YB[1]), (XB[2], YB[2]), (XB[3], YB[2]), (XB[3], M.BLOCK), (W, M.BLOCK), (W, D)])
    parapet(wing, 0, wing.S(7, 0), M.ROOF, M.WING, 0.24, capped=False)
    parapet(wing, wing.S(8, 0), wing.length, M.ROOF, M.WING, 0.24, capped=False)
    deck(wing.outline(-0.23), M.ROOF, (204, 203, 198))
    bulkhead(8.6, 13.4, 11.4, 16.0, M.ROOF, 1.9)
    lift = Path.plan(rect(8.75, 10.4, 12.0, 12.85))                      # the lift's machine room, seen from 7th Street
    wall(lift, 0, lift.length, M.ROOF, 19.25, foot=False, drips=(19.25,), step=(0.8, 0.8))
    deck(lift.outline(0.06), 19.25, (150, 146, 138), "Stucco", 0.3, down=True)
    band(lift, 0, lift.length, [(0.06, 19.25), (0.06, 19.40), (0.0, 19.42)], (232, 231, 226))
    deck(lift.outline(0.0), 19.42, (206, 205, 200))
    x0, x1 = 4.4, 6.4                                       # the alley stair's higher end
    box("Stucco", (x0, D - 3.4, M.ROOF), (x1, D, 14.3), M.WALL, 0.15, "xXyZ")
    for i in range(3):
        for j in range(7):
            x, y = 9.4 + 3.1 * i + RNG.uniform(-0.2, 0.2), 18.4 + 2.5 * j
            cyl("Enamel", x, y, 0.40, M.ROOF + 0.12, M.ROOF + 0.88, (186, 188, 184), 0.55, sides=10)
            cyl("Enamel", x, y, 0.31, M.ROOF + 0.88, M.ROOF + 0.90, (66, 68, 68), 0.7, sides=8)
            box("Stucco", (x - 0.45, y - 0.45, M.ROOF), (x + 0.45, y + 0.45, M.ROOF + 0.12), (150, 148, 142), 0.4, "xXyYZ")
    rooftop(12.5, 5.0, M.ROOF)
    rooftop(15.6, 7.2, M.ROOF)
    for x in (7.05,):                                  # cameras on the parapet
        tube("Enamel", [(x, 0.12, M.PARAPET), (x, 0.12, M.PARAPET + 0.42), (x, -0.18, M.PARAPET + 0.42)], 0.022, (225, 225, 220), 0.4, 8)
        lathe("Enamel", (x, -0.18), [(0.0, M.PARAPET + 0.22), (0.05, M.PARAPET + 0.24), (0.075, M.PARAPET + 0.31), (0.075, M.PARAPET + 0.40), (0.0, M.PARAPET + 0.42)], (232, 232, 230), 0.3, 12)


# --- The corner tower -------------------------------------------------------------------------------------------------
P0 = 0.12


def tower():
    T = Path.plan([(M.TOWER_X, M.TOWER_Y), (-P0, M.TOWER_Y), (-P0, -P0), (M.TOWER_X, -P0)])      # (its seam at the back)
    S = lambda y: T.S(1, M.TOWER_Y - y)  # noqa: E731
    X = lambda x: T.S(2, x + P0)  # noqa: E731
    st = M.STACK
    wins = []
    for z0, z1 in ((5.73, 7.40), (8.84, 10.51)):
        wins += [(S(1.97), S(0.34), z0, z1), (X(0.34), X(2.04), z0, z1)]
    white = (242, 243, 241)
    paint = [(S(st), X(st), M.SILL2, M.LEDGE2, white), (S(st), X(st), M.LEDGE2, M.CROWN[2], white)]
    drips = (M.LEDGE2, 14.8)
    inside = T.S(0, M.TOWER_X - 0.02)
    wall(T, inside, T.S(3, 0), BASE, 14.80, wins, YELLOW, paint, foot=False, drips=drips, step=(0.35, 0.45))
    wall(T, T.S(3, 0), T.S(3, P0 + 0.001), BASE, 14.80, (), YELLOW, foot=False)
    wall(T, T.S(3, P0), T.length, M.PARAPET - 0.02, 14.80, (), YELLOW, foot=False, drips=(14.8,))
    wall(T, 0, inside, M.PARAPET - 0.02, 14.80, (), YELLOW, foot=False, drips=(14.8,))
    # what shows below the parapets from the roof
    box("Stucco", (0.2, 0.2, M.ROOF), (M.TOWER_X, M.TOWER_Y, M.PARAPET), YELLOW, 0.2, "XY")
    for h in wins:
        window(T, h, steel, depth=0.085, with_sill=False, units=2, frame=(226, 228, 226))
    for z in (M.LEDGE2 - 0.01, M.LEDGE3 - 0.01):
        brow(T, S(st - 0.04), X(st), z, 0.47)
    sill_line(T, S(2.27), X(2.29), M.SILL2)
    clapboards(T, S(st), X(st), M.LEDGE2 - 0.005, 8.82, 5)
    clapboards(T, S(st), X(st), M.LEDGE3 - 0.005, 12.52, 8)
    for k, z in enumerate(M.CROWN):
        brow(T, S(st - 0.03), X(st), z, 0.47, 0.14)
    band(T, S(st - 0.03), X(st), [(0, 12.50), (0.46, 12.612), (0, 12.612)], (238, 236, 228), caps=True)
    # the flat cap
    slab_ = [(-0.45, -0.43), (4.46, -0.43), (4.46, 4.50), (-0.45, 4.50)]
    C = Path.plan(slab_)
    deck(C.outline(), 14.80, YELLOW, "Stucco", 0.12, down=True)
    band(C, 0, C.length, [(0, 14.80), (0, 14.845)], YELLOW)
    band(C, 0, C.length, [(0, 14.845), (0.02, 14.848), (0.02, 14.94), (0.0, 14.95), (-0.12, 14.955)], (246, 245, 240))
    deck(C.outline(-0.1), 14.95, (214, 212, 206))
    # the flagpole's bracket: three green plates over a pointed corbel
    x0, x1, y0 = 3.03, 3.64, -0.66
    for k, z in enumerate((13.76, 13.98, 14.20)):
        box("Stucco", (x0, y0, z), (x1, -P0, z + 0.115), GREEN, 0.14, "xXyzZ")
        if k < 2:
            box("Stucco", (x0 + 0.02, y0 + 0.02, z + 0.115), (x1 - 0.02, -P0, z + 0.22), (242, 240, 232), 0.12, "xXy")
    xm = (x0 + x1) / 2
    tip = [(x0 + 0.05, -P0, 13.18), (xm, -0.22, 12.93), (x1 - 0.05, -P0, 13.18)]
    top = [(x0 + 0.02, -P0, 13.76), (x0 + 0.02, y0 + 0.02, 13.76), (x1 - 0.02, y0 + 0.02, 13.76), (x1 - 0.02, -P0, 13.76)]
    mid = [(x0 + 0.13, y0 + 0.24, 13.32), (x1 - 0.13, y0 + 0.24, 13.32)]
    c = (240, 237, 226)
    G.poly("Stucco", [top[1], top[2], mid[1], mid[0]], c, want=(0, -1, -0.4))
    G.poly("Stucco", [mid[0], mid[1], tip[1]], c, want=(0, -1, -0.6))
    G.poly("Stucco", [top[0], top[1], mid[0], tip[0]], c, want=(-1, 0, -0.2))
    G.poly("Stucco", [tip[0], mid[0], tip[1]], c, want=(-1, -0.2, -0.6))
    G.poly("Stucco", [top[3], top[2], mid[1], tip[2]], c, want=(1, 0, -0.2))
    G.poly("Stucco", [tip[2], mid[1], tip[1]], c, want=(1, -0.2, -0.6))
    pole = (3.33, -0.53)
    lathe("Enamel", pole, [(0.05, 14.31), (0.05, 14.40), (0.034, 14.42), (0.022, 18.55), (0.0, 18.55)], (214, 216, 216), 0.3, 12)
    lathe("Enamel", pole, [(0.0, 18.54), (0.05, 18.58), (0.06, 18.62), (0.04, 18.67), (0.0, 18.68)], (222, 196, 110), 0.25, 12)
    flag(pole, 18.35)
    # an uplight on the canopy before each of its faces
    for x, y, ax, ay in ((3.1, -1.05, 0, 1), (-0.62, 3.05, 1, 0)):
        tube("Enamel", [(x, y, M.CANOPY), (x, y, M.CANOPY + 0.12)], 0.02, (40, 40, 40), 0.5, 6)
        tube("Enamel", [(x - ax * 0.09, y - ay * 0.09, M.CANOPY + 0.10), (x + ax * 0.05, y + ay * 0.05, M.CANOPY + 0.30)], 0.075, (38, 38, 40), 0.5, 10)


def flag(pole, z, w=1.55, h=0.95):
    """The Stars and Stripes, half slack."""
    nu, nv = 24, 13
    out = np.array([0.62, 0.78, 0.0])                      # downwind
    side = np.array([-out[1], out[0], 0.0])

    def at(u, v):                                           # u from the pole, v down
        a = u / w
        lag = 0.62 * a ** 1.3
        ripple = 0.09 * math.sin(a * 9.5 + v * 1.4) * a ** 0.6
        return np.array([pole[0], pole[1], z]) + out * (0.03 + u * 0.80) + side * ripple - Z * (v + lag)
    red, white, blue = (178, 34, 52), (240, 238, 232), (42, 46, 96)
    for i in range(nu):
        for j in range(nv):
            u0, u1, v0, v1 = w * i / nu, w * (i + 1) / nu, h * j / nv, h * (j + 1) / nv
            canton = i < nu * 0.4 and j < 7
            c = blue if canton else red if j % 2 == 0 else white
            q = [at(u0, v1), at(u1, v1), at(u1, v0), at(u0, v0)]
            n = np.cross(q[1] - q[0], q[3] - q[0])
            n /= np.linalg.norm(n)
            for s in (1, -1):
                G.poly("Fabric", [p + n * 0.002 * s for p in q], c, 0.5, want=n * s)
                if canton and (i + j) % 2 == 0:
                    m = sum(q) / 4
                    G.poly("Fabric", [m + (p - m) * 0.40 + n * 0.004 * s for p in q], white, 0.5, want=n * s)


# --- The canopy and its sign -----------------------------------------------------------------------------------------------
CAN = Path.plan([(XB[3], 15.2), (3.02, 15.2), (3.02, 13.14), (-M.OVER_S, 13.14, 0.10), (-M.OVER_S, -M.OVER, 1.6), (M.CANOPY_X, -M.OVER), (M.CANOPY_X, 0)], closed=False)


def canopy():
    z, z0 = M.CANOPY, M.SOFFIT
    band(CAN, 0, CAN.length, [(-0.014, z0), (0, z0 + 0.012), (0, z - 0.014), (-0.014, z)], GREEN, caps=False, wear=0.16)
    out = CAN.outline(-0.014)
    flat_poly("Stucco", [(p[0], p[1], z) for p in out] + [(0, 0, z), (0, M.BLOCK, z), (XB[3], M.BLOCK, z)], lambda x, y, zz: dirty((222, 220, 212), 0.15 + 0.2 * vn(x * 1.7 + y * 2.3)), Z, 0.2)

    def inner(p):
        x, y = p
        if y > M.BLOCK:
            return (XB[3], y) if x > 2.9 else (max(x, 0.0), M.BLOCK)
        return (max(x, 0.0), max(y, 0.0))
    dense = []
    for i, a, b in CAN.spans(0, CAN.length, flat=1.2):
        dense.append(tuple(CAN.P(a, 0, -0.014, i)[:2]))
    dense.append(tuple(CAN.P(CAN.length, 0, -0.014)[:2]))
    for p, q in zip(dense[:-1], dense[1:]):
        a, b = inner(p), inner(q)
        if (p[0] > M.CANOPY_X - 0.05 and q[0] > M.CANOPY_X - 0.05) or (p[1] > 15.15 and q[1] > 15.15):
            continue                                        # (the two ends: below)
        G.poly("Stucco", [(*p, z0), (*q, z0), (*b, 3.83), (*a, 3.83)], [dirty((240, 234, 220), 0.05 + 0.1 * vn(v[0] + v[1] * 1.3)) for v in (p, q, b, a)], 0.12, want=-Z)
    e = M.CANOPY_X - 0.014
    G.poly("Stucco", [(e, -M.OVER + 0.01, z0 + 0.002), (e, 0, z0 + 0.002), (e, 0, 3.83)], (236, 230, 216), want=(1, 0, 0))
    e = 15.2 - 0.014
    G.poly("Stucco", [(3.02, e, z0 + 0.002), (XB[3], e, z0 + 0.002), (XB[3], e, 3.83)], (236, 230, 216), want=(0, 1, 0))
    # light strips lying on the canopy and on the ledges
    for a, b in ((4.5, 9.4), (9.6, 14.9)):
        strip_light((a, -1.12), (b, -1.12), z)
    strip_light((-0.85, 12.3), (-0.85, 5.0), z)
    for zz in (M.LEDGE2, M.LEDGE3):
        strip_light((4.5, -0.36), (11.9, -0.36), zz, 0.05)
        strip_light((12.0, -0.36), (19.6, -0.36), zz, 0.05)
    strip_light((-0.36, 12.3), (-0.36, 5.5), M.LEDGE2, 0.05)
    for zz in (M.LEDGE2, M.LEDGE3):
        strip_light((0.05, -0.48), (2.0, -0.48), zz, 0.05, WARM_GLOW)
        strip_light((-0.48, 2.0), (-0.48, 0.05), zz, 0.05, WARM_GLOW)
    # AVALON, on Ocean Drive and on 7th Street
    avalon(lambda u, v, d=0.0: np.array([8.035 + u, -M.OVER + 0.16 - d, z + 0.014 + v]), 0.10)
    avalon(lambda u, v, d=0.0: np.array([-M.OVER_S + 0.16 - d, 7.98 - u, z + 0.014 + v]), 0.12)


WARM_GLOW = (255, 206, 140)


def strip_light(a, b, z, h=0.09, glow=None):
    """A long lamp in a cream case on posts, its strip looking up at the wall."""
    a, b = np.array([*a, 0.0]), np.array([*b, 0.0])
    f = Facet(a, b)
    f.box("Enamel", 0, f.L, z + h * 0.35, z + h, -0.03, 0.03, (232, 226, 210), 0.5, "oilrTB")
    for k in range(int(f.L / 1.2) + 1):
        f.box("Enamel", 0.1 + k * 1.2, 0.14 + k * 1.2, z, z + h * 0.35, -0.02, 0.02, (180, 178, 170), 0.5, "oilr")
    f.box("Neon", 0.02, f.L - 0.02, z + h, z + h + 0.004, -0.022, 0.022, glow or M.GLOW, 0.5, "oilrT")


arch = lambda cx, cy, rx, ry, a0=180, a1=0, n=12: [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]  # noqa: E731
# Drawn from Street View's close pictures (Aug 2026), in letter heights: outline, holes, tubes.
GLYPHS = {
    "A": ([(0, 0), (0.012, 0.255), (-0.072, 0.255), (-0.072, 0.40), (0.016, 0.40)] + arch(0.2245, 0.77, 0.1985, 0.23, n=16) + [(0.449, 0), (0.300, 0), (0.296, 0.255), (0.152, 0.255), (0.150, 0)],
          [[(0.152, 0.40)] + arch(0.2245, 0.76, 0.0665, 0.10, n=10) + [(0.297, 0.40)]],
          [([(0.075, 0.03)] + arch(0.2245, 0.77, 0.1345, 0.165, n=12) + [(0.374, 0.03)], False), ([(-0.055, 0.328), (0.355, 0.328)], False)]),
    "V": ([(0, 1), (0.140, 1), (0.250, 0.55), (0.418, 1), (0.560, 1), (0.278, 0), (0.224, 0)], [], [([(0.076, 0.965), (0.247, 0.12)], False), ([(0.257, 0.12), (0.480, 0.965)], False)]),
    "L": ([(0, 0), (0, 1), (0.150, 1), (0.150, 0.175), (0.420, 0.175), (0.420, 0)], [], [([(0.075, 0.965), (0.075, 0.12), (0.084, 0.097), (0.107, 0.088), (0.390, 0.088)], False)]),
    "O": (arch(0.2295, 0.76, 0.2295, 0.24, n=14) + arch(0.2295, 0.24, 0.2295, 0.24, 0, -180, 14), [arch(0.2295, 0.76, 0.084, 0.095, n=10) + arch(0.2295, 0.24, 0.084, 0.095, 0, -180, 10)],
          [(arch(0.2295, 0.76, 0.156, 0.165, n=10) + arch(0.2295, 0.24, 0.156, 0.165, 0, -180, 10), True)]),
    "N": ([(0, 0), (0, 1), (0.014, 1), (0.310, 0.54), (0.310, 1), (0.449, 1), (0.449, 0), (0.425, 0), (0.141, 0.464), (0.141, 0)], [], [([(0.070, 0.035), (0.070, 0.80)], False), ([(0.078, 0.795), (0.372, 0.215)], False), ([(0.380, 0.21), (0.380, 0.965)], False)]),
}
AT = (0.0, 0.80, 1.70, 2.54, 3.30, 4.157)                    # the letters' left edges, m


def avalon(place, depth, H=0.69):
    """The sign: open channel letters on the canopy, green cans with a white lip, dark inside, one
    tube down the middle of every stroke."""
    face, side, rim = (70, 92, 84), (84, 158, 122), (238, 241, 230)
    back = 0.035
    for x, ch in zip(AT, "AVALON"):
        outer, holes, runs = GLYPHS[ch]
        rs = [[(x + u * H, v * H) for u, v in r] for r in [outer] + holes]
        flat = [p for r in rs for p in r]
        tris = [[flat[i] for i in q] for q in tessellate_polygon([[Vector((*p, 0)) for p in r] for r in rs])]
        front = place(0, 0, 1.0) - place(0, 0, 0.0)
        for q in tris:
            G.poly("Enamel", [place(*p, depth - back) for p in q], [dirty(face, 0.10 + 0.25 * vn(p[0] * 5 + p[1] * 3)) for p in q], 0.42, want=front)
            G.poly("Enamel", [place(*p, 0.0) for p in q], side, 0.5, want=-front)
        for i, r in enumerate(rs):
            r = [p for k, p in enumerate(r) if math.dist(p, r[k - 1]) > 1e-5]
            area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(r, r[1:] + r[:1]))
            turn = (1.0 if area > 0 else -1.0) * (1.0 if i == 0 else -1.0)      # which side of an edge is outside
            ns = [np.array([q[1] - p[1], p[0] - q[0]]) / math.dist(p, q) * turn for p, q in zip(r, r[1:] + r[:1])]
            lip = [np.array(p) - (ns[k - 1] + ns[k]) / (1 + float(ns[k - 1] @ ns[k])) * 0.010 for k, p in enumerate(r)]
            for k in range(len(r)):
                p, q, s, e = r[k], r[(k + 1) % len(r)], lip[k], lip[(k + 1) % len(r)]
                out = place(*ns[k], 0.0) - place(0, 0, 0.0)
                cap = depth - 0.016
                G.poly("Enamel", [place(*p, 0.0), place(*q, 0.0), place(*q, cap), place(*p, cap)], side, 0.45, want=out)
                G.poly("Enamel", [place(*p, cap), place(*q, cap), place(*q, depth), place(*p, depth)], rim, 0.45, want=out)
                G.poly("Enamel", [place(*p, depth), place(*q, depth), place(*e, depth), place(*s, depth)], rim, 0.45, want=front)
                G.poly("Enamel", [place(*s, depth - back), place(*e, depth - back), place(*e, depth), place(*s, depth)], face, 0.45, want=-out)
        for r, closed in runs:
            neon([place(x + u * H, v * H, depth - 0.010) for u, v in (r[:-1] if closed and math.dist(r[0], r[-1]) < 1e-4 else r)], M.SIGN_GLOW, 0.0095, closed, 6)
        for u in (0.10, 0.36):                                # its feet on the canopy, 
            tube("Enamel", [place(x + u * H, 0.004, depth * 0.5), place(x + u * H, -0.014, depth * 0.5)], 0.010, (120, 130, 124), 0.5, 6)


def poem():
    """IN YOUR EYES I COME ALIVE, lying out from the wing's parapet, feet to the street."""
    z = M.WING + 0.05
    H = 0.50
    for text, y, x in (("IN", 37.6, XB[0]), ("YOUR", 34.9, XB[1]), ("EYES", 31.9, XB[2]), ("I", 28.1, XB[3]), ("COME", 26.1, XB[3]), ("ALIVE", 22.9, XB[3])):
        for s in (1, -1):
            sign(text, lambda u, v, d=0.0: np.array([x - 0.56 + v, y - u, z + d * s]), H, None, None, (52, 142, 92), (52, 142, 92), 0.022, sw=0.15, wide=0.66)
        n = len(text)
        for u in np.linspace(0.1, max(0.2, 0.34 * n), max(2, n)):
            tube("Enamel", [(x - 0.45, y - u, z), (x + 0.12, y - u, z - 0.02)], 0.009, (120, 130, 122), 0.5, 5)


# --- The ground floor --------------------------------------------------------------------------------------------------------
GF = Path.plan([(0, M.BLOCK), (0, M.PORCH, 0.10), (14.1, M.PORCH), (14.1, 4.6), (14.95, 4.6), (14.95, 0), (16.1, 0), (16.1, 0.5), (19.23, 0.5), (19.23, 0), (W, 0)], closed=False)


def ground_floor():
    side = lambda y: GF.S(0, M.BLOCK - y)  # noqa: E731
    inn = lambda x: GF.S(1, x)  # noqa: E731
    sides = [(side(12.33), side(10.50), 1.42, 3.69), (side(8.30), side(6.25), 1.42, 3.69), (side(4.27), side(2.38), 1.42, 3.69)]
    fronts = [(inn(1.30), inn(3.05), 1.02, 3.42), (inn(4.55), inn(6.25), 1.02, 3.42), (inn(7.75), inn(9.75), 1.02, 3.42)]
    door = (inn(10.76), inn(12.52), F, 3.02)
    bay = (GF.S(7, 0.50), GF.S(7, 2.95), 1.36, 3.74)
    wall(GF, 0, GF.S(7, 0), 0, BASE, sides + fronts + [door], step=(0.4, 0.6))
    wall(GF, GF.S(7, 0), GF.length, 0, BASE + 0.0, [bay], step=(0.4, 0.6))
    for k, h in enumerate(sides):
        window(GF, h, tall, depth=0.10, with_sill=True, **(dict(drop=0.98, lit=False) if k == 0 else {}))
    for k, h in enumerate(fronts):
        window(GF, h, tall, depth=0.10, with_sill=True, drop=0.36 if k < 2 else 0.0, units=2 if k < 2 else 1, lit=True)
    # the entrance
    reveal(GF, door, 0.12)
    f = GF.facet(door[0], door[1], -0.12)
    f.quad("Enamel", 0, f.L, F, 3.02, -0.004, (24, 24, 24), 0.9)
    glass_doors(f, 0, f.L, F, 3.02, 2, 0.42, (232, 232, 226), (206, 168, 92), kick=0.16)
    f = GF.facet(inn(9.0), inn(12.0))
    sign("700", f.place(0.98, 2.13, 0.0), 0.30, 0.46, font="Futura.ttc", face=(250, 250, 248), side=(170, 170, 166), depth=0.02)
    f = GF.facet(fronts[2][0], fronts[2][1], -0.10)
    sign("AVALON", f.place(0.55, 2.35, 0.02), 0.13, 0.86, font="Futura.ttc", face=(236, 238, 236), depth=0.003)
    for uc in (0.45, 1.55):                                 # what stands in that window: two framed notices
        f.box("Enamel", uc - 0.16, uc + 0.16, 1.55, 1.98, 0.012, 0.022, (30, 30, 32), 0.4, "olrTB")
        f.quad("Enamel", uc - 0.14, uc + 0.14, 1.57, 1.96, 0.024, (232, 230, 220), 0.5)
    # ceilings: porch, side entry, bay
    c = (238, 232, 218)
    for a, b in ((0, 5.0), (5.0, 10.0), (10.0, 14.95)):
        G.poly("Stucco", [(a, 0, 3.83), (b, 0, 3.83), (b, M.PORCH, 3.83), (a, M.PORCH, 3.83)], c, 0.12, want=-Z)
    G.poly("Stucco", [(14.1, M.PORCH, 3.83), (14.95, M.PORCH, 3.83), (14.95, 4.6, 3.83), (14.1, 4.6, 3.83)], c, 0.12, want=-Z)
    G.poly("Stucco", [(16.1, 0, BASE), (19.23, 0, BASE), (19.23, 0.5, BASE), (16.1, 0.5, BASE)], c, 0.12, want=-Z)
    f = Facet((14.1, 4.6), (14.95, 4.6))
    f.quad("Enamel", 0, f.L, F, 2.72, 0.004, (24, 24, 24), 0.9)
    glass_doors(f, 0.02, f.L - 0.02, F, 2.7, 1, 0.0, (150, 148, 140), d=0.02)
    # the right bay's window: three lights, a long transom, the shutter box
    reveal(GF, bay, 0.10)
    f = GF.facet(bay[0], bay[1], -0.10)
    L_ = f.L
    c = (238, 238, 233)
    tall(f, 0, L_, 2.92, 3.74, units=1, drop=0.98, frame=c, lit=False)
    frame_(f, 0, L_, 1.36, 2.92, 0, 0.07, 0.07, c)
    for a, b in ((0.07, 0.60), (0.60, L_ - 0.62), (L_ - 0.62, L_ - 0.07)):
        pane(f, a, b, 1.43, 2.85, 0.008, room(True, "dark"))
    for u in (0.60, L_ - 0.62):
        f.box("Enamel", u - 0.045, u + 0.045, 1.43, 2.85, 0, 0.06, c, 0.42, "olr")
    sill(GF, bay[0], bay[1], 1.36)
    # the piers that carry the front
    for x0, y0, x1, y1 in ((0.08, 0.04, 0.42, 0.60), (6.80, 0.04, 7.14, 0.60)):
        q = Path.plan(rect(x0, y0, x1, y1), arris=0.03)
        wall(q, 0, q.length, F, 3.85, foot=False)
    for x, y in ((2.2, 1.1), (4.9, 1.1), (8.1, 1.1), (10.9, 1.1), (13.2, 0.9)):
        ceiling_fan(x, y, 3.83)
    # small signs
    f = GF.facet(side(9.9), side(9.0))
    f.box("Enamel", 0.05, 0.55, 2.66, 2.94, 0, 0.008, (236, 236, 230), 0.4)
    f.quad("Enamel", 0.05, 0.55, 2.84, 2.94, 0.009, (44, 44, 44), 0.4)
    for k in range(3):
        f.quad("Enamel", 0.09, 0.51 - 0.06 * (k % 2), 2.70 + k * 0.045, 2.715 + k * 0.045, 0.010, (60, 60, 60), 0.5)


def ceiling_fan(x, y, z):
    white, blade = (226, 220, 206), (190, 172, 148)
    lathe("Enamel", (x, y), [(0.0, z - 0.44), (0.05, z - 0.44), (0.085, z - 0.41), (0.10, z - 0.36), (0.085, z - 0.30), (0.02, z - 0.27), (0.016, z - 0.05), (0.06, z - 0.03), (0.065, z)], white, 0.35, 14)
    a0 = RNG.uniform(0, PI)
    for k in range(5):
        a = a0 + 2 * PI * k / 5
        o, s = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
        c = np.array([x, y, z - 0.33])
        q = [c + o * 0.16 - s * 0.045, c + o * 0.70 - s * 0.075 + Z * 0.012, c + o * 0.70 + s * 0.065 - Z * 0.012, c + o * 0.16 + s * 0.045]
        G.poly("Enamel", q, blade, 0.5, want=Z)
        G.poly("Enamel", [p - Z * 0.010 for p in q], blade, 0.5, want=-Z)
        for v, w in zip(q, q[1:] + q[:1]):
            G.poly("Enamel", [v, w, w - Z * 0.010, v - Z * 0.010], blade, 0.5, want=(v + w) / 2 - (q[0] + q[2]) / 2)


# --- Terrace, walls and gardens ------------------------------------------------------------------------------------------------
def pierced(points, gaps, t=0.20, top=M.WALL_TOP, size=0.24, z=(0.75, 0.98)):
    """The white garden wall with its row of square holes: points along its outer face, gaps:
    [(x, y)] the holes' centres."""
    P = Path.plan(points, closed=False)
    holes = [(s_at(P, g) - size / 2, s_at(P, g) + size / 2, *z) for g in gaps]
    wall(P, 0, P.length, 0, top - 0.09, holes, step=(0.3, 0.3))
    for h in holes:
        reveal(P, h, t)
    off = P.outline(-t)
    Q = Path.plan(off[::-1], closed=False, arris=0.0)
    back_ = []
    for h in holes:
        a, b = (P.P(h[k], 0, -t)[:2] for k in (0, 1))
        back_.append((min(s_at(Q, a), s_at(Q, b)), max(s_at(Q, a), s_at(Q, b)), *z))
    wall(Q, 0, Q.length, 0, top - 0.09, back_, step=(0.5, 0.5))
    coping(P, 0, P.length, top, t, h=0.10, over=0.035, colour=(240, 239, 234))
    for s, left in ((0, True), (P.length, False)):
        end_s(P, s, 0, top - 0.09, -t, 0, "Stucco", M.WALL, 0.14, left)


def terrace():
    x0, y0 = M.WALL_X, M.WALL_Y
    n = [(x0, 12.0 - 0.515 * k) for k in range(26)]
    e = [(0.0 + 0.735 * k, y0) for k in range(14) if -1.0 < 0.0 + 0.735 * k < 10.2]
    pierced([(x0, 12.65), (x0, y0), (10.55, y0), (10.55, -0.82)], n + e)
    pierced([(13.27, -0.82), (13.27, y0), (15.20, y0), (15.20, 0.0)], [(13.98, y0), (14.72, y0)])
    wx = -1.40
    pierced([(wx, 29.95), (wx, 13.52)], [(wx, 29.5 - 0.50 * k) for k in range(32)])
    pierced([(XB[0] + 0.33, YB[0]), (wx, 30.85)], [(wx, 34.9 - 0.50 * k) for k in range(8)])
    # floors
    tile = ((158, 112, 86), (150, 104, 80), (166, 120, 92), (146, 104, 84))
    tiles(x0 + 0.2, -0.84, 14.95, M.PORCH, F, 0.33, tile, 0.007)
    tiles(x0 + 0.2, y0 + 0.2, 10.36, -0.84, F, 0.33, tile, 0.007)
    tiles(13.46, y0 + 0.2, 15.0, -0.84, F, 0.33, tile, 0.007)
    tiles(14.1, M.PORCH, 14.95, 4.6, F, 0.33, tile, 0.007)
    tiles(x0 + 0.2, M.PORCH, 0.0, 12.65, F, 0.6, ((196, 190, 180),), 0.006)
    # three red-tiled steps
    red = (170, 84, 66)
    for k in range(3):
        ya, z = -0.84 - 0.32 * k, F - 0.14 * k
        box("Stone", (10.55, ya - 0.001, z - 0.14), (13.27, ya + 0.02, z - 0.02), (150, 74, 58), 0.2, "y")
        rbox("Stone", (10.55, ya - 0.025, z - 0.035), (13.27, ya + 0.34 if k else ya + 0.3, z + 0.002), red, 0.2, 0.01)
        for i in range(1, 9):
            x = 10.55 + 2.72 * i / 9
            G.poly("Stone", [(x - 0.004, ya - 0.022, z + 0.004), (x + 0.004, ya - 0.022, z + 0.004), (x + 0.004, ya + 0.28, z + 0.004), (x - 0.004, ya + 0.28, z + 0.004)], (110, 60, 50), 0.3, want=Z)
    # the gate on 7th Street: two steps up to the side terrace, a rail
    box("Stone", (x0 + 0.1, 12.65, 0), (0.0, 13.0, 0.28), (190, 186, 176), 0.25, "xXYZ")
    box("Stone", (x0 + 0.1, 13.0, 0), (0.0, 13.35, 0.14), (190, 186, 176), 0.25, "xXYZ")
    tube("Enamel", [(-1.2, 13.4, 0), (-1.2, 13.4, 0.85), (-1.2, 12.6, 1.25), (-1.2, 12.6, 0.42)], 0.02, (176, 178, 178), 0.35, 8)
    # patio behind the hedge
    tiles(wx + 0.2, 13.0, XB[3], 29.2, 0.05, 0.8, ((198, 192, 182), (190, 184, 174)), 0.008)
    tiles(wx + 0.2, 29.2, XB[2], 32.2, 0.05, 0.8, ((198, 192, 182),), 0.008)
    tiles(wx + 0.2, 32.2, 0.0, YB[0], 0.05, 0.8, ((198, 192, 182),), 0.008)


# The leaves' own colours, laid with the kit's sprig cards (leaf lengths from the panorama at the corner, fov 25)
CLUSIA = [(146, 176, 70), (164, 192, 84), (182, 206, 104), (124, 154, 60), (196, 214, 124)]      # broad, 8 to 9 cm
FICUS = [(84, 116, 52), (102, 136, 60), (120, 150, 72), (72, 100, 46)]
BOX = [(122, 156, 64), (140, 174, 76), (104, 136, 54), (160, 190, 94)]                            # small, 4 to 5 cm
SILVER = [(168, 170, 138), (146, 148, 114), (188, 190, 164), (124, 126, 90), (138, 120, 92), (110, 112, 80)]
PINK = [(236, 120, 134), (244, 156, 158), (250, 200, 196), (222, 92, 106), (246, 164, 144)]


def clipped(x0, y0, x1, y1, z0, h, z_low, size, greens, kind="small", back=0.14, swap=False, wild=1.0, dome=0.0, cover=2.6):
    """A clipped hedge along y, seen from its x0 side: a dark, lumpy heart under sprigs `size` across;
    the far side sparse, none on the near side below z_low (behind the garden wall). swap: along x;
    dome: how far its ends droop."""
    lump = lambda a, b: wild * (0.055 * math.sin(a * 2.3 + b * 1.1) + 0.045 * math.sin(a * 5.1 + b * 3.7 + 1.0))  # noqa: E731

    def turn(p):
        z = z0 + (p[2] - z0) * (1 - dome * abs(2 * (p[1] - y0) / (y1 - y0) - 1) ** 3 - 0.5 * dome * abs(2 * (p[0] - x0) / (x1 - x0) - 1) ** 3)
        return np.array([p[1], p[0], z] if swap else [p[0], p[1], z], float)
    face = lambda w: np.array([w[1], w[0], w[2]] if swap else w, float)  # noqa: E731
    dark = tuple(v * 0.30 for v in greens[0])
    e = 0.10
    ys = np.linspace(y0 + e, y1 - e, max(2, int(round((y1 - y0) / 0.45))) + 1)
    prof = [(x0 + e, z0), (x0 + e, z0 + h * 0.78), (x0 + e + 0.09, z0 + h - e), (x1 - e - 0.09, z0 + h - e), (x1 - e, z0 + h * 0.78), (x1 - e, z0)]
    g = lambda k, y: np.array([prof[k][0] - (lump(y, prof[k][1]) * 0.8 if k < 2 else 0), y, prof[k][1] + (lump(y, prof[k][0] * 3) if 1 < k < 4 else 0)])  # noqa: E731
    for a, b in zip(ys[:-1], ys[1:]):
        for k, w in enumerate(((-1, 0, 0.2), (-0.7, 0, 1), (0, 0, 1), (0.7, 0, 1), (1, 0, 0.2))):
            G.poly("Leaf", [turn(v) for v in (g(k, a), g(k, b), g(k + 1, b), g(k + 1, a))], dark, 0.1, want=face(w))
    for y, s in ((ys[0], -1), (ys[-1], 1)):
        G.poly("Leaf", [turn(g(k, y)) for k in range(len(prof))], dark, 0.1, want=face((0, s, 0)))
    a, b = x1 - x0, y1 - y0
    zl = max(z_low, z0)
    area = [a * b, b * (z0 + h - zl), b * h * back, a * h * 0.6, a * h * 0.6]

    def one():
        k = RNG.choices(range(5), area)[0]
        u, v, deep = RNG.random(), RNG.random(), RNG.random() ** 2 * 0.10
        if k == 0:
            p, o = (x0 + a * u, y0 + b * v, z0 + h + lump(y0 + b * v, (x0 + a * u) * 3) - deep + RNG.uniform(0, 0.03)), (0, 0, 1)
        elif k == 1:
            y, z = y0 + b * u, zl + (z0 + h - zl) * v
            p, o = (x0 - lump(y, z) * 0.8 + deep - 0.05 * (1 - v), y, z), (-1, 0, 0.45)
        elif k == 2:
            p, o = (x1 - deep, y0 + b * u, z0 + h * (1 - v * v)), (1, 0, 0.45)
        else:
            p, o = (x0 + a * u, y0 + deep if k == 3 else y1 - deep, z0 + h * v), (0, -1 if k == 3 else 1, 0.35)
        return turn(p), face(o), (1 - 5 * deep) * (1 if k == 0 else 0.66 + 0.34 * v)
    sprigs(one, size, sum(area) * cover / (size * size * 0.44), greens, kind, 0.38)


def gardens():
    # the clipped hedges behind the 7th Street wall
    clipped(-1.20, 13.35, -0.25, 29.9, 0.05, 2.58, 1.08, 0.40, CLUSIA, "broad", wild=1.5)
    clipped(-1.20, 30.90, -0.25, 35.3, 0.05, 2.52, 1.08, 0.40, CLUSIA, "broad", wild=1.5)
    clipped(-1.20, 1.9, -0.50, 12.3, F, 1.76, 1.08, 0.38, CLUSIA, "broad", wild=1.4)
    for y in (14.9, 18.1, 21.3, 24.5, 27.7):                # the patio's square umbrellas, seen from above
        umbrella(1.55, y, 0.05, 1.42, 2.62, CANVAS, 0.12, square=True)
        for dy in (-0.55, 0.55):
            box("Enamel", (2.35, y + dy - 0.42, 0.05), (3.15, y + dy + 0.42, 0.42), (150, 140, 126), 0.8, "xXyYZ")
            rbox("Fabric", (2.38, y + dy - 0.39, 0.42), (3.12, y + dy + 0.39, 0.54), (238, 236, 228), 0.5, 0.03)
        box("Enamel", (0.75, y - 0.35, 0.05), (1.25, y + 0.35, 0.40), (120, 108, 94), 0.8, "xXyYZ")
    # flower boxes on the wall
    for x, y, along in ((1.55, 0, 1), (2.75, 0, 1), (4.55, 0, 1), (6.30, 0, 1), (8.25, 0, 1), (9.7, 0, 1), (-0.75, 0, 1), (M.WALL_X + 0.1, 0.0, 0), (14.4, 0, 1)):
        y = M.WALL_Y + 0.10 if along else y
        a, b = (0.34, 0.12) if along else (0.12, 0.42)
        for q in (-0.75, 0.75):
            px, py = x + (a * q if along else 0), y + (0 if along else b * q)
            box("Enamel", (px - 0.03, py - 0.03, M.WALL_TOP), (px + 0.03, py + 0.03, M.WALL_TOP + 0.06), (232, 231, 226), 0.5, "xXyY")
        rbox("Enamel", (x - a, y - b, M.WALL_TOP + 0.05), (x + a, y + b, M.WALL_TOP + 0.24), (240, 240, 235), 0.5, 0.012, True)
        c, r = (x, y, M.WALL_TOP + 0.36), (a * 1.05, b * 1.25, 0.19)
        bush(c, r, [(82, 112, 44), (100, 130, 54), (70, 96, 38)], 0.17, cover=2.2, low=-0.3)
        sprigs(lambda: (lambda v: (np.array(c) + np.array([v[0], v[1], abs(v[2])]) * np.array(r) * 1.08, (v[0], v[1], abs(v[2]) + 0.3)))(kit._dir()), 0.13, 46, PINK, "bloom", 0.3)  # noqa: B023
    # before the right bay
    hedge(15.65, -0.95, 20.2, -0.18, 0.03, 1.02, 120, 0.115, [(62, 78, 42), (76, 86, 46), (52, 66, 34), (88, 98, 52)])
    # the concrete trough at the corner and its tall shrub
    for lo, hi in (((-1.62, -3.02, 0.03), (-1.02, -1.70, 0.44)),):
        rbox("Stone", lo, hi, (186, 172, 152), 0.35, 0.02)
        box("Ground", (lo[0] + 0.06, lo[1] + 0.06, hi[2] + 0.002), (hi[0] - 0.06, hi[1] - 0.06, hi[2] + 0.004), (92, 74, 56), 0.95, "Z")
    for k in range(9):
        a = np.array([-1.32 + RNG.uniform(-0.15, 0.15), -2.36 + RNG.uniform(-0.45, 0.45), 0.42])
        tube("Enamel", [a, a + np.array([RNG.uniform(-0.12, 0.12), RNG.uniform(-0.2, 0.2), 0.55]), a + np.array([RNG.uniform(-0.2, 0.2), RNG.uniform(-0.35, 0.35), 1.1])], [0.016, 0.012, 0.007], (96, 78, 58), 0.85, 5)
    for dx, dy, z, q in ((0.0, 0.35, 1.52, 0.42), (-0.05, -0.38, 1.38, 0.40), (0.05, 0.0, 1.76, 0.34), (0.0, 0.1, 1.05, 0.36)):
        bush((-1.32 + dx, -2.36 + dy, z), (q, q, q * 0.86), CLUSIA, 0.37, "broad", 1.9 if z > 1.2 else 1.1, -1.0, 0.5 if z > 1.2 else 0)
    # the shrub in its pale green dish by the steps
    lathe("Enamel", (11.45, -2.60), [(0.16, 0.03), (0.20, 0.05), (0.46, 0.30), (0.50, 0.33), (0.46, 0.35), (0.40, 0.32), (0.0, 0.31)], (190, 208, 186), 0.45, 24)
    for dx, dy, z, q in ((0.0, 0.0, 0.84, 0.50), (0.16, -0.1, 1.18, 0.38), (-0.2, 0.1, 1.12, 0.36), (0.02, 0.0, 1.42, 0.26)):
        bush((11.45 + dx, -2.60 + dy, z), (q, q, q * 0.86), CLUSIA, 0.36, "broad", 2.2, -0.9, 0.6)
    grass(11.2, -2.85, 11.7, -2.35, 0.32, 26, 0.18, ((120, 160, 60), (140, 176, 72)))
    # white boxes on wheels along the edge of the cafe
    for x0, y0, x1, y1, h, up in ((-1.58, -4.05, -1.12, -3.10, 0.42, 0.40), (-0.92, -4.42, -0.44, -3.94, 0.62, 0.42), (-0.20, -4.46, 1.05, -4.00, 0.42, 0.42), (1.30, -4.46, 2.55, -4.00, 0.42, 0.44),
                                  (2.80, -4.42, 3.28, -3.94, 0.62, 0.44), (3.55, -4.46, 4.80, -4.00, 0.42, 0.42), (5.05, -4.46, 6.30, -4.00, 0.42, 0.44), (6.58, -4.42, 7.06, -3.94, 0.62, 0.46),
                                  (7.35, -4.46, 8.60, -4.00, 0.42, 0.42), (13.20, -4.44, 13.68, -3.96, 0.62, 0.50), (14.10, -4.46, 15.35, -4.00, 0.42, 0.44), (16.10, -4.46, 17.35, -4.00, 0.42, 0.44),
                                  (17.56, -4.46, 18.78, -4.00, 0.42, 0.46), (19.20, -4.44, 19.68, -3.96, 0.80, 0.46)):
        box_on_wheels(x0, y0, x1, y1, h, up)
    # the corner's planting beds, the palm's and the silver buttonwood's
    for x0, y0, x1, y1 in ((-5.85, -1.05, -4.40, 2.8), (-0.15, -8.15, 5.6, -6.05)):
        box("Ground", (x0 - 0.14, y0 - 0.14, 0.0), (x1 + 0.14, y1 + 0.14, 0.03), (116, 92, 70), 0.95, "xXyYZ")       # mulch, no kerb of its own
        if x1 - x0 > y1 - y0:
            clipped(y0 + 0.06, x0 + 0.06, y1 - 0.06, x1 - 0.06, 0.02, 0.66, 0.02, 0.22, FICUS, "small", 1.0, True, 1.6, 0.5)
        else:
            clipped(x0 + 0.06, y0 + 0.06, x1 - 0.06, y1 - 0.06, 0.02, 0.60, 0.02, 0.22, FICUS, "small", 1.0, False, 1.6, 0.5)
    buttonwood(1.25, -7.30)
    # the palms, one trunk each: foot, height of the crown and lean from the panoramas at the corner and in the road
    palm(-4.60, 1.50, 7.8, (0.10, 0.20), 3.9)
    palm(4.40, -6.53, 9.0, (0.12, 0.56), 3.0)
    palm(21.05, -6.40, 7.2, (0.12, 0.0), 2.8)
    christmas_palm(-4.90, 37.10)


def palm(x, y, h, lean, fr):
    """A coconut palm, its trunk wound with a string of small white lights."""
    coconut(x, y, h, lean, fr)
    b, top = np.array([x, y, -0.05]), np.array([x + lean[0], y + lean[1], h])
    ts = [(1.0 + (h - 1.7) * k / 9) / h for k in range(10)]
    wound([b + (top - b) * t + np.array([lean[0], lean[1], 0]) * (-0.55 * t * (1 - t)) for t in ts],
          [(0.17 * math.exp(-t * h / 0.45) + 0.125 - 0.035 * t) * (0.9 + 0.025 * h) * 1.02 for t in ts], 0.19, (255, 226, 178))


def christmas_palm(x, y):
    """The short, thick palm at the back corner: pale ringed trunk, green shaft, few arching fronds."""
    lathe("Enamel", (x, y), [(0.20 - 0.018 * k / 4 + (0.006 if k % 2 else 0), 2.50 * k / 20) for k in range(21)] + [(0.10, 2.56)], (168, 162, 148), 0.9, 12)
    lathe("Enamel", (x, y), [(0.13, 2.50), (0.145, 2.62), (0.11, 2.90), (0.05, 3.12)], (142, 150, 78), 0.5, 10)
    coconut(x, y, 2.95, (0.02, 0.0), 1.7, 12)
    for a, c in ((0.4, [(206, 188, 124), (188, 172, 112)]), (2.6, [(206, 188, 124), (176, 158, 100)]), (4.4, [(146, 70, 38), (120, 56, 32)])):
        p = np.array([x + 0.36 * math.cos(a), y + 0.36 * math.sin(a), 2.40])
        tube("Enamel", [(x, y, 2.55), p + (0, 0, 0.16), p], [0.02, 0.014, 0.008], (170, 160, 96), 0.7, 4)
        sprigs(lambda: (lambda v: (p + v * np.array([0.13, 0.13, 0.17]), v))(kit._dir()), 0.20, 16, c, "frond", 0.4)  # noqa: B023


def box_on_wheels(x0, y0, x1, y1, h, up):
    white = (243, 243, 239)
    z = 0.13
    rbox("Enamel", (x0, y0, z), (x1, y1, z + h), white, 0.5, 0.012, True)
    for f, ln in ((Facet((x0, y0), (x1, y0)), x1 - x0), (Facet((x0, y1), (x0, y0)), y1 - y0), (Facet((x1, y0), (x1, y1)), y1 - y0)):
        f.box("Enamel", 0.0, ln, z + h * 0.52, z + h * 0.52 + 0.008, 0, 0.0015, (170, 170, 166), 0.7, "o")
        f.box("Enamel", 0.0, ln, z, z + 0.05, 0, 0.012, white, 0.5, "olrTB")
    box("Ground", (x0 + 0.03, y0 + 0.03, z + h + 0.001), (x1 - 0.03, y1 - 0.03, z + h + 0.004), (92, 74, 56), 0.95, "Z")
    for x in (x0 + 0.09, x1 - 0.09):
        for y in (y0 + 0.09, y1 - 0.09):
            tube("Enamel", [(x - 0.016, y, 0.08), (x + 0.016, y, 0.08)], 0.05, (40, 40, 42), 0.6, 10)
            box("Enamel", (x - 0.03, y - 0.03, 0.115), (x + 0.03, y + 0.03, 0.131), (90, 90, 92), 0.4, "xXyY")
    n = max(1, round((x1 - x0) / 0.62)), max(1, round((y1 - y0) / 0.62))
    for i in range(n[0]):
        for j in range(n[1]):
            c = (x0 + (x1 - x0) * (i + 0.5) / n[0], y0 + (y1 - y0) * (j + 0.5) / n[1], z + h + up * 0.42)
            bush(c, ((x1 - x0) / n[0] * 0.64, (y1 - y0) / n[1] * 0.74, up * RNG.uniform(0.74, 0.98)), BOX, 0.25, cover=2.9, low=-0.35, heart=0.78)


def wound(path, radii, pitch, colour=(70, 255, 140)):
    """A string of small lights wound up a trunk: the dark wire and its lamps."""
    path = [np.array(p, float) for p in path]
    ln = [0.0]
    for p, q in zip(path, path[1:]):
        ln.append(ln[-1] + float(np.linalg.norm(q - p)))
    n = max(6, int(ln[-1] / pitch * 8))
    wire, gone = [], 0.0
    for k in range(n + 1):
        s = ln[-1] * k / n
        i = min(len(path) - 2, max(0, next((j for j, v in enumerate(ln) if v > s), len(ln) - 1) - 1))
        u = (s - ln[i]) / max(1e-6, ln[i + 1] - ln[i])
        d = (path[i + 1] - path[i]) / max(1e-6, ln[i + 1] - ln[i])
        e = np.cross(d, (0.31, 0.95, 0.05))
        e /= np.linalg.norm(e)
        a = 2 * PI * s / pitch
        o = e * math.cos(a) + np.cross(d, e) * math.sin(a)
        wire.append(path[i] + (path[i + 1] - path[i]) * u + o * ((radii[i] + (radii[i + 1] - radii[i]) * u) + 0.006))
        if k:
            gone += float(np.linalg.norm(wire[-1] - wire[-2]))
            if gone > 0.10:
                gone = 0.0
                c, h = wire[-1] + o * 0.010, 0.0085
                P6 = [c + v for v in (np.array([h, 0, 0]), np.array([0, h, 0]), np.array([-h, 0, 0]), np.array([0, -h, 0]))]
                for j in range(4):
                    for tip in (h * 1.4, -h * 1.4):
                        q = [P6[j], P6[(j + 1) % 4], c + (0, 0, tip)]
                        G.poly("Neon", q, colour, 1.0, want=sum(q) / 3 - c)
    tube("Enamel", wire, 0.004, (28, 34, 28), 0.6, 3, caps=False)


def buttonwood(x, y):
    """The old silver buttonwood at the corner: a stout, gnarled trunk that leans to the pavement under a
    wide, uneven, grey-olive head 6.5 m across (its outline seen from two panoramas), 2.2 to 5.5 m up."""
    bark = (74, 62, 52)
    parts, plain = [], kit.tube

    def gnarled(kind, path, r, *a, **k):
        if max(r) > 0.07:                                   # knots and bends in the trunk and the limbs
            p, q = [np.array(v, float) for v in path], list(r)
            path, r = [p[0]], [q[0]]
            for v0, v1, r0, r1 in zip(p, p[1:], q, q[1:]):
                n = max(1, int(np.linalg.norm(v1 - v0) / 0.22))
                for i in range(1, n + 1):
                    w = 0.30 * r1 * (i < n)
                    path.append(v0 + (v1 - v0) * i / n + np.array([RNG.uniform(-w, w) for _ in range(3)]))
                    r.append((r0 + (r1 - r0) * i / n) * (RNG.uniform(0.90, 1.20) if i < n else 1.0))
            parts.append((path, r))
        plain(kind, path, r, *a, **{**k, "caps": True})     # (no looking into a limb's open end)
    kit.tube, state = gnarled, RNG.getstate()
    try:
        RNG.seed(378)                                       # of 700 crowns the one whose outline lies nearest the real one's in panoramas B and C
        tree(x, y, 5.02, 3.52, 0.08, 1, 0.215, 0.42, SILVER, "lance", 0.20, bark, 0.50, cover=2.0, lean=(-0.28, 1.11), rough=0.36,
             clear=lambda px, py, pz: py > -4.4 and pz < 2.95)      # (over the cafe's umbrellas)
        p, r = parts[0]                                     # the low limb over the pavement, out of the trunk's own middle
        i = min(range(len(p)), key=lambda k: abs(p[k][2] - 1.60))
        gnarled("Enamel", [p[i], p[i] + (-0.06, 0.45, 0.42), (x - 0.12, y + 1.35, 2.16), (x - 0.20, y + 1.85, 2.62), (x - 0.25, y + 2.05, 3.4)],
                [r[i] * 0.70, 0.13, 0.115, 0.10, 0.06], bark, 0.95, 9)
    finally:
        kit.tube = plain
        RNG.setstate(state)
    wound(*[v[2:] for v in parts[0]], 0.115)
    wound(*parts[-1], 0.20)
    for q, r in sorted((v for v in parts[1:-1] if len(v[0]) > 6), key=lambda v: v[0][-1][2])[:5]:
        wound(q[3:12], r[3:12], 0.20)


# --- Awnings ------------------------------------------------------------------------------------------------------------------------
def roller(f, u0, u1, z, drop, out, valance):
    """A retractable awning: its case and roller, the cloth, two folding arms, a front bar with a
    loose valance."""
    case = (226, 220, 204)
    f.tube("Enamel", [(u0, z + 0.01, 0.08), (u1, z + 0.01, 0.08)], 0.055, case, 0.5, 10)
    f.box("Enamel", u0 - 0.03, u1 + 0.03, z + 0.05, z + 0.075, 0, 0.17, case, 0.5, "oilrTB")
    for u in (u0 - 0.03, u1):
        f.box("Enamel", u, u + 0.03, z - 0.09, z + 0.05, 0, 0.16, case, 0.5, "oilrTB")
    n = max(1, round((u1 - u0) / 0.55))
    m = 6
    q = lambda t: (z - drop * t - 0.05 * math.sin(PI * t), 0.10 + (out - 0.10) * t)  # noqa: E731
    want = np.array([0, out, drop])
    for k in range(n):
        a, b = u0 + 0.03 + (u1 - u0 - 0.06) * k / n, u0 + 0.03 + (u1 - u0 - 0.06) * (k + 1) / n
        for j in range(m):
            (za, da), (zb, db) = q(j / m), q((j + 1) / m)
            c = [dirty(CANVAS, 0.03 + 0.09 * vn(u * 2.2 + t * 3 + u0 * 7)) for u, t in ((a, j + 1), (b, j + 1), (b, j), (a, j))]
            pts = [(a, zb, db), (b, zb, db), (b, za, da), (a, za, da)]
            f.poly("Fabric", pts, c, 0.5, want=want)
            f.poly("Fabric", [(p[0], p[1] - 0.004, p[2]) for p in pts], c, 0.5, want=-want)
    zf = z - drop
    f.box("Enamel", u0, u1, zf - 0.045, zf + 0.035, out - 0.03, out + 0.03, case, 0.5, "oilrTB")
    nv = max(2, round((u1 - u0) / 0.16))
    w = lambda u, v: out + 0.012 + 0.030 * v * math.sin(u * 7.3 + 1.7 * math.sin(u * 2.1 + u0))  # noqa: E731
    for k in range(nv):
        a, b = u0 + 0.02 + (u1 - u0 - 0.04) * k / nv, u0 + 0.02 + (u1 - u0 - 0.04) * (k + 1) / nv
        for v0, v1 in ((0.0, 0.5), (0.5, 1.0)):
            for s in (1, -1):
                pts = [(a, zf - 0.04 - valance * v1, w(a, v1)), (b, zf - 0.04 - valance * v1, w(b, v1)), (b, zf - 0.04 - valance * v0, w(b, v0)), (a, zf - 0.04 - valance * v0, w(a, v0))]
                f.poly("Fabric", [(p[0], p[1], p[2] + 0.002 * s) for p in pts], dirty(CANVAS, 0.05 + 0.10 * v1), 0.5, want=(0, 0, s))
    for ua, dirn in ((u0 + 0.5, 1), (u1 - 0.5, -1)):
        mid = (ua + dirn * min(1.3, out * 0.6), z - drop * 0.52 - 0.10, out * 0.50)
        f.tube("Enamel", [(ua, z - 0.09, 0.08), mid, (ua, zf - 0.03, out - 0.03)], 0.021, (206, 204, 196), 0.4, 6)


def awnings():
    f = Facet((0.0, -1.02), (15.0, -1.02))
    roller(f, 0.45, 6.92, 3.66, 0.66, 1.68, 0.34)
    roller(f, 7.10, 13.66, 3.66, 0.66, 1.68, 0.34)
    for u in (0.6, 3.7, 6.7, 7.4, 10.4, 13.4):                   # brackets up to the canopy
        f.box("Enamel", u - 0.03, u + 0.03, 3.72, 3.90, 0.05, 0.11, (200, 196, 184), 0.5, "oilr")
    roller(BODY.facet(front(0), front(W)), 16.02, 19.62, 4.16, 1.02, 2.62, 0.36)


# --- Cafe life -----------------------------------------------------------------------------------------------------------------------------
TAUPE, DARK = (132, 116, 100), (58, 50, 44)


def parasol(x, y, r=1.95, tilt=0.0):
    umbrella(x, y, 0.03, r, 2.30, (243, 240, 230), 0.045, (44, 42, 42), 8)
    rbox("Enamel", (x - 0.36, y - 0.36, 0.03), (x + 0.36, y + 0.36, 0.07), (40, 40, 42), 0.5, 0.01)
    for k in range(8):                                      # the little vent on top
        a, b = 2 * PI * k / 8, 2 * PI * (k + 1) / 8
        for s in (1, -1):
            G.poly("Fabric", [(x + 0.26 * math.cos(a), y + 0.26 * math.sin(a), 2.43 + 0.002 * s), (x + 0.26 * math.cos(b), y + 0.26 * math.sin(b), 2.43 + 0.002 * s), (x, y, 2.56 + 0.002 * s)], (240, 237, 228), 0.5, want=Z * s)


def cloth(x, y, z, r=0.42):
    """A square table under a white cloth, laid."""
    white = (242, 241, 236)
    top = z + 0.76
    rbox("Fabric", (x - r, y - r, top - 0.012), (x + r, y + r, top), white, 0.5, 0.01)
    cs = [(-r, -r), (r, -r), (r, r), (-r, r)]
    for k in range(4):
        (ax, ay), (bx, by) = cs[k], cs[(k + 1) % 4]
        o = np.array([(ax + bx) / 2, (ay + by) / 2, 0]) / r
        for i in range(4):
            p = [np.array([x + ax + (bx - ax) * t, y + ay + (by - ay) * t, top]) for t in (i / 4, (i + 1) / 4)]
            d = [0.03 + 0.03 * math.sin(3.0 * t * 4 + k) for t in (i, i + 1)]
            low = [q + o * e - Z * (0.30 + 0.04 * math.sin(k + 2.0 * t)) for q, e, t in zip(p, d, (i, i + 1))]
            for s in (1, -1):
                G.poly("Fabric", [low[0] + o * 0.002 * s, low[1] + o * 0.002 * s, p[1] + o * 0.002 * s, p[0] + o * 0.002 * s], white, 0.5, want=o * s)
    lathe("Enamel", (x, y), [(0.24, z), (0.24, z + 0.02), (0.035, z + 0.05), (0.035, z + 0.7)], DARK, 0.5, 10)
    for k in range(4):
        a = PI / 2 * k
        px, py = x + 0.26 * math.cos(a), y + 0.26 * math.sin(a)
        lathe("Enamel", (px, py), [(0.08, top + 0.001), (0.125, top + 0.014), (0.123, top + 0.018), (0.09, top + 0.007), (0.0, top + 0.006)], (236, 236, 232), 0.2, 9)
        gx, gy = x + 0.20 * math.cos(a + 0.7), y + 0.20 * math.sin(a + 0.7)
        lathe("Enamel", (gx, gy), [(0.03, top + 0.002), (0.004, top + 0.008), (0.004, top + 0.08), (0.036, top + 0.13), (0.030, top + 0.20), (0.027, top + 0.20), (0.0, top + 0.12)], (208, 218, 220), 0.06, 7)
    lathe("Enamel", (x + 0.09, y - 0.05), [(0.026, top + 0.002), (0.032, top + 0.03), (0.032, top + 0.06), (0.028, top + 0.06), (0.0, top + 0.044)], (222, 214, 196), 0.12, 8)
    lathe("Neon", (x + 0.09, y - 0.05), [(0.012, top + 0.045), (0.010, top + 0.062), (0.0, top + 0.075)], (255, 176, 92), 0.5, 6)
    lathe("Enamel", (x, y), [(0.03, top), (0.034, top + 0.05), (0.014, top + 0.11), (0.014, top + 0.15), (0.0, top + 0.15)], (120, 86, 60), 0.3, 9)


def lounge(x, y, yaw, z):
    """The dining chairs: a taupe shell of woven resin on four legs."""
    c, s = math.cos(yaw), math.sin(yaw)
    p = lambda a, b, h: np.array([x + c * a - s * b, y + s * a + c * b, z + h])  # noqa: E731  (a forward, b left)
    col = tone(TAUPE, 0.06)
    for a, b in ((0.20, 0.21), (0.20, -0.21), (-0.21, 0.20), (-0.21, -0.20)):
        tube("Enamel", [p(a, b, 0), p(a, b, 0.44)], 0.014, DARK, 0.5, 5, caps=False)
    seat = [p(0.24, -0.25, 0.44), p(0.24, 0.25, 0.44), p(-0.22, 0.24, 0.43), p(-0.22, -0.24, 0.43)]
    G.poly("Enamel", [q + Z * 0.035 for q in seat], col, 0.8, want=Z)
    G.poly("Enamel", seat, col, 0.8, want=-Z)
    for a, b in zip(seat, seat[1:] + seat[:1]):
        G.poly("Enamel", [a, b, b + Z * 0.035, a + Z * 0.035], col, 0.8, want=(a + b) / 2 - (seat[0] + seat[2]) / 2)
    n = 6
    arc = [(-0.02 - 0.24 * math.cos(t), 0.27 * math.sin(t), 0.66 + 0.22 * max(0.0, math.cos(t)) ** 0.7) for t in np.linspace(-1.75, 1.75, n + 1)]
    lo = [p(a, b, 0.45) for a, b, h in arc]
    hi = [p(a * 1.10, b * 1.05, h) for a, b, h in arc]
    e = [np.array([v[0] - x, v[1] - y, 0.0]) for v in hi]
    e = [v / np.linalg.norm(v) * 0.012 for v in e]
    for k in range(n):
        m = e[k] + e[k + 1]
        G.poly("Enamel", [lo[k] + e[k], lo[k + 1] + e[k + 1], hi[k + 1] + e[k + 1], hi[k] + e[k]], col, 0.8, want=m)
        G.poly("Enamel", [lo[k] - e[k], lo[k + 1] - e[k + 1], hi[k + 1] - e[k + 1], hi[k] - e[k]], col * 0.92, 0.8, want=-m)
        G.poly("Enamel", [hi[k] + e[k], hi[k + 1] + e[k + 1], hi[k + 1] - e[k + 1], hi[k] - e[k]], col, 0.8, want=Z)
        G.poly("Enamel", [lo[k] + e[k], lo[k + 1] + e[k + 1], lo[k + 1] - e[k + 1], lo[k] - e[k]], col, 0.8, want=-Z)
    for k, o in ((0, lo[0] - lo[1]), (n, lo[n] - lo[n - 1])):
        G.poly("Enamel", [lo[k] + e[k], hi[k] + e[k], hi[k] - e[k], lo[k] - e[k]], col, 0.8, want=o)


def party(x, y, z, seats=(0, 1, 2, 3), turn=0.0):
    cloth(x, y, z)
    for k in seats:
        a = turn + PI / 2 * k + RNG.uniform(-0.10, 0.10)
        q = 0.70 + RNG.uniform(-0.04, 0.10)
        lounge(x + q * math.cos(a), y + q * math.sin(a), a + PI + RNG.uniform(-0.15, 0.15), z)


def white_chair(x, y, yaw):
    """The white moulded armchairs at the right end, their backs three crossing bands."""
    c, s = math.cos(yaw), math.sin(yaw)
    p = lambda a, b, h: np.array([x + c * a - s * b, y + s * a + c * b, 0.03 + h])  # noqa: E731
    w = (240, 240, 238)
    for b in (0.22, -0.22):
        tube("Enamel", [p(0.22, b, 0), p(0.20, b, 0.45), p(0.18, b * 1.2, 0.66)], 0.016, w, 0.35, 6)
        tube("Enamel", [p(-0.24, b, 0), p(-0.20, b, 0.45)], 0.016, w, 0.35, 6)
    lathe("Enamel", tuple(p(0, 0, 0)[:2]), [(0.0, 0.46), (0.20, 0.46), (0.25, 0.475), (0.24, 0.495), (0.0, 0.485)], w, 0.35, 16)
    for e0, e1, lift in ((0.27, 0.27, 0.0), (0.20, 0.30, 0.06), (0.30, 0.20, 0.06)):
        pts = []
        for t in np.linspace(-1.55, 1.55, 11):
            r = e0 + (e1 - e0) * (t + 1.55) / 3.1
            pts.append(p(0.06 - (r + 0.02) * math.cos(t), 0.27 * math.sin(t), 0.66 + (0.17 + lift) * max(0, math.cos(t + (e1 - e0) * 3)) ** 0.8))
        tube("Enamel", pts, 0.014, w, 0.35, 6)


def pedestal_fan(x, y, z, yaw, h=1.45, r=0.42, blade=(236, 188, 62), metal=(30, 30, 32)):
    """A big caged floor fan looking along yaw."""
    o, s = np.array([math.cos(yaw), math.sin(yaw), 0]), np.array([-math.sin(yaw), math.cos(yaw), 0])
    c = np.array([x, y, z + h])
    lathe("Enamel", (x, y), [(0.27, z), (0.27, z + 0.03), (0.05, z + 0.06), (0.028, z + 0.10), (0.022, z + h - 0.1), (0.0, z + h - 0.1)], metal, 0.45, 14)
    q = lambda rr, t, d: c + o * d + s * rr * math.cos(t) + Z * rr * math.sin(t)  # noqa: E731
    for rr, d in ((r, 0.0), (r * 0.96, 0.08), (r * 0.96, -0.08), (r * 0.62, 0.115), (r * 0.30, 0.13)):
        tube("Enamel", [q(rr, t, d) for t in np.linspace(0, 2 * PI, 25)[:-1]], 0.006 if rr < r else 0.010, metal, 0.4, 5, True)
    for k in range(16):
        t = 2 * PI * k / 16
        tube("Enamel", [q(0.05, t, 0.135), q(r * 0.62, t, 0.115), q(r * 0.96, t, 0.08), q(r, t, 0.0), q(r * 0.96, t, -0.08), q(0.10, t, -0.13)], 0.0028, metal, 0.4, 3)
    tube("Enamel", [c - o * 0.24, c + o * 0.02], 0.075, metal, 0.45, 10)
    tube("Enamel", [c + o * 0.128, c + o * 0.142], 0.056, metal, 0.4, 12)              # the badge the wires meet in
    for k in range(3):
        t = 2 * PI * k / 3 + 0.5
        pts = [q(rr, t + dt, dd) for rr, dt, dd in ((0.05, -0.5, 0.0), (r * 0.55, -0.42, -0.02), (r * 0.86, -0.20, -0.02), (r * 0.90, 0.12, 0.02), (r * 0.62, 0.36, 0.05), (0.05, 0.5, 0.05))]
        for e in (1, -1):
            G.poly("Enamel", [v + o * 0.003 * e for v in pts], blade, 0.4, want=o * e)
        mid = sum(pts) / len(pts)
        for v, w in zip(pts, pts[1:] + pts[:1]):
            G.poly("Enamel", [v - o * 0.003, w - o * 0.003, w + o * 0.003, v + o * 0.003], blade, 0.4, want=(v + w) / 2 - mid)
    tube("Enamel", [c + o * 0.03, c + o * 0.07], 0.045, metal, 0.4, 10)


def aeroplane_fan(x, y, yaw=-1.2):
    """The old cream-painted fan on its cone, like a ship's ventilator."""
    cream = (232, 208, 158)
    lathe("Enamel", (x, y), [(0.36, 0.03), (0.36, 0.10), (0.33, 0.12), (0.26, 0.62), (0.265, 0.64), (0.25, 0.68), (0.125, 1.28), (0.14, 1.31), (0.14, 1.36), (0.10, 1.38), (0.12, 1.50), (0.0, 1.55)], cream, 0.45, 20)
    lathe("Enamel", (x, y), [(0.12, 1.298), (0.146, 1.30), (0.146, 1.345), (0.12, 1.347)], (40, 40, 42), 0.4, 20)
    o, s = np.array([math.cos(yaw), math.sin(yaw), 0.05]), np.array([-math.sin(yaw), math.cos(yaw), 0])
    o /= np.linalg.norm(o)
    u = np.cross(o, s)
    c = np.array([x, y, 1.70])
    prof = [(0.05, -0.34), (0.16, -0.32), (0.25, -0.24), (0.275, -0.12), (0.275, 0.22), (0.285, 0.24), (0.265, 0.26)]
    pn = profile_normals([(d, -r) for r, d in prof])
    for j in range(len(prof) - 1):
        (r0, d0), (r1, d1) = prof[j], prof[j + 1]
        for k in range(20):
            t = [2 * PI * k / 20, 2 * PI * (k + 1) / 20]
            w = [s * math.cos(a) + u * math.sin(a) for a in t]
            G.poly("Enamel", [c + w[0] * r0 + o * d0, c + w[1] * r0 + o * d0, c + w[1] * r1 + o * d1, c + w[0] * r1 + o * d1], cream if j < 4 else (60, 60, 62), 0.4, normals=[w[0], w[1], w[1], w[0]], want=w[0] + w[1])
    G.poly("Enamel", [c + (s * math.cos(a) + u * math.sin(a)) * 0.267 + o * 0.258 for a in np.linspace(0, 2 * PI, 21)[:-1]], (74, 74, 72), 0.8, want=o)
    G.poly("Enamel", [c + (s * math.cos(a) + u * math.sin(a)) * 0.05 - o * 0.34 for a in np.linspace(0, 2 * PI, 13)[:-1]], (40, 40, 42), 0.5, want=-o)
    for rr in (0.09, 0.15, 0.21):
        tube("Enamel", [c + (s * math.cos(a) + u * math.sin(a)) * rr + o * 0.272 for a in np.linspace(0, 2 * PI, 21)[:-1]], 0.004, (206, 204, 196), 0.3, 4, True)
    for k in range(12):
        a = 2 * PI * k / 12
        tube("Enamel", [c + (s * math.cos(a) + u * math.sin(a)) * 0.03 + o * 0.277, c + (s * math.cos(a) + u * math.sin(a)) * 0.265 + o * 0.268], 0.0035, (206, 204, 196), 0.3, 4)


def easels():
    # the menu in its black frame
    f = Facet((8.70, -3.78), (9.37, -3.73))
    f.box("Enamel", 0, f.L, 0.86, 1.74, -0.03, 0.02, (24, 24, 26), 0.4, "oilrTB")
    f.quad("Enamel", 0.04, f.L - 0.04, 0.90, 1.70, 0.022, (232, 232, 226), 0.35)
    f.quad("Enamel", 0.25, 0.42, 1.58, 1.62, 0.024, (60, 60, 62), 0.5)
    for k in range(17):
        w = 0.12 + 0.09 * abs(math.sin(k * 2.1))
        f.quad("Enamel", 0.335 - w, 0.335 + w, 0.97 + k * 0.033, 0.976 + k * 0.033, 0.024, (150, 150, 148), 0.5)
    for u in (0.12, f.L - 0.12):
        f.tube("Enamel", [(u, 0.03, 0.10), (u, 0.88, 0.0)], 0.013, (24, 24, 26), 0.4, 6)
        f.tube("Enamel", [(u, 0.03, -0.42), (u, 1.45, -0.03)], 0.013, (24, 24, 26), 0.4, 6)
    # the fruit-bowl poster by the steps
    f = Facet((12.45, -3.68), (13.14, -3.63))
    f.box("Enamel", 0, f.L, 0.64, 1.86, -0.03, 0.02, (206, 190, 160), 0.5, "oilrTB")
    f.quad("Enamel", 0.025, f.L - 0.025, 0.67, 1.83, 0.022, (74, 78, 88), 0.35)
    f.quad("Enamel", 0.025, f.L - 0.025, 0.67, 1.02, 0.0235, (214, 206, 196), 0.35)
    sign("ACAI", f.place(0.145, 1.49, 0.022), 0.125, 0.40, font="Futura.ttc", face=(232, 232, 230), depth=0.002)
    bowl = [(0.345 + 0.20 * math.cos(t), 1.08 + 0.23 * math.sin(t)) for t in np.linspace(PI, 2 * PI, 13)]
    f.poly("Enamel", [(u, z, 0.025) for u, z in bowl], (164, 96, 70), 0.35)
    for k in range(26):
        u, z = 0.345 + RNG.uniform(-0.17, 0.17), 1.095 + RNG.uniform(-0.02, 0.11)
        r = RNG.uniform(0.018, 0.034)
        f.poly("Enamel", [(u + r * math.cos(t), z + r * math.sin(t), 0.026 + k * 0.0003) for t in np.linspace(0, 2 * PI, 9)[:-1]], RNG.choice([(196, 40, 44), (214, 66, 58), (236, 222, 176), (58, 52, 96), (240, 236, 224), (92, 132, 54)]), 0.35)
    for u in (0.12, f.L - 0.12):
        f.tube("Enamel", [(u, 0.03, 0.14), (u, 0.66, 0.0)], 0.014, (96, 98, 102), 0.4, 6)
        f.tube("Enamel", [(u, 0.03, -0.45), (u, 1.5, -0.03)], 0.014, (96, 98, 102), 0.4, 6)


def cafe():
    # up on the terrace
    for x in (1.75, 3.75, 5.55, 8.35):
        party(x, 0.35, F, (0, 2) if x > 5 else (0, 1, 2))
    party(-0.62, 0.55, F, (1, 3))
    party(9.75, 0.10, F, (0, 2))
    # out on the sidewalk, under the umbrellas
    for x in (0.90, 2.55, 5.75, 9.15):
        parasol(x - (0.9 if x < 1 else 0), -3.40)
    for x, y in ((0.05, -2.62), (1.75, -2.66), (3.35, -2.64), (4.95, -2.80), (6.55, -2.72)):
        party(x, y, 0.03, (0, 2) if x > 6 else (0, 1, 2, 3), 0.4)
    parasol(12.85, -3.3)
    parasol(16.30, -3.25)
    parasol(18.75, -3.15)
    for x in (14.6, 16.95, 19.55):
        table(x, -2.35, 0.03, 0.36, (242, 242, 240), (120, 112, 100), square=True, set_=False)
        lathe("Enamel", (x, -2.35), [(0.035, 0.782), (0.045, 0.83), (0.030, 0.88), (0.024, 0.88), (0.0, 0.86)], (232, 230, 222), 0.3, 10)
        sprigs(lambda: (lambda v: (np.array([x, -2.35, 0.94]) + v * 0.045, v + (0, 0, 0.4)))(kit._dir()), 0.10, 9, [(214, 70, 96), (240, 200, 90), (232, 150, 150)], "bloom", 0.4)  # noqa: B023
        white_chair(x - 0.72, -2.35, 0.0)
        white_chair(x + 0.72, -2.35, PI)
    pedestal_fan(10.02, -2.35, 0.03, -1.35)
    pedestal_fan(5.0, -1.95, 0.03, -1.9, 1.35, 0.36, (212, 172, 88))
    pedestal_fan(13.05, 1.6, F, -1.7, 1.9, 0.36, (60, 60, 62))
    aeroplane_fan(15.62, -1.85)
    easels()
    # the host's stand in the side entry
    rbox("Enamel", (13.55, 0.65, F), (14.25, 1.15, F + 1.05), (52, 46, 44), 0.5, 0.02)
    litter_bin(-4.70, -1.85)
    bicycle(-1.72, 1.55, PI / 2 + 0.03)


def bicycle(x, y, yaw):
    """Somebody's blue cruiser, leaning on the garden wall."""
    o, s = np.array([math.cos(yaw), math.sin(yaw), 0.0]), np.array([-math.sin(yaw), math.cos(yaw), 0.0])
    up = Z * math.cos(0.12) - s * math.sin(0.12) * (1 if s[0] < 0 else -1)
    p = lambda a, h, b=0.0: np.array([x, y, 0.03]) + o * a + up * h + s * b  # noqa: E731
    dark, blue, steel_ = (32, 32, 34), (52, 86, 122), (176, 178, 180)
    for a in (-0.53, 0.53):
        tube("Enamel", [p(a + 0.33 * math.cos(q), 0.345 + 0.33 * math.sin(q)) for q in np.linspace(0, 2 * PI, 25)[:-1]], 0.021, dark, 0.8, 6, True)
        tube("Enamel", [p(a, 0.345, -0.05), p(a, 0.345, 0.05)], 0.022, steel_, 0.35, 8)
        for k in range(12):
            q = 2 * PI * k / 12
            tube("Enamel", [p(a, 0.345), p(a + 0.31 * math.cos(q), 0.345 + 0.31 * math.sin(q))], 0.002, steel_, 0.35, 3, caps=False)
        tube("Enamel", [p(a + 0.375 * math.cos(q), 0.345 + 0.375 * math.sin(q)) for q in np.linspace(0.2, 2.6, 9)], 0.014, blue, 0.35, 5)
    crank, seat, head, neck = (-0.08, 0.30), (-0.22, 0.74), (0.36, 0.80), (0.40, 0.68)
    for a, b, r_ in ((crank, seat, 0.016), (crank, neck, 0.018), (seat, head, 0.016), (crank, (-0.53, 0.345), 0.010), (seat, (-0.53, 0.345), 0.009), (neck, (0.53, 0.345), 0.013), (neck, head, 0.019)):
        tube("Enamel", [p(*a), p(*b)], r_, blue, 0.35, 8)
    tube("Enamel", [p(*seat), p(-0.25, 0.90)], 0.012, steel_, 0.3, 8)
    tube("Enamel", [p(-0.40, 0.93), p(-0.28, 0.94), p(-0.08, 0.92)], [0.075, 0.06, 0.02], (62, 44, 34), 0.7, 8)
    tube("Enamel", [p(0.35, 0.80), p(0.33, 0.98)], 0.012, steel_, 0.3, 8)
    tube("Enamel", [p(0.14, 1.02, -0.30), p(0.27, 1.05, -0.26), p(0.34, 0.99, -0.06), p(0.34, 0.99, 0.06), p(0.27, 1.05, 0.26), p(0.14, 1.02, 0.30)], 0.011, steel_, 0.3, 7)
    tube("Enamel", [p(-0.08, 0.30, 0.05), p(-0.08, 0.30, 0.065)], 0.09, steel_, 0.35, 16)
    for k in (1, -1):
        tube("Enamel", [p(-0.08, 0.30, 0.07 * k), p(-0.08 + 0.12 * k, 0.30 - 0.12 * k, 0.08 * k)], 0.009, steel_, 0.35, 6)
        c = p(-0.08 + 0.12 * k, 0.30 - 0.12 * k, 0.13 * k)
        box("Enamel", tuple(c - (0.045, 0.045, 0.01)), tuple(c + (0.045, 0.045, 0.012)), dark, 0.7, "xXyYzZ")


def litter_bin(x, y):
    """The city's green slatted bin."""
    g = (38, 92, 62)
    lathe("Enamel", (x, y), [(0.24, 0.05), (0.24, 0.86)], (18, 30, 24), 0.8, 16)
    for z in (0.08, 0.20, 0.74):
        lathe("Enamel", (x, y), [(0.284, z), (0.292, z), (0.297, z + 0.01), (0.297, z + 0.06), (0.292, z + 0.07), (0.284, z + 0.07), (0.284, z)], g, 0.4, 24)
    for k in range(30):
        a = 2 * PI * k / 30
        c, s = math.cos(a), math.sin(a)
        tube("Enamel", [(x + 0.285 * c, y + 0.285 * s, 0.06), (x + 0.285 * c, y + 0.285 * s, 0.80), (x + 0.36 * c, y + 0.36 * s, 0.95)], 0.013, g, 0.4, 4)
    lathe("Enamel", (x, y), [(0.24, 0.86), (0.35, 0.94), (0.375, 0.955), (0.375, 0.975), (0.355, 0.985), (0.22, 0.95), (0.20, 0.84), (0.0, 0.82)], g, 0.4, 24)


# --- Paving ---------------------------------------------------------------------------------------------------------------------------------
def clip(poly, a, b, c):
    """The part of a convex plan polygon where a x + b y <= c."""
    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        dp, dq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if dp <= 0:
            out.append(p)
        if dp * dq < 0:
            t = dp / (dp - dq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def paving():
    """Rose concrete scored on the diagonal, from the walls out to the game's kerbs on both streets."""
    z = 0.03
    ky = [(x, deco.kerb_y(M, x)) for x in (-6.0, W + 1.2)]
    kx = [(deco.kerb_x(M, y, right=False), y) for y in (0.0, D)]
    my, mx = (ky[1][1] - ky[0][1]) / (ky[1][0] - ky[0][0]), (kx[1][0] - kx[0][0]) / D
    fy = lambda x: ky[0][1] + my * (x - ky[0][0])  # noqa: E731
    fx = lambda y: kx[0][0] + mx * y  # noqa: E731
    x1, y1 = W + 1.2, D + 0.6
    corner = np.array([fx(fy(-6.0)), fy(-6.0)])
    r = 1.5
    rose, grey = (222, 180, 168), (186, 180, 172)
    size = 1.5
    c45 = math.sqrt(0.5)
    arc = [corner + r - r * np.array([math.cos(a), math.sin(a)]) for a in np.linspace(0, PI / 2, 9)]     # x low, y low corner rounded

    def trim(q, e):
        q = clip(q, 1, 0, x1)
        q = clip(q, 0, 1, y1) if q else q
        q = clip(q, my, -1, my * ky[0][0] - ky[0][1] - e) if q else q      # (the kerbs run a little askew)
        q = clip(q, -1, mx, -kx[0][0] - e) if q else q
        for a, b in zip(arc[:-1], arc[1:]):
            if q:
                n = np.array([a[1] - b[1], b[0] - a[0]])
                n = n / np.linalg.norm(n)
                n = n if n @ (corner - (a + b) / 2) > 0 else -n
                q = clip(q, n[0], n[1], float(n @ a) - e)
        return q
    zones = [("front", [(fx(0) - 0.5, -9.5), (x1, -9.5), (x1, 0.0), (fx(0) - 0.5, 0.0)]), ("side", [(fx(0) - 1.2, 0.0), (0.0, 0.0), (0.0, y1), (fx(0) - 1.2, y1)])]
    for name, zone in zones:
        lo, hi = -34, 34
        for i in range(lo, hi):
            for j in range(lo, hi):
                e = 0.004
                q = []
                for u, v in ((i * size + e, j * size + e), ((i + 1) * size - e, j * size + e), ((i + 1) * size - e, (j + 1) * size - e), (i * size + e, (j + 1) * size - e)):
                    q.append((c45 * (u - v), c45 * (u + v)))
                if max(p[0] for p in q) < -9 or min(p[0] for p in q) > x1 or max(p[1] for p in q) < -11 or min(p[1] for p in q) > y1:
                    continue
                q = [q[k] for k in range(4)]
                for (ax, ay), (bx, by) in zip(zone, zone[1:] + zone[:1]):
                    n = (by - ay, -(bx - ax))
                    q = clip(q, n[0], n[1], n[0] * ax + n[1] * ay) if q else q
                q = trim(q, 0.145) if q else q
                if len(q) < 3:
                    continue
                cx, cy = sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q)
                if name == "side" and cx > M.WALL_X + 1.0 and cy < 35:
                    continue
                c = tone(rose, 0.05, 0.015)
                G.poly("Stone", [(*p, z) for p in q], [dirty(c, 0.10 * vn(p[0] * 0.9 + p[1] * 1.7)) for p in q], 0.22, uvo=(RNG.random(), RNG.random()), want=Z)
    e = 0.05                                                # (the joints' floor runs in under the kerb)
    rim = [corner + r - (r - e) * np.array([math.cos(a), math.sin(a)]) for a in np.linspace(PI / 2, 0, 9)]
    bed = [(x1, fy(x1) + e)] + [tuple(p) for p in rim] + [(fx(y1) + e, y1), (0, y1), (0, 0), (x1, 0)]
    flat_poly("Stone", [(*p, z - 0.012) for p in bed], (148, 112, 104), Z, 0.4)
    # the kerb: along Ocean Drive, round the corner, along 7th
    line = [np.array([x1, fy(x1)])] + [np.array([x, fy(x)]) for x in np.arange(18.0, corner[0] + r, -3.0)] + arc[::-1] + [np.array([fx(y), y]) for y in np.arange(-6.0, y1, 3.0)] + [np.array([fx(y1), y1])]
    for a, b in zip(line[:-1], line[1:]):
        t = (b - a) / np.linalg.norm(b - a)
        n = np.array([t[1], -t[0]])                         # toward the walls
        n = n if n @ (np.array([5.0, 8.0]) - (a + b) / 2) > 0 or True else -n
        inn = n if (np.array([8.0, 14.0]) - a) @ n > 0 else -n
        c = tone((188, 184, 174), 0.04)
        yellow = abs(b[1] + 3) < 5 and b[0] < 0
        zk = z + 0.002                                      # 1.5 cm over the paving's edge, its lip closed
        G.poly("Stone", [(*a, zk), (*b, zk), (*(b + inn * 0.16), zk), (*(a + inn * 0.16), zk)], (214, 172, 62) if yellow else c, 0.25, want=Z)
        G.poly("Stone", [(*(a + inn * 0.16), z - 0.012), (*(b + inn * 0.16), z - 0.012), (*(b + inn * 0.16), zk), (*(a + inn * 0.16), zk)], (214, 172, 62) if yellow else c, 0.25, want=(*inn, 0))
        G.poly("Stone", [(*a, -0.14), (*b, -0.14), (*b, zk), (*a, zk)], (206, 164, 58) if yellow else c * 0.9, 0.3, want=(*(-inn), 0))


def model():
    if "--count" in sys.argv:
        for step in (body, tower, canopy, poem, ground_floor, terrace, awnings, gardens, cafe, paving):
            n = sum(G.count().values())
            step()
            print("COUNT", step.__name__, sum(G.count().values()) - n)
        return
    body()
    tower()
    canopy()
    poem()
    ground_floor()
    terrace()
    awnings()
    gardens()
    cafe()
    paving()


def solved(name, size=(1547, 784)):
    eye, yaw, pitch, roll, fov = M.CAMERAS[name]
    return dict(eye=eye, yaw=math.radians(yaw), pitch=math.radians(pitch), roll=math.radians(roll), fov=fov, size=size)


V = standard_views(W, M.H, D)
V["day"] = dict(eye=(-13.5, -19.5, 2.2), at=(7.4, 3.0, 6.2), fov=46)
V["front"] = dict(eye=(W / 2 - 0.5, -30.0, 5.4), at=(W / 2 - 0.5, 0, 6.9), fov=33)
V["street"] = dict(eye=(-5.4, -5.4, 1.7), at=(12.0, 1.0, 4.3), fov=62)
V["close"] = dict(eye=(12.4, -7.6, 1.65), at=(8.2, 1.0, 3.1), fov=56)
V["side7"] = dict(eye=(-15.0, 9.0, 2.0), at=(1.0, 17.5, 5.6), fov=62)
V["corner"] = dict(eye=(-9.5, -9.5, 1.8), at=(2.5, 1.5, 7.6), fov=58)
V["match"] = solved("B75")
V["match_c"] = solved("C75")
V["match_d"] = solved("D75")
V["match_e"] = solved("E75")
V["match_low"] = solved("Clow")
V["match_top"] = solved("Ctop")
V["sign"] = dict(eye=M.CAMERAS["B75"][0], yaw=math.radians(-12.7), pitch=math.radians(14.0), fov=15, size=(1491, 812))       # Street View's close pictures of the letters
V["sign7"] = dict(eye=M.CAMERAS["D75"][0], yaw=math.radians(139.3), pitch=math.radians(13.3), fov=15, size=(1491, 812))
V["right"] = dict(eye=(W + 14, -14.0, 9.0), at=(W * 0.7, 4, 6.0), fov=50)
V["over"] = dict(eye=(W / 2 - 6, -10.0, 46.0), at=(W / 2 - 1, 16.0, 6.0), fov=56)

if __name__ == "__main__":
    run(model, V, bare=("sign", "sign7", "match", "match_c", "match_d", "match_e", "match_low", "match_top", "right"), clear=(380861901,) if "right" in sys.argv else ())
