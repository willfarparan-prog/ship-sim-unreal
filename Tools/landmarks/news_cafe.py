"""News Cafe, 800 Ocean Drive, on the corner of 8th Street: a white three-storey block with pierced concrete screens
along its balconies and the cafe with its green canvas below.

Today's look, from Google Street View, August 2026: before the front (F, pano YXbSckSHxDFR2uWRz864og), at the corner
(S, FmCd-qEh-AwwJ75HRFXxmQ), north of the front (N, R2cTcKyG2zdX7HUA0kt0-g), along 8th Street (E1 fllnCFRDkO3xPt6Y4pRcKQ,
E2 upLl6e-Cvsb-LwqaIqSdBg, E3 gVRaKErARdTklsT9AmzoUw, E4 MjmwJcdR1Tk2Gu0lCTkfNg); the back from the alley Ocean Court,
October 2025 (W1, OJprffjlrZbhQwFdLnx4ww); the roof from Google's satellite picture. Looked at and measured only.
Camera solve: 207 picks, seven panoramas in one fit, 1.15 px rms an axis on 1491 x 812 pictures. The scale is the map's
depth (way 380861924, 38.69 m); left free, with the panoramas' own places held to 0.3 m, the depth comes to 38.73 +- 0.39.
The back was fitted by itself on five corners: its windows are good to about 0.2 m.
Night: a dusk photograph in the Miami Herald ("News Cafe restaurant reopens on Ocean Drive") and Tripadvisor's of the
terrace: bulb strings under the green umbrellas, an orange-lit room behind the glass, lamps in the planter's hedge. The
white letters over the door have glass tubes round their edges in Street View and shine white in Axios's picture. The
upper floors and 8th Street by night are a guess.
Not seen, so a guess: the north side but for its first metres, the rooms behind the glass, the roof's small plant.

Frame: x along the front from the 8th Street wall of the body, y into the lot (y = 0 the balconies' outer face), z up
from the sidewalk, metres. The eyebrows of 8th Street stand 0.535 m out, to x = -0.535 (the map's left edge).
"""
import numpy as np

import deco

W, D, H = 14.29, 38.69, 10.31

# --- The upper building (F x S x N x E1..E4) ---------------------------------------------------------------------
SL, BR = -0.535, 13.75                  # the slabs' left edge; the body's right wall (screens and slabs run to W)
YB, YS = 1.254, 1.384                   # the front wall of the floors above; the slabs' back edge right of the body
SLABS = [(3.438, 3.591, 4.570), (6.265, 6.392, 7.409), (9.209, 9.332, 10.310)]    # soffit, floor, top of the screen
ROOF, TOP = 9.33, 9.80                  # the parapet's top from the alley (W1): +- 0.1
FRONT = [(0.96, 3.33, 2.19), (4.54, 5.44, None), (6.13, 8.51, 7.36), (10.27, 12.69, 11.49)]      # x0, x1, mullion
HEADS, SILLS = (5.857, 8.765), (4.664, 7.612)                                  # the sliders' sills hide behind the screens
DIVIDERS = [(3.88, 9.45, 5.83), (3.98, 9.52, 8.65)]                              # x of the two hedge panels, their top
SIDE = [(2.00, 4.74, 3), (7.00, 7.85, 1), (9.42, 10.25, 1), (11.57, 12.42, 1), (13.49, 16.19, 3), (17.64, 18.52, 1), (19.84, 20.70, 1),
        (21.95, 24.65, 3), (26.11, 28.80, 3), (30.13, 31.00, 1), (32.13, 32.98, 1), (34.13, 37.71, 4)]
FROSTED = (1, 3, 6, 9)                  # those with green frosted glass
BACK = [(1.15, 2.93, 5.75, 4.60, 2), (4.27, 5.04, 5.75, 4.63, 1), (6.54, 7.18, 4.95, 3.95, 1), (8.88, 9.55, 5.75, 4.60, 1), (11.25, 12.10, 5.72, 4.50, 1),
        (1.15, 2.93, 8.60, 7.46, 2), (4.27, 5.05, 8.62, 7.48, 1), (6.54, 7.20, 7.75, 6.90, 1), (8.85, 9.65, 8.62, 7.52, 1), (11.40, 12.50, 8.65, 7.48, 2)]     # x0, x1, head, sill (W1)
# --- The cafe -------------------------------------------------------------------------------------------------------
YG = 2.70                               # its glass front, set back under the balconies
FLOOR, BASE = 0.52, 1.256               # the terrace; the low wall on 8th Street
POSTS = [(0.135, 0.295), (0.135, 1.349), (6.248, 0.382), (7.925, 0.390), (13.82, 1.27)]          # the last by F x N
GLASS = [(0.82, 1.64), (1.75, 2.56), (2.82, 3.62), (3.75, 4.56)]                 # the last stands open
PILLAR, DOORS = (4.56, 4.89), (5.95, 7.77)
PIER = (9.08, 10.29, 1.20)              # with the framed sign; the open windows run on to x = 12.6
FOLD, PANEL = 12.57, 13.52
WALL_R = (8.145, 13.74, 0.0, 1.575)     # the pierced wall: x0, x1, its face, its top
PLANTER = (1.03, 1.29)                  # the grey boxes' top, their hedge's
SIGN = (6.33, 7.90, 2.79)               # the letters over the steps: x0, x1, foot
AWNINGS = [(-0.12, 5.90), (8.10, 14.11)]
AWNING = dict(z=3.33, drop=0.32, out=1.65, hang=0.33)                             # bar at 2.93 to 3.01; the scallops' foot 2.65
LETTERS = [(2.36, 3.25, 2.77), (10.65, 11.57, 2.72)]
# --- 8th Street, ground floor (E1..E4) ------------------------------------------------------------------------------
OPENING = (1.41, 2.73, 1.256, 3.03)     # y0, y1, foot, head: the terrace's end
BAND = 0.88                             # the beige foot
SHOP = [(3.38, 8.85, "wide"), (11.56, 12.30, "slot"), (13.10, 15.82, "three"), (17.68, 18.37, "shutter"), (19.78, 20.60, "slot"), (21.95, 24.71, "three")]
CANVAS = [(3.12, 9.12), (11.34, 12.67), (12.86, 16.06), (17.30, 18.82), (19.64, 20.88), (21.78, 24.96)]
WYNWOOD = [(25.93, 29.02), (29.98, 33.28), (33.95, 37.89)]
# --- The street (feet and crowns crossed from two and three views) ------------------------------------------------------
FAN_PALM = (5.28, -5.33, 7.95, -0.34, -0.03)                                      # x, y, trunk's top, lean
COCONUTS = [(-2.98, 1.52, 7.05, -0.70, -1.20), (-2.87, 4.81, 7.34, -0.37, 0.25)]
UMBRELLAS = [(1.97, -2.46), (4.44, -2.67), (9.01, -2.40), (11.45, -2.43), (13.77, -2.42), (16.10, -2.48)]
TUBS = [(-0.09, -0.67), (0.02, -1.80)]

# --- Solved cameras ------------------------------------------------------------------------------------------------
_S = dict(size=(1491, 812))
CAMERAS = dict(
    F90=dict(eye=(4.004, -9.638, 1.990), yaw=0.04776, pitch=0.15685, roll=0.00627, fov=90, **_S),       # heading 283, pitch 10
    FLl=dict(eye=(4.004, -9.638, 1.990), yaw=-0.31942, pitch=0.02061, roll=0.01211, fov=50, **_S),      # 262, 2
    FRl=dict(eye=(4.004, -9.638, 1.990), yaw=0.37829, pitch=0.01618, roll=0.00009, fov=50, **_S),       # 302, 2
    F268=dict(eye=(4.004, -9.638, 1.990), yaw=-0.21475, pitch=0.01943, roll=0.01055, fov=22, **_S),     # 268, 2
    F306=dict(eye=(4.004, -9.638, 1.990), yaw=0.44810, pitch=-0.01869, roll=-0.00122, fov=25, **_S),    # 306, 0
    S75=dict(eye=(-4.664, -7.837, 1.920), yaw=0.65060, pitch=0.30717, roll=0.00478, fov=75, **_S),      # 318, 18
    S313=dict(eye=(-4.664, -7.837, 1.920), yaw=0.56240, pitch=0.09815, roll=0.00516, fov=28, **_S),     # 313, 6
    N250=dict(eye=(14.173, -9.706, 1.934), yaw=-0.53800, pitch=0.22936, roll=0.00816, fov=75, **_S),    # 250, 14
    N262=dict(eye=(14.173, -9.706, 1.934), yaw=-0.33037, pitch=0.01861, roll=0.00463, fov=30, **_S),    # 262, 2
    E1=dict(eye=(-7.994, 2.735, 1.970), yaw=1.60665, pitch=0.26486, roll=-0.00356, fov=90, **_S),       # 13, 16
    E124=dict(eye=(-7.994, 2.735, 1.970), yaw=1.79961, pitch=-0.01347, roll=-0.00611, fov=45, **_S),    # 24, 0
    E3=dict(eye=(-7.745, 24.518, 1.953), yaw=1.60436, pitch=0.27269, roll=-0.00079, fov=90, **_S),      # 13, 16
    W1=dict(eye=(-0.322, 42.418, 2.158), yaw=2.57727, pitch=0.36857, roll=-0.00641, fov=90, **_S))      # 70, 22

# --- Colours -----------------------------------------------------------------------------------------------------------
WHITE = (247, 246, 243)
CREAM = (243, 236, 219)                 # the walls of the floors above, between their white bands
PINKISH = (240, 227, 219)               # 8th Street's ground floor
BEIGE = (228, 212, 196)                 # its foot
CANVAS_GREEN = (64, 152, 122)
DARK_GREEN, BRIGHT_GREEN = (26, 78, 54), (112, 192, 108)
YELLOW, SAND = (240, 172, 36), (206, 184, 150)
ROSE, GREY_WALK = (233, 196, 185), (218, 206, 190)
KERB_YELLOW = (233, 188, 104)

# --- Place in the game ------------------------------------------------------------------------------------------------
OSM_WAYS = [380861924]
SITE = {"front_south": [-1403.496, -1692.063], "front_north": [-1400.446, -1706.024], "back_hint": [-1420.0, -1703.0]}
FOOTPRINT = None
FOOTPRINTS = [[SL, 0.0, W, YS], [0.0, YS, BR, D]]
LOT = (-5.6, -9.0, 17.4, 38.9)          # from 8th Street's kerb to the next house
SUN = (116.0, 48.0)
NEON_BRIGHTNESS = 5.0


def _green(k):
    """The game's sun washes strong colours out: deepen the green and yellow ones, leave the pale."""
    def tint(c):
        c, hi, lo = c.copy(), c.max(1), c.min(1)
        g = (c[:, 1] == hi) & (lo < 0.55 * hi)
        y = (c[:, 0] == hi) & (c[:, 2] < 0.30 * hi) & (c[:, 1] > 0.3 * hi)
        c[g] *= (0.55 * k, 0.72 * k, 0.60 * k)
        c[y] *= (0.86, 0.70, 0.50)
        return c
    return tint


def _paving(c):
    """The rose concrete goes paler and more orange in the game's sun: deeper; the grey slabs go white (the kerb stays)."""
    c, hi = c.copy(), c.max(1)
    rose = (c[:, 0] == hi) & (c[:, 1] < 0.72 * hi) & (c[:, 2] > 0.45 * hi) & (c[:, 2] < 0.68 * hi)
    grey = (c[:, 1] > 0.80 * hi) & (c[:, 2] > 0.60 * hi) & (hi > 0.30)
    c[rose] *= (0.56, 0.42, 0.44)
    c[grey] *= (0.58, 0.57, 0.58)
    return c


GAME_TINT = {"Fabric": _green(1.0), "Enamel": _green(1.15), "Stone": _paving}


def lights():
    """16: under the two awnings, the terrace, the room and the bar, the steps, the letters over them, the canvas letters,
    the two balconies' soffits, the front's own flood, the planter, three along 8th Street."""
    q = deco.Lights()
    warm, orange, white = (255, 206, 150), (255, 164, 92), (255, 244, 232)
    q.down(3.0, -1.9, 2.36, 5.2, 1.8, warm, 85, 5.5)
    q.down(11.6, -1.9, 2.36, 5.2, 1.8, warm, 85, 5.5)
    q.down(3.1, 1.7, 3.30, 5.0, 1.6, warm, 75, 5.5)
    q.down(3.1, 5.0, 3.05, 5.0, 3.0, orange, 130, 7.0)
    q.down(11.3, 3.4, 3.05, 4.4, 3.0, orange, 130, 7.0)
    q.down(7.1, 1.5, 3.30, 1.4, 1.6, warm, 50, 4.5)
    q.spill(6.4, 7.9, 2.95, white, 14, 0.55, 2.8, 0.36)
    for a, b, z in LETTERS:
        q.rect(((a + b) / 2, -2.25, z + 0.35), (0, 0.9, -0.4), b - a + 0.5, 0.1, white, 7, 1.9)
    q.down(W / 2, 0.62, 6.20, 12.6, 0.5, warm, 60, 9.5)
    q.down(W / 2, 0.62, 9.14, 12.6, 0.5, warm, 60, 9.5)
    q.rect((W / 2, -4.6, 3.6), (0, 0.72, 0.70), 11.0, 0.3, white, 52, 13.0)
    q.rect((3.2, -0.25, 1.15), (0, 0.6, 0.8), 5.4, 0.1, (255, 226, 150), 14, 4.0)
    q.down(-0.42, 6.1, 2.52, 0.6, 5.4, warm, 45, 5.5)
    q.down(-0.42, 18.0, 2.52, 0.6, 10.0, warm, 45, 8.0)
    q.down(-0.42, 32.0, 2.52, 0.6, 10.0, warm, 60, 8.0)
    return q


def props():
    return []


SOFFITS = (3.438, 6.265, 9.209)          # the undersides of the balconies and the roof
SOFFIT_SHADE = 0.36                      # their colour in the game, where daylight glows in Fabric's faces that look down


def build():
    """The wide soffits go black in the game, which has no light off the street: they are drawn there as Fabric."""
    m = deco.load(__name__, lights(), props())
    P, N, U, C = (np.array(a) for a in m.parts["Stucco"])
    T = P.reshape(-1, 3, 3)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    down = n[:, 2] < -0.98 * np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    at = np.abs(T[:, :, 2].mean(1)[:, None] - np.array(SOFFITS)).min(1) < 0.02
    v = np.repeat(down & at, 3)
    m.parts["Stucco"] = tuple(list(a[~v]) for a in (P, N, U, C))
    C = C.copy()
    C[v, :3] *= SOFFIT_SHADE
    for old, new in zip(m.parts["Fabric"], (P, N, U, C)):
        old.extend(new[v])
    return m
