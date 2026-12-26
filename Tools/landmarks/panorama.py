"""Panorama Tower, 1100 Brickell Bay Drive (1101 Brickell Avenue), Miami: Moshe
Cosicher AIA with FONS Inc. for Florida East Coast Realty, finished 2018. A
slender slab of blue curtain wall and cream balconies on a bay-front podium of
hotel and garage, 252 m to the roof and 265 m to the mast; Florida's tallest
building from its topping out in 2017 until the Waldorf Astoria and the
Miami World Tower were passed.

Its geometry is modelled in Blender (panorama_blender.py, which writes
models/panorama_geo.npz); this holds its dimensions, place and lights, and
hands the mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/panorama_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py panorama

Sources
  - plan: OpenStreetMap way 918579004 (the tower part, 85 levels, 265 m: a
    69 x 32.7 m slab with three small chamfers and a large cut at the
    north-east corner) and way 13333747 (the 18-level podium, which wraps the
    bay side in an arc and runs back to garage walls on the north, west and
    south); the tower's east face is the frame's front;
  - heights: Wikipedia and CTBUH: roof 828 ft (252 m), mast 868 ft (265 m),
    81 storeys counted (marketed as 85), about 10 ft (3.05 m) a storey, the
    podium 18 levels (hotel on the bay side, parking behind);
  - the facade: Wikimedia Commons photographs "Panorama Tower (60062)" (Dec
    2024), "Panorama Tower Miami April 2018", "Panorama Tower 2020",
    "Panorama Tower September 2017 street view top detail", "UC Jan 2017 street
    view" and the night views "Panorama Tower at night ICM (60035)" and
    "Brickell at night (60045p)": blue curtain wall at the corners and ends,
    cream balcony bays between taupe piers on the wide faces, a belt of grey
    louvres between white ledges about 140 m up, a blind plant floor with
    glass tabs at each end for the top three storeys, and a pale cap whose
    edges, and the glass tabs, are lit blue at night;
  - the south side's surroundings and the block: Google Maps satellite imagery.
Estimates (no drawings are public): where each bay and pier falls along the
faces (read off the photographs and scaled to the OSM plan), the balcony
depth, the belt's height (about 138 m), the podium's height (57 m) and
cladding, the crown's detail, the west face's layout (the photographs show
mostly the east, north and south), the plant on the roof.

The frame: x along the east (bay) face from its south end, 14.2 degrees east of
north; y west into the lot (the east face at 0); z up from the sidewalk (metres).
"""
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "panorama_geo.npz")

# --- Plan (OSM way 918579004, in the frame) --------------------------------------------
#  A-B the east face, B-C the north-east cut, C-D the north face, D-E and F-G, H-A small
#  chamfers, E-F the west face, G-H the south face.
TOWER = [(0.0, 0.0), (53.73, 0.0), (65.46, 5.31), (65.40, 29.55), (61.63, 32.72), (0.0, 32.72),
         (-3.40, 29.70), (-3.30, 2.82)]
W = 53.73                  # the east face's flat length (A to B)
D = 32.72                  # the depth, east to west face

# The podium (OSM way 13333747), counter-clockwise: the south wall, the bay arc, the garage walls.
PODIUM = [(-10.88, 49.45), (-12.44, -52.48), (-4.04, -47.87), (6.12, -40.80), (16.23, -30.25),
          (29.63, -16.03), (44.83, -4.37), (48.24, -4.86), (52.67, -4.96), (54.94, -4.28),
          (55.70, -4.06), (60.25, -2.43), (64.04, 0.30), (66.14, 2.46), (68.86, 7.96),
          (74.33, 9.60), (74.40, 45.77), (57.42, 45.79), (55.73, 46.76), (52.54, 46.69),
          (9.34, 45.83), (9.19, 49.08)]
ARC = range(1, 15)         # the podium's vertices from the south end of the bay arc to the north end

# --- Heights (m) -----------------------------------------------------------------------------
LOBBY = 6.5                # the podium's glazed ground storey
PED = 57.0                 # the podium's roof: 18 levels
PED_FL = (PED - LOBBY) / 17
FL = 3.05                  # a tower storey
BELT_AT = PED + 26 * FL    # 136.3: the plant floor with its louvres
BELT_H = 3.0
CROWN_AT = BELT_AT + BELT_H + 34 * FL      # 244.0: the blind plant floors under the cap
ROOF = 252.0
CAP = 0.7                  # the pale cap's thickness
MAST = 265.0

# --- Colours (sRGB) ------------------------------------------------------------------------------
GLASS = (30, 44, 66)       # the blue vision glass
SPANDREL = (42, 54, 70)    # opaque panels at each floor
MULLION = (150, 156, 164)
PIER = (178, 160, 140)     # taupe concrete between the balcony bays
SLAB = (216, 206, 190)     # the balconies' cream edges
RAIL = (104, 128, 140)     # glass rails
DOOR = (20, 28, 40)
PLANT = (170, 166, 158)    # the blind plant storeys
LEDGE = (226, 224, 218)    # the belt's ledges and the cap
LOUVRE = (176, 176, 172)
HOTEL_SLAB = (232, 232, 230)
HOTEL_GLASS = (92, 150, 178)
GARAGE_BAND = (198, 196, 190)
GARAGE_SCREEN = (86, 90, 94)
BLUE_LED = (70, 120, 255)
GREEN_LED = (70, 255, 130)
WARM = (255, 200, 140)
PAVING = (190, 186, 176)

# --- How build.py places it --------------------------------------------------------------------------
# The east face's corners (OSM way 918579004, game metres); into the lot is west.
SITE = {"front_south": [-7337.14, -87.56], "front_north": [-7324.00, -139.65],
        "back_hint": [-7390.0, -100.0]}
LOT = [-20.0, -60.0, 82.0, 56.0]           # the podium and the sidewalks round it
FOOTPRINT = [-12.5, -52.5, 74.5, 49.5]
NEON_BRIGHTNESS = 5.0
PREVIEWS = {
    "front": dict(eye=(W / 2 + 6, -520.0, 130.0), at=(W / 2 + 6, 0, 130.0), fov=24, night=False),
    "threequarter": dict(eye=(-220.0, -330.0, 60.0), at=(30.0, 10.0, 110.0), fov=40, night=False),
}


def lights():
    """[dict], in the frame: the game's lights."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(float(v), 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(float(v), 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    # The hotel's glazed ground storey spills warm light onto Brickell Bay Drive.
    for i in range(1, 13):
        a, b = np.array(PODIUM[i]), np.array(PODIUM[i + 1])
        c = (a + b) / 2
        t = (b - a) / np.linalg.norm(b - a)
        n = np.array([t[1], -t[0]])
        if np.linalg.norm(b - a) < 8:
            continue
        rect((c[0] + n[0] * 1.2, c[1] + n[1] * 1.2, 5.6), (n[0], n[1], -0.5), np.linalg.norm(b - a) * 0.7, 1.0,
             WARM, 340, 14.0)
    # Green uplights at the arc's foot, as in the night photographs.
    for i in range(1, 13, 2):
        a, b = np.array(PODIUM[i]), np.array(PODIUM[i + 1])
        c = (a + b) / 2
        t = (b - a) / np.linalg.norm(b - a)
        n = np.array([t[1], -t[0]])
        rect((c[0] + n[0] * 1.6, c[1] + n[1] * 1.6, 0.3), (-n[0] * 0.2, -n[1] * 0.2, 1), 3.0, 0.3, GREEN_LED, 220, 12.0)
    # The crown's blue glow on its roof.
    for x, y in ((8.0, 4.0), (8.0, 28.0), (56.0, 6.0), (56.0, 28.0)):
        point((x, y, ROOF + 1.5), BLUE_LED, 260, 9.0)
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
