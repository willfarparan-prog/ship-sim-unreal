"""The Tides, 1220 Ocean Drive, Miami Beach: L. Murray Dixon, 1936.

PICTURES (looked at and measured only)
  Aug 2026 Google Street View, all sharp (16384 px panoramas), pano ids:
    W  WlMybapAbo23MomVjSAw4w  @25.7830948,-80.130093   in front, from the road: the main one
    N  hnkHA6Ls_7bvJFOpNiflPQ  @25.7834564,-80.1300362  from the north-east: north wall, roof tower
    S  EG81bCmFEEEECpjOuaNsvg  @25.7825378,-80.1301873  from the south-east: south wall, roof stair
    B  VFrhZdf-Qi4KHSNrei2GiQ  @25.7830124,-80.1306301  Ocean Court (alley): back, above the podium wall
    C  zodP2-GS8U-nI2iY6LvJRg  @25.7832785,-80.1305864  Ocean Court further north: back, oblique
       odGMA0t-D5EpJYMTOqm0PA  @25.7833596,-80.1311552  Collins Avenue: the top of the back
  Dec 2023 (a photographer's): P @25.7831599,-80.1297274 Lummus Park, the whole front; F @25.783076,-80.1300806.
  May 2017 (when the terrace cafe was open): @25.7830709,-80.1301903, on the terrace.
  Google's satellite view (2026): plan of roof, terrace and pool.
  Night: stock photographs found by an image search (undated, before it closed).

STATE. Closed: in August 2026 the doors are chained and the terrace is bare but for pots and planters.
Modelled: the building, colours, sign, pots as of August 2026; the cafe (square mustard umbrellas,
dark tables and chairs, sofas) and the plants in the pots (a pygmy date palm in the one left of the stairs) as in
May 2017; no chains or notices. In August 2026 the pots are empty.

HOW IT WAS MEASURED. 218 points picked in 14 views of seven panoramas (W, N, S, B, C, P, F) were solved
together: one eye and one small tilt a panorama, the sizes below as shared unknowns, the map's 27.44 m
front as the scale: 1.8 px rms at 30 degrees (1515 px a radian), so about 2 to 3 cm on the front. Heights
are over the public sidewalk; their zero comes from the sidewalk's 5 ft (1.524 m) squares: +-0.05 m.
Depths behind the front: +-0.15 m. What the solve did not hold was read off by crossing pixel rays with
the planes found. The solved cameras are CAMERAS below.

THE LETTERS were laid flat out of a 15 degree view (CAMERAS "Asg") at 3 mm a pixel: each letter's own left
edge and width is in LETTER_X, 0.61 m tall, strokes 0.095 m, 0.155 m clear between letters.

COLOURS seen, sunless daylight Aug 2026: walls warm beige (205,194,170); keystone grey-cream with
dark lichen (200,190,175), pink keystone in the three panels (208,182,168); window frames white-grey;
doors dark mahogany; pots and troughs blue-grey (120,136,146); rails brown bronze; steps cream
travertine; sidewalk squares grey and rose, kerb painted yellow; letters white, thick.

NIGHT: four floods on the ledge over the portal wash the centre's four pilasters warm amber-gold, bright at
the foot and fading to the crown; two more wash the inner side bays' edges; portal lit, doors
warm; lanterns glow; no neon. Letters not lit by themselves (a small light helps them here). Which windows
are lit, and what is drawn across them, is invented: three rooms in eleven, dealt evenly.

ESTIMATES: roof levels behind the parapets, the pool deck and podium's openings, the rear and side
windows below the neighbours' roofs, moulding depths under 5 cm, flood wattage. Left out: the glazed
footbridge over Ocean Court at the north end (it belongs to the annex across the alley).
"""
import deco

W, D, H = 27.44, 28.7, 41.1                 # the map: 27.44 checked by the solve (its scale); D = tower and podium; H = the roof tower's deck
OSM_WAYS = [435564762]
SITE = {"front_south": [-1299.88, -2235.85], "front_north": [-1295.83, -2262.99], "back_hint": [-1314.6, -2254.4]}
WALK_UP = 0.025                      # its paving lies at 0.0, level with the game's own sidewalk: raised on export (deco.lift)
LOT = [-1.0, -11.6, 28.6, 29.4]
FOOTPRINT = [0, 0, W, D]
SUN = (134.0, 42.0)
NEON_BRIGHTNESS = 7.0

# --- Sizes (m), solved unless a remark says otherwise --------------------------------------------------
DT = 16.90                                  # depth of the tower (+-0.13); behind it the podium with the pool
MID = 13.72                                 # the front is symmetrical about this line
CX = 6.01                                   # half width of the centre mass
CP = 0.30                                   # how far it stands forward (0.12 at the back)
CP_BACK = 0.12
COL = 3.88                                  # centre window columns: MID and MID +- this
B_X, A_X = 7.47, 12.34                      # inner and outer side windows, from MID
WIN_W, WIN_H = 1.86, 1.622                  # the common window
ROW0, STOREY = 15.75, 3.093                 # head of the first row over the portal's ledge; floor to floor
TALL = (29.70, 30.38, 32.08)                # the tall row: sill, transom, head
TW, TC = 30.80, 37.50                       # parapets: wings, centre
CROWN = (33.42, 33.94, 35.52)               # crown: its foot line, the small windows' sill and head (= the fascia's foot)
CROWN_IN = 0.33                             # depth of their recesses (from how much sill hides them)
CAP_X = 9.52                                # outer edge of the blocks over B and F, from MID
CAP_B, CAP_F = 32.30, 34.00                 # tops of those blocks; F has a glass rail to 34.93
CAP_WIN = (29.93, 31.60, 1.48, 7.70)        # their wide windows: sill, head, half width, middle from MID
CHAN = (1.12, 1.27)                         # half widths of the shallow double step round the columns
LEDGE = (12.68, 12.85, 0.73, 6.32)          # the ledge with the floods: foot, top, front y, half length
PORTAL = 6.45                               # half width of the keystone portal
PORTAL_Y, PORTAL_TOP, LINTEL = 1.13, 11.14, 9.57
BAY, BAY_W, PIER = 3.66, 1.50, 0.33         # portal bays: spacing, half width; half width of the two middle piers
LETTERS = (10.05, 0.61, 3.77)               # THE TIDES: foot, height, length, on the letters' own faces (y -1.25)
LETTER_X = (("T", 11.900, 0.450), ("H", 12.507, 0.293), ("E", 12.957, 0.267), ("T", 13.610, 0.447), ("I", 14.210, 0.097), ("D", 14.473, 0.293), ("E", 14.917, 0.267), ("S", 15.343, 0.317))
#                                             each letter's left edge and width, read off view Asg laid flat (3 mm a pixel); strokes 0.095
LETTER_SW = 0.155                           # stroke over height
P_WIN = (7.97, 9.47)
SHELF = (7.28, 7.65, 0.28)                  # upper curved shelf: foot, top, bow
SHELF2 = (3.95, 4.28, 0.10)                 # lower one
HOLE_Z, HOLE_R = 5.69, 0.46                 # the round windows
DOOR = (1.42, 3.95, 1.86)
LEDGE1 = (6.49, 6.63, 1.00)                 # the ledge over the ground floor, both sides, run past the corners
LEDGE2 = (4.99, 5.13, 0.97)                 # the lower one, right side only
BAYS = ((2.25, 1.36, 0.85), (5.73, 1.36, 0.81))   # the left side's bay windows: middle, half width at the wall and in front
BAY_Y, BAY_Z = 0.30, (2.10, 3.75, 5.14, 6.45)     # out from the wall; foot, two transoms, head
SMALL = ((21.10, 0.93), (22.54, 0.93), (25.06, 0.90), (26.58, 0.93))   # right side: four small windows ...
SMALL_Z = (5.30, 6.43)
HUNG_Z = (2.12, 3.12, 3.84)                 # ... over four hung ones
BAND_IN = 4.90                              # the raised bands start this far from the corner on the front ...
BAND_SIDE = 4.30                            # ... and end this far along the side
STEP_H = 0.177                              # risers: 3 up to the landing, 4 to the terrace, 1 at the doors
FLIGHT1 = (-11.21, -10.90, -10.57)          # risers' y
FLIGHT2 = (-7.66, -7.32, -6.96, -6.60)
DOORSTEP = -1.36
STAIR_X = 14.0                              # middle of the stairs
DRUMS = (7.33, 20.66)                       # drums with the urns, at y
DRUM_Y, DRUM_R = -10.90, 0.47
PEDS = (8.02, 20.04)                        # pedestals with the lanterns, at y
PED_Y, PED_R = -6.80, 0.45
BAL_X = (0.49, 26.95)                       # outer ends of the balustrades (right one read off; left mirrored)
RAIL_X = (12.98, 15.05)                     # handrails on both flights
BALUSTER = (-11.36, 0.573, 0.20)            # balustrade: face, spacing and width of the posts
KERB = -15.95                               # the real kerb; the game's lies at -18.8 (the walk is paved on to it)
# The roof tower, from the north-east view with two more facts: from the road (W) nothing of it shows past
# the block over F, and its deck is about the map's 41.1 m. +-0.4 m in x and y, +-0.5 m in height.
TOWER = (19.10, 23.84, 4.99, 12.00, 41.65)  # x0, x1, y0, y1, deck
PAVILION = (19.60, 23.15, 6.76, 9.90, 44.95, 47.2)   # the tile-roofed pavilion on it: walls, eaves, apex
CHIMNEY = (23.44, 24.30, 9.72, 10.66, 48.4)
NORTH_BLOCK = (23.84, 27.44, 5.0, 11.97, 32.38)   # raised part of the north wall
PODIUM = 9.95                               # top of its wall on the alley (view B)
OPENINGS = ((9.85, 12.25), (12.98, 17.22), (17.90, 22.10), (22.80, 26.90))   # its meshed openings (the last two estimated)
OPEN_Z = (6.03, 7.55, 9.25)                 # sill, middle bar, head
POOL = (7.9, 21.3, 19.4, 24.4)              # off the satellite view, +-0.5 m

# solved cameras (frame, radians; fov vertical degrees; 1491 x 812 screenshots)
CAMERAS = {
    "A12": dict(eye=(19.832, -20.741, 1.919), yaw=-0.00384, pitch=0.19616, roll=0.00351, fov=30),
    "AL12": dict(eye=(19.832, -20.741, 1.919), yaw=-0.57820, pitch=0.19642, roll=-0.00443, fov=35),
    "Asg": dict(eye=(19.832, -20.741, 1.919), yaw=-0.19547, pitch=0.38773, roll=0.00091, fov=15),
    "A35": dict(eye=(19.832, -20.741, 1.919), yaw=-0.00550, pitch=0.59758, roll=0.00417, fov=30),
    "A55": dict(eye=(19.832, -20.741, 1.919), yaw=-0.00794, pitch=0.94664, roll=0.00589, fov=35),
    "A75": dict(eye=(19.832, -20.741, 1.919), yaw=0.02999, pitch=0.42317, roll=0.00428, fov=75),
    "AL38": dict(eye=(19.832, -20.741, 1.919), yaw=-0.45483, pitch=0.64977, roll=-0.00343, fov=35),
    "AL10": dict(eye=(19.832, -20.741, 1.919), yaw=-0.52740, pitch=-0.18776, roll=-0.00372, fov=35),
    "A8": dict(eye=(19.832, -20.741, 1.919), yaw=-0.00262, pitch=-0.15291, roll=0.00348, fov=30),
    "P60": dict(eye=(31.228, -55.880, 1.978), yaw=0.05795, pitch=0.26561, roll=-0.01608, fov=60),
    "N30": dict(eye=(61.496, -20.948, 2.204), yaw=-0.66419, pitch=0.50318, roll=0.00109, fov=30),
    "S22": dict(eye=(-44.434, -20.002, 1.870), yaw=1.13095, pitch=0.37640, roll=0.00256, fov=22),
    "C35": dict(eye=(34.416, 33.000, 2.052), yaw=-2.48758, pitch=0.71527, roll=0.00179, fov=35),
}

# --- Colours -------------------------------------------------------------------------------------------
WALL = (220, 205, 178)
LIT = 0.28                                  # windows lit at night (estimate: a hotel about one third awake)
KEYSTONE = (252, 236, 210)
PINK = (249, 220, 203)
FRAME = (222, 224, 218)
GLASS = (178, 240, 228)                     # (the material shows an eighth of it)
MAHOGANY = (54, 32, 26)
POT = (150, 166, 166)
BRONZE = (92, 66, 46)
TRAVERTINE = (236, 217, 186)
LETTER = (255, 251, 240)
CANVAS = (188, 134, 60)
WALK = ((202, 185, 163), (193, 178, 157), (197, 169, 151), (189, 162, 146))

AMBER = (255, 176, 84)
WARM = (255, 200, 132)

LANDING, TERRACE = 3 * STEP_H, 7 * STEP_H


def lights():
    q = deco.Lights()
    for k in (-1.445, -0.5, 0.5, 1.445):                              # the four floods, up the pilasters
        q.rect((MID + COL * k, -2.3, LEDGE[1] + 0.15), (0, 0.24, 1), 0.9, 0.4, AMBER, 150, 34)     # (460 burned out to white in the game)
    for s in (-1, 1):                                                 # and from the portal's top up the side bays' inner edges
        q.rect((MID + s * 6.95, -1.9, 6.85), (0, 0.25, 1), 0.7, 0.4, AMBER, 70, 24)
    for k in (-1, 0, 1):                                              # downlights under the lower shelves
        q.rect((MID + BAY * k, -0.80, SHELF2[0] - 0.05), (0, 0.10, -1), 0.9, 0.3, WARM, 30, 5)
    q.rect((MID, -3.1, SHELF2[0]), (0, 0.55, 1), 10.0, 0.3, WARM, 70, 12)       # the terrace's lamps on the portal and its letters
    q.rect((MID, -3.5, LETTERS[0] - 0.9), (0, 0.85, 0.42), 3.9, 0.12, (255, 246, 232), 20, 6)     # a little for the letters
    for x in PEDS:                                                    # lanterns
        q.point((x, PED_Y - 0.62, 2.45), (255, 214, 160), 60, 6.5)
    for x, y in ((9.6, -9.0), (18.4, -9.0)):                          # bulbs under the umbrellas
        q.point((x, y, LANDING + 2.15), WARM, 45, 5)
    return q


def props():
    # the two date palms, bases and crown heights read off W's views (the two slender Christmas palms, one
    # stem each, are in the model: slender_palm)
    return [deco.palm(5.41, -6.48, 1.45, 20, LANDING - 0.05, date=True), deco.palm(24.2, -4.0, 1.68, 130, LANDING - 0.05, date=True)]


def build():
    return deco.load(__name__, lights(), props())
