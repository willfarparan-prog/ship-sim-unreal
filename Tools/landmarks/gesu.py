"""Gesu Catholic Church, 118 NE 2nd Street, downtown Miami (the Holy Name parish,
founded 1896; this church laid 1920, dedicated 1925; Jesuit since 1926; on the
National Register since 1974). A Mediterranean Revival basilica of coral-pink
stucco with a dark red base, white trim and Spanish tile roofs: a three-arched
portico on NE 1st Avenue with a balustrade over it, two corner towers and a
taller central tower with a clock and a cross, a nave with seven tall round-arched
windows on each side, and the three-storey rectory at the east end, whose gabled
front faces NE 2nd Street.

Its geometry is modelled in Blender (gesu_blender.py, which writes
models/gesu_geo.npz); this holds its dimensions, place and lights, and hands the
mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/gesu_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py gesu

Sources
  - footprint: OpenStreetMap way 435520111 (height 43.1 m = the cross): the portico
    22.44 m wide and 5 m deep on NE 1st Avenue, the body 29 m wide and 43 m long
    behind it, the rectory block 27 m x 9.5 m at the east end with a 1.8 m alley
    between;
  - roof plan: Google Earth's nadir view (Feb 2025): the long ridge, the hipped east
    end, the two corner towers, the central tower, the octagonal skylight and the
    cross-gabled dormers; and its views from the north and from the west;
  - the west front: Wikimedia Commons "Gesu Church Downtown Miami 1925", the 1940s
    postcard "The Gesu Church, N. E. First Av. & Second Street" (looked at: it
    shows the same arches, balustrade and towers) and the Earth view: three round
    arches on the front, one on each side, an entablature and balustrade, corner
    towers with paired arches and a lattice panel, the central tower in stages;
  - the north side and the rectory: Commons "Rectory and Side View of Gesu Church
    Downtown Miami" and "... exterior - 26 November 2022 - Rectory" (the arched
    entrance and its iron gate, the balcony, the gable with its three arches);
  - colours: the 2016 and 2022 photographs, after the restoration to "its
    original appearance": coral-pink stucco, brick-red base, white trim, dark
    brown eaves, clay-tile roofs.
Estimates: every height (OSM gives only the 43.1 m to the cross: eave 11.8 m,
ridge 18.2 m, corner towers 24 m and the central tower's stages are read from
photographs), the arch and window sizes, the depth of the portico's reveals, the
roof's pitch, the interior seen through the arches, and the lights at night (the
floodlights are my assumption).

The frame: x south along the west front from its north corner (the portico's
22.44 m), y east into the lot (the front at 0, NE 1st Avenue at -y), z up from the
sidewalk (metres). The nave's centre line is x = 10.97; the church is 59 m long.
"""
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "gesu_geo.npz")

# --- Plan (OSM way 435520111, in the frame) ------------------------------------------------
W = 22.44                          # the portico's front on NE 1st Avenue
PORTICO_D = 5.2                    # its depth (the nave's front wall at y = 5.2)
NAVE = (-3.5, 25.45)               # the nave's north and south walls (x)
NAVE_Y = (PORTICO_D, 48.1)         # from the front wall to the east end
XC = (NAVE[0] + NAVE[1]) / 2       # 10.975
RECTORY = (-2.2, 24.85, 49.9, 59.4)   # x0, x1, y0, y1
D = 59.4

# --- Heights (estimates; OSM: 43.1 m to the top of the cross) ------------------------------------
BASE = 3.3                         # the red base
EAVE = 11.8                        # the nave's eaves (the cornice's underside)
RIDGE = 18.2
CROSS_TOP = 43.1

# --- Colours (sRGB) ----------------------------------------------------------------------------
SALMON = (238, 188, 172)
RED = (190, 104, 92)
WHITE = (238, 233, 223)
EAVE_C = (76, 46, 40)
TILE = (255, 188, 150)             # over the tile texture (the red-orange of today's clay tile)
IRON = (30, 28, 28)
BRASS = (190, 150, 70)
GLASS = (48, 62, 70)
WARM = (255, 208, 160)

# --- How build.py places it ------------------------------------------------------------------
# OSM's west front: (-7474.185, -1559.932) north corner to (-7474.344, -1537.493) south corner.
SITE = {"front_south": [-7474.185, -1559.932], "front_north": [-7474.344, -1537.493],
        "back_hint": [-7440.0, -1548.0]}
LOT = [-12.0, -9.0, 33.0, 68.0]
FOOTPRINT = [-3.5, 0.0, 25.45, 59.4]
NEON_BRIGHTNESS = 6.0


def lights():
    """[dict], in the frame: floodlights on the front and the north side, lanterns, the portico."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(v, 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    # floodlights at the foot of the front, the towers and the north side (assumed: the church is floodlit)
    rect((W / 2, -5.5, 0.4), (0, 0.5, 0.86), 16.0, 1.0, WARM, 450, 26.0)
    rect((W / 2, -9.0, 0.4), (0, 0.32, 0.95), 6.0, 1.0, WARM, 650, 44.0)        # up the central tower
    rect((-1.0, -7.0, 0.4), (0.15, 0.45, 0.88), 6.0, 1.0, WARM, 400, 34.0)       # the corner towers
    rect((W + 1.0, -7.0, 0.4), (-0.15, 0.45, 0.88), 6.0, 1.0, WARM, 400, 34.0)
    for y in (12.0, 24.0, 36.0):
        rect((NAVE[0] - 5.0, y, 0.4), (0.5, 0.0, 0.86), 9.0, 1.0, WARM, 450, 22.0)
    rect((RECTORY[0] - 5.0, (RECTORY[2] + RECTORY[3]) / 2, 0.4), (0.5, 0, 0.86), 8.0, 1.0, WARM, 600, 20.0)
    # the portico's lamps
    for x in (4.2, 11.22, 18.2):
        point((x, 3.0, 6.0), WARM, 300, 9.0)
    # the rectory's lanterns (two brass lanterns by the door)
    for y in (RECTORY[2] + 9.5 / 2 - 1.35, RECTORY[2] + 9.5 / 2 + 1.35):
        point((RECTORY[0] - 0.35, y, 2.8), WARM, 160, 6.0)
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
        if kind == "Terracotta":      # Blender's v runs up the image, glTF's down
            U = U * [1, -1]
        m.parts[kind] = (list(P), list(N), list(U), list(C))
    m.lights = lights()
    return m
