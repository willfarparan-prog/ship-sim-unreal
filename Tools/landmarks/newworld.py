"""New World Center, 500 17th Street, Miami Beach: Frank Gehry's home for the New
World Symphony (America's Orchestral Academy), built 2008-2010 and opened 26 January
2011. A white, stacked and folded concrete-and-stucco box whose east face, toward
the Miami Beach SoundScape park, is a glass wall 80 ft (24.4 m) high, steel mullions
standing proud of it and heavy round steel columns carrying it at the foot; the
rehearsal and performance spaces show through it as pale, tilted shapes. Beside the
glass runs a 7,000 sq ft blank white wall on which concerts are projected for the
park (the "wallcast"), a wavy white canopy and a folded white box mark the entrance,
and white vessels and boxes crowd the roof.

Its geometry is modelled in Blender (newworld_blender.py, which writes
models/newworld_geo.npz); this holds its dimensions, place and lights, and hands the
mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/newworld_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py newworld

Sources
  - footprint: OpenStreetMap way 277037894 (concert_hall, 500 17th Street, opened
    2011-01-26): 91.2 m along the park (east) face and 43.5 m deep; the Pennsylvania
    Avenue garage (way 277037896, Herzog & de Meuron) stands 13 m behind it, the
    park (way 425041205) in front;
  - the roof plan and the position of the entrance, the wallcast wall, the skylights
    and the roof forms: Esri World Imagery, nadir, zoom 20 (looked at and measured,
    no texture taken);
  - the facade: Wikimedia Commons "Miami New World Center" (a stitched panorama of the
    east face), "New World Center main entrance and lobby", "New World Center - Image01 /
    Image02" (night, the glass wall and the entrance canopy from the south), "New World
    Center and park", "New World Center people watching wallcast" and "... wallcast with
    Johannes Moser playing": 2.0 m panes in a grid of steel mullions, a bay of two panes
    between slim vertical blades, round steel columns at the foot, the sign
    "NEW WORLD CENTER" in white letters on the glass about 16 m up, a wavy white
    canopy over the doors and a tilted white folded box beside it;
  - the sizes: the glass wall is 80 ft (ArchDaily/Wikipedia), the wallcast screen
    7,000 sq ft (36 m wide x 17.5 m is 630 m2), the building 100,641 sq ft in all.
Estimates (no drawings are public): the roof's heights and the shapes of its
vessels and boxes (read from the panorama's skyline and the aerial's shadows), the
canopy's and the folded box's sizes, the positions of the columns, the depth of the
mullions, the west and north walls (seen only from above), what is behind the glass,
the interior tint of the panes, and the lamps in the park.

The frame: x along the east (park) face from its south end, y west into the lot (the
east face at 0), z up from the plaza (metres). The east face runs 0.6 degrees west of
north.
"""
import os
import random

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "newworld_geo.npz")

# --- Plan (OSM way 277037894, in the frame) ----------------------------------------------
W = 91.22                  # the east face, south corner to north corner
D = 43.47                  # the depth, east face to the west wall
GLASS_END = 55.0           # the glass wall runs from x = 0 to here; the wallcast wall from here to W

# --- Heights (m) -----------------------------------------------------------------------------
GLASS_H = 24.4             # 80 ft
ROOF = 25.2                # the main roof deck, over the glass block
NORTH_ROOF = 17.6          # the wallcast wall's height and the north block's roof
LOBBY_H = 8.4              # the ground-floor glazing, up to the first heavy beam
PANE_W = 2.0
PANE_H = 1.55
BAY = 4.0                  # two panes between the steel blades

# --- Colours (sRGB) ---------------------------------------------------------------------------
WHITE = (236, 235, 230)    # the stucco
WHITE_WARM = (240, 236, 226)
STEEL = (96, 100, 104)     # mullions, columns: weathered stainless
STEEL_LIGHT = (176, 180, 184)
GLASS = (128, 160, 178)
GLASS_WHITE = (206, 214, 214)   # a pane that has one of the interior's white shapes behind it
PAVING = (246, 245, 242)
LAWN = (236, 246, 232)
WARM = (255, 204, 148)
SCREEN = (150, 190, 255)
PINK = (255, 150, 205)

# --- How build.py places it --------------------------------------------------------------------------
# The east face's corners (OSM way 277037894, game metres); into the lot is west.
SITE = {"front_south": [-1576.78, -3164.75], "front_north": [-1577.77, -3255.96],
        "back_hint": [-1700.0, -3210.0]}
LOT = [-9.0, -50.0, W + 8.0, D + 1.0]      # the building, the plaza and the park's near lawn
FOOTPRINT = [-1.0, -16.0, W + 1.0, D]
NEON_BRIGHTNESS = 6.0
PREVIEWS = {
    "front": dict(eye=(W / 2 + 8, -95.0, 12.0), at=(W / 2 - 8, 0, 11.0), fov=52, night=False),
    "threequarter": dict(eye=(-55.0, -75.0, 20.0), at=(30.0, 5.0, 12.0), fov=48, night=False),
}


def palms():
    """[(x, y, scale, yaw)]: the palms of the plaza and the lawn, in the frame (y negative
    is out toward the park)."""
    rng = random.Random(1701)
    out = []
    # a grove of slender palms in front of the glass, in the clusters the panorama shows
    for cx, cy, n in ((8.0, -12.0, 4), (19.0, -16.0, 3), (62.0, -12.0, 2), (75.0, -14.0, 3), (87.0, -11.0, 2),
                      (-4.0, -12.0, 3)):
        for k in range(n):
            out.append((cx + rng.uniform(-3.5, 3.5), cy + rng.uniform(-3.2, 3.2), rng.uniform(1.7, 2.3), rng.uniform(0, 360)))
    # the park: palms scattered over the lawn
    for _ in range(22):
        x = rng.uniform(-6.0, W + 8.0)
        y = rng.uniform(-22.0, -46.0)
        out.append((x, y, rng.uniform(1.6, 2.3), rng.uniform(0, 360)))
    return out


def lamp_posts():
    """[(x, y)]: the park's tall lamp posts along the plaza's edge."""
    return [(x, -16.5) for x in (-4.0, 12.0, 28.0, 44.0, 60.0, 76.0, 92.0)]


def lights():
    """[dict], in the frame: the game's lights."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(float(v), 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(float(v), 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    # The lobby and the rooms above glow behind the glass and spill onto the plaza.
    for x in (7.0, 20.0, 33.0, 46.0):
        rect((x, 0.6, 5.0), (0.0, -1.0, -0.12), 12.0, 1.2, WARM, 520, 20.0)
        rect((x, 0.6, 13.0), (0.0, -1.0, -0.30), 12.0, 1.2, WARM, 620, 26.0)
    # The wallcast: the projected picture lights the lawn.
    rect((73.0, -0.6, 9.0), (0.0, -1.0, -0.22), 28.0, 8.0, SCREEN, 900, 34.0)
    # The entrance canopy is lit pink from below and warm from the doors.
    rect((44.0, -3.0, 4.2), (0.0, 0.0, -1.0), 11.0, 4.5, PINK, 420, 6.0)
    point((44.0, 0.6, 3.0), WARM, 320, 10.0)
    # The columns are washed from their feet.
    for x in (2.5, 11.2, 19.9, 28.6, 37.3, 46.0):
        point((x, -2.1, 0.5), (200, 214, 255), 150, 8.0)
    # Lamp posts: warm light on the plaza.
    for x, y in lamp_posts():
        point((x, y, 6.2), WARM, 260, 12.0)
    # The north canopy.
    point((94.0, 23.0, 5.6), WARM, 300, 11.0)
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
    for x, y, s, yaw in palms():
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm", "at": [x, y, -0.2], "yaw": yaw, "scale": s})
    # a roof garden on the north block and shrubs along the wallcast wall's foot
    rng = random.Random(77)
    for _ in range(7):
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm",
                        "at": [rng.uniform(52.0, 72.0), rng.uniform(19.0, 38.0), NORTH_ROOF - 0.1], "yaw": rng.uniform(0, 360),
                        "scale": rng.uniform(1.2, 1.7)})
    for x in np.arange(58.0, 90.0, 3.6):
        m.props.append({"kind": "TropicalPlants_17", "at": [float(x), -1.3, 0.62], "yaw": (x * 71) % 360, "scale": 0.40})
    return m
