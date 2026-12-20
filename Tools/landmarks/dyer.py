"""The Old Federal Building: the David W. Dyer Federal Building and United States
Courthouse (the 1931-33 U.S. Post Office and Courthouse, Phineas E. Paist and
Harold D. Steward), 300 NE 1st Avenue, downtown Miami, as it is today: empty
since 2008, its Florida keystone grey with weather, being made over for Miami
Dade College.

Its geometry is modelled in Blender (dyer_blender.py, which writes
models/dyer_geo.npz); this holds its dimensions, place and lights, and hands
the mesh to build.py.

  Tools/roads/.venv/bin/python -I Tools/textures/dyer_maps.py
  blender -b --factory-startup -P Tools/landmarks/dyer_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py dyer

Sources:
  - footprint: OpenStreetMap way 435378449 (77.7 m on NE 1st Avenue, 68 m deep,
    the colonnade's cornice 62.6 m long, the entrance pavilions set back);
  - the east front: measured (not traced or textured) off Google Street View of
    October 2026 from two panoramas, one square on to the colonnade (13 arched
    bays at 3.54 m, the camera 17.8 m from the wall), one in front of the south
    entrance (the pavilion set back 1.4 m, the pilastered block 8.3 m wide);
  - heights: the same panoramas and a straight-on photograph of 2022 (Wikimedia
    Commons, "David W Dyer Justice Building, Miami FL 2022"), scaled by the
    columns: the colonnade stands on a podium 2 m above the sidewalk;
  - the whole front's arrangement: Paist and Steward's perspective of about
    1930 (Wolfsonian-FIU, on Commons) and the HABS FL-523 photographs (1991);
  - roof: Google's aerial imagery (a U of hipped tile roofs about 19 m deep on
    the north, east and south wings; flat roofs behind);
  - materials: GSA and the NRHP nomination as summarised by Wikipedia (Florida
    keystone from Windley Key, Floridene buff marble round the entrances,
    terra-cotta roof tile, cast aluminium windows).
Estimates: every depth behind the front (the cornice's 1.5 m projection is
OSM's), the north and south fronts' bays (from the HABS views, not measured),
the back, the courtyard, and the carvings' detail.

The frame: x along the front from its south corner, y into the lot (the
colonnade's wall at 0), z up from the sidewalk (metres).
"""
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "dyer_geo.npz")

# --- Plan (m) ------------------------------------------------------------------------
W = 77.66                 # the front, pavilion to pavilion (OSM)
D = 68.0                  # the depth (OSM)
MID = W / 2
PAV = 7.53                # each entrance pavilion's width (OSM: 7.41 and 7.66)
PAV_Y = 1.4               # the pavilions' wall behind the colonnade's (Street View)
BLOCK = (7.53, 15.83)     # the south pilastered block; the north mirrors it
COLONNADE = (15.83, 61.83)
BAYS = 13
PITCH = (COLONNADE[1] - COLONNADE[0]) / BAYS      # 3.538 m
COLUMN_Y = -0.58          # the engaged columns' axis
COLUMN_R = (0.55, 0.47)   # radius at the foot and under the capital
WALL_T = 0.7
WING = 19.4               # the wings' depth under their hipped roofs (aerial)
WING_BACK = 59.0          # how far west the north and south wings' tile roofs run
CORNICE_Y = -1.55         # the big cornice's front (OSM's line, 1.45 m out from the wall)

# --- Heights above the podium (m) -----------------------------------------------------
B = 2.0                   # the podium: the colonnade's foot above the sidewalk
LOWER_WIN = (0.45, 3.85)  # the ground floor's windows
SPANDREL = (3.95, 5.08)   # the carved panels between the floors
ARCH_W = 1.9              # the arched windows
ARCH_SILL = 5.12
ARCH_SPRING = 7.2
ARCH_TOP = ARCH_SPRING + ARCH_W / 2
OPENING_W = 2.06          # the arched openings in the wall, round the windows and panels
# Above the arched windows, fitted by rendering the model from the Street View
# camera: the attic stands forward on the cornice (its windows sit right on
# the cornice's top from the street), so all of it is lower than it looks.
CAPITAL = (7.55, 8.55)
ARCHITRAVE = (8.55, 9.15)
FRIEZE = (9.15, 10.0)
CORNICE = (10.0, 10.85)
ATTIC_WIN = (10.87, 12.1)
ATTIC_EAVE = 13.45        # the colonnade's attic: its cornice's top, the tiles' eave
BLOCK_EAVE = 13.75        # the pilastered blocks' attics, a little higher
CREST = (12.9, 14.5)      # the carved crest, standing forward of the eave over the middle bays
PAV_BELT = (9.95, 10.4)
PAV_EAVE = 12.8
ROOF_PITCH = 22.0         # degrees (estimate)

# --- The north and south fronts (estimates from the HABS views) --------------------------
SIDE_CENTRE = (12.6, 55.5)        # the middle with its engaged columns, set forward 0.5 m
SIDE_PITCH = (SIDE_CENTRE[1] - SIDE_CENTRE[0]) / 11
SIDE_WIN1 = (0.6, 3.5)            # ground floor
SIDE_WIN2 = (5.3, 7.5)            # second floor
SIDE_ENDS = [4.6, 9.2, 59.6, 64.2]  # window columns of the end sections

# --- Colours -------------------------------------------------------------------------------
WARM = (255, 190, 128)
FLOOD = (255, 204, 150)


def column_xs():
    """The twelve engaged columns' axes."""
    return [COLONNADE[0] + k * PITCH for k in range(1, BAYS)]


def bay_centres():
    return [COLONNADE[0] + (k + 0.5) * PITCH for k in range(BAYS)]


def block_spans():
    return [BLOCK, (W - BLOCK[1], W - BLOCK[0])]


def pavilion_spans():
    return [(0.0, PAV), (W - PAV, W)]


def block_windows():
    """(centre x, (z0, z1) from the sidewalk, width) of the blocks' windows."""
    out = []
    for a, b in block_spans():
        c = (a + b) / 2
        out += [(c, (B + LOWER_WIN[0], B + LOWER_WIN[1]), 1.7), (c, (B + 5.35, B + 7.35), 1.25),
                (c, (B + ATTIC_WIN[0], B + ATTIC_WIN[1]), 1.1)]
    return out


def pavilion_windows():
    out = []
    for a, b in pavilion_spans():
        c = (a + b) / 2
        out += [(c, (B + 5.3, B + 7.3), 1.15)]
        out += [(c + s * 1.55, (B + 10.75, B + 11.85), 1.05) for s in (-1, 1)]
    return out


def attic_windows():
    """(x0, x1) of the colonnade's attic windows: a pair a bay, one in each of the middle three."""
    out = []
    for k, c in enumerate(bay_centres()):
        if 5 <= k <= 7:
            out.append((c - 0.52, c + 0.52))
        else:
            out += [(c - 0.68 - 0.47, c - 0.68 + 0.47), (c + 0.68 - 0.47, c + 0.68 + 0.47)]
    return out


def side_bays():
    """(y centre, width) of the north and south fronts' window columns."""
    return [(y, 1.3) for y in SIDE_ENDS] + [(SIDE_CENTRE[0] + (k + 0.5) * SIDE_PITCH, 1.6) for k in range(11)]


# --- How build.py places it -------------------------------------------------------------
# OSM's colonnade line runs from (-7503.196, -1699.899) to (-7504.191, -1762.481)
# (the cornice's front); the wall is 1.45 m behind it, the front runs on 7.53 m
# past each end of it to the pavilions' corners.
SITE = {"front_south": [-7504.526, -1692.347], "front_north": [-7505.761, -1769.997],
        "back_hint": [-7543.68, -1730.26]}
LOT = [-11.0, -12.7, W + 10.5, D + 1.0]     # the sidewalks out to NE 1st Avenue's and the side streets' kerbs
FOOTPRINT = [0.0, -2.6, W, D]
NEON_BRIGHTNESS = 6.0
PREVIEWS = {
    "front": dict(eye=(MID, -150.0, 9.0), at=(MID, 0, 9.0), fov=12, night=False),
    "threequarter": dict(eye=(W + 30, -40, 2.0), at=(MID, 4, 9.0), fov=50, night=False),
}


def lights():
    """[dict], in the frame: the game's lights."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(v, 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    # Uplights in the podium's top at each column's foot (not there today: the
    # building is dark while it is restored), washing shafts and capitals.
    for x in column_xs():
        rect((x, COLUMN_Y - 0.75, B + 0.05), (0, 0.32, 1), 0.5, 0.3, FLOOD, 130, 11.0)
    for a, b in block_spans():
        for x in (a + 1.4, b - 1.4):
            rect((x, -0.75, B + 0.05), (0, 0.3, 1), 0.5, 0.3, FLOOD, 110, 11.0)
    # The crest and the attic, washed from the big cornice's top.
    rect((MID, CORNICE_Y + 0.5, B + CORNICE[1] + 0.1), (0, 0.45, 1), 11.0, 0.3, FLOOD, 420, 7.0)
    for x in (MID - 14, MID + 14):
        rect((x, CORNICE_Y + 0.5, B + CORNICE[1] + 0.1), (0, 0.5, 1), 12.0, 0.3, FLOOD, 260, 5.0)
    # The entrances' lanterns on their posts, and a lamp in each doorway.
    for c in (PAV / 2, W - PAV / 2):
        for s in (-1, 1):
            point((c + s * 2.45, PAV_Y - 2.55, B + 1.55), WARM, 220, 5.0)
        rect((c, PAV_Y + 0.25, B + 3.2), (0, 0.2, -1), 1.6, 0.5, WARM, 160, 5.0)
    # NE 1st Avenue's street lamps on the lower front: with no bounced light it goes black.
    for x in (12.0, 30.0, 48.0, 66.0):
        rect((x, -10.5, 8.0), (0, 1, -0.35), 2.0, 0.4, (214, 222, 236), 60, 16.0)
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
        # the tile is laid along each slope in Blender; the rest takes metres by place
        if kind == "Terracotta":      # Blender's v runs up the image, glTF's down
            U = data[kind + "_U"].astype(float) * [1, -1]
        else:
            U = world_uv(P, wear=kind == "Ashlar")
        m.parts[kind] = (list(P), list(N), list(U), list(C))
    m.lights = lights()
    return m


def world_uv(P, wear=False):
    """World-metre UVs along each face's main axis (as kit.Mesh._uv projects
    them). Ashlar's also say where on the building they are, for its
    weathering: u as it is across the east front, 100 + y on the north and
    south fronts, 200 + x on tops, 300 + x on faces looking west."""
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
    if wear:     # (whole metres added to u: the tiling textures do not move)
        U[up, 0] += 200
        U[side] = np.stack([100 + P[side, 1], -P[side, 2]], 1)
        back = front & (flat[:, 1] > 0)
        U[front, 0] = P[front, 0]
        U[back, 0] += 300
    return U
