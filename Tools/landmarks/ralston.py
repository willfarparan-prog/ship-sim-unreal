"""The Ralston Building (1917), 40 NE 1st Avenue, Miami: eight storeys, the tallest building
in the city for a few months of 1917, as it is today: a cream and yellow tower with teal
terracotta ornament (Corinthian capitals, a frieze of swags, a cove of brackets with a row
of spires), two iron balconies, "WORLD PRECIOUS METALS" over the second floor and the WPM
globe signs, and its three-storey corner wing on NE 1st Street under a pent roof of barrel
tile; a brown slatted awning with an arched entrance hood, and the Tipsy Flamingo bar.

Its geometry is modelled in Blender (ralston_blender.py, which writes
models/ralston_geo.npz); this holds its dimensions, place and lights, and hands the mesh
to build.py.

  blender -b --factory-startup -P Tools/landmarks/ralston_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py ralston

Sources
  - footprint: OpenStreetMap way 454120011: 19.33 m on NE 1st Avenue, 14.6 m on NE 1st
    Street (its 44.1 m height tag is the whole block's and wrong for this building);
  - the fronts: measured off Google Street View (looked at and measured only), four
    panoramas solved together for camera place, heading and pitch and the windows'
    rectangles, 3 pixels rms: XDTjOBe4hPkqZXn00MCofw (40 NE 1st Ave, March 2026),
    ELygWXqj12bwG1d4C6Zd7w (103 NE 1st St, August 2026), e69e7CzFpmcwZkoA7wkvMA and
    fMCt2xIULSYcI4GBuiTTkQ (99 and 66 NE 1st St, March 2026); the south side from
    zaXr8wKiZInaLrDV06-GTA (11 NE 1st Ave, March 2026), its camera not solved;
  - the ornament: the same, and Wikimedia Commons "Architectural Detail Ralston Building
    Downtown Miami 1917" and "Ralston Building Downtown Miami" (Phillip Pessar);
  - history: Wikipedia (built 1917; bought by the jeweller Juan Perez-Carrion in 2001 and
    restored); a contributing building of the Downtown Miami Historic District.
Estimates: how far everything stands out (awning 1.4 m, eaves 0.9 m, balconies 0.75 m, the
crown's cove), the tile roof's pitch, the light court's depth, the west wall and its fire
escape, the roofs, NE 1st Street's ground storey beyond its second window (parked trucks
hide it), the corner vestibule's inside, and all the lighting at night.

The frame: x along the front from its south corner (0) to NE 1st Street (W), y into the
lot (west; the front wall at 0, the avenue at -y), z up from the sidewalk (metres).
"""
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "ralston_geo.npz")

# --- Plan (m) ------------------------------------------------------------------------------
W = 19.33                       # NE 1st Avenue (OSM), and the camera solve's scale
D = 15.0                        # NE 1st Street: 14.6 (OSM), 15.2 (solve)
TOWER = (0.30, 11.60)           # the tower's sides (solve)
TOWER_D = 15.2
COURT = (5.8, 9.4)              # the light court in the south side: from, to (y)
COURT_IN = 3.6                  # its depth (estimate)

# --- The tower's front -----------------------------------------------------------------------
# (window columns: from, to, lights across), pilasters (from, to)
COLS = [(1.48, 2.72, 2), (4.77, 7.21, 3), (9.20, 10.56, 2)]
PILASTERS = [(0.30, 1.18), (2.98, 3.82), (8.20, 9.02), (10.76, 11.60)]
# window rows: sill, head (rows 2 to 8)
ROWS = [(5.95, 7.70), (8.98, 10.70), (11.93, 13.70), (14.93, 16.65), (17.86, 19.62), (20.76, 22.48), (24.05, 25.65)]
CORNICE = (5.45, 5.88)          # over the ground storey
SIGN_BAND = (8.05, 8.84)
CAPITAL = (21.95, 22.90)
SWAGS = (22.90, 23.95)
CROWN = (26.05, 27.12)          # the cove
FINIAL_TOP = 28.30
SIDE_TOP = 28.60                # the side walls' parapet, behind the crown
STEP_Y = 1.15

# --- The wing ----------------------------------------------------------------------------------
WING_E = [(12.64, 14.51), (16.03, 17.93)]
WING_N = [(1.72, 3.70, 4), (5.00, 6.90, 4), (7.94, 8.64, 2), (9.68, 10.62, 2), (12.20, 14.08, 4)]
WING_L2 = (5.13, 6.88)
WING_L3 = (8.38, 10.05)
KEY = (4.31, 5.12)              # the band of long panels
FRIEZE = (10.30, 10.74)
EAVE_Z, EAVE_OUT = 10.80, 0.90
TILE_TOP = (1.15, 12.35)        # where the pent roof meets the parapet: in from the wall, height
PIER_TOP = 13.30

# --- The street storey ----------------------------------------------------------------------------
AWNING = (2.73, 3.27)
AWNING_OUT = 1.40
HOOD = (8.49, 11.24, 4.95)      # the entrance hood: from, to, top
ARCH = (9.90, 1.00, 3.08)       # its arch: centre, radius, springing
MEZZ = (3.46, 4.10)
MEZZ_WING = (3.25, 3.66)

# --- Colours (sRGB) -------------------------------------------------------------------------------
CREAM = (240, 222, 188)
YELLOW = (238, 204, 144)
SIDE = (228, 203, 168)
TEAL = (126, 160, 152)
TEAL_D = (100, 134, 128)
BLUE = (124, 156, 170)          # the long panels' lines, the tie rods
BLUE_ROUGH = (112, 148, 158)     # the roughcast panels
BROWN = (106, 62, 52)
BROWN_D = (84, 50, 43)
GOLD = (178, 146, 88)
STONE = (206, 182, 144)
FRAME = (222, 224, 226)
GLASS = (34, 36, 78)           # a violet-blue solar film
GLASS_CLEAR = (52, 62, 74)
IRON = (26, 24, 24)
BLACK = (22, 21, 23)
TILE = (204, 126, 92)
ROOF_C = (150, 146, 138)
PINK = (196, 106, 152)
WARM = (255, 214, 164)

# --- How build.py places it --------------------------------------------------------------------------
# OSM's east front: its south corner (25.7749263, -80.1920376), its north (25.7751002, -80.192043).
SITE = {"front_south": [-7489.61, -1436.71], "front_north": [-7489.86, -1456.04],
        "back_hint": [-7504.4, -1446.0]}
LOT = [-0.6, -5.0, W + 4.6, D + 0.6]
FOOTPRINT = [0.0, 0.0, W, D]
NEON_BRIGHTNESS = 3.5
LIGHT = 0.24                    # the game shows lamps about four times as strong as the Blender preview
RED_LAMPS = [dict(kind="rect", at=[x, -0.75, 1.75], aim=[0, 1, 0], width=w, height=1.6, colour=[255, 40, 26],
                  lumens=45, reach=1.6) for x, w in ((2.66, 2.6), (7.0, 2.4))]
GAME_STUCCO = (1.0, 1.06, 1.24) # and its stucco yellower: the walls go in this much cooler (linear)
PREVIEWS = {
    "front": dict(eye=(W / 2, -110.0, 13.5), at=(W / 2, 0, 13.5), fov=17, night=False),
    "corner": dict(eye=(34.0, -22.0, 2.0), at=(9.0, 4, 11.5), fov=62, night=False),
}


def lights():
    """[dict], in the frame: the game's lights (all assumptions but where the lamps are)."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(v, 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    # under the awning, onto the stone and the sidewalk
    for x in (1.8, 5.0, 7.4, 12.6, 14.6, 17.6):
        rect((x, -0.75, AWNING[0] - 0.02), (0, 0.12, -1), 1.2, 0.5, WARM, 150, 5.0)
    for y in (1.3, 4.2, 7.2, 10.2, 13.0):
        rect((W + 0.75, y, AWNING[0] - 0.02), (-0.12, 0, -1), 0.5, 1.2, WARM, 150, 5.0)
    # the entrance: the hood's vault and the lobby
    point((ARCH[0], -0.7, 3.3), WARM, 150, 4.5)
    rect((10.15, 0.25, 1.5), (0, -1, -0.1), 1.3, 2.0, WARM, 90, 5.0)
    point((10.14, 1.3, 2.35), WARM, 130, 3.5)
    point((18.0, 3.4, 2.3), WARM, 130, 3.5)
    # the shops
    rect((14.5, -0.05, 1.8), (0, -1, -0.15), 2.0, 1.7, (255, 236, 206), 130, 5.0)
    for y in (4.23, 6.33):
        rect((W + 0.05, y, 1.7), (1, 0, -0.15), 1.7, 1.8, (255, 236, 206), 120, 5.0)
    point((18.1, 1.0, 2.4), WARM, 120, 4.0)
    # the Tipsy Flamingo: its pink letters, the red window signs
    rect((3.6, -1.75, 3.9), (0, 0.7, 0.45), 6.4, 0.2, (255, 96, 190), 170, 6.0)
    rect((3.6, -1.65, 2.6), (0, -0.25, -1), 6.4, 0.2, (255, 90, 170), 110, 5.0)
    rect((7.4, -0.12, 1.7), (0, -1, -0.2), 1.7, 1.6, (255, 60, 44), 70, 4.0)
    # up-lights on the awning's top: the lower front
    for x in (2.0, 6.0, 13.6, 17.0):
        rect((x, -1.0, AWNING[1] + 0.12), (0, 0.42, 1), 1.0, 0.2, WARM, 210, 9.0)
    for y in (3.0, 8.0, 13.0):
        rect((W + 1.0, y, AWNING[1] + 0.12), (-0.42, 0, 1), 0.2, 1.0, WARM, 210, 9.0)
    # on the sign band: up the shaft, one between each pair of pilasters
    for x in (2.1, 6.0, 9.9):
        rect((x, -0.55, SIGN_BAND[1] + 0.12), (0, 0.16, 1), 0.8, 0.2, WARM, 420, 17.0)
    # on the swags' cornice: the crown and its spires
    for x in (2.1, 6.0, 9.9):
        rect((x, -0.75, SWAGS[1] + 0.08), (0, 0.42, 1), 2.2, 0.2, WARM, 70, 6.0)
    # the spires, from in front of the cove
    for x in (2.1, 6.0, 9.9):
        rect((x, -1.5, CROWN[1] - 0.3), (0, 0.75, 0.65), 2.6, 0.2, WARM, 60, 4.5)
    # the gilt signs: the hood's, the corner's two
    rect((9.87, -2.5, 3.75), (0, 0.8, 0.6), 2.2, 0.2, WARM, 110, 3.5)
    rect((18.6, -1.5, 5.6), (0, 0.6, 1), 0.8, 0.2, WARM, 170, 6.0)
    rect((W + 1.5, 0.78, 5.6), (-0.6, 0, 1), 0.2, 0.8, WARM, 170, 6.0)
    # the avenue's lamp
    point((-0.25, -2.75, 4.95), (255, 206, 150), 260, 10.0)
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
        if kind == "Stucco":
            C[:, :3] = np.clip(C[:, :3] * GAME_STUCCO, 0, 1)
        if kind == "Neon":
            # the game's neon whitens where it faces you: the red signs go in as red enamel, lit by
            # their own red lamps (RED_LAMPS), which the black front round them hardly shows
            red = (C[:, 0] > 0.8) & (C[:, 1] < 0.06)
            reds = (P[red], N[red], U[red], np.tile([1.0, 0.012, 0.008, 0.6], (red.sum(), 1)))
            P, N, C, U = P[~red], N[~red], C[~red], U[~red]
        m.parts[kind] = (list(P), list(N), list(U), list(C))
    # the bar's blacked-out panes: matt, or they mirror the red lamps
    P, N, U, C = (np.array(v) for v in m.parts["Glass"])
    bar = (P[:, 1] < 0.2) & (P[:, 0] < 8.5) & (P[:, 2] < 2.7)
    m.parts["Glass"] = tuple(list(v[~bar]) for v in (P, N, U, C))
    C[bar] = [0.006, 0.006, 0.008, 0.9]
    reds = tuple(np.concatenate([a, v[bar]]) for a, v in zip(reds, (P, N, U, C)))
    m.parts["Enamel"] = tuple(a + list(b) for a, b in zip(m.parts["Enamel"], reds))
    m.lights = [dict(L, lumens=round(L["lumens"] * LIGHT, 1)) for L in lights()] + RED_LAMPS
    return m
