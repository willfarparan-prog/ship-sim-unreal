"""The Delano, 1685 Collins Avenue, Miami Beach: Robert Swartburg's 1947 hotel, as it stands
since it reopened in May 2026.  A white stucco tower whose pleated front steps out to a
central fin, under a diamond crown with four ribbed wings; a portico that widens toward
Collins Avenue, portholes either side of it, and a planted forecourt.

Modelled in Blender by delano_blender.py, which writes models/delano_geo.npz; build() loads
that and adds the lights and the game's own plants.

Sources: OpenStreetMap way 263592326 (the outline); two Wikimedia Commons photographs, "Delano
South Beach.jpg" (square on, from across the avenue) and "Miami Beach - Delano Hotel, under
renovation.jpg" (February 2026); Google Street View from Collins Avenue (August 2026), the
corner and 17th Street (July 2024); Google satellite imagery (the plan).  Nothing is taken
from the imagery but measurements: no textures.

Measured (cameras fitted together on the photographs and panoramas, scaled by the outline's
27.6 m front; about 0.2 m across, 0.5 m in height): the pleats, the 3.04 m storeys, the
windows, the parapets, the crown and its wings, the podium, portholes and portico, the
window columns on 17th Street.
Estimated: how far cornices and window boxes stand out, the reveals, the ribs' relief, the
portico's inside, the steps' count, the forecourt's planting and furniture (from one
oblique view), the south side beyond its first windows, everything at the back, and all of
the night lighting: no photograph of the front by night was found.  The pool garden behind
is not modelled.

Frame: x along the front from its north corner to the south (to the right as one faces it),
y into the lot (the end bays' wall at y = 0, Collins at -y), z up from the sidewalk.
"""
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "delano_geo.npz")

# --- The plan --------------------------------------------------------------------------------
W = 27.6
C = 13.8                        # the front's middle: the fin
D = 61.6                        # Collins front to the podium's back
SOUTH_D, NORTH_D = 19.0, 36.0   # how deep the tower's two arms are
NORTH_X = 14.5                  # the north arm's south face

# The front's pleats: (out from the middle, y)
FLAT = (1.68, -2.60)            # the central pleat's edge, then
VALLEY1 = (2.20, -1.36)
APEX = (5.25, -2.35)            # the angled pleat's arris
VALLEY2 = (5.80, -1.18)
PLAIN = (9.66, -1.18)           # the plain pleat's arris
VALLEY3 = (10.02, 0.0)
FIN = (0.22, -3.65)             # the fin: half width, how far out

# 17th Street's saw teeth: the arrises' y, tooth's long and short sides, depth
TEETH = [12.05, 15.98, 19.91, 23.84]
TOOTH = (3.05, 0.88, 1.0)
RECESS = 8.3                    # where the wall steps back for them

# --- Heights ---------------------------------------------------------------------------------
TERRACE = 1.8
LEDGE = (9.33, 9.75)            # the podium's cornice
HEAD0, STOREY, GLASS_H = 11.25, 3.037, 1.46      # the lowest row's heads, the pitch
ROWS_S, ROWS_N = 10, 11
TOP_BOX = (43.2, 41.3)          # parapets: north, south
TOP_PLAIN = (43.0, 42.3)
TOP_ANGLED = 43.95
CROWN = (51.0, 51.22, 52.02, 52.35)              # flange, band, coping
WING_TIP, WING_FOOT = 55.6, 45.9
FIN_TIP = 54.75

# --- The crown ---------------------------------------------------------------------------------
CROWN_S = (3.4, 1.25)           # its south corner: out from the middle, y (the north's mirrored)
CROWN_BACK = 5.1
WING_OUT = 1.34                 # a wing's tip, out from the corner
SIGN_BASE, SIGN_D, SIGN_REST = 47.65, 2.05, 1.58

# --- The podium's front --------------------------------------------------------------------------
BASE_Y = -0.35
GROUND_X = (22.3, 26.3)         # the windows' middles (south of the portico; mirrored north)
PORTHOLE_X = 24.35
GROUND_Z = ((3.15, 4.60), (6.40, 7.84))
PORTHOLES = (3.95, 5.55, 7.15)

# --- The portico: it opens outward from the wall ---------------------------------------------------
PORTICO_IN, PORTICO_OUT = 6.5, 8.55
PORTICO_Y = -6.8
SOFFIT = 7.9
COLUMN_X = 3.2
CENTRE_HW, CENTRE_Y = 3.85, -7.3                 # the middle of its front stands forward
CANOPY = (8.02, 8.24, 5.0, -8.55)                # under, top, half width, how far out in the middle
TERRACE_Y = -8.4
STEPS_HW = 3.35
RISERS = 12
TREAD = 0.36

# --- Colours (sRGB) ------------------------------------------------------------------------------
WHITE = (228, 228, 223)
TRIM = (234, 234, 230)
GRIME = (150, 146, 136)
FRAME = (176, 180, 184)         # the windows' aluminium
STEEL = (92, 98, 102)           # the letters
GRANITE = (190, 189, 185)
PAVER = (170, 169, 165)
ROSE = (200, 172, 163)
CONCRETE = (172, 168, 160)
ROOF_C = (196, 196, 192)
WARM = (255, 214, 164)
COOL = (255, 240, 222)
GAME_STUCCO = (1.0, 1.02, 1.07)                  # the game's stucco is a little yellower

# --- How build.py places it -------------------------------------------------------------------------
SITE = {"front_south": [-1200.60, -3267.25], "front_north": [-1200.40, -3239.64],
        "back_hint": [-1150.0, -3253.0]}


def kerb_w(x):
    """Collins Avenue's kerb in the game (y): the avenue runs askew to the front."""
    return -(20.75 + 0.1565 * x)


def kerb_n(y):
    """17th Street's (x)."""
    return -8.45 - 0.023 * y


LOT = [-8.6, -20.8, 29.0, D + 0.6]
FOOTPRINT = [0.0, -12.6, W, D]
NEON_BRIGHTNESS = 9.0
PREVIEWS = {"front": dict(eye=(C, -90.0, 20.0), at=(C, 0, 27.0), fov=38, night=False)}


def climb(d):
    """The game's sidewalks climb 5 cm to the kerb: d metres in from it."""
    return 0.05 * np.clip((3.4 - d) / 1.0, 0, 1)


# --- What the game sets out ---------------------------------------------------------------------------
PALMS = [(19.7, -16.0, 0.95), (20.5, -15.2, 1.06), (23.7, -8.9, 1.0), (5.0, -16.6, 1.02)]
SHRUBS = [(19.6, -13.2, 0.42), (26.2, -4.9, 0.6), (4.6, -5.0, 0.6), (1.6, -5.2, 0.62), (24.9, -8.0, 0.55), (20.6, -10.6, 0.5),
          (8.0, -14.8, 0.45), (3.6, -15.2, 0.5), (1.5, -9.0, 0.6), (-2.7, -9.5, 0.5), (-2.6, 10.0, 0.5), (-2.6, 21.0, 0.5)]
# The clipped clusia trees (modelled: the game has none so dense): x, y, height, crown's radius
CLUSIAS = [(6.4, -12.6, 6.6, 2.1), (2.7, -12.0, 5.6, 1.8), (22.2, -7.0, 6.4, 1.9), (25.9, -6.4, 3.4, 1.3), (18.9, -11.4, 2.6, 0.9)]


def props():
    out = []
    for i, (x, y, k) in enumerate(PALMS):
        out.append({"mesh": "/Game/Plants/DatePalm/SM_DatePalm.SM_DatePalm", "at": [x, y, 0.25], "yaw": 53 * i % 360, "scale": round(1.25 * k, 3)})
    kinds = ("TropicalPlants_17", "TropicalPlants_16", "TropicalPlants_21")
    for i, (x, y, k) in enumerate(SHRUBS):
        out.append({"kind": kinds[i % 3], "at": [x, y, 0.3], "yaw": 67 * i % 360, "scale": k})
    for x, y, yaw in ((6.9, -4.2, 10), (20.6, -4.4, 170)):
        out.append({"kind": "BistroSet", "at": [x, y, TERRACE], "yaw": yaw, "scale": 1.0})
    return out


CEILING = 0.13                  # the canvas's glow, held down to a shaded white ceiling's
LIGHT = 1.0                     # tuned in the game; the preview shows about a third of a wash


def lights():
    """[dict], in the frame.  Guessed: soft white floods on the fin, crown and wings, warm light
    in the portico, the forecourt's lantern and the lamps among its planting."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(float(v), 3) for v in at], aim=[round(float(v), 3) for v in aim], width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=round(lumens * LIGHT, 1), reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(float(v), 3) for v in at], colour=list(colour), lumens=round(lumens * LIGHT, 1), reach=reach))

    # the portico: its ceiling's downlights and the lobby's glow through the glass
    for dx in (-5.6, 0.0, 5.6):
        for y in (-5.2, -2.3):
            rect((C + dx, y, SOFFIT - 0.12), (0, 0, -1), 1.5, 1.0, WARM, 150, 8.0)
    rect((C, -0.9, 4.6), (0, -1, -0.25), 5.0, 3.0, WARM, 120, 9.0)
    rect((C, -8.2, CANOPY[0] - 0.1), (0, -0.25, -1), 6.0, 0.4, WARM, 130, 9.5)
    rect((C, -4.0, TERRACE + 0.5), (0, 0, 1), 9.0, 2.0, WARM, 90, 8.0)          # the floor's glow on the ceiling
    # washes up the front from the portico's roof and the ledges
    for s in (-1, 1):
        rect((C + s * 1.2, -5.6, LEDGE[1] + 0.35), (0, 0.16, 1), 1.2, 0.3, COOL, 110, 30.0)
        rect((C + s * 4.0, -4.6, LEDGE[1] + 0.35), (0, 0.16, 1), 2.4, 0.3, COOL, 85, 26.0)
        rect((C + s * 7.8, -3.2, LEDGE[1] + 0.35), (0, 0.14, 1), 2.6, 0.3, COOL, 60, 20.0)
        rect((C + s * 24.0 / 2, BASE_Y - 0.9, 1.0), (0, 0.18, 1), 4.0, 0.3, WARM, 90, 9.0)
        # the sign's two faces and the wings, from the roofs beside the crown
        rect((C + s * 6.6, -3.6, 44.6), (-s * 0.86, 0.36, 0.95), 2.0, 0.5, COOL, 130, 13.0)
        rect((C + s * 6.4, -0.6, 44.6), (-s * 0.32, 0.30, 1), 1.6, 0.5, COOL, 110, 13.0)
        # the portico's face, from the planting
        rect((C + s * 6.6, -11.0, 0.9), (0, 0.55, 1), 2.4, 0.3, WARM, 150, 12.0)
    rect((C, -5.3, 44.2), (0, 0.22, 1), 0.8, 0.4, COOL, 80, 13.0)
    # the lantern, the steps, the planting
    point((22.05, float(kerb_w(22.05)) + 3.6 + 0.75, 2.55), WARM, 120, 6.0)
    for s in (-1, 1):
        point((C + s * 3.9, -9.4, 1.3), WARM, 60, 4.0)
        rect((C + s * 9.6, -12.4, 0.5), (0, 0.35, 1), 0.5, 0.5, WARM, 60, 8.0)
        rect((C + s * 12.0, -14.4, 0.5), (0, 0.2, 1), 0.5, 0.5, WARM, 50, 8.0)
    # the streets' lamps on it
    for x in (4.0, 14.0, 24.0):
        rect((x, -19.5, 7.5), (0, 1, -0.1), 2.0, 0.4, (255, 214, 176), 170, 24.0)
    for y in (6.0, 18.0, 30.0):
        rect((-7.4, y, 7.5), (1, 0, -0.1), 2.0, 0.4, (255, 214, 176), 100, 16.0)
    return out


def build():
    """The Blender geometry as a kit.Mesh, with the lights and the game's plants."""
    from kit import Mesh
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if not name.endswith("_P"):
            continue
        kind = name[:-2]
        P, N, C_, U = (data[kind + s].astype(float) for s in ("_P", "_N", "_C", "_U"))
        if kind == "Stucco":
            C_[:, :3] = np.clip(C_[:, :3] * GAME_STUCCO, 0, 1)
            # the porch's ceiling and the canopy's underside: nothing bounces light up to them in
            # the game, so they wear the canvas, whose undersides glow by day
            a, h = P.reshape(-1, 3, 3), N.reshape(-1, 3, 3)[..., 2].min(1)
            up = (h < -0.8) & (a[..., 2].min(1) > 7.4) & (a[..., 2].max(1) < 9.0) & (a[..., 1].max(1) < 0.1)
            up &= (abs(a[..., 0] - C) < PORTICO_OUT + 0.1).all(1)
            up = np.repeat(up, 3)
            m.parts["Fabric"] = (list(P[up]), list(N[up]), list(U[up]), list(C_[up] * (CEILING, CEILING, CEILING, 1)))
            P, N, C_, U = P[~up], N[~up], C_[~up], U[~up]
        m.parts[kind] = (list(P), list(N), list(U), list(C_))
    m.props += props()
    m.lights = lights()
    return m
