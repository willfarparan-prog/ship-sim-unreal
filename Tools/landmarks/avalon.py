"""The Avalon Hotel, 700 Ocean Drive at 7th Street, Miami Beach (Albert Anis, 1941).

Pictures (looked at and measured only, nothing copied):
  Google Street View, Aug 2026 (today's look; panorama ids, vertical fov = the address's y):
    B front       Kitcv8kkSD1h_dj04dHpOw  25.7769303,-80.1314057
    C the corner  TTw0KqYifEiEhj2wxl0t1Q  25.7767342,-80.1314943
    D 7th Street  Z9SRzSK2EpxjCk3OoL8xIw  25.7767889,-80.131693
    E 7th, west   BkKi7tpOejRWC5hTMrYPrA  25.776827,-80.1318904
    F alley       OWO23HUZzQL8r1jz11KyrQ  25.7768471,-80.1319906 (Ocean Court, back wall)
    G alley back  7Ewjwc_61TaqAZP7wXs7eA  25.7770246,-80.1319212 (Oct 2025)
    (a viewpoint= address finds user pictures; pano= with these ids goes straight there)
  A user's panoramas, Dec 2023, from across the street and the crossing; Google's satellite view 2026.
  Night: the hotel's own and the visitors bureau's pictures (Google Images, about 2023-2025).

What they show:
  - White stucco, sea-green edges on every ledge, a cream-yellow corner
    tower with a white and yellow window stack that wraps the SE corner (square, not round).
  - NO upright sign: AVALON stands in 0.69 m letters on the canopy's edge twice, on Ocean Drive and on
    7th Street. Open channel letters: dark green inside, a white lip,
    green sides, one white-green tube down the middle of every stroke (a frontal night picture of the 7th Street sign).
  - Front, right of the tower: 5 window bays on 2 floors, grey (200,203,206) panels beside each window, a
    ledge over and a green sill line under each row, vent slots over the top ledge, 4 small green
    fluted plaques in yellow frames on the parapet. Side block: the same, 1 wide corner window, 2 narrow.
  - The canopy runs from the entrance bay round the corner (rounded in plan) and along 7th.
  - Rear wing along 7th set back 3.5 m, stepping out in three corner-window bays to the alley, and
    "IN YOUR EYES I COME ALIVE" in green letters lying flat out from its parapet (they are upside
    down from below; their shadow reads on the wall).
  - Terrace: white wall with square holes, corner post, red steps, cream retractable awnings,
    market umbrellas (cream), white planter boxes on casters with green hedges, fans, pink flowers.
  - Roof: the lift's machine room (x 8.75-12, y 10.4-12.85, top 19.4 m: its corner crossed from pictures
    D and E, its size from the satellite's shadow), a small stair house, rows of round condensers,
    white membrane; US flag on the tower's fin. The patio on 7th Street has a row of square umbrellas.
  - The buttonwood's trunk and the palms' are wound with strings of small lights (wires seen Aug 2026; green on
    the buttonwood, white on the palms by night).
  - Palms, crossed from panoramas B, C and E (Aug 2026): foot, crown height: (-4.6, 1.5) 7.8 m; (4.4, -6.5) 9.0 m,
    leaning 0.55 m to the hotel; (21.0, -6.4) 7.2 m (seen from B only: its distance from the kerb line);
    (-4.9, 37.1) a thick Christmas palm, trunk 2.5 m. The buttonwood: foot (1.25, -7.3), head 6.5 m wide round
    (0.9, -6.4), 2.2 to 5.5 m up (its edges from B and C agree to 9 cm).
  - Night: green (20,235,120) strips on each ledge of the front (canopy, 2nd, 3rd floor ledges), warm
    amber uplights on the yellow tower, warm white strips on the tower's own ledges, warm terrace.

How it was measured (Dec 2026): 117 points picked in 16 views from panoramas B, C, D and E were solved
together, one camera a panorama and the sizes below as shared unknowns, with the map's 20.39 m front
for scale: 2.2 px rms at 75 degrees = 511 px a radian. Sizes are good to about 2 per cent (scale),
3 cm relative. The cameras stand 1.8 m over the terrace's pavement, which lies above the road.
The front ground wall's depth (2.1 m) comes from the same windows seen from B and C.
Estimates: roof level, porch depth behind the entrance recess, north and alley windows' sizes, thicknesses
hidden from the street, the green light on the 7th Street side.
"""
import deco

W, D = 20.39, 38.79            # the map's outline (front 20.39 m, depth 38.79)
H = 14.95                      # the tower's top slab
OSM_WAYS = [380861898]
SITE = {"front_south": [-1432.01, -1558.19], "front_north": [-1427.81, -1578.14], "back_hint": [-1450.0, -1572.0]}
LOT = [-6.0, -8.6, W + 1.2, D + 1.0]
FOOTPRINT = [-1.75, 0.0, W, D]
SUN = (143.0, 50.0)
NEON_BRIGHTNESS = 9.0

# Heights over the pavement, solved
FLOOR = 0.42                   # the terrace and the ground floor
SOFFIT = 3.89                  # under the canopy's edge
CANOPY = 4.04                  # its top
SILL2, LEDGE2 = 5.69, 7.56     # tops of the green sill line and of the ledge over the 2nd floor's windows
SILL3, LEDGE3 = 8.80, 10.67
VENTS = 11.2
PARAPET, WING = 13.25, 12.98   # tops of the main block's and of the rear wing's parapets
CROWN = (12.75, 13.17, 13.60)  # tops of the tower's three stepped ledges
ROOF = 11.95

# Plan (x from the SE corner along Ocean Drive, y back along 7th Street), solved
TOWER_X, TOWER_Y = 4.14, 4.22  # the yellow corner tower on each street; it stands 0.12 proud
STACK = 2.24                   # its window stack, from the corner, on each street
OVER, OVER_S = 1.64, 1.22      # the canopy's overhang on Ocean Drive and on 7th
CANOPY_X = 15.28               # where it ends
LEDGE = 0.51                   # how far the ledges stand out
BLOCK = 12.70                  # the main block's depth; behind it the wing, 3.54 back from 7th Street
PORCH = 2.1                    # the ground floor's front wall stands this far back
WALL_X, WALL_Y = -1.40, -1.48  # the terrace wall's outer faces
WALL_TOP = 1.15

# The solved Street View cameras: eye, yaw, pitch, roll (degrees), vertical fov; pictures 1547 x 784
CAMERAS = {
    "B75": ((12.93, -11.57, 1.83), -3.056, 18.122, 0.015, 75),
    "C75": ((-10.70, -6.94, 1.81), 53.587, 18.055, 0.141, 75),
    "D75": ((-8.54, 14.22, 1.84), 90.403, 18.659, 0.266, 75),
    "E75": ((-8.32, 34.99, 1.73), 108.581, 18.315, 0.206, 75),
    "Clow": ((-10.70, -6.94, 1.81), 63.622, 4.077, 0.123, 35),
    "Ctop": ((-10.70, -6.94, 1.81), 60.563, 28.071, 0.144, 30),
}

# Colours (sRGB)
WALL, TRIM = (243, 242, 236), (244, 243, 237)
GREEN = (98, 158, 130)         # the ledges' edges
YELLOW = (251, 222, 168)       # the tower
PANEL = (204, 206, 208)        # beside the windows
CREAM = (248, 234, 205)        # the plaques' frames
CANVAS = (240, 234, 220)
GLOW, SIGN_GLOW = (20, 235, 120), (176, 255, 218)
WARM, AMBER = (255, 206, 140), (255, 176, 74)


def lights():
    q = deco.Lights()
    e = 0.46
    for z, out, lm in ((CANOPY + 0.10, 1.25, 48), (LEDGE2 + 0.06, 0.42, 40), (LEDGE3 + 0.06, 0.42, 38)):
        for a, b in ((4.4, 11.9), (11.9, 19.6)) if out < 1 else ((4.4, 15.0),):
            q.wash(a, b, z, GLOW, lm / 2 if out < 1 else lm * 0.8, out)
    # 7th Street, the same (an estimate)
    for z, out in ((CANOPY + 0.10, 0.95), (LEDGE2 + 0.06, 0.42)):
        q.rect((-out, 8.6, z), (0.45, 0, 1), 7.2, 0.08, GLOW, 26, 5.0)
    # the tower: amber from the canopy, warm white on its own ledges
    q.rect((3.1, -1.0, CANOPY + 0.12), (0, 0.32, 1), 1.1, 0.35, AMBER, 42, 11.0)
    q.rect((-0.75, 3.1, CANOPY + 0.12), (0.32, 0, 1), 1.1, 0.35, AMBER, 38, 11.0)
    for z in (LEDGE2 + 0.05, LEDGE3 + 0.05):
        q.rect((-0.46, -0.46, z), (e, e, 1), 1.6, 0.08, WARM, 14, 3.0)
    # the porch
    q.down(3.4, -0.2, SOFFIT - 0.06, 5.6, 1.0, WARM, 100, 7.0)
    q.down(9.6, -0.2, SOFFIT - 0.06, 5.6, 1.0, WARM, 100, 7.0)
    q.down(14.5, 2.4, SOFFIT - 0.06, 0.6, 2.4, (255, 150, 200), 30, 4.5)
    q.rect((-0.75, 7.0, SOFFIT - 0.08), (0.25, 0, -1), 8.0, 0.3, WARM, 45, 5.0)
    # the crossing's street lamp, on the silver buttonwood
    q.rect((-0.6, -11.6, 7.8), (0.30, 0.34, -0.55), 0.7, 0.4, (255, 238, 212), 70, 13.0)          # (260 in the game turned its crown white)
    return q


def props():
    return []                  # the real palms have one trunk each: they are in the model (kit coconut())


def build():
    return deco.load(__name__, lights(), props())
