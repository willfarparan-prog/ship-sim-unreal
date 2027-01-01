"""National Hotel, 1677 Collins Avenue (Roy France, 1939-40), between the Delano (left, north) and the Sagamore.

WHAT THE PICTURES SHOW (looked at and measured only; nothing of theirs is used as a texture)
 Google Street View, August 2026 (today's look; both signs still say NATIONAL):
  A  pano NO4T09lxw0KD2EMBXXRwZQ  @25.7918972,-80.1298579   before the left part
  B  pano --HHxJFYL450Sbn42C2Tmg  @25.7917192,-80.1298856   before the right end
  C  pano qF2oYkCwb7kpP1ys1nWVBw  @25.791537,-80.1299123    before the Sagamore: the south side
 A visitor's photosphere on the forecourt, December 2017 (V, @25.791875,-80.1297), and one by the pool.
 Hotel and press pictures in Google Images: from the air, the back over the pool, the wing.
 Night: the hotel's own two pictures (nationalhotel.com's gallery): the lower name white, the upper one blue with
 a white glow on the stripes behind it, the cupola lit inside, white floods from the canopy up the two side
 blocks, strongest low, the middle dimmer, a few rooms lit near the top, the palms lit yellow-green from below.

HOW IT WAS MEASURED
 A and B were solved together over 132 points (264 readings): 0.74 px rms of 1491 x 812 views at 20 to 45 degrees; V
 over 17 more: 2.3 px. Google's own camera spacing gives a front of 27.48 m, the map 28.16 m: 27.50 is used (the
 back of the south side stands 0.65 further out, which is the map's width). Heights +-0.15 m at the top; their zero is
 the sidewalk. Sides, back, roofs, the wing and the court (satellite, air pictures) are estimates: "est".
"""
import deco

# --- Sizes, metres (x from the front's left corner, y into the lot, z from the sidewalk) ---------
W, D = 27.50, 104.3                     # front; to the end of the pool wing
WB, DB = 28.15, 36.2                    # est: the block's width behind, its back
C = W / 2                               # the tower's middle
XL, XR = 8.00, 19.50                    # the recessed middle, between the two side blocks
YC = 1.44                               # how deep it is set back
ZT = 36.84                              # the side blocks' top
ZC, ZBAND = 42.80, 42.20                # the middle's top, and the foot of its striped band
H = 58.2                                # the pole's tip
RAISED = 9.6                            # est: how far back the raised middle runs
HEADS = (35.97, 32.27, 29.11, 25.97, 22.87, 19.76, 16.65, 13.53, 10.425, 7.12, 4.54)     # window heads, top down
HEAD0 = 38.95                           # the middle's extra storey
GH = 1.39                               # head to sill
OUT_X, IN_X = (0.25, 1.98), (6.08, 7.80)                                       # the left block's windows (the right one's mirrored)
MID_X, SIDE_X = (12.88, 14.62), (9.16, 10.87)
PANEL = ((0.0, 2.03), (5.91, 8.0))      # the corner strips, which stand proud
CUP = dict(x=(11.40, 16.10), y=(2.40, 7.10), z0=42.4, z1=50.35, band=49.72, cut=0.50)
DOME = dict(c=(13.75, 4.75), r=2.22, z=50.75)
BOW = dict(x=(12.77, 14.79), z=(39.02, 44.12), y=1.36, out=0.24)
FOOT = dict(x=(11.75, 15.75), z=43.55)
UPPER = dict(x=(11.20, 16.32), z=40.98, h=0.66, y=0.78)
LOWER = dict(x=(11.13, 16.62), z=8.89, h=0.56, y=-5.68)
# the porch
AX = 13.835                             # its middle
COLS = ((3.72, 4.66), (9.75, 10.70), (16.97, 17.92), (23.01, 23.95))
PY = -5.75                              # the columns' and the parapet's front
EAVE = dict(x=(3.14, 24.53), y=-6.38, z=(7.60, 7.85))
PARAPET = 8.87
BEAM, SOFFIT = 7.20, 7.50
FL = 2.02                               # the terrace and the lobby floor
YARD = 1.25                             # the forecourt at the steps' foot
ENTRY = dict(x=(11.80, 15.86), head=6.86, doors=4.66)

# --- Solved cameras, in this frame -----------------------------------------------------------------
_v = dict(size=(1491, 812))
_a, _b, _c = (6.606, -35.262, 1.990), (26.307, -38.728, 1.910), (13.476, -13.882, 3.160)
CAMERAS = dict(
    A1=dict(eye=_a, yaw=0.05692, pitch=0.61402, roll=0.00174, fov=45, **_v),
    A2=dict(eye=_a, yaw=0.10857, pitch=0.17760, roll=0.00161, fov=45, **_v),
    A3=dict(eye=_a, yaw=0.14536, pitch=0.91058, roll=0.00275, fov=20, **_v),
    A4=dict(eye=_a, yaw=0.05623, pitch=0.21259, roll=0.00145, fov=20, **_v),
    A5=dict(eye=_a, yaw=-0.11861, pitch=0.00335, roll=0.00085, fov=30, **_v),
    A6=dict(eye=_a, yaw=0.37009, pitch=0.00256, roll=0.00232, fov=30, **_v),
    B0=dict(eye=_b, yaw=-0.32524, pitch=0.35096, roll=0.00185, fov=90, **_v),
    B1=dict(eye=_b, yaw=-0.32466, pitch=0.61276, roll=0.00212, fov=45, **_v),
    B3=dict(eye=_b, yaw=-0.32563, pitch=0.14152, roll=0.00175, fov=45, **_v),
    B6=dict(eye=_b, yaw=-0.46530, pitch=0.14174, roll=0.00147, fov=20, **_v),
    B8=dict(eye=_b, yaw=-0.32563, pitch=0.66323, roll=0.00220, fov=20, **_v),
    B7=dict(eye=_b, yaw=-0.30671, pitch=0.76981, roll=0.00246, fov=15, **_v),
    Ba=dict(eye=_b, yaw=-0.15098, pitch=0.17610, roll=0.00207, fov=20, **_v),
    Bc=dict(eye=_b, yaw=-0.11643, pitch=0.00149, roll=0.00209, fov=30, **_v),
    V0=dict(eye=_c, yaw=-0.28344, pitch=0.05601, roll=0.01714, fov=75, **_v),
    V1=dict(eye=_c, yaw=-0.83515, pitch=0.24425, roll=0.03202, fov=45, **_v),
    V2=dict(eye=_c, yaw=-0.40714, pitch=-0.02892, roll=0.02080, fov=40, **_v))

# --- Colours (August 2026: read off against the white wall in the same light, then judged) ---------------
WALL = (231, 222, 209)
PANELS = (237, 229, 216)
GREY = (184, 180, 169)                  # the recessed middle (0.78 of the wall in the same light)
CREAM = (240, 231, 212)
MAROON = (114, 68, 68)
DARK = (92, 74, 72)                     # the crown's stripes
EAVE_C = (98, 76, 76)
FRAME = (240, 241, 240)
SILVER = (186, 191, 196)
STEEL = (196, 200, 203)
WALK = (213, 194, 187)
PAVER = ((160, 150, 145), (149, 139, 134), (170, 160, 154), (154, 146, 142))
CURB = (118, 92, 88)
STEP = (206, 204, 197)
NEON_WHITE, NEON_BLUE = (236, 242, 255), (150, 182, 255)

# --- Planting (crossed from A and B) --------------------------------------------------------------------
ROYALS = [(6.23, -7.60, 15.7, (0.0, 0.15), 3.7), (21.55, -7.75, 14.7, (-0.05, 0.15), 3.8)]     # foot x, y, crown height, lean, frond

# --- Place in the game ----------------------------------------------------------------------------------
OSM_WAYS = [263592327]
SITE = {"front_south": [-1204.470, -3236.950], "front_north": [-1204.040, -3209.453], "back_hint": [-1150.0, -3222.0]}
FOOTPRINT = None
FOOTPRINTS = [[0.0, 0.0, WB, DB], [0.0, DB, WB, 42.9], [0.0, 42.9, 10.3, D], [3.2, -6.0, 24.5, 0.0]]
LOT = (-0.6, -26.3, 30.6, 128.6)        # from the Delano's lot to 0.7 short of the Sagamore, back past both pools
SUN = (236.0, 40.0)                     # afternoon: Collins Avenue's front looks west
NEON_BRIGHTNESS = 7.0


def _game(reds, greens=(1, 1, 1)):
    """The game's sun washes strong colours out: deepen the maroons."""
    def tint(c):
        c, hi, lo = c.copy(), c.max(1), c.min(1)
        r = (c[:, 0] == hi) & (c[:, 1] < 0.50 * hi) & (hi < 0.45)
        g = (c[:, 1] == hi) & (lo < 0.45 * hi)
        c[r] *= reds
        c[g] *= greens
        return c
    return tint


def _paving(c):
    """The rose walk goes to cream in the game's sun: deeper (pavers, kerbs and steps stay)."""
    c, hi = c.copy(), c.max(1)
    c[(c[:, 0] == hi) & (c[:, 1] < 0.80 * hi) & (hi > 0.45)] *= (0.76, 0.68, 0.70)
    c[(c[:, 0] == hi) & (c[:, 1] < 0.50 * hi) & (hi < 0.45)] *= (0.80, 0.66, 0.68)
    return c


_reds = _game((0.72, 0.58, 0.60))


def _stucco(c):
    """The game's warm sun turns pale stucco tan: beside the Delano, as in Street View, the walls are a paler
    off-white and the recessed middle a neutral grey."""
    c = _reds(c)
    hi, lo = c.max(1), c.min(1)
    plain = lo > 0.68 * hi
    c[plain & (hi > 0.55)] *= (1.03, 1.07, 1.13)
    c[plain & (hi > 0.30) & (hi <= 0.55)] *= (0.97, 1.05, 1.22)
    return c.clip(0, 0.95)


GAME_TINT = {"Stucco": _stucco, "Enamel": _game((0.76, 0.62, 0.64), (0.75, 0.85, 0.8)), "Fabric": _game((0.7, 0.6, 0.6)), "Stone": _paving}


def lights():
    """16: floods up the two side blocks and a dimmer one up the middle, the two names' washes, the cupola, the
    porch, the lobby, the terraces, the palms, the figure, the pool."""
    q = deco.Lights()
    white, warm = (236, 242, 255), (255, 212, 158)
    for x in (4.0, W - 4.0):
        q.rect((x, -2.6, 9.1), (0, 0.30, 1), 3.6, 0.25, white, 65, 38.0)
    q.rect((C, -3.4, 9.1), (0, 0.42, 1), 4.0, 0.2, (255, 244, 226), 22, 32.0)
    q.rect((C, 0.55, 40.55), (0, 0.62, 1), 4.6, 0.12, (206, 224, 255), 10, 7.0)
    q.point((C, 4.75, 46.6), (255, 238, 196), 60, 6.0)
    q.rect((AX, -6.3, 9.1), (0, 1, 0.12), 5.4, 0.12, white, 13, 6.5)
    q.down(AX, -3.0, 7.05, 5.0, 2.4, warm, 150, 8.0)
    for x in (7.0, 20.7):
        q.down(x, -2.8, 7.30, 3.0, 2.0, warm, 70, 7.5)
    q.rect((AX, 1.2, 4.6), (0, -1, -0.2), 3.6, 3.0, warm, 60, 7.0)
    for x, y in ((10.2, -18.6), (18.2, -18.9)):
        q.rect((x, y, 0.95), (0, 0.35, 1), 0.5, 0.4, (226, 255, 150), 26, 6.0)
    q.rect((14.0, -20.6, 0.95), (0, 0.45, 1), 0.4, 0.3, (255, 236, 200), 16, 6.0)
    q.rect((15.7, 80.0, 0.40), (0, 0, 1), 4.0, 50.0, (90, 214, 226), 90, 9.0)
    q.point((11.6, 60.0, 3.0), warm, 60, 9.0)
    q.point((11.6, 90.0, 3.0), warm, 60, 9.0)
    return q


DATES = [(12.0, 50.6, 1.12), (12.1, 58.4, 1.05), (11.9, 66.3, 1.15), (12.1, 74.1, 1.08), (11.9, 82.0, 1.12), (12.1, 90.2, 1.04), (12.0, 98.3, 1.10),
         (19.9, 54.2, 1.10), (20.1, 62.5, 1.15), (19.9, 70.4, 1.05), (20.1, 78.6, 1.12), (19.9, 86.7, 1.08), (20.1, 95.0, 1.12), (20.0, 103.2, 1.05)]
COCOS = [(27.6, 58.0, 1.9), (27.9, 74.0, 2.1), (27.4, 91.0, 1.9), (26.6, 108.0, 2.1), (10.2, 125.6, 2.0), (24.6, 124.0, 2.2), (2.4, 107.6, 1.8)]


def props():
    """The court's palms, the game's own (the street's are in the model)."""
    out = [deco.palm(x, y, round(1.25 * k, 3), 53 * i % 360, 0.40, date=True) for i, (x, y, k) in enumerate(DATES)]
    return out + [deco.palm(x, y, k, 71 * i % 360, 0.35) for i, (x, y, k) in enumerate(COCOS)]


def build():
    return deco.load(__name__, lights(), props())
