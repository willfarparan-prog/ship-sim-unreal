"""The Olympia Theater and Office Building, 174 East Flagler Street, Miami (John
Eberson for Paramount, 1925-26): the ten-storey buff-brick office tower that
fronts Flagler Street (the Mediterranean theatre itself lies behind it), as it
is today, under the Urban Umbrella sidewalk shed that has stood over its
arcade since about 2022 and with its original marquee and ticket kiosk.

Its geometry is modelled in Blender (olympia_blender.py, which writes
models/olympia_geo.npz); this holds its dimensions, place and lights, and
hands the mesh to build.py.

  Tools/roads/.venv/bin/python -I Tools/textures/olympia_maps.py
  blender -b --factory-startup -P Tools/landmarks/olympia_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py olympia

Sources
  - footprint: OpenStreetMap way 467892172 (Bing-traced, 10 levels): the front on
    Flagler Street, 30.0 m between its corners, looking north; the tower's depth is
    an estimate (the way is 16-18 m deep, the auditorium lies south of it);
  - the front: measured off Google Street View of October 2026, panorama
    y9DGwAKxnw-D1XVwncsW5A (12.4 m out in the street, camera 2.5 m up), five
    shots of it at tilts from level to 60 degrees up, each pixel taken as a ray
    from the camera (fov = the URL's vertical fov, pitch = tilt - 90) onto the
    front's plane: eight rows of windows at 3.3 m (floor to floor, the lowest at
    7.4 m), a crown row at 34.5 m, the cornice's top at 40.3 m, the pediment's at
    42.2 m; nine window columns in three groups of three (2.95 m and 2.3 m
    pitch, 3.6 m between groups), symmetrical about the front's middle;
  - the marquee (x 8.0 to 19.6 m, 6.3 to 7.85 m up, its sign to 9.0 m), the
    ticket kiosk (an octagon 3.3 m across, finials to 4.1 m) and the arcade's
    bays under the shed: the same panorama, close shots;
  - colours: those photographs (buff brick, cream terra-cotta, pale green marquee,
    maroon sash).
Estimates: the marquee's and the shed's projection (1.8 m and 4.0 m; the east
view shows them), the window sizes (1.68 x 2.1 m, fitted by overlaying the render on the shot), the carvings' detail, the
tower's depth and its side and back walls, the roof, the ground floor behind
the shed (seen through its posts), the kiosk's depth.

The frame: x along the front from its east corner (to the viewer's right as one
faces it from Flagler Street), y into the lot (south; the front wall at 0), z up
from the sidewalk (metres).
"""
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "olympia_geo.npz")

# --- Plan (m) ----------------------------------------------------------------------------
W = 30.02                 # the front (OSM)
MID = W / 2
D = 17.5                  # the tower's depth (estimate)

# --- Heights (m above the sidewalk) ------------------------------------------------------
ROW0 = 7.4                # centre of the lowest row of windows
FLOOR = 3.3               # floor to floor
ROWS = 8                  # rows of windows below the crown
CROWN_ROW = 34.5          # the crown row's centre
GROUND = 5.9              # the ground storey's top (first office floor above)
BELT = (9.0, 9.55)        # the cream course over the first office floor
BELT2 = (32.2, 32.9)      # the course under the crown
FRIEZE = (37.4, 38.5)
CORNICE = (38.5, 40.3)
CORNICE_OUT = 0.7
PEDIMENT_TOP = 42.2
PARAPET_TOP = 40.9

# --- Windows -------------------------------------------------------------------------------
WIN_W, WIN_H = 1.68, 2.1
CROWN_W, CROWN_H = 1.3, 1.15
REVEAL = 0.30
# window column offsets from the middle (the groups of three)
COLUMNS = [-11.85, -8.9, -5.95, -2.3, 0.0, 2.3, 5.95, 8.9, 11.85]

# --- Marquee, kiosk, shed ------------------------------------------------------------------
MARQUEE_X = (8.0, 19.6)
MARQUEE_Z = (6.3, 7.85)
MARQUEE_OUT = 1.8
SIGN_X = (10.4, 17.2)
SIGN_TOP = 9.0
KIOSK = (13.95, -1.1)     # centre in the frame
KIOSK_R = 1.65            # across the flats / 2
SHED_X = (-2.0, W + 0.4)
SHED_OUT = 4.0
SHED_FASCIA = (4.2, 5.4)

# --- Colours (sRGB) ----------------------------------------------------------------------------
BRICK = (255, 255, 255)   # the texture is the brick's own colour
CREAM = (224, 208, 170)
CREAM_DARK = (196, 178, 140)
SASH = (92, 44, 42)
GLASS = (36, 50, 66)
GREEN = (152, 188, 164)   # the marquee's pale verdigris
GREEN_DARK = (34, 50, 44)
LETTER = (236, 226, 188)
WHITE = (236, 236, 230)
GOLD = (190, 160, 100)
ROOF_C = (118, 114, 108)
WARM = (255, 224, 184)

# --- How build.py places it ------------------------------------------------------------------
# OSM's front: its east corner (25.7741611, -80.1903342) to its west corner (25.7741513,
# -80.1906340); the street (Flagler) is north, the lot south.
SITE = {"front_south": [-7320.437, -1349.099], "front_north": [-7350.454, -1348.464],
        "back_hint": [-7336.55, -1314.76]}
LOT = [-8.0, -12.0, W + 6.0, D + 1.0]
FOOTPRINT = [0.0, -SHED_OUT, W, D]
NEON_BRIGHTNESS = 9.0
PREVIEWS = {
    "front": dict(eye=(MID, -150.0, 20.0), at=(MID, 0, 20.0), fov=24, night=False),
    "threequarter": dict(eye=(W + 40, -50, 3.0), at=(MID, 4, 20.0), fov=50, night=False),
}


def row_z():
    return [ROW0 + FLOOR * k for k in range(ROWS)]


def lights():
    """[dict], in the frame: the game's lights."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(v, 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    cx = (MARQUEE_X[0] + MARQUEE_X[1]) / 2
    # the marquee's sign and bulbs spill on the facade above and the sidewalk below
    rect((cx, -MARQUEE_OUT + 0.1, MARQUEE_Z[0] - 0.1), (0, -0.2, -1), 9.0, 1.2, WARM, 420, 7.0)
    rect((cx, -MARQUEE_OUT - 0.1, SIGN_TOP - 0.4), (0, 0.4, 0.5), 5.0, 0.4, (255, 226, 170), 110, 5.0)
    rect((cx, -MARQUEE_OUT - 0.3, MARQUEE_Z[1] - 0.2), (0, 0.15, 1), 10.0, 0.4, (255, 214, 150), 170, 6.0)
    # under the shed: its lamps on the arcade and the kiosk
    for x in (3.0, 9.0, 19.5, 26.0):
        rect((x, -2.2, 4.1), (0, 0.3, -1), 2.4, 0.5, WARM, 200, 6.0)
    point((KIOSK[0], KIOSK[1] - 0.5, 2.4), (255, 190, 120), 160, 4.0)
    # Flagler Street's lamps on the sidewalk and the shed's fascia
    for x in (4.0, 17.0, 27.0):
        rect((x, -9.5, 6.5), (0, 1, -0.45), 2.0, 0.4, (214, 222, 236), 70, 14.0)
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
