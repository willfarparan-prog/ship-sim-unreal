"""Waldorf Astoria Hotel & Residences Miami, 300 Biscayne Boulevard (Sieger Suarez
Architects with Carlos Ott, 2022-2028): nine glass cubes stacked off-centre, each
a little out of line with the one below, to 317 m. Built here finished, as the
renders and the glazed lower cubes show (in December 2026 the top is still
being clad).

Sources
  - OpenStreetMap way 1459955388 (the construction site, one acre between NE 3rd
    Street and the Holiday Inn, Biscayne Boulevard in front), roof:height 319.7.
  - Height 317 m to the roof, 100 storeys, nine cubes of 10-11 storeys
    (Wikipedia, Dezeen 13 May 2022, CTBUH).
  - Photos on Wikimedia Commons: Waldorf_astoria_1/2/3.jpg (July-October 2026),
    Waldorf_Astoria_Hotel_and_Residences_Construction_Downtown_Miami*.jpg:
    dark blue reflective glass with fine vertical mullions, a recessed storey
    between cubes, a podium of pale blue-grey glass panels with teal ones
    scattered through it, its north face flush with the tower's.
  - Dezeen renders: cantilevered top cube with a warm soffit, the WA monogram
    near the top, corner columns of recessed balconies.
  - Satellite view: the tower square with the street grid (not with Biscayne
    Boulevard, which runs 10 degrees off north), at the lot's north end.

Estimates (no drawings are public)
  - The cube's plan, 33 x 33 m: from the photos (a cube's width against its
    35 m height, two faces seen at an angle) and the floor area (1.61 M sq ft
    over the tower's floors, less the podium).
  - How far each cube sits out of line (1-3 m, the top one 4.5 m): from the
    renders and the photos, not measured in plan.
  - The podium: 31 m high (about a cube's height in the photo), 62 m deep; the
    lobby, the canopy and the pool deck on its roof are placed, not surveyed.
  - Which corners carry the balcony columns, and which faces the monogram.

Frame: x north along the lot's east line (game north), y west into the lot,
z up from the sidewalk; the origin is the lot's south-east corner, on NE 3rd
Street at Biscayne Boulevard. Biscayne's sidewalk runs slanted across -y
(its line is y = 0.181 x).
"""
import math

import numpy as np

from kit import GROUND, Mesh, unit

# --- Where it stands (OSM way 1459955388, game metres) -----------------------------
SE = (-7128.4, -1692.2)       # NE 3rd St at Biscayne Blvd
NE = (-7136.6, -1737.4)       # on Biscayne, by the Holiday Inn
W = abs(NE[1] - SE[1])        # 45.2 m: the lot, north to south
D = 90.3                      # 90 m east to west
SLANT = (SE[0] - NE[0]) / W   # Biscayne Boulevard's line: y = SLANT * x (0.181)

# --- The tower ----------------------------------------------------------------------
ROOF = 316.8                  # 317 m to the roof
CUBES = 9
CUBE_H = ROOF / CUBES         # 35.2 m a cube
FLOORS = 11                   # storeys a cube
FLOOR_H = CUBE_H / FLOORS     # 3.2 m
SIDE = 33.0                   # a cube's plan (estimate)
TX1 = 44.5                    # north face, flush with the lot line and the podium
TY0 = 10.0                    # east face: behind the slanted lot line (8.1 m out there)
TX0, TY1 = TX1 - SIDE, TY0 + SIDE
# Each cube out of line with the first, (north, west) metres: from the renders.
OFFSETS = [(0.0, 0.0), (-1.8, 1.2), (1.2, -1.5), (-2.4, -0.6), (0.6, 2.0),
           (-1.5, -2.2), (2.2, 0.8), (-0.8, 2.6), (-4.5, -1.2)]
LOGGIA = 3.2                  # the balcony column cut out of one corner of a cube
REVEAL_IN = 1.5               # the storey between cubes, set back
PANE = 1.5                    # mullion spacing

# --- The podium --------------------------------------------------------------------
PX0 = 0.6                     # its south face, on NE 3rd Street
PD = 62.0                     # its west face (estimate)
PH = 31.0                     # its roof, the pool deck (estimate)
LOBBY_H = 6.5                 # the glazed ground storey
CANOPY = (14.0, 32.0)         # the entrance canopy along Biscayne (x)

# --- Colours (sRGB) ------------------------------------------------------------------
GLASS = (30, 52, 86)          # the tower's blue glass, reflective
MULLION = (58, 66, 78)
SOFFIT = (122, 96, 70)        # warm, under the cantilevers (renders)
ROOF_C = (176, 178, 178)
SLAB = (150, 150, 147)
PANEL = (176, 198, 212)       # the podium's pale blue-grey glass panels
TEAL = (72, 158, 172)
PANEL_DARK = (52, 66, 80)
BRONZE = (70, 58, 48)
WATER = (40, 170, 192)
PAVING = (226, 228, 230)
LOGO = (236, 240, 255)
RED = (255, 30, 20)
WARM = (255, 206, 150)
FRIT = 0.02          # Curtain alpha: opaque coloured glass, no room behind
RAIL = 0.80          # glass rails: a Curtain alpha that is never lit (lit(0.80) is False)


# --- A face of a block ----------------------------------------------------------------
class Face:
    """A wall: from p0 along U (unit, in plan) for L metres, looking out along n.
    at(u, d, z): a point u along it, d out from it, z up."""

    def __init__(self, a, b):
        a, b = np.asarray(a, float), np.asarray(b, float)
        self.p0 = a
        self.L = float(np.linalg.norm(b - a))
        self.U = (b - a) / self.L
        self.n = np.array([self.U[1], -self.U[0]])   # outward, for an anticlockwise outline

    def at(self, u, d, z):
        p = self.p0 + self.U * u + self.n * d
        return np.array([p[0], p[1], z])

    def normal(self):
        return np.array([self.n[0], self.n[1], 0.0])


def faces(outline):
    return [Face(outline[i], outline[(i + 1) % len(outline)]) for i in range(len(outline))]


def obox(m, F, u0, u1, z0, z1, d0, d1, mat, colour, alpha=1.0, skip=()):
    """A box on a face: u0..u1 along it, z0..z1 up, d0..d1 out from it."""
    if u1 - u0 < 1e-6 or z1 - z0 < 1e-6 or d1 - d0 < 1e-6:
        return
    # Local axes (u, e = -d, z) are right-handed: kit.box's faces, mapped.
    P = lambda u, e, z: F.at(u, -e, z)
    e0, e1 = -d1, -d0
    quads = {
        "out": ((u0, e0, z0), (u1, e0, z0), (u1, e0, z1), (u0, e0, z1)),
        "in": ((u1, e1, z0), (u0, e1, z0), (u0, e1, z1), (u1, e1, z1)),
        "start": ((u0, e1, z0), (u0, e0, z0), (u0, e0, z1), (u0, e1, z1)),
        "end": ((u1, e0, z0), (u1, e1, z0), (u1, e1, z1), (u1, e0, z1)),
        "bottom": ((u0, e1, z0), (u1, e1, z0), (u1, e0, z0), (u0, e0, z0)),
        "top": ((u0, e0, z1), (u1, e0, z1), (u1, e1, z1), (u0, e1, z1)),
    }
    for k, q in quads.items():
        if k not in skip:
            m.quad(*(P(*c) for c in q), mat, colour, alpha)


def lit(r, on=0.55):
    """Whether M_LandmarkGlass lights a pane of this alpha at night (its rule,
    with the game's Lit = 0.55)."""
    return (r * 7.31 + 0.17) % 1.0 >= 1.0 - on


def room(rng, lit_more=False, kind=None, on=None):
    """A room's light behind the glass (M_LandmarkGlass's alpha): mostly a dark
    room behind the reflective pane, a few curtains or blinds drawn. Lit at night:
    a third of the residences, more of the amenity floors (picked here, since the
    material lights 55% of panes)."""
    if kind is None:
        r = rng.random()
        kind = "curtains" if r < (0.20 if lit_more else 0.08) else "blinds" if r < (0.24 if lit_more else 0.12) else "dark"
    lo, hi = {"curtains": (0.45, 0.77), "blinds": (0.05, 0.40), "dark": (0.79, 1.0)}[kind]
    want = rng.random() < ((0.50 if lit_more else 0.28) if on is None else on)
    for _ in range(64):
        r = lo + (hi - lo) * rng.random()
        if lit(r) == want:
            return r
    return r


def curtain(m, F, z0, z1, rng, u_from=0.0, u_to=None, lit_more=False, floor_h=FLOOR_H):
    """A unitised curtain wall: blue glass panes between mullions, a slab line at
    each floor; each pane tipped a hair, as real panes are (the reflection breaks
    up), and rooms of three panes behind them."""
    u_to = F.L if u_to is None else u_to
    span = u_to - u_from
    if span < 0.3 or z1 - z0 < 0.3:
        return
    n_p = max(1, int(round(span / PANE)))
    w = span / n_p
    nf = max(1, int(round((z1 - z0) / floor_h)))
    fh = (z1 - z0) / nf
    nrm = F.normal()
    side = np.array([F.U[0], F.U[1], 0.0])
    for f in range(nf):
        zf = z0 + f * fh
        r = None
        for i in range(n_p):
            if i % 3 == 0:
                r = room(rng, lit_more)
            u0, u1 = u_from + i * w, u_from + (i + 1) * w
            tilt = unit(nrm + side * rng.normal(0, 0.012) + np.array([0, 0, rng.normal(0, 0.012)]))
            shade = 1.0 + rng.normal(0, 0.05)
            col = tuple(min(255, c * shade) for c in GLASS)
            m.quad(F.at(u0, 0, zf), F.at(u1, 0, zf), F.at(u1, 0, zf + fh), F.at(u0, 0, zf + fh),
                   "Curtain", col, r, na=tilt, nb=tilt, nc=tilt)
        # the slab edge
        obox(m, F, u_from, u_to, zf - 0.06, zf + 0.06, 0.0, 0.07, "Paint", MULLION, 0.35, skip=("in",))
    for i in range(n_p + 1):
        u = u_from + i * w
        obox(m, F, u - 0.035, u + 0.035, z0, z1, 0.0, 0.11, "Paint", MULLION, 0.35, skip=("in", "bottom", "top"))


# --- The tower ---------------------------------------------------------------------------
def cube(m, k, rng):
    dx, dy = OFFSETS[k]
    x0, x1, y0, y1 = TX0 + dx, TX1 + dx, TY0 + dy, TY1 + dy
    z0, z1 = k * CUBE_H, (k + 1) * CUBE_H
    outline = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    F = faces(outline)
    base = z0
    if k > 0:
        # The storey between cubes, set back: amenity floors, lit more at night.
        i = REVEAL_IN
        inner = faces([(x0 + i, y0 + i), (x1 - i, y0 + i), (x1 - i, y1 - i), (x0 + i, y1 - i)])
        for G in inner:
            curtain(m, G, z0, z0 + FLOOR_H, rng, lit_more=True)
        base = z0 + FLOOR_H
        # the soffit over it
        m.quad((x0, y1, base), (x1, y1, base), (x1, y0, base), (x0, y0, base), "Paint", SOFFIT, 0.6)
    # The balcony column, cut from one corner (estimate which).
    c = (k + 1) % 4
    N = LOGGIA
    for j, G in enumerate(F):
        lo = 0.0
        hi = G.L
        if j == c:
            lo = N
        if (j + 1) % 4 == c:
            hi = G.L - N
        if k == 0 and j != 1:
            # the podium wraps the first cube on the east, south and west
            curtain(m, G, PH, z1, rng, lo, hi)
        else:
            curtain(m, G, base, z1, rng, lo, hi)
        # a corner post where two faces meet (not at the cut corner)
        if (j + 1) % 4 != c:
            p = G.at(G.L, 0, 0)
            m.box((p[0] - 0.12, p[1] - 0.12, base), (p[0] + 0.12, p[1] + 0.12, z1), "Paint", MULLION, 0.35)
    loggia(m, outline, c, base if k > 0 else PH, z1, rng)
    # roof of the cube (where the next sits off it) and, for the top, the roof itself
    m.quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), "Paint", ROOF_C, 0.8)
    if k == 0:
        return
    if k == CUBES - 1:
        crown(m, outline, z1, rng)


def loggia(m, outline, c, z0, z1, rng):
    """Recessed balconies down one corner: an L of glass set back, a slab and a
    glass rail at each floor."""
    N = LOGGIA
    cx, cy = outline[c]
    sx = 1 if cx == min(p[0] for p in outline) else -1   # into the cube from the corner
    sy = 1 if cy == min(p[1] for p in outline) else -1
    ix, iy = cx + sx * N, cy + sy * N
    # the two glass walls inside, facing out of the cut
    walls = [((cx, iy), (ix, iy)), ((ix, iy), (ix, cy))]
    for a, b in walls:
        G = Face(a, b)
        if np.dot(G.n, [cx - ix, cy - iy]) < 0:     # face out of the corner
            G = Face(b, a)
        curtain(m, G, z0, z1, rng, lit_more=True)
    nf = int(round((z1 - z0) / FLOOR_H))
    xa, xb = sorted((cx, ix))
    ya, yb = sorted((cy, iy))
    for f in range(nf):
        zf = z0 + f * FLOOR_H
        m.box((xa, ya, zf), (xb, yb, zf + 0.28), "Paint", SLAB, 0.7)
        # glass rails along the two open edges
        m.box((xa, cy - 0.02 if sy > 0 else cy - 0.02, zf + 0.28), (xb, cy + 0.02, zf + 1.35),
              "Curtain", (120, 150, 165), RAIL)
        m.box((cx - 0.02, ya, zf + 0.28), (cx + 0.02, yb, zf + 1.35), "Curtain", (120, 150, 165), RAIL)
        m.box((xa, cy - 0.04, zf + 1.30), (xb, cy + 0.04, zf + 1.38), "Paint", MULLION, 0.35)
        m.box((cx - 0.04, ya, zf + 1.30), (cx + 0.04, yb, zf + 1.38), "Paint", MULLION, 0.35)


def crown(m, outline, z, rng):
    """The roof of the top cube: a glass parapet, a plant room, the monogram near
    the top of the east and west faces, red aircraft lights at the corners."""
    (x0, y0), _, (x1, y1), _ = outline
    for G in faces(outline):
        curtain(m, G, z, z + 1.6, rng, floor_h=1.6)
    m.box((x0 + 9, y0 + 9, z), (x1 - 9, y1 - 9, z + 5.0), "Paint", (150, 152, 152), 0.7)
    for (cx, cy) in outline:
        p = (cx + (1.0 if cx == x0 else -1.0), cy + (1.0 if cy == y0 else -1.0))
        m.box((p[0] - 0.18, p[1] - 0.18, z + 1.6), (p[0] + 0.18, p[1] + 0.18, z + 1.95), "Neon", RED, 1.0)
    m.light(kind="point", at=[x0 + 1, y0 + 1, z + 2.6], colour=list(RED), lumens=60, reach=14)
    m.light(kind="point", at=[x1 - 1, y1 - 1, z + 2.6], colour=list(RED), lumens=60, reach=14)
    F = faces(outline)
    for G in (F[0], F[2]):   # east, west
        monogram(m, G, 3.0, z - 10.5, 7.0)


def monogram(m, F, u0, z0, h):
    """The WA monogram: a W with an A drawn through its middle, white light."""
    w = h * 1.05
    P = lambda u, v: F.at(u0 + u * w, 0.28, z0 + v * h)
    W_ = [(0.0, 1.0), (0.22, 0.0), (0.5, 0.78), (0.78, 0.0), (1.0, 1.0)]
    A_ = [(0.26, 0.0), (0.5, 0.98), (0.74, 0.0)]
    bar = [(0.36, 0.38), (0.64, 0.38)]
    for stroke in (W_, A_, bar):
        m.tube([P(u, v) for u, v in stroke], 0.16, "Neon", LOGO, 1.0, sides=6)
    # its backing, so it reads by day: a dark plate behind the strokes
    m.quad(F.at(u0 - 0.6, 0.12, z0 - 0.6), F.at(u0 + w + 0.6, 0.12, z0 - 0.6),
           F.at(u0 + w + 0.6, 0.12, z0 + h + 0.6), F.at(u0 - 0.6, 0.12, z0 + h + 0.6), "Paint", (24, 30, 40), 0.2)


# --- The podium ----------------------------------------------------------------------------
def podium(m, rng):
    out = [(PX0, SLANT * PX0), (TX1, SLANT * TX1), (TX1, PD), (PX0, PD)]
    F = faces(out)
    for j, G in enumerate(F):
        spans = [(0.0, G.L)]
        if j == 1:   # the north face: the tower's glass comes down to the ground there
            a = np.dot([TX1 - G.p0[0], TY0 - G.p0[1]], G.U)
            b = np.dot([TX1 - G.p0[0], TY1 - G.p0[1]], G.U)
            spans = [(0.0, a), (b, G.L)]
        for s0, s1 in spans:
            lobby(m, G, s0, s1, rng)
            screen(m, G, s0, s1, rng)
    # the roof: the pool deck
    m.prism(out, PH - 0.4, PH, "Ground", PAVING, GROUND["pavers"], sides=False, bottom=False)
    for G in F:   # a glass rail round it
        obox(m, G, 0.0, G.L, PH, PH + 1.1, -0.05, 0.0, "Curtain", (120, 150, 165), RAIL, skip=("in",))
        obox(m, G, 0.0, G.L, PH + 1.05, PH + 1.15, -0.08, 0.0, "Paint", MULLION, 0.35)
    # the pool, west of the tower
    px0, px1, py0, py1 = 17.0, 39.0, 46.5, 57.5
    m.box((px0 - 0.5, py0 - 0.5, PH), (px1 + 0.5, py1 + 0.5, PH + 0.12), "Ground", PAVING, GROUND["concrete"])
    m.box((px0, py0, PH + 0.12), (px1, py1, PH + 0.13), "Paint", WATER, 0.03)
    m.light(kind="point", at=[(px0 + px1) / 2, (py0 + py1) / 2, PH + 0.6], colour=[90, 220, 255], lumens=500, reach=14)
    for x, y in ((8.0, 20.0), (8.0, 40.0), (12.0, 58.0), (42.0, 58.0)):
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm",
                        "at": [x, y, PH], "yaw": float(rng.uniform(0, 360)), "scale": float(rng.uniform(1.4, 1.7))})


def lobby(m, G, s0, s1, rng):
    """The ground storey: tall glass between bronze mullions, lit warm inside."""
    n_p = max(1, int(round((s1 - s0) / 3.0)))
    w = (s1 - s0) / n_p
    for i in range(n_p):
        u0, u1 = s0 + i * w, s0 + (i + 1) * w
        m.quad(G.at(u0, 0, 0), G.at(u1, 0, 0), G.at(u1, 0, LOBBY_H), G.at(u0, 0, LOBBY_H),
               "Curtain", (70, 84, 92), room(rng, kind="dark", on=0.8))
        obox(m, G, u0 - 0.06, u0 + 0.06, 0.0, LOBBY_H, 0.0, 0.16, "Paint", BRONZE, 0.3, skip=("in",))
    obox(m, G, s1 - 0.06, s1 + 0.06, 0.0, LOBBY_H, 0.0, 0.16, "Paint", BRONZE, 0.3, skip=("in",))


def screen(m, G, s0, s1, rng):
    """The parking floors' screen: pale blue-grey glass panels, teal ones in
    clusters, a few dark ones, 1.5 m by a storey."""
    z0, z1 = LOBBY_H, PH
    n_p = max(1, int(round((s1 - s0) / 1.5)))
    w = (s1 - s0) / n_p
    nf = int(round((z1 - z0) / 3.05))
    fh = (z1 - z0) / nf
    teal_cols = set(rng.choice(n_p, size=max(1, n_p // 7), replace=False).tolist())
    for f in range(nf):
        for i in range(n_p):
            u0, u1 = s0 + i * w, s0 + (i + 1) * w
            r = rng.random()
            if (i in teal_cols and rng.random() < 0.55) or r < 0.05:
                col = TEAL
            elif r < 0.13:
                col = PANEL_DARK
            else:
                v = 1.0 + rng.normal(0, 0.04)
                col = tuple(min(255, c * v) for c in PANEL)
            zf = z0 + f * fh
            m.quad(G.at(u0, 0, zf), G.at(u1, 0, zf), G.at(u1, 0, zf + fh), G.at(u0, 0, zf + fh), "Curtain", col, FRIT)
        obox(m, G, s0, s1, z0 + f * fh - 0.05, z0 + f * fh + 0.05, 0.0, 0.06, "Paint", MULLION, 0.35, skip=("in",))
    for i in range(n_p + 1):
        u = s0 + i * w
        obox(m, G, u - 0.03, u + 0.03, z0, z1, 0.0, 0.08, "Paint", MULLION, 0.35, skip=("in", "bottom", "top"))
    # a band over the lobby
    obox(m, G, s0, s1, LOBBY_H - 0.5, LOBBY_H, 0.0, 0.25, "Paint", BRONZE, 0.3, skip=("in",))


# --- The street ------------------------------------------------------------------------------
def entrance(m):
    """A bronze canopy over the hotel's door on Biscayne, warm lights under it."""
    G = Face((PX0, SLANT * PX0), (TX1, SLANT * TX1))
    a, b = CANOPY
    obox(m, G, a, b, 5.6, 6.2, 0.0, 5.0, "Paint", BRONZE, 0.3)
    # the soffit's LED line and lamps
    obox(m, G, a + 0.3, b - 0.3, 5.56, 5.6, 4.6, 4.7, "Neon", WARM, 0.5)
    for i in range(6):
        u = a + (b - a) * (i + 0.5) / 6
        p = G.at(u, 2.5, 5.3)
        m.light(kind="point", at=p.tolist(), colour=list(WARM), lumens=260, reach=8)
    p = G.at((a + b) / 2, 0.6, 3.0)
    m.light(kind="rect", at=p.tolist(), aim=[G.n[0], G.n[1], -0.3], width=b - a, height=5.0,
            colour=list(WARM), lumens=900, reach=12)


def street(m, rng):
    """Biscayne's sidewalk in front, out to where the game's sidewalk meets it,
    and its royal and coconut palms."""
    xs = (-4.0, 46.0)
    out = [(xs[0], SLANT * xs[0] - 9.0), (xs[1], SLANT * xs[1] - 9.0), (xs[1], SLANT * xs[1]), (xs[0], SLANT * xs[0])]
    m.prism(out, -0.1, 0.04, "Ground", PAVING, GROUND["concrete"], sides=False, bottom=False)
    for x in (5.0, 12.5, 35.0, 42.5):
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm",
                        "at": [x, SLANT * x - 6.5, 0.0], "yaw": float(rng.uniform(0, 360)),
                        "scale": float(rng.uniform(1.8, 2.2))})
    # the lot behind the podium: a service court
    back = [(PX0, PD), (TX1, PD), (TX1, D - 0.5), (PX0, D - 0.5)]
    m.prism(back, -0.1, 0.03, "Ground", PAVING, GROUND["concrete"], sides=False, bottom=False)


def build():
    m = Mesh()
    rng = np.random.default_rng(2028)
    for k in range(CUBES):
        cube(m, k, rng)
    podium(m, rng)
    entrance(m)
    street(m, rng)
    return m


SITE = {"front_south": list(SE), "front_north": [SE[0], NE[1]], "back_hint": [SE[0] - 60.0, SE[1] - 20.0]}
LOT = [-4.0, -9.0, 46.0, D + 0.5]
FOOTPRINT = [PX0, 0.0, TX1, PD]
NEON_BRIGHTNESS = 9.0

XC = (TX0 + TX1) / 2
PREVIEWS = {
    "front": dict(eye=(XC, -900, 165), at=(XC, 20, 160), fov=24, night=False, size=(700, 1100)),
    "threequarter": dict(eye=(XC + 260, -380, 40), at=(XC, 25, 150), fov=46, night=False, size=(800, 1100)),
    "night": dict(eye=(XC - 200, -600, 120), at=(XC, 20, 160), fov=32, night=True, size=(700, 1100)),
    "street": dict(eye=(-22, -30, 1.7), at=(30, 10, 24), fov=70, night=False, size=(1100, 800)),
}
