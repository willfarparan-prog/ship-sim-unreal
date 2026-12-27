"""The Edison Hotel, 960 Ocean Drive, on the corner of 10th Street (Henry Hohauser, 1935; Mediterranean Revival).

Today's look, from Google Street View, August 2026, seven panoramas: in front (F), before the court (S), at the
corner of 10th Street (C), along 10th Street (N0, N1, N2) and at the alley (W); the roofs, the roof terrace, the
pool and the deck from Google's satellite picture (2026). Looked at and measured only.
Camera solve: 267 picks, seven panoramas in one fit, 1.42 px rms an axis on 1491 x 812 pictures. The scale is a
compromise: left free with the panoramas' own positions held to 0.4 m the front comes to 15.55 to 15.65 m (+- 0.19),
the map says 15.40; 15.65 is used here and the outline set evenly about the map's (12 cm over at each end).
Night: a photograph of the blade sign by Rene Triay (pixels.com, "Iconic Edison Hotel South Beach"): white letters in
double tubes on a dark red blade, a blue tube round its back, pink white fins. The four LED bars on the cornice are in
Street View; their colour and strength by night are a guess, as are the windows, the terrace and the court.
Not seen, so a guess: the south side behind its first bays, the court beyond its first rows, inside the arches.

Frame: x along the front from its left corner, y into the lot, z up from the sidewalk, metres.
"""
import deco

W, D, H = 15.65, 37.50, 18.95

# --- The body ---------------------------------------------------------------------------------------------
C0, C1, PROUD = 2.72, 12.93, 0.05       # the taller centre block of the front, a hand proud of the corner bays
R0, R1, E0 = 22.40, 24.60, 34.95        # 10th Street: the front block's end, the pavilion's two ends
RECESS, PAV = 0.175, 0.035              # how far the recess and the end strip lie back, the pavilion stands out
SX, SY, STAIR = 2.17, 9.00, 6.30        # the south side steps back behind y = 9 (map); the open stair from 6.3
CORNICE = (5.22, 5.52)
PAV_CORNICE = (5.93, 6.24)
F2, F3, F4 = (6.18, 7.81), (9.24, 10.87), (12.30, 13.91)
FILLET = (14.02, 14.18)                 # blue, over floor 4's windows
BAND = (15.24, 15.42, 15.55)            # grey, then red
PIERCED = (15.55, 15.88)                # the pierced panels in the parapet
TOP, CENTRE_TOP = 16.22, 17.92          # copings
# --- The front (A x B x B2 x M) -----------------------------------------------------------------------------
BAYS = [(1.22, 2.20), (13.45, 14.43)]                                                     # corner bays' windows
SINGLES = [(4.27, 5.23), (10.42, 11.38)]                                                  # in tall arched strips
MID, PAIR = 7.825, (0.19, 1.13)                                                           # the middle pair, from the axis
BIG_ARCH = dict(z=14.10, inner=1.17, outer=1.47)
SPRING = 3.53
FRONT_ARCHES = [(1.71, 0.86), (4.78, 1.05), (7.825, 1.03), (10.87, 1.03), (13.93, 0.86)]         # centre, half
FLOODS = [(2.92, 3.91), (5.31, 6.29), (9.24, 10.25), (11.56, 12.58)]                         # the LED bars on the cornice
SIGN = dict(x=15.22, y0=-1.05, y1=-0.08, z0=7.95, z1=12.25, t=0.24)
# --- 10th Street (C x D1 x D2 x E x N0) ---------------------------------------------------------------------
SIDE_ARCHES, SIDE_HALF = [1.97 + 3.045 * i for i in range(7)], 1.17                       # the fourth is the door
SIDE = [(1.20, 2.59, 2), (4.66, 5.08, 0), (7.31, 8.74, 2), (10.43, 11.80, 2), (13.46, 14.87, 2), (16.51, 17.91, 2), (19.58, 20.99, 2)]
SLOT = [(6.75, 7.83), (9.83, 10.90), (12.82, 13.95)]
PAV_PAIRS = [25.97, 26.75, 31.98, 32.73]                                                  # single windows 0.53 wide
PAV_MID, PAV_Z = [28.58, 29.39, 30.20], [(6.28, 7.80), (9.20, 10.82), (12.07, 13.61)]
PAV_ARCHES = [26.61, 29.68, 32.67]
LOGGIA = 13.95                                                                            # its back wall
# --- The alley side (W, less sure) ------------------------------------------------------------------------------
STAIR_TOWER = (6.0, 10.96)

# --- Solved cameras ------------------------------------------------------------------------------------------------
CAMERAS = dict(
    A=dict(eye=(1.363, -10.763, 1.833), yaw=0.14988, pitch=0.35197, roll=-0.00283, fov=75, size=(1491, 812)),
    L=dict(eye=(1.363, -10.763, 1.833), yaw=0.06368, pitch=-0.03224, roll=-0.00291, fov=75, size=(1491, 812)),
    B2=dict(eye=(1.363, -10.763, 1.833), yaw=0.70897, pitch=0.49257, roll=-0.00081, fov=45, size=(1491, 812)),
    C=dict(eye=(27.087, -10.819, 2.030), yaw=-0.75693, pitch=0.27539, roll=-0.00371, fov=60, size=(1491, 812)),
    C3=dict(eye=(27.087, -10.819, 2.030), yaw=-0.63360, pitch=-0.03830, roll=-0.00402, fov=75, size=(1491, 812)),
    S2=dict(eye=(-10.803, -11.236, 1.831), yaw=0.25220, pitch=0.02224, roll=-0.00642, fov=75, size=(1491, 812)),
    D2=dict(eye=(22.398, 14.946, 2.027), yaw=-0.85809, pitch=0.38496, roll=0.00168, fov=75, size=(1491, 812)),
    E=dict(eye=(22.455, 25.661, 1.962), yaw=-1.48976, pitch=0.45574, roll=-0.00124, fov=75, size=(1491, 812)),
    N0b=dict(eye=(22.342, 4.812, 2.223), yaw=-1.41844, pitch=-0.04910, roll=-0.00035, fov=75, size=(1491, 812)),
    Wv=dict(eye=(22.510, 45.691, 2.094), yaw=-2.54894, pitch=0.36352, roll=-0.00275, fov=60, size=(1491, 812)))

# --- Colours -----------------------------------------------------------------------------------------------------------
WALL = (244, 242, 236)
CREAM = (250, 232, 196)
BLUE = (180, 191, 206)                  # blue grey: cornices, reveals, sills
LILAC = (150, 152, 198)                 # the low walls' circles
RED = (196, 108, 82)                    # the parapet's fillet
PINK = (243, 212, 201)
BLADE = (214, 130, 116)
AWNING = (196, 98, 76)
WALK, WALK_PALE = (216, 154, 134), (222, 180, 162)
NEON_WHITE, NEON_BLUE, NEON_PINK = (232, 236, 255), (150, 176, 255), (255, 206, 218)

# --- Place in the game ------------------------------------------------------------------------------------------------
OSM_WAYS = [380875540]
SITE = {"front_south": [-1353.847, -1930.838], "front_north": [-1350.433, -1946.112], "back_hint": [-1388.0, -1948.0]}
FOOTPRINT = None
FOOTPRINTS = [[0.0, 0.0, W, SY], [SX, SY, W, D]]
LOT = (-14.8, -9.2, 19.8, 38.2)         # from the Breakwater's lot (its edge lies at -14.83) to 10th Street's kerb
SUN = (110.0, 47.0)
NEON_BRIGHTNESS = 5.0


def _game(blues, reds):
    """The game's sun washes strong colours out: deepen the blue and red ones, leave the pale ones."""
    def tint(c):
        c, hi, lo = c.copy(), c.max(1), c.min(1)
        b = (c[:, 2] == hi) & (lo < 0.62 * hi)
        r = (c[:, 0] == hi) & (c[:, 1] < 0.45 * hi) & (lo < 0.45 * hi)
        c[b] *= blues
        c[r] *= reds
        return c
    return tint


def _paving(c):
    """The red concrete goes paler in the game's sun: a little deeper (the pale slabs and the kerb stay)."""
    c, hi = c.copy(), c.max(1)
    c[(c[:, 0] == hi) & (c[:, 1] < 0.58 * hi) & (c[:, 2] > 0.18 * hi) & (c[:, 2] < 0.55 * hi)] *= (0.80, 0.66, 0.66)
    return c


GAME_TINT = {"Fabric": _game((0.6, 0.7, 0.9), (0.40, 0.44, 0.46)), "Enamel": _game((0.7, 0.75, 0.9), (0.84, 0.86, 0.88)), "Stone": _paving}     # (the awning and the blade are faded: darker, no redder)


def lights():
    """16: the four LED bars, two on the pavilion's cornice, the blade's two sides, the terrace, the dining room,
    10th Street's arches, the gelato loggia, the court and its pool."""
    q = deco.Lights()
    lilac, warm = (206, 186, 255), (255, 204, 148)
    for a, b in FLOODS:
        m = (a + b) / 2
        q.rect((m, -0.62, 5.62), (0, 0.16, 1), 1.0, 0.12, lilac, 22, 13.0)
    for y in (26.0, 33.6):
        q.rect((W + 0.62, y, 6.40), (-0.16, 0, 1), 0.12, 1.2, lilac, 16, 13.0)
    for s in (-1, 1):
        q.point((SIGN["x"] + 0.75 * s, -0.55, 10.2), (206, 214, 255), 9, 3.2)
    q.down(4.0, -2.6, 2.60, 6.0, 1.6, warm, 95, 5.5)
    q.down(11.4, -2.6, 2.60, 6.0, 1.6, warm, 95, 5.5)
    q.down(W / 2, 3.2, 4.60, 11.0, 2.6, warm, 170, 8.0)
    q.down(12.4, 14.0, 4.60, 2.4, 11.0, warm, 130, 8.5)
    q.down(14.9, 29.7, 4.40, 1.0, 6.5, warm, 90, 6.5)
    q.point((-4.2, 3.2, 2.5), warm, 70, 7.0)
    q.point((-9.8, 7.2, 2.6), warm, 75, 8.0)
    q.rect((-6.2, 22.7, 0.25), (0, 0, 1), 10.0, 1.6, (120, 220, 235), 60, 7.0)
    return q


def props():
    """The pair of palms at the corner and the court's back ones, the game's own."""
    return [deco.palm(10.7, -7.55, 1.9, 15, -0.05), deco.palm(-3.6, 18.4, 2.0, 80, -0.05), deco.palm(-10.4, 18.9, 1.8, 200, -0.05)]


def build():
    return deco.load(__name__, lights(), props())
