"""One Thousand Museum, 1000 Biscayne Boulevard, Miami (Zaha Hadid Architects with
O'Donnell Dannwolf Partners, 2019): 62 storeys, 216 m, a white glass-fibre-
reinforced-concrete exoskeleton round dark blue curtain wall, on a curved white
garage podium. Research notes: one_thousand_museum_notes.md.

Its geometry is modelled in Blender (one_thousand_museum_blender.py, which writes
models/one_thousand_museum_geo.npz); this holds its dimensions, place and lights, and
hands the mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/one_thousand_museum_blender.py -- --render day face street base
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py one_thousand_museum

Sources
  - Place: OpenStreetMap way 992535455 (the podium, an L round the tower's notch, 12
    levels) and way 1105396201 (the 17 m helipad, building:part, height 220). The
    tower fills the notch: 38 x 38 m, its east face 55 m from Biscayne Boulevard.
  - Height 216 m (709 ft) and 62 storeys: ZHA and Dezeen (28 Feb 2020).
  - Form: Wikimedia Commons photographs (One_Thousand_Museum_March_2019, August_2017,
    "Tower Downtown Miami - Tower", 1000_Museum_construction_December_2016,
    1000_Museum_2020-03_03 and _05) and Google's aerial view of the roof (a rounded
    square about 41 m across round a 17 m helipad).
Estimates (no drawings are public): the plan (38 m square), each rib's curve (they
cross at 48% of the height and meet the corner columns at 72%), the leg and arch sizes,
the balcony shapes, the podium's height (33 m) and plan corners, the storey height
(3.38 m), the glass colour, which storeys are lit. All four faces are drawn alike.

The frame: x along the east face from its south corner (north), y into the lot from the
east face (west), z up from the sidewalk (metres). The tower stands at x, y in 0..38.
"""
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "one_thousand_museum_geo.npz")

# --- Plan (m) ---------------------------------------------------------------------------
W = 38.0                  # the tower's east face
D = 38.0                  # and its depth
CX, CY = W / 2, D / 2
ROOF = 212.0              # the roof deck
TOP = 216.5               # the crown's tips: 216 m
LOBBY = 9.0               # two storeys of lobby, then the residences
FLOOR_H = 3.38            # 60 residential floors to the roof
FLOORS = 60

# The podium (OSM 992535455, in the frame): an L round the tower's west and north sides.
PODIUM = [(48.63, -1.0), (37.83, -1.7), (37.29, 38.3), (-0.46, 37.8), (-0.88, 59.4), (1.91, 62.0),
          (47.15, 63.3)]
PODIUM_H = 33.0

# --- How build.py places it ---------------------------------------------------------------
# The east face runs from game (-7254.5, -2443.5) north to (-7254.5, -2481.5).
SITE = {"front_south": [-7254.5, -2443.5], "front_north": [-7254.5, -2481.5],
        "back_hint": [-7292.5, -2462.5]}
LOT = [-14.0, -12.0, 66.0, 66.0]
FOOTPRINT = [-1.0, -1.7, 64.0, 63.3]
NEON_BRIGHTNESS = 9.0
PREVIEWS = {
    "face": dict(eye=(CX, -430.0, 105.0), at=(CX, 0, 105.0), fov=28, night=False, size=(700, 1100)),
    "threequarter": dict(eye=(-170.0, -250.0, 40.0), at=(CX, CY, 100.0), fov=44, night=False, size=(700, 1100)),
}

WHITE_UP = (214, 226, 255)       # the ribs washed by LED from the ground
CROWN = (230, 236, 255)


def lights():
    """[dict], in the frame: the game's lights."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(float(v), 3) for v in at], aim=list(aim), width=width,
                        height=height, colour=list(colour), lumens=lumens, reach=reach))

    # The east and south legs washed from the plaza (the north and west ones stand against the podium).
    for foot in (-14.2, -7.5, 7.5, 14.2):
        rect((CX + foot, -3.2, 0.2), (0, 0.3, 1), 1.6, 0.4, WHITE_UP, 700, 16.0)         # east
        rect((-3.2, CY + foot, 0.2), (0.3, 0, 1), 1.6, 0.4, WHITE_UP, 700, 16.0)         # south
    for sx in (0, 1):
        for sy in (0, 1):
            x = -1.2 if sx == 0 else W + 1.2
            y = -1.2 if sy == 0 else D + 1.2
            rect((x, y, ROOF - 0.2), (0.4 * (1 if sx else -1), 0.4 * (1 if sy else -1), 1), 2.0, 0.4,
                 CROWN, 260, 9.0)
    return out


def world_uv(P):
    """World-metre UVs along each face's main axis."""
    t = P.reshape(-1, 3, 3)
    flat = np.repeat(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), 3, 0)
    ax = np.abs(flat)
    up = (ax[:, 2] >= ax[:, 0]) & (ax[:, 2] >= ax[:, 1])
    side = ~up & (ax[:, 0] >= ax[:, 1])
    front = ~up & ~side
    U = np.zeros((len(P), 2))
    U[up] = P[up][:, [0, 1]]
    U[side] = np.stack([P[side, 1] * np.where(flat[side, 0] > 0, 1, -1), -P[side, 2]], 1)
    U[front] = np.stack([P[front, 0] * np.where(flat[front, 1] > 0, -1, 1), -P[front, 2]], 1)
    return U


def build():
    """The Blender geometry as a kit.Mesh, with the lights."""
    from kit import Mesh
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if not name.endswith("_P"):
            continue
        kind = name[:-2]
        P, N, C = (data[kind + s].astype(float) for s in ("_P", "_N", "_C"))
        m.parts[kind] = (list(P), list(N), list(world_uv(P)), list(C))
    m.lights = lights()
    return m
