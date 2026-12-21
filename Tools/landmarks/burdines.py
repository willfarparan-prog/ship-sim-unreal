"""The Burdines flagship (now Ross Dress for Less), 22 East Flagler Street, Miami: the
Streamline Moderne department store Burdines rebuilt out of the old Biscayne Hotel in
1936-38 (opened 13 November 1938), as it is today: a pale weathered concrete block of seven
storeys with ribbon bands of glass block (a pair of casement sashes in each), a tall
glass-block stair strip, a flat cream canopy over a grey panelled ground storey, and
Ross's blue signs.

Its geometry is modelled in Blender (burdines_blender.py, which writes
models/burdines_geo.npz); this holds its dimensions, place and lights, and hands the
mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/burdines_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py burdines

Sources
  - footprint: OpenStreetMap way 467891287 (Bing-traced, 9 levels): the Flagler front
    (41.4 m, then a splayed corner to the west wall on Miami Avenue's side, 44.4 m in all),
    a block 36.5 m deep and a lower wing running on south to SE 1st Street;
  - the front: measured off Google Street View of August 2026, panorama
    _KfT0hrzJe70C7KE3btvtw (11.2 m out in the street, camera 2.5 m up), five shots from
    level to 60 degrees up, each pixel taken as a ray onto the front's plane (fov = the
    URL's vertical fov, pitch = tilt - 90 - 5: the panorama's own horizon, fitted to where
    the wall meets the pavement): five rows of ribbon bands at 2.95 m
    (their centres from 6.9 m up), the stair strip (11.8 to 17.8 m along, 6 m wide),
    the three groups of bands (6.1-10.0, 19.7-31.3, 32.0-36.5 m), the canopy (2.9 to
    3.5 m), the Ross sign (13.2-18.6 m, 3.7-5.0 m up), the ground storey's bays;
  - history (learningfrommiami.org, Miami New Times, Wikipedia): Burdines opened on the
    site in 1917, bought the rest of the Biscayne Hotel in 1936 and rebuilt it; closed as
    Macy's in 2018, Ross since 2019; Downtown Miami Historic District.
Estimates: the depth of the walls and their windows, the wing's height and walls,
the roof, the canopy's projection (1.0 m), the recess of the doors, the sash and block
sizes (blocks 0.19 m), the posters' pictures, the roof's patina element.

The frame: x along the front from its east corner (to the viewer's right as one faces
it from Flagler Street, so west), y into the lot (south; the front wall at 0), z up from
the sidewalk (metres).
"""
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "burdines_geo.npz")

# --- Plan (m) ----------------------------------------------------------------------------
FRONT_W = 41.4            # the flat front (OSM)
W = 44.4                  # with the splayed corner (OSM): the west wall stands at x = W
SPLAY = 2.3               # the corner's set back
D = 36.5                  # the tall block's depth (OSM)
WING = (-31.2, 73.0)      # the low wing: x from, y to (OSM); its height an estimate
WING_X1 = W
WING_H = 17.5

# --- Heights (m above the sidewalk) ------------------------------------------------------
ROWS = [6.9 + 2.95 * k for k in range(5)]     # centres of the bands
BAND_H = 0.9
BAND_H0 = 1.45             # the lowest row's bands are taller
ROOF = 21.0               # the parapet's top over the right of the front
ROOF_L = 22.4             # over the left block and the strip
CANOPY = (2.9, 3.5)
CANOPY_OUT = 1.0
CANOPY_X = (-0.6, FRONT_W + 0.6)
GROUND_TOP = 2.9

# --- Windows -------------------------------------------------------------------------------
BLOCK = 0.19              # a glass block (8 in)
REVEAL = 0.25
BANDS = [                 # (x0, x1, sash pair x0, x1)
    (6.1, 10.0, 7.7, 9.1),
    (19.7, 31.3, 21.5, 22.9),
    (32.0, 36.5, 33.4, 34.8),
]
SLIT_X = 3.6
SLIT = (0.5, 1.9)
STRIP = (11.8, 17.8)
STRIP_COLS = 4
STRIP_Z0 = 5.0
STRIP_PANE_H = 2.35
STRIP_PITCH = 2.95
STRIP_FLOORS = 6

# --- The ground storey ---------------------------------------------------------------------
SIDE_DOOR = (5.6, 10.1)
DOORS = (17.9, 24.9)
DISPLAY = (32.0, 36.0)
OVALS = (13.1, 29.2)
SIGN_X = (13.2, 18.6)
SIGN_Z = (3.7, 5.0)

# --- Colours (sRGB) ----------------------------------------------------------------------------
STUCCO = (200, 196, 186)  # pale weathered concrete, cream-grey
STUCCO_CAP = (214, 208, 196)
CANOPY_C = (210, 204, 190)
PANEL = (112, 112, 119)   # the ground storey's grey panels
BLOCK_C = (190, 205, 200)  # the glass blocks, grey-green (the game's block material darkens it by 0.38)
STRIP_C = (250, 252, 250)
SASH = (232, 230, 222)
GLASS = (34, 46, 60)
ROSS_BLUE = (20, 64, 168)
ROOF_C = (112, 108, 102)
PATINA = (112, 150, 128)
WARM = (255, 224, 184)
STEEL = (62, 66, 72)

# --- How build.py places it ------------------------------------------------------------------
# OSM's front: its east corner (25.7740785, -80.193066) to its west end 44.4 m along it; the
# street (Flagler) is north, the lot south.
SITE = {"front_south": [-7593.948, -1344.054], "front_north": [-7638.341, -1343.294],
        "back_hint": [-7615.83, -1325.67]}
LOT = [-34.0, -13.0, W + 5.0, WING[1] + 1.0]
FOOTPRINT = [WING[0], -CANOPY_OUT, W, WING[1]]
NEON_BRIGHTNESS = 9.0
PREVIEWS = {
    "front": dict(eye=(22.0, -150.0, 14.0), at=(22.0, 0, 14.0), fov=24, night=False),
    "threequarter": dict(eye=(-30.0, -60.0, 4.0), at=(22.0, 6, 13.0), fov=50, night=False),
}


def lights():
    """[dict], in the frame: the game's lights."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(v, 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    # the sidewalk under the canopy: its lamps on the panels, the doors and the pavement
    for x in (3.0, 8.0, 13.0, 21.4, 29.0, 34.0, 39.0):
        rect((x, -CANOPY_OUT + 0.2, CANOPY[0] - 0.05), (0, 0.15, -1), 3.0, 0.5, (255, 238, 214), 260, 6.0)
    # the store's light through the doors
    rect((21.4, 0.4, 2.0), (0, -1, 0.0), 6.5, 2.4, (255, 242, 224), 520, 8.0)
    rect((34.0, 0.4, 2.0), (0, -1, 0.0), 3.6, 2.2, (255, 238, 214), 260, 6.0)
    rect((7.85, 0.4, 2.0), (0, -1, 0.0), 3.4, 2.2, (255, 238, 214), 200, 6.0)
    # Ross's sign
    rect(((SIGN_X[0] + SIGN_X[1]) / 2, -0.7, SIGN_Z[1] + 0.4), (0, 0.5, -0.2), 5.0, 0.4, (140, 170, 255), 90, 5.0)
    # Flagler Street's lamps on the front
    for x in (6.0, 22.0, 36.0):
        rect((x, -9.5, 7.0), (0, 1, -0.2), 2.0, 0.4, (214, 222, 236), 70, 14.0)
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
    # the street's palms and planters, as in the photographs (estimates for the spots)
    for x, y, yaw, scale in ((29.0, -6.8, 200, 2.2), (-3.5, -8.0, 60, 2.2), (W + 2.0, -8.0, 140, 2.3)):
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm", "at": [x, y, -0.25], "yaw": yaw, "scale": scale})
    for x, y in ((22.5, -5.6), (27.6, -5.6), (31.0, -7.6)):
        m.props.append({"kind": "StonePlanter", "at": [x, y, 0.04], "yaw": 0, "scale": 1.0})
        m.props.append({"kind": "TropicalPlants_17", "at": [x, y, 0.66], "yaw": 40 + x * 7, "scale": 0.36})
    m.lights = lights()
    return m
