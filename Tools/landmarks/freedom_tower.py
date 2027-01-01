"""The Freedom Tower (Miami News Tower), 600 Biscayne Boulevard, Miami: Schultze & Weaver,
architects, George A. Fuller Co., builders; opened July 1925 for the Miami News; the Cuban
Assistance Center of 1962-74; Miami Dade College's since 2005, reopened 16 September 2025 after a
restoration of more than $25 million. Spanish Renaissance Revival, after the Giralda of Seville:
a three-storey base with a Churrigueresque portal, a shaft of twelve storeys, a bell stage, an
eight-sided lantern, a copper dome and a galleon for a weather vane.

Its geometry is modelled in Blender (freedom_tower_blender.py, which writes
models/freedom_tower_geo.npz); this holds its dimensions, place, lights and props, and hands the
mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/freedom_tower_blender.py -- --render day night street match

Sources (looked at and measured from; no textures taken)
  - the National Historic Landmark nomination (NPS 79000665, 2008): architects, builder, materials,
    the scored ground storey, the quoined corners, the 73 obelisks and 19 ft copper vane recast in 1988;
  - place and plan: OpenStreetMap way 290629021 and its parts: 36.0 m of front, facing east;
  - dimensions: camera solves over Google Street View (Biscayne Boulevard, Oct 2026,
    tgOikl-PuOpfCFTMEQwN_A and KbB8i7DmYYDqD4K_1qM1MA, May 2026, phvaME5ilVZJMDrAfEglgQ; NE 6th
    Street, Aug 2026, UGgyb7iLMSae-iV3uOucRA and Tx9_oCd6TnBY4FostsYoPg): the front to about
    0.1-0.2 m, the crown triangulated from three of them to about 0.4 m, the north return, the
    south wing's windows to about 0.4 m;
  - today's look: those, all 2026; close views of the ornament on Wikimedia Commons (2013-2019,
    when the walls were yellower than they are now).
Estimates: every projection and reveal; the west side and the roofs behind the tower; the steps and
planters' depths; the carvings (shaped after the photographs, not measured); which windows are lit;
and the floodlighting, after an undated night photograph on Commons (no dated one since 2025 found).
The real pavement falls about half a metre along NE 6th Street; here it is level.

The frame: x north along Biscayne Boulevard from the front's south corner, y west into the lot, z up
from the sidewalk (metres). The Blender script works about the front's middle.
"""
import math
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "freedom_tower_geo.npz")

# --- Plan (m; X from the front's middle, north; Y back from the front) -------------------------------
W, C = 36.0, 18.0
RETURN = 12.6                           # the ornate front block's depth
SOUTH = [(-17.75, 29.5), (-18.65, 43.8), (-17.4, 53.6)]      # the plain south wall's planes, and where each ends
NORTH = 16.8
BACK = 53.6
D = BACK
WINS = (8.04, 11.21, 14.42)             # the front's bays, either side
SIDE = (3.35, 6.25, 9.2)                # the returns' bays, back from the corner
PIL_IN, PIL_OUT = (4.92, 6.22), (16.45, 17.98)               # the four great pilasters
AY = 6.10                               # the tower's axis
HX, HY = 6.35, 5.75                     # its halves: along the front, and back
BX, BY = 4.85, 4.45                     # the bell stage's

# --- Heights (m above the sidewalk) ---------------------------------------------------------------------
FLOOR = 1.0
BELT = (4.95, 5.20)
W1, W2, W3 = (2.10, 3.10), (4.30, 7.58), (11.20, 12.82)
STRING = (10.85, 11.13)
ARCH, FRIEZE, DENT, CORN, PARAPET = 13.55, 13.95, 14.90, 15.28, 16.05, 
RAIL = 17.35
ATTIC = 18.05
SHAFT = [(19.22, 20.72), (22.42, 23.92), (25.68, 27.18), (28.93, 30.43), (32.16, 33.66), (35.40, 36.88), (38.66, 40.14), (41.94, 43.42), (45.22, 46.42)]
LEDGE = (44.86, 45.08)
CORBEL, CORN2, DECK2, RAIL2 = 46.45, (47.10, 47.62), 47.62, 48.85
TURRET, TURRET_TIP = 51.45, 53.95
BWIN, BARCH = (53.45, 54.85), (53.15, 1.37)                  # the bell stage's windows; its arch's spring and radius
BCAP, BARC, BCORN, BRAIL = (54.35, 55.40), 55.40, (56.15, 57.00), 58.45
OB_TIP = 61.4
LPLINTH, LCOL, LCAP, LCORN, LRAIL = 60.9, 61.0, (68.05, 68.75), (69.25, 70.10), 71.75
URN, DRUM, DOME = 73.70, 74.30, 76.20
COP_COL, COP_ROOF, COP_TOP = 76.55, (77.55, 78.05), 78.85
BALL, SHIP, TIP = 79.95, 81.55, 83.6

# --- The street in front ------------------------------------------------------------------------------------
TERR = 3.3                              # the planters' front, out from the wall
STAIR = 4.35                            # the steps' half-width
KERB_E, KERB_S = -11.6, -23.0           # estimates: Biscayne's west kerb (Y), NE 6th Street's north kerb (X)

# The game's own Biscayne kerb (Content/Data/roads.bin): its road runs at an angle to the front and
# narrows from four lanes to three, so the front's pavement is laid out to this line, not to KERB_E.
KERB_X = (-23.0, -14.1, 7.7, 9.0, 24.0)
KERB_Y = (-19.9, -17.8, -11.1, -12.5, -8.0)
WALK_UP = 0.07                          # over the game's own sidewalk, which this covers


def kerb(x):
    """The game's kerb, Y at X (from the front's middle)."""
    return float(np.interp(x, KERB_X, KERB_Y))


# --- Colours (sRGB) ------------------------------------------------------------------------------------------
STONE = (216, 194, 180)                 # the base's cast stone, pinkish
TRIM = (230, 213, 188)                  # the shaft's corners and all above: paler
FIELD = (231, 221, 198)                 # the shaft's stucco
STUCCO = (232, 223, 200)                # the base's
PLAIN = (220, 194, 148)                 # the back wing's
GRIME = (96, 82, 70)
TERRA = STONE                           # (the toolkit's name for the stone in hand)
FRAME = SASH = (34, 56, 60)
STEP = (206, 184, 160)
CONC = (206, 196, 180)
NAVY = (22, 27, 48)
WOOD = (74, 40, 26)
COPPER = (118, 140, 134)
DARKCOPPER = (58, 66, 60)
IRON = (28, 34, 34)
WARM = (255, 200, 136)

# --- How build.py places it ------------------------------------------------------------------------------------
SITE = {"front_south": [-7221.07, -2012.13], "front_north": [-7221.32, -2048.15], "back_hint": [-7245.0, -2030.0]}
LOT = [-5.0, KERB_Y[0], 42.0, 56.0]
FOOTPRINT = [-0.6, 0.0, 36.0, BACK]
NEON_BRIGHTNESS = 5.0
PREVIEWS = {"front": dict(eye=(C, -120.0, 20.0), at=(C, 0, 38.0), fov=44, night=False)}


def at(x, y, z):
    return [round(float(x + C), 3), round(float(y), 3), round(float(z), 3)]


ALONG = ((1, 0), (0, 1), (-1, 0), (0, -1))


def turn(k, u, h, cy=AY):
    """Side k (0 east, 1 north, 2 west, 3 south) of the tower: u to the viewer's right, h out from its axis."""
    ux, uy = ALONG[k]
    return ux * u + uy * h, cy + uy * u - ux * h


def lights():
    out = []

    def rect(p, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=at(*p), aim=[round(float(a), 3) for a in aim], width=round(width, 3), height=round(height, 3),
                        colour=list(colour), lumens=lumens, reach=reach))

    def point(p, colour, lumens, reach):
        out.append(dict(kind="point", at=at(*p), colour=list(colour), lumens=lumens, reach=reach))
    flood, pale = (255, 214, 160), (255, 226, 186)
    for k in range(4):
        nx, ny = ALONG[k][1], -ALONG[k][0]
        tx, ty = ALONG[k]
        h, w = (HY, HX) if k % 2 == 0 else (HX, HY)
        lo = 16.6 if k != 2 else 22.0
        away = 1.0 if k == 0 else 2.6
        for u in (-0.72 * w, 0.0, 0.72 * w):                              # up the shaft, from the base's roof
            if k == 0 and u == 0:
                rect((*turn(k, u, h + 0.9), 19.9), (-0.12 * nx, -0.12 * ny, 1), 1.0, 0.4, flood, 1500, 34.0)
                continue
            rect((*turn(k, u, h + away), lo), (-0.13 * nx, -0.13 * ny, 1), 2.0, 0.5, flood, 2700, 40.0)
        for u in (-0.55 * w, 0.0, 0.55 * w):                              # the bell stage, from its walk
            rect((*turn(k, u, h - 0.45), 48.4), (-0.22 * nx, -0.22 * ny, 1), 1.6, 0.3, pale, 560, 14.0)
        hh = BY if k % 2 == 0 else BX
        for u in (-1.9, 1.9):                                             # the lantern, from the bell stage's roof
            rect((*turn(k, u, hh - 0.75), 58.6), (-0.10 * nx, -0.10 * ny, 1), 1.4, 0.3, pale, 760, 18.0)
        rect((*turn(k, 0.0, 2.62), 70.5), (-0.28 * nx, -0.28 * ny, 1), 1.0, 0.2, pale, 260, 9.0)       # the drum and dome
    for a in range(4):                                                    # the copper lantern and the galleon
        t = math.pi / 4 + a * math.pi / 2
        rect((2.5 * math.cos(t), AY + 2.5 * math.sin(t), 74.6), (-0.42 * math.cos(t), -0.42 * math.sin(t), 1), 0.4, 0.2, pale, 260, 10.0)
    for s in (-1, 1):                                                     # the front: behind the balconies' rails, and the pilasters
        for u in WINS:
            rect((s * u, -0.75, 4.45), (0, 0.24, 1), 1.3, 0.2, flood, 190, 7.5)
        for u in (5.57, 17.2):
            rect((s * u, -1.5, 1.9), (0, 0.16, 1), 0.9, 0.3, flood, 330, 13.0)
        rect((s * 3.35, -1.7, 1.5), (0, 0.20, 1), 0.8, 0.3, flood, 330, 13.0)
        rect((s * 1.9, -1.0, 10.9), (-0.1 * s, 0.35, 1), 0.7, 0.2, flood, 150, 7.0)
        for v in SIDE:
            rect((s * 18.75, v, 4.45), (-0.24 * s, 0, 1), 1.2, 0.2, flood, 180, 7.5)
        for v in (0.9, 11.9):
            rect((s * 19.6, v, 0.4), (-0.18 * s, 0, 1), 0.9, 0.3, flood, 280, 13.0)
    point((0.0, 0.62, 4.6), WARM, 260, 7.0)                               # the doorway's lantern
    point((0.0, 4.0, 5.0), WARM, 420, 9.0)
    for x, y in LANTERNS:
        point((x, y, 3.05), WARM, 90, 5.0)
    for x, y in STREET_LAMPS:
        point((x, y - 1.6, 8.7), (255, 222, 180), 900, 20.0)
    return out


LANTERNS = [(-18.62, 4.8), (-18.62, 7.7), (-19.05, 40.2)]
STREET_LAMPS = [(x, kerb(x) + 0.9) for x in (-13.2, 13.6)]
TREES = [(-6.8, -7.6, 1, 0.62), (16.4, -7.2, 2, 0.66), (-15.6, -7.9, 0, 0.40), (22.4, 9.0, 0, 0.55), (22.0, 20.5, 1, 0.75), (21.6, 32.0, 2, 0.8), (22.2, 43.5, 0, 0.62)]


def props():
    out = []
    for i, (x, y, n, k) in enumerate(TREES):
        name = "IslandTree0%d" % (n + 1)
        out.append({"mesh": "/Game/Plants/%s/SM_%s.SM_%s" % (name, name, name), "at": at(x, y, 0.02), "yaw": 83 * i % 360, "scale": k})
    out.append({"kind": "TrashCanSlat", "at": at(9.6, kerb(9.6) + 1.5, WALK_UP + 0.02), "yaw": 0, "scale": 1.0})
    out.append({"kind": "HydrantRed", "at": at(-17.0, kerb(-17.0) + 0.9, WALK_UP + 0.02), "yaw": 0, "scale": 1.0})
    return out


def game(q):
    """A preview lamp at the game's scale: exposure is fixed there and the Blender renders read far dimmer."""
    z = q["at"][2]
    k = 0.5 if q["kind"] == "point" or z < 12 else 0.11 if z < 25 else 0.18    # (25 m down: the base roof's floods, close under the shaft)
    return dict(q, lumens=round(q["lumens"] * k))


def build():
    """The Blender geometry as a kit.Mesh, with the lights and the props."""
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if name.endswith("_P"):
            P, N, C_, U = (data[name[:-2] + s].astype(float) for s in ("_P", "_N", "_C", "_U"))
            kind = "Stucco" if name == "Trowel_P" else name[:-2]           # (the game has no trowelled stucco of its own)
            part = m.parts.get(kind) or ([], [], [], [])
            m.parts[kind] = tuple(list(a) + list(b) for a, b in zip(part, (P, N, U, C_)))
    m.lights = [game(q) for q in lights()]
    m.props.extend(props())
    return m
