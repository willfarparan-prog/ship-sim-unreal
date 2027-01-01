"""The Adrienne Arsht Center for the Performing Arts, 1300 Biscayne Boulevard (Cesar Pelli, 2006):
the Ziff Ballet Opera House west of the boulevard, the Knight Concert Hall east of it, the
bridge between them, the Thomson Plaza, and the Carnival Tower, the 1929 Sears tower that was kept.

Its frame is the game's own metres about ORIGIN: x east, y north, z up from the sidewalk.

Where the numbers come from
  - Plans: OpenStreetMap ways 314061996 (Ziff), 316752905 (Knight), 199543159 (the bridge).
  - The shell (every parapet, roof corner, glass wall and stair tower below): triangulated from
    fourteen Google Earth views whose addresses state the camera (arsht_measure.py). Points seen
    in three or more views agree to 1-5 px, about 0.2-0.6 m.
  - Details (panels, mullions, piers, signs, marquees, rails, paving): Street View of May, August
    and October 2026 and Wikimedia Commons photographs, looked at only; no image is used here.
Estimates: the lobbies behind the glass, the Ziff's north side (towers hide it from every view),
the backs of the parapets, the height of the entrance drives, all lamp strengths. The red
Arsht banner and the shows on the big screen change: the screens carry plain posters of our own.
The works in front of 13th Street in August 2026 are left out.
"""
import math
import os
import random

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "arsht_geo.npz")
ORIGIN = (-7160.0, -2850.0)           # game x east, z south
GROUND = 2.5                          # the sidewalks' height in Google Earth


def E(x, y, z):
    """A point as measured in Google Earth."""
    return (x, y, round(z - GROUND, 3))


# --- Knight Concert Hall ----------------------------------------------------------------------
R1, R2, R3, R4 = E(9.9, 26.2, 31.2), E(43.5, 37.5, 31.3), E(53.9, 24.6, 36.5), E(18.4, 6.6, 37.0)
F1, F2, F3, F4 = E(44.4, -21.8, 41.3), E(60.8, -13.5, 41.3), E(65.6, -26.9, 45.2), E(52.4, -33.2, 44.9)      # the tower's roof
F3B, F4B = E(66.5, -29.7, 28.0), E(54.4, -35.9, 28.0)                 # its south wall's foot: it leans
C1, C1T = E(42.7, -23.6, 42.0), E(50.9, -40.6, 29.4)                   # the wings beside it
D1, D1T = E(63.1, -12.4, 41.1), E(71.6, -29.7, 29.4)
N1, N2 = E(9.3, 26.3, 29.8), E(47.2, 38.5, 31.6)
K_B = [E(19.2, 5.0, 28.2), E(39.7, -37.5, 32.3), E(49.4, -45.3, 28.8), E(76.8, -31.4, 28.8), E(76.6, -18.4, 32.9), E(54.0, 24.9, 28.7)]
K_U = [E(18.8, 5.6, 20.4), E(16.7, -8.5, 20.4), E(36.3, -40.0, 21.6), E(46.2, -46.2, 21.6), E(49.2, -46.4, 21.6), E(77.5, -32.6, 18.6), E(77.4, -3.6, 22.0), E(66.6, 17.4, 20.6),
       E(56.0, 26.2, 22.0)]
K_L = [E(17.6, 6.0, 13.4), E(7.0, -16.2, 13.3), E(16.3, -37.2, 13.3), E(25.7, -52.0, 14.5), E(40.8, -52.7, 13.3), E(47.5, -51.8, 13.3), E(79.7, -33.0, 13.2),
       E(78.7, 10.2, 12.9), E(75.6, 15.3, 12.8), E(57.1, 30.9, 14.0)]
G1, G2, G1B, G2B = E(3.6, 38.3, 30.5), E(46.1, 39.1, 30.7), E(1.4, 40.9, 8.4), E(44.6, 41.8, 8.4)
# --- Ziff Ballet Opera House ------------------------------------------------------------------
B1, B2, B3, B4 = E(-138.6, 20.4, 37.8), E(-121.6, 29.0, 37.0), E(-106.0, 18.8, 47.8), E(-142.9, 0.3, 47.8)
B5, B6, B7, B8 = E(-93.9, -0.1, 46.1), E(-132.4, -19.6, 46.1), E(-86.1, -43.3, 37.1), E(-102.6, -51.6, 36.9)
T1, T2 = E(-81.2, -48.5, 31.7), E(-96.3, -56.4, 31.9)
Q1, Q2, Q3, Q4 = E(-114.0, -40.9, 39.0), E(-122.3, -44.9, 38.9), E(-114.7, -59.9, 32.7), E(-102.9, -53.2, 32.4)
E0, E1, E2 = E(-88.9, -26.6, 38.8), E(-79.1, -22.8, 40.2), E(-69.2, -45.3, 32.3)
Z_2 = [Q2, E(-144.2, -3.7, 36.8), E(-143.2, 25.4, 32.5), E(-122.2, 36.3, 32.3), E(-100.0, 18.7, 37.0), E1]
Z_3 = [E(-122.5, -43.9, 23.5), E(-147.4, -6.2, 28.1), E(-147.3, 29.2, 26.9), E(-122.3, 42.3, 26.8), E(-98.6, 42.7, 31.0), E(-89.2, 22.0, 28.5), E(-78.9, -21.6, 27.2)]
Z_4 = [E(-119.6, -48.3, 23.2), E(-134.4, -47.9, 23.1), E(-151.6, -14.9, 22.0), E(-150.8, 32.3, 20.9), E(-122.7, 47.0, 19.9), E(-74.4, 48.2, 20.8), E(-73.0, 19.5, 20.7)]
Z_5 = [E(-118.2, -51.0, 13.8), E(-136.0, -50.0, 13.8), E(-153.0, -16.6, 13.8), E(-152.1, 33.0, 13.8), E(-122.4, 48.4, 13.8), E(-59.4, 50.6, 13.8)]
H1, H2, H3 = E(-114.9, -60.1, 32.8), E(-62.5, -58.6, 31.7), E(-68.9, -45.4, 32.3)
H1B, H2B, H3B = E(-115.9, -57.3, 8.4), E(-63.3, -55.8, 8.4), E(-69.7, -43.2, 8.4)
BOX = (-59.6, 28.9, -39.7, 51.7)                                       # the big screens' box: x, y; its foot and top
BOXZ = (E(0, 0, 9.2)[2], E(0, 0, 21.9)[2])
Z_SKY = [E(-130.6, 13.5, 43.9), E(-123.7, 18.7, 42.9), E(-115.5, 16.1, 46.6), E(-132.6, 7.3, 46.8)]
K_SKY = [E(53.5, -7.9, 40.3), E(44.5, -11.1, 40.2), E(50.6, -18.0, 41.2), E(54.5, -15.7, 41.2)]
WELL = [(-117.6, 41.6), (-100.4, 41.4), (-96.0, 27.2), (-101.6, 24.2), (-112.2, 33.0)]      # the chillers' open yard in the third deck


def circle(a, b, c):
    """Centre and radius through three points."""
    (ax, ay), (bx, by), (cx, cy) = a[:2], b[:2], c[:2]
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    s = [p * p + q * q for p, q in ((ax, ay), (bx, by), (cx, cy))]
    x = (s[0] * (by - cy) + s[1] * (cy - ay) + s[2] * (ay - by)) / d
    y = (s[0] * (cx - bx) + s[1] * (ax - cx) + s[2] * (bx - ax)) / d
    return (x, y), math.hypot(ax - x, ay - y)


def arc(a, b, c, n, z=None):
    """n + 1 points from a through b to c; heights run evenly from a's to c's unless given."""
    (x, y), r = circle(a, b, c)
    t = [math.atan2(p[1] - y, p[0] - x) for p in (a, b, c)]
    while t[1] - t[0] > math.pi:
        t[1] -= 2 * math.pi
    while t[1] - t[0] < -math.pi:
        t[1] += 2 * math.pi
    while (t[2] - t[1]) * (t[1] - t[0]) < 0:
        t[2] += 2 * math.pi * (1 if t[1] > t[0] else -1)
    out = []
    for i in range(n + 1):
        q = t[0] + (t[2] - t[0]) * i / n
        zz = z if z is not None else (a[2] + (c[2] - a[2]) * i / n if len(a) > 2 else None)
        out.append((x + r * math.cos(q), y + r * math.sin(q)) + (() if zz is None else (zz,)))
    return out


Z_4 += arc(Z_4[-1], E(-79.2, 2.0, 20.7), E(-80.5, -20.0, 20.8), 9)[1:]
Z_5C = arc(E(-39.8, 26.2, 14.2), E(-67.6, 4.8, 14.2), E(-80.0, -19.8, 14.2), 22)          # the wall over the promenade
# The promenade: the bridge's red brick floor, on round both halls at the first floor.
WALK = 5.60                                                             # its floor
RAIL = 6.75                                                             # its parapets' tops; BEAM: their feet
BEAM = 4.55
WALK_IN = arc((-40.3, 24.3), (-64.9, 2.0), (-78.7, -20.0), 22)
WALK_OUT = arc((-39.0, 19.6), (-59.4, 4.0), (-74.2, -20.8), 22)
BRIDGE_N = arc((-38.9, 24.4), (-18.3, 30.0), (2.4, 28.8), 16)
BRIDGE_S = arc((-39.0, 19.6), (-18.3, 26.0), (3.1, 24.4), 16)
TERRACE_W = arc((-74.2, -20.8), (-70.7, -28.2), (-71.4, -36.6), 9)      # round the west stair tower
WEDGE = [(-71.4, -36.6), (-66.4, -35.7), (-53.5, -40.0), (-53.3, -43.0), (-69.4, -43.4)]
TERRACE_E = [(3.1, 24.4), (6.2, 18.6)] + arc((9.0, 14.0), (11.6, 5.0), (4.5, -8.8), 9) + [(-0.6, -15.2), (-0.6, -21.2)]
Z_PODIUM = [(-57.6, -59.3), (-119.7, -60.3), (-123.9, -51.7), (-139.2, -52.6), (-154.6, -19.8), (-151.8, 33.8), (-121.1, 49.4), (-39.4, 51.4), (-39.4, 26.0)]
K_PODIUM = [(2.2, -21.3), (2.2, -41.2), (12.0, -58.2), (42.4, -57.9), (80.6, -38.9), (79.5, 29.0)] + arc((79.5, 29.0), (68.0, 36.2), (61.1, 46.5), 8)[1:] \
    + [(25.0, 46.1), (25.0, 51.2), (0.7, 50.7), (0.7, 39.3)]
PODIUM = 6.15
# --- The glass stair towers: rings from the foot up, [(corners, z)], the front edge first --------------
TN = [([(50.4, 38.9), (55.8, 32.6), (52.4, 29.2), (46.8, 36.0)], 5.9), ([(51.3, 39.8), (57.0, 31.6), (52.6, 27.8), (47.2, 37.0)], 21.9)]
TS = [([(63.3, -50.3), (73.3, -45.2), (70.6, -35.2), (59.4, -40.8)], 6.4), ([(63.3, -49.4), (72.4, -44.7), (69.8, -35.6), (59.8, -40.6)], 11.6),
      ([(63.2, -47.9), (70.9, -43.7), (68.2, -36.6), (60.4, -40.7)], 17.0), ([(63.1, -45.7), (69.1, -42.3), (66.6, -37.6), (61.1, -40.8)], 22.4)]


def along(a, b, u, off):
    """A point u metres along the wall a-b (plan) and off metres in front of it (to the right of a-b... turned out)."""
    d = np.array([b[0] - a[0], b[1] - a[1]], float)
    d /= np.linalg.norm(d)
    n = np.array([d[1], -d[0]])
    return (round(float(a[0] + d[0] * u + n[0] * off), 3), round(float(a[1] + d[1] * u + n[1] * off), 3))


def leaning(a, b, side, foot, top):
    """A stair tower on a sloping wall: (u0, u1, off, z) at the foot and the top; side +1 or -1 of a-b."""
    out = []
    for u0, u1, off, z in (foot, top):
        out.append(([along(a, b, u0, side * off), along(a, b, u1, side * off), along(a, b, u1, -side * 0.6), along(a, b, u0, -side * 0.6)], z))
    return out


TW = leaning(N1, K_B[0], 1, (3.8, 14.6, 5.0, WALK), (6.3, 12.6, 2.4, 23.0))
TW_CAP = leaning(N1, K_B[0], 1, (7.0, 12.0, 1.3, 23.0), (7.3, 11.7, 1.1, 24.9))
BT = leaning(E1, E2, -1, (3.4, 14.3, 4.7, WALK), (5.7, 12.2, 2.9, 24.0))
BT_CAP = leaning(E1, E2, -1, (7.3, 11.2, 1.4, 24.0), (7.6, 10.9, 1.2, 26.0))
# --- The Carnival Tower ----------------------------------------------------------------------------
SEARS = (-41.5, -35.4)                 # the octagonal shaft's middle, and half its width
APOTHEM = 6.25
SHAFT = [([(SEARS[0] + APOTHEM / math.cos(math.pi / 8) * math.cos(math.pi / 8 + k * math.pi / 4),
            SEARS[1] + APOTHEM / math.cos(math.pi / 8) * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)], z) for z in (0.0, 36.2)]
BASE = [([(-34.2, -26.2), (-46.2, -26.2), (-51.1, -31.6), (-51.3, -43.3), (-40.56, -43.3), (-34.2, -36.94)], z) for z in (0.0, 17.4)]

# --- The ground (kerbs as measured; the game's own roads may need them moved) ------------------------
KERB_W, KERB_E, KERB_N = -165.0, 86.0, 57.6                      # NE 2nd Avenue, Bayshore Drive, NE 14th Street
BISC = (-28.5, -9.3)                                              # Biscayne Boulevard's kerbs
KERB_S = [(-165.0, -71.5), (-28.5, -70.0), (-9.3, -69.0), (86.0, -68.0)]      # NE 13th Street
# The game's own kerbs (Content/Data/roads.bin), which its pavements must meet: its Biscayne is about
# 4 m narrower than the real one, and its other streets lie a metre or two off.
def biscayne(y, side):
    """The game's kerb of Biscayne Boulevard at y: side -1 the west one, 1 the east."""
    return float(np.interp(y, (-73.3, -41.3, 28.6, 64.0), (-15.5, -17.0, -18.2, -18.7))) + side * (8.82 if y > 28.6 else 7.15)


GAME_WEST = [(-145.0, 57.1), (-157.5, 57.8), (-160.8, 55.0), (-160.8, 12.6), (-164.1, 12.4), (-165.35, -16.3), (-166.1, -29.7), (-163.4, -40.0), (-164.9, -67.0),
             (-162.5, -70.2), (-131.0, -70.5), (-130.9, -72.1), (-43.6, -71.1), (-24.6, -71.0), (-23.0, -69.8)] \
    + [(biscayne(y, -1), y) for y in (-67.5, -41.3, -20.0, 0.0, 28.5, 28.7, 54.0)] + [(-27.3, 56.6), (-28.2, 57.3), (-95.0, 56.8)]
GAME_EAST = [(-8.4, 57.3), (-9.2, 56.6)] + [(biscayne(y, 1), y) for y in (54.0, 28.7, 28.5, 0.0, -20.0, -41.3, -63.0)] \
    + [(-8.6, -65.6), (-7.6, -66.3), (82.4, -65.1), (85.5, -64.0), (87.1, -59.9), (85.9, -5.8), (85.5, 40.6), (87.0, 54.0), (84.5, 57.3)]
LIFT = 0.05                               # the model stands this much higher in the game, over its pavements' slope
LOT = [KERB_W, -71.5, KERB_E, KERB_N]
FOOTPRINT = None
SITE = {"front_south": [ORIGIN[0], ORIGIN[1]], "front_north": [ORIGIN[0] + 100.0, ORIGIN[1]], "back_hint": [ORIGIN[0], ORIGIN[1] - 50.0]}
W, D = 100.0, 57.6
NEON_BRIGHTNESS = 5.0
Z_DRIVE = arc((-139.0, -64.5), (-92.0, -69.4), (-45.0, -65.5), 16)       # the raised drives' outer edges
K_DRIVE = [(62.0, 54.5), (57.0, 56.2), (37.0, 56.6), (14.0, 56.2), (6.0, 54.0)]
DRIVE = 1.1                                                       # their height (an estimate)

# --- Planting: x, y and size ------------------------------------------------------------------------
PALMS = [(-33.1, 17.9), (-32.9, 13.7), (-37.3, 15.7), (-36.7, 12.4), (-42.0, 14.0), (-40.6, 10.1), (-46.7, 11.8), (-45.6, 7.9), (-50.3, 9.0), (-49.0, 5.1),
         (-54.2, 6.5), (-52.3, 2.4), (-56.7, 2.9), (-55.1, -1.0), (-60.1, -0.4), (-56.7, -4.9), (-62.8, -4.3), (-60.6, -9.3), (-65.1, -8.2), (-62.8, -13.2),
         (-67.8, -12.1), (-65.1, -17.1), (-69.5, -17.1), (-67.3, -20.4),
         (-62.3, -30.4), (-59.5, -28.2), (-57.3, -31.5), (-60.6, -34.8), (-55.1, -30.4), (-63.4, -27.6),
         (-7.7, 23.1), (-7.7, 17.8), (-1.8, 17.8), (1.6, 19.1), (2.1, 8.6), (5.4, 9.2), (8.1, 7.3), (2.1, 2.0), (5.6, 2.0), (-1.8, -4.6), (1.6, -5.2), (-3.4, -11.8), (-5.4, -15.8),
         (-7.0, -11.0), (-6.9, -15.1), (-30.7, -25.8), (-29.9, -31.1), (-29.8, -40.6), (-7.0, -28.6), (-7.0, -44.0), (-30.0, -52.0), (-7.0, -56.0)]
SHADE = [(-34.8, 6.2, .55), (-40.6, 2.7, .55), (-43.5, 0.3, .5), (-46.4, -2.6, .55), (-48.8, -5.5, .52), (-51.7, -7.8, .55), (-54.0, -10.7, .5), (-55.8, -14.2, .52),
         (-32.4, 8.4, .9), (-32.4, -19.6, .95), (-36.4, -17.0, .85), (-41.6, -20.0, .8),
         (-7.0, 12.0, .85), (-4.6, 5.9, .8), (-7.6, 7.4, .85), (-6.4, -21.1, .7), (-2.4, -23.8, .7), (-2.4, -31.9, .75), (-2.4, -38.0, .75), (-6.5, -34.4, .75),
         (-33.8, 46.0, .8), (-31.6, 40.9, .8), (-33.6, 34.9, .8), (-5.8, 47.0, .75), (-5.6, 40.9, .8), (-4.4, 34.9, .75),
         (73.7, 51.7, 1.0), (79.4, 41.6, 1.0), (67.0, 54.0, .95), (81.0, 35.4, .95), (76.6, 46.8, 1.0),
         (83.4, 29.6, .75), (83.4, 21.5, .75), (83.6, 11.6, .8), (83.6, 1.5, .7), (83.6, -7.2, .8), (83.6, -17.0, .7), (83.6, -26.0, .75), (83.6, -37.7, .75),
         (-158.8, 27.4, .95), (-158.8, 15.3, 1.0), (-161.2, 3.2, 1.0), (-161.2, -8.0, .95), (-160.4, -19.5, 1.0), (-160.2, -31.2, .95), (-155.0, -40.3, .95), (-156.0, -52.0, .9),
         (-142.0, 52.7, .8), (-151.1, 45.6, .9), (-124.8, 53.8, .8), (-110.0, 54.8, .75), (-92.0, 54.8, .75), (-74.0, 54.8, .75),
         (20.0, -63.6, .75), (34.0, -63.4, .8), (5.0, -61.6, .8), (-43.0, -52.0, .85), (-36.0, -50.6, .9), (-48.6, -53.6, .75), (-146.0, -60.0, .85)]
LAMPS = [(-26.6, 20.0, 1), (-26.3, -8.5, 1), (-25.7, -36.5, 1), (-28.6, 46.0, 1), (-9.3, 26.0, -1), (-9.1, 0.0, -1), (-8.8, -25.0, -1), (-8.2, -52.0, -1), (-8.2, 52.0, -1)]      # tall street lamps: x, y, which way they lean
POLES = [(-159.4, 34.0, 0), (-159.4, 21.0, 0)] + [(-162.6, y, 0) for y in (9.0, -2.5, -14.0, -26.0, -37.0)] + [(84.6, y, 0) for y in (25.6, 6.6, -12.2, -32.0)] \
    + [(x, 55.6, 0) for x in (-132.0, -117.0, -101.0, -83.0, -63.0)] + [(66.2, 50.6, 0), (71.4, 47.4, 0), (74.8, 42.4, 0), (78.0, 36.6, 0), (27.0, -65.2, 0), (30.0, 57.2, 0), (8.0, 56.9, 0), (13.0, -64.6, 0)]


def shade_tree(i):
    """A street tree (as cultural_center.py's): forked limbs [(path, [radius])], and the game's
    Searsia boughs at their ends [(at, yaw, scale, piece)]."""
    rnd = random.Random(140 + i)
    x, y, k = SHADE[i]
    limbs, boughs = [], []

    def limb(p, q, r0, r1, sag):
        path, rad = [], []
        bx, by = rnd.uniform(-sag, sag), rnd.uniform(-sag, sag)
        for j in range(7):
            t = j / 6
            b = math.sin(math.pi * t)
            path.append((p[0] + (q[0] - p[0]) * t + bx * b, p[1] + (q[1] - p[1]) * t + by * b, p[2] + (q[2] - p[2]) * (t ** 0.86)))
            rad.append(r0 + (r1 - r0) * t)
        limbs.append((path, rad))
    fork = (x + rnd.uniform(-0.3, 0.3), y + rnd.uniform(-0.3, 0.3), 2.5 * k)
    limb((x, y, -0.05), fork, 0.20 * k, 0.14 * k, 0.12)
    limbs[0][1][0] *= 1.5
    a0 = rnd.uniform(0, 6.28)
    for j in range(4):
        a = a0 + math.pi * j / 2 + rnd.uniform(-0.3, 0.3)
        r, z = rnd.uniform(1.0, 1.6) * k, rnd.uniform(4.7, 5.9) * k
        q = (x + r * math.cos(a), y + r * math.sin(a), z)
        limb(fork, q, 0.10 * k, 0.06 * k, 0.2)
        for m in (-1, 1):
            b, f = a + m * 0.62 + rnd.uniform(-0.15, 0.15), rnd.uniform(1.0, 1.7) * k
            e = (q[0] + f * math.cos(b), q[1] + f * math.sin(b), q[2] + rnd.uniform(0.3, 1.4) * k)
            limb(q, e, 0.05 * k, 0.022 * k, 0.12)
            boughs.append(((e[0], e[1], e[2] - 0.35), rnd.uniform(0, 360), rnd.uniform(1.5, 2.0) * k, "ab"[rnd.random() < 0.45]))
        boughs.append(((q[0], q[1], q[2] - 0.1), rnd.uniform(0, 360), 1.6 * k, "b"))
    boughs.append(((fork[0], fork[1], 6.0 * k), rnd.uniform(0, 360), 2.1 * k, "a"))
    return limbs, boughs


def props():
    """The trees' leaves: the game's own Searsia boughs (Content/Plants, Poly Haven)."""
    out = []
    for i in range(len(SHADE)):
        b = shade_tree(i)[1]
        for at, yaw, k, c in b + [((a[0], a[1], a[2] - 0.15), y + 137, 0.88 * q, "ab"[p == "a"]) for a, y, q, p in b]:
            out.append({"mesh": "/Game/Plants/Searsia/SM_Searsia_%s.SM_Searsia_%s" % (c, c), "at": [round(float(v), 3) for v in at],
                        "yaw": round(yaw, 1), "scale": round(k, 3)})
    return out


WARM = (255, 200, 132)
PALE = (255, 236, 205)


def lights():
    """[dict], in the frame. Night: the terraces washed from behind their parapets, the foyers glowing
    through the glass, bulbs under the marquees, lamps on the plaza and along the boulevard."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(float(v), 3) for v in at], aim=[round(float(v), 3) for v in aim], width=round(float(width), 3),
                        height=round(float(height), 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(float(v), 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    def wash(line, lumens, every, out_, drop=1.0, reach=16.0, first=0, last=None):
        """Strips on the deck below a walked wall (outside on the right), aimed up it."""
        seg = list(zip(line[:-1], line[1:]))[first:last]
        for a, b in seg:
            a, b = np.array(a[:2], float), np.array(b[:2], float)
            ln = np.linalg.norm(b - a)
            if ln < 3:
                continue
            e = (b - a) / ln
            n = np.array([e[1], -e[0]])
            k = max(1, round(ln / every))
            for i in range(k):
                p = a + (b - a) * (i + 0.5) / k + n * out_
                rect((p[0], p[1], drop), (-n[0] * 0.30, -n[1] * 0.30, 1.0), ln / k * 0.8, 0.25, PALE, lumens, reach)
    wash(K_B, 1900, 15.0, 1.6, 17.4, 15.0)
    wash(K_U, 1500, 16.0, 1.6, 10.2, 13.0)
    z2, z3, z4 = (list(reversed(q)) for q in (Z_2, Z_3, Z_4))
    wash(z2, 1900, 17.0, 1.5, 24.0, 15.0)
    wash(z3, 1500, 17.0, 1.5, 17.4, 13.0)
    wash(z4, 1500, 18.0, 1.3, 10.6, 13.0, 9)
    wash([F4B, F3B], 2400, 7.0, 2.0, 26.4, 20.0)
    # the foyers: broad warm lamps under each gallery, shining out and down
    for (a, b), n, zs in ((((44.6, 41.6), (3.2, 40.4)), 3, (9.6, 18.4, 26.4)), (((-114.8, -56.4), (-64.6, -55.0)), 3, (9.6, 18.8, 27.8))):
        a, b = np.array(a), np.array(b)
        e = (b - a) / np.linalg.norm(b - a)
        o = np.array([e[1], -e[0]])
        for z in zs:
            for i in range(n):
                p = a + (b - a) * (i + 0.5) / n - o * 1.9
                rect((p[0], p[1], z), (-o[0] * 0.7, -o[1] * 0.7, -0.7), 9.0, 0.6, WARM, 700, 16.0)
    # under the marquees, the porches and the promenade
    for x in (-105.0, -93.0, -81.0):
        rect((x, -63.6, 4.6), (0, 0, -1), 9.0, 4.5, WARM, 850, 13.0)
    for x in (31.5, 46.5):
        rect((x, 50.2, 4.5), (0, 0, -1), 9.0, 5.5, WARM, 850, 13.0)
    # a strip along each marquee's lip, up its steel face, so the names read
    for i in range(7):
        rect((-109.6 + 5.55 * i, -68.6, 4.6), (0, 0.9, 1.0), 5.2, 0.15, PALE, 150, 7.0)
    for i in range(5):
        rect((27.6 + 5.7 * i, 56.2, 4.4), (0, -0.9, 1.0), 5.2, 0.15, PALE, 150, 7.0)
    mid = [(np.array(p) + np.array(q)) / 2 for p, q in zip(WALK_IN, WALK_OUT)]
    for i in (2, 7, 12, 17, 21):
        point((*mid[i], 4.1), WARM, 230, 10.0)
    for p in ((-73.2, -28.0), (-72.0, -38.0), (3.6, 22.0), (8.6, 12.6), (9.4, 1.0), (3.4, -12.0)):
        point((*p, 4.1), WARM, 230, 10.0)
    for x, y in ((-24.0, 26.4), (-14.0, 27.4)):                    # the bridge's belly
        rect((x, y, 4.4), (0, 0, -1), 6.0, 2.0, PALE, 300, 10.0)
    # the stair towers
    for rings in (TN, TS):
        c = np.mean(rings[0][0], 0)
        for z in (9.4, 13.4, 17.4):
            point((*c, z), (255, 178, 92), 260, 9.0)
    for rings in (TW, BT):
        c = np.array(rings[0][0][0]) * 0.5 + np.array(rings[0][0][1]) * 0.5
        for z in (rings[0][1] + 3.0, rings[0][1] + 8.0, rings[0][1] + 12.4):
            point((*c, z), WARM, 200, 8.0)
    # the Carnival Tower, flooded from its base's roof and from the plaza
    c = np.array(SEARS)
    for d in ((0, -1), (1, 0), (0, 1), (-1, 0), (0.707, 0.707)):
        d = np.array(d, float)
        p = c + d * (APOTHEM + 2.0)
        rect((p[0], p[1], 17.0), (-d[0] * 0.28, -d[1] * 0.28, 1.0), 3.0, 0.3, PALE, 850, 24.0)
    for i in range(8):                                             # its crown, from a ledge below
        d = np.array([math.cos(i * math.pi / 4), math.sin(i * math.pi / 4)])
        p = c + d * (APOTHEM + 5.0)
        rect((p[0], p[1], 24.0), (-d[0] * 0.75, -d[1] * 0.75, 0.66), 2.0, 0.6, PALE, 1100, 18.0)
    rect((-46.0, -49.6, 0.4), (0.0, 0.32, 1.0), 8.0, 0.3, PALE, 700, 20.0)
    rect((-30.6, -30.0, 0.4), (-0.32, 0.0, 1.0), 8.0, 0.3, PALE, 700, 20.0)
    rect((-33.2, -44.6, 0.5), (-0.24, 0.24, 1.0), 3.0, 0.3, PALE, 900, 26.0)
    rect((-43.0, -20.6, 0.5), (0.0, -0.25, 1.0), 8.0, 0.3, PALE, 700, 20.0)
    # the screens' own light on the street
    rect((BOX[2] + 0.5, 40.0, 13.0), (1, 0, -0.35), 20.0, 9.0, (206, 214, 255), 900, 26.0)
    rect((-49.6, BOX[3] + 0.5, 13.0), (0, 1, -0.35), 17.0, 9.0, (206, 214, 255), 700, 22.0)
    for x, y, s in LAMPS:
        rect((x + 2.4 * s, y, 7.5), (0, 0, -1), 0.4, 0.4, (255, 222, 176), 3000, 26.0)
    for x, y, _ in POLES:
        point((x, y + (0.4 if y > 50 else -0.4), 4.0), (255, 222, 176), 1300, 16.0)
    for x, y in ((-37.0, 5.0), (-45.0, -4.0), (-52.0, -14.0), (-40.0, -12.0), (-59.0, 5.0), (-65.0, -14.0), (-37.0, 14.8), (-3.0, -8.0), (3.6, 5.4), (-3.0, 20.4)):
        point((x, y, 0.75), (255, 206, 144), 130, 10.0)               # up into the palms
    for x, y in ((-34.0, -4.0), (-42.0, -8.0), (-50.0, -14.0), (-36.0, -20.0), (-47.0, -22.0)):
        point((x, y, 5.0), (255, 214, 160), 900, 15.0)                # the plaza's own light, from its trees
    return out


PREVIEWS = {}


def lamp(q):
    """A light as bright as the game needs it: its washes come out about three times the preview's."""
    x, y, z = q["at"]
    if q["kind"] == "point":
        return 0.5
    if q["height"] == 0.15:                                    # the strips up the marquees' names
        return 0.42
    if math.hypot(x - SEARS[0], y - SEARS[1]) < 17:            # the Carnival Tower's floods
        return 0.12 if z > 10 else 0.2
    if q["height"] == 0.25:                                    # the terraces' washes
        return 0.22
    return 0.45 if z < 5.5 else 0.35


def in_game(data, kind):
    """A kind's triangles as the game takes them: all but the road and the kerbs' feet lifted over its pavements."""
    P, N, U, C = (data[kind + s].astype(float) for s in ("_P", "_N", "_U", "_C"))
    P[:, 2] += np.where(P[:, 2] > -0.04, LIFT, 0.0)
    grey = lambda c: c.mean(1, keepdims=True)  # noqa: E731
    if kind in ("Ground", "Road"):                             # its paver scan is darker than the preview's; its mulch paler
        pave, mulch = abs(C[:, 3] - 0.25) < 0.05, C[:, 3] > 0.9
        C[pave, :3] = np.clip((0.72 * C[pave, :3] + 0.28 * grey(C[pave, :3])) * 1.55, 0, 1)
        C[mulch, :3] *= 0.35
    elif kind == "Leaf":                                       # its sun comes through the fronds too green
        C[:, :3] = (0.8 * C[:, :3] + 0.2 * grey(C[:, :3])) * 0.55
    elif kind == "Stone":
        C[:, :3] *= (0.94, 0.96, 1.02)
    elif kind == "Neon":                                       # the big screens: Lobby's alpha 1, lit by day as well
        C[C[:, 3] < 0.5, 3] = 1.0 + 1e-3
    return P, N, U, C


def surfaces(data):
    """(material, its triangles) for each kind; the ribbon windows and shopfronts wear the curtain-wall
    glass, which mirrors the sky by day (M_LandmarkGlass is nearly black there)."""
    for name in data.files:
        if name.endswith("_P"):
            kind = name[:-2]
            P, N, U, C = in_game(data, kind)
            screen = C[:, 3] > 1.0
            C[:, 3] = np.minimum(C[:, 3], 1.0)
            into = {"Road": "Ground", "Glass": "Curtain"}.get(kind, kind)
            for name_, m in ((into, ~screen), ("Screen", screen)):
                if m.any():
                    yield name_, (P[m], N[m], U[m], C[m])


def build():
    """The Blender geometry as a kit.Mesh, with the lights."""
    m = Mesh()
    data = np.load(GEOMETRY)
    for kind, arrays in surfaces(data):
        if kind not in ("Clear", "Screen"):                    # those are a mesh of their own (arsht_glass.py)
            for held, new in zip(m.parts[kind], arrays):
                held.extend(new)
    m.lights = lights()
    m.props.extend(props())
    for q in m.lights:
        q["lumens"] = round(q["lumens"] * lamp(q), 1)
    for q in m.lights + m.props:
        q["at"][2] = round(q["at"][2] + LIFT, 3)
    return m
