"""Trinity Episcopal Cathedral, 464 NE 16th Street, Miami, at N Bayshore Drive (the
parish founded 1896, the city's first; this church designed by H. Hastings Mundy in
1922-23, finished 1925; the cathedral since 1970; on the National Register since
1980). Romanesque Revival after St Gilles near Nimes: warm cream stucco, a gabled
west front with a rose window behind a great cross, blind arcades under raked
copings, a porch of three round arches on Corinthian columns with mosaics in their
tympana, a ten-bay nave with aisles, a faceted apse, a bracketed bell tower to the
south and an eight-sided stair turret to the north. The roofs are copper-coloured
standing-seam metal today.

Its geometry is modelled in Blender (trinity_cathedral_blender.py, which writes
models/trinity_cathedral_geo.npz); this holds its place, dimensions and lights, and
hands the mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/trinity_cathedral_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py trinity_cathedral

Sources (looked at and measured from; no textures taken)
  - footprint: OpenStreetMap way 435577886 (height 28.3 m). Its south-east wing (the
    parish hall) and the building east of it are gone: today's aerial has lawn and
    parking there, so they are not modelled;
  - dimensions: a camera solve over nine Google Street View frames from three
    panoramas (N Bayshore Drive Oct 2026, NE 16th Street Aug 2026 and Jul 2022),
    tied to OSM and to Google's 2026 aerial: positions within 0.4 m, the front
    symmetric about its axis to 0.1 m;
  - Wikimedia Commons, category "Trinity Episcopal Cathedral, Miami" (the front, the
    north doorway, the mosaics);
  - the National Register nomination 80000945 (ten bays, about 140 ft long, 70 ft
    high; N Bayshore Drive raised 1977).
Estimates: every depth and projection, the height datum (+-0.3 m) and the overall
scale (+-2%), the ridge, the south side and the east side's hidden faces (mirrored
from the north), the mosaics' figures and the carvings' subjects (my own
compositions in the real ones' layout), the small print on the signs, planting,
and the lights at night (from one night photograph: the front is washed warm cream by
floodlights in the beds before it, the doors glow, the tower and the sides stay dark).

The frame: x south from the nave's axis (north is negative), y east from the west
front (N Bayshore Drive at -y), z up from the foot of the front steps (metres).
"""
import math
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "trinity_cathedral_geo.npz")

# --- Plan and heights (measured unless the docstring says estimated) --------------------------
W = 10.0                       # only SITE's baseline along the front (build.py scales by it)
D = 56.0
FLOOR = 0.80                   # the terrace at the doors
NAVE_X, AISLE_X = 7.37, 9.20   # the clerestory's and the aisles' walls, either side of the axis
NAVE_EAVE, NAVE_RIDGE = 14.9, 19.9
AISLE_EAVE = 8.5
BAY, BAY0 = 5.02, 0.95         # ten bays: window centres at BAY0 + k * BAY
EAST = 47.9                    # the east gable's wall
GABLE_Y, PORCH_Y, PIER_Y, TURRET_Y = -0.7, -2.8, -3.6, -1.1
ROSE_Z, ROSE_R = 11.36, 2.99
APSE_Y, APSE_R, DRUM_R = 49.0, 7.65, 5.87
TOWER = (14.55, 19.65, 0.0, 5.2)
TOWER_TOP = 28.3

# --- Colours (sRGB, from the photographs) ------------------------------------------------------
CREAM = (232, 220, 200)
TRIM = (236, 226, 209)
SHADE = (222, 208, 184)        # the back of the blind arcades and niches
COPPER = (166, 106, 78)
COPPER_DARK = (150, 100, 78)   # the tower's skirt, weathered browner
PIPE = (170, 104, 70)
GLASS = (46, 52, 62)
ALU = (196, 198, 198)
IRON = (34, 33, 34)
NAVY = (30, 38, 84)
WARM = (255, 206, 150)

# --- How build.py places it ----------------------------------------------------------------------
G0, A = (-6940.0, -3142.65), math.radians(0.45)


def game(x, y):
    """The frame's (x, y) in the game's metres (x east, z south)."""
    return [round(G0[0] + x * math.sin(A) + y * math.cos(A), 3), round(G0[1] + x * math.cos(A) - y * math.sin(A), 3)]


SITE = {"front_south": game(0, 0), "front_north": game(W, 0), "back_hint": game(0, 40)}
LOT = [-25.0, -17.0, 29.0, 60.0]
FOOTPRINT = [-14.4, -10.7, 19.8, 56.0]
NEON_BRIGHTNESS = 6.0


def lights():
    """[dict], in the frame: the front's floodlights, the porch, the doors, a lantern at each side door."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(v, 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    # the twin floodlights in the two front beds
    for x in (-1.75, 2.85):
        rect((x, -8.6, 1.35), (0.0, 0.80, 0.60), 0.8, 0.4, WARM, 220, 30.0)
    # the little floods on the porch roof, up the gable and the rose
    for x in (-3.6, 3.6):
        rect((x, -2.2, 7.5), (-0.14 * x / 3.6, 0.42, 0.90), 1.6, 0.3, WARM, 65, 15.0)
    for x in (-9.6, 9.6):
        rect((x, -6.0, 1.2), (-0.12 * x / 9.6, 0.62, 0.78), 0.8, 0.4, WARM, 70, 20.0)
    # under each arch, and through the glass doors
    for x in (-4.36, 0.0, 4.36):
        point((x, -2.95, 3.35), WARM, 24, 4.5)
        rect((x, -2.35, 2.2), (0.0, -1.0, -0.25), 1.7, 2.2, (255, 196, 132), 36, 7.0)
    point((-10.3, 46.6, 3.7), WARM, 45, 6.0)       # the door at 464
    point((-12.0, 26.9, 4.0), WARM, 48, 6.0)       # the north porch
    point((13.1, 31.4, 3.4), WARM, 42, 6.0)        # the garden door
    return out


def build():
    """The Blender geometry as a kit.Mesh, with the lights."""
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if name.endswith("_P"):
            kind = name[:-2]
            P, N, C, U = (data[kind + s].astype(float) for s in ("_P", "_N", "_C", "_U"))
            m.parts[kind] = (list(P), list(N), list(U), list(C))
    m.lights = lights()
    return m
