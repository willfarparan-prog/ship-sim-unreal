"""Starlite Hotel, 750 Ocean Drive (1952), between the Boulevard (left) and Wet Willie's (right).

WHAT THE PICTURES SHOW (looked at and measured only; nothing of theirs is used as a texture)
 Google Street View:
  F  pano CIHM0ogKEICAgIC11ry5jAE  @25.7777033,-80.131189   Felix Mizioznikov's sphere, December 2023: square on, overcast
  G3 pano _Vaxv_6llPRKUj363kukUg   @25.7776675,-80.1312483  Google, August 2026, front left: today's look, the best one
  G2 pano V38pmAc7q7yeYN2x2On5Tw   @25.7777742,-80.1312248  Google, August 2026, front right and the north side
  G1 pano eMwdbZcVsosipoVhQCb0ig   @25.777863,-80.1312043   Google, August 2026, from the north
  A1 pano cdIAqaVVKUf_CO2OKIdzvA   @25.7776599,-80.1317812  the alley (Ocean Court), October 2025
  A2 pano qmDUNgFAF_aVE7w5ER_kow   @25.7777525,-80.1317604  the alley, October 2025
 Night: two Tripadvisor pictures of 2026 (square on, and from the left with the Boulevard) and an Instagram
 one ("Early morning at the Starlite Hotel"), seen in Google Images: STARLITE HOTEL and STARLITE pink-white
 neon with a red glow, two long blue tubes and a blue star on the blade, the front washed magenta beside the
 blade and violet on the tower, the shops bright cool white, the terrace deep pink-red, most rooms dark.

 COLOURS TODAY (sunlit, then judged for shade): walls warm white; bands and tower frame turquoise; the tower,
 the panels between the windows and the piers pale lilac tile with aqua joints; the box windows salmon pink,
 the ledge a paler pink; the band under the ledge mauve tile; window frames white; umbrellas golden yellow
 (they were white in 2023), the fifth an old cream one.

HOW IT WAS MEASURED
 F, G3 and G2 were solved together (solve_cam.py) over 154 points: 2.5 px rms of 1491 x 812 views at 45 and
 60 degrees; W from the map's outline (11.91 m) is the only scale. The two Google cameras fell within 1.1 m
 of their map places. Heights from floor to floor are good to 2 or 3 cm; their zero (the sidewalk) was set
 by the terrace's tables and the plinth, +-0.1 m. Ground floor and north side were then read off G3 and G2
 at higher zoom through the solved cameras; the two agree to 0.1 m. "est" = judged.
"""
import deco

# --- Sizes, metres (x from the front's left corner, y into the lot, z from the sidewalk) ---------
W, D = 11.91, 38.82                     # the map's outline (way 380861941)
TOP = 13.18                             # parapet of the left part
RAIL = 0.60                             # the railing on it
H = 14.21                               # top of the tower
TOP_BACK = 13.55                        # parapet behind the front room (G2: 13.6 to 13.7)
TERRACE = 7.8                           # est: the front roof terrace ends here (satellite)
ROOF = 12.70                            # est: roof decks
BAND_X = 1.028                          # left edge of the turquoise bands
WINDOWS = ((1.223, 3.033), (5.085, 6.878))                    # the two windows of a floor, x
BANDS = ((4.008, 5.624), (6.964, 8.606), (9.936, 11.534))     # turquoise bands, foot and top, floors 2 to 4
GLASS = ((4.242, 5.433), (7.185, 8.385), (10.141, 11.325))    # windows between them
PANEL_COLS = ((3.033, 3.75, 4.40, 5.085), (6.878, 7.46, 7.957))
TOWER = dict(x0=7.957, inner=8.295, right=11.61, top=13.897, back=3.82, strip=3.40)   # its turquoise frame; how far it turns the corner
TILE = 0.552                            # the tower's tiles, six across, square (F, G3)
BOX = dict(x0=10.144, x1=12.173, out=0.314, back=1.57, side=(-0.05, 1.38))            # the pink box windows
BOX_Z = ((4.094, 5.542), (6.976, 8.498), (9.900, 11.417))
LEDGE = dict(x0=-0.566, x1=8.280, out=1.225, z0=3.028, z1=3.385)                      # the pink ledge
BLADE = dict(x=8.13, half=0.10, out=0.66, z0=5.46, z1=8.58)                           # STARLITE (G2, G3, F)
# STARLITE HOTEL: each letter's left and right edge as it stands (G3, twice), y of the faces, foot and height
SIGN = dict(y=-1.15, z=3.40, h=0.525, letters=(
    ("S", 0.93, 1.35), ("T", 1.37, 1.78), ("A", 1.80, 2.30), ("R", 2.36, 2.78), ("L", 2.88, 3.22), ("I", 3.28, 3.39), ("T", 3.43, 3.82), ("E", 3.90, 4.29),
    ("H", 4.93, 5.31), ("O", 5.39, 5.87), ("T", 5.93, 6.31), ("E", 6.40, 6.77), ("L", 6.88, 7.24)))
FLOOR = 0.30                            # ground floor and plinth
PLINTH = -1.33                          # its front edge
HEAD = 2.30                             # heads of the shop doors
# ground floor, x: piers, windows, doors (G3 and G2)
GROUND = dict(pier1=(0.0, 0.53), shop=(0.53, 3.85), doors=(1.34, 3.03), pier2=(3.85, 4.46), narrow=(4.46, 5.04), door=(5.10, 5.97), open=(5.97, 6.89),
              leaf=(6.89, 7.67), pier3=(7.67, 8.32), gwin1=(8.32, 9.00), gdoors=(9.00, 10.68), gwin2=(10.68, 11.37), pier4=(11.37, 11.91))
# north side (G2): windows y0, y1, and foot and head above each floor's level; floors at 4.37, 7.30, 10.33
NORTH_FLOORS = (4.37, 7.30, 10.33)
NORTH = [(5.30, 6.08, 0.50, 1.02, None), (6.90, 7.80, 0.25, 1.02, None), (11.92, 13.45, 0.0, 1.03, 13.05), (16.02, 17.75, 0.0, 1.03, 17.35), (20.22, 21.95, 0.0, 1.03, 21.5),
         (25.0, 26.5, 0.0, 1.03, None), (29.2, 30.9, 0.0, 1.03, 30.4), (34.4, 36.1, 0.0, 1.03, 35.6)]      # the last three est
PIPES = (6.55, 14.75)                   # north side downpipes, y (G2)

# --- Solved cameras, in this frame -----------------------------------------------------------------
CAMERAS = dict(
    G3=dict(eye=(4.255, -10.923, 1.684), yaw=0.3231, pitch=0.3469, roll=-0.0008, fov=60, size=(1491, 812)),
    G3_wide=dict(eye=(4.255, -10.923, 1.684), yaw=0.1486, pitch=-0.0371, roll=0.0, fov=75, size=(1491, 812)),
    G2=dict(eye=(15.922, -11.000, 1.683), yaw=-0.5401, pitch=0.3807, roll=0.0009, fov=60, size=(1491, 812)),
    G2_wide=dict(eye=(15.922, -11.000, 1.683), yaw=-0.3307, pitch=-0.0382, roll=0.0, fov=75, size=(1491, 812)),
    F=dict(eye=(4.906, -14.974, 2.483), yaw=0.0473, pitch=0.2425, roll=0.0085, fov=75, size=(1491, 812)))

# --- Colours (August 2026) -----------------------------------------------------------------------------
WALL, TURQ = (249, 246, 239), (150, 220, 215)
LILAC, JOINT = (244, 242, 247), (186, 222, 221)
MAUVE, MJOINT = (212, 194, 218), (150, 206, 204)
PINK, LEDGE_PINK = (243, 178, 158), (246, 206, 192)
FRAME = (240, 241, 239)
YELLOW, CREAM = (250, 216, 130), (242, 234, 210)
WALK, WALK2 = (214, 184, 170), (216, 201, 182)
RED, BLUE, MAGENTA = (255, 62, 84), (36, 92, 255), (255, 40, 150)

# --- Terrace: placed from G3 and G2 (umbrellas crossed from both, 3 to 9 cm apart) -----------------------
UMBRELLAS = [(1.22, -4.98, YELLOW, 2.30), (4.14, -4.95, YELLOW, 2.28), (7.03, -4.75, YELLOW, 2.29), (9.67, -4.90, YELLOW, 2.29), (11.78, -5.18, CREAM, 2.46)]
TABLES = [(0.95, -6.15), (2.45, -6.40), (3.90, -6.45), (5.40, -6.40), (7.95, -6.45), (9.35, -6.40), (11.20, -6.28),
          (1.50, -4.50), (3.33, -3.90), (5.58, -4.45), (8.12, -4.10), (9.62, -5.05), (10.65, -4.25), (12.55, -5.05)]
PALM = (14.13, -5.10, 8.45, (-0.55, -0.33), 3.0)        # foot x, y, height of the crown, lean, frond (G2 x G3 x F, +-0.5 m)

# --- Place in the game ----------------------------------------------------------------------------------
OSM_WAYS = [380861941]
SITE = {"front_south": [-1412.86, -1648.54], "front_north": [-1410.26, -1660.16], "back_hint": [-1430.0, -1656.6]}
FOOTPRINT = [0.0, PLINTH, W, D]
LOT = (-1.25, -8.9, 15.1, D)            # paved: half the gap to the Boulevard, the whole passage to Wet Willie's
SUN = (112.0, 46.0)                     # the panos' morning sun, on the front
NEON_BRIGHTNESS = 9.0
GAME_TINT = {"Fabric": (0.55, 0.50, 0.42)}         # the game lights canvas from behind: without this the gold umbrellas fade to lemon


def lights():
    """16 lights: the big sign's red on the wall over the ledge, the blade's magenta and violet either side and
    its blue in front, the shops' white under the ledge and inside, the pink terrace under the umbrellas."""
    q = deco.Lights()
    b = BLADE
    q.wash(0.2, 7.8, 3.46, (255, 92, 116), 46, out=1.05, reach=11.0)
    q.rect((b["x"] - 0.24, -0.44, 7.0), (-1, 0.40, 0), 0.10, 2.9, MAGENTA, 50, 8.0)
    q.rect((b["x"] + 0.24, -0.44, 7.0), (1, 0.40, 0), 0.10, 2.9, (190, 64, 255), 46, 8.0)
    q.point((b["x"], -0.95, 7.0), BLUE, 9, 3.5)
    for x in (2.2, 6.2):
        q.down(x, -0.62, 2.95, 2.8, 0.7, (236, 226, 255), 50, 5.0)
    q.rect((9.85, -0.75, 3.02), (0, 0.55, -1), 2.8, 0.2, (222, 230, 255), 14, 4.5)
    q.down(2.2, 1.3, 2.28, 2.6, 1.6, (244, 240, 255), 90, 3.6)
    q.down(6.3, 1.2, 2.28, 2.2, 1.2, (255, 226, 196), 70, 3.6)
    q.down(9.85, 0.9, 2.2, 2.2, 0.8, (236, 240, 255), 60, 3.4)
    for x, y, *_ in UMBRELLAS:
        q.point((x - 0.32, y - 0.38, 1.52), (255, 72, 156), 64, 4.6)
    q.point((PALM[0] - 0.3, PALM[1] - 0.5, 2.4), (236, 240, 255), 12, 3.5)
    return q


def props():
    """None: the single-trunked palm with its string of lights is in the model."""
    return []


def build():
    return deco.load(__name__, lights(), props())
