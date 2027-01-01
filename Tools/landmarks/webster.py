"""The Webster, 1220 Collins Avenue, Miami Beach, as it is today: the 1939 Hotel
Webster by Henry Hohauser, now The Webster's shop.

Its geometry is modelled in Blender (webster_blender.py, which writes
models/webster_geo.npz); this holds its dimensions, place and lights, and hands
the mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/webster_blender.py
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py webster

Sources:
  - footprint: OpenStreetMap way 255402013 (13.2 m on Collins, 40.2 m deep);
  - front: measured (not traced or textured) off Google Street View of August
    2026 from two camera positions, solved for camera and dimensions together
    (both fit to 3 pixels);
  - roof top: Miami-Dade County's 16.7 m;
  - night: photographs on the web showing the pink tube neon at the corners and
    the pale blue sign.
Depths behind the front plane, the back and most of the side windows are
estimates.

The frame: x along the front from its south corner, y into the lot, z up from
the sidewalk (metres).
"""
import math
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "webster_geo.npz")

# --- Dimensions (m), from the Street View solve -----------------------------------
W = 13.2                 # the frontage (OSM)
D = 40.2                 # the depth (OSM)
MID = W / 2
PORCH_DEPTH = 2.0        # its back wall behind the front plane
PORCH_TOP = 4.45         # the openings' heads
PORCH_SPRING = 3.45      # where the scalloped brackets start
# The porch's openings in the front: side, entrance, side.
OPENINGS = [(1.2, 3.9), (5.05, 8.15), (9.3, 12.0)]
BELT = 4.78              # the double moulding over the porch
CANOPY = dict(half=3.3, depth=1.66, z0=4.6, z1=6.1, n=2.4)   # the bowed marquee (a superellipse in plan)
FLOOR2, FLOOR3 = (6.34, 8.01), (9.69, 11.37)                  # window sill and head
SIDE_WINDOWS = (1.36, 3.38)                                   # the south pair; the north mirrors it
CENTRE_WINDOWS = (5.56, 7.6)
PANEL = (8.15, 9.63)     # the carved panel between the centre windows
CENTRE = (3.42, 9.78)    # the raised middle
RECESS = (5.12, 8.24, 13.22)     # its splayed recess: x0, x1, head
BORDER = (4.11, 4.53)    # the south carved band (the north mirrors it)
BORDER_TOP = (13.47, 13.9)
ZIGZAG = (12.3, 12.62)
WING_PARAPET = 13.75
CENTRE_PARAPET = 14.62
STRIPES = ([11.94, 12.34, 12.77], [8.49, 8.89, 9.26])         # the neon rails at the corners
STRIPE_LENGTH = 1.32     # along the front from each corner
ROOF = 13.05

# The pink of the corner neon and the pale blue of the sign, as the night photos show them.
NEON_PINK = (255, 34, 132)
NEON_SIGN = (160, 220, 255)
WARM = (255, 188, 116)

# --- How build.py places it ---------------------------------------------------------
SITE = {"front_south": [-1393.86, -2264.82], "front_north": [-1391.76, -2277.88],
        "back_hint": [-1431.49, -2284.26]}
LOT = [-0.25, -4.3, W + 0.25, D + 0.3]     # with the sidewalk out to Collins' kerb
FOOTPRINT = [0.0, -CANOPY["depth"], W, D]
NEON_BRIGHTNESS = 9.0
PREVIEWS = {
    "front": dict(eye=(MID, -64.0, 9.0), at=(MID, 0, 9.0), fov=17, night=False),
    "threequarter": dict(eye=(W + 13, -21, 2.0), at=(MID - 1, 2, 8.0), fov=50, night=False),
}


def lights():
    """[dict], in the frame: the game's lights (they are what make the neon light anything)."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(v, 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    # The corner neon's glow on the wall.
    for zs in STRIPES:
        for x in (STRIPE_LENGTH / 2, W - STRIPE_LENGTH / 2):
            rect((x, -0.42, zs[1]), (0, 1, 0), STRIPE_LENGTH, 0.9, NEON_PINK, 22, 2.2)
        for x, side in ((-0.42, 1), (W + 0.42, -1)):
            rect((x, 0.55, zs[1]), (side, 0, 0), 0.9, 0.9, NEON_PINK, 12, 2.0)
    # The sign's own spill, and the raised middle washed from the canopy's top.
    rect((MID, -CANOPY["depth"] - 0.3, 5.35), (0, 1, 0), 3.6, 1.0, NEON_SIGN, 9, 2.0)
    rect((MID, -0.95, 6.2), (0, 0.35, 1), 4.4, 0.3, (226, 232, 255), 95, 9.5)
    # Collins' street lamps on the lower front: with no bounced light it goes black.
    for x in (2.2, W - 2.2):
        rect((x, -3.6, 4.0), (0, 1, -0.25), 2.0, 0.4, (214, 222, 236), 22, 6.0)
    # The porch: warm down-lamps over each bay, and the two wall sconces.
    for a, b in OPENINGS:
        rect(((a + b) / 2, 1.1, 4.34), (0, 0.15, -1), 1.6, 0.5, WARM, 130, 4.5)
    for x in (4.7, W - 4.7):
        point((x, PORCH_DEPTH - 0.22, 2.9), WARM, 35, 3.0)
    # The hedges' low lamps.
    for x in (2.3, W - 2.3):
        point((x, -1.45, 0.25), (255, 200, 140), 60, 2.5)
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
        if kind in ("Shop", "Foliage"):     # their own UVs; Blender's v runs up, glTF's down
            U = data[kind + "_U"].astype(float)
            U[:, 1] = 1 - U[:, 1]
        else:
            U = world_uv(P, plaster=kind == "Stucco")
        m.parts["Plaster" if kind == "Stucco" else kind] = (list(P), list(N), list(U), list(C))
    m.lights = lights()
    return m


def world_uv(P, plaster=False):
    """World-metre UVs, as kit.Mesh._uv projects them: along each face's main
    axis. Plaster's also say where on the building they are (see kit.py)."""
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
    if plaster:     # (whole metres added to u: the 2 m stucco tile does not move)
        U[up, 0] += 200
        U[side] = np.stack([100 + P[side, 1], -P[side, 2]], 1)
        U[front, 0] = P[front, 0]
    return U
