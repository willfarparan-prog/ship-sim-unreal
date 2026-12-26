"""The Apache 47's shape, shared by the Blender model and the sim's figures.

Sources
  - Apache 47 listings (boats.com, 1994 "Fire Water" and the 47 Tomahawk): 47 ft 2 in
    overall, 8 ft 2 in beam. Deep V (boats.com, powerboat.news on Hull #001).
  - Photo 1 (the user's): #69 in the air, starboard side, bow right. Its camera is about
    10 degrees above the boat: with a 24 degree deadrise the brown bottom then shows 17 px
    below the chine at the transom, which is what the photo has. side() and photo()
    are that camera, and the sheer, chine, keel, hatch, cowl, screen and livery are read
    through them.
  - Photo 2 (the user's): from above and aft on the port side (29 degrees up, 29 degrees
    off the stern), for the deck: the sloped tail, the inset hatch, the pad, dash and livery.
Estimates: deadrise 24 degrees at the transom; foredeck crown 10 cm; cockpit sole height.

Frame: metres. X forward (bow +X), Y to port, Z up from the keel; x = 0 is the
middle of the hull's length. s runs 0 at the transom to 1 at the bow tip.
"""
import math

FT = 0.3048
L = (47 + 2 / 12) * FT          # 14.38 m overall
B = (8 + 2 / 12) * FT           # 2.49 m at the sheer
X0 = -L / 2                     # the transom

# Deck stations (s), from photo 1.
TAIL = 0.032                    # the sloped tail's top, where the hatch's aft face stands
HATCH_FRONT = 0.186
PAD_AFT, PAD_FRONT = 0.204, 0.278   # the red pad across the boat behind the crew
COCKPIT_FRONT = 0.370           # the dash top, under the screen
COWL_END = 0.447                # where the cowl has faired into the foredeck
SHOULDER = 0.28                 # width of the sloped shoulder inside the sheer
FLOOR = 0.72                    # cockpit sole above the keel
CROWN = 0.10


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def lerp_table(pts, x):
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def spline_table(pts, x):
    """Cubic Hermite through the points (Catmull-Rom slopes): no kinks."""
    n = len(pts)
    x = min(max(x, pts[0][0]), pts[-1][0])
    i = max(0, min(n - 2, next((k for k in range(n - 1) if x <= pts[k + 1][0]), n - 2)))

    def slope(k):
        a, b = pts[max(k - 1, 0)], pts[min(k + 1, n - 1)]
        return (b[1] - a[1]) / (b[0] - a[0])
    (x0, y0), (x1, y1) = pts[i], pts[i + 1]
    h = x1 - x0
    t = (x - x0) / h
    return ((2 * t ** 3 - 3 * t * t + 1) * y0 + (t ** 3 - 2 * t * t + t) * h * slope(i)
            + (-2 * t ** 3 + 3 * t * t) * y1 + (t ** 3 - t * t) * h * slope(i + 1))


def x_of(s):
    return X0 + s * L


def s_of(x):
    return (x - X0) / L


def half_beam(s):
    """Half breadth at the sheer."""
    if s <= 0.45:
        return B / 2 * (0.935 + 0.065 * smooth(0.0, 0.42, s))
    u = (s - 0.45) / 0.55
    return B / 2 * max(1 - u ** 1.85, 0.0) ** 0.62


# Read off photo 1: low at the stern, highest at 70-85% of the length, easing down to the bow.
SHEER = [(0.0, 1.285), (0.2, 1.47), (0.4, 1.675), (0.55, 1.82), (0.70, 1.905), (0.85, 1.90), (1.0, 1.83)]
DEADRISE = [(0.0, 24.0), (0.2, 25.0), (0.4, 27.6), (0.64, 32.5), (0.76, 38.0), (0.86, 41.5), (1.0, 46.0)]


def sheer(s):
    return spline_table(SHEER, s)


def keel(s):
    """The keel line: straight to 62% of the length, then up the raked stem to the bow tip."""
    if s <= 0.62:
        return 0.0
    return sheer(1.0) * ((s - 0.62) / 0.38) ** 2.75


def deadrise(s):
    return math.radians(spline_table(DEADRISE, s))


def chine_half(s):
    return 0.905 * half_beam(s)


def chine(s):
    """Height of the chine: the line between the brown bottom and the yellow topsides."""
    return min(keel(s) + chine_half(s) * math.tan(deadrise(s)), sheer(s) - 0.004)


# --- the deck moulding ------------------------------------------------------------

# Height of the shoulder's inner edge over the sheer: the tail's slope, the shoulder beside the
# hatch and cockpit, the cowl's peak under the screen, then its fairing into the foredeck.
RAISE = [(0.0, 0.0), (TAIL, 0.21), (0.2, 0.25), (0.28, 0.34), (COCKPIT_FRONT, 0.45), (COWL_END, 0.0), (1.0, 0.0)]


def shoulder(s):
    return min(SHOULDER, 0.6 * half_beam(s))


def moulding(s, y):
    """Height of the one-piece deck moulding at (s, y)."""
    b = max(half_beam(s), 1e-4)
    u = max(b - abs(y), 0.0) / max(shoulder(s), 1e-4)
    e = 0.14
    g = u if u < 1 - e else (1.0 if u > 1 + e else u - (u - 1 + e) ** 2 / (4 * e))
    t = min(abs(y) / b, 1.0)
    r = lerp_table(RAISE, s)
    if s > COCKPIT_FRONT - 0.001:           # ease the cowl's foot into the deck
        f = min(max((COWL_END + 0.02 - s) / (COWL_END + 0.02 - COCKPIT_FRONT), 0.0), 1.0)
        r = RAISE[4][1] * (f * 0.55 + 0.45 * f * f * (3 - 2 * f)) * (1 if f > 0 else 0)
    crown = CROWN * smooth(0.24, 0.44, s) * min(1.0, b / 0.6)
    return sheer(s) + r * g + crown * (1 - t * t)


def lid_edge(s):
    """Height of the hatch lids' outer edges (photo 1)."""
    return 1.78 + 0.96 * (s - TAIL)


# --- photo 1's camera -------------------------------------------------------------

PX_PER_M = 60.3                 # 867 px from the transom's middle (x 131) to the bow tip (x 998)
ELEV = math.radians(10.0)


def side(s, y, z):
    """A point on the starboard side (y = metres outboard of the centreline) to photo 1's pixels."""
    px = 131 + 6.5 * y + s * 867
    return px, 430 - 0.0105 * (px - 122) - PX_PER_M * (z * math.cos(ELEV) - y * math.sin(ELEV))


def photo(px, py):
    """Photo 1's pixel to (s, z) on the hull's side."""
    yb = B / 2
    for _ in range(12):
        s = (px - 131 - 6.5 * yb) / 867
        up = (430 - 0.0105 * (px - 122) - py) / PX_PER_M
        z = (up + yb * math.sin(ELEV)) / math.cos(ELEV)
        sc = min(max(s, 0.0), 1.0)
        zc, zs = chine(sc), sheer(sc)
        h = min(max((z - zc) / max(zs - zc, 0.01), 0.0), 1.0)
        yb = chine_half(sc) + (half_beam(sc) - chine_half(sc)) * h
    return s, z


if __name__ == "__main__":
    # The model's own lines through the photo's camera against the lines read off the photo.
    def worst(name, pts, f):
        out = []
        for px, py in pts:
            s = (px - 137) / 867
            for _ in range(8):
                y, z = f(min(max(s, 0), 1))
                s = (px - 131 - 6.5 * y) / 867
            out.append((px, py, round(side(s, *f(min(max(s, 0), 1)))[1] - py, 1)))
        print(name, out)
    worst("sheer", [(138, 364), (295, 353), (400, 345), (460, 340), (560, 331), (720, 321), (831, 318), (998, 311)],
          lambda s: (half_beam(s), sheer(s)))
    worst("chine", [(141, 413), (306, 408), (469, 403), (680, 395), (788, 384), (876, 367), (939, 351)],
          lambda s: (chine_half(s), chine(s)))
    worst("keel", [(141, 430), (460, 427), (560, 425), (720, 417), (774, 415.6), (883, 387), (963, 341)], lambda s: (0.0, keel(s)))
