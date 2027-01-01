"""The Celino, 640 Ocean Drive, Miami Beach: Henry Hohauser's Park Central Hotel
(1937), renamed in 2021, as it is today: white wings, a lavender-grey middle
between two cobalt pylons, a cobalt band over the cafe that still reads "PARK
CENTRAL HOTEL".

Its measurements, and where they come from:
  - the footprint: OpenStreetMap way 255394411 ("Park Central Hotel"). A
    rectangle 15.20 m along Ocean Drive by 36.4 m deep;
  - the front: a recent straight-on photograph of the Celino (a Facebook post,
    found by an image search; seen, not copied). It gives the widths as
    fractions of the frontage, today's colours and the cafe. The wings are
    0.26 of the front each, the pylons 0.053, the middle 0.38. The storeys
    (seven: a tall ground floor, then 3.05 m) and the details come from the
    Commons photographs "Park Central Hotel (Miami Beach).jpg" and "Miami
    Beach - Park Central Hotel (2011).jpg": the ledges, the corner windows, the
    vertical "PARK CENTRAL" on the south side. How far things stand out is an
    estimate, and so is the ground floor's height;
  - the night: a recent night photograph. Blue floodlights wash the cobalt
    pylons from the third floor up, and the oval on top glows blue. The three
    portholes glow warm, the letters cyan-white, and the ground floor is washed
    magenta and cyan.
Symmetric about the middle window.
"""
import math

import numpy as np

import parts
from kit import Mesh, arc
from letters import channel_letter, lay_out

# --- Measurements (m) --------------------------------------------------------------
W = 15.20          # the front on Ocean Drive (OSM)
D = 36.37
XC = W / 2
WALL_T = 0.30

PORCH = 0.45       # the terrace (cafe) floor above the sidewalk
PORCH_OUT = 4.4    # how far it comes out
LOGGIA = 1.6       # the ground floor's glass, behind its columns
G_TOP = 4.30       # the ground floor (estimate)
PITCH = 3.05       # the storeys above it
F2 = (G_TOP, G_TOP + PITCH)          # the cobalt band: the second floor
RIBBON = (4.95, 6.65)                # the wings' ribbon windows on it
LEVELS = [F2[1] + PITCH * k for k in range(5)]   # floors 3 to 7
ROOF = F2[1] + 5 * PITCH             # 22.7
PARAPET = ROOF + 1.30                # the wings' top: 24.0
PYLON_TOP = PARAPET + 0.60
MIDDLE_TOP = PARAPET + 0.30
POLE_TOP = 28.0

# Across the front (fractions of the frontage, from the photograph).
WING = 0.258 * W                      # 3.93
PYLON = 0.053 * W                     # 0.81
MID = (WING + PYLON, W - WING - PYLON)
# The middle's three columns of windows: narrow ones by the pylons, a wider one
# in the middle, white fins between them with chevrons.
MID_W = MID[1] - MID[0]
NARROW = (0.20, 0.28)                 # fractions of the middle
FIN = (0.31, 0.40)
CENTRE_WIN = (0.43, 0.57)
WIN_W = 1.73                          # the wings' pairs of casements (0.44 of a wing)
# How far each stands out from the wings' face (estimates).
MID_Y, PYLON_Y, FIN_Y = 0.35, -0.25, 0.15

# --- Colours (sRGB) -----------------------------------------------------------------
WHITE = (243, 243, 239)
LAVENDER = (158, 148, 206)
COBALT = (38, 88, 206)
COBALT_LIGHT = (60, 110, 255)         # the stripe down each pylon
FRAME = (240, 240, 238)
GLASS = (118, 132, 140)
LETTER = (196, 234, 246)              # the letters by day: pale aqua
NEON_CYAN = (150, 225, 255)
NEON_BLUE = (40, 90, 255)
WARM = (255, 200, 150)
BULB = (255, 178, 105)
CANVAS = (246, 245, 240)
RAIL = (34, 34, 36)
PAVING = (168, 162, 150)
TERRAZZO = (214, 208, 196)
STEP = (214, 212, 206)


def mx(f):
    """A fraction of the middle, as x."""
    return MID[0] + MID_W * f


def casement(m, x0, x1, z0, z1, y=0.0, panes=2, deep=WALL_T * 0.6):
    parts.window(m, x0, x1, z0, z1, panes, "front", y, FRAME, WHITE, deep, GLASS)


def wings(m):
    """The wings: white, a pair of casements a floor with a ledge under and over
    each, the corner windows on the sides, two discs at the top."""
    for x0, x1 in ((0.0, WING), (W - WING, W)):
        xc = (x0 + x1) / 2
        holes = [[(xc - WIN_W / 2, z + 0.85), (xc - WIN_W / 2, z + 2.40), (xc + WIN_W / 2, z + 2.40), (xc + WIN_W / 2, z + 0.85)]
                 for z in LEVELS]
        m.slab_y([(x0, F2[1]), (x1, F2[1]), (x1, PARAPET), (x0, PARAPET)], 0.0, WALL_T, "Stucco", WHITE, 0.25, holes=holes)
        for z in LEVELS:
            casement(m, xc - WIN_W / 2, xc + WIN_W / 2, z + 0.85, z + 2.40)
            # Ledges the width of the wing, under the sill and over the head.
            m.box((x0 - (0.25 if x0 == 0 else 0.0), -0.28, z + 0.70), (x1 + (0.25 if x1 == W else 0.0), 0.0, z + 0.82), "Stucco", WHITE, 0.3)
            m.box((x0, -0.12, z + 2.50), (x1, 0.0, z + 2.58), "Stucco", WHITE, 0.3)
        for dx in (-0.65, 0.65):  # the discs on the parapet
            m.slab_y(arc(xc + dx, PARAPET - 0.55, 0.22, 0, 360, 18)[:-1], -0.08, 0.0, "Stucco", WHITE, 0.3)
    # The corner windows round onto the north side (the south side has the sign).
    for face, at in (("north", W),):
        for z in LEVELS:
            parts.window(m, 0.5, 1.6, z + 0.85, z + 2.40, 2, face, at, FRAME, WHITE, -0.015, GLASS)


def band(m):
    """The second floor: cobalt across the middle with three portholes and the
    letters; on the wings a cobalt spandrel under a ribbon window."""
    z0, z1 = F2
    # The wings.
    for x0, x1 in ((0.0, WING), (W - WING, W)):
        m.slab_y([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], 0.0, WALL_T, "Stucco", WHITE, 0.25,
                 holes=[[(x0 + 0.35, RIBBON[0]), (x0 + 0.35, RIBBON[1]), (x1 - 0.35, RIBBON[1]), (x1 - 0.35, RIBBON[0])]])
        casement(m, x0 + 0.35, x1 - 0.35, RIBBON[0], RIBBON[1], panes=5)
        m.box((x0, -0.04, z0), (x1, 0.0, RIBBON[0] - 0.06), "Stucco", COBALT, 0.12)
        m.box((x0, -0.30, z1 - 0.12), (x1, 0.0, z1), "Stucco", WHITE, 0.3)
    # The middle, pylons and all: cobalt, with three portholes.
    holes = [arc(XC + dx, 6.45, 0.36, 0, -360, 24)[:-1] for dx in (-1.0, 0.0, 1.0)]
    m.slab_y([(WING, z0), (W - WING, z0), (W - WING, z1), (WING, z1)], -0.10, WALL_T, "Stucco", COBALT, 0.12, holes=holes)
    for dx in (-1.0, 0.0, 1.0):
        ring = arc(XC + dx, 6.45, 0.44, 0, 360, 28)[:-1]
        inner = arc(XC + dx, 6.45, 0.36, 0, -360, 24)[:-1]
        m.slab_y(ring, -0.18, -0.10, "Stucco", WHITE, 0.3, holes=[inner])
        m.slab_y(arc(XC + dx, 6.45, 0.36, 0, 360, 24)[:-1], 0.10, 0.12, "Neon", WARM, 0.5)  # the lit glass
    letters(m)


def letters(m):
    """PARK CENTRAL HOTEL across the band: pale aqua letters, cyan-white neon."""
    sw = 0.15
    glyphs, w = lay_out("PARK CENTRAL HOTEL", sw, gap=0.10, wide=0.70)
    h = min(0.62, 6.4 / w)
    xs = XC - w * h / 2
    zb = 4.95
    for ox, strokes in glyphs:
        place = lambda u, v, d, ox=ox: (xs + (ox + u) * h, -0.10 - d, zb + v * h)
        channel_letter(m, strokes, place, 0.06, LETTER, NEON_CYAN, sw, 0.011)


def vertical_sign(m):
    """PARK CENTRAL down the south side by the front corner, on a cobalt strip."""
    sw = 0.15
    h, pitch = 0.78, 0.86
    top = PARAPET - 1.2
    word = "PARKCENTRAL"
    y0 = 0.55
    m.box((-0.06, y0 - 0.12, top - pitch * len(word) - 0.15), (0.0, y0 + 0.82, top + 0.15), "Stucco", COBALT, 0.12)
    for i, ch in enumerate(word):
        if i == 4:
            continue  # (a gap between the words)
        glyphs, w = lay_out(ch, sw, wide=0.72)
        k = i - 1 if i > 4 else i
        zb = top - pitch * (k + 1) - (0.3 if i > 4 else 0.0)
        for ox, strokes in glyphs:
            place = lambda u, v, d, w=w, zb=zb: (-0.06 - d, y0 + 0.35 - (u - w / 2) * h, zb + v * h)
            channel_letter(m, strokes, place, 0.06, LETTER, NEON_CYAN, sw, 0.011)


def middle(m):
    """The middle from the third floor up: the lavender wall set back, its three
    columns of windows, the white fins with chevrons, the cobalt pylons standing
    out either side, the oval on top."""
    z0 = F2[1]
    wins = [(mx(NARROW[0]), mx(NARROW[1])), (mx(CENTRE_WIN[0]), mx(CENTRE_WIN[1])), (mx(1 - NARROW[1]), mx(1 - NARROW[0]))]
    holes = [[(a, z + 0.85), (a, z + 2.40), (b, z + 2.40), (b, z + 0.85)] for a, b in wins for z in LEVELS]
    m.slab_y([(MID[0], z0), (MID[1], z0), (MID[1], MIDDLE_TOP), (MID[0], MIDDLE_TOP)], MID_Y, MID_Y + WALL_T,
             "Stucco", LAVENDER, 0.25, holes=holes)
    for a, b in wins:
        for z in LEVELS:
            casement(m, a, b, z + 0.85, z + 2.40, MID_Y, panes=1 if b - a < 0.7 else 2)
    # The white fins, with a chevron at each floor's spandrel.
    for f0, f1 in (FIN, (1 - FIN[1], 1 - FIN[0])):
        a, b = mx(f0), mx(f1)
        m.box((a, FIN_Y, z0), (b, MID_Y, MIDDLE_TOP - 0.2), "Stucco", WHITE, 0.25)
        c = (a + b) / 2
        for z in LEVELS:
            m.slab_y([(a + 0.06, z + 0.55), (c, z + 0.78), (b - 0.06, z + 0.55), (b - 0.06, z + 0.40), (c, z + 0.63), (a + 0.06, z + 0.40)],
                     FIN_Y - 0.03, FIN_Y, "Stucco", LAVENDER, 0.3)
    # The pylons: cobalt, with a lighter stripe, from the band to above the parapet.
    for x0 in (WING, W - WING - PYLON):
        m.box((x0, PYLON_Y, z0), (x0 + PYLON, MID_Y, PYLON_TOP), "Stucco", COBALT, 0.12)
        xc = x0 + PYLON / 2
        # (an LED strip: it glows blue at night, as in the night photograph)
        m.box((xc - 0.12, PYLON_Y - 0.03, z0 + 0.5), (xc + 0.12, PYLON_Y, PYLON_TOP - 0.25), "Neon", COBALT_LIGHT, 0.5)
        # The little grille at its foot, where the floodlight sits.
        m.box((xc - 0.22, PYLON_Y - 0.10, z0 + 0.10), (xc + 0.22, PYLON_Y, z0 + 0.55), "Stucco", WHITE, 0.3)
    # The parapet's coping over the wings, and the oval over the middle.
    for x0, x1 in ((0.0, WING), (W - WING, W)):
        m.box((x0 - 0.03, -0.05, PARAPET - 0.08), (x1 + 0.03, 0.35, PARAPET), "Stucco", WHITE, 0.3)
    ov = [(XC + 0.85 * math.cos(t), MIDDLE_TOP + 0.42 + 0.32 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 32)[:-1]]
    m.slab_y(ov, MID_Y - 0.15, MID_Y + 0.10, "Stucco", WHITE, 0.3)
    m.tube([(x, MID_Y - 0.18, z) for x, z in ov + [ov[0]]], 0.02, "Neon", NEON_BLUE, 1.0, sides=6)
    m.tube([(XC, MID_Y + 0.3, MIDDLE_TOP + 0.74), (XC, MID_Y + 0.3, POLE_TOP)], 0.04, "Paint", (200, 200, 198), 0.3, sides=8)


def body(m):
    """The rest: seven storeys back to the alley, windows down both sides."""
    back = MID_Y + WALL_T + 0.05
    m.prism([(0, back), (W, back), (W, D), (0, D)], 0.0, ROOF, "Stucco", WHITE, 0.4, bottom=False)
    for x0, x1 in ((0.0, WALL_T), (W - WALL_T, W)):
        m.box((x0, 0.0, G_TOP), (x1, back, PARAPET), "Stucco", WHITE, 0.4)
    m.box((0.0, 2.0, ROOF), (W, D, ROOF + 1.0), "Stucco", WHITE, 0.4, skip=("-z",))
    rows = [(PORCH + 1.0, 3.6), RIBBON] + [(z + 0.85, z + 2.40) for z in LEVELS]
    for face, at in (("south", 0.0), ("north", W)):
        for y in np.arange(3.6, D - 1.5, 3.2):
            for z0, z1 in rows:
                parts.window(m, y, y + 1.1, z0, z1, 2, face, at, FRAME, WHITE, -0.015, GLASS)
    m.box((XC - 2.0, D * 0.55, ROOF + 1.0), (XC + 2.0, D * 0.55 + 4.5, ROOF + 3.6), "Stucco", WHITE, 0.5, skip=("-z",))


def ground_floor(m):
    """The ground floor: square columns along the front, glass behind; the
    entrance in the middle under its marquee; the terrace out to the railing."""
    m.box((0.0, LOGGIA, 0.0), (W, LOGGIA + WALL_T, G_TOP), "Stucco", WHITE, 0.3)
    for a, b in ((0.5, MID[0] - 0.3), (MID[1] + 0.3, W - 0.5)):
        parts.window(m, a, b, PORCH + 0.1, 3.6, 3, "front", LOGGIA, FRAME, None, 0.0, GLASS)
    parts.window(m, XC - 1.3, XC + 1.3, PORCH, 3.6, 3, "front", LOGGIA, FRAME, None, 0.0, GLASS)
    m.box((0.0, 0.0, G_TOP - 0.3), (W, LOGGIA, G_TOP), "Stucco", WHITE, 0.3)
    for x in (0.25, WING - 0.1, MID[0] + PYLON + 0.2, MID[1] - PYLON - 0.2, W - WING + 0.1, W - 0.25):
        m.box((x - 0.25, 0.0, 0.0), (x + 0.25, 0.5, G_TOP - 0.3), "Stucco", WHITE, 0.3)
    # The marquee over the entrance, cobalt-edged.
    m.box((WING, -1.9, 3.85), (W - WING, 0.0, 4.15), "Stucco", WHITE, 0.3)
    m.box((WING, -1.95, 3.85), (W - WING, -1.85, 4.15), "Stucco", COBALT, 0.12)
    # The terrace, the steps, the black railing.
    m.box((0.0, -PORCH_OUT, 0.0), (W, LOGGIA, PORCH - 0.02), "Stucco", WHITE, 0.45)
    m.box((0.02, -PORCH_OUT + 0.02, PORCH - 0.02), (W - 0.02, LOGGIA, PORCH), "Stone", TERRAZZO, 0.15)
    s0, s1 = XC - 1.4, XC + 1.4
    for i in range(2):
        m.box((s0, -PORCH_OUT - 0.32 * (2 - i), 0.0), (s1, -PORCH_OUT, PORCH * (i + 1) / 3), "Stone", STEP, 0.3)
    y = -PORCH_OUT + 0.06
    top = PORCH + 0.95
    for x0, x1 in ((0.05, s0), (s1, W - 0.05)):
        m.box((x0, y - 0.03, top - 0.05), (x1, y + 0.03, top), "Paint", RAIL, 0.4)
        m.box((x0, y - 0.02, PORCH + 0.10), (x1, y + 0.02, PORCH + 0.14), "Paint", RAIL, 0.4)
        for x in np.arange(x0, x1, 0.12):
            m.box((x - 0.008, y - 0.008, PORCH + 0.1), (x + 0.008, y + 0.008, top - 0.05), "Paint", RAIL, 0.4)
        for x in np.linspace(x0, x1, max(2, int((x1 - x0) / 1.6) + 1)):
            m.box((x - 0.03, y - 0.03, PORCH), (x + 0.03, y + 0.03, top + 0.03), "Paint", RAIL, 0.4)


def street_level(m):
    m.box((-1.5, -9.0, 0.0), (W + 1.5, 0.0, 0.04), "Stucco", PAVING, 0.95)
    m.box((-0.05, -0.05, -0.8), (W + 0.05, D, 0.0), "Stucco", (176, 172, 164), 0.9, skip=("-z",))


def cafe(m):
    """White market umbrellas over the terrace with warm lamps, the bistro sets,
    planters at the foot of the steps."""
    for cx in (1.8, 4.6, W - 4.6, W - 1.8):
        for cy in (-1.3, -3.4):
            parts.umbrella(m, cx, cy, 1.15, PORCH, WARM, CANVAS, BULB, lumens=120)
            for dx, dy, yaw in ((-0.60, 0.20, 10), (0.62, -0.22, 195)):
                m.props.append({"kind": "BistroSet", "at": [cx + dx, cy + dy, PORCH], "yaw": yaw + (cx * 13 + cy * 7) % 30, "scale": 1.0})
    for x in (XC - 1.9, XC + 1.9):
        m.props.append({"kind": "StonePlanter", "at": [x, -PORCH_OUT - 0.5, 0.04], "yaw": 0, "scale": 1.0})
        m.props.append({"kind": "TropicalPlants_17", "at": [x, -PORCH_OUT - 0.5, 0.66], "yaw": 40 if x < XC else 200, "scale": 0.36})


def street(m):
    """A coconut palm at the kerb at each end, clear of the middle."""
    for x, y, yaw, scale in ((-0.8, -8.0, 40, 2.3), (W + 0.8, -8.1, 210, 2.2)):
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm", "at": [x, y, -0.25], "yaw": yaw, "scale": scale})


def lighting(m):
    """The night photograph: blue floods up the pylons, the oval's blue, the
    letters' spill, magenta and cyan under the ground floor, warm umbrellas."""
    z0 = F2[1]
    for x0 in (WING, W - WING - PYLON):
        xc = x0 + PYLON / 2
        m.box((xc - 0.18, PYLON_Y - 0.16, z0 + 0.56), (xc + 0.18, PYLON_Y - 0.10, z0 + 0.62), "Neon", NEON_BLUE, 0.5)
        m.light(kind="rect", at=[xc, PYLON_Y - 0.25, z0 + 0.65], aim=[0, 0.04, 1], width=0.8, height=0.1,
                colour=[40, 80, 255], lumens=200, reach=18.0, barn=0.6)
    m.light(kind="point", at=[XC, MID_Y - 0.8, MIDDLE_TOP + 0.4], colour=list(NEON_BLUE), lumens=60, reach=3.0)
    m.light(kind="rect", at=[XC, -0.9, 5.3], aim=[0, 1, 0], width=6.4, height=0.9, colour=list(NEON_CYAN),
            lumens=60, reach=3.0, barn=0.0)
    # The ground floor: magenta on the wings' side, cyan at the entrance.
    for xc in (WING / 2, W - WING / 2):
        m.box((xc - WING / 2 + 0.3, 0.02, G_TOP - 0.34), (xc + WING / 2 - 0.3, 0.08, G_TOP - 0.30), "Neon", (255, 40, 170), 0.5)
        m.light(kind="rect", at=[xc, 0.3, G_TOP - 0.4], aim=[0, 0.6, -1], width=WING - 0.6, height=0.2,
                colour=[255, 40, 170], lumens=380, reach=5.0, barn=0.2)
    m.box((MID[0] + 0.3, -1.85, 3.82), (MID[1] - 0.3, -1.80, 3.85), "Neon", (60, 200, 255), 0.5)
    m.light(kind="rect", at=[XC, -0.9, 3.75], aim=[0, 0, -1], width=MID_W, height=1.6, colour=[60, 200, 255],
            lumens=320, reach=4.5, barn=0.2)
    # The vertical sign's spill on the side.
    m.light(kind="rect", at=[-0.7, 0.95, PARAPET - 6.0], aim=[1, 0, 0], width=0.8, height=9.0, colour=list(NEON_CYAN),
            lumens=90, reach=2.5, barn=0.0)


PREVIEWS = {
    "front": dict(eye=(XC, -100, 12.0), at=(XC, 0, 12.0), fov=16, night=False),
    "threequarter": dict(eye=(-16, -26, 2.0), at=(XC + 1, 2, 12.0), fov=60, night=False),
    "night": dict(eye=(W + 9, -24, 1.8), at=(XC, 2, 12.0), fov=60, night=True),
}

# How bright the lit neon is (M_LandmarkNeon's Brightness).
NEON_BRIGHTNESS = 9.0


def build():
    m = Mesh()
    body(m)
    wings(m)
    band(m)
    middle(m)
    vertical_sign(m)
    ground_floor(m)
    street_level(m)
    cafe(m)
    street(m)
    lighting(m)
    return m


TERRACE_OUT = PORCH_OUT + 1.0

# Where it stands (OSM way 255394411, game metres: x east, z south): the front's corners.
SITE = {
    "front_south": [-1446.57, -1496.15],
    "front_north": [-1443.19, -1510.97],
}
