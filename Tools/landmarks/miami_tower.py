"""Miami Tower (CenTrust Tower, later Bank of America Tower), 100 SE 2nd Street, Miami:
I. M. Pei & Partners (Harold Fredenburgh), 1987. 47 storeys: a quarter circle whose square
corner is cut off, in three glass-and-aluminium tiers over the city's garage, with the
Metromover running through it. Built as it is today: the City National Bank signs, the 11th
floor's sky terrace, and the bank's red, green, blue and amber flood-lighting.

Its geometry is modelled in Blender (miami_tower_blender.py, which writes
models/miami_tower_geo.npz); this holds its dimensions, place and lights, and hands the mesh
to build.py.

  blender -b --factory-startup -P Tools/landmarks/miami_tower_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py miami_tower

Sources (photographs and 3D views were looked at and measured, no picture is used as a texture)
  - plan and place: OpenStreetMap ways 300232867 (tower), 300232868 (podium), 300232869 (garage),
    1105085928-32 (tiers), 995322726 (Metromover);
  - the tiers' plan and heights, the notches, the crown, the roof, the terrace: a camera solve over
    eleven Google Earth views (Feb 2025; residuals 0.1-0.5 m);
  - storeys: the white bands' spacing in those views and in Street View (2026): 1.900 m, two bands
    and two strips of glass a storey;
  - street level, signs, planting: Street View, SE 2nd Street and SE 1st Avenue, Mar-Aug 2026;
  - night: "CNBFL Miami Tower and Orlando Building" (Wikimedia Commons, 2021), miamitower.net;
    colorkinetics.com/global/showcase/miami-tower (216 fixtures, at floors 13, 20, 31 and 46).

Estimates: how far the aluminium rails stand out, the ground floor's recess depths, the garage's
louvre blades, the roof plant, tree and palm sizes, what is behind the glass, and the night colours
on the street sides (the photograph shows the curved front).

Frame: x west along SE 2nd Street from the garage's north-east corner, y south into the lot,
z up from the sidewalk. In the tower: u east along the north face and v south along the west face,
both from the corner that the entrance front cuts off.
"""
import math
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "miami_tower_geo.npz")

# --- The tower's plan (metres from the cut-off corner) -------------------------------------
CX, CY = 75.08, -0.23      # that corner, in the frame
CUT = 18.4                 # the entrance front takes this much off each face
R = (38.4, 43.0, 47.5, 52.2)   # where each tier's curve meets the straight faces: core, tiers 1 to 3
BULGE = 0.75               # the curve's inner corners lie this much further out
FACETS = (7, 7, 9, 9)      # flat facets in each quarter circle
TIP = 1.5                  # a tier's end: this much flush with the face, then 45 degrees back

# --- Bands: white aluminium, two a storey ---------------------------------------------------
PITCH = 1.900
B0, T0 = 1.46, 2.20        # the first band's bottom and top above the sidewalk
TOP = (93, 89, 59, 37)     # each tier's last band (its parapet)
NOTCH = (None, 57, 34, 18) # the band each tier's end notch comes down to


def bottom(k):
    return B0 + PITCH * k


def top(k):
    return T0 + PITCH * k


SOFFIT = 4.10              # over the ground floor's folded windows
HALL = 7.16                # over the entrance
FLOOR = 0.60               # the entrance's floor, four steps up

# --- The garage and the podium ----------------------------------------------------------------
GX, GY, GD = 74.9, -0.7, 74.4   # west face, north face, south face
TERRACE = 35.1
TERRACE_TOP = 36.1
PODIUM = 41.0
PODIUM_TOP = 41.9
DIAG = ((0.0, 23.0), (74.4, 60.9))   # the podium's front over the terrace
POOL = ((27.2, 46.7), 14.3)
DECK = 13.0                # the Metromover's
DRUM = ((55.0, 19.5), 7.5, 184.0)
WELL = ((58.5, 4.2), (70.8, 15.7), (64.8, 21.4), (53.5, 9.8))

# --- Colours (sRGB) ---------------------------------------------------------------------------
WHITE = (226, 221, 217)    # the bands: white with a breath of pink
GLASS = (92, 122, 138)
GLASS_CROWN = (128, 164, 166)
TEAL = (92, 134, 136)
LOUVRE = (176, 172, 168)
MARBLE = (44, 52, 47)
GRANITE = (172, 170, 166)
MEMBRANE = (222, 220, 217)

# --- How build.py places it ----------------------------------------------------------------------
W = 75.08
D = 74.4
_T = math.radians(1.3)
_O = (-7393.49, -1168.50)
SITE = {"front_south": [_O[0], _O[1]],
        "front_north": [round(_O[0] - W * math.cos(_T), 3), round(_O[1] + W * math.sin(_T), 3)],
        "back_hint": [-7430.0, -1130.0]}
LOT = [-3.0, -4.6, 77.6, 79.5]
FOOTPRINT = [0.0, -0.7, 75.0, 74.4]
NEON_BRIGHTNESS = 6.0
PREVIEWS = {
    "front": dict(eye=(260.0, -260.0, 60.0), at=(50.0, 25.0, 92.0), fov=38, night=False),
    "bay": dict(eye=(-190.0, 260.0, 130.0), at=(45.0, 30.0, 88.0), fov=38, night=False),
}

# --- Night ----------------------------------------------------------------------------------------
# Round the curve from its east end (0) to its south end (90 degrees), as in the 2021 photograph,
# which has them, seen from the south-east, right to left: amber, blue, green, red.
AMBER, BLUE, GREEN, RED = (255, 150, 30), (30, 70, 255), (20, 230, 50), (255, 34, 16)
ZONES = ((9.0, AMBER), (30.0, BLUE), (57.0, GREEN), (81.0, RED))
WARM = (255, 196, 132)


def polar(r, a):
    """The point r metres from the cut-off corner, a degrees round from the north face."""
    t = math.radians(a)
    return CX - r * math.cos(t), CY + r * math.sin(t)


def lights():
    """[dict], in the frame: what the game lights at night (no shadows there, so the floods can
    stand clear of the wall in several lifts, for the even wash the real spots give)."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=[round(v, 4) for v in aim], width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(v, 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    # the curved front, tier by tier: brightest at each terrace, fading up
    for r, foot, lifts in ((R[0], top(89), ((-1.0, 1.0),)),
                           (R[1], top(59), ((-1.0, 1.0), (15.0, 0.75), (33.0, 0.6))),
                           (R[2], top(37), ((-1.0, 1.0), (15.0, 0.75))),
                           (R[3], PODIUM_TOP, ((-1.0, 1.0), (12.0, 0.7)))):
        for a, colour in ZONES:
            for up, k in lifts:
                x, y = polar(r + (7.0 if up > 0 else 4.0), a)
                t = math.radians(a)
                n = (math.cos(t), -math.sin(t))
                rect((x, y, foot + up), (n[0] * 0.75, n[1] * 0.75, 0.66), r * 0.36, 1.2, colour, 5200 * k, 34.0)
    # the street fronts, from the poles along the sidewalks and higher up
    for up, k in ((9.0, 1.0), (26.0, 0.6), (45.0, 0.35)):
        for a, b, colour in ((0.22, 0.0, AMBER), (0.72, 0.0, AMBER), (1.5, 0.0, GREEN), (2.0, 0.0, BLUE), (2.72, 0.0, RED), (3.22, 0.0, RED)):
            if a < 1:                                  # the north face
                at, n = (CX - R[3] + (R[3] - CUT) * a, CY - 7.0), (0, 1)
            elif a < 2.5:                              # the entrance front
                c = (a - 1.25) / 1.0
                at, n = (CX - CUT * (1 - c) + 5.0, CY + CUT * c - 5.0), (-0.707, 0.707)
            else:                                      # the west face
                at, n = (CX + 7.0, CY + CUT + (R[3] - CUT) * (a - 2.5)), (-1, 0)
            rect((at[0], at[1], up), (n[0] * 0.8, n[1] * 0.8, 0.6), 13.0, 1.2, colour, 3600 * k, 34.0)
    # the entrance, the side lobbies, the folded windows
    c = 0.707
    mx, my = CX - CUT / 2, CY + CUT / 2
    for s in (-4.6, 0.0, 4.6):
        rect((mx + s * c - 1.2 * c, my + s * c + 1.2 * c, HALL - 0.15), (0.12, -0.12, -1), 3.2, 1.6, WARM, 900, 11.0)
    rect((CX - 49.4, CY + 2.6, SOFFIT - 0.1), (0, -0.2, -1), 3.6, 2.0, WARM, 520, 9.0)
    rect((CX - 2.6, CY + 49.4, SOFFIT - 0.1), (0.2, 0, -1), 2.0, 3.6, WARM, 520, 9.0)
    for k in range(6):
        point((CX - (21.25 + 4.64 * k), CY + 0.55, 3.75), WARM, 90, 5.0)
        point((CX - 0.55, CY + 20.3 + 4.72 * k, 3.75), WARM, 90, 5.0)
    # the garage's entrance, the station, the terrace's pool and sky lobby
    rect((7.0, 3.5, 3.3), (0, -0.2, -1), 10.0, 4.0, (255, 226, 190), 900, 11.0)
    rect((24.0, GD - 1.8, 17.7), (0, 0.5, -1), 30.0, 2.0, (255, 176, 96), 900, 10.0)
    for x, y in ((21.0, 44.0), (26.0, 57.5), (17.5, 50.5), (35.0, 47.0)):
        point((x, y, TERRACE + 1.3), (120, 215, 240), 620, 13.0)
    for x, y in ((16.9, 62.2), (24.5, 66.4), (6.6, 67.2), (11.0, 57.0), (10.6, 44.0), (30.5, 64.0), (44.0, 71.6), (58.0, 71.6)):
        point((x, y, TERRACE + 0.9), WARM, 210, 9.0)       # low garden lamps by the stones and the grove
    for t in (0.1, 0.3, 0.5):
        x, y = (DIAG[0][k] + (DIAG[1][k] - DIAG[0][k]) * t for k in (0, 1))
        rect((x - 0.6, y + 1.2, TERRACE + 3.8), (-0.4, 0.8, -0.8), 9.0, 0.8, WARM, 520, 12.0)
    return out


def props():
    """The game's own trees on the sky terrace and by the entrance."""
    out = []
    for i, (x, y, n, k) in enumerate(TREES):
        name = "IslandTree0%d" % n
        out.append({"mesh": "/Game/Plants/%s/SM_%s.SM_%s" % (name, name, name), "at": [x, y, TERRACE + 0.5], "yaw": 70 * i % 360, "scale": k})
    for i, (x, y, z, k) in enumerate(DATE_PALMS):
        out.append({"mesh": "/Game/Plants/DatePalm/SM_DatePalm.SM_DatePalm", "at": [x, y, z], "yaw": 47 * i % 360, "scale": k})
    return out


TREES = []                 # the terrace's grove is modelled
# each twice, turned: one alone is too thin a crown
DATE_PALMS = [(61.6, 0.9, 1.0, 1.25), (74.0, 11.9, 1.0, 1.25), (61.6, 0.9, 1.0, 1.15), (74.0, 11.9, 1.0, 1.15)]


def climb(P):
    """Points (in the frame) as the game's streets need them: its sidewalks climb 5 cm from their
    outside edge to the kerb, so the pavement and what stands on it does too."""
    P = np.array(P, float)
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    up = 0.06 * np.maximum(np.clip((-1.0 - y) / 3.6, 0, 1), np.clip((x - 73.3) / 3.6, 0, 1))
    P[..., 2] = z + np.where(z < -0.08, -0.1, up * np.clip((12.0 - z) / 8.0, 0, 1))      # (the kerb's foot goes into the road)
    return P


def lamp(q):
    """A light as bright as the game needs it: its washes come out about three times the preview's."""
    if q["kind"] == "point" or q["lumens"] < 1000:
        return 0.45
    z = q["at"][2]
    return 0.16 if z > 165 else 0.28 if z > 50 or q["lumens"] > 3600 else 0.2      # crown, curved front, street fronts


def build():
    """The Blender geometry as a kit.Mesh, with the lights."""
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if not name.endswith("_P"):
            continue
        kind = name[:-2]
        P, N, C, U = (data[kind + s].astype(float) for s in ("_P", "_N", "_C", "_U"))
        m.parts[kind] = (list(climb(P)), list(N), list(U), list(C))
    m.lights = lights()
    m.props = props()
    for q in m.lights:
        q["lumens"] = round(q["lumens"] * lamp(q), 1)
    for q in m.lights + m.props:
        q["at"] = [round(float(v), 3) for v in climb(q["at"])]
    return m
