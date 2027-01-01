"""Lincoln Road Mall, Miami Beach: Morris Lapidus's pedestrian mall of 1960 (National Register
of Historic Places, 2011), a 30.5 m (100 ft) wide, 911 m long walk between Alton Road and
Washington Avenue, in eight blocks cut by seven cross streets. Lapidus's design: bold geometric
paving, white open-air shade structures, pools and fountains, planting beds; Martha Schwartz
replanted it with sabal palms and repaved each block in 1997; Raymond Jungles added the water
garden of the west block (1111 Lincoln Road's front) in 2010.

Its geometry is modelled in Blender (lincoln_road_mall_blender.py, which writes
models/lincoln_road_mall_geo.npz); this holds its dimensions, place, lamps, palms and lights
and hands the mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/lincoln_road_mall_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py lincoln_road_mall

Sources
  - the corridor: OpenStreetMap, measured from the buildings on both sides (north fronts at
    one line, south fronts at another, 30.5 m apart, as the 100 ft right of way of the
    Lapidus plan) and the mall's own footway (way 45126145 and its neighbours) for the axis,
    which runs 1.56 degrees north of east;
  - what stands in it: OSM's mapped planting beds (70), fountains and ponds (14) and
    canopies (17, with the long curved Lapidus shelter at x 116 to 181 m), in
    lincoln_road_mall_osm.py; the cross streets from OSM's street ways (Lenox, Michigan,
    Jefferson, Meridian, Euclid, Pennsylvania, Drexel);
  - the look: Google Maps satellite imagery (Aug 2026) and Street View (Mar 2025, May 2021),
    Wikipedia, The Cultural Landscape Foundation and the National Register nomination;
  - Lapidus's shelters (white slabs on slender columns), the sabal palms in rows along both
    sidewalks, the rose and grey terrazzo and the black-and-white zebra bands at the crossings.
Estimates: every block's paving colours and stripe pattern (they are read from a few
photographs, not from the Schwartz plan), the plant mix, the position of the cafe terraces,
the lamp posts, the heights of the shelters, the pools' depth and the water garden of the west
block (OSM maps its planting islands but not its water). The frontage buildings are the
game's own, outside this model.

The frame: x east along the mall from the corner of 1111 Lincoln Road at Alton Road (turned
1.56 degrees north of east), y north from the south building line, z up from the walk (metres).
"""
import math
import os
import random

import numpy as np

from kit import Mesh
import lincoln_road_mall_osm as OSM

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "lincoln_road_mall_geo.npz")

# --- Frame: from latitude/longitude ----------------------------------------------------------
LAT0, LON0 = 25.79056, -80.141072            # the north building line at the west end (1111 Lincoln Road)
_KE, _KN = 100200.0, 110950.0
_E = (25.790783, -80.131982)                 # the east end of the mall's footway, at Washington Avenue
_dx, _dy = (_E[1] - LON0) * _KE, (_E[0] - LAT0) * _KN
W = math.hypot(_dx, _dy)                     # 911.15 m
XHAT = (_dx / W, _dy / W)
YS = 27.5                                    # the south building line lies 27.5 m south of that footway
D = 30.5                                     # between the building lines


def to_frame(lat, lon):
    e, n = (lon - LON0) * _KE, (lat - LAT0) * _KN
    return (e * XHAT[0] + n * XHAT[1], -e * XHAT[1] + n * XHAT[0] + YS)


def enu_vec(e, n):
    return (e * XHAT[0] + n * XHAT[1], -e * XHAT[1] + n * XHAT[0])


# --- Blocks and crossings ---------------------------------------------------------------------
CROSS = [(109, "Lenox"), (227, "Michigan"), (340, "Jefferson"), (451, "Meridian"), (570, "Euclid"),
         (680, "Pennsylvania"), (797, "Drexel")]
HALF = 8.0                                   # the zebra zone across a crossing: 16 m
BLOCKS = [(0.0, CROSS[0][0] - HALF)] + [(CROSS[i][0] + HALF, CROSS[i + 1][0] - HALF) for i in range(len(CROSS) - 1)] \
    + [(CROSS[-1][0] + HALF, W)]

# Paving per block (sRGB): the field, the sidewalk band, whether the centre walk is zebra-striped.
# Estimates, read from a few photographs.
THEMES = [
    dict(field=(150, 146, 138), band=(176, 172, 164), zebra=False),    # 1: the Jungles water garden, grey
    dict(field=(196, 140, 126), band=(168, 164, 156), zebra=True),     # 2: rose terrazzo, the Colony's block
    dict(field=(170, 164, 154), band=(196, 142, 128), zebra=False),    # 3
    dict(field=(198, 142, 128), band=(166, 162, 154), zebra=True),     # 4
    dict(field=(160, 158, 150), band=(194, 140, 126), zebra=False),    # 5
    dict(field=(200, 138, 124), band=(168, 164, 156), zebra=True),     # 6
    dict(field=(166, 160, 150), band=(196, 142, 128), zebra=False),    # 7
    dict(field=(196, 138, 124), band=(168, 164, 156), zebra=True),     # 8: Washington Avenue's block
]
CURB = (214, 210, 202)                       # planter curbs, pool copings
WALL = (238, 236, 230)                       # Lapidus's white shelters
STEEL = (44, 46, 48)
WATER = (52, 128, 140)
STRIPE_W, STRIPE_B = (238, 238, 234), (24, 24, 26)

# --- How build.py places it ---------------------------------------------------------------------
# front_south is where x = 0 (the south-west corner of the mall at Alton Road) and front_north where
# x = W (Washington Avenue): x runs east along the south building line, y north across the mall.
SITE = {"front_south": [-2363.59, -3070.29], "front_north": [-1453.73, -3081.69],
        "back_hint": [-1908.85, -3091.01]}
LOT = [-1.0, 0.4, W + 1.0, D - 0.4]          # clears the kiosks and street trees in it; the frontage stays the game's
FOOTPRINT = None                             # nothing to draw as a building
NEON_BRIGHTNESS = 6.0
PREVIEWS = {
    "west": dict(eye=(60.0, 15.0, 60.0), at=(150.0, 15.0, 2.0), fov=45, night=False),
    "mid": dict(eye=(455.0, 15.0, 90.0), at=(455.0, 15.0, 0.0), fov=40, night=False),
}


def in_crossing(x, pad=0.0):
    return any(abs(x - c) < HALF + pad for c, _ in CROSS)


def _poly_area_centroid(poly):
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    a *= 0.5
    if abs(a) < 1e-9:
        return 0.0, poly[0][0], poly[0][1]
    return abs(a), cx / (6 * a), cy / (6 * a)


def lamps():
    """[(x, y)]: slim lamp posts down both sidewalks, staggered (an estimate: the posts are a modern pattern)."""
    out = []
    for i, x in enumerate(np.arange(10.0, W - 6.0, 26.0)):
        for y, off in ((5.6, 0.0), (24.9, 13.0)):
            xx = x + off
            if in_crossing(xx, 2.0) or xx > W - 4:
                continue
            out.append((round(float(xx), 2), y))
    return out


def cafes():
    """[(x0, x1, y0, y1)]: outdoor dining terraces along both building lines, two or three to a block each side."""
    rng = random.Random(1960)
    out = []
    for b0, b1 in BLOCKS:
        for side in (0, 1):
            x = b0 + rng.uniform(5.0, 14.0)
            while x < b1 - 14.0:
                ln = rng.choice((9.0, 12.0, 14.0))
                if rng.random() < 0.7:
                    out.append((round(x, 1), round(min(x + ln, b1 - 4.0), 1), 1.0 if side == 0 else D - 6.2,
                                6.2 if side == 0 else D - 1.0))
                x += ln + rng.uniform(10.0, 26.0)
    return out


def inpoly(x, y, poly):
    r = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            r = not r
    return r


def inset(poly, d):
    """The polygon pulled in towards its centre by about d metres."""
    area, cx, cy = _poly_area_centroid(poly)
    rad = sum(math.hypot(x - cx, y - cy) for x, y in poly) / len(poly)
    f = max(0.4, 1.0 - d / max(rad, 0.3))
    return [(cx + (x - cx) * f, cy + (y - cy) * f) for x, y in poly]


COCONUT = "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm"
DATE = "/Game/Plants/DatePalm/SM_DatePalm.SM_DatePalm"
TREES = ["/Game/Plants/IslandTree01/SM_IslandTree01.SM_IslandTree01", "/Game/Plants/IslandTree02/SM_IslandTree02.SM_IslandTree02",
         "/Game/Plants/IslandTree03/SM_IslandTree03.SM_IslandTree03"]
BED_Z = 0.41                                 # the soil in a bed (its curb is 0.45)
LOW = ["TropicalPlants_16", "TropicalPlants_17", "TropicalPlants_21"]           # about 1.5 m tall at scale 1
TALL = ["TropicalPlants_03", "TropicalPlants_10", "TropicalPlants_11", "TropicalPlants_15"]   # about 2.2 m
BED_MULCH = (62, 46, 34)
BED_LAWN = (112, 158, 72)


def bed_is_lawn(i):
    """About two beds in three are carpeted with groundcover, the rest are mulch (an estimate)."""
    return (i * 7919) % 3 != 0


def palms():
    """[{mesh, at, yaw, scale}]: sabal-like palms in rows along both sidewalks and in the larger planting beds,
    a mix of the game's coconut and date palms."""
    rng = random.Random(1997)
    out = []

    def add(x, y, s=None, date=None):
        date = (rng.random() < 0.4) if date is None else date
        out.append({"mesh": DATE if date else COCONUT, "at": [round(x, 2), round(y, 2), -0.25], "yaw": rng.uniform(0, 360),
                    "scale": round((s or rng.uniform(1.5, 2.1)) * (0.8 if date else 1.0), 2)})
    for y in (3.2, 27.2):
        x = 6.0
        while x < W - 4:
            if not in_crossing(x, 2.5):
                add(x, y + rng.uniform(-0.3, 0.3))
            x += rng.uniform(10.5, 14.0)
    for poly in OSM.GARDENS:
        area, cx, cy = _poly_area_centroid([tuple(p) for p in poly])
        if area > 14.0 and not in_crossing(cx, 1.0) and rng.random() < 0.75:
            add(cx + rng.uniform(-0.4, 0.4), cy + rng.uniform(-0.4, 0.4), rng.uniform(1.3, 1.9))
    return out


def trees():
    """[{mesh, ...}]: broad shade trees in the five largest beds (Lapidus's blocks had them in the centre)."""
    rng = random.Random(1960)
    beds = sorted(((_poly_area_centroid([tuple(p) for p in poly])[0], i) for i, poly in enumerate(OSM.GARDENS)), reverse=True)[:5]
    out = []
    for area, i in beds:
        _, cx, cy = _poly_area_centroid([tuple(p) for p in OSM.GARDENS[i]])
        if in_crossing(cx, 1.0):
            continue
        out.append({"mesh": TREES[i % len(TREES)], "at": [round(cx, 2), round(cy, 2), BED_Z - 0.1], "yaw": rng.uniform(0, 360), "scale": 1.0})
    return out


def plants():
    """[{kind, at, yaw, scale}]: the game's tropical plants filling every planting bed, low at the edges and
    taller in the middle of the larger beds."""
    rng = random.Random(2010)
    out = []
    for i, poly in enumerate(OSM.GARDENS):
        poly = [tuple(p) for p in poly]
        area, cx, cy = _poly_area_centroid(poly)
        if area < 1.4:
            continue
        inner = inset(poly, 0.35)
        xs, ys = [p[0] for p in inner], [p[1] for p in inner]
        step = 1.4
        gx = min(xs)
        while gx < max(xs):
            gy = min(ys)
            while gy < max(ys):
                x, y = gx + rng.uniform(-0.35, 0.35), gy + rng.uniform(-0.35, 0.35)
                if inpoly(x, y, inner):
                    core = area > 25 and inpoly(x, y, inset(inner, 1.2))
                    kind = rng.choice(TALL) if (core and rng.random() < 0.55) else rng.choice(LOW)
                    out.append({"kind": kind, "at": [round(x, 2), round(y, 2), BED_Z], "yaw": rng.uniform(0, 360),
                                "scale": round(rng.uniform(0.5, 0.8) if kind in LOW else rng.uniform(0.55, 0.8), 2)})
                gy += step
            gx += step
    return out


def umbrella_spots():
    """[(x, y)]: the centre of every cafe umbrella (3.6 m apart along each terrace)."""
    out = []
    for x0, x1, y0, y1 in cafes():
        n = max(1, int((x1 - x0) / 3.6))
        for i in range(n):
            out.append((x0 + (i + 0.5) * (x1 - x0) / n, (y0 + y1) / 2))
    return out


def bistros():
    """[{kind, at, yaw, scale}]: a bistro table with chairs under each umbrella."""
    rng = random.Random(1930)
    return [{"kind": "BistroSet", "at": [round(x, 2), round(y, 2), 0.0], "yaw": rng.choice((0, 90, 180, 270)) + rng.uniform(-12, 12), "scale": 1.35}
            for x, y in umbrella_spots()]


def lights():
    """[dict], in the frame: the lamps' warm light, the cafes' glow and the pools' glow."""
    out = []

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(float(v), 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))
    for x, y in lamps():
        point((x, y, 4.6), (255, 200, 140), 700, 16.0)
    for x0, x1, y0, y1 in cafes():
        point(((x0 + x1) / 2, (y0 + y1) / 2, 2.6), (255, 178, 105), 420, 10.0)
    for poly in OSM.PONDS:
        area, cx, cy = _poly_area_centroid([tuple(p) for p in poly])
        if area > 6.0:
            point((cx, cy, 0.7), (70, 210, 220), 160, 6.0)
    return out


def build():
    """The Blender geometry as a kit.Mesh, with the lights and the palms."""
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if not name.endswith("_P"):
            continue
        kind = name[:-2]
        P, N, C, U = (data[kind + s].astype(float) for s in ("_P", "_N", "_C", "_U"))
        m.parts[kind] = (list(P), list(N), list(U), list(C))
    m.lights = lights()
    m.props.extend(palms())
    m.props.extend(trees())
    m.props.extend(plants())
    m.props.extend(bistros())
    return m
