"""The Miami-Dade County Courthouse (Dade County Courthouse), 73 W Flagler Street, Miami:
A. Ten Eyck Brown, architect, with August Geiger, associate; built 1925-28 by the Fleischer
Engineering & Construction Co. round and over the courthouse of 1904, dedicated 6 September
1928, the tallest building in Florida then and for 34 years after. Twenty-eight storeys on a steel
frame, Neo-Classical: a three-storey base of Stone Mountain granite with six fluted Doric columns
before a deep portico on the north and south fronts and engaged ones on the east and west; a
second base with engaged columns and leafy "Egyptian" capitals; a square shaft; an eight-sided
crown with a pediment on each front; and a stepped pyramid of lead. The upper walls are terra
cotta glazed to match the granite. Empty today: the courts moved next door in 2025-26.

Its geometry is modelled in Blender (courthouse_blender.py, which writes
models/courthouse_geo.npz); this holds its dimensions, place, lights and props, and hands the
mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/courthouse_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py courthouse

Sources (looked at and measured from; no textures taken)
  - the National Register nomination (NRHP 88002983, listed 4 January 1989; NPS scan): architects,
    dates, materials, the slate terrace 5 ft above the walk and the main floor 6 ft above that, the
    bases 168 ft and 138 ft square, the storeys of the shaft, crown and roof. SAH Archipedia: the builder;
  - place: OpenStreetMap way 294683600 (Bing-traced): its centre and bearing. Its size is the
    nomination's 168 ft (51.2 m), not the 50.0 x 53.7 m traced;
  - dimensions: a camera solve over Google Street View (NW 1st Street, Aug 2026,
    uWRxBiuoKWciq5poYO_0wA; W Flagler Street, Mar 2026, 2ctYU8hSnyE0Zbu56bnJeQ) and an aerial photo
    from the north-west (Wikimedia Commons, Dadecountycourthouse.jpg), 333 points to about 2 px: the
    bays, storeys, windows and cornices up to the shaft's top, to about 0.15 m;
  - the crown: that aerial and a telephoto of February 2024 (Commons, "Miami Dade Courthouse, Feb
    2024"), which fits less well (about 9 px): its heights are good to 0.5-1 m;
  - the total, 361 ft (110.0 m) to the finial (Wikipedia, OSM's ele). The nomination says 336 ft and
    SAH 335 ft; the photographs agree with 361 within a metre;
  - today's look: Street View 2026 on all four sides (NW 1st Avenue Oct 2026, NW Miami Court Mar 2026),
    Google's 2026 satellite view for the terrace, steps and planting.
Estimates: every depth and projection (reveals, cornices, columns' engagement), the portico's depth
and what is inside it past the columns, the crown's heights as above, the roof's tier count (16) and
rise, the lantern, the terrace's stairs and ramps on the east and west, the furniture's exact spots, the
carvings (shaped after the photographs, not measured), which windows are lit, and all the floodlighting (no
dated night photograph found; the nomination says only "brilliantly lighted each night").
The garage doors stand at street level: the real ramps go down, which the game's ground cannot.

The frame: x east along W Flagler Street from the base's south-west corner, y north into the lot, z up
from the sidewalk (metres). The Blender script works about the centre, C = W / 2 in from both.
"""
import math
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "courthouse_geo.npz")

# --- Plan (m, from the centre) ---------------------------------------------------------------
W = D = 51.2                          # the base, 168 ft square
C = W / 2
H1 = C
BAY = 4.54                            # the columns' spacing; columns at +-0.5, 1.5, 2.5 of it
W3 = [0, 4.63, 9.26, 13.89, 18.42, 23.06]       # the third floor's windows, either side of the middle
CORNER_WINS = (18.42, 23.06)
ANTA = (14.72, 16.68)                 # the pilasters that end the colonnade
PORCH, ALCOVE, SCREEN, DOORWALL = 4.5, 5.95, 7.8, 9.6      # behind the face: back wall; half-width; inner columns; doors
H2, ARM = 21.04, 16.70                # the second base, 138 ft, and its arms (the corners are notched)
B2 = 4.56
H7, BREAK, H7C = 12.42, 7.90, 12.72   # the shaft; its middle, which stands forward and goes on up as the crown
RET = 1.65                            # the crown's faces' returns to the diagonal walls
HA, PA = 10.25, 7.30                  # the attic under the roof: half its width, and to its corner

# --- Heights (m above the sidewalk) --------------------------------------------------------------
TERRACE, FLOOR = 1.52, 3.35           # 5 ft, and 6 ft more
WIN1, WIN2, WIN3 = (4.43, 7.95), (9.42, 11.60), (14.24, 15.94)
CAP = (11.05, 11.56, 11.77)           # the echinus, the abacus, the architrave's bed
ARCH, FRIEZE, CORN = 12.48, 13.32, (13.54, 14.02)
STRING, COPING = (16.20, 16.42), (16.66, 17.72)
DECK1 = 17.15
WIN4, WIN5, WIN6 = (17.80, 19.85), (21.07, 23.28), (24.74, 27.14)
CAP2 = (26.72, 27.72)
ARCH2, FRIEZE2, CORN2, RAIL2 = 28.35, 29.05, (29.30, 30.28), 31.58
STOREY, HEAD19, WINH, ROWS = 3.22, 71.0, 1.93, 13      # the shaft's storeys, 7th to 19th
SHAFT_TOP = 71.72
RAIL7 = 73.08
W20, W21, W22 = (72.10, 73.85), (74.85, 77.30), (77.90, 80.30)
FR23, CORN23 = (80.72, 81.80), (82.05, 83.25)
W23 = (83.55, 84.72)
PED = 85.86                           # the pediments' bed; apex:
APEX = 88.95
W24 = (88.45, 90.15)
EAVE = 91.10
TIER0, TIER1, TOP = 92.15, 93.70, 106.60
TIERS = 15
LANTERN, SPIRE, FINIAL = 108.35, 109.20, 110.0

# --- The terrace and the street (from the centre) ---------------------------------------------------
T_W, T_E, T_S, T_N = -34.6, 33.4, -33.0, 35.3
STEPS = 28.0                          # the front steps' half-length, to the pedestals
# The game's own kerbs (Content/Data/roads.bin): its streets lie 2 to 6 m further out than the real
# ones (-38.2, 36.6, -44.0, 45.0 off the photographs), and not quite square to the building.
CURB_W, CURB_E, CURB_S, CURB_N = -40.1, 41.05, -49.4, 51.7
KERBS = {"s": ((-44.3, 44.9), (-50.45, -48.35)), "n": ((-46.1, -25.8, -5.9, 44.2), (48.95, 51.15, 52.15, 52.45)),
         "w": ((-54.2, -15.3, 52.7), (-39.2, -39.8, -41.0)), "e": ((-52.1, 56.2), (41.4, 40.7))}

# --- Colours (sRGB) -------------------------------------------------------------------------------
GRANITE = (204, 200, 191)
TERRA = (208, 204, 195)               # the glazed terra cotta, tinted to the granite
STEP = (176, 172, 163)
GRIME = (92, 88, 80)
LEAD = (134, 138, 142)
SLATES = [(108, 116, 108), (96, 108, 104), (118, 116, 116), (106, 96, 102), (126, 128, 122), (88, 98, 98)]
FRAME = (198, 190, 168)               # the casements' cream mullions
SASH = (44, 42, 38)
BRONZE = (60, 64, 56)                 # weathered, going green
DARKBRONZE = (46, 38, 30)
PURPLE = (116, 74, 104)               # the lanterns' old glass, sunned purple
IRON = (30, 31, 32)
CONC = (196, 188, 174)                # the terrace's cast-stone balustrade
WARM = (255, 200, 136)

# --- How build.py places it ----------------------------------------------------------------------------
_CX, _CZ = -7800.28, -1403.68         # the centre of the way, in game metres (x east, z south)
_UX, _UZ = 0.999997, -0.0024          # its south side's bearing
_SX, _SZ = _CX - C * _UX - C * _UZ, _CZ - C * _UZ + C * _UX      # the base's south-west corner
SITE = {"front_south": [_SX, _SZ], "front_north": [_SX + W * _UX, _SZ + W * _UZ], "back_hint": [_CX, _CZ]}
LOT = [CURB_W + C, CURB_S + C, CURB_E + C, CURB_N + C]
FOOTPRINT = [T_W + C, -36.4 + C, T_E + C, 38.8 + C]
NEON_BRIGHTNESS = 5.0
PREVIEWS = {
    "front": dict(eye=(C, -260.0, 40.0), at=(C, 0, 52.0), fov=26, night=False),
    "threequarter": dict(eye=(-90.0, -110.0, 30.0), at=(C, C, 46.0), fov=44, night=False),
}

# --- Things about it (from the centre) ---------------------------------------------------------------------
LAMPS = [(u, T_S + 0.75) for u in (-21.4, -6.95, 12.4)] + [(u, T_N - 0.75) for u in (-20.6, -8.1, 8.1, 20.6)]      # bronze, twin lanterns
STREET_LAMPS = [(u, CURB_S + 1.0, 0) for u in (-21.2, -1.0, 19.2)] + [(CURB_W + 0.9, v, 1) for v in (-24.0, 1.0, 27.0)] \
    + [(CURB_E - 0.9, v, 1) for v in (-26.0, 9.0, 27.0)]
PALMS = [(T_W - 0.85, v, k) for v, k in ((-3.0, 1.0), (4.6, 1.05), (24.6, 0.94), (28.7, 1.06), (32.4, 1.0))] \
    + [(T_E + 0.85, v, k) for v, k in ((-16.5, 1.04), (-8.0, 0.98), (6.4, 0.95), (13.5, 1.03), (26.0, 1.0), (30.0, 0.92))]
HEDGES = [(-1, -18.2, -9.4), (-1, -4.2, 10.4), (1, -21.0, -2.8), (1, 2.8, 16.8)]      # side, from, to
GARAGE = {-1: (-6.8, 1.75), 1: (0.0, 1.85)}                                          # the ramps' middle and half-width
SIDE_STEPS = [(-1, 14.6, 3.6), (-1, -22.0, 3.0), (1, 21.0, 3.4)]                     # side, middle, half-width
POTS = [(34.6, 40.6, 1.05), (31.0, 42.6, 1.05), (-34.6, 41.0, 0.9)]
STATUE = (24.0, -30.2)
FLAGPOLES = [(-29.9, -31.4), (-22.4, -31.4)]
LANTERNS = []                          # the portico's wall lanterns: filled by the Blender script's own rule
for _s in (-1, 1):
    LANTERNS += [(_s * (ANTA[0] - 0.42), 1.2), (_s * (2.5 * BAY - 0.0), PORCH - 0.55), (_s * 1.5 * BAY, PORCH - 0.55), (_s * (ALCOVE - 0.42), 6.1)]


def at(u, v, z):
    return [round(float(u + C), 3), round(float(v + C), 3), round(float(z), 3)]


def turn(k, u, d):
    """Face k's (0 south, 1 east, 2 north, 3 west) point u to the right and d out from the centre."""
    ux, uy = ((1, 0), (0, 1), (-1, 0), (0, -1))[k]
    return ux * u + uy * d, uy * u - ux * d


def lights():
    """[dict], in the frame: the portico's, the lanterns', the floods on the ledges, the street's."""
    out = []

    def rect(p, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=at(*p), aim=[round(float(a), 3) for a in aim], width=round(width, 3), height=round(height, 3),
                        colour=list(colour), lumens=lumens, reach=reach))

    def point(p, colour, lumens, reach):
        out.append(dict(kind="point", at=at(*p), colour=list(colour), lumens=lumens, reach=reach))
    flood, cool = (255, 222, 178), (255, 232, 200)
    for k in (0, 2):
        for u in (-11.35, -6.8, 0.0, 6.8, 11.35):                   # the portico, lit from its lanterns
            point((*turn(k, u, H1 - 2.6), 9.2), WARM, 420, 9.0)
        point((*turn(k, 0.0, H1 - 8.7), 8.6), WARM, 330, 7.0)
        point((*turn(k, 0.0, H1 - 6.2), 9.0), WARM, 330, 7.0)
    for u, v in LAMPS:
        point((u, v, 5.35), (255, 196, 150), 300, 10.0)
    for x, y, _ in STREET_LAMPS:
        point((x, y, 6.75), (255, 220, 178), 620, 16.0)
    for k in range(4):
        nx, ny = turn(k, 0, 1.0)
        tx, ty = turn(k, 1.0, 0)
        if k in (1, 3):
            for u in (-13.6, -4.54, 4.54, 13.6):                    # up the engaged columns, from the terrace
                rect((*turn(k, u, H1 + 3.4), 2.0), (-0.42 * nx, -0.42 * ny, 1.0), 2.4, 0.4, flood, 520, 15.0)
        for u in (-20.8, 20.8):
            inside = k == 0 and u < 0                               # (this one stands on the ramp, behind its wall)
            rect((*turn(k, u, H1 + (1.3 if inside else 3.4)), 2.7 if inside else 2.0), (-0.42 * nx, -0.42 * ny, 1.0), 2.0, 0.4, flood, 380, 15.0)
        for u in (-11.4, -3.8, 3.8, 11.4):                          # the second base, from the first's roof
            rect((*turn(k, u, H1 - 1.1), DECK1 + 0.5), (-0.40 * nx, -0.40 * ny, 1.0), 3.4, 0.4, flood, 620, 17.0)
        for u in (-9.6, 0.0, 9.6):                                  # the shaft, from the second's: three to a side, bright at the foot
            rect((*turn(k, u, H2 - 1.6), 31.2), (-0.17 * nx, -0.17 * ny, 1.0), 3.6, 0.6, flood, 2600, 46.0)
        for s in (-1, 1):                                           # the crown, from the shaft's corners
            rect((*turn(k, s * 10.4, H7C + 0.9), 72.2), (-0.30 * nx - 0.45 * s * tx, -0.30 * ny - 0.45 * s * ty, 1.0), 1.6, 0.5, cool, 620, 18.0)
        rect((*turn(k, 0.0, HA + 1.4), 87.0), (-0.2 * nx, -0.2 * ny, 1.0), 5.0, 0.4, cool, 500, 9.0)      # and the attic
        for u in (-4.6, 4.6):                                        # the roof
            rect((*turn(k, u, HA + 6.6), 88.2), (-0.86 * nx, -0.86 * ny, 1.0), 3.0, 0.6, cool, 1900, 32.0)
    return out


def props():
    """The game's own palms and plants (Content/Plants, Content/Data/props.json)."""
    out = []
    for i, (x, y, k) in enumerate(PALMS):
        out.append({"mesh": "/Game/Plants/DatePalm/SM_DatePalm.SM_DatePalm", "at": at(x, y, 0.05), "yaw": 47 * i % 360, "scale": round(PALM_SCALE * k, 3)})
    for i, (x, y, r) in enumerate(POTS):
        for j in range(3):
            a = 2.1 * j + i
            out.append({"kind": ("TropicalPlants_16", "TropicalPlants_17", "TropicalPlants_21")[j], "at": at(x + 0.32 * r * math.cos(a), y + 0.32 * r * math.sin(a), 0.80 * r),
                        "yaw": 80 * i + 50 * j, "scale": round(0.66 * r, 3)})
    for i, (x, y, n, k) in enumerate(TREES):
        name = "IslandTree0%d" % (n + 1)
        out.append({"mesh": "/Game/Plants/%s/SM_%s.SM_%s" % (name, name, name), "at": at(x, y, 0.05 if i == 0 else 0.84), "yaw": 70 * i, "scale": k})
    out.append({"kind": "TrashCanSlat", "at": at(-30.0, CURB_S + 1.4, 0.03), "yaw": 0, "scale": 1.0})
    out.append({"kind": "TrashCanSlat", "at": at(20.0, CURB_N - 1.6, 0.03), "yaw": 0, "scale": 1.0})
    out.append({"kind": "HydrantRed", "at": at(33.0, CURB_S + 0.9, 0.03), "yaw": 0, "scale": 1.0})
    return out


PALM_SCALE = 1.45                       # the date palm at 10.6 m (the real sabals reach about 12, on narrower crowns)
TREES = [(-35.7, -11.6, 0, 1.0)] + [(x, y, 1 + i % 2, 0.55) for i, (x, y, _) in enumerate(POTS)]      # x, y, which, size: a gumbo limbo; the bowls' small trees


def settle(P):
    """Points (in the frame) as the game's streets need them: the pavement swung to the kerbs'
    own lines and climbing the 5 cm its sidewalks do, with all that stands on it."""
    P = np.array(P, float)
    x, y = P[..., 0] - C, P[..., 1] - C
    line = lambda k, t: np.interp(t, *KERBS[k])  # noqa: E731
    out = lambda v, a, b: np.clip((v - a) / (b - a), 0, 1)  # noqa: E731
    dx = (line("w", y) - CURB_W) * out(x, -36.6, CURB_W) + (line("e", y) - CURB_E) * out(x, 35.4, CURB_E)
    dy = (line("s", x) - CURB_S) * out(y, T_S - 3.4, CURB_S) + (line("n", x) - CURB_N) * out(y, T_N + 3.4, CURB_N)
    edge = np.minimum(np.minimum(x - CURB_W, CURB_E - x), np.minimum(y - CURB_S, CURB_N - y))
    P[..., 2] += np.where(P[..., 2] < -0.08, -0.1, 0.05 * np.clip(4.05 - edge, 0, 1))      # (the kerb's foot goes into the road)
    P[..., 0] += dx
    P[..., 1] += dy
    return P


def in_game(kind, C_, N, P):
    """The colours as the game needs them (linear): its sun is yellower than the photographs',
    and nothing bounces light up into the mouldings."""
    C_ = C_.copy()
    if kind == "Stone":
        C_[:, :3] *= (0.92, 0.95, 1.03)
        C_[:, :3] *= 1 + 0.9 * np.clip(-N[:, 2:3] - 0.15, 0, 1)
    elif kind == "Fabric":                                     # the portico's ceiling glows by day
        C_[:, :3] *= np.where(N[:, 2:3] < -0.7, 0.45, 1.0)
    elif kind == "Stucco":                                     # the slates: quieter
        t = ((abs(P[:, 2] - TERRACE) < 0.03) & (N[:, 2] > 0.9))[:, None]
        C_[:, :3] = np.where(t, 0.35 * C_[:, :3] + 0.65 * C_[:, :3].mean(1, keepdims=True) * (0.98, 1.0, 1.0), C_[:, :3])
    return np.clip(C_, 0, 1)


def lamp(q):
    """A light as bright as the game needs it: its washes come out about three times the preview's."""
    z = q["at"][2]
    if q["kind"] == "point":
        return 0.75 if z > 8 else 0.45
    return 0.5 if z < 5 else 0.27 if z < 60 else 0.18 if z < 88 else 0.12


def build():
    """The Blender geometry as a kit.Mesh, with the lights and the props."""
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if not name.endswith("_P"):
            continue
        kind = name[:-2]
        P, N, C_, U = (data[kind + s].astype(float) for s in ("_P", "_N", "_C", "_U"))
        m.parts[kind] = (list(settle(P)), list(N), list(U), list(in_game(kind, C_, N, P)))
    m.lights = lights()
    m.props.extend(props())
    for q in m.lights:
        q["lumens"] = round(q["lumens"] * lamp(q), 1)
    for q in m.lights + m.props:
        q["at"] = [round(float(v), 3) for v in settle(q["at"])]
    return m
