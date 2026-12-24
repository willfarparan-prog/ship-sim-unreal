"""The Alfred I. duPont Building, 169 E Flagler Street, Miami: Marsh & Saxelbye's seventeen-storey
Depression Moderne tower for the Florida National Bank & Trust Company, 1937-39, the first
skyscraper built in Miami after the bust. A black granite street storey with gilt letters and
brass doors, a tall limestone banking floor under a carved belt, then thirteen storeys of
windows in unbroken vertical strips with dark green spandrels, to pleated Deco parapets; on
NE 2nd Avenue the middle breaks forward and steps up twice to the crown.

Its geometry is modelled in Blender (dupont_blender.py, which writes models/dupont_geo.npz);
this holds its dimensions, place, lights and props, and hands the mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/dupont_blender.py -- --render day night street match

Sources
  - the National Register nomination (NRHP 88002984, 1988) and the City of Miami's designation
    report: architects, dates, 17 storeys, steel frame, the materials, twelve bays on Flagler
    Street and fourteen on NE 2nd Avenue, the set-back 16th (eight bays) and 17th (six), the
    two-over-two sash, the green spandrels, the octagonal windows, the lobby;
  - place: OpenStreetMap way 467891295 (17 levels, "260 ft"): the corners, 52.9 by 43.55 m;
  - both fronts: camera solves on Google Street View (NE 2nd Avenue gzzcHSuyAkcAU3uV4-OcYA and
    Flagler Street AlXMfphFRgMAaeikaPDAbQ, 2026, with a far one from 226 E Flagler): the bays,
    storeys, belt, parapets; to about 10 cm below the belt and 30 cm at the top;
  - the street storey, which a sidewalk shed hides since 2026: the same places in February
    2021, April 2022 and August 2024 (jT13jyRubk4hpeMTSRYe9w, y8624isSghfqaRY959Bkpw,
    R5U2UijVY00WxqhzDqp4OA): slabs, entrances, octagons, shop openings;
  - details and colours: Wikimedia Commons, Category:Alfred I. DuPont Building (the frieze,
    grilles, spandrels, crown, doors); the lobby from its Google interior view.
Estimates: every depth and projection; the west ends' window spacing; the light court's walls;
the sides of the 16th and 17th storeys; the roof's machine room (up to OSM's 260 ft: the
crown itself measures 75.6 m); the lobby's size; the shops' insides; the carvings' relief
(shaped after photographs); the night lighting; the street's trees and furniture.
Left out: the temporary shed.

The frame: x east along Flagler Street from the lot's south-west corner, y north into the lot,
z up from the sidewalk (metres).
"""
import math
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "dupont_geo.npz")

# --- Plan (m) ----------------------------------------------------------------------------
W, D = 52.90, 43.55
XT = 9.50                             # the tower's west wall; west of it a one-storey annex
CX, CY = (XT + W) / 2, D / 2          # the fronts' middles
WING_S, WING_N = 15.3, 15.7           # the two wings' depths, the light court between them
SPINE = 34.2                          # the court's east wall (x)
BREAK, OUT = 7.95, 0.30               # NE 2nd Avenue's breakfront: half its width, how far out
SHOULDER = 11.2                       # half the 16th storey's width
BACK16, BACK17 = 34.2, 36.2           # how far west the two set-back storeys reach (x)

# Window bays from each front's middle: (centre, width, kind)
SOUTH = [(s * c, 2.24, "pair") for c in (1.53, 5.42, 8.46, 12.36, 15.50) for s in (-1, 1)] + [(s * 19.15, 1.10, "end") for s in (-1, 1)]
EAST_WINGS = [(s * c, 2.20, "pair") for c in (9.18, 12.42, 15.72) for s in (-1, 1)] + [(s * 19.25, 1.05, "end") for s in (-1, 1)]
EAST_MID = [s * c for c in (0.92, 3.44, 5.30) for s in (-1, 1)]
MID_W = 1.16

# --- Heights (m above the sidewalk) ---------------------------------------------------------
SLABS = [0.0, 0.75, 2.40, 3.17, 4.05, 5.55, 6.35]      # the granite's joints
GRANITE, SOFFIT = 6.35, 4.05
BANK_SILL = 6.62
BANK_S, BANK_E = 12.55, 13.15         # the banking floor's window heads
TEXT = (13.70, 14.28)                 # FLORIDA NATIONAL BANK & TRUST CO
FRIEZE = (14.82, 15.50)
LEDGE = (15.70, 16.90)
SILL, STOREY, WIN_H, ROWS = 17.38, 3.466, 1.90, 13
HEAD15 = SILL + 12 * STOREY + WIN_H   # 60.87
PARAPET = 63.60
W16 = (63.95, 65.90)
SHOULDER_TOP = 69.50
W17 = (68.45, 69.55)
CROWN = 75.60
MACHINE = 79.20

# --- The street storey (from the front's middle) ------------------------------------------------
ENT_S, ENT_E = (3.36, 2.42, 6), (2.56, 1.74, 4)        # half the recess at the face, at the doors; leaves
RECESS = 1.05
DOOR_H, GRILLE = 2.55, (2.74, 3.92)
OCT_S, OCT_E = 18.9, 4.56
OCT_Z, OCT_R = 3.60, 0.49
SHOPS_S = [(-16.9, -11.4), (-10.5, -4.95), (4.95, 10.5), (11.4, 16.9)]
SHOPS_E = [(-17.4, -8.25), (8.25, 17.4)]

# --- Colours (sRGB) ----------------------------------------------------------------------------
STONE = (214, 203, 184)
STONE_TRIM = (208, 197, 179)
GRIME = (86, 78, 68)
GRANITE_C = (46, 45, 45)
JOINT = (112, 110, 107)
GREEN = (38, 72, 62)                  # frames and mullions
SASH = (24, 40, 38)
SPANDREL = (62, 74, 70)
SPANDREL_SUN = (112, 122, 100)        # bleached on the south front
ALU = (158, 166, 172)
BRASS = (216, 180, 118)
GILT = (226, 190, 122)
BRONZE = (74, 54, 34)
WHITE = (232, 229, 220)
COURT = (206, 198, 182)
IRON = (40, 38, 38)
AWNING = (8, 104, 78)
WARM = (255, 220, 176)

# --- How build.py places it -----------------------------------------------------------------------
SITE = {"front_south": [-7376.67, -1369.47], "front_north": [-7323.78, -1370.34], "back_hint": [-7350.0, -1392.0]}
KERB_S, KERB_E = 6.95, 4.55             # the game's kerbs (Content/Data/roads.bin), out from the walls
LOT = [-0.3, -KERB_S - 0.1, W + KERB_E + 0.1, D + 0.3]
FOOTPRINT = [0.0, -0.4, W + 0.6, D]
NEON_BRIGHTNESS = 5.0
PREVIEWS = {
    "front": dict(eye=(CX, -190.0, 36.0), at=(CX, 0, 38.0), fov=26, night=False),
    "threequarter": dict(eye=(W + 80.0, -80.0, 8.0), at=(W - 10, 10, 34.0), fov=44, night=False),
}

STREET_LAMPS = [(6.0, -KERB_S + 0.8, 0), (25.2, -KERB_S + 0.8, 0), (44.5, -KERB_S + 0.8, 0), (W + KERB_E - 0.8, 12.6, 1), (W + KERB_E - 0.8, 38.0, 1)]
PALMS = [(12.6, -KERB_S + 1.2, 0.92), (35.8, -KERB_S + 1.2, 1.0), (W + 2.6, -KERB_S + 1.6, 1.06)]
TREES = [(W + KERB_E - 1.1, 7.0, 1, 1.30), (W + KERB_E - 1.1, 16.0, 1, 1.15), (W + KERB_E - 1.1, 41.4, 1, 1.20), (42.1, -KERB_S + 1.2, 1, 0.95)]
BOXES = [(W + 1.05, CY + 6.9, 1.9, 0.9)]                       # the square metal planter by the bank's door
CAFE = [(17.0, -1.5), (19.4, -1.6), (W + 1.7, 9.0), (W + 1.7, 11.6)]
SEATS = [(9.4, -KERB_S + 1.2), (31.0, -KERB_S + 1.1), (40.2, -KERB_S + 1.2)]


def climb(x, y):
    """How far the pavement has risen at a point: the game's sidewalks climb 5 cm to their kerb."""
    return 0.05 * np.clip(np.maximum(-np.asarray(y) / KERB_S, (np.asarray(x) - W) / KERB_E), 0, 1)


def lights():
    """[dict], in the frame: the lobby, the entrances, the shops, the street."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(float(v), 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(float(v), 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    for k in (3.2, 7.2):                                       # the two lobbies
        point((CX, k, 3.5), WARM, 520, 9.0)
        point((W + OUT - k, CY, 3.5), WARM, 520, 9.0)
    rect((CX, -0.35, 3.98), (0, 0.55, -1.0), 4.6, 0.4, WARM, 330, 6.5)          # under the soffits, on the brass
    rect((W + OUT + 0.35, CY, 3.98), (-0.55, 0, -1.0), 3.4, 0.4, WARM, 270, 6.5)
    rect((CX, -1.5, 3.7), (0, 1.0, 0.75), 4.6, 0.3, (255, 214, 160), 85, 5.0)      # on the gilt letters
    rect((W + OUT + 1.5, CY, 3.7), (-1.0, 0, 0.75), 4.6, 0.3, (255, 214, 160), 85, 5.0)
    for a, b in SHOPS_S:
        rect((CX + (a + b) / 2, 0.25, 3.1), (0, -0.7, -1.0), b - a - 0.6, 0.4, (255, 206, 146), 260, 6.5)
    for a, b in SHOPS_E:
        rect((W - 0.25, CY + (a + b) / 2, 3.1), (0.7, 0, -1.0), b - a - 0.6, 0.4, (255, 214, 164), 300, 6.5)
    rect((4.7, 0.2, 3.0), (0, -0.7, -1.0), 6.0, 0.4, (255, 226, 190), 200, 6.0)
    for a, b in (SHOPS_S[0], SHOPS_S[1], SHOPS_E[0]):          # the rooms open to the street
        if a > -17.2:
            point((CX + (a + b) / 2, 2.6, 2.7), (255, 190, 120), 260, 6.0)
    point((W - 2.4, CY - 12.8, 2.7), (255, 204, 140), 300, 7.0)
    for x, y, _ in STREET_LAMPS:
        point((x, y, 5.6), (255, 220, 176), 620, 15.0)
    for x in (14.0, 25.0, 37.0, 48.0):                         # the street's glow up the stone (above the granite and facing
                                                               # past it, or its polish mirrors them as bright bars)
        rect((x, -5.0, 8.0), (0, 0.3, 1.0), 8.0, 0.6, (255, 222, 186), 480, 18.0)
    for y in (5.0, 16.0, 27.0, 38.0):
        rect((W + 5.0, y, 8.0), (-0.3, 0, 1.0), 8.0, 0.6, (255, 222, 186), 480, 18.0)
    return out


def props():
    """The game's own palms, trees and cafe sets (Content/Plants, Content/Data/props.json)."""
    out = []
    for i, (x, y, k) in enumerate(PALMS):
        out.append({"mesh": "/Game/Plants/DatePalm/SM_DatePalm.SM_DatePalm", "at": [x, y, 0.12], "yaw": 67 * i, "scale": round(1.05 * k, 3)})
    for i, (x, y, n, k) in enumerate(TREES):
        name = "IslandTree0%d" % (n + 1)
        out.append({"mesh": "/Game/Plants/%s/SM_%s.SM_%s" % (name, name, name), "at": [x, y, 0.05], "yaw": 80 * i, "scale": k})
    for x, y, w, h in BOXES:
        for j in (-0.45, 0.45):
            out.append({"kind": "TropicalPlants_17", "at": [x, y + j, h - 0.1], "yaw": 100 * j, "scale": 0.36})
    for i, (x, y) in enumerate(CAFE):
        out.append({"kind": "BistroSet", "at": [x, y, 0.03], "yaw": (0 if y < 0 else 90) + 8 * i, "scale": 1.0})
    out.append({"kind": "TrashCanSlat", "at": [28.4, -KERB_S + 0.9, 0.03], "yaw": 0, "scale": 1.0})
    out.append({"kind": "BikeRack", "at": [39.0, -KERB_S + 0.9, 0.03], "yaw": 0, "scale": 1.0})
    out.append({"kind": "AFrameMenu", "at": [21.7, -1.6, 0.03], "yaw": 12, "scale": 1.0})
    for p in out:
        x, y, z = p["at"]
        p["at"][2] = round(float(z + climb(x, y)), 3)
    return out


LIGHT = 0.36                          # the game shows a lamp's wash about three times as strong as the preview


def in_game(kind, C, N, P):
    """The colours as the game needs them (linear), as for the Ingraham Building."""
    C = C.copy()
    if kind == "Stone":
        C[:, :3] *= (0.90, 0.94, 1.03)
        C[:, :3] *= 1 + 1.0 * np.clip(-N[:, 2:3] - 0.15, 0, 1)
    elif kind == "Fabric":
        C[:, :3] *= (0.6, 0.42, 0.46)
    return np.clip(C, 0, 1)


def build():
    """The Blender geometry as a kit.Mesh, with the lights and the props."""
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if not name.endswith("_P"):
            continue
        kind = name[:-2]
        P, N, C, U = (data[kind + s].astype(float) for s in ("_P", "_N", "_C", "_U"))
        C = in_game(kind, C, N, P)
        if kind == "Bronze":                                   # brass goes brown in Bronze: Enamel keeps its colour
            kind = "Enamel"
            C[:, :3] *= (0.62, 0.55, 0.42)
        for have, more in zip(m.parts.setdefault(kind, ([], [], [], [])), (P, N, U, C)):
            have.extend(more)
    m.lights = lights()
    for q in m.lights:
        q["lumens"] = round(q["lumens"] * LIGHT, 1)
    m.props.extend(props())
    return m
