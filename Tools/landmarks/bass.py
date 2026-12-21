"""The Bass Museum of Art, 2100 Collins Avenue (2121 Park Avenue), Miami Beach, as it
is today: the keystone Art Deco John Collins Memorial Library and Art Center
(Russell T. Pancoast, 1930; sculptor Gustav Boland), facing Collins Park, with
Arata Isozaki's white-stucco additions behind and beside it (2001, reworked by
David Gauld in 2017) rising to a glass clerestory over Park Avenue.

Its geometry is modelled in Blender (bass_blender.py, which writes
models/bass_geo.npz); this holds its dimensions, place and lights, and hands the
mesh to build.py.

  Tools/roads/.venv/bin/python -I Tools/textures/bass_maps.py
  blender -b --factory-startup -P Tools/landmarks/bass_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py bass

Sources
  - footprint: OpenStreetMap way 483322279 (Bing-traced, "height" 16.4): turned into
    the building's own frame (its walls run along bearing 20.5 degrees, parallel to
    Park Avenue), the library front 60 m long on Collins Park, 13 m deep, a stem of
    19 m behind its middle, the white additions behind that;
  - the library's front: Wikimedia Commons photographs (the Bass Museum, the
    entrance, "Miami Beach - Bass Museum of Art Building", 500px "The Bass Museum"
    2014 with the GOLD banners, the 1930s postcard), scaled by the pylons' 5.1 m
    (OSM's plan steps of the front), the 1.6 m door pair and the windows;
  - the additions: Google Street View of August 2026 from Park Avenue (panoramas at
    2100, 2160 Park Ave), each pixel taken as a ray: the tall block's clerestory top
    at 14.2 m (camera 2.5 m up, 12 m from its corner), its west wall skewed 11
    degrees off Park Avenue as OSM draws it; the stone wall along the sidewalk, the
    reflecting pool beside the Bass Creativity Center door;
  - colours and weathering: those photographs (cream keystone with salmon iron
    stains, white stucco, blue-green clerestory glass, terracotta-red lanterns).
Estimates: every height on the front (pylons 9.4 m, the upper mass 9.9 m, the porch
7.4 m, the wings 5.6 m: from the photographs' proportions, good to about 0.5 m), the
relief carving's detail, the depth of everything behind the front, the back of the
SW wing's loggia, the roofs, the white blocks' window layout and the park's planting.

The frame: x along the front from its south-south-west corner (to the right as one
faces it from the park), y into the lot (west-north-west, towards Park Avenue), z up
from the plaza (metres). The front is not one plane: the pylons stand at y 0.6, the
entrance's piers at 1.6, the wings at 2.9 and 3.5.
"""
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "bass_geo.npz")

# --- Plan (m) ------------------------------------------------------------------------
W = 60.0                  # the front, wing end to wing end (OSM)
MID = 29.65               # the entrance's axis
D = 56.0                  # to Park Avenue's stone wall

SW_WING = (0.0, 18.3)     # the low south-west wing
NE_WING = (41.0, 59.6)    # the low north-east wing
PYL_L = (18.3, 23.4)      # the pylons either side of the entrance
PYL_R = (35.9, 41.0)
ENT = (23.4, 35.9)        # the entrance block between them
WING_Y = {"sw": 3.5, "ne": 2.9}
PYL_Y = 0.6               # the pylons' front
ENT_Y = 1.6               # the entrance block's piers
BAY_Y = 2.9               # the side bays' back wall
DOOR_Y = 3.3              # the door recess's back wall
BACK_Y = 13.0             # the library's back (the wings and the front block)

# the entrance, left to right (x): pier, bay, pier, door recess, pier, bay, pier
BAYS = [(24.75, 26.95), (32.35, 34.55)]
DOOR = (28.5, 30.8)
STAIR = (24.0, 35.8)
RISERS = 6
RISER = 0.14
TREAD = 0.38
PORCH = RISERS * RISER    # the porch floor above the plaza

# --- Heights above the plaza (m) -----------------------------------------------------
WING_TOP = 5.6
PYLON_TOP = 9.4
MASS_TOP = 9.9            # the upper mass above the porch
PORCH_TOP = 7.4           # the entrance block's parapet
RECESS_TOP = 5.6          # the bays' and door's lintel underside
PANEL = (5.75, 6.8)       # the relief panels above the bays
WIN_PYLON = (1.85, 4.95)  # the pylons' windows
WIN_W = 1.25
CLERE = (8.55, 9.05)      # the small high windows in the upper mass
STAGE = 4.0

# --- The white additions (Isozaki): plan polygons (x, y) and heights -----------------------
STEM = (19.2, 13.0, 38.4, 26.0, 8.4)       # the library's rear hall, stone
BAND = (26.0, 26.0, 63.0, 38.4, 9.0)       # the gallery that ties them
NE_ARM = (51.9, 19.4, 73.9, 26.0, 6.4)
WEST = (24.0, 38.4, 34.7, 55.9, 10.0)
NORTH = [(41.4, 38.5), (40.1, 46.4), (78.6, 54.0), (80.9, 42.2), (63.0, 38.8)]
NORTH_TOP = 14.2          # to the clerestory's top (Street View)
NORTH_WALL = 11.1         # the wall below the glass band

# --- Colours (sRGB) --------------------------------------------------------------------------
WARM = (255, 196, 140)
FLOOD = (255, 212, 160)

# --- How build.py places it -------------------------------------------------------------
# The front's south end is at the building frame's origin (OSM's footprint rotated to
# bearing 20.5 degrees, see above); the model's +x runs 60 m along it, +y towards Park
# Avenue (west-north-west).
SITE = {"front_south": [-1243.437, -3813.717], "front_north": [-1222.425, -3869.918],
        "back_hint": [-1270.398, -3855.826]}
LOT = [-6.0, -52.0, W + 30.0, D + 1.5]
FOOTPRINT = [0.0, -2.4, 81.0, D]
NEON_BRIGHTNESS = 6.0

# the park's furniture (estimated): lamp posts, queen palms (x, y, height, seed), shrubs
LAMPS = [(9.0, -10.0), (21.5, -10.0), (37.8, -10.0), (50.5, -10.0)]
PALMS = [(6.0, -7.0, 8.6, 1), (13.0, -14.0, 9.4, 2), (3.0, -17.0, 8.0, 3), (46.0, -9.0, 9.0, 4),
         (53.0, -15.0, 8.4, 5), (59.0, -6.0, 9.6, 6), (-2.0, -4.0, 7.6, 7), (66.0, -12.0, 8.8, 8)]
SHRUBS = [(2.5, 2.3, 1.2, 0.5, 0.9, 11), (9.0, 2.3, 1.4, 0.5, 0.9, 12), (15.0, 2.3, 1.2, 0.5, 0.9, 13),
          (45.0, 2.3, 1.2, 0.5, 0.9, 14), (52.0, 2.3, 1.4, 0.5, 0.9, 15), (57.0, 2.3, 1.1, 0.5, 0.9, 16)]
PREVIEWS = {
    "front": dict(eye=(MID, -150.0, 6.0), at=(MID, 0, 6.0), fov=14, night=False),
    "threequarter": dict(eye=(W + 25, -45, 2.5), at=(35, 10, 7.0), fov=44, night=False),
}


def lights():
    """[dict], in the frame: the game's lights."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(v, 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    # the two terracotta lanterns by the door, and the lamp in the doorway
    for x in (DOOR[0] - 1.1, DOOR[1] + 1.1):
        point((x, ENT_Y - 0.55, PORCH + 3.25), WARM, 160, 5.0)
    rect((MID, DOOR_Y - 0.2, PORCH + 4.4), (0, -0.1, -1), 2.0, 0.6, WARM, 220, 6.0)
    # flood lights from the steps up the pylons and the reliefs
    for x in (PYL_L[0] + 2.5, PYL_R[0] + 2.5):
        rect((x, PYL_Y - 0.9, 0.12), (0, 0.25, 1), 1.0, 0.3, FLOOD, 360, 9.0)
    for x in (BAYS[0][0] + 1.1, MID, BAYS[1][0] + 1.1):
        rect((x, ENT_Y - 0.3, PORCH + 0.08), (0, 0.3, 1), 1.6, 0.3, FLOOD, 260, 7.0)
    # the banners in the bays
    for a, b in BAYS:
        rect(((a + b) / 2, BAY_Y - 0.3, 5.1), (0, -0.6, -0.5), 1.6, 0.4, (255, 235, 205), 120, 4.0)
    # the park's lamp posts light the pale plaza
    for x, y in LAMPS:
        point((x, y, 3.3), (214, 222, 236), 110, 12.0)
    return out


def build():
    """The Blender geometry as a kit.Mesh, with the lights."""
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if not name.endswith("_P"):
            continue
        kind = name[:-2]
        P, N, C = (data[kind + s].astype(float) for s in ("_P", "_N", "_C"))
        U = world_uv(P)
        m.parts[kind] = (list(P), list(N), list(U), list(C))
    m.lights = lights()
    return m


def world_uv(P):
    """World-metre UVs along each face's main axis (as kit.Mesh._uv projects them)."""
    t = P.reshape(-1, 3, 3)
    flat = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    flat = np.repeat(flat, 3, 0)
    ax = np.abs(flat)
    up = (ax[:, 2] >= ax[:, 0]) & (ax[:, 2] >= ax[:, 1])
    side = ~up & (ax[:, 0] >= ax[:, 1])
    front = ~up & ~side
    U = np.zeros((len(P), 2))
    U[up] = P[up][:, [0, 1]]
    U[side] = np.stack([P[side, 1] * np.where(flat[side, 0] > 0, 1, -1), -P[side, 2]], 1)
    U[front] = np.stack([P[front, 0] * np.where(flat[front, 1] > 0, -1, 1), -P[front, 2]], 1)
    return U
