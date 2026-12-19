"""The Breakwater Hotel, 940 Ocean Drive, Miami Beach (1939, Anton Skislewicz):
three white floors banded in blue either side of a central tower whose two
angled blue fins spell BREAKWATER, as it stands today.

Sources
  OpenStreetMap way 380875541 (footprint and place).
  Google Street View, August 2026, three cameras at 940-948 Ocean Drive, used
  to measure only (no textures are taken): the cameras were fitted to points on
  the front, the front view unwarped into an elevation and the tower's corners
  triangulated. The front is symmetric to about 0.1 m.
  Wikimedia Commons: "Breakwater Hotel Miami 2.jpg" (2003) for how the tower is
  built, "Ocean drive - miami beach - florida.jpg" (alyssa BLACK, CC BY-SA 2.0)
  for the neon at night.
Estimates: everything behind the front (side and back windows, the roof), the
porch and ground floor behind the cafe umbrellas, and how far the awnings reach.
"""
import math

import numpy as np

import parts
from kit import Mesh
from letters import channel_letter, glyph

W = 25.87                      # the front, corner to corner (OSM, checked in Street View)
D = 37.9                       # to the back (OSM)
XC = W / 2                     # the axis: every front dimension below is mirrored on it

# The plan (OSM): the south side steps in for a light court.
PLAN = [(0.0, 0.0), (W, 0.0), (W, D), (-1.8, D), (-1.8, 25.3), (9.3, 25.3), (9.3, 14.65), (0.0, 14.65)]

PORCH = 0.6                    # the porch floor above the sidewalk
PORCH_BACK = 3.0               # the ground floor's glass, back under the upper floors
SOFFIT = 3.7                   # the porch's ceiling
ROOF = 10.3
PARAPET = 11.9

# The wings, as distances out from the axis (the unwarped elevation).
TOWER = 3.1                    # the tower's half width
NARROW = (3.12, 4.88)          # the single window beside the tower
INNER = (5.85, 8.55)           # three casements
OUTER = (9.10, 12.62)          # four casements
NARROW_Z = ((4.90, 6.86), (8.05, 9.88))
GROUP_Z = ((5.33, 6.80), (8.40, 9.84))
BROW_Z = ((6.86, 7.18), (9.86, 10.30))     # the eyebrow over each floor
BROW_OUT = 0.45
SILL_Z = ((5.02, 5.28), (8.08, 8.32))
CANOPY_Z = (14.05, 14.36)      # the rooftop shades beside the tower
CANOPY_OUT = 5.72

# The tower (triangulated from two cameras).
FIN_IN = (0.33, -1.08)         # each fin face's edges in plan: (out from the axis, y)
FIN_OUT = (1.50, -0.65)
FIN_Z = (10.0, 21.25)
# The white shoulders behind the fins: (from, to, top, front y).
SHOULDERS = ((1.50, 2.00, 20.0, -0.55), (2.00, 2.52, 17.1, -0.50), (2.52, 3.10, 14.9, -0.45))
LETTER_TOP, LETTER_H, LETTER_PITCH = 20.45, 0.75, 1.035

# The sign standing on the middle awning.
SIGN_W, SIGN_Z, SIGN_H, SIGN_Y = 5.80, 3.80, 0.58, -1.40
AWNING_OUT = 1.45

# Colours (sRGB), from the August 2026 views.
WHITE = (244, 243, 238)
TRIM = (240, 239, 233)
BLUE = (66, 108, 176)
DEEP_BLUE = (44, 82, 158)
CREAM = (232, 216, 150)
FRAME = (236, 237, 236)
GLASS = (132, 150, 160)
RAIL = (214, 216, 216)
LETTER = (222, 228, 236)
LETTER_EDGE = (150, 160, 180)

# The neon (the night photograph): blue letters, amber strips up the fins,
# white lines up the tower's edges.
NEON_BLUE = (50, 120, 255)
NEON_AMBER = (255, 168, 24)
NEON_WHITE = (235, 240, 255)
LED_BLUE = (60, 70, 255)
WARM = (255, 190, 122)

SIGN = "BREAKWATER"

CLEAN = 0.14                   # Stucco's stain


def stucco(m, lo, hi, colour=WHITE, alpha=CLEAN):
    m.box(lo, hi, "Stucco", colour, alpha)


def both(x0, x1):
    """A span x0..x1 out from the axis, on each side: [(lo x, hi x, side)]."""
    return [(XC - x1, XC - x0, -1), (XC + x0, XC + x1, 1)]


def face_frame(side, inner=FIN_IN, outer=FIN_OUT):
    """An angled face of the tower's prow: (origin, along, out, length); along
    runs left to right as seen from the street."""
    a = np.array([XC + side * inner[0], inner[1], 0.0])
    b = np.array([XC + side * outer[0], outer[1], 0.0])
    p, q = (a, b) if side > 0 else (b, a)
    along = q - p
    length = float(np.linalg.norm(along))
    along /= length
    out = np.array([along[1], -along[0], 0.0])
    return p, along, out, length


def on_face(frame):
    p, along, out, _ = frame
    return lambda u, z, d: tuple(p + along * u + out * d + np.array([0.0, 0.0, z]))


def quad_block(m, place, u0, u1, z0, z1, d0, d1, mat, colour, alpha):
    """A box in a face's own frame: u along, z up, d out."""
    c = [place(u, z, d) for d in (d0, d1) for z in (z0, z1) for u in (u0, u1)]
    for i, j, k, l in ((4, 5, 7, 6), (1, 0, 2, 3), (0, 4, 6, 2), (5, 1, 3, 7), (2, 6, 7, 3), (0, 1, 5, 4)):
        m.quad(c[i], c[j], c[k], c[l], mat, colour, alpha)


def casements(m, x0, x1, z0, z1, panes):
    """A group of steel casements in its opening: glass, frames and the three
    glazing bars across each light that the hotel's windows have."""
    parts.window(m, x0, x1, z0, z1, panes, "front", 0.0, FRAME, None, 0.14, GLASS)
    for k in (0.25, 0.47, 0.84):
        z = z0 + (z1 - z0) * k
        m.box((x0, 0.095, z - 0.012), (x1, 0.14, z + 0.012), "Paint", FRAME, 0.4)


def body(m):
    """The mass behind the front: the porch's back wall below, the floors above,
    the roof."""
    low = [(x, max(y, PORCH_BACK)) for x, y in PLAN]
    m.prism(low, 0.0, SOFFIT, "Stucco", WHITE, CLEAN)
    up = [(x, max(y, 0.28)) for x, y in PLAN]
    m.prism(up, SOFFIT, ROOF, "Stucco", WHITE, CLEAN)
    m.prism(up, ROOF, ROOF + 0.05, "Stucco", (176, 178, 176), 0.4)
    # The parapet round the sides and back, with its rail on the sides.
    ring = PLAN[1:] + PLAN[:1]
    for (ax, ay), (bx, by) in zip(PLAN[1:], ring[1:]):
        if ay == 0.0 and by == 0.0:
            continue
        ax2, ay2, bx2, by2 = ax, max(ay, 0.28), bx, max(by, 0.28)
        lo = (min(ax2, bx2) - 0.12, min(ay2, by2) - 0.12, ROOF)
        hi = (max(ax2, bx2) + 0.12, max(ay2, by2) + 0.12, PARAPET - 0.35)
        stucco(m, lo, hi)
    # A stair house and a lift head back on the roof.
    stucco(m, (17.2, 6.0, ROOF), (23.6, 11.5, 13.9))
    stucco(m, (17.0, 5.8, 13.9), (23.8, 11.7, 14.1), TRIM)
    stucco(m, (8.0, 27.0, ROOF), (13.0, 31.0, 13.0))


def front_wall(m):
    """The front above the porch with its openings, the parapet with its band
    and rail, and the walls of striped bars beside the tower."""
    holes = []
    for floor in (0, 1):
        for span, z in ((NARROW, NARROW_Z), (INNER, GROUP_Z), (OUTER, GROUP_Z)):
            for x0, x1, _ in both(*span):
                z0, z1 = z[floor]
                holes.append([(x0, z0), (x1, z0), (x1, z1), (x0, z1)])
    m.slab_y([(0.0, SOFFIT), (W, SOFFIT), (W, PARAPET - 0.02), (0.0, PARAPET - 0.02)], 0.0, 0.28,
             "Stucco", WHITE, CLEAN, holes=holes)
    for floor in (0, 1):
        for span, z, panes in ((NARROW, NARROW_Z, 2), (INNER, GROUP_Z, 3), (OUTER, GROUP_Z, 4)):
            for x0, x1, _ in both(*span):
                casements(m, x0, x1, z[floor][0], z[floor][1], panes)
        # The blue pier between the two groups, and the blue sill band under them.
        z0, z1 = GROUP_Z[floor]
        for x0, x1, _ in both(INNER[1], OUTER[0]):
            stucco(m, (x0, -0.03, z0 - 0.05), (x1, 0.02, z1 + 0.02), BLUE, 0.12)
        for x0, x1, _ in both(5.72, 12.78):
            stucco(m, (x0, -0.10, SILL_Z[floor][0]), (x1, 0.02, SILL_Z[floor][1]), BLUE, 0.12)
    # Three bars, cream and blue, under each narrow window.
    for base in (4.10, 7.18):
        for x0, x1, _ in both(TOWER, 5.22):
            for k, colour in enumerate((BLUE, CREAM, BLUE, CREAM, BLUE)):
                z = base + k * 0.145
                stucco(m, (x0, -0.09 if k % 2 == 0 else -0.04, z), (x1, 0.02, z + 0.135), colour, 0.12)
    # The eyebrows, turning the corners.
    for z0, z1 in BROW_Z:
        for x0, x1, side in both(TOWER, XC + BROW_OUT):
            stucco(m, (x0, -BROW_OUT, z0 + 0.07), (x1, 0.04, z1), BLUE, 0.12)
            stucco(m, (x0 + 0.04, -BROW_OUT + 0.04, z0), (x1 - 0.04, 0.04, z0 + 0.07), TRIM)
            cx0, cx1 = (W, W + BROW_OUT) if side > 0 else (-BROW_OUT, 0.0)
            stucco(m, (cx0, 0.04, z0 + 0.07), (cx1, 2.95, z1), BLUE, 0.12)
    # The parapet's blue band and cap, and the pipe rail above.
    for x0, x1, side in both(5.74, XC + 0.02):
        stucco(m, (x0, -0.07, 10.85), (x1, 0.02, 11.20), BLUE, 0.12)
        stucco(m, (x0 - 0.02, -0.04, PARAPET - 0.10), (x1, 0.32, PARAPET), TRIM)
    for x0, x1, side in both(5.60, 12.80):
        for z in (12.22, 12.56):
            m.tube([(x0, 0.10, z), (x1, 0.10, z)], 0.028, "Paint", RAIL, 0.3, sides=6)
        n = int((x1 - x0) / 1.15) + 1
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            m.tube([(x, 0.10, PARAPET), (x, 0.10, 12.64)], 0.030, "Paint", RAIL, 0.3, sides=6)
    for x in (0.10, W - 0.10):
        for z in (12.22, 12.56):
            m.tube([(x, 0.10, z), (x, 9.0, z)], 0.028, "Paint", RAIL, 0.3, sides=6)
        for y in np.arange(0.1, 9.1, 1.5):
            m.tube([(x, y, PARAPET - 0.35), (x, y, 12.64)], 0.030, "Paint", RAIL, 0.3, sides=6)


def striped_walls(m):
    """Beside the tower above the third floor: a wall of alternating blue and
    cream bars, and a flat shade over a roof terrace on a thin post."""
    for x0, x1, side in both(TOWER, 5.30):
        stucco(m, (x0, 0.02, ROOF), (x1, 0.45, 13.02))
        z, k = BROW_Z[1][1], 0
        while z < 12.9:
            h = 0.17 if k % 2 == 0 else 0.19
            stucco(m, (x0, -0.10 if k % 2 == 0 else -0.03, z), (x1, 0.03, min(z + h, 13.02)),
                   BLUE if k % 2 == 0 else CREAM, 0.12)
            z += h
            k += 1
        stucco(m, (x0 - 0.02, -0.06, 13.02), (x1 + 0.04, 0.50, 13.10), TRIM)
        # The shade and its post.
        sx0, sx1 = (XC + TOWER, XC + CANOPY_OUT) if side > 0 else (XC - CANOPY_OUT, XC - TOWER)
        stucco(m, (sx0, -0.45, CANOPY_Z[0]), (sx1, 2.4, CANOPY_Z[1]), TRIM)
        stucco(m, (sx0, -0.49, CANOPY_Z[1] - 0.09), (sx1 + 0.04 * side, -0.45, CANOPY_Z[1] + 0.02), BLUE, 0.12)
        px = XC + side * 5.12
        m.tube([(px, 0.05, 13.05), (px, 0.05, CANOPY_Z[0])], 0.075, "Paint", FRAME, 0.35, sides=10)
        stucco(m, (sx0, 2.0, ROOF), (sx1, 2.4, CANOPY_Z[0]))


def tower(m):
    """The centre: stepped white shoulders, the two angled blue fins with their
    names, the cream spine between them and, below, the prow with its windows."""
    for side in (-1, 1):
        for x_in, x_out, top, y in SHOULDERS:
            x0, x1 = sorted((XC + side * x_in, XC + side * x_out))
            stucco(m, (x0, y, SOFFIT), (x1, 0.55, top))
            # Flutes: thin cream ribs up the face, their tops stepping like a comb.
            for k, (f, extra) in enumerate(((0.10, 0.22), (0.22, 0.12), (0.34, 0.04))):
                x = XC + side * (x_in + (x_out - x_in) * f)
                stucco(m, (x - 0.022, y - 0.035, SOFFIT + 0.3), (x + 0.022, y, top + extra), CREAM if k != 1 else TRIM, 0.12)
        # Above the prow the space between the shoulders is filled back to the wall.
        x0, x1 = sorted((XC, XC + side * 1.50))
        stucco(m, (x0, -0.45, SOFFIT), (x1, 0.45, FIN_Z[1] - 0.45))
        # The fin: a blue slab on the angled face, a white edge round its top.
        fr = face_frame(side)
        place = on_face(fr)
        length = fr[3]
        quad_block(m, place, 0.0, length, FIN_Z[0], FIN_Z[1], -0.30, 0.0, "Stucco", DEEP_BLUE, 0.10)
        quad_block(m, place, 0.0, length, FIN_Z[1], FIN_Z[1] + 0.07, -0.32, 0.02, "Stucco", TRIM, CLEAN)
        outer_u = length if side > 0 else 0.0
        quad_block(m, place, outer_u - 0.05, outer_u + 0.05, FIN_Z[0], FIN_Z[1] + 0.10, -0.34, 0.03, "Stucco", CREAM, 0.12)
    # The channel between the fins and the round spine that runs the tower's height.
    stucco(m, (XC - FIN_IN[0], -0.88, FIN_Z[0]), (XC + FIN_IN[0], -0.45, 21.0), CREAM, 0.12)
    m.tube([(XC, -1.14, 3.9), (XC, -1.14, 21.65)], 0.065, "Paint", CREAM, 0.45, sides=10)

    # The prow below the fins: a shallow V with a window on each face on two floors.
    prow = [(XC - 1.50, -0.55), (XC, -1.08), (XC + 1.50, -0.55), (XC + 1.50, -0.40), (XC - 1.50, -0.40)]
    m.prism(prow, SOFFIT, FIN_Z[0] - 0.22, "Stucco", WHITE, CLEAN)
    for side in (-1, 1):
        fr = face_frame(side, (0.02, -1.08), (1.50, -0.55))
        place = on_face(fr)
        length = fr[3]
        u0, u1 = (0.12, length - 0.55) if side > 0 else (0.55, length - 0.12)
        for z0, z1 in ((4.95, 6.82), (8.05, 9.62)):
            rng = np.random.default_rng(int(z0 * 100) + side + 7)
            for i in range(2):
                a, b = u0 + (u1 - u0) * i / 2, u0 + (u1 - u0) * (i + 1) / 2
                m.quad(place(a, z0, 0.015), place(b, z0, 0.015), place(b, z1, 0.015), place(a, z1, 0.015),
                       "Glass", GLASS, float(rng.random()))
            for a in (u0, (u0 + u1) / 2, u1):
                quad_block(m, place, a - 0.025, a + 0.025, z0, z1, 0.0, 0.07, "Paint", FRAME, 0.4)
            for k in (0.0, 0.25, 0.47, 0.68, 0.84, 1.0):
                z = z0 + (z1 - z0) * k
                t = 0.025 if k in (0.0, 0.68, 1.0) else 0.012
                quad_block(m, place, u0, u1, z - t, z + t, 0.0, 0.055, "Paint", FRAME, 0.4)
    # V-shaped ledges: under the fins, between the floors and over the awning.
    for z0, z1, tip, wing in ((FIN_Z[0] - 0.25, FIN_Z[0], -1.36, 1.68), (6.90, 7.16, -1.34, 1.64), (4.62, 4.86, -1.28, 1.58)):
        ledge = [(XC - wing, -0.62), (XC, tip), (XC + wing, -0.62), (XC + wing, -0.40), (XC - wing, -0.40)]
        m.prism(ledge, z0, z0 + 0.09, "Stucco", TRIM, CLEAN)
        m.prism(ledge, z0 + 0.09, z1, "Stucco", BLUE, 0.12)


def letter_faces(m):
    """BREAKWATER down each fin: silver channel letters with blue neon in them."""
    sw = 0.17
    for side in (-1, 1):
        fr = face_frame(side)
        place = on_face(fr)
        length = fr[3]
        for i, ch in enumerate(SIGN):
            adv, strokes = glyph(ch, sw, 0.74)
            z0 = LETTER_TOP - LETTER_H - i * LETTER_PITCH
            u0 = (length - adv * LETTER_H) / 2
            channel_letter(m, strokes, lambda u, v, d, u0=u0, z0=z0: place(u0 + u * LETTER_H, z0 + v * LETTER_H, d),
                           0.07, LETTER, NEON_BLUE, sw, 0.017, return_colour=LETTER_EDGE)


def entry_sign(m):
    """The name in standing letters along the front of the middle awning."""
    sw, gap = 0.16, 0.16
    glyphs = [glyph(ch, sw, 0.82) for ch in SIGN]
    total = sum(a for a, _ in glyphs) + gap * (len(SIGN) - 1)
    sx = SIGN_W / total
    x = XC - SIGN_W / 2
    for adv, strokes in glyphs:
        channel_letter(m, strokes, lambda u, v, d, x=x: (x + u * sx, SIGN_Y + 0.08 - d, SIGN_Z + v * SIGN_H),
                       0.08, LETTER, NEON_BLUE, sw, 0.014, return_colour=LETTER_EDGE)
        x += (adv + gap) * sx
    m.tube([(XC - SIGN_W / 2 - 0.1, SIGN_Y + 0.05, SIGN_Z - 0.03), (XC + SIGN_W / 2 + 0.1, SIGN_Y + 0.05, SIGN_Z - 0.03)],
           0.022, "Paint", RAIL, 0.3, sides=6)


def awning(m, x0, x1, canvas, stripe=None):
    """A canvas awning sloping out over the porch front, with its valance."""
    back, front = (0.0, 3.92), (-AWNING_OUT, 3.62)
    m.quad((x0, front[0], front[1]), (x1, front[0], front[1]), (x1, back[0], back[1]), (x0, back[0], back[1]),
           "Fabric", canvas, 0.9)
    bands = ((0.0, 0.34, canvas),) if stripe is None else ((0.0, 0.07, canvas), (0.07, 0.17, stripe), (0.17, 0.34, canvas))
    for a, b, colour in bands:
        m.quad((x0, front[0], front[1] - b), (x1, front[0], front[1] - b), (x1, front[0], front[1] - a), (x0, front[0], front[1] - a),
               "Fabric", colour, 0.9)
    for x in (x0, x1):
        m.tri((x, front[0], front[1]), (x, back[0], back[1]), (x, 0.0, 3.55), "Fabric", canvas, 0.9)
    for x in np.linspace(x0 + 0.05, x1 - 0.05, max(2, int((x1 - x0) / 2.3) + 1)):
        m.tube([(x, 0.0, 3.2), (x, -AWNING_OUT + 0.06, 3.55)], 0.018, "Paint", RAIL, 0.3, sides=5)


def ground_floor(m):
    """The porch: piers, glass doors and windows behind, steps up to the door,
    the blue balustrade with its white rounds, and the awnings over all of it."""
    stucco(m, (0.0, 0.95, 0.0), (XC - 0.75, PORCH_BACK, PORCH), (150, 72, 60), 0.3)
    stucco(m, (XC + 2.25, 0.95, 0.0), (W, PORCH_BACK, PORCH), (150, 72, 60), 0.3)
    stucco(m, (XC - 0.75, 0.95, 0.0), (XC + 2.25, PORCH_BACK, PORCH), (196, 190, 178), 0.3)
    for i in range(3):
        stucco(m, (XC - 0.75, 0.05 + i * 0.30, 0.0), (XC + 2.25, 0.95, PORCH * (i + 1) / 3), (206, 200, 188), 0.3)
    for x in (XC - 0.70, XC + 2.20):
        m.tube([(x, 0.05, 0.95), (x, 0.95, 1.55)], 0.030, "Paint", RAIL, 0.25, sides=8)
        for y, z in ((0.10, 0.2), (0.93, 0.6)):
            m.tube([(x, y, z), (x, y, z + (0.77 if y < 0.5 else 0.95))], 0.022, "Paint", RAIL, 0.25, sides=6)
    # Piers along the porch front.
    for x0, x1, _ in both(2.86, 3.16) + both(5.45, 5.75) + both(8.67, 8.97) + both(XC - 0.32, XC):
        stucco(m, (x0, 0.02, 0.0), (x1, 0.34, SOFFIT))
    stucco(m, (0.0, 0.0, SOFFIT - 0.28), (W, 0.28, SOFFIT + 0.02))
    # The back wall's glass: windows in bays, the doors at the top of the steps.
    rng = np.random.default_rng(940)
    door = (XC - 0.20, XC + 1.70)
    x = 0.35
    while x < W - 0.4:
        w = 1.25
        a, b = x, min(x + w, W - 0.3)
        if not (b > door[0] - 0.1 and a < door[1] + 0.1):
            m.quad((a, PORCH_BACK - 0.02, PORCH + 0.55), (b, PORCH_BACK - 0.02, PORCH + 0.55),
                   (b, PORCH_BACK - 0.02, 3.25), (a, PORCH_BACK - 0.02, 3.25), "Glass", GLASS, float(rng.random()) * 0.5)
            for u in (a, b):
                m.box((u - 0.04, PORCH_BACK - 0.09, PORCH + 0.55), (u + 0.04, PORCH_BACK, 3.25), "Paint", FRAME, 0.4)
            for z in (PORCH + 0.55, 2.55, 3.25):
                m.box((a, PORCH_BACK - 0.08, z - 0.03), (b, PORCH_BACK, z + 0.03), "Paint", FRAME, 0.4)
        x += w + 0.22
    for a, b in ((door[0], (door[0] + door[1]) / 2), ((door[0] + door[1]) / 2, door[1])):
        m.quad((a, PORCH_BACK - 0.02, PORCH), (b, PORCH_BACK - 0.02, PORCH), (b, PORCH_BACK - 0.02, 2.85),
               (a, PORCH_BACK - 0.02, 2.85), "Glass", GLASS, 0.3)
        for u in (a + 0.04, b - 0.04):
            m.box((u - 0.045, PORCH_BACK - 0.10, PORCH), (u + 0.045, PORCH_BACK, 2.85), "Paint", FRAME, 0.4)
        for z in (PORCH + 0.06, 2.45, 2.85):
            m.box((a, PORCH_BACK - 0.10, z - 0.04), (b, PORCH_BACK, z + 0.04), "Paint", FRAME, 0.4)
    # The balustrade: a blue rail on posts, a white round between each pair.
    for x0, x1 in ((0.05, XC - 0.80), (XC + 2.30, W - 0.05)):
        stucco(m, (x0, 0.96, PORCH), (x1, 1.20, PORCH + 0.12), BLUE, 0.12)
        stucco(m, (x0, 0.94, PORCH + 0.55), (x1, 1.22, PORCH + 0.68), BLUE, 0.12)
        n = max(1, int(round((x1 - x0) / 0.62)))
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            stucco(m, (x - 0.06, 1.00, PORCH + 0.12), (x + 0.06, 1.16, PORCH + 0.55), BLUE, 0.12)
            if i < n:
                c = x + (x1 - x0) / n / 2
                m.tube([(c, 1.04, PORCH + 0.335), (c, 1.12, PORCH + 0.335)], 0.16, "Stucco", WHITE, CLEAN, sides=14)
    awning(m, XC - 2.88, XC + 2.88, (52, 96, 180), (238, 238, 234))
    awning(m, XC + 2.95, W - 0.05, (228, 190, 92))
    awning(m, 0.05, XC - 2.95, (170, 192, 160))


def side_walls(m):
    """Plain walls with casements in columns (their places are estimates: the
    side courts can't be seen square on)."""
    # The outer windows turn the front corners, with their blue sills.
    for face, x, out in (("north", W, 1), ("south", 0.0, -1)):
        for floor in (0, 1):
            z0, z1 = GROUP_Z[floor]
            parts.window(m, 0.40, 2.55, z0, z1, 3, face, x, FRAME, None, -0.015, GLASS)
            a, b = sorted((x, x + 0.10 * out))
            stucco(m, (a, -0.05, SILL_Z[floor][0]), (b, 2.70, SILL_Z[floor][1]), BLUE, 0.12)
    for face, x, ys in (("north", W, [5.9 + 3.3 * i for i in range(10)]),
                        ("south", 0.0, [5.9, 9.2, 12.3]),
                        ("south", 9.3, [16.3, 19.6, 22.9]),
                        ("south", -1.8, [27.8, 31.1, 34.4])):
        for y in ys:
            for z0, z1 in ((1.3, 2.9), (4.95, 6.7), (8.05, 9.8)):
                parts.window(m, y - 0.65, y + 0.65, z0, z1, 2, face, x, FRAME, TRIM, -0.015, GLASS)


def rear(m):
    for x in (2.0, 6.5, 11.0, 15.5, 20.0, 23.5):
        for z0, z1 in ((1.3, 2.9), (4.95, 6.7), (8.05, 9.8)):
            m.quad((x + 0.7, D + 0.01, z0), (x - 0.7, D + 0.01, z0), (x - 0.7, D + 0.01, z1), (x + 0.7, D + 0.01, z1),
                   "Glass", GLASS, (x * 0.13 + z0 * 0.41) % 1.0)
            m.box((x - 0.76, D, z0 - 0.08), (x + 0.76, D + 0.12, z0), "Stucco", TRIM, 0.2)


# The cafe's umbrellas along the sidewalk, out from the axis: (x, canvas, its glow).
UMBRELLAS = ((-10.4, (146, 172, 138), (40, 120, 255)), (-7.0, (146, 172, 138), (96, 40, 255)),
             (-2.5, (176, 204, 70), (60, 255, 140)), (3.8, (232, 132, 40), (255, 90, 40)),
             (6.8, (128, 158, 130), (255, 60, 170)), (9.5, (230, 184, 62), (96, 40, 255)),
             (12.1, (30, 32, 36), (40, 160, 255)))


def cafe(m):
    for dx, canvas, glow in UMBRELLAS:
        x = XC + dx
        parts.umbrella(m, x, -3.1, 1.32, 0.0, glow, canvas, WARM, lumens=110)
        for ddx, ddy, yaw in ((-0.55, 0.85, 80), (0.55, -0.95, 260)):
            m.props.append({"kind": "BistroSet", "at": [x + ddx, -3.1 + ddy, 0.0], "yaw": yaw + (dx * 17) % 25, "scale": 1.0})
    for dx in (-8.7, -4.6):
        m.props.append({"kind": "BistroSet", "at": [XC + dx, -2.2, 0.0], "yaw": 95, "scale": 1.0})
    # Tables up on the porch behind the balustrade.
    for dx in (-9.6, -5.6, 5.2, 8.8):
        m.props.append({"kind": "BistroSet", "at": [XC + dx, 1.95, PORCH], "yaw": 90 + (dx * 23) % 30, "scale": 1.0})
    # The white urns at the foot of the steps, and planters along the porch.
    for dx, scale in ((-1.35, 0.42), (2.85, 0.42), (-12.2, 0.34), (-3.4, 0.30), (11.9, 0.34)):
        x = XC + dx
        m.props.append({"kind": "StonePlanter", "at": [x, -0.75, 0.0], "yaw": 0, "scale": 1.0})
        m.props.append({"kind": "TropicalPlants_17", "at": [x, -0.75, 0.62], "yaw": (dx * 71) % 360, "scale": scale})
    # The valet's board by the kerb.
    x = XC + 11.2
    m.box((x - 0.36, -6.02, 0.10), (x + 0.36, -5.96, 1.45), "Enamel", (236, 238, 240), 0.5)
    m.box((x - 0.33, -6.04, 1.08), (x + 0.33, -6.02, 1.36), "Enamel", (34, 80, 160), 0.5)
    for ex in (x - 0.34, x + 0.34):
        m.tube([(ex, -5.99, 0.0), (ex, -5.99, 0.12)], 0.02, "Enamel", (40, 40, 44), 0.5, sides=6)


def street(m):
    """Coconut palms at the kerb, leaving the fins and the sign clear."""
    for dx, y, yaw, scale in ((-12.6, -5.6, 30, 2.0), (10.9, -5.3, 200, 2.2), (14.8, -2.4, 310, 1.8)):
        m.props.append({"mesh": "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm",
                        "at": [XC + dx, y, -0.25], "yaw": yaw, "scale": scale})


def lighting(m):
    """The night photograph: blue letters, amber strips up the fins, white lines
    up the tower, blue light along the eyebrows and the cafe's colours."""
    for side in (-1, 1):
        fr = face_frame(side)
        place = on_face(fr)
        length = fr[3]
        outer, inner = (length + 0.06, -0.04) if side > 0 else (-0.06, length + 0.04)
        for u, d in ((outer, 0.05), (inner, 0.03)):
            m.tube([place(u, FIN_Z[0] + 0.1, d), place(u, FIN_Z[1], d)], 0.028, "Neon", NEON_AMBER, 0.5, sides=6)
        m.tube([(XC + side * 0.17, -0.91, FIN_Z[0] + 0.2), (XC + side * 0.17, -0.91, 20.9)], 0.02, "Neon", NEON_AMBER, 0.5, sides=5)
        # White lines: the shoulders' outer corners.
        for x, y, z0, z1 in ((3.08, -0.50, 4.3, 14.9), (1.53, -0.60, FIN_Z[0], 20.0)):
            m.tube([(XC + side * x, y, z0), (XC + side * x, y, z1)], 0.022, "Neon", NEON_WHITE, 0.5, sides=6)
        # What the strips throw on the white around them.
        for z in (12.6, 16.2, 19.4):
            m.light(kind="point", at=[XC + side * 2.0, -1.25, z], colour=list(NEON_AMBER), lumens=45, reach=3.5)
        m.light(kind="point", at=[XC + side * 3.3, -0.85, 8.4], colour=list(NEON_WHITE), lumens=25, reach=2.5)
        # A shade's down light.
        m.light(kind="point", at=[XC + side * 4.4, 0.2, CANOPY_Z[0] - 0.2], colour=list(WARM), lumens=40, reach=3.0)
    for z in (13.0, 18.0):
        m.light(kind="point", at=[XC, -2.0, z], colour=list(NEON_BLUE), lumens=70, reach=4.0)
    m.light(kind="rect", at=[XC, -2.1, SIGN_Z + 0.35], aim=[0, 1, 0], width=SIGN_W, height=0.6, colour=list(NEON_BLUE),
            lumens=70, reach=2.5, barn=0.0)
    # An LED line along each eyebrow, washing the floor above.
    for i, (z0, z1) in enumerate(BROW_Z):
        for x0, x1, side in both(5.35, 13.0):
            m.box((x0, -BROW_OUT + 0.08, z1), (x1, -BROW_OUT + 0.14, z1 + 0.035), "Neon", LED_BLUE, 0.5)
            m.light(kind="rect", at=[(x0 + x1) / 2, -0.33, z1 + 0.09], aim=[0, 0.55, 1], width=x1 - x0, height=0.1,
                    colour=list(LED_BLUE), lumens=240, reach=3.4, barn=0.2)
    # The porch: warm lamps under its ceiling, and under each awning's edge.
    for x in (2.6, 6.9, XC + 0.7, W - 6.9, W - 2.6):
        m.light(kind="point", at=[x, 1.8, SOFFIT - 0.35], colour=list(WARM), lumens=140, reach=4.5)
    for x0, x1, colour in ((0.3, XC - 3.1, (60, 255, 170)), (XC - 2.6, XC + 2.6, (80, 140, 255)), (XC + 3.1, W - 0.3, (255, 150, 60))):
        m.box((x0, -AWNING_OUT + 0.04, 3.55), (x1, -AWNING_OUT + 0.08, 3.58), "Neon", colour, 0.5)
        m.light(kind="rect", at=[(x0 + x1) / 2, -AWNING_OUT + 0.15, 3.45], aim=[0, 0.25, -1], width=x1 - x0, height=0.2,
                colour=list(colour), lumens=170, reach=4.0, barn=0.2)
    # The palms and the planters, lit from their feet.
    for dx, y in ((-12.6, -5.6), (10.9, -5.3)):
        m.light(kind="rect", at=[XC + dx, y + 0.5, 0.3], aim=[0, -0.1, 1], width=0.3, height=0.3, colour=[140, 60, 255],
                lumens=110, reach=8.0, barn=0.5)
    for dx in (-1.35, 2.85):
        m.light(kind="point", at=[XC + dx, -1.15, 0.9], colour=[60, 255, 120], lumens=60, reach=2.0)


PREVIEWS = {
    "front": dict(eye=(XC, -120, 11.5), at=(XC, 0, 11.5), fov=16, night=False),
    # The Street View camera at 940 Ocean Drive, for laying over its picture.
    "match": dict(eye=(XC + 4.70, -10.71, 1.86), at=(XC + 4.70 + 0.0318, -10.71 + 0.9106, 1.86 + 0.4123),
                  fov=90.7, night=False, size=(1387, 797)),
    "threequarter": dict(eye=(-13, -24, 2.0), at=(XC + 1, 2, 10.5), fov=58, night=False),
    "night": dict(eye=(W + 8, -23, 1.8), at=(XC, 1, 10.5), fov=56, night=True),
}

# How bright the lit neon is (M_LandmarkNeon's Brightness).
NEON_BRIGHTNESS = 7.0


def build():
    m = Mesh()
    body(m)
    front_wall(m)
    striped_walls(m)
    tower(m)
    letter_faces(m)
    ground_floor(m)
    entry_sign(m)
    side_walls(m)
    rear(m)
    cafe(m)
    street(m)
    lighting(m)
    # M_LandmarkPaint's colour is not connected (it renders black): the painted
    # parts go to Enamel, which has it (see post_office.py).
    paint = m.parts["Paint"]
    for have, more in zip(m.parts["Enamel"], paint):
        have.extend(more)
    m.parts["Paint"] = ([], [], [], [])
    return m


LOT = [-1.5, -9.0, W + 1.5, D + 1.0]

# Where it stands (OSM way 380875541, game metres: x east, z south): the front's corners.
SITE = {
    "front_south": [-1362.85, -1889.58],
    "front_north": [-1357.19, -1914.82],
}
