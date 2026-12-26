"""Boulevard Hotel, 740 Ocean Drive, between the Colony (left) and the Starlite (right).

WHAT THE PICTURES SHOW (looked at and measured only; nothing of theirs is used as a texture)
 Google Street View, August 2026 (today's look):
  M  pano _X5VvMsS4bFrb_GTBhQ53w  @25.777575,-80.131268    before the door
  S  pano 3MinqTttnkq14YQBZ2rUdw  @25.7774828,-80.1312872  before the Colony
  N  pano _Vaxv_6llPRKUj363kukUg  @25.7776675,-80.1312483  before the Starlite, with the north side
 and October 2025, the alley (Ocean Court): A1 cdIAqaVVKUf_CO2OKIdzvA, A2 H7dtOjn-q_LMV_cZUrbu8Q.
 Name and colours are those of 2017 (white, red trim); the umbrellas are now red (yellow in the satellite
 picture), the restaurant is Havana Beach.
 Night, seen in Google Images: an Instagram picture square on ("Miami is the real Vice City", newest), a Pexels
 one ("Neon Sign on Facade of Hotel"), OpenTable's of the terrace at dusk, and Wikimedia Commons' "Boulevard
 Hotel (Neon sign)" (older, the ship lit). Letters pinkish white in a red glow, two bright red tubes up both
 sides of the bay and over its steps, the front washed deep red, dusky violet at the left end; the ship dark
 today; a few rooms warm; the restaurant bright under the awning.

HOW IT WAS MEASURED
 M, S and N were solved together over 109 points: 2.55 px rms of 1481 x 812 views at 30 degrees. The map's
 front (13.30 m) is about 1.1 m too wide: Google's own camera spacing and the Starlite's windows, already
 measured, both give 12.18 m, and 40 ft (12.19 m) is used; tables then stand 0.75 m high. Heights +-3 cm among
 themselves; their zero, the sidewalk, from the tables' feet. The canopy's curve +-0.15 m. Sides behind the
 first 8 m, the back (two unsolved alley views, +-0.5 m) and the roof (satellite) are estimates: "est".
"""
import deco

# --- Sizes, metres (x from the front's left corner, y into the lot, z from the sidewalk) ---------
W, D = 12.19, 38.21                     # 40 ft (see above); depth from the map's outline (way 380861902)
TOP = 11.22                             # parapet left of the bay
H = 12.40                               # top of the bay
ROOF = 10.45                            # est: roof deck
TERRACE = 8.0                           # est: end of the sun terrace (satellite)
FL = 0.41                               # porch and ground floor (rail 0.91 m over it)
PORCH = -1.70                           # the porch's front edge (its rail stands at -1.61)
WINDOWS = ((0.706, 3.468), (4.532, 7.312))                                  # the wide windows, x
WIN_Z = ((5.03, 6.384), (8.144, 9.487))                                     # floors 2 and 3
UNITS = (((0.773, 1.525), (1.701, 2.451), (2.631, 3.382)), ((4.606, 5.375), (5.555, 6.316), (6.492, 7.25)))      # their panes
BOX = dict(x0=9.237, x1=11.327, out=0.19, open=(9.349, 11.206), units=((9.445, 10.205), (10.358, 11.124)))      # red framed windows of the bay
BOX_Z = ((4.855, 6.591), (7.985, 9.690))
BAY = ((7.80, 8.15, 11.81), (8.15, 8.81, 12.19), (8.81, 11.04, 12.40), (11.04, 11.69, 12.19), (11.69, 12.03, 11.81))    # its steps: x0, x1, top
# the ship: a white cut-out plate, x, z
SHIP = ((8.83, 11.17), (8.855, 11.11), (9.05, 11.03), (9.126, 10.86), (9.289, 10.79), (9.238, 10.636), (9.467, 10.656), (9.714, 10.861), (9.897, 10.881), (10.059, 10.849),
        (10.441, 10.949), (10.515, 10.978), (10.65, 11.092), (10.578, 11.259), (10.414, 11.419), (10.56, 11.519), (10.43, 11.591), (10.248, 11.722), (10.079, 11.888),
        (9.887, 12.042), (9.77, 11.90), (9.75, 11.50), (9.30, 11.38))
# BOULEVARD HOTEL: letter, left and right edge, foot, height (M x S x N)
SIGN = dict(y=-0.66, deep=0.12, letters=(
    ("B", 1.215, 1.893, 4.12, 0.78), ("O", 1.925, 2.543, 4.13, 0.625), ("U", 2.555, 3.165, 4.13, 0.625), ("L", 3.235, 3.765, 4.13, 0.625), ("E", 3.785, 4.31, 4.13, 0.625),
    ("V", 4.364, 4.985, 4.13, 0.625), ("A", 5.005, 5.608, 4.13, 0.625), ("R", 5.64, 6.247, 4.13, 0.625), ("D", 6.295, 6.841, 4.13, 0.625),
    ("H", 8.335, 8.845, 4.17, 0.665), ("O", 8.898, 9.533, 4.17, 0.665), ("T", 9.543, 10.064, 4.17, 0.665), ("E", 10.119, 10.622, 4.17, 0.665), ("L", 10.677, 11.174, 4.17, 0.665)))
LEDGE = dict(z0=3.28, z1=3.40, x0=-0.61, x1=7.65, p0=0.68, p1=0.80)                      # left ledge: out p0 at its left end, p1 at its right
CANOPY = ((7.65, -0.80), (7.75, -1.20), (7.95, -1.50), (8.30, -1.70), (8.90, -1.76), (9.80, -1.68), (10.80, -1.46), (11.60, -1.18), (12.18, -0.86), (12.60, -0.52), (12.82, -0.20),
          (12.90, 0.10), (12.90, 0.40))                                                      # the round canopy's edge, x, y
SHOP = (0.85, 7.10)                     # the restaurant's open front, x
DOOR = (8.085, 9.62)                    # the door's recess, x
NORTH = [(1.36, 3.27, 5.04, 6.33), (1.36, 3.27, 8.14, 9.45), (4.35, 4.85, 5.40, 6.24), (4.35, 4.85, 8.47, 9.31)]     # north windows y0, y1, z0, z1 (N)
BLOCKS = [(6.45, 7.20, 6.70, 8.00), (6.45, 7.20, 9.73, 11.0)]                                                         # glass block of the stair (N)

# --- Solved cameras, in this frame -----------------------------------------------------------------
CAMERAS = dict(
    M276=dict(eye=(9.075, -11.329, 1.885), yaw=-0.0888, pitch=0.3726, roll=-0.0006, fov=60, size=(1481, 812)),
    M272=dict(eye=(9.075, -11.329, 1.885), yaw=-0.1584, pitch=-0.0114, roll=0.0003, fov=60, size=(1481, 812)),
    M265=dict(eye=(9.075, -11.329, 1.885), yaw=-0.2804, pitch=0.1284, roll=0.0017, fov=75, size=(1481, 812)),
    Mblv=dict(eye=(9.075, -11.329, 1.885), yaw=-0.3673, pitch=0.2158, roll=0.0027, fov=30, size=(1481, 812)),
    Mhot=dict(eye=(9.075, -11.329, 1.885), yaw=0.0853, pitch=0.2158, roll=-0.0026, fov=30, size=(1481, 812)),
    S310=dict(eye=(-1.258, -11.285, 1.844), yaw=0.5012, pitch=0.3827, roll=-0.0013, fov=60, size=(1481, 812)),
    S305=dict(eye=(-1.258, -11.285, 1.844), yaw=0.4145, pitch=-0.0537, roll=-0.0011, fov=30, size=(1481, 812)),
    N252=dict(eye=(19.748, -11.121, 2.050), yaw=-0.5241, pitch=0.3290, roll=0.0010, fov=60, size=(1481, 812)),
    N248=dict(eye=(19.748, -11.121, 2.050), yaw=-0.5941, pitch=0.0150, roll=0.0023, fov=45, size=(1481, 812)))

# --- Colours (August 2026: read off sunlit and shaded parts, then judged) -------------------------------
WALL = (249, 247, 246)
RED = (230, 96, 94)                     # ledge, canopy
CORAL = (240, 110, 102)                   # the window boxes
LETTER, LETTER_SIDE = (230, 92, 94), (216, 76, 78)
TROUGH = (188, 104, 100)                # the bay's worn neon channel
CLOTH, FADED = (230, 94, 96), (214, 136, 131)       # umbrellas; the sun-bleached awning
FRAME = (243, 243, 240)
WALK = (228, 209, 186)
NEON_RED = (255, 74, 92)

# --- Terrace (crossed from M, S and N) --------------------------------------------------------------------
UMBRELLAS = (0.36, 3.68, 7.24, 10.70)                                   # centres x; all at y -3.25, 2.94 across
FRONT = [(-0.23, -4.20), (1.87, -4.15), (3.85, -4.18), (6.00, -4.10), (9.95, -4.30), (11.93, -3.97)]
SECOND = [(-0.25, -2.55), (1.72, -2.75), (3.85, -2.70), (5.72, -2.72), (9.98, -2.62), (11.72, -2.55)]
PALMS = [(-1.36, -5.15, 7.00, (0.28, 0.25), 2.9), (13.76, -5.06, 7.65, (-0.30, -0.30), 3.1)]            # foot x, y, crown height, lean, frond

# --- Place in the game ----------------------------------------------------------------------------------
OSM_WAYS = [380861902, 436122659]       # the hotel, and an old terrace roof the map still shows on its porch
SITE = {"front_south": [-1416.211, -1633.564], "front_north": [-1413.553, -1645.461], "back_hint": [-1433.5, -1643.8]}
FOOTPRINT = [0.0, PORCH, W, D]
LOT = (-1.75, -8.9, 14.09, D)           # paved up to the Starlite's lot; on the left up to the Colony's paving
SUN = (112.0, 46.0)
NEON_BRIGHTNESS = 9.0


def _game(red, rest):
    """The game's sun turns this hotel's reds coral: deepen those, and the other strong colours by `rest`."""
    def tint(c):
        c, hi = c.copy(), c.max(1)
        reds = (c[:, 0] == hi) & (c[:, 1] < 0.42 * hi) & (c[:, 2] < 0.42 * hi) & (abs(c[:, 1] - c[:, 2]) < 0.12 * hi)
        strong = (c.min(1) < 0.6 * hi) & ~reds
        c[reds] *= red
        c[strong] *= rest
        return c
    return tint


GAME_TINT = {"Fabric": _game((0.42, 0.20, 0.27), (0.55, 0.50, 0.42)), "Enamel": _game((0.58, 0.28, 0.33), (1, 1, 1))}


def lights():
    """16 lights: the sign's red on the wall over ledge and canopy, the bay's tubes, the restaurant, the door, the
    rosy terrace under the umbrellas, a weak lamp at each palm."""
    q = deco.Lights()
    red, rose, warm = (255, 44, 62), (255, 86, 92), (255, 214, 168)
    q.wash(0.6, 7.2, 3.46, red, 30, out=1.0, reach=9.0)         # (60 and 46 hid the letters in the game)
    q.wash(8.2, 11.4, 3.46, red, 13, out=1.0, reach=9.0)
    for x, s in ((7.96, -0.35), (11.90, 0.12)):
        q.rect((x, -0.55, 7.7), (s, 1, 0), 0.12, 7.6, red, 40, 7.0)
    q.rect((9.92, -0.60, 11.9), (0, 1, -0.45), 3.4, 0.10, red, 18, 4.5)
    for x in (2.3, 5.6):
        q.down(x, 0.4, 3.02, 2.8, 1.4, warm, 100, 5.5)
    q.down(3.9, 3.6, 2.98, 4.6, 2.2, warm, 90, 6.0)
    q.down(8.85, -0.55, 3.18, 1.3, 0.7, warm, 70, 4.5)
    q.down(11.2, -0.75, 3.18, 1.6, 0.5, (255, 190, 150), 50, 4.0)
    for x in UMBRELLAS:
        q.point((x, -3.45, 1.95), rose, 72, 5.2)
    for x, y, *_ in PALMS:
        q.point((x + (0.45 if x < 0 else -0.45), y - 0.5, 2.2), (255, 226, 190), 14, 3.6)
    return q


def props():
    """None: both palms are in the model."""
    return []


def build():
    return deco.load(__name__, lights(), props())
