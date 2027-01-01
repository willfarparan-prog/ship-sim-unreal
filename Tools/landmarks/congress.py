"""Congress Hotel, 1036 Ocean Drive, between the Clevelander's annex (left) and 1052 (right). Its ground floor is
the Surf Style shop.

WHAT THE PICTURES SHOW (looked at and measured only; nothing of theirs is used as a texture)
 Google Street View, August 2026 (today's look; the front still says CONGRESS and HOTEL):
  M  pano Onyp7D2cRFY6uSWDsYlESw  @25.781105,-80.1305046    before the right wing
  S  pano 5lBxz78giovhRtP7LUqQGg  @25.7810002,-80.1305274   before the left neighbour
  N  pano aJw3zDhzRIJDJkYaob0Fhg  @25.7811961,-80.1304844   before 1052, with the north side
 and July 2022, the alley (Ocean Court): A pano 46rP96uP5Fh54XCw9B7mFA  @25.7811187,-80.1310269.
 Night, seen in Google Images: the Miami in Focus gallery's picture, a Facebook photo "Congress Hotel 1036 Ocean
 Drive", Metroscap's black and white print (square on). No neon: the letters are dark slate and unlit, and stand
 black against the bay, which two small floods on the canopy wash blue to violet, strongest low; wings dim; the
 shop, the door and the lamps under the ledges warm white; a few rooms lit.

HOW IT WAS MEASURED
 M, S and N were solved together over 51 points: 2.01 px rms of 1491 x 812 views at 30 degrees. Google's own camera
 spacing gives a front of 12.39 m, the map 12.06 m; 40 ft (12.19 m), as at the Boulevard, lies between and is used.
 Heights +-5 cm; their zero is the sidewalk at the porch. The canopy's curve from its letters, crossed to 1 cm.
 Sides behind the first 7 m, the back (one unsolved alley view) and the roof (satellite) are estimates: "est".
"""
import deco

# --- Sizes, metres (x from the front's left corner, y into the lot, z from the sidewalk) ---------
W, D = 12.19, 38.21                     # 40 ft (see above); depth from the map's outline
TOP = 11.97                             # the wings' parapet
H = 13.31                               # the cap behind the fin
ROOF = 11.10                            # est: roof deck
FL = 0.27                               # porch and ground floor
MID = 6.155                             # the bay's middle (6 cm right of the front's)
BAY_OUT = 0.14                          # how far the bay stands out
BAY = ((3.437, 3.612, 12.00), (3.612, 4.090, 12.29), (4.090, 5.525, 12.61), (6.785, 8.185, 12.61), (8.185, 8.645, 12.29), (8.645, 8.821, 12.00))    # its steps
CAP = ((5.525, 5.620, 12.86), (5.620, 5.695, 13.17), (5.695, 6.615, 13.31), (6.615, 6.690, 13.17), (6.690, 6.785, 12.86))
FIN = dict(prow=(MID, -0.822), left=(5.525, -BAY_OUT), right=(6.785, -BAY_OUT), top=12.65, back=12.58)
WORD = dict(z0=4.93, pitch=0.978, h=0.525, s=(0.24, 0.67), d=(0.03, 0.075))                        # CONGRESS: lowest letter's foot, on faces 0.927 wide
WING_Z = ((5.55, 6.90), (8.565, 9.98))                                      # corner windows, floors 2 and 3
SHOP_Z = (0.93, 2.46, 3.42)              # shop windows: sill, transom, head
WING_X = (2.62, 9.614)                    # where the left ones end and the right ones begin; they turn the corner
SIDE = 1.60                              # and end here on the sides
BAY_WIN = ((4.631, 5.537), (6.776, 7.689))
BAY_Z = ((5.51, 6.83), (8.52, 9.87))
LEDGES = (3.465, 6.90, 9.98)              # undersides; 0.13 thick
LEDGE = dict(out=0.54, side=0.60, back=2.33, left=3.53, right=8.80, thick=0.13)
CANOPY = dict(r=3.73, front=-1.50, x0=3.60, x1=8.72, z0=3.15, z1=4.13)       # HOTEL's bowed fascia
HOTEL = (("H", 4.209, 4.750), ("O", 5.035, 5.790), ("T", 5.958, 6.569), ("E", 6.953, 7.430), ("L", 7.819, 8.245))                                        # letter, left and right edge
HOTEL_Z = (3.28, 4.045)
DOOR = dict(recess=(5.225, 7.105), open=(5.30, 7.04), y=0.09, head=2.41, sign=(2.51, 3.13))
RELIEF = ((3.662, 5.066), (7.271, 8.700))
RELIEF_Z = (0.29, 2.835)
PORCH = -1.30
STEP = (5.35, 6.97, -1.21, -1.40)
RAIL_L = (-1.22, (0.12, 0.45, 1.70, 2.03, 3.27, 3.60, 4.83, 5.15))
RAIL_R = (-1.10, (7.08, 7.39, 8.67, 9.00, 10.26, 10.58, 11.80, 12.11))
NORTH_DOOR = (2.85, 3.96, 0.40, 2.44, 3.41)
NORTH = [(5.80, 6.70, 4.75, 6.20), (5.80, 6.70, 7.80, 9.25)]                # y0, y1, z0, z1 (N)

# --- Solved cameras, in this frame -----------------------------------------------------------------
_v = dict(size=(1491, 812))
CAMERAS = dict(
    MO=dict(eye=(11.272, -10.391, 1.791), yaw=0.0067, pitch=0.2631, roll=-0.0039, fov=90, **_v),
    SO=dict(eye=(-0.363, -10.559, 1.746), yaw=0.2293, pitch=0.2053, roll=-0.0045, fov=75, **_v),
    NO=dict(eye=(21.422, -10.526, 1.803), yaw=-0.5439, pitch=0.2101, roll=-0.0010, fov=75, **_v),
    M252=dict(eye=(11.272, -10.391, 1.791), yaw=-0.5161, pitch=0.0342, roll=-0.0039, fov=30, **_v),
    M277=dict(eye=(11.272, -10.391, 1.791), yaw=-0.0814, pitch=0.4373, roll=-0.0042, fov=30, **_v),
    M266=dict(eye=(11.272, -10.391, 1.791), yaw=-0.2751, pitch=0.7333, roll=-0.0053, fov=15, **_v),
    M275=dict(eye=(11.272, -10.391, 1.791), yaw=-0.1145, pitch=0.0009, roll=-0.0039, fov=30, **_v),
    S305=dict(eye=(-0.363, -10.559, 1.746), yaw=0.4046, pitch=0.0316, roll=-0.0051, fov=30, **_v),
    S305u=dict(eye=(-0.363, -10.559, 1.746), yaw=0.4027, pitch=0.3807, roll=-0.0054, fov=30, **_v),
    S306=dict(eye=(-0.363, -10.559, 1.746), yaw=0.4223, pitch=-0.0206, roll=-0.0051, fov=15, **_v),
    N234u=dict(eye=(21.422, -10.526, 1.803), yaw=-0.8234, pitch=0.4018, roll=-0.0013, fov=30, **_v),
    N234=dict(eye=(21.422, -10.526, 1.803), yaw=-0.8230, pitch=0.0527, roll=-0.0012, fov=30, **_v))

# --- Colours (August 2026: read off sunlit and shaded parts, then judged) -------------------------------
WALL = (246, 246, 244)
STRIPE = (132, 172, 232)                # the ledges' edges
PALE = (186, 218, 236)                  # grooves, bands, waves
CAST = (166, 206, 232)                  # the relief panels' blue
PINK = (244, 210, 206)
LETTER, LETTER_SIDE = (66, 72, 84), (84, 90, 98)
FRAME = (226, 228, 226)
METAL = (196, 197, 190)                 # the doors
SIGN = (170, 166, 172)
WALK = (248, 212, 190)
COPING = (128, 98, 80)
KERB = (238, 182, 84)
TILE = (222, 200, 168)
FLOOD = (92, 104, 255)

# --- The street (crossed from M, S and N) ---------------------------------------------------------------
PALMS = [(-0.90, -4.95, 5.20, (0.12, 0.10), 2.7), (13.80, -4.92, 7.90, (0.10, 0.05), 2.9)]             # foot x, y, crown height, lean, frond

# --- Place in the game ----------------------------------------------------------------------------------
OSM_WAYS = [380875534]
SITE = {"front_south": [-1334.334, -2022.557], "front_north": [-1331.676, -2034.453], "back_hint": [-1355.6, -2032.3]}      # the map's front, 6 cm longer each way
FOOTPRINT = [0.0, PORCH, W, D]
LOT = (-1.95, -8.9, 14.55, D)           # up to the two neighbours' walls (-2.1 and 14.7)
SUN = (112.0, 46.0)
NEON_BRIGHTNESS = 9.0


def _game(blue, red, pale=(0.76, 0.86, 0.95)):
    """The game's sun washes strong colours out: deepen the ledges' blue, the shop's reds and the signs."""
    def tint(c):
        c, hi, lo = c.copy(), c.max(1), c.min(1)
        b = (c[:, 2] == hi) & (lo < 0.42 * hi) & (hi > 0.25)
        r = (c[:, 0] == hi) & (c[:, 1] < 0.42 * hi) & (c[:, 2] < 0.42 * hi)
        c[b] *= blue
        c[(c[:, 2] == hi) & ~b & (lo < 0.62 * hi) & (hi > 0.3)] *= pale
        c[r] *= red
        return c
    return tint


def _paving(c):
    """The rose walk bleaches to cream in the game's sun: deeper
    (the tiles, the kerb and the steps stay)."""
    c, hi = c.copy(), c.max(1)
    c[(c[:, 0] == hi) & (c[:, 1] < 0.76 * hi) & (c[:, 2] > 0.27 * hi)] *= (0.64, 0.55, 0.57)
    return c


GAME_TINT = {"Stucco": _game((0.55, 0.68, 0.88), (1, 1, 1)), "Enamel": _game((0.62, 0.72, 0.90), (0.62, 0.32, 0.36)), "Fabric": _game((0.55, 0.64, 0.84), (0.50, 0.26, 0.30)), "Stone": _paving}


def lights():
    """15: the two blue floods on the canopy, a soft one on HOTEL, the lamps under the ledges, the door, the shop, dim wings, weak lamps at the palms."""
    q = deco.Lights()
    warm, white = (255, 214, 168), (255, 232, 206)
    for x, a in ((4.58, 0.20), (7.73, -0.20)):
        q.rect((x, -1.15, 4.45), (a, 0.42, 1), 0.7, 0.10, FLOOD, 30, 11.0)
    q.rect((MID, -4.4, 4.3), (0, 1, -0.14), 3.2, 0.25, (255, 224, 196), 22, 4.6)              # what the street lamps throw on HOTEL
    for x0, x1 in ((0.2, 2.8), (9.4, 12.0)):
        q.down((x0 + x1) / 2, -0.30, 3.40, x1 - x0, 0.30, white, 60, 4.5)
        q.down((x0 + x1) / 2, 0.75, 3.36, 2.2, 1.0, white, 55, 4.0)
    q.down(MID, -0.75, 3.08, 2.6, 0.7, warm, 75, 4.5)
    q.down(MID, 2.2, 2.95, 1.6, 3.0, white, 60, 5.0)
    for z in LEDGES[:2]:
        for x0, x1 in ((0.2, 3.0), (9.2, 12.0)):
            q.wash(x0, x1, z + 0.22, (190, 196, 255), 7, out=0.42, reach=4.4)
    for x, y, *_ in PALMS:
        q.point((x + (0.45 if x < 0 else -0.45), y - 0.45, 2.3), (255, 226, 190), 14, 3.6)
    return q


def props():
    """None: both palms are in the model."""
    return []


def build():
    return deco.load(__name__, lights(), props())
