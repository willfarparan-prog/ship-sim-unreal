"""Miami-Dade Cultural Center, 101 West Flagler Street, Miami: Philip Johnson with
John Burgee, opened 1983-84. A tile-roofed Mediterranean citadel on a raised plaza:
the Main Library (west), the history museum's North Building (once the Historical
Museum of Southern Florida, "Museum of Miami" on its 2026 banners) and South Building
(once the Center for the Fine Arts, later Miami Art Museum), a stepped, arcaded ramp
along Flagler Street over a pool court, a second ramp on NW 1st Street, the grand
stair, the skybridges, and the plaza of buff and brick-red quarry tile laid in
Johnson's crosshatch. Shown as it is today (Street View, August 2026).

Its geometry is modelled in Blender (cultural_center_blender.py, which writes
models/cultural_center_geo.npz); this holds its place, dimensions and lights, and
hands the mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/cultural_center_blender.py -- --render day night street plaza
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py cultural_center

Sources (looked at and measured from; no textures taken)
  - plan: OpenStreetMap ways 294683752 (library), 311357449 (north museum), 436041128
    (south museum), 463464161, 463464166, 648249520 (plaza), 463464157 (steps), and
    Google's 2026 aerial, which agree on the library to 0.2 m (62.4 x 81.0);
  - heights and openings: a camera solve over eight Street View frames (August 2026)
    tied to that plan. The frames disagreed by up to 5 % in height and were brought
    together on the stone base, which every one of them shows (5.05 m);
  - the facades' rhythm: a 4.62 m bay, 13 on Flagler Street, 17 on the plaza, with
    windows on its halves;
  - the plaza, the balconies and the pavilion: public panoramas on the plaza (2018 on);
    the tile pattern was counted tile by tile (a 28-tile repeat of six-inch tile).
Estimates: every depth and projection, the plaza's level (+-0.3 m), roof slopes, the
overall height scale (+-3 %), NW 1st Street's ramp (+-0.5 m, one frame), the pool
court's levels, the garden court and the roofs' plant, the library's rear doors, the
far ends of the two skybridges, planting, small print, and all the lights at night (no
night photograph was used).

The frame: x east along Flagler Street from the library's south-west corner, y north
into the block, z up from the sidewalk (metres).
"""
import math
import os
import random

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "cultural_center_geo.npz")

# --- Plan ----------------------------------------------------------------------------------
W, D = 148.5, 86.0
LW, LD = 62.4, 81.0                      # the library
BAY = 4.62
NORTH = (95.5, 148.2, 62.0, 81.5)        # the museum's North Building (x0, x1, y0, y1)
SOUTH = (116.2, 148.6, 15.3, 45.1)       # and its South Building
LOW = (94.9, 116.2, 15.3, 26.3)          # the low block between ramp and plaza
RAMP = (68.4, 142.9, 2.0, 8.1)           # the ramp along Flagler Street
RAMP_ARCH0, RAMP_BAY = 71.5, 5.262       # its fourteen arches
RAMP_LEVEL = 89.93                       # level west of here, five steps down east of it
POOL_X, POOL_N = 74.0, 14.8
STAIR = (62.4, 68.4, 1.5, 13.05)
PAV = (69.4, 85.6, 71.4, 84.0)
NLOG = (67.2, 122.4, 82.6, 86.0)         # the ramp and loggia on NW 1st Street
CURB_S, CURB_W, CURB_N = -10.4, -4.6, 90.6

# --- Heights --------------------------------------------------------------------------------
PLAZA = 4.60
STONE = 5.05                             # the top of the stone base
SPRING, ARCH_HW = 7.40, 1.66
TALL = (12.30, 15.30, 0.58)              # the tall windows: sill, head, half width
FRIEZE = (19.02, 20.27, 0.30)            # the small windows under the eaves
EAVE = 20.95
M_EAVE = 16.35                           # the museums' eaves
S_EAVE = 15.70
RAMP_EAVE, RAMP_STEP, RAMP_TAN = 9.05, 0.86, 0.43

# --- Colours (sRGB, from the photographs) -----------------------------------------------------
CREAM = (233, 223, 203)
FRIEZE_C = (237, 221, 188)
WARM_WALL = (235, 219, 190)              # the ramp's and the plaza's yellower stucco
TRIM = (222, 210, 188)
KEYSTONE = (232, 226, 218)
TILE = (236, 252, 240)
BRONZE = (62, 50, 38)
IRON = (40, 36, 32)
GLASS = (46, 52, 58)
POT = (184, 92, 62)
AWNING = (178, 44, 38)
WARM = (255, 206, 150)

# --- How build.py places it --------------------------------------------------------------------
G0, A = (-8051.06, -1360.2), math.radians(1.1)


def game(x, y):
    """The frame's (x, y) in the game's metres (x east, z south)."""
    return [round(G0[0] + x * math.cos(A) - y * math.sin(A), 3), round(G0[1] - x * math.sin(A) - y * math.cos(A), 3)]


SITE = {"front_south": game(0, 0), "front_north": game(W, 0), "back_hint": game(0, 60)}
LOT = [-5.0, -10.5, 152.0, 91.0]
FOOTPRINT = [0.0, 0.0, 148.7, 86.0]
NEON_BRIGHTNESS = 5.0

LAMPS = [(66.9, 24.0), (66.9, 40.5), (66.9, 57.0), (78.6, 30.0), (78.6, 48.8), (78.6, 65.0), (91.0, 36.5), (91.0, 57.5), (105.0, 44.0), (104.0, 57.5)]


def ramp_floor(x):
    """The ramp's floor: level with the plaza, then down to the sidewalk."""
    return PLAZA - max(0.0, min(1.0, (x - RAMP_LEVEL) / (RAMP[1] - 0.6 - RAMP_LEVEL))) * (PLAZA - 0.12)


def lights():
    """[dict], in the frame: lanterns in the arcades, the plaza's lamps, a low wash on the fronts."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(v, 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    mid_s, mid_e = LW / 2, LD / 2
    for k in range(-6, 7, 2):                         # the lanterns behind the arches, every other bay
        point((mid_s + k * BAY, 2.6, PLAZA + 3.3), WARM, 70, 7.0)
    for k in range(-6, 9, 2):
        point((LW - 2.6, mid_e + k * BAY, PLAZA + 3.3), WARM, 70, 7.0)
    for x, y in LAMPS:
        point((x, y, PLAZA + 3.6), (255, 214, 160), 130, 13.0)
    for k in range(0, 14, 2):                         # down the ramp
        x = RAMP_ARCH0 + k * RAMP_BAY
        point((x, 5.0, ramp_floor(x) + 2.7), WARM, 55, 6.5)
    for y in (3.0, 9.5):                              # the grand stair
        point((65.4, y, 3.4 + 0.35 * y), WARM, 45, 7.0)
    for x in (98.5, 109.0):                           # the loggia by the south museum
        point((x, 28.6, PLAZA + 2.7), WARM, 60, 6.5)
    point((113.6, 34.0, PLAZA + 2.7), WARM, 60, 6.5)
    point((104.1, 64.2, PLAZA + 3.2), WARM, 80, 7.0)  # the north museum's doors
    for x in (73.0, 81.5):
        point((x, 72.6, PLAZA + 2.6), WARM, 50, 6.0)
    for x in (75.0, 88.0, 101.0, 114.0):              # NW 1st Street's loggia
        point((x, 84.4, (PLAZA if x < 100 else 3.2 if x < 106 else 1.0) + 2.4), WARM, 50, 6.0)
    for x in (31.0, 75.4, 100.6, 133.0):              # the street lamps' heads, over the sidewalks
        rect((x, -6.0, 9.1), (0.0, 0.15, -1.0), 0.6, 0.3, (255, 226, 186), 260, 14.0)
    for x in (24.0, 60.0, 98.6, 140.0):
        rect((x, 87.6, 9.1), (0.0, -0.15, -1.0), 0.6, 0.3, (255, 226, 186), 260, 14.0)
    # a faint wash up the library's two street fronts and the museum's corner, from the ground
    for x in (10.0, 31.2, 52.4):
        rect((x, -3.4, 0.4), (0.0, 0.42, 0.9), 2.4, 0.4, WARM, 150, 24.0)
    for y in (14.0, 40.5, 67.0):
        rect((-3.4, y, 0.4), (0.42, 0.0, 0.9), 2.4, 0.4, WARM, 150, 24.0)
    return out


# x, y, size (1 = about 8 m): the street trees round the library and the north museum
TREES = ([(x, -5.6, 1.08 + 0.05 * (i % 3)) for i, x in enumerate((9.5, 18.6, 27.8, 37.2, 46.4, 55.0))]
         + [(x, 88.3, 0.86 + 0.05 * (i % 3)) for i, x in enumerate((4.6, 13.0, 21.4, 30.6, 39.6, 47.0))]
         + [(x, 88.4, 0.70 + 0.04 * i) for i, x in enumerate((126.0, 131.5, 137.2))]
         + [(-3.0, y, 0.66 + 0.04 * i) for i, y in enumerate((30.0, 58.0, 70.0))])


def street_tree(i):
    """A street tree (as ingraham.py's): a slim leaning trunk forked at about 2.6 m, its limbs forked
    again; [(path, [radius])], and at the limbs' ends the game's Searsia boughs [(at, yaw, scale, piece)]."""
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
    fork = (x + rnd.uniform(-0.35, 0.35), y + rnd.uniform(-0.5, 0.5), 2.6 * k)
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


def props():
    """The street trees' leaves: the game's own Searsia boughs (Content/Plants, Poly Haven)."""
    return [{"mesh": "/Game/Plants/Searsia/SM_Searsia_%s.SM_Searsia_%s" % (c, c), "at": [round(float(v), 3) for v in at],
             "yaw": round(yaw, 1), "scale": round(k, 3)} for i in range(len(TREES)) for at, yaw, k, c in street_tree(i)[1] + [
                 ((a[0], a[1], a[2] - 0.15), y + 137, 0.88 * q, "ab"[p == "a"]) for a, y, q, p in street_tree(i)[1]]]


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
    m.props.extend(props())
    return m
