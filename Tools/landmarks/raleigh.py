"""The Raleigh, 1775 Collins Avenue (L. Murray Dixon, 1940), on the corner of 18th Street.

WHICH RALEIGH
 The hotel has been shut since 2017 and is now a gutted shell behind a fence, waiting to reopen as the Rosewood.
 The model is the working hotel as it was from 2014 to 2017: today's fence, boarded windows and builders' chute are
 left out. Its sizes come from the bare shell, which shows every edge.

WHAT THE PICTURES SHOW (looked at and measured only; nothing of theirs is used as a texture)
 Google Street View, July 2022 (the shell):
  J  pano MEvwvQXKka7T8JA_YQdccA  @25.7938811,-80.1294295   the corner of Collins Avenue
  N  pano yVRAi7-3qZkSVP9NIfYpaQ  @25.7939304,-80.1290313   18th Street, before the side door
  the back from 18th Street: k1H4Hh2_-5agXlZNV5P6mA  @25.7939579,-80.1286363
 February 2021: K  pano ceIgN3nRz1hJ10gVFl9O0w  @25.7939073,-80.129403   the corner, for the "R"
 April 2015 (the open hotel): 0u_vRpJFLudUqj6UYvQeiw at the corner, 23PWtDlyd6KpJ3cQXW3uhQ on 18th Street.
 Hotel and press pictures in Google Images: the whole front from above the palms (L, with the crown), the entrance
 straight on, the pool from straight above, from the roof and from its far end, the front by night.
 Satellite: the roof from above (the crown's depths, the low ground floor behind).

HOW IT WAS MEASURED
 J, N, K and L were solved together over 298 points (3.3 px rms; 2.0 px for the walls alone, of 1080 x 932 views at 25
 to 60 degrees). Google's own camera spacing makes the front 27.35 m; the map's outline, traced off a leaning roof, is
 4 per cent larger. Heights +-0.2 m; their zero is the sidewalk. The crown: L and the "R" from K agree to 0.2 m once
 the setbacks are taken from the satellite. The pool is the map's outline. Estimates ("est"): the porch's depth, the
 terrace's height, the back and south sides' windows, the garden's layout, what the "R" glows at night.
"""
import deco

# --- Sizes, metres (x from the front's left corner at 18th Street, y into the lot, z from the sidewalk) ---
W, D, H = 27.35, 36.75, 39.1
R = 3.5                                  # the rounded corner
YB, BO = 6.15, 0.11                      # how far back along 18th Street the bay runs; how far it stands out of the side wall
XP = (7.13, 8.48, 11.05, 12.38)          # the pylon: its left strip, the recess, its right strip
XS = 23.13                               # where the right-hand section starts
PE, PP = 0.34, 0.28                      # how far that section and the pylon stand proud
RECESS = 0.30                            # the recess behind the wall
COLS = ((12.84, 14.77), (16.70, 18.63), (20.58, 22.51))
COL_D = (24.30, 26.16)
BAYW = (4.64, 6.64)                      # the bay's flat window
BAND = (5.83, 4.50)                      # its ribbon: from y on the side round to x on the front
HEADS = (9.36, 12.42, 15.47, 18.53, 21.59, 25.35)     # the six upper storeys' window heads
GH, GB = 1.79, 1.58                      # head to sill: the walls', the bay's
ZM, ZD, ZB, ZS = 27.87, 27.03, 27.25, 27.0            # tops: the main wall, the right section, the bay, the 18th Street side
ZP, ZLINE, HP = 30.05, 29.62, 26.19      # the pylon's top, the line below it, its top window's head
JOINT = 1.572                            # the stone courses
FINS = ((9.19, 9.38), (10.14, 10.33))
LOGGIA = (23.56, 25.35)
OPEN = (23.76, 25.35)                    # the corner terrace's long opening in the top storey
GHEAD = 5.73                             # the ground floor's window heads
FL = 1.35                                # est: the lobby's and the terrace's floor (from the side door's steps)
# 18th Street's side: y of the columns, of the portholes, of the ground floor's windows
SIDE = ((9.68, 11.54), (13.47, 14.47), (15.51, 17.40), (19.23, 21.11), (22.16, 23.18), (25.07, 26.97))
SIDE_WIDE, GWIDE = (31.60, 36.07), 2.38
PORTS, PORT_R, PORT_Z = (7.69, 29.25), 0.50, -0.70    # (centres, below the heads)
GSIDE = ((9.68, 11.50), (12.58, 14.42), (15.47, 17.32), (19.19, 21.01), (22.17, 24.01), (24.99, 26.86), (28.30, 30.17), (32.84, 34.68))
SDOOR = dict(y=(6.42, 9.01), top=5.78, hole=(6.89, 8.47), head=5.03)
# the crown (setbacks off the satellite)
YH = 3.3
PH = ((12.2, 20.0, 34.6, 12.7), (12.2, 23.6, 31.2, 15.2), (12.2, 26.5, 29.2, 15.55))     # x0, x1, top, back
PHW = ((12.97, 14.80), (16.84, 18.68))
PHZ = (30.84, 32.69)
TOWER = dict(x=(6.85, 12.35), y=(7.1, 12.2), cap=37.45, slab=38.35, head=(6.85, 8.63, 39.05), panel=(8.33, 10.95))
RLET = dict(x=(9.17, 10.36), z=(33.02, 36.78), bowl=10.16, join=35.25)
NBOX = dict(x=(4.9, 11.9), y=(7.3, 28.2), top=33.2)
YU, XW = 15.6, 11.9                      # the front block's back, the wing's south wall
# the entrance
SUR = dict(x=(11.80, 23.13), hole=(12.68, 22.25), top=7.42, head=6.15, d=0.42)
CAN = dict(x=(12.05, 22.90), z=(6.20, 6.50), y=-2.35)
NAME = dict(the=(14.25, 15.75), name=(16.45, 20.60), z=6.52, h=0.66)
TY = -4.6                                # est: the terrace's edge (the map's porch)
STEPS = (14.9, 20.3)

# --- Solved cameras, in this frame ------------------------------------------------------------------
_v = dict(size=(1080, 932))
_j, _n, _k = (-8.175, -28.245, 2.390), (-12.048, 11.897, 2.881), (-9.791, -25.125, 2.272)
CAMERAS = dict(
    F1=dict(eye=_k, yaw=0.39261, pitch=0.54379, roll=0.01087, fov=25, **_v),
    P1=dict(eye=_j, yaw=0.44099, pitch=0.34986, roll=0.00236, fov=50, **_v),
    P2=dict(eye=_j, yaw=0.28421, pitch=0.48983, roll=0.00234, fov=25, **_v),
    P4=dict(eye=_j, yaw=0.66807, pitch=0.40170, roll=0.00254, fov=25, **_v),
    N1=dict(eye=_n, yaw=1.59772, pitch=0.39552, roll=0.00084, fov=60, **_v),
    N2=dict(eye=_n, yaw=0.89647, pitch=0.39331, roll=-0.00740, fov=45, **_v),
    N3=dict(eye=_n, yaw=2.21125, pitch=0.39298, roll=0.00786, fov=45, **_v))

# --- Colours (April 2015 and the hotel's pictures, judged against white frames in the same light) -----------
WALL = (236, 231, 222)
PANELS = (240, 239, 234)
KEY = (214, 190, 174)                    # the pink keystone
FRAME = (243, 243, 240)
DARK = (42, 38, 36)                      # the entrance's frames
NAVY = (34, 48, 92)
RED = (122, 44, 36)                      # the "R"
WHITE = (240, 239, 234)
BLACK = (30, 30, 32)
ROSE = (212, 172, 162)                   # the sidewalks
STEP = (214, 208, 196)
DECK = (214, 205, 188)
ASPHALT = (74, 73, 73)
BLUE = (96, 140, 250)                    # the name's tubes

# --- The pool: the map's outline, every other point dropped where it is straight ------------------------------
POOL = [(14.46, 89.37), (16.37, 89.32), (17.61, 88.99), (17.61, 88.23), (18.82, 88.11), (19.58, 87.73), (19.33, 86.10), (19.59, 84.50), (20.40, 83.70), (21.00, 83.53), (22.76, 83.55), (23.26, 83.22), (23.62, 82.46),
        (23.60, 81.77), (23.27, 81.25), (22.86, 80.88), (22.32, 80.78), (21.81, 80.86), (21.19, 81.22), (20.84, 80.75), (20.73, 80.12), (20.79, 79.33), (20.99, 78.75), (22.09, 77.60), (22.43, 76.78), (22.70, 75.38),
        (22.50, 74.12), (23.31, 73.54), (23.72, 72.20), (24.72, 72.61), (25.26, 70.69), (25.50, 68.36), (25.35, 67.11), (24.44, 64.46), (23.27, 64.90), (23.01, 62.66), (22.73, 60.91), (22.34, 60.09), (21.37, 59.25),
        (20.91, 58.73), (20.68, 58.11), (20.65, 57.41), (21.09, 56.33), (21.44, 56.63), (21.94, 56.82), (22.53, 56.89), (23.33, 56.57), (23.72, 56.01), (23.84, 55.61), (23.67, 54.81), (23.29, 54.37), (22.44, 54.00),
        (21.70, 53.94), (19.45, 54.31), (18.63, 54.35), (17.26, 54.20), (15.04, 54.13), (13.58, 54.19), (12.18, 54.39), (11.31, 54.97), (10.69, 55.09), (9.86, 54.98), (8.60, 54.27), (8.08, 53.94), (7.44, 53.89),
        (6.91, 54.13), (6.54, 54.53), (6.30, 55.00), (6.29, 55.62), (6.70, 56.60), (7.38, 56.98), (7.80, 56.99), (8.27, 56.89), (8.94, 56.35), (9.19, 56.60), (9.44, 57.60), (9.09, 58.81), (8.17, 59.73), (7.75, 60.32),
        (7.46, 61.11), (7.17, 63.05), (6.87, 64.47), (6.54, 65.13), (6.17, 65.55), (5.31, 65.24), (4.84, 67.52), (4.76, 68.79), (4.86, 70.51), (5.14, 71.58), (5.75, 73.34), (6.98, 72.73), (7.81, 73.47), (8.03, 74.14),
        (8.11, 74.94), (7.95, 75.58), (7.57, 75.85), (7.82, 76.78), (8.58, 77.86), (9.38, 78.57), (9.77, 79.88), (9.70, 80.56), (9.27, 81.26), (8.50, 80.74), (7.95, 80.61), (7.41, 80.81), (6.89, 81.13), (6.61, 81.60),
        (6.59, 82.07), (6.71, 82.60), (7.13, 83.15), (7.67, 83.50), (9.39, 83.44), (10.02, 83.46), (10.35, 83.90), (11.10, 85.99), (10.72, 87.58), (10.70, 87.93), (10.90, 88.19), (12.49, 88.20), (12.53, 88.65), (13.64, 89.24)]
POOL_X = 15.1                            # its middle line
DEEP = ((81.1, 4.69), (79.7, 4.27), (77.9, 4.41), (76.1, 4.98), (74.7, 5.12), (74.0, 4.69), (72.5, 5.69), (70.7, 6.54), (68.9, 6.83), (66.7, 6.68), (64.9, 5.97), (63.5, 4.98), (62.4, 5.55), (61.0, 5.40),
        (59.5, 4.69), (57.7, 4.27), (55.9, 4.69))    # the deep basin inside it: y, half its width
DATES = [(8.6, 86.0, 1.12), (21.8, 86.0, 1.08), (3.3, 74.5, 1.15), (26.9, 74.5, 1.10), (3.0, 62.0, 1.10), (27.0, 62.0, 1.15), (11.1, 51.6, 1.08), (18.9, 51.6, 1.12)]
BLOCK = dict(x=(14.2, 16.0), y=(81.7, 86.9))         # the white diving block
BATH = (4.45, 93.9, 3.55)                # the round bath house

# --- Place in the game -----------------------------------------------------------------------------------
OSM_WAYS = [263592316, 566148653, 566148654, 435576057, 435729332, 435807524]
# left corner as one faces it from Collins: the north one, at 18th Street (where the rounded corner's two walls would meet)
SITE = {"front_south": [-1166.336, -3443.311], "front_north": [-1165.909, -3415.964], "back_hint": [-1148.0, -3430.0]}
FOOTPRINT = None
FOOTPRINTS = [[0.0, 0.0, W, 26.0], [0.0, 26.0, 14.2, D], [9.4, -4.4, W, 0.0]]
LOT = (-7.7, -33.6, 30.9, 127.6)         # from 18th Street's kerb to 0.2 short of the Richmond, back to the beach walk
SUN = (246.0, 38.0)                      # afternoon: Collins Avenue's front looks west
NEON_BRIGHTNESS = 10.0


def _stucco(c):
    """The game's warm sun turns pale stucco tan: lift its green and blue (as national.py)."""
    c = c.copy()
    hi, lo = c.max(1), c.min(1)
    c[(lo > 0.68 * hi) & (hi > 0.45)] *= (1.02, 1.06, 1.12)
    return c.clip(0, 0.95)


def _stone(c):
    """The rose walks and the pale decks go to cream and white in the game's sun."""
    c = c.copy()
    hi, lo = c.max(1), c.min(1)
    rose = (c[:, 0] == hi) & (c[:, 1] < 0.72 * hi) & (hi > 0.40)
    key = ~rose & (c[:, 0] == hi) & (c[:, 1] < 0.85 * hi) & (hi > 0.40)          # (the entrance's pink keystone went brown)
    pale = ~rose & ~key & (lo > 0.45 * hi) & (hi > 0.40)
    c[rose] *= (0.74, 0.73, 0.78)
    c[key] *= (0.92, 0.90, 0.95)
    c[pale] *= 0.62
    return c


GAME_TINT = {"Stucco": _stucco, "Stone": _stone}


def lights():
    """16: cool floods up the corner, the front, the side; the "R"; the porch, its name, the two terraces; the side
    door; the garden's palms; the pool and its garden."""
    q = deco.Lights()
    cool, warm = (222, 234, 255), (255, 212, 158)
    q.rect((-2.3, -2.3, 1.25), (0.50, 0.62, 2.6), 2.4, 0.4, cool, 100, 34.0)
    q.rect((9.75, -1.9, 5.25), (0, 0.17, 1), 3.6, 0.25, cool, 62, 34.0)
    q.rect((17.5, -2.1, 7.6), (0, 0.24, 1), 9.0, 0.25, cool, 74, 30.0)
    q.rect((25.2, -1.9, 5.25), (0, 0.15, 1), 2.8, 0.25, cool, 46, 32.0)
    for y in (12.6, 27.0):
        q.rect((-1.75, y, 1.15), (0.16, 0, 1), 0.3, 6.0, cool, 70, 32.0)
    q.rect((9.65, 4.6, 31.0), (0, 0.50, 1), 2.6, 0.2, (255, 214, 206), 6, 9.0)
    q.down(17.5, -1.35, 6.10, 8.0, 1.2, warm, 130, 8.0)
    q.rect((17.5, -3.1, 6.85), (0, 1, 0.10), 6.4, 0.12, (210, 224, 255), 11, 4.5)
    q.down(9.6, -2.6, 4.0, 2.6, 1.6, warm, 55, 6.5)
    q.down(25.2, -2.6, 4.0, 2.6, 1.6, warm, 55, 6.5)
    q.point((-0.9, 7.7, 4.4), warm, 45, 6.0)
    q.rect((2.6, -18.2, 1.0), (0.05, 0.10, 1), 3.0, 0.5, (255, 226, 190), 15, 11.0)
    q.rect((15.5, -22.2, 1.0), (0, -0.10, 1), 9.0, 0.5, (255, 226, 190), 24, 11.0)
    q.point((POOL_X, 70.0, 5.5), (120, 214, 246), 1000, 26.0)                     # (from above: water lit from below shows nothing in the game)
    q.point((POOL_X, 45.5, 3.4), warm, 130, 14.0)
    return q


# the garden's coconut palms: the game's own, in pairs (x, y, scale)
COCOS = [(0.3, -14.6, 1.25), (5.9, -23.1, 1.50), (11.4, -23.9, 1.40), (16.6, -24.8, 1.50), (23.2, -21.9, 1.45), (23.0, -14.2, 1.30), (29.9, -23.0, 1.45), (30.0, -12.5, 1.55), (29.9, -4.2, 1.40),
         (29.6, 33.0, 1.7), (17.6, 33.4, 1.5), (24.0, 39.6, 1.8), (5.2, 42.6, 1.7), (12.6, 42.0, 1.5), (29.5, 47.0, 1.7), (29.7, 54.5, 1.6), (29.8, 68.6, 1.6), (29.7, 81.2, 1.7), (0.4, 47.8, 1.6), (0.2, 68.0, 1.5), (0.3, 81.0, 1.6),
         (11.2, 99.5, 1.8), (20.2, 98.0, 1.9), (9.0, 107.0, 2.0), (21.6, 107.6, 1.9), (4.2, 103.6, 1.8), (6.4, 115.4, 2.0), (21.8, 117.0, 2.0), (12.0, 122.6, 1.9), (2.6, 122.0, 1.9)]


def props():
    """The date palms round the pool, the garden's coconuts (the street's tall ones are in the model)."""
    out = [deco.palm(x, y, round(1.25 * k, 3), 53 * i % 360, 0.40, date=True) for i, (x, y, k) in enumerate(DATES)]
    return out + [deco.palm(x, y, k, 71 * i % 360, 0.10) for i, (x, y, k) in enumerate(COCOS)]


def build():
    return deco.load(__name__, lights(), props())
