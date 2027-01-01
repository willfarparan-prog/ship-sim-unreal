"""The Leslie Hotel, 1244 Ocean Drive, Miami Beach (Albert Anis, 1937).

Modelled by leslie_blender.py with deco_kit.py; this file keeps the sources, sizes, place, lights.

SOURCES (looked at and measured only; nothing of theirs is in the model)
- OSM way 380861927: its 15.52 m front is the CANOPY, out over the front and round both corners
  (back to y = 9.1 right, 12.2 left). The wall behind is 12.64 m wide: x 1.36 to 14.00.
- Google Street View, August 2026 (the newest; colours, signs, cafe):
    A  pano hnkHA6Ls_7bvJFOpNiflPQ  25.7834564,-80.1300362
    B  pano MQ_rms9fTLrpTNj8KS02sA  25.7835524,-80.1300212
    C  north-east of it, right side wall and ramp;  kh7KW1SZlkeT4V-U_zBtpQ further north
    the back  1241 Ocean Ct (viewpoint 25.783587,-80.130547, heading 80) and 1299 Ocean Ct
- May 2014 (same spot as B): the ground floor with no awnings or umbrellas.
- December 2023 user panorama at 25.783518,-80.129965 (D): square on.
- November 2020 user panorama at 25.7835298,-80.1299107 (N): the front at NIGHT, terrace empty.
- Google's 2026 air picture: the roof.

HOW THE SIZES WERE FOUND
A, B, D and N were solved together (8 views, 185 points, the wall held at 12.64 m wide): 1.0 to 3.0
pixels rms a view. The wall's face then falls 1.2 m behind the map's line, just where the map puts
the canopy's edge, and with the width left free it comes out 12.9 +- 0.4 m. "tri" = a point seen from
two places; "on" = one view, on a plane already known. The side wall: camera C, 3.2 px on 15 points.
The back: one view, by the map's 13.5 m width; heights there +-5 %. Heights are over the
sidewalk at the terrace's foot (the real walk falls about 5 cm a metre to the kerb).

CHECK of the finished render against the photos (patches round the window, moulding, pilaster, parapet
and letter corners, matched on edges; only clear matches counted): match 1.1 px rms on 35 points,
match_left 2.1 px on 25, at 1491 px wide. That check moved the floor 2 sills down 7 cm, floor 3's 3.5 cm.

ESTIMATES: the roof deck's height; what stands on the roof (plan from the air picture, heights
guessed); the left side wall (taken as the right one's mirror, with what little shows of it); the
right side behind y = 18; the terrace's furniture beyond the rows seen; the flagpole's place behind
the crown; everything lit at night but the two floods, the lamps between the awnings and the ground
floor, because the one night picture (2020) has the awnings in and the umbrellas shut.
LIGHTS: two of the sixteen have no fitting: they stand for the street's light, which in the 2020
picture makes the whole front read cream. LESLIE itself is not lit: grey letters on a lit wall.
"""
import deco

W, D = 15.52, 39.26                 # the map's outline: canopy front, depth of the lot
OSM_WAYS = [380861927]
SITE = {"front_south": [-1280.85, -2293.84], "front_north": [-1278.40, -2309.17], "back_hint": [-1300.0, -2304.0]}
LOT = [-1.4, -9.0, 16.95, 40.3]     # to the Carlyle's own lot on the right
FOOTPRINT = [0.0, -1.5, 15.8, 39.3]
SUN = (132.0, 50.0)                 # morning, on the front and a little on the left side
NEON_BRIGHTNESS = 9.0
GAME_TINT = {"Fabric": (0.55, 0.50, 0.42)}      # the game lights cloth from behind: golden canvas came out lemon

# --- The box (tri unless it says otherwise) -------------------------------------------------------
L, R = 1.36, 14.00                  # the wall's left and right corners (map; fit)
FY = 1.20                           # its face
GY = 2.85                           # the ground floor's wall, set back 1.65 behind the corner piers
XB, YB = 0.47, 30.54                # the left side steps out to here at the back (map)
FL = 0.53                           # terrace floor
ZC = 3.83                           # the canopy's underside; its top 4.02
ZCT = 4.02
ZR = 11.75                          # roof deck: estimate
ZEND, ZWING, ZPIL, ZCROWN = 12.88, 13.26, 13.52, 13.90     # parapet steps
H = ZCROWN
XEND = (1.91, 13.48)                # where the end steps stop

# upper floors: windows a b c d, each (x0, x1), and their sills and heads
WINS = ((2.62, 3.47), (4.46, 5.31), (10.38, 11.22), (11.95, 12.76))
F2, F3 = (5.40, 6.91), (8.355, 9.82)              # sills corrected against A and B by patch matching: floor 2's stands on the moulding
PILS = ((5.44, 6.68), (8.78, 9.98))                # the yellow pilasters
STRIPES = ((3.86, 4.14), (11.34, 11.62))           # narrow ones between the windows
GROOVES = (0.233, 0.075)                           # pilasters: five dished channels, pitch and width (4 cameras agree on the pitch); 3.4 cm deep, from the scalloped tops
STRIPE_GROOVES = ((0.095, 0.185), 0.035)           # stripes: two, from the left edge; their width
BAY = (6.72, 7.23, 8.19, 8.74)                     # three-sided bay: wall, post, post, wall; 0.17 deep
BAY_OUT = 0.17
EB2, EB3 = (6.98, 7.11), (9.90, 10.03)             # eyebrows: underside and top
EB_OUT = 0.45
EB_SIDE = 5.45                                     # they run back along the sides to here
BAY_EB = ((6.62, 0.0), (6.62, 0.46), (7.08, 0.61), (8.38, 0.61), (8.82, 0.46), (8.82, 0.0))
MOULD = (2.47, 12.98)                              # the stepped moulding, ends
MOULD_Z = (4.86, 5.33)
CAN_L, CAN_R = 0.08, 15.24                         # canopy ends; front edge at y = 0
CAN_YL, CAN_YR = 12.24, 9.14                       # and how far back it goes (map)

# ground floor (on the night picture, on the back wall's plane)
PIER = (1.25, 0.60)                                # fluted corner piers: width; depth (M14, C: +-0.1)
SILL, HEAD, BAR = 1.24, 3.30, 2.76
GF_L, GF_R, GF_C = (2.61, 5.39), (10.09, 12.77), (6.09, 9.43)
DOORS = (6.88, 8.68)
NUMBER = (5.55, 5.94, 2.29, 2.47)                  # 1244

# terrace
TX0, TX1, TY = 0.0, 14.30, -1.50
STEPS = (7.16, 9.23)
RAIL = 1.22                                        # top of the balustrade
RAMP = (14.32, 15.55)

# awnings: x0, x1 and the front bar's height; bars at y = -1.0
AWNINGS = ((1.10, 5.25, 2.86), (5.72, 9.84, 2.77), (9.95, 13.93, 2.69))
UMBRELLAS = ((-0.36, 1.10), (2.85, 1.47), (5.95, 1.47), (9.02, 1.47), (12.05, 1.47))      # pole x, half width (on; the first one's
UMBRELLA_Y = -1.95                                 # half is ours, to stay on the lot); rims at 1.93, tops at 2.38
# planting, triangulated from A and B (gaps under 3 cm for the trunks): one coconut palm each side
PALMS = (dict(x=-0.40, y=-4.30, h=6.8, lean=(0.04, 0.24), fr=3.4, nuts=(112, 128, 52)),        # straight; green nuts
         dict(x=15.45, y=-3.95, h=8.1, lean=(-0.45, -0.12), fr=3.7, nuts=(206, 122, 48)))      # upright to 4 m, then over to the hotel; orange nuts
BEDS = ((-1.34, -4.95, 0.28, -3.55), (14.45, -5.05, 16.60, -3.55))                             # the flat grey gravel they stand in
SKIRT = 7                               # old brown fronds hanging under each crown
BOUGAINVILLEA = ((1.92, 0.90, 1.58, 0.50, 0.24, 0.46), (13.55, 0.90, 1.62, 0.50, 0.24, 0.46))   # against the corner piers: x y z and half sizes
SPIKY = ((1.98, 0.18), (13.72, 0.12))   # the yellow-edged dracaenas in front of them
POTS = ((0.31, -3.90, 1.40), (6.85, -1.95, 1.35), (9.45, -2.55, 0.96), (14.12, -3.40, 1.08), (2.24, -3.05, 1.23), (12.25, -2.95, 1.07), (4.40, -2.0, 1.2))  # x y, top of the leaves
LETTERS_Z = (4.12, 4.88)                           # LESLIE; faces at y = 0.15, 0.265 deep

# --- Colours: the 2026 pictures' (in shade), brought up to daylight by the wall beside them ---------
WALL = (246, 235, 212)
TRIM = (246, 238, 218)
PILASTER = (255, 237, 166)
STRIPE = (255, 232, 148)
UNDER = (250, 226, 140)             # the eyebrows' undersides
MOULDING = (255, 208, 70)
MOULDING_TOP = (252, 226, 132)      # its top fascia is paler
CANOPY = (255, 206, 58)
SOFFIT = (246, 184, 44)
RAILING = (255, 202, 38)
BLACK = (38, 36, 37)
PIERS = (238, 228, 208)
FRAME = (208, 210, 206)
LETTER = (212, 210, 203)
CANVAS = (255, 208, 108)
UMBRELLA = (255, 219, 126)
CANVAS_UNDER = (255, 194, 74)         # the sun through the cloth
VALANCE = (255, 192, 90)
UMBRELLA_UNDER = (255, 212, 118)
CORAL = (234, 120, 92)
RED = (128, 58, 48)                 # the painted passage and ramp
WALK = (195, 160, 144)
BACK = (228, 229, 228)

# --- Street View cameras, solved (this frame; radians; vertical fov) -----------------------------------
CAMERAS = {
    "match": dict(eye=(10.398, -9.589, 1.569), yaw=0.0051, pitch=0.3332, roll=-0.0068, fov=75, size=(1491, 812)),         # B, Aug 2026
    "match_left": dict(eye=(-0.112, -9.678, 1.572), yaw=0.5488, pitch=0.3356, roll=-0.0086, fov=45, size=(1491, 812)),    # A
    "match_low": dict(eye=(-0.112, -9.678, 1.572), yaw=0.2374, pitch=0.0196, roll=-0.0035, fov=35, size=(1491, 812)),     # A
    "match_2023": dict(eye=(8.727, -10.026, 2.523), yaw=0.0108, pitch=0.2650, roll=-0.0006, fov=90, size=(1491, 812)),    # D
    "match_2020": dict(eye=(13.188, -19.746, 1.598), yaw=-0.0166, pitch=0.1028, roll=-0.0066, fov=60, size=(1491, 812)),  # N, night
    "match_a": dict(eye=(-0.112, -9.678, 1.572), yaw=0.3757, pitch=0.2471, roll=-0.0058, fov=75, size=(1491, 812)),       # A, wide: the palms
    "match_b": dict(eye=(10.398, -9.589, 1.569), yaw=0.0075, pitch=-0.0158, roll=-0.0064, fov=75, size=(1491, 812)),      # B, level: the terrace
    "match_right": dict(eye=(20.352, -9.888, 1.564), yaw=-0.3788, pitch=0.1920, roll=0.0170, fov=60, size=(1491, 812)),   # C
}


def lights():
    q = deco.Lights()
    white, warm, amber = (255, 236, 206), (255, 214, 158), (255, 188, 110)
    for a, b in PILS:                                                    # the two floods on the moulding (2020)
        q.rect(((a + b) / 2, FY - 0.30, 5.46), (0, 0.16, 1), 0.7, 0.14, white, 135, 10.0)
    # two with no fitting, the street's light as the 2020 picture has it: the whole front from floor 2
    # up (aimed so that LESLIE lies behind it), and the strip behind the name (from behind the letters)
    q.rect((7.7, -3.0, 5.0), (0, 0.15, 0.99), 12.4, 0.4, white, 260, 13.0)
    q.rect((7.72, 0.47, 4.42), (0, 1, 0.12), 12.3, 0.30, (255, 230, 188), 15, 4.0)
    for x in (5.49, 9.90):                                               # white lamps between the awnings
        q.point((x, 0.75, 3.52), (255, 242, 224), 46, 5.0)
    for x in (3.9, 7.7, 11.5):                                           # the terrace under the canopy
        q.down(x, 1.9, 3.74, 2.6, 0.5, (255, 232, 200), 70, 5.0)
    q.down(7.65, 0.28, 3.79, 13.0, 0.10, warm, 25, 3.0)                  # downlights along the canopy's edge
    for x in (2.79, 7.55, 12.22):                                        # lanterns under the umbrellas
        q.point((x, -2.3, 1.95), amber, 26, 4.5)
    q.point((14.35, 5.6, 3.3), warm, 26, 5.0)                            # the ramp's lamp
    q.point((R - 7.0, D + 0.35, 2.6), warm, 26, 5.0)                     # over the back door
    q.rect((7.1, 24.0, ZR + 0.35), (0, 0, 1), 4.0, 8.0, (120, 225, 235), 40, 6.0)     # the roof pool
    return q


def props():
    return []                           # (the two palms are modelled: PALMS)


def build():
    return deco.load(__name__, lights(), props())
