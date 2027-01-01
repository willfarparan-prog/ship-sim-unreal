"""Southeast Financial Center, 200 South Biscayne Boulevard (277 SE 2nd Street),
Miami: Skidmore, Owings & Merrill (Edward Charles Bassett, with Spillis Candela &
Partners), 1984. The 55-storey tower (233 m) of tan granite and dark tinted
glass, and the 15-storey garage across the plaza (the "Cube"). Built as it is
today: the plaza's glass-and-steel space frame came down in 2020-21 and is gone.

Its geometry is modelled in Blender (sefc_blender.py, which writes
models/sefc_geo.npz); this holds its dimensions, place and lights, and hands
the mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/sefc_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py sefc

Sources
  - footprint: OpenStreetMap way 398246359 (the tower: 233 m, 55 levels; its
    outline has the 1-bay notch at the south-east corner and the six-step
    staircase across the north-east corner), way 398246357 (the garage, 17
    levels incl. the banking hall), way 398246365 (the plaza's roof, the canopy
    that has been taken down);
  - the 15 ft (4.57 m) bay: the outline is exactly this grid: 7 bays along the
    east face, 8 along the south, 14 along the west, 6 steps of 1 x 1 bays at
    the north-east corner (each 4.7 x 4.4 m in OSM);
  - crown: Google Earth's 3D view (Feb 2025) from all four sides and from above:
    from the 43rd floor the south-east corner is cut away in a diagonal
    staircase, a step every two floors, 6 steps, the rest of the roof flat
    (Wikipedia: "distinctive setbacks begin at the 43rd floor");
  - the west face's granite spine (two bays wide, no windows, full height):
    Wikimedia Commons "Wachoviatowerback.jpg", "Wachovia Financial Center
    flat.jpg" and the Earth view from the west;
  - windows: Commons "Southeast Financial Center, southeast view looking up",
    "northeast view looking up 01", "Wachovia tower closeup front": 9 ft
    floor-to-ceiling tinted glass in a 2 x 2 bronze-mullioned frame, granite
    spandrels and piers, recessed about 0.3 m;
  - floors: 55 storeys to a roof 233 m (OSM, CTBUH); 4.11 m a typical storey
    (13'6") with two 6.1 m storeys of lobby: 12.2 + 53 x 4.11 = 230.0 m to the
    roof deck;
  - garage: Commons "Wachovia Financial Center from the south.jpg": grey granite
    panels pierced by small cross-barred square windows on a 3.5 m grid, a
    glazed banking hall at the foot, a row of plain windows under the roof.
Estimates: the granite's colour (from sunlit and shaded photos), the depth of the
reveals, the lobby glazing (seen only from below), the garage's height (62 m
from its window rows) and its window grid, the roof equipment, the terrace
parapets. The crown's terraces are read from oblique 3D views, not drawings.

The frame: x north along the east face from its south end, y west into the lot
(the east face at 0), z up from the sidewalk (metres).
"""
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "sefc_geo.npz")

# --- Plan: a grid of 15 ft bays ---------------------------------------------------------
M = 4.572                 # the bay
COLS, ROWS = 9, 14        # bays west (a = 0 at the east face) and north (b = 0 is the south row, x -M..0)
W = 7 * M                 # the east face: 7 bays (OSM: 32.04 m)
D = 9 * M                 # the tower's depth, east face to west face
NOTCH = (0, 0)            # the south-east corner cell is missing
STAIR = 6                 # the north-east corner's steps (cells with a < b - 7 are missing)


def present(a, b):
    if not (0 <= a < COLS and 0 <= b < ROWS):
        return False
    if (a, b) == NOTCH:
        return False
    return not (a < b - 7)


# --- Storeys ---------------------------------------------------------------------------
FLOORS = 55
LOBBY = 6.1               # storeys 1 and 2
FL = 4.11                 # storeys 3 to 55
ROOF_DECK = 2 * LOBBY + (FLOORS - 2) * FL     # 230.0
PARAPET = 1.15
SCREEN_TOP = 232.4
MAST_TOP = 233.0
TERRACE_STEP = 2          # storeys a crown step
CROWN_S = 7               # cells with a + b >= 7 run to the top
LOWEST = FLOORS - TERRACE_STEP * (CROWN_S - 1)   # 43


def base(f):
    """Height of storey f's floor above the sidewalk (f = 1..FLOORS + 1)."""
    if f <= 1:
        return 0.0
    if f == 2:
        return LOBBY
    return 2 * LOBBY + (f - 3) * FL


def top_floor(a, b):
    """The storey a cell runs up to: the crown's diagonal staircase cuts the south-east corner."""
    s = a + b
    if s >= CROWN_S:
        return FLOORS
    return FLOORS - TERRACE_STEP * (CROWN_S - s)


# --- Windows ---------------------------------------------------------------------------
REVEAL = 0.30             # glass set back from the granite's face
SPANDREL = 1.05           # granite under a window
HEAD = 0.38               # and over it
PIER = 1.81               # between windows
WINDOW_W = M - PIER       # 2.76
WINDOW_H = FL - SPANDREL - HEAD
SPINE = (6, 7)            # the west face's bays without windows (b)

# --- The garage (the "Cube"), in the frame (OSM way 398246357) -------------------------
GARAGE = (-6.8, 78.4, 58.7, 135.0)      # x0, y0, x1, y1
GARAGE_H = 62.0
GARAGE_PITCH = 3.51
GARAGE_ROW = 3.05

# --- Colours (sRGB) --------------------------------------------------------------------
GRANITE = (176, 176, 172)
GRANITE_DARK = (74, 70, 68)     # the polished band over the lobby, plinths
GLASS = (22, 34, 56)
MULLION = (38, 36, 36)
ROOF_C = (172, 172, 168)
GARAGE_C = (160, 156, 148)
WARM = (255, 200, 140)

# --- How build.py places it -----------------------------------------------------------------
# OSM's east face: (-7038.194, -1101.661) to (-7038.632, -1133.702).
SITE = {"front_south": [-7038.19, -1101.66], "front_north": [-7038.63, -1133.70],
        "back_hint": [-7090.0, -1128.0]}
LOT = [-14.0, -16.0, 13 * M + 7.0, 141.0]
FOOTPRINT = [-M, 0.0, 13 * M, 135.0]
NEON_BRIGHTNESS = 6.0
PREVIEWS = {
    "front": dict(eye=(W / 2 + 12, -420.0, 118.0), at=(W / 2 + 12, 0, 118.0), fov=30, night=False),
    "threequarter": dict(eye=(-300.0, -330.0, 40.0), at=(25.0, 30.0, 115.0), fov=38, night=False),
}


def lights():
    """[dict], in the frame: the game's lights (the lobby's glow on the plaza and the street)."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    # The lobby's light on the sidewalk along the east face and the south side.
    for k in range(7):
        rect((k * M + M / 2, -0.2, 7.0), (0, -0.6, -0.5), 3.0, 1.0, WARM, 320, 14.0)
    for k in range(1, 9):
        rect((-M - 0.2, k * M + M / 2, 7.0), (-0.6, 0, -0.5), 3.0, 1.0, WARM, 260, 14.0)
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
