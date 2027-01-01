"""1111 Lincoln Road, Miami Beach: the parking garage Herzog & de Meuron (partner
Christine Binswanger) built for Robert Wennett at the west end of the Lincoln Road
Mall, opened 2010. A "house of cards": cast-in-place concrete decks with no outer
walls, held up by tapered, leaning wedge columns, over a glazed retail floor, with a
glass boutique wedged between two decks and a penthouse and roof garden on top. Six
decks (floor-to-floor 2.4 to 10.4 m: "8 to 34 feet"), 300 cars, about 37.8 m high.

Its geometry is modelled in Blender (lincoln_1111_blender.py, which writes
models/lincoln_1111_geo.npz); this holds its dimensions, place and lights, and hands
the mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/lincoln_1111_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py lincoln_1111

Sources
  - footprint: OpenStreetMap way 297682282 ("1111 Lincoln Road Garage", 8 levels):
    a 51.6 x 45.5 m rectangle turned 1.2 degrees from east; Herzog & de Meuron's own
    page gives 51.5 x 49.5 m footprint and 37.8 m (124 ft) height;
  - the deck levels: a camera solve on Google Street View (Aug 2026, pano
    4xypfUXqtvkh-JCQ1nLrvg on Alton Road, looking east at 40 degrees up) and the
    architects' section A-A (the 2010 Architectural Record drawing), which agree to
    within 0.7 m; the roof at 37.5 m; every deck's outline lies within about 1 m of
    the OSM rectangle;
  - the structure: the architects' axonometric and section drawings (wedge columns
    leaning in the plane of the face, V and inverted-V pairs, ramps winding between
    decks, a central open stair), Street View from the Alton and Lincoln corner
    (pano BP4kEm76hRg-XsbilFMCug), Wikimedia Commons "1111 Lincoln Road at night" and
    "Parkhaus Lincoln Road";
  - the storefronts: Street View of the Lincoln Road Mall frontage (Aug 2025): white
    mullioned glass, one canted bay, a board-marked concrete canopy soffit;
  - the roof: Google Maps satellite (Aug 2026): a flat white roof with the penthouse
    garden's oval on its west half.
Estimates: the exact outline of each deck (+-1 m), column positions, widths and
leans (the pattern is from drawings and photos, not a survey), the depth of the
glass boutique and its position, the penthouse, the roof garden and the core
bulkhead (they stand behind the roof edge and cannot be seen from the street), the
ramps and stair inside, the north and east ground-floor walls, the sign, and every
colour (pale warm-grey class B concrete, dark steel rails, white shopfront frames).

The frame: x east along the Lincoln Road face from its south-west corner (turned 1.2
degrees north of east), y north into the lot, z up from the sidewalk (metres).
"""
import math
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "lincoln_1111_geo.npz")

# --- Frame: from latitude/longitude ----------------------------------------------------
LAT0, LON0 = 25.790601, -80.141073           # the south-west corner (OSM way 297682282)
_KE, _KN = 100200.0, 110950.0                # metres a degree east, north
_SE = (25.790611, -80.140558)                # the south-east corner
_ux, _uy = (_SE[1] - LON0) * _KE, (_SE[0] - LAT0) * _KN
W = math.hypot(_ux, _uy)                     # the Lincoln Road face: 51.6 m
XHAT = (_ux / W, _uy / W)                    # (east, north) of the frame's x
YHAT = (-XHAT[1], XHAT[0])                   # y: north
D = 45.5                                     # the depth (the west face on Alton Road)


def to_frame(lat, lon):
    e, n = (lon - LON0) * _KE, (lat - LAT0) * _KN
    return (e * XHAT[0] + n * XHAT[1], e * YHAT[0] + n * YHAT[1])


def enu_vec(e, n):
    return (e * XHAT[0] + n * XHAT[1], e * YHAT[0] + n * YHAT[1])


# --- The decks: tops, edge thickness, underside drop and outline ---------------------------
# 0 the canopy over the retail (also the first parking deck), 1..4 the decks, 5 the roof.
F = [5.3, 12.2, 15.0, 17.8, 27.0, 37.5]
T = [0.50, 0.50, 0.40, 0.40, 0.60, 0.95]     # the edge's thickness
DROP = [0.30, 0.30, 0.0, 0.0, 0.45, 0.55]    # how much thicker the slab gets inboard
BEV = 1.5                                    # over how far
# (x0, y0, x1, y1): each within about 1 m of the footprint; the canopy reaches out over the walks.
EXT = [(-2.2, -2.2, W + 0.6, D + 0.2), (-0.8, -0.9, W - 0.2, D + 0.3), (-1.0, -0.4, W + 0.4, D - 0.2),
       (-0.4, -1.1, W - 0.6, D + 0.4), (-0.9, -0.6, W + 0.2, D - 0.3), (-0.5, -0.9, W - 0.2, D + 0.1)]
GLASS_TOP = 4.3                              # the retail glazing
GLASS_LINE = 1.6                             # how far the glass stands in from the footprint

# Rectangular holes (x0, y0, x1, y1) in the deck above a ramp or the stair (slab index: holes).
STAIR = (23.0, 19.0, 31.5, 27.0)
RAMPS = {  # slab above: (hole, from (x,y,z) to (x,y,z) along the ramp, width)
    1: ((4.0, 34.5, 38.5, 41.5), (4.0, 38.0, F[0]), (38.5, 38.0, F[1])),
    2: ((30.0, 8.0, 44.0, 15.5), (30.0, 11.75, F[1]), (44.0, 11.75, F[2])),
    3: ((6.0, 30.0, 20.0, 37.0), (6.0, 33.5, F[2]), (20.0, 33.5, F[3])),
    4: ((4.0, 4.0, 44.0, 10.5), (4.0, 7.25, F[3]), (44.0, 7.25, F[4])),
}
HOLES = {1: [STAIR, RAMPS[1][0]], 2: [STAIR, RAMPS[2][0]], 3: [STAIR, RAMPS[3][0]], 4: [STAIR, RAMPS[4][0]]}

# The glass boutique between decks 3 and 4, on the west face (Street View solve: 14.4 to 28.1 m north).
BOUTIQUE = (3.6, 14.4, 12.0, 28.1)
ROOF_GARDEN = (4.0, 11.0, 31.0, 28.0)        # the oval, from the satellite view
PENTHOUSE = (32.5, 14.0, 45.5, 26.5)
CORE = (22.5, 19.5, 31.5, 27.5)

# --- Colours (sRGB) ----------------------------------------------------------------------
EDGE = (208, 206, 200)                       # slab edges and columns: class B concrete, warm pale grey
TOP = (212, 211, 207)                        # the roof
DECK = (150, 148, 143)                       # the parking decks (tyre-dark)
SOFFIT = (204, 202, 197)
COLUMN = (210, 208, 202)
STEEL = (44, 46, 48)                         # rails, mullions
WHITE = (236, 236, 232)                      # shopfront frames
GLASS = (92, 128, 160)                       # the boutique's glass
SHOP = (60, 92, 122)
WARM = (255, 214, 160)
RED = (255, 36, 28)

# --- How build.py places it -----------------------------------------------------------------
# front_south is where x = 0 (the south-west corner) and front_north where x = W (the south-east
# corner): x runs east along the Lincoln Road face, y north into the lot.
SITE = {"front_south": [-2363.96, -3102.39], "front_north": [-2312.42, -3102.75],
        "back_hint": [-2338.31, -3125.25]}
LOT = [-9.0, -12.0, W + 4.0, D + 5.0]
FOOTPRINT = [-2.2, -2.2, W + 0.6, D + 0.3]
NEON_BRIGHTNESS = 6.0
PREVIEWS = {
    "front": dict(eye=(W / 2, -120.0, 20.0), at=(W / 2, 0, 19.0), fov=30, night=False),
    "threequarter": dict(eye=(-70.0, -80.0, 16.0), at=(W / 2, D / 2, 18.0), fov=38, night=False),
}


def lights():
    """[dict], in the frame: the shops' glow under the canopy and the warm uplights on the columns."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(float(v), 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(float(v), 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    for k in range(7):                       # the Lincoln Road shops
        rect((3.5 + k * 7.0, -1.0, 4.2), (0, -0.5, -1.0), 4.5, 1.2, WARM, 320, 9.0)
    for k in range(6):                       # the Alton Road shops
        rect((-1.0, 4.0 + k * 6.6, 4.2), (-0.5, 0, -1.0), 4.5, 1.2, WARM, 320, 9.0)
    for z in (8.6, 14.0, 21.0, 31.0):        # the uplights on the columns, west and south
        for y in (7.0, 21.0, 37.0):
            point((-0.2, y, z), WARM, 170, 5.5)
        for x in (10.0, 26.0, 43.0):
            point((x, -0.2, z), WARM, 170, 5.5)
    point((10.0, 18.0, 21.5), (190, 215, 255), 150, 8.0)      # the boutique's glow
    point((W / 2, -2.2, 13.6), RED, 60, 4.0)                  # the "1111" sign
    return out


def build():
    """The Blender geometry as a kit.Mesh, with the lights."""
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if not name.endswith("_P"):
            continue
        kind = name[:-2]
        P, N, C, U = (data[kind + s].astype(float) for s in ("_P", "_N", "_C", "_U"))
        m.parts[kind] = (list(P), list(N), list(U), list(C))
    m.lights = lights()
    return m
