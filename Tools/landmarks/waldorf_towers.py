"""Waldorf Towers Hotel, 860 Ocean Drive, on the corner of 9th Street (Albert Anis, 1937).

WHAT THE PICTURES SHOW (looked at and measured only; nothing of theirs is used as a texture)
 Google Street View, all August 2026 unless said:
  A  pano lVUqqu5Az7SCDgrDSk8iLw  @25.7789858,-80.1309637  in front of the left end of the porch
  D  pano -8YYe_AXWPccD7H0FVm-Tw  @25.7792616,-80.1309018  across 9th Street, on the corner: the best one
  S1 pano CPJh4UFCzGg8YTToABVOpg  @25.7792203,-80.1311303  9th Street, near the side door
  S2 pano QQm3RHhUHKdiElNYDfnSkw  @25.7792357,-80.1312324  9th Street, square on to the middle of the side
  K1 pano x_Y8dmq_imrE8XmXMMLfXA  @25.7791736,-80.1314428  Ocean Court (the alley), October 2025
  K2 pano 42SBPPC7tuj4KI6z-vxzyQ  @25.779082,-80.1314683   the alley, south half, October 2025
  B  drone sphere by Felix Mizioznikov @25.7791117,-80.1309167, October 2022: roof, lantern, front square on
 Night: waldorftowersmiami.com's own picture (aqua washes, magenta porch, amber lantern) and
 Instagram/Facebook ones of 2026 (blue washes, red neon signs, magenta porch, lantern lit blue-white).

 COLOURS TODAY (sunlit, then judged for shade): walls white; ledges, copings and the double band
 deep orange (230, 140, 76); drum flutes, pilaster returns and the whole ground floor peach
 (245, 188, 143); window frames pale grey-white; sign letters red neon in grey metal channels;
 awning pale grey-green and white stripes; balusters white.
 FRONT, left to right: white wall with two windows a floor; pilaster (peach on its faces);
 reeded centre bay with one wide window (3rd floor: a moulded orange sill under it, reeding below);
 pilaster; white wall with one window; the round corner: reeded peach drum with a curved pair
 of windows each floor, glass block band at the parapet, the lantern above.
 Ledge at each floor's window heads, running round both streets; under the 2nd floor windows a
 double orange moulding that turns the corner and stops 2.05 m along 9th Street; then the sign
 WALDORF TOWERS HOTEL, an orange-edged canopy, a striped awning, the porch: fat slab-like white
 balusters under a white rail, fluted peach columns, a raised floor.
 9TH STREET: porch opening, narrow window over glass block, picture window, narrow window over
 glass block, side door up four steps under a half-dome awning; behind: rows of paired windows and
 small bathroom windows, basement shop windows at the walk (OPEN 24HRS, FRUIT SALAD, FRESH
 SANDWICHES, COFFEE ESPRESSO), WALDORF TOWERS in grey letters (red neon) on the parapet.
 ALLEY: white over peach; rounded orange hoods over paired windows, a middle stair bay with open
 landings and white bars, two iron gates, meters, conduit.

HOW IT WAS MEASURED
 One camera a pano was solved over all its views (numpy least squares; W and D from the map's
 outline are the scale, the cars' places relative to each other a soft hold). Error, pixels of a
 1547 x 784 view: 9th Street S1 1.5 (58 points), S2 1.3 (58), S2 turned 1.8 (27); front A 3.1;
 corner D 2.5 to 3.2 at 18 degrees of view, up to 10 at the far left of the front, where Google's
 own stitching bends (4 at 45 degrees). z = 0 is the sidewalk at the foot of the 9th Street wall
 (0.66 above the zero of the solve). Below, S = from S1/S2, D = from D, A, B likewise, "est" = judged.
"""
import deco

# --- Sizes, metres (x from the front's left corner, y into the lot, z from the sidewalk) ---------
W, D = 13.84, 38.48                     # the map's outline (way 380861939)
RECESS = (0.97, 10.42, 29.35)           # its light court on the south side: x, from y, to y
JOG = -0.50                             # the back part stands this far past the front's south corner
SOFFIT = (4.23, 7.45, 10.48)            # undersides of the ledges = window heads, 1st to 3rd floor (S, A, D)
LEDGE_H = (0.22, 0.22, 0.27)            # ledge edges (S2)
LEDGE_OUT = 0.38                        # 2nd and 3rd floor ledges (S2 0.36, A 0.42)
SILL = (2.56, 5.80, 8.87)               # window sills (S)
SILL_BATH = (3.19, 6.43, 9.49)          # the small bathroom windows' (S)
H = 13.20                               # parapet (D 13.15, A 13.2, S 13.3)
PILASTER_TOP, REED_TOP = 13.45, 13.50   # the front's pilasters and reeded middle stand higher (D, A)
ROOF = 11.95                            # est: roof deck behind the parapet
R_CORNER = 1.50                         # the round corner (drum seams at x 12.35 and y 1.58: D)
R_BASE = 0.50                           # the wall under the 2nd floor windows turns tighter (D)
FRONT = dict(A=(0.97, 2.39), B=(2.91, 4.32), C=(5.82, 7.66), E=(9.62, 11.15))    # front windows, x (A, B, D)
PIL_L, PIL_R = (4.76, 5.74), (7.86, 8.92)                                        # pilasters (B, A)
PIL_OUT = 0.10                          # (D: its return shows 0.09)
SIDE = [(2.79, 4.19), (6.76, 7.70), (9.24, 11.10), (13.53, 15.37), (16.80, 18.66), (22.44, 24.30), (25.76, 27.61), (31.13, 33.01), (35.07, 36.89)]   # 9th Street windows, y (S)
BATH = [(5.45, 5.92), (20.30, 20.77), (28.74, 29.25)]                            # bathroom windows (S)
MOULD = (5.52, 5.80, 2.05)              # double orange moulding: foot, top, its end along 9th Street (S1, D)
BLOCKS = (12.38, 12.95)                 # glass block at the head of the drum (D)
CROWN = (12.96, 13.18, 1.98)            # orange ledge under the lantern: foot, top, radius about LANTERN (D)
LANTERN = (12.40, 1.47)                 # its middle (D and B crossed)
LANTERN_R = dict(base=1.71, glass=1.64, ledge=2.05)                              # (D)
LANTERN_Z = dict(pane=13.62, head=14.97, soffit=15.24, ledge=15.47, top=15.78)   # (D, dome from B)
POSTS = 16                              # panes round the lantern (counted, 22.5 degrees each)
CANOPY = dict(z0=4.24, z1=4.45, front=1.00, side=1.13, left=1.15, end=8.45)      # orange canopy edge: out from each wall, its end along 9th Street (A x D, S1 x D)
AWNING = dict(z=3.16, front=1.85, side=1.55, left=1.85, valance=0.26, end=8.58, stripe=0.098)            # its lower edge (A x D, S1 x D; +-0.15)
PORCH = dict(floor=0.58, y=-1.46, back=1.84, left=-1.70, rail=1.25, stair=(5.85, 8.45))   # (D, A; back wall = the pier's edge: D)
SIDE_DOOR = (9.04, 10.98, 3.22)         # recess: y from, to, head (S1, D)
NARROW = ((2.42, 3.47), (6.45, 7.50))   # ground floor sashes over glass block (D, S1): 1.12 to 1.64 block, to 3.23 sash
PICTURE = (3.93, 5.96, 1.61, 3.25)      # picture window (S1; its head is behind the awning)
BASEMENT = [(13.52, 15.38, "OPEN 24HRS"), (16.76, 18.67, "FRUIT SALAD"), (22.43, 24.32, "FRESH SANDWICHES"), (25.76, 27.64, "COFFEE ESPRESSO")]   # z 0.35 to 1.34 (S2)
MARKET = (35.10, 36.74, 0.33, 1.17)     # FRESH MARKET board (S2)
# Both signs: one plain bold grotesque, every letter on one line and of one height. Single letters measured in A
# (W .68, A .52, L .36, D .47, O .48, R .45, F .36, T .45 m wide, word gap .25): Arial Bold to 2 %.
SIGN_FONT = "Arial Bold.ttf"
SIGN_FRONT = dict(x0=2.06, x1=12.04, z0=4.45, h=0.51, y=-1.06)                   # y: the letters' faces (A x D, gap 0.05)
SIGN_SIDE = dict(y0=6.10, y1=13.70, z0=12.23, h=0.64)                            # letters narrowed to 0.87 (D on x = W)

# --- Solved cameras, in this frame --------------------------------------------------------------------
CAMERAS = dict(
    D=dict(eye=(32.228, -10.734, 1.978), yaw=-0.981, pitch=0.2016, roll=0.0007, fov=45, size=(1547, 784)),
    A=dict(eye=(-0.021, -11.245, 1.712), yaw=0.144, pitch=0.3726, roll=-0.0076, fov=75, size=(1547, 784)),
    A_porch=dict(eye=(-0.021, -11.245, 1.712), yaw=0.3206, pitch=0.0773, roll=-0.009, fov=40, size=(1547, 784)),
    S1=dict(eye=(23.02, 10.831, 1.826), yaw=-1.3288, pitch=0.2807, roll=0.0024, fov=75, size=(1547, 784)),
    S2=dict(eye=(22.69, 21.348, 1.834), yaw=-1.5891, pitch=0.2815, roll=0.0015, fov=75, size=(1547, 784)),
    B=dict(eye=(10.803, -17.827, 15.098), yaw=0.0669, pitch=-0.1039, roll=-0.0762, fov=55, size=(1547, 784)),
    B_lantern=dict(eye=(10.803, -17.827, 15.098), yaw=0.1059, pitch=0.074, roll=-0.074, fov=22, size=(1547, 784)))

# --- Colours (Aug 2026, from peach against white in the same light) -----------------------------------
WHITE, ORANGE, PEACH, DRUM = (246, 245, 240), (230, 140, 76), (245, 188, 143), (247, 212, 176)
PILASTER, REED = (250, 244, 235), (249, 246, 240)      # almost white today (cream in 2022)
FRAME = (204, 206, 204)
CANVAS, STRIPE = (242, 243, 238), (176, 187, 181)
WALK = (208, 170, 156)
RED, AQUA, MAGENTA = (255, 38, 24), (24, 158, 255), (250, 44, 208)     # RGB strips: blue in 2026's posts

# --- Place in the game --------------------------------------------------------------------------------------
OSM_WAYS = [380861939]
SITE = {"front_south": [-1381.61, -1798.05], "front_north": [-1378.59, -1811.56], "back_hint": [-1400.0, -1806.0]}
FOOTPRINT = None                        # (the game reads rectangles: the front, the light court's length, the back)
FOOTPRINTS = [[0.0, 0.0, W, RECESS[1]], [RECESS[0], RECESS[1], W, RECESS[2]], [JOG, RECESS[2], W, D]]
LOT = (-1.9, -9.2, 17.9, D)             # x0, y0, x1, y1 paved: to both game kerbs
SUN = (112.0, 46.0)                     # the panos' morning sun: on the front, grazing 9th Street
NEON_BRIGHTNESS = 9.0


# Street furniture on 9th Street, from D's ground points and D x S1: (x, y)
LAMP_POST, HYDRANT = (15.93, 5.93, 7.1), (16.25, 1.05)
# Single coconut palms: foot x, y, height of the crown, (lean x, y), length of a frond
PALM = (16.2, 3.35, 6.1, (-0.45, 0.1), 2.9)            # in the hedge bed on 9th Street (D)
PALM_FIG = (8.99, -5.86, 10.5, (2.36, 0.76), 3.5)      # beside the fig: trunk and crown crossed from A and D (they agree to 0.5 m)
PALM_LEFT = (-3.79, -3.56, 10.9, (-1.05, -0.65), 3.5)  # on the walk before the neighbour, Caffe Milano (A x D up to 5.5 m, its crown A)
# The strangler fig: trunk crossed from A and D; crown fitted to its right edge in D and its left edge in A, top and foot from D
FIG = dict(x=9.2, y=-6.65, h=9.9, spread=5.2, lean=(1.6, -1.3), depth=0.60)
HEDGE = (15.35, 1.75, 17.15, 4.75)


def lights():
    """16 lights: the blue strips on the ledges and the moulding (reach covers half their length too: the game cuts
    a light off at that distance from its middle), the round corner's own, the porch's magenta,
    the front sign's red, the side door, the lantern."""
    q = deco.Lights()
    r = (W - R_CORNER * 0.29) + 0.24        # on the corner's ledges, out from the drum
    for z, lm in ((CANOPY["z1"] + 0.10, 62), (SOFFIT[1] + LEDGE_H[1] + 0.07, 56), (SOFFIT[2] + LEDGE_H[2] + 0.07, 52)):
        q.wash(0.3, 12.2, z, AQUA, lm, out=0.33, reach=10.0)
        for y0, y1 in ((1.7, 19.2), (19.4, 37.0)):
            q.rect((W + 0.33, (y0 + y1) / 2, z), (-0.42, 0, 1), y1 - y0, 0.08, AQUA, lm * 1.45, 13.0)
        if z > 5:                             # (at canopy height the two long strips already meet there)
            q.rect((r, R_CORNER * 0.29 - 0.24, z), (-0.33, 0.33, 1), 1.5, 0.08, AQUA, lm * 0.17, 5.0)
    q.wash(0.3, 12.2, MOULD[1] + 0.07, AQUA, 50, out=0.33, reach=10.0)     # the moulding shades the 2nd floor: own strip
    q.rect(((SIGN_FRONT["x0"] + SIGN_FRONT["x1"]) / 2, -1.35, 4.72), (0, 1, 0), 9.8, 0.3, RED, 12, 7.0)
    q.down(6.6, 0.2, 4.1, 12.6, 2.2, MAGENTA, 260, 10.0)
    q.point((LANTERN[0], LANTERN[1], 14.4), (206, 226, 255), 90, 6.0)
    q.down(W + 0.45, 10.0, 3.5, 0.9, 1.5, deco.SOFT, 55, 4.5)
    return q


def props():
    """None: the two palms are single-trunked and stand where the real ones do, so they are in the
    model (the game's coconut palm mesh is a pair of trunks)."""
    return []


def build():
    return deco.load(__name__, lights(), props())
