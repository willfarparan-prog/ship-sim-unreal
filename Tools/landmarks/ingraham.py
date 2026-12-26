"""The Ingraham Building, 25 SE 2nd Avenue, Miami: Schultze & Weaver's Florentine palazzo of
an office block for the Model Land Company (the Florida East Coast Railway's land arm), a
memorial to James E. Ingraham, built by the Turner Construction Company in 1926-27. Twelve
storeys on a steel frame, clad in Indiana limestone: two storeys of pillowed rustication
under a deep moulded cornice, an arched third storey, seven storeys of paired windows in
flat drafted blocks, a two-storey arcade of paired arches with Corinthian colonnettes, and a
hipped Spanish-tile roof on a bracketed eave nearly two metres deep.

Its geometry is modelled in Blender (ingraham_blender.py, which writes
models/ingraham_geo.npz); this holds its dimensions, place, lights and props, and hands the
mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/ingraham_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py ingraham

Sources
  - the National Register nomination (NRHP 88002958, listed 4 January 1989; NPS scan): the
    architects, builder, dates, 12 storeys, the materials, the storeys' make-up, and the
    lot's surveyed sides, 169.91 ft on SE 2nd Avenue by 150.25 ft on SE 1st Street;
  - place: OpenStreetMap way 467891279 (Bing-traced, 13 levels): its north-west corner and
    the street's bearing; the front's length is the survey's 51.79 m, not the 53.05 m traced;
  - the SE 2nd Avenue front: a camera solve on Google Street View of August 2026 (panorama
    lfy9Mf49d2dMFHaCdm9KAA; five shots, level to 68 degrees up; 23 window pairs fitted to
    about 6 cm, the camera 11.2 m out and 2.0 m above the walk, 0.3 m from Google's own
    position): the bays, storeys, courses, openings, cornices, the eave (47.0 m up, 1.85 m
    out), the arch, the doors, the storefronts, the window grilles;
  - the SE 1st Street front: the same from the corner and from the street (March 2026,
    PWfIMDL7BNtqg-8IjSW7TQ and 8zwkMcG0YrmpT-iRW2k87A): eight bays, to about 10 cm;
  - details and colours: Wikimedia Commons, Category:Ingraham Building (the entrance, the
    lanterns, the cartouche, a window grille, the lobby's vault, the east wall);
  - the roof: Google Maps satellite (2026): the tiled ring, the white decks, the pavilion, the
    light court open to the east.
Estimates: every depth and projection but the eave's (reveals, cornices, awnings, lanterns);
the east, north and light-court walls (buff brick with limestone quoins and three pairs of
windows, as the one photograph of the east wall shows; the rest by analogy); the roof's
slope and the pavilion's height; the lobby behind the doors (its vault and coffers are from
photographs, its size is not); the storefronts' insides; the carvings' relief (shaped after
photographs, not measured); the street trees' and furniture's exact spots.

The frame: x south along SE 2nd Avenue from the lot's north corner (to the right as one
faces the front), y east into the lot, z up from the sidewalk (metres).
"""
import math
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "ingraham_geo.npz")

# --- Plan (m) ----------------------------------------------------------------------------
W = 51.79                 # the front (169.91 ft, the survey)
D = 42.84                 # SE 1st Street's front (the solve; OSM traces 43.7 with the eave)
XT = 6.05                 # the tower's north wall: north of it only the two-storey base goes on
MID = 28.84               # the entrance's centre line
PITCH, END = 4.55, 5.08   # bay spacing, and to the last pair at each end
BAYS_W = [MID + s for s in (-3 * PITCH - END, -3 * PITCH, -2 * PITCH, -PITCH, 0, PITCH, 2 * PITCH, 3 * PITCH, 3 * PITCH + END)]
S0, SP, SE_ = 4.14, 4.80, 5.28
BAYS_S = [S0, S0 + SE_] + [S0 + SE_ + SP * k for k in range(1, 6)] + [S0 + 2 * SE_ + 5 * SP]
COURT = (21.4, 35.6, 20.7)            # the light court: x from, to; y from (open to the east)
COURT_MOUTH = (23.1, 32.0, 34.5)      # its narrower mouth: x from, to; y from

# --- Windows ------------------------------------------------------------------------------------
WIN_W, WIN_GAP = 1.15, 0.55           # each of a pair, and the pier between them

# --- Heights (m above the sidewalk) ---------------------------------------------------------
PLINTH = 0.814
BC = 0.612                            # a course of the base; joints at PLINTH + BC k
BASE_TOP = PLINTH + 14 * BC           # 9.38, the second storey's window heads
SECOND = (PLINTH + 11 * BC, PLINTH + 14 * BC)
CORNICE = (9.95, 10.65)               # the base cornice, bed to lip
THIRD_SILL = 10.95
THIRD_SPRING, THIRD_R = 12.42, 0.585
BAND = (13.98, 14.42)                 # the dentilled band
HEAD0, STOREY = 16.26, 3.195          # the fourth storey's window heads, and from storey to storey
WIN_H = 1.77
ROWS = 7
BELT = (35.58, 36.08)                 # the moulded belt under the arcade
CROWN_SILL = 36.20
CROWN_SPRING, CROWN_R = 41.48, 1.55
CROWN_TOP = 44.10                     # the bed of the stone cornice under the eave
SOFFIT, EAVE = 46.45, 47.00
OVERHANG = 1.85
ROOF_IN, ROOF_RISE = 6.3, 2.5         # the tiled ring: how far in from the eave, how far up

# --- The entrance ------------------------------------------------------------------------------
ARCH_R, ARCH_SPRING = 1.72, PLINTH + 8 * BC      # 5.71
MOULD_R = 2.12
SIDE_DOOR = (3.90, 5.32, 3.262)       # from, to (either side of the centre line), head
SHOP = (6.95, 20.83)                  # the storefronts, either side of the centre line
SHOP_TOP = 4.70
SHOP_S = 3.95                         # a SE 1st Street storefront's width
NORTH_SHOP = (0.95, 5.10)

# --- Colours (sRGB) ----------------------------------------------------------------------------
BASE = (208, 198, 183)                # the base's limestone, greyer
SHAFT = (209, 192, 168)               # the upper storeys', warmer
TRIM = (204, 188, 164)
GRIME = (104, 90, 74)
BRICK = (255, 244, 222)               # a tint over the buff brick
BRONZE = (52, 46, 38)
GILT = (182, 142, 74)
BRASS = (170, 126, 74)
IRON = (62, 51, 43)
IRON_BLACK = (24, 24, 25)
GREEN = (10, 112, 82)                 # the awnings
MARBLE = (34, 50, 44)
SASH = (66, 56, 48)
FRAME = (126, 118, 106)
COPPER = (74, 96, 84)
COFFER = (40, 62, 60)
TILE = (240, 208, 184)
BUTT = (150, 104, 80)
BOARD = (228, 222, 207)
WARM = (255, 196, 128)

# --- How build.py places it -----------------------------------------------------------------------
_UX, _UZ = 0.01414, 0.99990           # SE 2nd Avenue's bearing (OSM), in game x (east), z (south)
SITE = {"front_south": [-7304.31, -1331.18], "front_north": [-7304.31 + W * _UX, -1331.18 + W * _UZ],
        "back_hint": [-7280.0, -1305.0]}
KERB = 4.45                           # the game's kerb on SE 2nd Avenue, out from the wall
LOT = [-0.4, -KERB - 0.1, W + 9.9, D + 0.6]
FOOTPRINT = [0.0, -0.7, W + 0.7, D]
NEON_BRIGHTNESS = 5.0
PREVIEWS = {
    "front": dict(eye=(W / 2, -160.0, 24.0), at=(W / 2, 0, 24.0), fov=20, night=False),
    "threequarter": dict(eye=(W + 60.0, -60.0, 6.0), at=(W - 14, 10, 22.0), fov=40, night=False),
}

LANTERNS = [MID + s * d for s in (-1, 1) for d in (3.08, 6.27)]
CAFE = [(W + 2.1, 22.4), (W + 2.1, 25.0)]                     # the cafe's umbrellas (x, y)
TREES = [(W + 5.4, 8.6, 1.0), (W + 5.6, 16.6, 1.06), (W + 5.5, 24.6, 1.12), (W + 5.6, 32.4, 0.96), (W + 5.4, 39.8, 1.04)]      # SE 1st Street's (x, y, size)
STREET_LAMPS = [(18.7, -3.1), (40.6, -3.1), (W + 8.9, 11.5), (W + 8.9, 28.0)]
POTS = [(W + 3.6, -1.4, 0.72), (W + 6.4, 1.6, 0.60), (W + 1.0, 20.9, 0.34), (W + 1.0, 26.6, 0.34)]      # the bowl planters (x, y, size)


def street_tree(i):
    """A shade tree of SE 1st Street: a slim leaning trunk forked at about 3 m, its limbs forked
    again; [(path, [radius])], and at the limbs' ends the game's Searsia boughs [(at, yaw, scale, piece)]."""
    import random
    rnd = random.Random(40 + i)
    x, y, k = TREES[i]
    limbs, boughs = [], []

    def limb(p, q, r0, r1, sag):
        n = 7
        path, rad = [], []
        bx, by = rnd.uniform(-sag, sag), rnd.uniform(-sag, sag)
        for j in range(n + 1):
            t = j / n
            b = math.sin(math.pi * t)
            path.append((p[0] + (q[0] - p[0]) * t + bx * b, p[1] + (q[1] - p[1]) * t + by * b, p[2] + (q[2] - p[2]) * (t ** 0.86)))
            rad.append(r0 + (r1 - r0) * t)
        limbs.append((path, rad))
    fork = (x + rnd.uniform(-0.35, 0.35), y + rnd.uniform(-0.5, 0.5), 3.1 * k)
    limb((x, y, -0.05), fork, 0.21 * k, 0.145 * k, 0.12)
    limbs[0][1][0] *= 1.5                                      # the flare at its foot
    n = 4
    a0 = rnd.uniform(0, 6.28)
    for j in range(n):
        a = a0 + 2 * math.pi * j / n + rnd.uniform(-0.3, 0.3)
        r = rnd.uniform(1.0, 1.6) * k
        z = rnd.uniform(4.9, 6.0) * k
        q = (x + r * math.cos(a), y + r * 1.15 * math.sin(a), z)
        limb(fork, q, 0.105 * k, 0.062 * k, 0.22)
        for m in (-1, 0, 1):
            b = a + m * 0.62 + rnd.uniform(-0.15, 0.15)
            f = rnd.uniform(1.0, 1.7) * k * (1.0 if m else 0.55)
            e = (q[0] + f * math.cos(b), q[1] + f * 1.15 * math.sin(b), q[2] + rnd.uniform(0.3, 1.5) * k + (0.7 if m == 0 else 0))
            limb(q, e, 0.055 * k, 0.024 * k, 0.12)
            boughs.append(((e[0], e[1], e[2] - 0.35), rnd.uniform(0, 360), rnd.uniform(1.45, 1.95) * k, "ab"[rnd.random() < 0.45]))
        boughs.append(((q[0], q[1], q[2] - 0.1), rnd.uniform(0, 360), 1.5 * k, "b"))
    boughs.append(((fork[0], fork[1], 6.2 * k), rnd.uniform(0, 360), 2.0 * k, "a"))
    return limbs, boughs


def climb(d):
    """How far the pavement has risen, d metres out from the wall."""
    return 0.05 * np.clip((d - 0.4) / 1.0, 0, 1)


LIGHT = 0.36              # the game shows a lamp's wash about three times as strong as the preview


def lights():
    """[dict], in the frame: the lobby's lantern, the entrance's four, the storefronts', the street's."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(float(v), 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(float(v), 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    for x in LANTERNS:                                         # the wrought-iron lanterns
        point((x, -1.35, 3.75), WARM, 230, 6.0)
    for y in (3.2, 7.4, 11.4):                                 # the lobby, its vault lit from the lantern
        point((MID, y, 4.6), (255, 200, 134), 620, 9.0)
    rect((MID, -0.55, 3.2), (0, 0.5, -1.0), 3.0, 0.6, (255, 206, 146), 330, 6.0)     # under the canopy
    rect((MID, -4.2, 6.6), (0, 1.0, -0.9), 1.2, 0.4, (255, 220, 178), 90, 5.5)        # on its badge
    for s in (-1, 1):
        for k in range(3):                                     # under the long awnings
            rect((MID + s * (SHOP[0] + 2.3 + 4.6 * k), -0.55, 3.0), (0, 0.6, -1.0), 3.8, 0.4, (255, 214, 160), 210, 5.5)
    for i, y in enumerate(BAYS_S):                             # and SE 1st Street's
        rect((W + 0.55, y, 3.0), (-0.6, 0, -1.0), 3.0, 0.4, (255, 196, 128) if i in (4, 5) else (255, 214, 160),
             330 if i in (4, 5) else 170, 5.5)
    for x, y in CAFE:
        point((x, y, 2.15), (255, 178, 105), 170, 4.5)
    for x, y in STREET_LAMPS:
        point((x, y, 5.6), (255, 218, 172), 620, 15.0)
    # the street's light on the base, and what little of it climbs to the arcade
    for x in (10.0, 20.0, 38.0, 47.0):
        rect((x, -5.0, 4.5), (0, 1.0, 0.75), 4.0, 0.6, (255, 214, 168), 240, 15.0)
    for y in (6.0, 17.0, 28.0, 38.0):
        rect((W + 5.0, y, 4.5), (-1.0, 0, 0.75), 4.0, 0.6, (255, 214, 168), 200, 15.0)
    return out


def props():
    """The game's own trees, plants and cafe set (Content/Data/props.json, Content/Plants)."""
    out = []
    for i in range(len(TREES)):
        for at, yaw, k, c in street_tree(i)[1]:
            out.append({"mesh": "/Game/Plants/Searsia/SM_Searsia_%s.SM_Searsia_%s" % (c, c), "at": [round(v, 3) for v in at],
                        "yaw": round(yaw, 1), "scale": round(k, 3)})
    for i, (x, y) in enumerate(CAFE):
        out.append({"kind": "BistroSet", "at": [x, y, 0.03], "yaw": 84 + 9 * i, "scale": 1.0})
    out.append({"kind": "BistroSet", "at": [W + 2.0, 28.4, 0.03], "yaw": 95, "scale": 1.0})
    for i, (x, y, r) in enumerate(POTS):
        out.append({"kind": "TropicalPlants_17" if i % 2 else "TropicalPlants_16", "at": [x, y, round(0.83 * r, 3)],
                    "yaw": 70 * i, "scale": round(0.86 * r, 3)})
    out.append({"kind": "TrashCanSlat", "at": [W + 1.9, -2.3, 0.03], "yaw": 0, "scale": 1.0})
    out.append({"kind": "AFrameMenu", "at": [W + 3.2, 20.9, 0.03], "yaw": 80, "scale": 1.0})
    for p in out:                                              # on the pavement, which climbs to its kerb
        if "kind" in p:
            p["at"][2] = round(float(p["at"][2] + climb(max(-p["at"][1], p["at"][0] - W))), 3)
    return out


def in_game(kind, C, N, P):
    """The colours as the game needs them (linear): its sun is yellower than the photographs',
    canvas shows about twice as bright, and nothing bounces light up into the mouldings."""
    C = C.copy()
    if kind == "Stone":
        C[:, :3] *= (0.89, 0.94, 1.04)
        C[:, :3] *= 1 + 1.1 * np.clip(-N[:, 2:3] - 0.15, 0, 1)
    elif kind == "Fabric":
        green = C[:, 1] > 2.2 * C[:, 0]
        eave = P[:, 2] > 30.0
        C[green & ~eave, :3] *= (0.6, 0.42, 0.46)
        C[eave, :3] *= (0.42, 0.34, 0.27)                      # its undersides glow in Fabric: a dull, weathered green
    return np.clip(C, 0, 1)


def build():
    """The Blender geometry as a kit.Mesh, with the lights and the props."""
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if not name.endswith("_P"):
            continue
        kind = name[:-2]
        P, N, C, U = (data[kind + s].astype(float) for s in ("_P", "_N", "_C", "_U"))
        C = in_game(kind, C, N, P)
        if kind == "Bronze":                                   # brass and gilt go brown in Bronze: Enamel keeps their colour
            T = C.reshape(-1, 3, C.shape[1]).mean(1)
            gilt = np.repeat((T[:, 0] > 0.13) & (T[:, 0] > 1.7 * T[:, 2]), 3)
            e = [np.array(v) for v in (P[gilt], N[gilt], U[gilt], C[gilt])]
            e[3][:, :3] *= (0.62, 0.66, 0.95)                  # and shows it more orange than the brass is
            P, N, U, C = (v[~gilt] for v in (P, N, U, C))
            for have, more in zip(m.parts.setdefault("Enamel", ([], [], [], [])), e):
                have.extend(more)
        for have, more in zip(m.parts.setdefault(kind, ([], [], [], [])), (P, N, U, C)):
            have.extend(more)
    m.lights = lights()
    for q in m.lights:
        q["lumens"] = round(q["lumens"] * LIGHT, 1)
    m.props.extend(props())
    return m
