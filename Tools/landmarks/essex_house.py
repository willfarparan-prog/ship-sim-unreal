"""The Essex House, 1001 Collins Avenue, Miami Beach: Henry Hohauser's 1938 Streamline
Moderne hotel on the north-east corner of Collins Avenue and 10th Street, as it stands
today (Google Street View, August 2026).  Three storeys on a ship-like plan: the Collins
front with its speed stripes, eyebrows and portholes, two rounded corners with curved
steel casements, the porch on columns round the corner of 10th Street, a courtyard open
to 10th Street, and the double-faced neon spire reading ESSEX.

Modelled in Blender by essex_house_blender.py, which writes models/essex_house_geo.npz;
build() loads that and adds the lights and the game's own palms.

Sources: OpenStreetMap way 435747736 (the plan's lot); Google Street View (August 2026)
from Collins Avenue, 10th Street and the corner; Google satellite imagery (the plan); a
dusk photograph on Booking.com (the neon's colours); the Miami Design Preservation League
(architect, date).  Nothing is taken from the imagery but measurements: no textures.

Measured (camera solves on the panoramas, about 1 px): the Collins front 27.2 m long
(the map outline says 26.2), floor-to-floor 3.08 m, the sills and heads of the windows,
the eyebrows, the parapet at 12.75 m, the spire from 14.2 to 21.4 m, the porch columns.
Estimated: how far the eyebrows and canopy stand out, the depth of the window reveals,
the porch's inside, the courtyard wing's windows, and everything on the north and east
sides, which no street sees.

Frame: x along the Collins front from its north corner toward 10th Street (to the right
as one faces it), y into the lot (the front at y = 0, the street at -y), z up from the
sidewalk.
"""
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "essex_house_geo.npz")

# --- The plan --------------------------------------------------------------------------------
W = 27.2            # the Collins front, north corner to the 10th Street face
D = 42.0            # Collins to Ocean Court
SW_R = 4.5          # the corner of Collins and 10th
SE_R = 3.3          # the west wing's other corner, at the courtyard
WEST_D = 16.1       # the west wing's depth
MID_X = 12.8        # the courtyard's back wall
MID_D = 22.2        # where the east wing starts
EAST_X = 16.5       # the east wing's courtyard face

# --- Heights ---------------------------------------------------------------------------------
PORCH_Z = 0.45
CANOPY = (3.85, 4.2)            # the porch's slab, which is the front's lowest eyebrow
F2 = (5.52, 7.08)               # window sill and head, second floor
F3 = (8.60, 10.13)              # third floor
BROW2 = (7.08, 7.36)
BROW3 = (10.13, 10.42)
STRIPES = (6.42, 9.42)          # the middle of each set of three speed lines
BAND = (2.43, 2.97)             # the grey band between the octagons
PORTHOLE_Z, PORTHOLE_R = 11.65, 0.42
PARAPET = 12.75
ROOF = 12.1
SPIRE = (14.2, 21.15)
SPIRE_AT = (24.47, 2.16)

# --- The Collins front (x) -------------------------------------------------------------------
BAYS = [(0.37, 2.20), (5.00, 6.74), (8.52, 10.29), (11.98, 13.75), (15.48, 17.28)]
NARROW = [(18.86, 19.30), (20.64, 21.05)]
NARROW_F2, NARROW_F3 = (5.85, 6.82), (8.90, 9.85)
BROW_LONG = (4.55, 17.75)
GROUND_WINDOWS = [(0.37, 2.20), (4.93, 6.74)]
GROUND_Z = (2.22, 3.68)
OCTAGONS = [9.35, 12.86, 16.36]
OCTAGON = (1.55, 1.45, 2.75)    # width, height, centre
DOOR_WINDOW = (18.93, 20.57, 1.10, 3.65)
PORTHOLES = [9.39, 12.83, 16.34, 19.92]
SIGN = (11.19, 16.72, 4.30, 4.85)

# --- The 10th Street face (y) ----------------------------------------------------------------
S_BAYS = [(4.95, 6.75), (8.55, 10.39)]
S_BROW = (4.6, 10.7)
S_PORTHOLES = [5.71, 7.66, 9.40]

# --- The courtyard wing and the garden wall (y), from two cameras fitted together --------------
WING_WINDOWS = [(28.2, 29.95), (31.65, 33.45), (39.0, 40.8)]
WING_NARROW = [(35.05, 35.6), (36.25, 36.8)]     # with grey aprons between the floors
WING_PORTHOLES = [28.9, 32.55, 36.0]
IRON_GATE = (26.2, 28.4)
SLAT_GATE = (37.4, 38.65)
COLUMNS = [(21.6, -0.5), (24.0, -0.55), (27.85, 2.9), (27.85, 4.95), (27.85, 10.5), (27.85, 12.6)]
COLUMN_R = 0.265

# --- Colours (sRGB) ----------------------------------------------------------------------------
WHITE = (233, 233, 229)
TRIM = (238, 238, 234)          # the eyebrows' and ledges' paint
BLUE_GREY = (138, 150, 168)     # stripes, portholes, bands, the columns' feet
FRAME = (224, 224, 214)         # the casements
GLASS = (34, 48, 54)
LETTER = (166, 152, 114)      # the signs' weathered cream metal
LETTER_EDGE = (84, 74, 50)        # and its darker rim
NEON_SIGN = (215, 244, 255)     # white, a touch blue (unlit by day: pale glass)
NEON_SPIRE = (80, 236, 228)     # aqua
IRON = (26, 26, 28)
WOOD = (122, 84, 52)
TERRACOTTA = (168, 98, 68)
RUST = (112, 74, 58)
TILE_GREY = (120, 126, 128)
WALK = (222, 162, 148)          # Collins Avenue's rose-coloured pavers
CONCRETE = (172, 168, 160)
ROOF_C = (138, 140, 142)
WARM = (255, 222, 172)

# --- How build.py places it ------------------------------------------------------------------
# The north corner of the Collins front (OSM's), and the south corner 27.2 m on along the
# same line; the lot is east.
SITE = {"front_south": [-1424.83, -2006.53], "front_north": [-1430.47, -1979.89],
        "back_hint": [-1405.0, -1990.0]}
# Out to the game's road edges: Collins 5 m from the front, 10th Street 31.7 m along it.
LOT = [-0.6, -5.0, 31.6, D + 0.4]
FOOTPRINT = [0.0, 0.0, W, D]
NEON_BRIGHTNESS = 9.0
PREVIEWS = {
    "front": dict(eye=(13.6, -60.0, 8.0), at=(13.6, 0, 9.0), fov=32, night=False),
    "corner": dict(eye=(55.0, -30.0, 6.0), at=(20.0, 8, 9.0), fov=42, night=False),
}


def lights():
    """[dict], in the frame: the game's lights."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(v, 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    ceiling = CANOPY[0] - 0.1
    # the porch: lit warm from its ceiling, down on the tables and the doors
    for x, y in ((26.0, 3.6), (26.0, 7.4), (26.0, 11.0), (26.0, 13.8)):
        rect((x, y, ceiling), (0, 0, -1), 1.4, 1.4, WARM, 95, 6.5)
    rect((23.6, 0.9, ceiling), (-0.25, 0.25, -1), 1.6, 1.0, WARM, 95, 6.5)      # the corner entrance
    rect((20.0, -0.1, ceiling), (0, 0.3, -1), 2.2, 0.6, WARM, 80, 5.5)          # the lobby window
    # a wash from the ceiling on the porch's back walls
    rect((25.6, 9.6, 3.3), (-1, 0, -0.2), 6.0, 0.4, WARM, 65, 5.0)
    # the neon script on the porch wall
    point((24.6, 12.4, 2.45), (90, 255, 140), 45, 3.5)
    # the signs' spill on the wall behind them
    rect(((SIGN[0] + SIGN[1]) / 2, -0.75, SIGN[3] + 0.15), (0, 1, -0.2), 5.6, 0.25, NEON_SIGN, 4, 2.5)
    a = math.radians(29.0)
    at = (W - SW_R + (SW_R + 0.75) * math.sin(a), SW_R - (SW_R + 0.75) * math.cos(a), 8.05)
    rect(at, (-math.sin(a), math.cos(a), -0.15), 4.4, 0.25, NEON_SIGN, 9, 3.0)
    # the spire's two faces
    for z in (16.6, 18.7, 20.8):
        point((SPIRE_AT[0], SPIRE_AT[1] - 1.05, z), NEON_SPIRE, 16, 3.0)
        point((SPIRE_AT[0] + 1.05, SPIRE_AT[1], z), NEON_SPIRE, 16, 3.0)
    # soft floods on the ledges washing the walls, and the drum under the spire
    wash = (255, 208, 166)
    for x, width, lumens in ((2.6, 4.6, 26), (8.2, 5.0, 24), (13.9, 5.0, 5), (19.2, 4.0, 22)):     # dim behind the sign
        rect((x, -0.80, CANOPY[1] + 0.12), (0, 0.22, 1), width, 0.1, wash, lumens, 9.0)
    rect((W + 1.1, 7.9, CANOPY[1] + 0.12), (-0.32, 0, 1), 0.1, 6.0, wash, 44, 9.0)
    for a in (8.0, 78.0):
        r = math.radians(a)
        rect((W - SW_R + (SW_R + 0.85) * math.sin(r), SW_R - (SW_R + 0.85) * math.cos(r), CANOPY[1] + 0.1),
             (-0.5 * math.sin(r), 0.5 * math.cos(r), 1), 1.0, 0.2, wash, 28, 9.0)
    point((23.2, 0.9, 13.35), wash, 30, 3.5)
    # the planters along Collins and the courtyard's garden
    for x in (8.0, 12.9, 17.8):
        point((x, -0.55, 1.1), (255, 204, 140), 40, 3.0)
    for x, y in ((21.0, 20.0), (22.0, 29.0), (21.0, 36.0)):
        point((x, y, 2.6), (255, 208, 150), 110, 8.0)
    # Collins Avenue's and 10th Street's lamps on the fronts
    lamp = (255, 214, 176)
    for x in (4.0, 14.0, 24.0):
        rect((x, -9.5, 7.0), (0, 1, -0.2), 2.0, 0.4, lamp, 100, 17.0)
    for y in (6.0, 24.0):
        rect((35.0, y, 7.0), (-1, 0, -0.2), 2.0, 0.4, lamp, 80, 17.0)
    return out


def build():
    """The Blender geometry as a kit.Mesh, with the lights and the palms."""
    from kit import Mesh
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if not name.endswith("_P"):
            continue
        kind = name[:-2]
        P, N, C, U = (data[kind + s].astype(float) for s in ("_P", "_N", "_C", "_U"))
        m.parts[kind] = (list(P), list(N), list(U), list(C))
    # the palms where the photographs have them (spots and heights by eye)
    for x, y, yaw, scale in PALMS:
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm",
                        "at": [x, y, -0.25], "yaw": yaw, "scale": scale})
    m.lights = lights()
    return m


# (x, y, yaw, scale): the north end's clump on Collins and the courtyard's (the corner's own
# thin palm is part of the model).
PALMS = [(0.9, -2.3, 20, 2.0), (3.4, -2.0, 140, 2.3), (21.5, 24.5, 70, 2.1), (25.0, 31.0, 190, 2.4), (20.5, 34.5, 310, 2.2)]
