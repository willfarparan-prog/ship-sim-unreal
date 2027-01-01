"""Hotel Victor, 1144 Ocean Drive (L. Murray Dixon, 1937; the south wing and its court joined to it later).

Today's look, from Google Street View, August 2026, eight panoramas: in front of the tower (S2, S3, S4), of the
south wing (S5, S6), of the cafe garden (S1), at the corner of 12th Street (N1) and in 12th Street (ZN); the roofs
and the pool deck from Google's satellite picture (2026). Looked at and measured only.
Camera solve: 169 picks, eight panoramas in one fit, 2.9 px rms on 1546 x 784 pictures. Its scale comes from the
panoramas' own positions (they agree within 0.25 m over 60 m) and the tower's right corner at the map's x = 43.66.
The map draws the front 1.4 m too wide: the wing's left corner lies at x = 1.40, so the front is 42.26 m, not 43.66
(with that, the wing's storeys come out as high as the tower's, 2.9 to 3.0 m, and both bays lie in one plane).
Night: Alamy, Dreamstime and Instagram pictures of the hotel by night: orange strips on every ledge that light the
wall over them, pale blue letters, white discs, a warm porch. The strengths are judged.
Not seen, so a guess: the west side (the alley), the wing's south side behind its front 3 m, what is on the roofs.

Frame: x along the front from the map's left corner, y into the lot, z up from the sidewalk, metres.
"""
import deco

W, D, H = 43.66, 39.0, 27.3

# --- The tower (S2 x S3 x S5 x N1) ---------------------------------------------------------------------
PYLON = dict(x0=31.40, x1=33.03, y0=-1.16, y1=2.50, top=27.30, grooves=((31.77, 31.95), (32.09, 32.24), (32.39, 32.54)))
BAY = dict(x0=33.03, x1=42.06, y=-0.706, z0=3.99, z1=22.05)
BAND = [(5.62, 6.85), (8.48, 9.77), (11.45, 12.72), (14.40, 15.67), (17.37, 18.61), (20.50, 21.71)]      # floors 2 to 7: the ribbon of 18 panes
LOW = (5.21, 5.55)                      # floor 2's low lights under it
EYEBROW = [(6.86, 7.13), (9.78, 10.05), (12.73, 13.00), (15.68, 15.95), (18.62, 18.89), (21.72, 22.00)]
EYEBROW_X, EYEBROW_Y = 42.57, -1.16
TOP_FLOOR = dict(z=(24.22, 25.10), x=((33.21, 34.79), (36.64, 38.21), (40.11, 41.68)))                      # floor 8, set back to y = 0
ROOF_SLAB = dict(z=(25.14, 25.70), x1=44.15, y=-0.74)
RINGS = dict(x=42.87, r=0.38, z=(6.26, 9.12, 12.10, 15.02, 18.03, 21.13))
CANOPY = dict(z0=3.77, z1=3.99, y=-2.22, x0=30.70, x1=44.42, yl=1.9, yr=6.9)
# HOTEL VICTOR: letter, left and right edge; feet at z, on the canopy's edge
LETTERS = dict(z=4.06, h=0.745, y0=-1.93, y1=-2.06, x=(
    ("H", 33.04, 33.73), ("O", 33.96, 34.73), ("T", 34.99, 35.51), ("E", 35.70, 36.23), ("L", 36.49, 36.88),
    ("V", 37.51, 38.14), ("I", 38.41, 38.61), ("C", 38.88, 39.39), ("T", 39.61, 40.12), ("O", 40.33, 41.10), ("R", 41.36, 42.03)))
SIDE_NAME = dict(south=(-0.66, (24.84, 23.38, 22.13, 20.88, 19.49, 18.18)), north=(1.30, (22.35, 20.55, 18.45, 16.50, 14.70, 12.85)))    # y, centres z
SOUTH = [(2.82, 3.60, 0), (4.67, 5.00, 1), (7.00, 8.70, 0), (10.76, 11.09, 1), (12.20, 13.82, 0), (15.55, 17.20, 0), (19.29, 19.74, 1), (20.86, 22.50, 0), (23.85, 25.70, 0),
         (27.6, 28.05, 1), (29.6, 31.3, 0), (33.2, 34.9, 0)]                                              # the last three: est, after the others
SOUTH_Z = [(5.42, 6.80), (8.33, 9.72), (11.27, 12.66), (14.20, 15.56), (17.02, 18.42), (20.08, 21.52), (23.43, 24.80)]
SOUTH_LEDGE = [7.02, 9.95, 12.88, 15.80, 18.75, 21.80, 25.13]                                                # their tops
NORTH = [(11.13, 11.62, 1), (12.58, 14.33, 0), (16.00, 17.74, 0), (19.75, 20.27, 1), (21.36, 23.08, 0), (24.49, 26.24, 0), (27.36, 27.74, 1), (29.79, 31.58, 0), (32.77, 33.12, 1), (33.95, 35.72, 0)]
NORTH_Z = [(5.35, 6.75), (8.30, 9.70), (11.24, 12.64), (14.20, 15.60), (17.17, 18.57), (20.15, 21.55)]
NORTH_LEDGE = [7.05, 10.04, 12.98, 15.92, 18.89, 22.02]
NORTH_SMALL = [(3.10, 4.08), (4.76, 5.72), (6.74, 7.68)]                                                       # three a floor in the plain front part
# --- The south wing and the court (S5 x S6 x S4 x S3) -------------------------------------------------------------
WING = dict(x0=1.40, pier=4.15, x1=10.40, y=-0.80, ypier=-0.25, top=17.14, pier_top=19.30, out=11.97, ledge_y=-1.30, ledge_x=3.50)
WING_Z = [(5.69, 6.75), (8.52, 9.575), (11.39, 12.45), (14.30, 15.345)]
WING_LEDGE = [(6.78, 7.12), (9.62, 9.96), (12.50, 12.84), (15.40, 15.74)]                                           # and the court's balcony slabs
COURT = dict(edge=25.6, wall=27.2, roof=(15.40, 16.55), shop=1.93, deck=4.70, rail=5.65)

# --- Solved cameras ------------------------------------------------------------------------------------------------
CAMERAS = dict(
    S3=dict(eye=(32.098, -12.636, 1.942), yaw=0.14561, pitch=0.43006, roll=-0.00292, fov=75, size=(1401, 795)),
    S3low=dict(eye=(32.098, -12.636, 1.942), yaw=-0.41156, pitch=0.09800, roll=0.00107, fov=50, size=(1401, 795)),
    S5=dict(eye=(12.069, -12.393, 1.893), yaw=-0.08425, pitch=0.34079, roll=-0.00168, fov=75, size=(1401, 795)),
    S6=dict(eye=(2.814, -12.249, 1.792), yaw=0.32642, pitch=0.34926, roll=0.00027, fov=75, size=(1401, 795)),
    S4low=dict(eye=(22.026, -12.552, 1.928), yaw=0.02602, pitch=0.02737, roll=0.00161, fov=50, size=(1546, 784)),
    N1=dict(eye=(62.564, -9.482, 1.926), yaw=-0.80579, pitch=0.35117, roll=0.00230, fov=75, size=(1401, 795)),
    ZN=dict(eye=(67.926, 25.588, 1.920), yaw=-1.76749, pitch=0.38685, roll=-0.00008, fov=75, size=(1401, 795)))

# --- Colours -----------------------------------------------------------------------------------------------------------
WALL = (246, 244, 237)
GREY = (150, 150, 148)                  # the grooves, the canopy's soffit, the porch's piers
WALK = (198, 134, 110)                  # brick red concrete
BLUE = (126, 164, 224)                   # umbrellas
LIME = (156, 190, 84)                   # the cafe's
AMBER, SKY = (255, 112, 24), (150, 208, 255)
LETTER_GLOW = (194, 220, 255)          # pale blue by night, near white by day

# --- Place in the game ------------------------------------------------------------------------------------------------
OSM_WAYS = [301712972]
SITE = {"front_south": [-1308.40, -2141.21], "front_north": [-1299.00, -2183.85], "back_hint": [-1330.0, -2167.0]}
FOOTPRINT = None                        # wing, back, tower, the shops under the pool deck, the cafe
FOOTPRINTS = [[1.4, -0.8, 11.0, D], [11.0, 26.4, 31.4, D], [31.4, -0.7, W, D], [11.0, 2.0, 31.4, 26.4], [45.5, 7.0, 57.5, 27.0]]
LOT = (-1.6, -8.9, 62.9, D)             # from Casa Casuarina's lot (its edge lies at -1.7) to 12th Street's kerb; the Tides' begins at 91
SUN = (110.0, 47.0)
NEON_BRIGHTNESS = 7.0


def _game(blues, greens, reds):
    """The game's sun washes strong colours out: deepen the blue, lime and red ones, leave the pale ones."""
    def tint(c):
        c, hi, lo = c.copy(), c.max(1), c.min(1)
        strong = lo < 0.45 * hi
        b, g, r = (strong & (c[:, k] == hi) for k in (2, 1, 0))
        r = r & (c[:, 1] < 0.45 * hi)
        for m, t in ((b, blues), (g, greens), (r, reds)):
            c[m] *= t
        return c
    return tint


GAME_TINT = {"Fabric": _game((0.38, 0.48, 0.70), (0.55, 0.66, 0.36), (0.55, 0.30, 0.30)), "Enamel": _game((0.55, 0.62, 0.80), (1, 1, 1), (0.58, 0.28, 0.33))}



def _paving(c):
    """The brick red walk and steps go salmon in the game's sun."""
    c, hi = c.copy(), c.max(1)
    c[(c[:, 0] == hi) & (c[:, 1] < 0.50 * hi) & (c[:, 2] > 0.18 * hi) & (c[:, 2] < 0.55 * hi)] *= (0.50, 0.34, 0.36)       # (not the kerb's yellow)
    return c


GAME_TINT["Stone"] = _paving


def lights():
    """16: an orange strip on each of the tower's six eyebrows and the wing's four, the name's own light, the porch,
    the terrace, the shops, the pool, the cafe."""
    q = deco.Lights()
    for _, z in EYEBROW:
        q.wash(33.2, 42.0, z + 0.06, AMBER, 42, out=0.36, reach=7.5, y=BAY["y"])       # reach counts from the middle: past the ends
    for _, z in WING_LEDGE:
        q.wash(4.2, 10.4, z + 0.06, AMBER, 30, out=0.36, reach=6.0, y=WING["y"])
    q.spill(33.0, 42.0, 4.5, SKY, 18, out=1.0, reach=6.5, y=BAY["y"])
    warm = (255, 206, 150)
    q.down(37.8, 0.2, 3.70, 9.0, 2.0, warm, 170, 6.5)
    q.point((39.4, -3.9, 2.0), warm, 70, 5.5)
    q.down(18.6, 0.8, 3.62, 13.0, 1.2, warm, 150, 7.0)
    q.rect((19.1, 15.5, 5.2), (0, 0.3, 1), 5.0, 9.0, (110, 220, 235), 130, 13.0)
    q.point((52.0, 1.5, 2.6), warm, 110, 9.0)
    return q


def props():
    """The cafe garden's date palms, the game's own."""
    return [deco.palm(49.9, -0.8, 1.75, 20, -0.05, date=True), deco.palm(57.0, -0.75, 1.75, 140, -0.05, date=True), deco.palm(58.6, 9.6, 1.6, 250, -0.05, date=True)]


def build():
    return deco.load(__name__, lights(), props())
