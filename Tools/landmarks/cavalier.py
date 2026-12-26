"""Cavalier Hotel, 1320 Ocean Drive, Miami Beach (Roy F. France, 1936).

WHAT THE PICTURES SHOW (looked at and measured only; nothing of theirs is used as a texture)
 Google Street View:
  A  pano 4wMnpApVhKUQFsjaEJqtqA  @25.7843669,-80.1298987  August 2026, before the right half of the front: today's look
  N  pano 0iarrXgEqIodDNk08msKNQ  @25.7844743,-80.1298816  August 2026, north of it: the north side
  F  sphere by Felix Mizioznikov  @25.7843427,-80.1298815  December 2023, square on
  B, C  Ocean Court (the alley), August 2026: the back
 Night: the hotel's own picture (two white floods low on the centre bay, two aqua ones at the outer corners,
 gold light under the awnings, in the doors and over the tables, windows half of them dark); Alamy's of
 29 June 2021 has all four floods blue. So the night look is matched, not guessed.

 FRONT: a white centre bay stands a hand proud between two gold strips; three columns of windows with
 fluted piers between them, carved and painted panels under each window (teal, coral red, gold, cream);
 CAVALIER in gold letters in a sunk grey-blue panel. Side bays lavender-white with a pale sunk panel,
 one window a floor in a stepped white surround, a strip of teal leaves between red lines, a coping of
 small rounded gold blocks that turns the north corner and stops. Navy awnings, a white awning case on
 arms before them, four black floodlights on curved arms, two globe sconces, a brass plaque, a dado
 of black-pocked coral stone. Pale grey doors with gold seahorses, rattan chairs behind the side
 lights. A low terrace with a black railing; marble tables, black and cane chairs, two taupe
 cantilever umbrellas and three white ones, a gold-framed menu, a dark host stand, black fans.
 A coconut palm by the kerb, 1.3 m past the front's right end but in the hotel's own grey paving.
 NOT MODELLED, not the hotel's: the big ficus to the right (it grows in the Netherland's bed), the sea
 grape to the left (in the Cardozo's model).

HOW IT WAS MEASURED
 One camera a panorama (A, N, F) solved together over 12 views and 234 points (numpy least squares),
 scaled by the map's front width: rms 3.1 px of 1491 x 812 views, worst 11 px (the top step, an awning
 corner). The alley cameras B and C: rms 4.5 px over 72 points; heights there +-0.1 m.
 z = 0 is the sidewalk at the foot of the terrace. "est" = judged, not solved.
"""
import deco

# --- Sizes, metres (x from the front's left corner, y into the lot, z from the sidewalk) ----------------
W, D = 12.41, 38.19                     # the map's outline (way 255402236)
H = 13.03                               # top of the centre bay
BAY, BAY_OUT = (3.19, 9.22), 0.16       # centre bay, how far it stands out
STRIP_W, STRIP_OUT, STRIP_TOP = 0.16, 0.08, 12.74                               # gold strips beside it
SIDE_TOP, COPING = 12.18, (12.21, 12.435)                                       # side bays, their gold blocks
BLOCK, COPING_NORTH = 0.148, 2.32       # pitch of the blocks; where they stop along the north wall
CORNER, SET_BACK = 0.14, 0.025          # white strip at each outer corner, behind the face
PALE = ((0.78, 2.66), (9.81, 11.68))    # the sunk pale panels, up to the 3rd-floor lintel
SUNK = 0.018                            # est
SIDE_WIN = (1.735, 10.68)               # window centres; leaf strips at 1.735 and 10.70
FLOOR2, FLOOR3 = (5.68, 7.40), (8.80, 10.44)                                    # side windows: foot, head of the opening
COLUMNS = ((4.333, 5.219), (5.739, 6.637), (7.161, 8.042))                      # centre window columns
MID2, MID3 = (5.70, 7.385), (8.78, 10.50)
UPPER, LOWER = (7.39, 8.73), (3.60, 5.62)                                       # carved panels
NAME = (4.31, 8.04, 11.45, 12.05)       # the sunk panel; letters 0.475 high
LEDGE = (3.46, 3.55)
AWNINGS = ((0.56, 2.94), (4.09, 8.35), (9.49, 11.92))                           # top 3.55, 1.59 out, valance foot 2.89
CASE = (0.03, 12.75, -1.96, 2.82)       # white awning case: x0, x1, y, z
FLOODS = (0.45, 3.70, 8.74, 11.955)     # z 3.82
SCONCES = (3.74, 8.66)
DOORS = (4.27, 8.085, 0.45, 3.10)       # opening; the glass stands 0.31 in; head est (behind the awning)
SHOP = ((0.80, 2.65), (9.79, 11.64), 0.50, 3.10)
DADO = 1.20
TERRACE = dict(z=0.29, y=-1.50, steps=(5.10, 7.30), landing=-1.17, tread=(-1.55, 0.14), sill=0.45)
RAIL = 1.26
ROOF = 11.5                             # est
POLE = (6.0, 0.55, 16.2)                # flagpole (A x F)
PALM = (13.75, -5.39, 7.7, (-0.27, -0.28))                                      # foot, crown, lean (A x N)
# The back (alley cameras): paired windows, bathroom windows, rows (foot, head)
BACK_PAIRS, BACK_SMALL = ((1.055, 2.755), (9.70, 11.37)), ((3.82, 4.47), (7.80, 8.46))
BACK_ROWS = ((2.46, 4.07), (5.59, 7.21), (8.76, 10.36))
BACK_FROSTED, BACK_DOOR = (0.98, 2.78, 0.0, 1.26), (6.41, 7.16, -0.10, 1.94)
STAIR = (4.96, 7.38, 14.7)              # stair tower over the back wall
# The north wall's top row (N), y; the rows below it, and all of the south wall, are estimates
NORTH = ((0.48, 1.38, 1), (3.86, 4.66, 1), (5.27, 6.40, 1), (8.90, 10.52, 2), (12.24, 12.68, 0), (13.91, 15.19, 2), (17.05, 18.32, 2), (20.2, 20.65, 0),
         (22.2, 23.8, 2), (26.6, 28.1, 2), (30.0, 30.45, 0), (31.7, 33.2, 2), (35.3, 36.8, 2))
VENTS = (0.73, 4.1, 9.4, 14.8, 17.9, 23.0, 26.1)
DOWNPIPE = 8.69

# --- Solved cameras, in this frame -----------------------------------------------------------------------
CAMERAS = dict(
    A=dict(eye=(9.591, -10.885, 1.910), yaw=-0.0044, pitch=0.3369, roll=-0.0041, fov=75, size=(1491, 812)),
    A_doors=dict(eye=(9.591, -10.885, 1.910), yaw=-0.1076, pitch=-0.0474, roll=-0.0026, fov=30, size=(1491, 812)),
    A_top=dict(eye=(9.591, -10.885, 1.910), yaw=-0.1095, pitch=0.5984, roll=-0.0031, fov=30, size=(1491, 812)),
    F=dict(eye=(6.645, -12.918, 2.726), yaw=0.0206, pitch=0.3947, roll=0.0090, fov=40, size=(1491, 812)),
    F_wide=dict(eye=(6.645, -12.918, 2.726), yaw=0.0536, pitch=0.1850, roll=0.0089, fov=90, size=(1491, 812)),
    N=dict(eye=(21.672, -10.831, 1.863), yaw=-0.4916, pitch=0.2070, roll=-0.0045, fov=80, size=(1491, 812)))

# --- Colours (August 2026, judged against the white wall in the same light) ------------------------------
WHITE, LAVENDER, PALE_WALL = (244, 243, 238), (218, 218, 224), (232, 240, 240)
JAMB, FLUTE, STRIP, BLOCKS, JOINT = (250, 249, 246), (228, 238, 240), (219, 190, 144), (238, 202, 154), (248, 236, 214)
NAME_GROUND, LETTER = (208, 218, 228), (208, 178, 128)
RED, TEAL, TEAL_DEEP, GOLD, CREAM, LILAC = (194, 98, 84), (150, 180, 184), (124, 164, 164), (216, 188, 142), (240, 216, 190), (208, 212, 228)
FRAME, DOOR = (238, 239, 238), (214, 215, 214)
NAVY, TAUPE, CORAL = (46, 56, 70), (218, 210, 196), (226, 219, 204)
WALK, KERB = (198, 187, 175), (222, 176, 52)
AQUA, FLOOD, GOLDEN = (70, 200, 255), (255, 250, 240), (255, 186, 92)

# --- Place in the game --------------------------------------------------------------------------------------
OSM_WAYS = [255402236]
SITE = {"front_south": [-1267.73, -2385.07], "front_north": [-1265.77, -2397.32], "back_hint": [-1285.0, -2394.0]}
FOOTPRINT = [0.0, -1.55, W, D]
WALKS = (-1.1, 14.4)                    # paved: from the Cardozo's paving to the Netherland's rose one
LOT = (WALKS[0], -8.7, WALKS[1], D + 0.3)
SUN = (112.0, 46.0)
NEON_BRIGHTNESS = 6.0


def lights():
    """15 lights: the four floods, their spill over the whole front (which also lights the name), gold light
    under the awnings and over the tables, the sconces, the back door."""
    q = deco.Lights()
    for x, s in ((FLOODS[1], 1), (FLOODS[2], -1)):
        q.rect((x, -BAY_OUT - 0.45, 3.92), (0.14 * s, 0.28, 1), 0.30, 0.14, FLOOD, 24, 9.0)         # (62, and 150 below, bleached the panels in the game)
    for x, s in ((FLOODS[0], 1), (FLOODS[3], -1)):
        q.rect((x, -0.42, 3.92), (0.04 * s, 0.30, 1), 0.30, 0.14, AQUA, 26, 7.0)
    q.rect((6.2, -2.3, 3.95), (0, 0.42, 1), 7.0, 0.30, FLOOD, 62, 12.0)
    q.rect((6.2, -1.75, 13.5), (0, 0.67, -0.74), 3.6, 0.20, FLOOD, 26, 6.0)               # (keeps the name readable; est.)
    q.down(1.73, -0.85, 3.02, 1.8, 0.9, GOLDEN, 22, 5.0)
    q.down(6.2, -0.95, 3.02, 3.6, 0.9, GOLDEN, 40, 6.0)
    q.down(10.7, -0.85, 3.02, 1.8, 0.9, GOLDEN, 22, 5.0)
    for x in SCONCES:
        q.point((x, -BAY_OUT - 0.22, 2.68), deco.WARM, 7, 3.0)
    for x in (1.6, 6.2, 10.8):
        q.down(x, -2.6, 2.74, 2.4, 0.3, GOLDEN, 34, 6.0)
    q.point((6.8, D + 0.5, 2.6), deco.WARM, 30, 6.0)
    return q


def props():
    """None: the palm is single-trunked and stands where the real one does, so it is in the model."""
    return []


def build():
    return deco.load(__name__, lights(), props())
