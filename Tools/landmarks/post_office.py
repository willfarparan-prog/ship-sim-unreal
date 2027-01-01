"""The United States Post Office, Miami Beach, 1300 Washington Avenue (Howard
Lovewell Cheney, 1937; a WPA-era Treasury building), as it is today: the round
lobby on the corner of 13th Street with its lantern, the carved eagle over the
marble doorway and UNITED STATES POST OFFICE round the frieze, the two wings,
and the tiled arcade along Washington Avenue.

Its measurements, and where they come from:
  - the plan: the aerial view (Google Maps), scaled by its bar, set against the
    OpenStreetMap outline (way 316984493): the drum 14.3 m across at its cornice
    with six roof medallions at 60 degrees, the south wing 18.8 m along 13th
    Street, the east wing and arcade up Washington Avenue;
  - heights and the entrance: a pinhole camera fitted to four Street View
    pictures (August 2026) from known points of that plan (0.3 pixel fit from
    the corner; the wings' height agrees between two views to 9 cm): coping
    8.05 m, drum cornice 11.45 m, lantern rail 17.25 m, doors 1.07-3.5 m,
    glass blocks 6 by 11, the windows' frames 1.37 by 4.4 m;
  - details from those and from Wikimedia Commons photographs (2006-2017):
    the eagle, the lettering, the lantern's grilles, the pink-veined marble,
    the coral limestone frames, the iron gates and rails;
  - estimates: how far things stand out from their walls, the north pavilion,
    the back of the building, and where the palms stand.
White stucco, coral limestone, pink marble, blue-green Ludowici tile, dark
bronze. No neon: at night the drum is lit from the planters, the lantern,
glass blocks and lobby windows glow, lamps burn under the arcade.

The model's frame is the streets': x east, y north, from the lot's south-west
corner. It is built here in metres from the drum's centre (east, north, up),
the entrance in its own frame turned to look south-east at the corner.
"""
import math

import numpy as np

from kit import GROUND, Mesh, stroke_outline, unit
from letters import _extrude, lay_out

# --- Measurements (m) --------------------------------------------------------------
R = 6.95                     # the drum's wall
CORNICE = (11.05, 11.45)     # its stone cornice
APEX = 12.60                 # the tiled roof's top, under the lantern
LANTERN = 1.15               # the lantern's radius
AXIS = 133.0                 # the bearing the entrance looks (south-east)
WING = 8.05                  # the wings' coping (its top)
LANDING = 1.07               # the top of the steps
RISERS = 6
SOUTH = -10.98               # the south wing's face (north of the drum's centre)
WEST = -18.87                # its west end
EAST = 8.20                  # the east wing's face
NORTH = 28.8                 # where the east wing meets the north pavilion
ARCADE = (8.20, 11.40, 6.30, NORTH)     # x0, x1, its south end, its north end
ARCADE_FLOOR = 0.83
WINDOWS = (-14.78, -12.04, -9.36, -6.64, -3.96)   # the south windows' middles
OX, OY = 34.0, 17.0          # the lot's south-west corner from the drum's centre
W, D = 58.0, 59.0            # the lot, east-west and north-south

# --- Colours (sRGB) -----------------------------------------------------------------
WHITE = (238, 235, 226)      # the painted stucco
TRIM = (244, 242, 236)
STONE = (255, 255, 255)      # the textured stones: their own colours
STONE_DARK = (214, 208, 196)
BRONZE = (255, 255, 255)
LETTER = (150, 132, 104)     # the letters' bronze, over its texture
IRON = (44, 46, 48)
FRAME = (188, 194, 188)      # the steel casements, pale grey-green
GLASS = (150, 168, 170)
BLOCK = (176, 196, 188)
WARM = (255, 190, 120)
LAMP = (255, 206, 150)
POLE = (232, 232, 228)


# --- Helpers -------------------------------------------------------------------------
def polar(r, bearing, z=0.0):
    b = math.radians(bearing)
    return (r * math.sin(b), r * math.cos(b), z)


def turn(m, sub, angle=0.0, shift=(0.0, 0.0, 0.0)):
    """Add sub's triangles, lights and props to m, turned `angle` degrees (anticlockwise
    from above) about the origin, then moved by `shift`."""
    a = math.radians(angle)
    M = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.0]])
    t = np.asarray(shift, float)
    for mat, (P, N, U, C) in sub.parts.items():
        if not P:
            continue
        m.parts[mat][0].extend(list(np.asarray(P) @ M.T + t))
        m.parts[mat][1].extend(list(np.asarray(N) @ M.T))
        m.parts[mat][2].extend(U)
        m.parts[mat][3].extend(C)
    for light in sub.lights:
        light = dict(light)
        light["at"] = [float(v) for v in M @ np.asarray(light["at"], float) + t]
        if "aim" in light:
            light["aim"] = [float(v) for v in M @ np.asarray(light["aim"], float)]
        m.lights.append(light)
    for prop in sub.props:
        prop = dict(prop)
        prop["at"] = [float(v) for v in M @ np.asarray(prop["at"], float) + t]
        prop["yaw"] = prop.get("yaw", 0) + angle
        m.props.append(prop)


def sector(r0, r1, b0, b1, step=3.0):
    """The plan of a ring between two bearings (b0 < b1), anticlockwise."""
    n = max(2, int((b1 - b0) / step))
    bs = [b0 + (b1 - b0) * i / n for i in range(n + 1)]
    outer = [polar(r1, b)[:2] for b in bs]
    inner = [polar(r0, b)[:2] for b in bs]
    return (outer[::-1] + inner) if r0 > 1e-6 else outer[::-1] + [(0, 0)]


def circle(r, n=96):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def ring(m, r0, r1, z0, z1, mat, colour, alpha=1.0, n=96):
    m.prism(circle(r1, n), z0, z1, mat, colour, alpha, holes=[circle(r0, n)] if r0 > 0 else (), smooth=40)


def beam(m, a, b, w, h, mat, colour, alpha=0.4):
    """A square bar from a to b."""
    m.tube([a, b], (w + h) / 4 * 1.2, mat, colour, alpha, sides=4)


def loft(m, rings, mat, colour, alpha=0.5, sides=14, cap=True):
    """A rounded body through elliptical cross sections [(centre, rx, ry)], bottom up."""
    pts = []
    for c, rx, ry in rings:
        pts.append([np.array((c[0] + rx * math.cos(2 * math.pi * s / sides), c[1] + ry * math.sin(2 * math.pi * s / sides), c[2]))
                    for s in range(sides)])
    for i in range(len(pts) - 1):
        for s in range(sides):
            a, b, c, d = pts[i][s], pts[i][(s + 1) % sides], pts[i + 1][(s + 1) % sides], pts[i + 1][s]
            ca, cb = np.array(rings[i][0]), np.array(rings[i + 1][0])
            na, nb, nc, nd = unit(a - ca), unit(b - ca), unit(c - cb), unit(d - cb)
            m.tri(a, b, c, mat, colour, alpha, na, nb, nc)
            m.tri(a, c, d, mat, colour, alpha, na, nc, nd)
    if cap:
        for i, up in ((0, -1), (len(pts) - 1, 1)):
            c = np.array(rings[i][0])
            for s in range(sides):
                a, b = pts[i][s], pts[i][(s + 1) % sides]
                if up > 0:
                    m.tri(c, a, b, mat, colour, alpha)
                else:
                    m.tri(c, b, a, mat, colour, alpha)


# --- The drum ------------------------------------------------------------------------
GROOVES = [AXIS + 11.25 + 22.5 * k for k in range(16)]   # the pilaster lines between its panels
FRIEZE = 10.17                                           # where they stop, under the lettering


def drum(m):
    """The round lobby: sixteen panels parted by fine grooves up to the band
    that carries the lettering, a coral stone cornice, a shallow cone of
    blue-green tile with six square medallions."""
    m.prism(circle(R - 0.06), 0.0, FRIEZE, "Stucco", (188, 184, 174), 0.5, top=False, bottom=False, smooth=40)
    half = math.degrees(0.028 / R)
    for g in GROOVES:
        m.prism(sector(R - 0.08, R, g + half, g + 22.5 - half), 0.0, FRIEZE - 0.035, "Stucco", WHITE, 0.24,
                bottom=False, smooth=20)
    ring(m, R - 0.08, R, FRIEZE, CORNICE[0], "Stucco", WHITE, 0.22)
    # Weathering: a darker, grimier band at the foot.
    ring(m, R - 0.02, R + 0.012, LANDING, LANDING + 0.14, "Stucco", (206, 200, 188), 0.7)
    # The cornice: two mouldings of coral stone.
    ring(m, R - 0.1, R + 0.10, CORNICE[0], CORNICE[0] + 0.14, "Coral", STONE_DARK)
    ring(m, R - 0.1, R + 0.22, CORNICE[0] + 0.14, CORNICE[1], "Coral", STONE)
    ring(m, R + 0.02, R + 0.17, CORNICE[1], CORNICE[1] + 0.09, "Tile", (190, 225, 215))
    cone(m)


def cone_z(r):
    return CORNICE[1] + 0.07 + (R + 0.14 - r) / (R + 0.14 - 1.30) * (APEX - CORNICE[1] - 0.07)


def cone(m):
    n = 96
    radii = np.linspace(R + 0.14, 1.30, 9)
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        for r0, r1 in zip(radii[:-1], radii[1:]):
            p = [(r * math.cos(a), r * math.sin(a), cone_z(r)) for r, a in ((r0, a0), (r0, a1), (r1, a1), (r1, a0))]
            # The tile's courses run round the cone, the tiles down it: u round, v down the slope.
            mid = (r0 + r1) / 2
            uv = [(a0 * mid, r0), (a1 * mid, r0), (a1 * mid, r1), (a0 * mid, r1)]
            m.tri(p[0], p[1], p[2], "Tile", STONE, 1.0, uv=[uv[0], uv[1], uv[2]])
            m.tri(p[0], p[2], p[3], "Tile", STONE, 1.0, uv=[uv[0], uv[2], uv[3]])
    # The six medallions: squares of white, navy, white and navy, corner to the middle.
    for angle in (1, 62, 122, 184, 243, 303):
        a = math.radians(angle)
        u = np.array((math.cos(a), math.sin(a)))
        v = np.array((-u[1], u[0]))
        c = u * 5.1
        for k, (half, colour) in enumerate(((0.80, (30, 46, 74)), (0.66, (236, 232, 214)), (0.44, (30, 46, 74)),
                                             (0.28, (222, 196, 128)), (0.13, (40, 92, 120)))):
            q = [c + u * half, c + v * half, c - u * half, c - v * half]
            P = [(x, y, cone_z(math.hypot(x, y)) + 0.035 + 0.006 * k) for x, y in q]
            m.quad(*P, "Paint", colour, 0.22)


def letters_round(m):
    """UNITED STATES POST OFFICE in thin bronze capitals standing off the frieze."""
    height, sw = 0.40, 0.085
    word, width = lay_out("UNITED  STATES  POST  OFFICE", sw, gap=0.34, wide=0.76)
    span = 8.25                       # arc length at the wall (U at +33 degrees, the E at -34)
    squeeze = span / (width * height)
    for x0, strokes in word:
        def place(u, v, d, x0=x0):
            alpha = ((x0 + u) * height * squeeze - span / 2) / R
            r = R + d
            # in the entrance's frame: x right, y into the lot
            return (r * math.sin(alpha), -r * math.cos(alpha), 10.47 + v * height)
        for line, closed in strokes:
            fine = [line[0]]
            for a, b in zip(line, line[1:] + (line[:1] if closed else [])):
                k = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.12))
                fine += [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(1, k + 1)]
            if closed:
                fine = fine[:-1]
            outer, holes = stroke_outline(fine, sw, closed)
            _extrude(m, outer, holes, place, 0.025, 0.07, (86, 72, 52), (58, 48, 34))


def lantern(m):
    """The round lantern on the roof: six tall windows with iron grilles, small
    round vents over them, a cornice and a scrolled iron railing."""
    r, z0, z1 = LANTERN, 13.55, 16.05
    ring(m, 0, r + 0.22, APEX - 0.25, APEX + 0.30, "Stucco", WHITE, 0.3, 48)
    ring(m, 0, r + 0.10, APEX + 0.30, APEX + 0.55, "Stucco", TRIM, 0.3, 48)
    ring(m, 0, r, APEX + 0.55, z0, "Stucco", WHITE, 0.25, 48)
    ring(m, 0, r, z1, 16.70, "Stucco", WHITE, 0.25, 48)
    ring(m, 0, r + 0.08, 16.70, 16.85, "Coral", STONE_DARK, n=48)
    half = math.degrees(0.29 / r)
    for k in range(6):
        b = AXIS + 18 - 60 * k
        m.prism(sector(r - 0.16, r, b + half, b + 60 - half), z0, z1, "Stucco", WHITE, 0.25, top=False, bottom=False, smooth=30)
        # The glass back in its opening, the frame round it, the grille.
        u = np.array(polar(1.0, b))
        t = np.array((u[1], -u[0], 0.0))
        P = lambda s, z, d: tuple(u * d + t * s + np.array((0, 0, z)))
        lit = 0.10 if k % 3 else 0.32
        m.quad(P(0.27, z0, r - 0.12), P(-0.27, z0, r - 0.12), P(-0.27, z1, r - 0.12), P(0.27, z1, r - 0.12), "Glass", (255, 214, 160), lit)
        for s in (-0.28, 0.28):
            m.tube([P(s, z0, r + 0.01), P(s, z1, r + 0.01)], 0.028, "Stucco", TRIM, 0.2, sides=4)
        for z in (z0, z1):
            m.tube([P(-0.30, z, r + 0.01), P(0.30, z, r + 0.01)], 0.035, "Stucco", TRIM, 0.2, sides=4)
        d = r - 0.07
        for s in (-0.13, 0.13):
            m.tube([P(s, z0, d), P(s, z1, d)], 0.010, "Bronze", BRONZE, sides=4)
        step = (z1 - z0) / 5
        for i in range(5):
            zc = z0 + step * (i + 0.5)
            m.tube([P(0.13 * math.cos(a), zc + 0.19 * math.sin(a), d) for a in np.linspace(0, 2 * math.pi, 17)],
                   0.009, "Bronze", BRONZE, sides=4, caps=False)
            for sa, za, sb, zb in ((-0.27, -step / 2, 0.27, step / 2), (-0.27, step / 2, 0.27, -step / 2)):
                m.tube([P(sa, zc + za, d), P(sb, zc + zb, d)], 0.008, "Bronze", BRONZE, sides=4)
        # A round vent over it.
        m.tube([P(0.085 * math.cos(a), 16.40 + 0.085 * math.sin(a), r + 0.01) for a in np.linspace(0, 2 * math.pi, 17)],
               0.022, "Stucco", TRIM, 0.2, sides=5, caps=False)
        m.tube([P(0, 16.40, r - 0.02), P(0, 16.40, r + 0.008)], 0.065, "Paint", (70, 74, 76), 0.6, sides=10)
    # The railing: posts, a rail, a curl between each pair.
    rr = r + 0.02
    n = 18
    m.tube([polar(rr, 360 * i / 72, 17.23) for i in range(73)], 0.022, "Paint", IRON, 0.4, sides=6, caps=False)
    m.tube([polar(rr, 360 * i / 72, 16.90) for i in range(73)], 0.016, "Paint", IRON, 0.4, sides=5, caps=False)
    for i in range(n):
        b = 360 * i / n
        m.tube([polar(rr, b, 16.84), polar(rr, b, 17.27)], 0.016, "Paint", IRON, 0.4, sides=5)
        mid = b + 180 / n
        u = np.array(polar(1.0, mid))
        t = np.array((u[1], -u[0], 0.0))
        for side in (-1, 1):
            curl = [tuple(u * rr + t * side * (0.02 + 0.09 * (1 - math.cos(a)) / 2 + 0.02 * math.sin(a)) + np.array((0, 0, 16.92 + 0.14 * a / math.pi + 0.05 * math.sin(a))))
                    for a in np.linspace(0, 1.6 * math.pi, 14)]
            m.tube(curl, 0.009, "Paint", IRON, 0.4, sides=4, caps=False)
    m.light(kind="point", at=[0, 0, 15.0], colour=list(LAMP), lumens=200, reach=4.0)
    for k in range(3):
        m.light(kind="point", at=list(polar(2.3, AXIS + 120 * k, 13.0)), colour=list(LAMP), lumens=130, reach=4.5)


# --- The entrance (its own frame: x to the right, y into the lot, so the street is -y) ---
def bx(m, x0, x1, rd0, rd1, z0, z1, mat, colour, alpha=0.5, **kw):
    """A box in the entrance's frame: x across, rd out from the drum's centre."""
    m.box((x0, -rd1, z0), (x1, -rd0, z1), mat, colour, alpha, **kw)


def doorway(m):
    """The tall doorway: a white surround with a coral stone hood, pink marble
    jambs and lintel, six by eleven glass blocks over a pair of bronze doors
    with ringed bosses."""
    for s in (-1, 1):
        a, b = sorted((s * 1.45, s * 1.76))
        bx(m, a, b, 6.45, 7.45, LANDING, 8.0, "Stucco", TRIM, 0.2)
        # Its thin raised strip with the small fixings down it.
        a, b = sorted((s * 1.60, s * 1.68))
        bx(m, a, b, 7.45, 7.47, LANDING, 7.9, "Stucco", (250, 249, 245), 0.1)
        for z in np.arange(1.3, 7.8, 0.25):
            bx(m, s * 1.64 - 0.012, s * 1.64 + 0.012, 7.47, 7.482, z, z + 0.024, "Paint", (110, 110, 112), 0.5)
    bx(m, -1.45, 1.45, 6.45, 7.45, 7.57, 8.0, "Stucco", TRIM, 0.2)
    bx(m, -1.80, 1.80, 6.5, 7.55, 8.0, 8.07, "Coral", STONE_DARK)
    bx(m, -1.90, 1.90, 6.5, 7.66, 8.07, 8.18, "Coral", STONE)
    # The marble: jambs, lintel and the reveals.
    for s in (-1, 1):
        a, b = sorted((s * 0.93, s * 1.45))
        bx(m, a, b, 6.7, 7.24, LANDING, 7.57, "Marble", STONE, 0.3)
        a, b = sorted((s * 1.37, s * 1.45))
        bx(m, a, b, 7.24, 7.46, LANDING, 7.57, "Marble", (236, 226, 222), 0.3)
    bx(m, -0.93, 0.93, 6.7, 7.24, 7.07, 7.57, "Marble", STONE, 0.3)
    bx(m, -1.37, 1.37, 7.24, 7.46, 7.49, 7.57, "Marble", (236, 226, 222), 0.3)
    # A slot with a bronze flap in the left jamb.
    bx(m, -1.26, -1.18, 7.24, 7.27, 1.75, 2.95, "Bronze", BRONZE)
    # The glass blocks: a dark joint behind, each block a little proud with a lip.
    bx(m, -0.93, 0.93, 7.02, 7.08, 3.62, 7.07, "Paint", (96, 112, 104), 0.5)
    rng = np.random.default_rng(1937)
    bw, bh = 1.86 / 6, (7.05 - 3.64) / 11
    for i in range(6):
        for j in range(11):
            x0, z0 = -0.93 + i * bw, 3.64 + j * bh
            tone = float(rng.random())
            bx(m, x0 + 0.016, x0 + bw - 0.016, 7.08, 7.14, z0 + 0.016, z0 + bh - 0.016, "Block", BLOCK, tone)
            bx(m, x0 + 0.05, x0 + bw - 0.05, 7.14, 7.156, z0 + 0.05, z0 + bh - 0.05, "Block", (192, 210, 202), tone)
    # The bronze frame and transom.
    bx(m, -0.95, 0.95, 7.02, 7.20, 3.50, 3.64, "Bronze", BRONZE)
    for x in (-0.95, -0.02, 0.89):
        bx(m, x, x + 0.06 if x != -0.02 else x + 0.04, 7.02, 7.18, LANDING, 3.50, "Bronze", BRONZE)
    bx(m, -0.95, 0.95, 7.0, 7.02, LANDING, 3.50, "Paint", (30, 30, 32), 0.5)
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.03, s * 0.89))
        # stiles and rails
        for a, b in ((x0, x0 + 0.09), (x1 - 0.09, x1)):
            bx(m, a, b, 7.04, 7.16, LANDING, 3.50, "Bronze", BRONZE)
        for za, zb in ((LANDING, 1.20), (1.95, 2.06), (2.28, 2.34), (2.70, 2.75), (3.08, 3.13), (3.40, 3.50)):
            bx(m, x0, x1, 7.04, 7.155, za, zb, "Bronze", BRONZE)
        # three lights, the lobby's warm light behind them
        for za, zb in ((2.34, 2.70), (2.75, 3.08), (3.13, 3.40)):
            bx(m, x0 + 0.09, x1 - 0.09, 7.05, 7.075, za, zb, "Glass", (255, 220, 170), 0.10)
        # louvres
        for z in (2.075, 2.145, 2.215):
            bx(m, x0 + 0.09, x1 - 0.09, 7.06, 7.13, z, z + 0.04, "Bronze", (220, 214, 204))
        # the bottom panel with its ringed boss
        bx(m, x0 + 0.09, x1 - 0.09, 7.05, 7.09, 1.20, 1.95, "Bronze", (228, 222, 210))
        cx = (x0 + x1) / 2
        for k, rad in enumerate((0.31, 0.24, 0.17, 0.10)):
            m.tube([(cx + rad * math.cos(a), -(7.10 + 0.006 * k), 1.575 + rad * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 33)],
                   0.016, "Bronze", BRONZE, sides=6, caps=False)
        m.tube([(cx, -7.09, 1.575), (cx, -7.14, 1.575)], 0.045, "Bronze", BRONZE, sides=10)
        # the pull handle
        hx = s * 0.13
        m.tube([(hx, -7.16, 2.00), (hx, -7.23, 2.04), (hx, -7.23, 2.34), (hx, -7.16, 2.38)], 0.018, "Bronze", (255, 240, 205), sides=6)
    # Notices on the glass.
    bx(m, -0.66, -0.30, 7.075, 7.078, 2.40, 2.64, "Paint", (30, 52, 130), 0.5)
    bx(m, 0.34, 0.66, 7.075, 7.078, 2.42, 2.66, "Paint", (236, 234, 228), 0.6)
    bx(m, 0.38, 0.62, 7.078, 7.080, 2.56, 2.62, "Paint", (176, 40, 40), 0.6)
    m.light(kind="point", at=[0, -8.3, 3.1], colour=list(WARM), lumens=90, reach=4.0)
    m.light(kind="rect", at=[0, -7.9, 8.35], aim=[0, 0.3, 1], width=3.0, height=0.12, colour=list(LAMP), lumens=35, reach=4.0, barn=0.1)


def eagle(m):
    """The carved eagle on the doorway's hood: standing on a scroll and shield,
    wings raised, head turned to its right (your left)."""
    y = -7.30
    z = 8.18
    stone = (196, 196, 190)     # greyer than the frames: it has weathered
    # the plinth: a slab, a rolled scroll along its front, a small shield
    m.box((-0.50, y - 0.22, z), (0.50, y + 0.20, z + 0.09), "Coral", stone)
    m.tube([(-0.54, y - 0.20, z + 0.14), (0.54, y - 0.20, z + 0.14)], 0.055, "Coral", stone, sides=10)
    for s in (-1, 1):
        m.tube([(s * 0.50 + 0.07 * math.cos(a) * s, y - 0.20, z + 0.14 + 0.07 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 14)],
               0.025, "Coral", stone, sides=6, caps=False)
    m.slab_y([(-0.20, z + 0.09), (0.20, z + 0.09), (0.24, z + 0.34), (0, z + 0.40), (-0.24, z + 0.34)], y - 0.10, y + 0.14, "Coral", stone)
    # legs and talons
    for s in (-1, 1):
        loft(m, [((s * 0.11, y - 0.06, z + 0.30), 0.045, 0.05), ((s * 0.12, y - 0.02, z + 0.46), 0.09, 0.09)], "Coral", stone, sides=8)
        for t in (-0.06, 0.0, 0.06):
            m.tube([(s * 0.11 + t, y - 0.06, z + 0.34), (s * 0.11 + t * 1.3, y - 0.16, z + 0.27), (s * 0.11 + t * 1.3, y - 0.17, z + 0.22)], 0.018, "Coral", stone, sides=5)
    # tail
    for i, t in enumerate((-0.12, -0.06, 0.0, 0.06, 0.12)):
        m.slab_y([(t - 0.035, z + 0.20 + abs(t) * 0.3), (t, z + 0.16 + abs(t) * 0.3), (t + 0.035, z + 0.20 + abs(t) * 0.3), (t * 0.5 + 0.03, z + 0.46), (t * 0.5 - 0.03, z + 0.46)],
                 y + 0.0 - 0.02 * (2 - abs(i - 2)) * 0.5, y + 0.08, "Coral", stone)
    # body, breast, neck and head
    loft(m, [((0, y + 0.02, z + 0.36), 0.07, 0.07), ((0, y - 0.03, z + 0.48), 0.17, 0.14), ((0, y - 0.04, z + 0.64), 0.19, 0.15),
             ((0, y - 0.01, z + 0.78), 0.14, 0.12), ((-0.02, y - 0.03, z + 0.90), 0.075, 0.08), ((-0.04, y - 0.05, z + 0.97), 0.07, 0.075),
             ((-0.06, y - 0.06, z + 1.04), 0.085, 0.085), ((-0.06, y - 0.05, z + 1.10), 0.05, 0.055)], "Coral", stone, sides=16)
    # hooked beak, brow and eye
    loft(m, [((-0.17, y - 0.08, z + 0.985), 0.010, 0.012), ((-0.165, y - 0.085, z + 1.03), 0.028, 0.030), ((-0.12, y - 0.075, z + 1.045), 0.04, 0.04)], "Coral", (236, 226, 206), sides=8)
    m.tube([(-0.11, y - 0.135, z + 1.065), (-0.05, y - 0.142, z + 1.075)], 0.014, "Coral", stone, sides=5)
    m.tube([(-0.085, y - 0.132, z + 1.045), (-0.085, y - 0.146, z + 1.045)], 0.012, "Coral", (110, 100, 86), sides=8)
    # breast feathers: rows of little scales
    for row in range(4):
        for k in range(-2 + row % 2, 3):
            px, pz = k * 0.055, z + 0.50 + row * 0.075
            m.tube([(px - 0.026, y - 0.175, pz + 0.02), (px, y - 0.190, pz - 0.022), (px + 0.026, y - 0.175, pz + 0.02)], 0.011, "Coral", stone, sides=4)
    # wings: held close, arched over at the top, long feathers falling to the plinth
    for s in (-1, 1):
        edge = [(0.13, z + 0.74), (0.21, z + 0.92), (0.31, z + 1.05), (0.42, z + 1.09), (0.50, z + 1.01), (0.52, z + 0.88)]
        m.tube([(s * ex, y + 0.01, ez) for ex, ez in edge], 0.05, "Coral", stone, sides=8)
        for i in range(10):
            f = i / 9
            k = f * (len(edge) - 1)
            a, b = edge[int(k)], edge[min(int(k) + 1, len(edge) - 1)]
            ex, ez = a[0] + (b[0] - a[0]) * (k - int(k)), a[1] + (b[1] - a[1]) * (k - int(k))
            tipx, tipz = ex + 0.015, z + 0.44 - 0.28 * f
            d = y + 0.05 - 0.005 * i
            shape = [(s * (ex - 0.036), ez), (s * (ex + 0.036), ez), (s * (tipx + 0.036), tipz + 0.08), (s * tipx, tipz), (s * (tipx - 0.038), tipz + 0.08)]
            m.slab_y(shape if s > 0 else shape[::-1], d - 0.028, d + 0.02, "Coral", stone)
            m.tube([(s * ex, d - 0.034, ez - 0.03), (s * tipx, d - 0.034, tipz + 0.04)], 0.007, "Coral", (196, 192, 182), sides=4)
        # two rows of short coverts over their tops
        for row, (drop, length) in enumerate(((0.02, 0.17), (0.18, 0.15))):
            for i in range(6):
                f = i / 5
                ex, ez = 0.18 + 0.27 * f, z + 0.84 + 0.20 * math.sin(f * 2.4) - drop
                m.slab_y([(s * ex - 0.032, ez), (s * ex + 0.032, ez), (s * (ex + 0.012), ez - length)], y - 0.07 + 0.004 * i + 0.012 * row, y - 0.02, "Coral", stone)
    # the draped ribbon along the plinth's face
    m.tube([(-0.46 + 0.92 * i / 24, y - 0.235, z + 0.05 + 0.025 * math.sin(i * math.pi / 6)) for i in range(25)], 0.022, "Coral", stone, sides=6)


def planters(m):
    """The planter walls either side of the doorway, a palm in each, bronze
    tablets on their faces, floodlights in the earth washing the drum."""
    for s in (-1, 1):
        inner, outer = 1.80, 6.20
        a, b = sorted((s * inner, s * outer))
        bx(m, a, b, 8.35, 8.62, LANDING, 2.75, "Stucco", WHITE, 0.32)
        bx(m, a - 0.04, b + 0.04, 8.31, 8.67, 2.75, 2.83, "Stucco", TRIM, 0.45)
        a, b = sorted((s * (outer - 0.27), s * outer))
        bx(m, a, b, 5.2, 8.62, LANDING, 2.75, "Stucco", WHITE, 0.32)
        a, b = sorted((s * inner, s * (inner + 0.25)))
        bx(m, a, b, 6.4, 8.62, LANDING, 2.75, "Stucco", WHITE, 0.32)
        a, b = sorted((s * inner, s * outer))
        bx(m, a, b, 6.3, 8.35, 2.50, 2.60, "Ground", (150, 130, 115), GROUND["mulch"])
        bx(m, a, b, 5.3, 6.3, 2.50, 2.60, "Ground", (150, 130, 115), GROUND["mulch"])
        # The tablet.
        px = s * 3.75
        bx(m, px - 0.19, px + 0.19, 8.62, 8.65, 2.05, 2.58, "Bronze", (220, 208, 186))
        for k in range(6):
            bx(m, px - 0.13, px + 0.13, 8.65, 8.653, 2.14 + 0.065 * k, 2.16 + 0.065 * k, "Bronze", (255, 245, 220))
        # The palm and a low green about its foot.
        adonidia(m, (s * (3.7 if s < 0 else 4.5), -7.7, 2.55), 2.9, seed=3 + s)
        tufts(m, a + 0.3, b - 0.3, -8.25, -7.2, 2.58, 26, seed=11 + s)
        for x in (s * 2.6, s * 5.0):
            m.tube([(x, -8.05, 2.55), (x, -8.0, 2.74)], 0.07, "Paint", (40, 40, 40), 0.5, sides=8)
            m.tube([(x, -8.0, 2.74), (x, -7.99, 2.76)], 0.055, "Neon", LAMP, 0.5, sides=8)
            m.light(kind="point", at=[x, -7.75, 3.1], colour=list(WARM), lumens=55, reach=4.5)
    # The drum's wash from the floodlights.
    for s in (-1, 1):
        m.light(kind="rect", at=[s * 2.5, -8.0, 3.0], aim=[s * 0.15, 0.45, 1], width=2.0, height=0.2, colour=list(LAMP), lumens=230, reach=10.0, barn=0.0)


def tufts(m, x0, x1, y0, y1, z, n, seed=0):
    rng = np.random.default_rng(seed + 100)
    for _ in range(n):
        c = np.array((rng.uniform(x0, x1), rng.uniform(y0, y1), z))
        for k in range(9):
            a = rng.uniform(0, 2 * math.pi)
            h, out = rng.uniform(0.14, 0.34), rng.uniform(0.04, 0.2)
            tip = c + np.array((math.cos(a) * out, math.sin(a) * out, h))
            side = np.array((-math.sin(a), math.cos(a), 0)) * 0.018
            green = (rng.integers(46, 86), rng.integers(98, 134), rng.integers(30, 56))
            m.tri(c - side, c + side, tip, "Leaf", green, 1.0)


def frond(m, base, bearing, length, rise, droop, width, colour, seed, leaflets=22):
    """A feather palm's frond: a curved rib with leaflets hanging either side."""
    rng = np.random.default_rng(seed)
    a = math.radians(bearing)
    d = np.array((math.cos(a), math.sin(a), 0.0))
    side = np.array((-d[1], d[0], 0.0))
    pts = []
    for i in range(leaflets + 1):
        t = i / leaflets
        pts.append(np.array(base) + d * length * t + np.array((0, 0, rise * t - droop * t * t)))
    m.tube(pts[::3] + [pts[-1]], 0.016, "Leaf", (130, 140, 60), 1.0, sides=4, caps=False)
    for i in range(2, leaflets + 1):
        t = i / leaflets
        p, q = pts[i - 1], pts[i]
        along = unit(q - p)
        w = width * math.sin(math.pi * min(0.12 + 0.86 * t, 0.98))
        for s in (-1, 1):
            tip = p + side * s * w + along * w * 0.9 + np.array((0, 0, -w * (0.45 + 0.4 * rng.random())))
            shade = 0.85 + 0.3 * rng.random()
            c = tuple(min(255, int(v * shade)) for v in colour)
            m.tri(p, q, tip, "Leaf", c, 1.0)


def adonidia(m, at, trunk, seed=0):
    """A small Christmas palm: a smooth ringed trunk, a green crownshaft, arching fronds."""
    x, y, z = at
    rng = np.random.default_rng(seed)
    m.tube([(x, y, z), (x + 0.03, y, z + trunk * 0.5), (x, y, z + trunk)], 0.085, "Stucco", (158, 146, 128), 0.9, sides=9)
    for h in np.arange(0.12, trunk, 0.16):
        m.tube([(x + 0.093 * math.cos(a), y + 0.093 * math.sin(a), z + h) for a in np.linspace(0, 2 * math.pi, 12)], 0.009, "Stucco", (112, 104, 92), 0.9, sides=4, caps=False)
    m.tube([(x, y, z + trunk), (x, y, z + trunk + 0.55)], 0.075, "Leaf", (120, 150, 60), 1.0, sides=8)
    for k in range(15):
        frond(m, (x, y, z + trunk + 0.52), 24.5 * k + rng.uniform(-9, 9), rng.uniform(1.8, 2.45), rng.uniform(0.7, 1.7),
              rng.uniform(1.4, 2.1), 0.46, (88, 134, 46), seed * 31 + k, leaflets=22)


def sabal(m, at, trunk, seed=0):
    """A cabbage palm, as along the arcade: rough trunk, a round head of fan leaves."""
    x, y, z = at
    rng = np.random.default_rng(seed)
    m.tube([(x, y, z), (x + 0.08, y + 0.04, z + trunk * 0.6), (x, y, z + trunk)], 0.17, "Coral", (176, 150, 120), sides=10)
    for h in np.arange(trunk - 1.2, trunk, 0.14):
        for k in range(7):
            a = k * 0.9 + h * 7
            m.tube([(x + 0.16 * math.cos(a), y + 0.16 * math.sin(a), z + h), (x + 0.30 * math.cos(a), y + 0.30 * math.sin(a), z + h + 0.20)], 0.022, "Coral", (170, 138, 100), sides=4)
    head = np.array((x, y, z + trunk + 0.35))
    for k in range(54):
        el = rng.uniform(-0.75, 1.25)
        az = k * 2.39996 + rng.uniform(-0.2, 0.2)
        d = np.array((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
        c = head + d * rng.uniform(0.55, 1.15)
        dead = el < -0.45 and rng.random() < 0.7
        colour = (170, 140, 88) if dead else (int(rng.uniform(82, 112)), int(rng.uniform(122, 148)), int(rng.uniform(52, 70)))
        m.tube([tuple(head), tuple(c)], 0.018, "Leaf", (128, 128, 66), 1.0, sides=4, caps=False)
        side = unit(np.cross(d, (0, 0, 1.0)))
        up = unit(np.cross(side, d))
        for j in range(13):
            f = math.radians(-105 + 210 * j / 12)
            tip = c + (d * math.cos(f) + side * math.sin(f)) * rng.uniform(0.65, 0.85) + up * (0.14 * math.cos(f * 2)) + np.array((0, 0, -0.22 - 0.1 * rng.random()))
            w = unit(np.cross(up, tip - c)) * 0.05
            m.tri(c - w, c + w, tip, "Leaf", colour, 1.0)


# --- The steps and the plaza (metres from the drum's centre) ----------------------------
STEP_IN, TREAD = 10.10, 0.34
STEPS_FROM, STEPS_TO = 63.0, 180.0


def steps(m):
    """The curved flight of pink marble round the corner: a landing, six risers."""
    rise = LANDING / RISERS
    m.prism(sector(R - 0.2, STEP_IN, STEPS_FROM, STEPS_TO), 0.0, LANDING, "Marble", (246, 236, 232), 0.4, smooth=20)
    for k in range(1, RISERS):
        z = LANDING - rise * k
        r0, r1 = STEP_IN + TREAD * (k - 1), STEP_IN + TREAD * k
        m.prism(sector(r0, r1, STEPS_FROM, STEPS_TO), 0.0, z, "Marble", STONE, 0.4, smooth=20)
    # Each tread's nosing, and the joints between the slabs.
    for k in range(RISERS):
        r = STEP_IN + TREAD * k
        z = LANDING - rise * k
        m.prism(sector(r - 0.015, r + 0.022, STEPS_FROM, STEPS_TO), z - 0.035, z + 0.004, "Marble", (255, 248, 244), 0.3, smooth=20)
        r0 = STEP_IN + TREAD * (k - 1) if k else R
        for b in np.arange(STEPS_FROM + 3 + 4.7 * (k % 2), STEPS_TO, 9.4):
            m.tube([polar(r0, b, z + 0.006), polar(r + 0.023, b, z + 0.006), polar(r + 0.023, b, z - rise + 0.01)], 0.006, "Paint", (112, 84, 74), 0.8, sides=4)
    # A ring let into the landing in darker stone, following the drum.
    m.prism(sector(9.35, 9.75, STEPS_FROM + 2, STEPS_TO - 2), LANDING, LANDING + 0.004, "Marble", (196, 160, 150), 0.4, smooth=20)
    handrail(m, AXIS + 12)


def handrail(m, b):
    rise = LANDING / RISERS
    r0, r1 = STEP_IN - 0.45, STEP_IN + TREAD * (RISERS - 1) + 0.30
    top = [polar(r0, b, LANDING + 0.95), polar(STEP_IN, b, LANDING + 0.95), polar(r1, b, rise + 0.95)]
    m.tube(top, 0.028, "Paint", IRON, 0.35, sides=8)
    m.tube([(x, y, z - 0.72) for x, y, z in top], 0.014, "Paint", IRON, 0.35, sides=6)
    for r in np.linspace(r0, r1, 14):
        floor = LANDING if r <= STEP_IN else max(0.0, LANDING - rise * math.ceil((r - STEP_IN) / TREAD))
        rail = LANDING + 0.95 if r <= STEP_IN else LANDING + 0.95 - (LANDING - rise) * (r - STEP_IN) / (r1 - STEP_IN)
        m.tube([polar(r, b, floor), polar(r, b, rail)], 0.011 if r not in (r0, r1) else 0.028, "Paint", IRON, 0.35, sides=6)


def x_rail(m, a, b, z_a, z_b, height=1.0, bay=1.15):
    """The iron railing with crossed braces and a boss where they meet, from a to b
    (plan points), its foot rising from z_a to z_b."""
    a, b = np.array(a, float), np.array(b, float)
    n = max(1, int(round(np.linalg.norm(b - a) / bay)))
    at = lambda t, h: tuple(np.append(a + (b - a) * t, z_a + (z_b - z_a) * t + h))
    for h, r in ((height, 0.026), (height - 0.09, 0.014), (0.10, 0.018)):
        m.tube([at(0, h), at(1, h)], r, "Paint", IRON, 0.35, sides=6)
    for i in range(n + 1):
        m.tube([at(i / n, 0), at(i / n, height + 0.04)], 0.028, "Paint", IRON, 0.35, sides=6)
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        m.tube([at(t0, 0.10), at(t1, height - 0.09)], 0.012, "Paint", IRON, 0.35, sides=4)
        m.tube([at(t0, height - 0.09), at(t1, 0.10)], 0.012, "Paint", IRON, 0.35, sides=4)
        tm = (t0 + t1) / 2
        mid = np.array(at(tm, (height + 0.01) / 2))
        m.tube([tuple(mid - (0, 0, 0.055)), tuple(mid + (0, 0, 0.055))], 0.045, "Paint", IRON, 0.35, sides=8)


def ramp(m):
    """The ramp along the south wing: a marble-faced walk rising east to the
    landing, railed both sides."""
    y0, y1 = SOUTH - 1.85, SOUTH
    xa, xm, xb = -17.2, -9.0, -0.08
    za, zm = 0.10, LANDING
    m.slab_y([(xa, 0.0), (xm, 0.0), (xm, zm), (xa, za)], y0, y1, "Marble", STONE, 0.4)
    m.box((xm, y0, 0.0), (xb, y1, zm), "Marble", STONE, 0.4)
    # its coping
    m.tube([(xa, y0, za), (xm, y0, zm), (xb, y0, zm)], 0.05, "Marble", (255, 246, 240), 0.3, sides=4)
    for x in np.arange(xa + 0.7, xb, 1.5):
        h = za + (zm - za) * min(1.0, (x - xa) / (xm - xa))
        m.box((x, y0 - 0.006, 0.0), (x + 0.012, y0, h), "Paint", (120, 90, 78), 0.8)
    for y in (y0 + 0.10, y1 - 0.10):
        x_rail(m, (xa, y), (xm, y), za, zm)
        x_rail(m, (xm, y), (xb - 1.6 if y < y0 + 0.5 else xb, y), zm, zm)
    m.light(kind="point", at=[-4.5, SOUTH - 0.9, 1.6], colour=list(WARM), lumens=80, reach=3.5)
    m.light(kind="point", at=[-12.5, SOUTH - 0.9, 1.5], colour=list(WARM), lumens=80, reach=3.5)


# --- The wings ---------------------------------------------------------------------------
def coping(m, x0, y0, x1, y1):
    """The weathered coral coping along a wall's top (a box in plan)."""
    m.box((x0, y0, WING - 0.30), (x1, y1, WING - 0.22), "Coral", STONE_DARK)
    m.box((x0 - 0.05, y0 - 0.05, WING - 0.22), (x1 + 0.05, y1 + 0.05, WING), "Coral", STONE)


def south_window(m, cx):
    """A tall steel casement in a coral stone frame, its stone apron below."""
    y = SOUTH
    x0, x1 = cx - 0.685, cx + 0.685
    for a, b in ((x0, x0 + 0.135), (x1 - 0.135, x1)):
        m.box((a, y - 0.075, 2.44), (b, y + 0.02, 5.96), "Coral", STONE)
    m.box((x0 + 0.135, y - 0.075, 5.83), (x1 - 0.135, y + 0.02, 5.96), "Coral", STONE)
    m.box((x0 - 0.03, y - 0.12, 2.44), (x1 + 0.03, y + 0.02, 2.55), "Coral", STONE)
    m.box((x0, y - 0.04, 1.55), (x1, y + 0.02, 2.44), "Coral", (240, 236, 228))
    m.box((x0 + 0.14, y - 0.055, 1.66), (x1 - 0.14, y - 0.04, 2.33), "Coral", STONE_DARK)
    # the reveal
    for a, b in ((x0 + 0.135, x0 + 0.145), (x1 - 0.145, x1 - 0.135)):
        m.box((a, y + 0.02, 2.55), (b, y + 0.16, 5.83), "Coral", STONE_DARK)
    g0, g1 = x0 + 0.145, x1 - 0.145
    rows, cols = 7, 3
    rng = np.random.default_rng(int(abs(cx) * 100))
    lit = 0.10 if abs(cx) in (12.04, 6.64) else 0.15      # two offices still lit
    m.quad((g0, y + 0.13, 2.55), (g1, y + 0.13, 2.55), (g1, y + 0.13, 5.83), (g0, y + 0.13, 5.83), "Casement", GLASS, lit)
    for i in range(cols + 1):
        x = g0 + (g1 - g0) * i / cols
        t = 0.028 if i in (0, cols) else 0.016
        m.box((x - t, y + 0.095, 2.55), (x + t, y + 0.13, 5.83), "Paint", FRAME, 0.35)
    for j in range(rows + 1):
        z = 2.55 + (5.83 - 2.55) * j / rows
        t = 0.028 if j in (0, rows) else 0.013
        m.box((g0, y + 0.10, z - t), (g1, y + 0.13, z + t), "Paint", FRAME, 0.35)


def south_wing(m):
    holes = [[(c - 0.55, 2.55), (c - 0.55, 5.83), (c + 0.55, 5.83), (c + 0.55, 2.55)] for c in WINDOWS]
    m.slab_y([(WEST, 0), (-0.08, 0), (-0.08, WING - 0.3), (WEST, WING - 0.3)], SOUTH, SOUTH + 0.30, "Stucco", WHITE, 0.3, holes=holes)
    for c in WINDOWS:
        south_window(m, c)
    # the base course, between the aprons, and the grimy foot
    x = WEST
    for c in WINDOWS + (None,):
        end = -0.08 if c is None else c - 0.70
        m.box((x, SOUTH - 0.045, 1.49), (end, SOUTH, 1.57), "Stucco", TRIM, 0.45)
        x = None if c is None else c + 0.70
    m.box((WEST, SOUTH - 0.02, 0.0), (-0.08, SOUTH, 0.45), "Stucco", (206, 200, 188), 0.75)
    # the little vent's six squares by the corner
    for i in range(2):
        for j in range(3):
            x, z = -1.95 + 0.17 * i, 2.72 + 0.20 * j
            m.box((x, SOUTH - 0.012, z), (x + 0.11, SOUTH, z + 0.11), "Stucco", TRIM, 0.3)
            m.box((x + 0.022, SOUTH - 0.016, z + 0.022), (x + 0.088, SOUTH - 0.012, z + 0.088), "Paint", (60, 62, 64), 0.7)
    coping(m, WEST - 0.04, SOUTH - 0.08, -0.04, SOUTH + 0.34)
    # the east end, facing the steps, with its small door
    m.slab_x([(SOUTH + 0.30, 0), (-6.6, 0), (-6.6, WING - 0.3), (SOUTH + 0.30, WING - 0.3)], -0.38, -0.08, "Stucco", WHITE, 0.3)
    coping(m, -0.42, SOUTH + 0.30, -0.02, -6.4)
    m.box((-0.08, -10.02, LANDING), (-0.04, -8.98, 3.22), "Stucco", TRIM, 0.3)
    m.box((-0.04, -9.93, LANDING), (-0.015, -9.07, 3.13), "Paint", (222, 219, 208), 0.45)
    m.tube([(-0.015, -9.20, 2.08), (0.04, -9.20, 2.08)], 0.028, "Bronze", BRONZE, sides=8)
    # the west end
    m.box((WEST, SOUTH + 0.30, 0), (WEST + 0.3, 10.0, WING - 0.3), "Stucco", WHITE, 0.4)
    coping(m, WEST - 0.04, SOUTH + 0.34, WEST + 0.34, 10.0)
    # floodlights in the ground before the windows' piers
    for c in (-13.41, -10.70, -8.0, -5.30):
        m.box((c - 0.12, SOUTH - 2.35, 0.0), (c + 0.12, SOUTH - 2.15, 0.10), "Paint", (40, 40, 40), 0.5)
        m.light(kind="rect", at=[c, SOUTH - 1.9, 1.45], aim=[0, 0.4, 1], width=0.3, height=0.2, colour=list(LAMP), lumens=115, reach=7.5, barn=0.0)


def gate(m, x, y0, y1, z0, z1, face):
    """An iron lattice gate in an opening on a wall running north-south (at x,
    face +1 looks east)."""
    step = 0.19
    w, h = y1 - y0, z1 - z0
    for k in np.arange(-h, w + step, step):
        for slope in (1, -1):
            # a diagonal across the opening, clipped to it
            t0, t1 = max(0.0, -k), min(h, w - k)
            if t1 - t0 < 0.05:
                continue
            ya, yb = y0 + k + t0, y0 + k + t1
            za, zb = (z0 + t0, z0 + t1) if slope > 0 else (z1 - t0, z1 - t1)
            m.tube([(x, ya, za), (x, yb, zb)], 0.009, "Paint", IRON, 0.35, sides=4, caps=False)
    for yy in np.linspace(y0, y1, 5):
        m.tube([(x + 0.012 * face, yy, z0), (x + 0.012 * face, yy, z1)], 0.016, "Paint", IRON, 0.35, sides=4)
    for z in (z0, z0 + 0.9, z1 - 0.55, z1):
        m.tube([(x + 0.012 * face, y0, z), (x + 0.012 * face, y1, z)], 0.022, "Paint", IRON, 0.35, sides=4)


def east_wing(m):
    """The tall wall up Washington Avenue and the drum's right shoulder."""
    m.box((6.6, 1.15, 0), (EAST, 1.45, WING - 0.3), "Stucco", WHITE, 0.3)
    coping(m, 6.6, 1.11, EAST + 0.04, 1.49)
    m.box((EAST - 0.3, 1.45, 0), (EAST, NORTH, WING - 0.3), "Stucco", WHITE, 0.35)
    coping(m, EAST - 0.34, 1.49, EAST + 0.04, NORTH)


def arcade(m):
    """Along Washington Avenue: a walk under a lean-to of blue-green tile, six
    tall openings with iron gates, a dentil course over them; at its south end
    a stone-framed door and a lantern."""
    x0, x1, y0, y1 = ARCADE
    top, eave, ridge = 4.45, 4.95, 6.20
    centres = [8.9 + 3.75 * k for k in range(6)]
    holes = [[(c - 1.07, ARCADE_FLOOR), (c - 1.07, 4.35), (c + 1.07, 4.35), (c + 1.07, ARCADE_FLOOR)] for c in centres]
    m.slab_x([(y0, 0), (y1, 0), (y1, eave - 0.2), (y0, eave - 0.2)], x1 - 0.35, x1, "Stucco", WHITE, 0.32, holes=holes)
    m.box((x0, y0, 0), (x1 - 0.35, y1, ARCADE_FLOOR), "Marble", (222, 212, 204), 0.5, skip=("-z",))
    for c in centres:
        # the wall behind, the gate in the opening, the sill
        m.box((x1 - 1.35, c - 1.3, ARCADE_FLOOR), (x1 - 1.30, c + 1.3, 4.6), "Stucco", (150, 138, 120), 0.6)
        m.box((x1 - 1.30, c - 0.62, ARCADE_FLOOR), (x1 - 1.28, c + 0.62, 3.3), "Casement", GLASS, 0.10)
        for yy in (c - 1.18, c + 1.13):
            m.box((x1 - 1.30, yy, ARCADE_FLOOR), (x1 - 0.35, yy + 0.05, 4.55), "Stucco", WHITE, 0.5)
        gate(m, x1 - 0.20, c - 1.07, c + 1.07, ARCADE_FLOOR, 4.35, 1)
        m.box((x1 - 0.1, c - 1.10, 4.35), (x1 + 0.05, c + 1.10, 4.43), "Stucco", TRIM, 0.3)
        # its dentils
        for yy in np.arange(c - 0.98, c + 0.99, 0.28):
            m.box((x1, yy - 0.07, 4.52), (x1 + 0.06, yy + 0.07, 4.66), "Coral", STONE_DARK)
        m.light(kind="point", at=[x1 - 0.8, c, 4.1], colour=list(WARM), lumens=170, reach=4.0)
    # the cornice and the tile roof
    m.box((x1 - 0.2, y0 - 0.05, eave - 0.2), (x1 + 0.12, y1, eave - 0.06), "Coral", STONE)
    m.box((x1 - 0.2, y0 - 0.08, eave - 0.06), (x1 + 0.20, y1, eave + 0.02), "Coral", STONE_DARK)
    slope = math.hypot(x1 + 0.22 - x0, ridge - eave)
    a, b = (x1 + 0.22, y0 - 0.1, eave + 0.02), (x1 + 0.22, y1, eave + 0.02)
    c, d = (x0, y1, ridge), (x0, y0 - 0.1, ridge)
    uv = [(a[1], slope), (b[1], slope), (c[1], 0), (d[1], 0)]
    m.tri(a, b, c, "Tile", STONE, 1.0, uv=[uv[0], uv[1], uv[2]])
    m.tri(a, c, d, "Tile", STONE, 1.0, uv=[uv[0], uv[2], uv[3]])
    m.tube([(x1 + 0.22, y0 - 0.1, eave + 0.04), (x1 + 0.22, y1, eave + 0.04)], 0.05, "Tile", (190, 225, 215), sides=8)
    m.tube([(x0 + 0.04, y0 - 0.1, ridge + 0.02), (x0 + 0.04, y1, ridge + 0.02)], 0.07, "Tile", (190, 225, 215), sides=8)
    # the south end: the wall up to the slope, its raking tile edge, the door and lantern
    holes = [[(9.62, 1.07), (9.62, 3.35), (10.48, 3.35), (10.48, 1.07)]]
    m.slab_y([(x0, 0), (x1, 0), (x1, eave), (x0, ridge - 0.02)], y0, y0 + 0.30, "Stucco", WHITE, 0.3, holes=holes)
    m.tube([(x0, y0 - 0.08, ridge + 0.03), (x1 + 0.22, y0 - 0.08, eave + 0.05)], 0.08, "Tile", (190, 225, 215), sides=8)
    m.tube([(x0, y0 - 0.02, ridge - 0.14), (x1 + 0.1, y0 - 0.02, eave - 0.12)], 0.06, "Coral", STONE, sides=6)
    for a, b in ((9.44, 9.62), (10.48, 10.66)):
        m.box((a, y0 - 0.05, 1.07), (b, y0 + 0.02, 3.35), "Coral", STONE)
    m.box((9.44, y0 - 0.05, 3.35), (10.66, y0 + 0.02, 3.55), "Coral", STONE)
    m.box((9.62, y0 + 0.24, 1.07), (10.48, y0 + 0.28, 3.35), "Paint", (26, 26, 28), 0.6)
    for x in np.arange(9.66, 10.47, 0.10):
        m.tube([(x, y0 + 0.08, 1.07), (x, y0 + 0.08, 3.35)], 0.009, "Paint", IRON, 0.35, sides=4)
    for z in (1.12, 2.15, 2.35, 3.30):
        m.tube([(9.62, y0 + 0.08, z), (10.48, y0 + 0.08, z)], 0.016, "Paint", IRON, 0.35, sides=4)
    for z in np.arange(1.3, 3.2, 0.24):
        m.tube([(9.62, y0 + 0.08, z), (10.05, y0 + 0.08, z + 0.2), (10.48, y0 + 0.08, z)], 0.007, "Paint", IRON, 0.35, sides=4)
    lantern_lamp(m, (11.02, y0 - 0.20, 3.80))
    # the landing before that door
    m.box((EAST, 4.3, 0), (x1 + 0.1, y0, LANDING), "Marble", (240, 232, 226), 0.4, skip=("-z",))
    # five steps down along the front, and a low rail
    rise = ARCADE_FLOOR / 5
    for k in range(5):
        m.box((x1 + 0.30 * k, y0, 0.0), (x1 + 0.30 * (k + 1), y1, ARCADE_FLOOR - rise * k), "Marble", STONE, 0.45, skip=("-z",))
    for c in [y0 + 0.1] + [c + 1.87 for c in centres[:-1]]:
        m.tube([(x1 + 0.12, c, ARCADE_FLOOR + 0.92), (x1 + 1.35, c, 0.92)], 0.024, "Paint", IRON, 0.35, sides=8)
        for x, z in ((x1 + 0.12, ARCADE_FLOOR), (x1 + 1.35, 0.0)):
            m.tube([(x, c, z), (x, c, z + 0.92)], 0.024, "Paint", IRON, 0.35, sides=8)


def lantern_lamp(m, at):
    """A black iron wall lantern with a glass body."""
    x, y, z = at
    m.tube([(x, y + 0.20, z + 0.34), (x, y + 0.04, z + 0.46), (x, y, z + 0.34)], 0.014, "Paint", IRON, 0.35, sides=5)
    loft(m, [((x, y, z - 0.16), 0.06, 0.06), ((x, y, z + 0.18), 0.115, 0.115)], "Neon", (255, 206, 140), 0.5, sides=6)
    loft(m, [((x, y, z + 0.18), 0.15, 0.15), ((x, y, z + 0.32), 0.03, 0.03)], "Paint", IRON, 0.35, sides=6)
    loft(m, [((x, y, z - 0.24), 0.02, 0.02), ((x, y, z - 0.16), 0.075, 0.075)], "Paint", IRON, 0.35, sides=6)
    for k in range(6):
        a = math.radians(60 * k)
        m.tube([(x + 0.062 * math.cos(a), y + 0.062 * math.sin(a), z - 0.16), (x + 0.118 * math.cos(a), y + 0.118 * math.sin(a), z + 0.18)], 0.010, "Paint", IRON, 0.35, sides=4)
    m.light(kind="point", at=[x, y - 0.3, z], colour=list(WARM), lumens=220, reach=5.0)


def pavilion(m):
    """The gabled north end by the arcade, tile-roofed, two windows to the avenue."""
    x0, x1, y0, y1 = 11.2, 16.4, NORTH, 40.4
    eave, ridge, ym = 5.25, 6.85, (y0 + y1) / 2
    holes = [[(c - 0.55, 1.9), (c - 0.55, 4.1), (c + 0.55, 4.1), (c + 0.55, 1.9)] for c in (ym - 2.0, ym + 2.0)]
    m.slab_x([(y0, 0), (y1, 0), (y1, eave), (ym, ridge), (y0, eave)], x1 - 0.3, x1, "Stucco", WHITE, 0.32, holes=holes)
    for c in (ym - 2.0, ym + 2.0):
        for a, b in ((c - 0.68, c - 0.55), (c + 0.55, c + 0.68)):
            m.box((x1 - 0.02, a, 1.9), (x1 + 0.06, b, 4.1), "Coral", STONE)
        m.box((x1 - 0.02, c - 0.68, 4.1), (x1 + 0.06, c + 0.68, 4.26), "Coral", STONE)
        m.box((x1 - 0.02, c - 0.72, 1.74), (x1 + 0.10, c + 0.72, 1.9), "Coral", STONE)
        m.box((x1 - 0.20, c - 0.55, 1.9), (x1 - 0.18, c + 0.55, 4.1), "Casement", GLASS, 0.20)
        for yy in (c - 0.55, c, c + 0.55):
            m.box((x1 - 0.18, yy - 0.025, 1.9), (x1 - 0.14, yy + 0.025, 4.1), "Paint", FRAME, 0.35)
        for z in (1.9, 2.45, 3.0, 3.55, 4.1):
            m.box((x1 - 0.18, c - 0.55, z - 0.018), (x1 - 0.14, c + 0.55, z + 0.018), "Paint", FRAME, 0.35)
    m.box((x0, y0, 0), (x1 - 0.3, y0 + 0.3, eave), "Stucco", WHITE, 0.35)
    m.box((x0, y1 - 0.3, 0), (x1 - 0.3, y1, eave), "Stucco", WHITE, 0.4)
    for ya, yb in ((y0 - 0.3, ym), (y1 + 0.3, ym)):
        za = eave - 0.3 * (ridge - eave) / (ym - y0) + 0.04
        a, b, c, d = (x0, ya, za), (x1 + 0.3, ya, za), (x1 + 0.3, yb, ridge + 0.06), (x0, yb, ridge + 0.06)
        slope = math.hypot(yb - ya, ridge - za)
        uv = [(x0, slope), (x1 + 0.3, slope), (x1 + 0.3, 0), (x0, 0)]
        quad = [a, b, c, d] if ya < yb else [b, a, d, c]
        uvs = uv if ya < yb else [uv[1], uv[0], uv[3], uv[2]]
        m.tri(quad[0], quad[1], quad[2], "Tile", STONE, 1.0, uv=uvs[:3])
        m.tri(quad[0], quad[2], quad[3], "Tile", STONE, 1.0, uv=[uvs[0], uvs[2], uvs[3]])
        m.tube([(x1 + 0.3, ya, za + 0.02), (x1 + 0.3, yb, ridge + 0.08)], 0.07, "Tile", (190, 225, 215), sides=8)
    m.tube([(x0, ym, ridge + 0.09), (x1 + 0.32, ym, ridge + 0.09)], 0.09, "Tile", (190, 225, 215), sides=8)


def back(m):
    """The rear: the workroom's walls, the flat roofs and their plant."""
    for x0, y0, x1, y1, h in ((-19.6, 10.0, -19.3, 28.5, WING - 0.3), (-19.3, 28.2, -9.4, 28.5, WING - 0.3),
                              (-9.7, 28.5, -9.4, 39.7, WING - 0.3), (-9.4, 39.4, 11.2, 39.7, WING - 0.3),
                              (10.9, NORTH, 11.2, 39.4, WING - 0.3), (8.2, NORTH, 10.9, NORTH + 0.3, WING - 0.3),
                              (WEST, 9.7, -19.3, 10.0, WING - 0.3)):
        m.box((x0, y0, 0), (x1, y1, h), "Stucco", WHITE, 0.45)
        coping(m, x0 - 0.02, y0 - 0.02, x1 + 0.02, y1 + 0.02)
    # the flat roof (inside the parapet), around the drum
    deck = (176, 176, 172)
    for x0, y0, x1, y1 in ((WEST + 0.3, SOUTH + 0.3, -0.38, 10.0), (-19.3, 10.0, -0.38, 28.2), (-0.38, 1.45, 7.9, 28.2),
                           (-9.4, 28.2, 10.9, 39.4)):
        m.box((x0, y0, 7.30), (x1, y1, 7.45), "Ground", deck, GROUND["concrete"])
    # the west annex
    for x0, y0, x1, y1 in ((-32.9, 10.0, -19.6, 28.5),):
        m.box((x0, y0, 0), (x1, y1, 5.5), "Stucco", WHITE, 0.55, skip=("-z", "+z"))
        m.box((x0, y0, 5.3), (x1, y1, 5.4), "Ground", deck, GROUND["concrete"])
        m.box((x0 - 0.05, y0 - 0.05, 5.5), (x1, y0 + 0.25, 5.65), "Coral", STONE_DARK)
    # skylights and air handlers, as the aerial shows
    for x0, y0, x1, y1, h in ((-5.5, 8.0, -0.5, 11.0, 0.35), (-5.5, 13.5, -0.5, 16.5, 0.35), (1.0, 13.0, 6.5, 16.0, 0.35),
                              (1.0, 19.5, 6.5, 23.0, 0.35), (-12, 12, -10.4, 13.8, 1.0), (-12, 15, -10.4, 16.8, 1.0),
                              (-1, 33, 0.6, 35, 0.9)):
        m.box((x0, y0, 7.45), (x1, y1, 7.45 + h), "Paint", (190, 192, 190), 0.6)


# --- The ground, the street's furniture, planting -----------------------------------------
def ground(m):
    """The corner's paving: the coral flagstone round the foot of the steps,
    the red walks, the lawns."""
    for x0, y0, x1, y1 in ((-34.0, -17.0, 24.0, SOUTH), (-34.0, SOUTH, -19.6, 28.5), (ARCADE[1], SOUTH, 24.0, 42.0), (-0.08, SOUTH, ARCADE[1], 6.3)):
        m.box((x0, y0, -0.3), (x1, y1, 0.015), "Ground", (255, 196, 172), GROUND["pavers"], skip=("-z",))
    foot = STEP_IN + TREAD * (RISERS - 1)
    m.prism(sector(foot, foot + 2.1, 56, 183), 0.0, 0.03, "Ground", (236, 166, 120), GROUND["flagstone"], bottom=False)
    m.prism(sector(foot + 2.1, foot + 2.3, 56, 183), 0.0, 0.035, "Marble", (236, 224, 218), 0.5, bottom=False)
    # lawns with their kerbs
    lawns = [sector(15.0, 19.6, 98, 118), sector(15.0, 19.6, 138, 158),
             [(14.0, 6.0), (20.0, 6.0), (20.0, 26.0), (14.0, 26.0)],
             [(-30.0, -15.6), (-19.0, -15.6), (-19.0, -11.6), (-30.0, -11.6)],
             [(-16.5, -15.6), (-2.5, -15.6), (-2.5, -13.6), (-16.5, -13.6)]]
    for poly in lawns:
        m.prism(poly, 0.0, 0.06, "Ground", (255, 255, 255), GROUND["lawn"], bottom=False)
        pts = [(x, y, 0.06) for x, y in poly]
        m.tube(pts + [pts[0]], 0.05, "Ground", (210, 204, 192), GROUND["concrete"], sides=4)
        grass(m, poly)
    # green mounds at the lawns' edges
    for x, y, r in ((-17.8, -13.0, 0.8), (-18.6, -12.6, 0.6), (15.5, 7.0, 0.7)):
        tufts(m, x - r, x + r, y - r, y + r, 0.05, int(r * 60), seed=int(abs(x * 7)))


def grass(m, poly, density=3.0):
    """Short blades over a lawn, so it is grass from close by."""
    P = np.array(poly, float)
    x0, y0 = P.min(0)
    x1, y1 = P.max(0)
    rng = np.random.default_rng(int(abs(x0 * 13 + y0 * 7)) + 1)

    def inside(x, y):
        hit = False
        for (ax, ay), (bx_, by) in zip(poly, poly[1:] + poly[:1]):
            if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx_ - ax):
                hit = not hit
        return hit

    for _ in range(int((x1 - x0) * (y1 - y0) * density * 3)):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if not inside(x, y):
            continue
        for k in range(5):
            a = rng.uniform(0, 2 * math.pi)
            dx, dy = math.cos(a) * 0.05, math.sin(a) * 0.05
            px, py = x + rng.uniform(-0.1, 0.1), y + rng.uniform(-0.1, 0.1)
            green = (int(rng.uniform(70, 116)), int(rng.uniform(120, 158)), int(rng.uniform(40, 60)))
            m.tri((px - dy * 0.14, py + dx * 0.14, 0.055), (px + dy * 0.14, py - dx * 0.14, 0.055),
                  (px + dx, py + dy, 0.055 + rng.uniform(0.06, 0.11)), "Leaf", green, 1.0)


def flagpole(m, x=-0.9, y=-13.6):
    """The white pole by 13th Street: the flag and the POW/MIA flag under it."""
    m.tube([(x, y, 0.0), (x, y, 0.35)], 0.30, "Bronze", BRONZE, sides=16)
    loft(m, [((x, y, 0.35), 0.24, 0.24), ((x, y, 0.55), 0.16, 0.16), ((x, y, 1.15), 0.135, 0.135)], "Bronze", BRONZE, sides=16)
    m.tube([(x, y, 1.1), (x, y, 7.0)], 0.10, "Paint", POLE, 0.25, sides=12)
    m.tube([(x, y, 7.0), (x, y, 13.0)], 0.08, "Paint", POLE, 0.25, sides=12)
    m.tube([(x, y, 13.0), (x, y, 18.4)], 0.055, "Paint", POLE, 0.25, sides=10)
    loft(m, [((x, y, 18.40), 0.04, 0.04), ((x, y, 18.50), 0.115, 0.115), ((x, y, 18.60), 0.04, 0.04)], "Paint", (230, 190, 90), 0.2)
    m.tube([(x + 0.11, y, 1.4), (x + 0.11, y, 18.3)], 0.006, "Paint", (200, 200, 196), 0.6, sides=4)

    def cloth(z0, z1, length, colour_at, cols=24, rows=13):
        def P(i, j):
            s, t = i / cols, j / rows
            wave = math.sin(s * 9.0 + t * 1.5) * 0.11 * s
            return (x + 0.06 + length * s * 0.97, y + wave + length * s * 0.22, z1 - (z1 - z0) * t - 0.42 * s * s * (z1 - z0))
        for i in range(cols):
            for j in range(rows):
                c = colour_at((i + 0.5) / cols, (j + 0.5) / rows)
                m.quad(P(i, j), P(i, j + 1), P(i + 1, j + 1), P(i + 1, j), "Fabric", c, 0.9)

    def stars(s, t):
        if s < 0.42 and t < 7 / 13:
            return (236, 236, 240) if (int(s * 48) + int(t * 26)) % 4 == 0 and int(t * 26) % 2 == 0 else (32, 44, 100)
        return (178, 30, 44) if int(t * 13) % 2 == 0 else (240, 238, 232)
    cloth(16.75, 18.15, 2.3, stars, 48, 26)

    def pow_mia(s, t):
        d = math.hypot((s - 0.5) * 1.5, t - 0.5)
        return (228, 228, 224) if 0.16 < d < 0.30 or (abs(s - 0.5) < 0.04 and 0.3 < t < 0.55) else (20, 20, 22)
    cloth(15.35, 16.35, 1.65, pow_mia, 30, 18)
    m.light(kind="point", at=[x + 0.6, y - 0.4, 16.0], colour=list(LAMP), lumens=260, reach=6.0)


def mailbox(m, x, y):
    """A blue collection box on the avenue's walk, facing the street (east)."""
    blue = (16, 52, 122)
    for dx in (-0.28, 0.26):
        for dy in (-0.30, 0.28):
            m.box((x + dx, y + dy, 0.0), (x + dx + 0.06, y + dy + 0.05, 0.28), "Paint", blue, 0.35)
    profile = [(y - 0.34, 0.26), (y + 0.34, 0.26), (y + 0.34, 1.05)] + [(y + 0.34 * math.cos(a), 1.05 + 0.26 * math.sin(a)) for a in np.linspace(0.1, math.pi - 0.1, 12)] + [(y - 0.34, 1.05)]
    m.slab_x(profile, x - 0.32, x + 0.32, "Paint", blue, 0.3, smooth=40)
    m.box((x + 0.32, y - 0.24, 1.02), (x + 0.37, y + 0.24, 1.09), "Paint", (200, 204, 210), 0.3)
    m.box((x + 0.32, y - 0.17, 0.66), (x + 0.325, y + 0.17, 0.86), "Paint", (240, 240, 240), 0.4)
    m.box((x + 0.325, y - 0.12, 0.72), (x + 0.328, y + 0.12, 0.80), "Paint", blue, 0.4)


PALM = "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm"


def planting(m):
    """Coconut palms on the avenue's walk, cabbage palms before the arcade, the
    broad-leaved clump by the ramp."""
    for x, y, yaw, scale in ((19.6, -2.0, 30, 1.55), (21.0, 12.5, 160, 1.45), (19.0, 30.0, 250, 1.5), (21.5, 37.0, 80, 1.4)):
        m.props.append({"mesh": PALM, "at": [x, y, -0.1], "yaw": yaw, "scale": scale})
    for k, (x, y, h) in enumerate(((14.6, 9.0, 5.6), (15.6, 13.2, 6.4), (14.2, 17.6, 4.9), (16.0, 23.0, 6.0))):
        sabal(m, (x, y, 0.0), h, seed=50 + k)
    # the strap-leaved clump by the ramp's foot
    rng = np.random.default_rng(9)
    for _ in range(150):
        c = np.array((rng.uniform(2.4, 4.2), rng.uniform(-15.6, -14.2), 0.05))
        a = rng.uniform(0, 2 * math.pi)
        h, out = rng.uniform(0.6, 1.3), rng.uniform(0.2, 0.75)
        side = np.array((-math.sin(a), math.cos(a), 0)) * 0.05
        mid = c + np.array((math.cos(a) * out * 0.5, math.sin(a) * out * 0.5, h))
        tip = c + np.array((math.cos(a) * out, math.sin(a) * out, h * 0.62))
        green = (int(rng.uniform(70, 120)), int(rng.uniform(128, 160)), int(rng.uniform(34, 52)))
        m.quad(c - side, c + side, mid + side, mid - side, "Leaf", green, 1.0)
        m.tri(mid - side, mid + side, tip, "Leaf", green, 1.0)


def build():
    c = Mesh()   # everything, in metres from the drum's centre (east, north, up)
    drum(c)
    lantern(c)
    front = Mesh()   # the entrance, in its own frame, then turned to the corner
    letters_round(front)
    doorway(front)
    eagle(front)
    planters(front)
    turn(c, front, 180 - AXIS)       # the frame's -y (its street) round to the bearing AXIS
    steps(c)
    ramp(c)
    south_wing(c)
    east_wing(c)
    arcade(c)
    pavilion(c)
    back(c)
    ground(c)
    flagpole(c)
    mailbox(c, 22.6, -10.1)
    planting(c)
    m = Mesh()
    turn(m, c, 0.0, (OX, OY, 0.0))
    # Everything painted takes Enamel: the shared Paint renders black (kit.py).
    for src, dst in zip(m.parts["Paint"], m.parts["Enamel"]):
        dst.extend(src)
        src.clear()
    return m


# Where it stands, in the game's metres (x east, z south): the drum's centre is at
# (-1511.3, -2400.0) (OpenStreetMap way 316984493 set against the aerial view).
# The model's frame runs east-west from the lot's south-west corner; north is its +y.
CENTRE = (-1511.3, -2400.0)
SITE = {
    "front_south": [CENTRE[0] - OX, CENTRE[1] + OY],
    "front_north": [CENTRE[0] - OX + W, CENTRE[1] + OY],
    "back_hint": [CENTRE[0] - OX, CENTRE[1] + OY - 30],
}
LOT = [0.0, 0.0, W, D]
FOOTPRINT = [OX - 32.9, OY - 12.9, OX + 16.4, OY + 40.4]
NEON_BRIGHTNESS = 6.0


def _view(bearing, out, up, look=4.5, aim=(0.0, 0.0), fov=50, night=False, size=(1400, 900)):
    e = polar(out, bearing)
    return dict(eye=(OX + aim[0] + e[0], OY + aim[1] + e[1], up), at=(OX + aim[0], OY + aim[1], look), fov=fov, night=night, size=size)


PREVIEWS = {
    "front": _view(AXIS, 34, 2.5, 6.5, fov=40),
    "entrance": _view(AXIS, 19, 3.0, 5.6, fov=42),
    "south": _view(180, 34, 2.5, 5.5, aim=(-7, 0), fov=48),
    "east": _view(92, 40, 3.0, 5.0, aim=(0, 10), fov=48),
    "aerial": _view(150, 40, 45.0, 2.0, aim=(0, 6), fov=50),
    "night": _view(AXIS + 8, 33, 2.2, 6.0, fov=44, night=True),
}
