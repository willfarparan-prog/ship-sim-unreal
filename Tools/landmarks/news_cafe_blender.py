"""News Cafe in Blender: see news_cafe.py for sources and sizes.

  Tools/landmarks/bl.sh news_cafe [--reuse] [--draft] [--audit] [--render day front street close night night_street night_close match ...]
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deco_kit  # noqa: E402
import news_cafe as M  # noqa: E402
from deco_kit import *  # noqa: E402,F401,F403
from deco_kit import G, Facet, L, PI, Path, Z, tessellate_polygon, Vector  # noqa: E402

W, D, SL, BR, YB, YS, YG = M.W, M.D, M.SL, M.BR, M.YB, M.YS, M.YG
ROOF, TOP, FLOOR, BASE = M.ROOF, M.TOP, M.FLOOR, M.BASE
WHITE, CREAM, PINKISH, BEIGE = M.WHITE, M.CREAM, M.PINKISH, M.BEIGE
GREEN, DKGREEN, BRGREEN = M.CANVAS_GREEN, M.DARK_GREEN, M.BRIGHT_GREEN
ALU = (226, 228, 226)
INK = (30, 30, 32)
SLAT = (128, 86, 58)
CANE = (190, 150, 96)
WEAVE = (150, 148, 140)
STEEL = (178, 180, 180)
begin(M, seed=800, wall=CREAM, trim=WHITE, frame=ALU, glass=(104, 122, 122), lit=0.42, roof=(216, 214, 206), drips=(9.21, 6.265, 3.44))
RNG = deco_kit.RNG
V3 = lambda x, y, z=0.0: np.array([x, y, z], float)  # noqa: E731

FR = Facet((0, YB), (BR, YB))           # the floors above, front: u = x
EA = Facet((BR, 0), (BR, D))            # the north side: u = y
BK = Facet((BR, D), (0, D))             # the alley: u = BR - x
SO = Facet((0, D), (0, 0))              # 8th Street: u = D - y
F0 = Facet((0, 0), (W, 0))              # the balconies' outer plane: u = x
FG = Facet((0, YG), (BR, YG))           # the cafe's glass front
SU = lambda y: D - y  # noqa: E731
BU = lambda x: BR - x  # noqa: E731


# --- Pieces ---------------------------------------------------------------------------------------------------
def fw(f, u0, u1, z0, z1, holes=(), colour=None, paint=(), d=0.0, step=(0.5, 0.6), foot=True, kind="Stucco", dirt=1.0):
    """A weathered wall on facet f, d out from it."""
    if not hasattr(f, "path"):
        f.path = Path.plan([tuple(f.at(0, 0)[:2]), tuple(f.at(f.L, 0)[:2])], closed=False)
    wall(f.path, u0, u1, z0, z1, holes, colour, paint, kind, d, foot, step=step, dirt=dirt)


def rev(f, u0, u1, z0, z1, d0, d1, colour, top=True, bottom=True, kind="Stucco"):
    """The cheeks, head and foot of an opening from d0 in to d1."""
    c = L(colour)
    f.poly(kind, [(u0, z0, d0), (u0, z0, d1), (u0, z1, d1), (u0, z1, d0)], c, want=(1, 0, 0))
    f.poly(kind, [(u1, z0, d0), (u1, z0, d1), (u1, z1, d1), (u1, z1, d0)], c, want=(-1, 0, 0))
    if bottom:
        f.poly(kind, [(u0, z0, d0), (u1, z0, d0), (u1, z0, d1), (u0, z0, d1)], dirty(colour, 0.15), want=(0, 1, 0))
    if top:
        f.poly(kind, [(u0, z1, d0), (u1, z1, d0), (u1, z1, d1), (u0, z1, d1)], c, want=(0, -1, 0))


def beam(a, b, w, t, colour, kind="Enamel", alpha=0.45):
    """A square bar from a to b, w wide (level) and t deep."""
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    s = np.cross(d, Z) if abs(d[2]) < 0.95 else np.array([1.0, 0, 0])
    s /= np.linalg.norm(s)
    t_ = np.cross(s, d)
    q = [s * w / 2 + t_ * t / 2, -s * w / 2 + t_ * t / 2, -s * w / 2 - t_ * t / 2, s * w / 2 - t_ * t / 2]
    for i in range(4):
        u, v = q[i], q[(i + 1) % 4]
        G.poly(kind, [a + u, a + v, b + v, b + u], colour, alpha, want=u + v)
    G.poly(kind, [a + v for v in q], colour, alpha, want=-d)
    G.poly(kind, [b + v for v in q], colour, alpha, want=d)


def flat(pts, colour, kind="Enamel", alpha=0.4, both=0.0, want=None):
    """One face, or two back to back `both` apart."""
    p = [np.array(q, float) for q in pts]
    n = np.cross(p[1] - p[0], p[2] - p[0])
    n /= np.linalg.norm(n)
    if want is not None and n @ np.array(want, float) < 0:
        n = -n
    G.poly(kind, p, colour, alpha, want=n)
    if both:
        G.poly(kind, [q - n * both for q in p], colour, alpha, want=-n)


def sign(text, place, height, length, font, face, depth=0.001, kind="Enamel", alpha=0.42, slant=0.0):
    """Painted words: the kit's sign() without its sides, which cost ten times the face on small print."""
    tris, _, w = deco_kit._font_shapes(text, font)
    k = length / w
    want = np.array(place(0, 0, 1), float) - np.array(place(0, 0, 0), float)
    for t in tris:
        G.poly(kind, [place(q[0] * k + slant * q[1] * height, q[1] * height, depth) for q in t], face, alpha, want=want)


# --- The lettering: the cafe's own blackletter, drawn after the awning's (outlines in 1/4 pixels of a 15 degree view) ---
_N = [[(110, 155), (72, 171), (47, 152), (42, 126), (60, 100), (95, 83), (130, 84), (158, 100), (200, 146), (250, 201), (292, 252), (330, 289), (366, 311),
       (410, 320), (450, 314), (480, 301), (502, 291), (481, 315), (450, 331), (410, 334), (368, 328), (325, 308), (285, 275), (240, 225), (195, 175), (154, 131), (126, 116), (100, 110), (77, 117), (64, 131), (76, 148)],
      [(124, 104), (158, 130), (161, 240), (213, 262), (185, 290), (162, 275), (140, 262), (105, 281), (118, 255), (141, 238), (135, 180)],
      [(225, 105), (247, 79), (265, 73), (300, 80), (343, 77), (318, 108), (289, 116), (290, 160), (297, 243), (263, 216), (268, 160), (267, 119), (240, 115)]]
_e1 = [[(316, 158), (330, 143), (375, 133), (402, 130), (431, 172), (425, 181), (360, 227), (358, 247), (395, 256), (426, 243), (390, 277), (345, 266), (324, 246), (327, 192)],
       [(357, 163), (357, 214), (401, 181), (376, 148)]]
_w = [[(432, 147), (455, 136), (470, 129), (476, 146), (474, 233), (500, 250), (518, 239), (519, 160), (512, 146), (556, 129), (560, 205), (566, 160), (585, 120), (618, 100),
       (609, 118), (594, 138), (592, 172), (589, 212), (574, 252), (545, 273), (519, 256), (482, 273), (440, 246), (443, 165)]]
_s = [[(606, 150), (625, 126), (652, 115), (700, 122), (729, 124), (722, 141), (700, 146), (665, 145), (640, 150), (651, 165), (690, 178), (719, 192), (715, 216), (690, 250), (665, 262),
       (640, 246), (612, 241), (586, 262), (590, 284), (610, 291), (656, 284), (640, 303), (610, 310), (585, 305), (569, 285), (572, 255), (590, 230), (620, 220), (655, 228), (681, 225), (675, 209), (640, 195), (611, 181)]]
_C = [[(784, 58), (800, 71), (815, 85), (845, 65), (890, 54), (935, 50), (971, 63), (968, 91), (935, 125), (890, 141), (845, 141), (816, 135), (806, 165), (806, 200), (820, 235), (850, 255), (890, 262),
       (940, 255), (975, 238), (1003, 215), (1030, 184), (1012, 236), (962, 275), (920, 293), (880, 299), (840, 286), (805, 250), (788, 205), (788, 165), (799, 130), (790, 105)],
      [(834, 101), (840, 107), (868, 109), (902, 104), (930, 90), (941, 78), (910, 79), (860, 90)]]
_a = [[(1021, 149), (1035, 125), (1060, 121), (1095, 123), (1130, 117), (1143, 131), (1138, 180), (1139, 225), (1161, 238), (1130, 256), (1108, 244), (1080, 262), (1045, 276), (1014, 268), (1002, 240),
       (1010, 214), (1032, 190), (1062, 176), (1104, 166), (1104, 150), (1062, 145)],
      [(1040, 204), (1040, 238), (1074, 242), (1107, 225), (1105, 186), (1070, 190)]]
_f = [[(1139, 142), (1166, 120), (1171, 92), (1190, 65), (1222, 40), (1246, 55), (1270, 62), (1299, 60), (1285, 86), (1264, 93), (1236, 81), (1211, 92), (1210, 119), (1257, 117), (1246, 145), (1209, 149),
       (1212, 220), (1214, 266), (1240, 284), (1285, 288), (1319, 284), (1291, 313), (1230, 316), (1178, 306), (1146, 331), (1100, 346), (1070, 336), (1061, 300), (1084, 271), (1130, 262), (1178, 268), (1172, 220), (1170, 150)],
      [(1085, 310), (1096, 320), (1130, 313), (1150, 297), (1110, 294)]]
_e2 = [[(1267, 110), (1290, 108), (1351, 97), (1389, 141), (1380, 151), (1311, 198), (1313, 219), (1340, 230), (1373, 219), (1340, 250), (1290, 236), (1279, 215), (1282, 160)],
       [(1309, 131), (1309, 186), (1359, 146), (1331, 118)]]
NEWS, CAFE = [[p] for p in _N] + [_e1, _w, _s], [_C, _a, _f, _e2]


def _soft(lp):
    """Rounds the open curves of an outline and keeps its nib corners sharp."""
    out, n = [], len(lp)
    for i in range(n):
        a, b, c = np.array(lp[i - 1], float), np.array(lp[i], float), np.array(lp[(i + 1) % n], float)
        u, v = b - a, c - b
        turn = math.degrees(math.acos(max(-1, min(1, (u @ v) / (np.linalg.norm(u) * np.linalg.norm(v))))))
        if turn < 50:
            out += [tuple(b - u * 0.24), tuple(b + v * 0.24)]
        else:
            out.append(tuple(b))
    return out


def _word(glyphs):
    """Loops with y up, set level: metres when multiplied by the drawing's scale."""
    lay = lambda q: (q[0], -(q[1] + 0.034 * (q[0] - 160) - 285))  # noqa: E731
    out = []
    for g in glyphs:
        ls = []
        for k, lp in enumerate(g):
            p = _soft([lay(q) for q in lp])
            area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))
            ls.append(p if (area > 0) == (k == 0) else p[::-1])
        out.append(ls)
    return out


def letters(place, glyphs, scale, x0=42, depth=0.0, colour=(246, 246, 242), side=None, kind="Enamel", alpha=0.4, tube_=None, fat=0.0):
    """Writes the glyphs: place(u, v, d) -> 3D. fat: only a border that wide round every stroke. tube_: glass round the edges."""
    want = np.array(place(0, 0, 1), float) - np.array(place(0, 0, 0), float)
    P = lambda q, d: place((q[0] - x0) * scale, q[1] * scale, d)  # noqa: E731
    for g in _word(glyphs):
        if fat:
            r = fat / scale
            for lp in g:
                for a, b in zip(lp, lp[1:] + lp[:1]):
                    a, b = np.array(a), np.array(b)
                    if np.linalg.norm(b - a) < 1e-6:
                        continue
                    t = (b - a) / np.linalg.norm(b - a)
                    n = np.array([-t[1], t[0]])
                    e = [a + n * r, a - t * r * 0.7 + n * r * 0.7, a - t * r, a - t * r * 0.7 - n * r * 0.7, a - n * r, b - n * r, b + t * r * 0.7 - n * r * 0.7, b + t * r, b + t * r * 0.7 + n * r * 0.7, b + n * r]
                    G.poly(kind, [P(q, depth) for q in e], colour, alpha, want=want)
            for t in tessellate_polygon([[Vector((*q, 0)) for q in g[0]]]):
                G.poly(kind, [P(g[0][i], depth) for i in t], colour, alpha, want=want)
            continue
        pts = [q for lp in g for q in lp]
        for t in tessellate_polygon([[Vector((*q, 0)) for q in lp] for lp in g]):
            G.poly(kind, [P(pts[i], depth) for i in t], colour, alpha, want=want)
            if side is not None:
                G.poly("Enamel", [P(pts[i], 0) for i in t], side, 0.4, want=-want)
        for lp in g:
            if side is not None:
                for a, b in zip(lp, lp[1:] + lp[:1]):
                    o = np.array(P((b[1] - a[1], a[0] - b[0]), 0)) - np.array(P((0, 0), 0))
                    G.poly("Enamel", [P(a, 0), P(b, 0), P(b, depth), P(a, depth)], side, 0.4, want=o)
            if tube_:
                neon([P(q, depth + 0.010) for q in lp], tube_, 0.0062, True, 4)


# --- Pierced block ------------------------------------------------------------------------------------------------
CELL = 0.2004
_plates = {}


def _plate(kind):
    """One block's face: a diamond in the middle, half a triangle cut into each corner. kind: mid, left or right margins' own."""
    if not _plates:
        p, a, b, t, h, w = CELL, 0.057, 0.055, 0.052, 0.046, 0.026
        m = p / 2
        dia = [(m - a, m), (m, m + b), (m + a, m), (m, m - b)]
        # (cut by hand: tessellate_polygon loses the corners, the points down each side lie on one line)
        # (the plain strips between the rows are laid by pierced(), one for several blocks)
        low = [((t, w), (p - t, w), (m, m - b)),
               ((t, w), (m, m - b), (m - a, m)), ((t, w), (m - a, m), (0, w + h)), ((p - t, w), (m + a, m), (m, m - b)), ((p - t, w), (p, w + h), (m + a, m))]
        ts = low + [tuple((x, p - y) for x, y in q) for q in low] + [((0, w + h), (m - a, m), (0, p - w - h)), ((p, w + h), (p, p - w - h), (m + a, m))]
        edges = [(dia[i], dia[(i + 1) % 4], (m, m)) for i in range(4)]                       # (a, b, toward the hole)
        for x, s in ((0, 1), (p, -1)):
            for z0, z1 in ((w, w + h), (p - w, p - w - h)):
                c = (x + s * t * 0.3, z0 + (z1 - z0) * 0.3)
                edges += [((x, z0), (x + s * t, z0), c), ((x + s * t, z0), (x, z1), c)]
        _plates.update(tris=ts, edges=edges, half=[(0, w), (t, w), (0, w + h)], p=p, w=w, t=t, h=h)
    return _plates


def pierced(f, u0, n, z0, rows, d0, d1, colour, fine=True):
    """n by rows blocks from u0, z0 on facet f, their faces at d1 and d0."""
    k = _plate(0)
    c = L(colour)
    for j in range(rows):
        for i in range(0, n, 6):
            a, b = u0 + CELL * i, u0 + CELL * min(n, i + 6)
            for za, zb in ((0.0, k["w"] + 0.0004), (CELL - k["w"] - 0.0004, CELL)):
                f.quad("Stucco", a, b, z0 + CELL * j + za, z0 + CELL * j + zb, d1, c)
                f.quad("Stucco", a, b, z0 + CELL * j + za, z0 + CELL * j + zb, d0, dirty(colour, 0.10), want=(0, 0, -1))
        for i in range(n):
            u, z = u0 + CELL * i, z0 + CELL * j
            shade = [c, dirty(colour, 0.10)]
            for t in k["tris"]:
                f.poly("Stucco", [(u + q[0], z + q[1], d1) for q in t], shade[0])
                f.poly("Stucco", [(u + q[0], z + q[1], d0) for q in t], shade[1], want=(0, 0, -1))
            for a, b, m in k["edges"]:
                w = (m[0] - (a[0] + b[0]) / 2, m[1] - (a[1] + b[1]) / 2, 0)
                f.poly("Stucco", [(u + a[0], z + a[1], d0), (u + b[0], z + b[1], d0), (u + b[0], z + b[1], d1), (u + a[0], z + a[1], d1)], c * (0.96 if w[1] > 0 else 0.86), want=w)


def margin(f, u0, u1, z0, rows, d0, d1, colour, left=True):
    """The plain strip beside the blocks, with the outer half of their end triangles; left: it lies left of them."""
    k = _plate(0)
    p, w, t, h = k["p"], k["w"], k["t"], k["h"]
    e, s = (u1, -1) if left else (u0, 1)
    far = u0 if left else u1
    for j in range(rows):
        z = z0 + p * j
        i_ = e + s * t
        for q in (((far, z), (e, z), (i_, z + w)), ((e, z), (e, z + w), (i_, z + w)), ((far, z), (i_, z + w), (i_, z + p - w), (far, z + p)), ((i_, z + w), (e, z + w + h), (e, z + p - w - h), (i_, z + p - w)),
                  ((e, z + p - w), (e, z + p), (i_, z + p - w)), ((far, z + p), (i_, z + p - w), (e, z + p))):
            f.poly("Stucco", [(*v, d1) for v in q], colour)
            f.poly("Stucco", [(*v, d0) for v in q], dirty(colour, 0.10), want=(0, 0, -1))
        for a, b in (((e, z + w), (e + s * t, z + w)), ((e + s * t, z + w), (e, z + w + h)), ((e, z + p - w), (e + s * t, z + p - w)), ((e + s * t, z + p - w), (e, z + p - w - h))):
            m = (e + s * t * 0.3 - (a[0] + b[0]) / 2, (z + w + h * 0.3 if a[1] < z + p / 2 else z + p - w - h * 0.3) - (a[1] + b[1]) / 2, 0)
            f.poly("Stucco", [(*a, d0), (*b, d0), (*b, d1), (*a, d1)], L(colour) * 0.9, want=m)


def screens():
    """The three white parapets of pierced block, their returns at the 8th Street end, the handrails."""
    t = 0.10
    fs = Facet((0, YB), (0, 0))                                                  # the return: u = YB - y, seen from 8th Street
    fe = Facet((W, 0), (W, YS))                                                  # the plain return at the other end
    for k, (z0, zf, zt) in enumerate(M.SLABS):
        rows, zc = 4, zt - 0.26 - CELL * 3.5
        x0 = 0.34 - CELL / 2
        n = 69
        x1 = x0 + CELL * n
        lo, hi = zc, zc + CELL * rows
        fw(F0, 0, W, zf - 0.005, lo, foot=False, colour=WHITE, step=(0.6, 0.4), dirt=0.8)
        fw(F0, 0, W, hi, zt, foot=False, colour=WHITE, step=(0.6, 0.4), dirt=0.8)
        for za, zb in ((zf, lo), (hi, zt)):
            F0.quad("Stucco", 0.1, W - 0.1, za, zb, -t, dirty(WHITE, 0.10), want=(0, 0, -1))
        pierced(F0, x0, n, lo, rows, -t, 0.0, WHITE)
        margin(F0, 0.0, x0, lo, rows, -t, 0.0, WHITE, True)
        margin(F0, x1, W, lo, rows, -t, 0.0, WHITE, False)
        F0.box("Stucco", 0, W, zt, zt + 0.012, -t, 0.0, dirty(WHITE, 0.16), 0.16, "Toli")
        a0 = YB - 1.09
        nr = 5
        a1 = a0 + CELL * nr
        for za, zb in ((zf - 0.005, lo), (hi, zt + 0.012)):
            fs.quad("Stucco", 0, YB, za, zb, 0.0, WHITE)
            fs.quad("Stucco", 0, YB - t, za, zb, -t, dirty(WHITE, 0.10), want=(0, 0, -1))
        pierced(fs, a0, nr, lo, rows, -t, 0.0, WHITE)
        margin(fs, 0.0, a0, lo, rows, -t, 0.0, WHITE, True)
        margin(fs, a1, YB, lo, rows, -t, 0.0, WHITE, False)
        fs.quad("Stucco", 0, YB, zt + 0.012, zt + 0.0125, 0.0, WHITE)
        G.poly("Stucco", [(0, t, zt + 0.012), (t, t, zt + 0.012), (t, YB, zt + 0.012), (0, YB, zt + 0.012)], dirty(WHITE, 0.16), 0.16, want=Z)
        if k == 2:                                                              # its end on the roof, seen from the alley
            flat([(0, YB, zf), (t, YB, zf), (t, YB, zt + 0.012), (0, YB, zt + 0.012)], WHITE, "Stucco", 0.12, want=(0, 1, 0))
        # the other end is plain
        fe.quad("Stucco", 0, YS, zf - 0.005, zt + 0.012, 0.0, WHITE)
        fe.quad("Stucco", t, YS, zf, zt + 0.012, -t, dirty(WHITE, 0.12), want=(0, 0, -1))
        G.poly("Stucco", [(W - t, t, zt + 0.012), (W, t, zt + 0.012), (W, YS, zt + 0.012), (W - t, YS, zt + 0.012)], dirty(WHITE, 0.16), 0.16, want=Z)
        flat([(W - t, YS, zf), (W, YS, zf), (W, YS, zt + 0.012), (W - t, YS, zt + 0.012)], WHITE, "Stucco", 0.12, want=(0, 1, 0))
        if k == 0:                                                              # the pipe over the lowest one
            zr = zt + 0.10
            tube("Enamel", [(0.16, 0.05, zr), (W - 0.1, 0.05, zr)], 0.017, ALU, 0.4, 6)
            tube("Enamel", [(0.16, 0.05, zr), (0.16, YB, zr)], 0.017, ALU, 0.4, 6)
            for x in np.linspace(0.6, W - 0.5, 11):
                tube("Enamel", [(x, 0.05, zt), (x, 0.05, zr)], 0.010, ALU, 0.4, 5)
        for x in (0.66, 5.05, 10.05, 12.9) if k < 2 else (2.4, 11.8):                # spouts under the screens
            tube("Enamel", [(x, 0.02, zf + 0.055), (x, -0.045, zf + 0.045), (x, -0.052, zf - 0.03)], 0.017, (176, 174, 166), 0.5, 7)


def slabs():
    """The balcony floors with the eyebrows that run on along 8th Street, the roof's edge."""
    for k, (z0, zf, zt) in enumerate(M.SLABS):
        edge = Path.plan([(0, D), (SL, D), (SL, 0), (W, 0), (W, YS), (BR, YS)], closed=False, arris=0.0)
        c0 = L(WHITE)
        ln = edge.length
        for i, a, b in edge.spans(0, ln, flat=0.7):
            na = edge.N(a, i)
            for lo, hi, w in ((z0, z0 + 0.03, 0.30), (z0 + 0.03, zf, 0.10)):
                cs = [dirty(c0, w * (0.4 + streak(s + k * 3.1))) for s in (a, b, b, a)]
                G.poly("Stucco", [edge.P(a, lo, 0, i), edge.P(b, lo, 0, i), edge.P(b, hi, 0, i), edge.P(a, hi, 0, i)], cs, 0.14, want=na)
        top, under = dirty(WHITE, 0.30), (246, 239, 220)
        for y0, y1 in zip(np.linspace(0, D, 40)[:-1], np.linspace(0, D, 40)[1:]):
            G.poly("Stucco", [(SL, y0, zf), (0, y0, zf), (0, y1, zf), (SL, y1, zf)], dirty(WHITE, RNG.uniform(0.2, 0.42)), 0.25, want=Z)
            G.poly("Stucco", [(SL, y0, z0), (0, y0, z0), (0, y1, z0), (SL, y1, z0)], dirty((246, 239, 220), RNG.uniform(0.0, 0.10)), 0.12, want=-Z)
        yin = YB if k else YS                                                    # (the lowest soffit runs back over the terrace)
        G.poly("Stucco", [(0, 0, z0), (W, 0, z0), (W, yin, z0), (0, yin, z0)], under, 0.12, want=-Z)
        if k:
            G.poly("Stucco", [(BR, yin, z0), (W, yin, z0), (W, YS, z0), (BR, YS, z0)], under, 0.12, want=-Z)
        if k < 2:
            tiles(0.1, 0.1, W - 0.1, YB, zf + 0.012, 0.45, ((190, 180, 166), (184, 174, 160)), kind="Stone")
            G.poly("Stone", [(BR, YB, zf + 0.012), (W, YB, zf + 0.012), (W, YS, zf + 0.012), (BR, YS, zf + 0.012)], (186, 176, 162), 0.2, want=Z)
        else:
            G.poly("Stucco", [(0, 0, zf), (W, 0, zf), (W, YS, zf), (0, YS, zf)], dirty(STYLE.roof, 0.15), 0.3, want=Z)
        if k:                                                                    # small lamps in the soffits
            for x in (2.1, 7.2, 11.6):
                lathe("Enamel", (x, 0.66), [(0.0, z0 - 0.02), (0.06, z0 - 0.02), (0.075, z0 - 0.002)], WHITE, 0.4, 12)
                G.poly("Neon", [(x + 0.045 * math.cos(q), 0.66 + 0.045 * math.sin(q), z0 - 0.022) for q in np.linspace(0, 2 * PI, 11)[:-1]], (255, 236, 200), 0.5, want=-Z)


# --- Windows --------------------------------------------------------------------------------------------------------
def slider(f, u0, u1, z0, z1, ms=(), d=-0.10, style=None, frame=ALU, lit=None):
    """Aluminium sliders: one light in front of the next; zebra blinds or curtains behind."""
    c = tone(frame, 0.02, 0.004)
    frame_(f, u0, u1, z0, z1, d - 0.03, 0.045, 0.075, c)
    xs = [u0 + 0.045] + list(ms) + [u1 - 0.045]
    lit = RNG.random() < 0.38 if lit is None else lit
    for k, (a, b) in enumerate(zip(xs[:-1], xs[1:])):
        dd = d - 0.018 * (k % 2)
        st = style or RNG.choice(("blind", "blind", "blind", "blind", "curtain", "dark"))
        pane(f, a, b, z0 + 0.045, z1 - 0.045, dd, room(lit, st))
        for x in (a, b):
            f.box("Enamel", x - 0.026, x + 0.026, z0 + 0.045, z1 - 0.045, dd - 0.004, dd + 0.024, c, 0.42, "olr")
        for z in (z0 + 0.045, z1 - 0.085):
            f.box("Enamel", a, b, z, z + 0.04, dd - 0.004, dd + 0.022, c, 0.42, "oTB")
        if st == "blind":                                                         # the zebra blind close behind the glass, seen as pale bars
            n = max(3, round((z1 - z0) / 0.16))
            drop = RNG.choice((1.0, 1.0, 1.0, 0.72))
            for i in range(n):
                zz = z1 - 0.10 - (z1 - z0 - 0.18) * i / n
                if (z1 - zz) > (z1 - z0) * drop:
                    break
                f.quad("Enamel", a + 0.032, b - 0.032, zz - 0.082, zz, dd + 0.0035, tone((222, 224, 220), 0.03), 0.10)


def frosted(f, u0, u1, z0, z1, d=-0.10):
    frame_(f, u0, u1, z0, z1, d - 0.02, 0.05, 0.07, ALU)
    f.poly("Enamel", [(u0 + 0.05, z0 + 0.05, d), (u1 - 0.05, z0 + 0.05, d), (u1 - 0.05, z1 - 0.05, d), (u0 + 0.05, z1 - 0.05, d)],
           [L((158, 182, 172)), L((166, 188, 178)), L((188, 206, 198)), L((178, 198, 190))], 0.16)


def upper():
    """The floors above: cream walls with a white band over and under every window."""
    zs = [3.44, 6.33, 9.26]
    # the front, behind the screens
    holes, white = [], []
    for k in (0, 1):
        for x0, x1, m in M.FRONT:
            z0 = M.SLABS[k][1] + (0.03 if m else 1.05)
            holes.append((x0, x1, z0, M.HEADS[k]))
            slider(FR, x0, x1, z0, M.HEADS[k], (m,) if m else (), style=None if m else "curtain", lit=(k, x0 > 5, bool(m)) in ((0, False, True), (1, True, True)))
            rev(FR, x0, x1, z0, M.HEADS[k], 0, -0.13, WHITE)
    fw(FR, 0, BR, 3.44, 9.33, holes, (246, 240, 224), step=(0.55, 0.6), foot=False, dirt=0.7)
    for k in (0, 1):
        zl = M.HEADS[k] - 0.42
        for x, s in ((0.46, 1), (5.80, 1), (9.02, -1), (9.85, 1), (13.15, -1)):          # the up-and-down spots, their conduits
            p = FR.at(x, zl, 0.10)
            lathe("Enamel", (p[0], p[1]), [(0.0, zl - 0.17), (0.05, zl - 0.17), (0.05, zl + 0.15), (0.0, zl + 0.15)], (232, 232, 228), 0.4, 12)
            FR.box("Enamel", x - 0.035, x + 0.035, zl - 0.05, zl + 0.05, 0.0, 0.06, (214, 214, 208), 0.4, "olrTB")
            FR.tube("Enamel", [(x - 0.17 * s, M.SLABS[k][1] + 0.4, 0.02), (x - 0.17 * s, zl, 0.02), (x - 0.12 * s, zl + 0.06, 0.02), (x, zl + 0.04, 0.03)], 0.010, (150, 118, 96), 0.6, 5)
        for x in M.DIVIDERS[k][:2]:                                               # panels of artificial hedge between the rooms' balconies
            z0, z1 = M.SLABS[k][1] + 0.03, M.DIVIDERS[k][2]
            box("Leaf", (x - 0.045, 0.16, z0), (x + 0.045, YB - 0.01, z1 - 0.02), (22, 50, 34), 0.1, "xXyYZz")

            def one(x=x, z0=z0, z1=z1):
                s = RNG.choice((-1, 1))
                r = RNG.random()
                if r < 0.86:
                    return (x + s * 0.052, RNG.uniform(0.18, YB - 0.05), RNG.uniform(z0 + 0.05, z1)), (s, 0, 0.1), RNG.uniform(0.55, 1.0)
                return ((x + RNG.uniform(-0.04, 0.04), 0.155, RNG.uniform(z0, z1)), (0, -1, 0.1), 0.8) if r < 0.96 else ((x + RNG.uniform(-0.04, 0.04), RNG.uniform(0.18, YB - 0.05), z1), (0, 0, 1), 1.0)
            sprigs(one, 0.15, 620, [(30, 84, 52), (38, 98, 60), (24, 70, 44), (46, 108, 62)], "small", 0.30)
    # 8th Street
    holes, bands = [], []
    for k in (0, 1):
        z0, z1 = M.SILLS[k], M.HEADS[k]
        for i, (y0, y1, n) in enumerate(M.SIDE):
            u0, u1 = SU(y1), SU(y0)
            holes.append((u0, u1, z0, z1))
            bands.append((u0 - 0.02, u1 + 0.02, M.SLABS[k][1], M.SLABS[k + 1][0], WHITE))
            rev(SO, u0, u1, z0, z1, 0, -0.14, WHITE)
            if i in M.FROSTED and not (k == 1 and i == 9):
                frosted(SO, u0, u1, z0, z1)
            else:
                slider(SO, u0, u1, z0, z1, [u0 + (u1 - u0) * j / n for j in range(1, n)], style="blind" if n > 1 or RNG.random() < 0.6 else "curtain")
            SO.box("Stucco", u0 - 0.03, u1 + 0.03, z0 - 0.05, z0, -0.02, 0.035, dirty(WHITE, 0.10), 0.14, "olrTB")
    fw(SO, 0, SU(YB), 3.44, TOP, holes, CREAM, bands, step=(0.45, 0.5), foot=False, dirt=1.5)
    for y in (4.9, 9.95, 15.1, 20.3, 25.4, 30.6, 35.8):                                # groups of pierced block in the parapet
        for i in range(3):
            for j in range(2):
                a, z = SU(y) + 0.16 * i, ROOF + 0.10 + 0.16 * j
                for m in range(4):
                    q = [(0.075 + 0.055 * math.cos(PI / 2 * t), 0.075 + 0.055 * math.sin(PI / 2 * t)) for t in (m, m + 1)]
                    SO.poly("Enamel", [(a + 0.075, z + 0.075, 0.003), (a + q[0][0], z + q[0][1], 0.003), (a + q[1][0], z + q[1][1], 0.003)], (70, 66, 60), 0.9)
    # the north side and the alley's
    holes = []
    for k in (0, 1):
        for i, (y0, y1, n) in enumerate(((3.0, 5.4, 2), (7.6, 8.5, 1), (10.2, 11.1, 1), (13.4, 15.8, 2), (18.0, 18.9, 1), (20.4, 21.3, 1), (23.2, 25.6, 2), (28.6, 29.5, 1), (31.0, 31.9, 1), (34.2, 36.6, 2))):
            if y0 > 25.7:
                continue                                                         # (the next house stands against it from y = 25.8)
            holes.append((y0, y1, M.SILLS[k], M.HEADS[k]))
            rev(EA, y0, y1, M.SILLS[k], M.HEADS[k], 0, -0.14, WHITE)
            slider(EA, y0, y1, M.SILLS[k], M.HEADS[k], [(y0 + y1) / 2] if n == 2 else [])
    fw(EA, YB, D, 3.44, TOP, holes, WHITE, step=(0.9, 0.7), foot=False, dirt=1.4)
    holes = []
    for x0, x1, z1, z0, n in M.BACK:
        u0, u1 = BU(x1), BU(x0)
        holes.append((u0, u1, z0, z1))
        rev(BK, u0, u1, z0, z1, 0, -0.14, WHITE)
        if n == 1 and RNG.random() < 0.55:
            frosted(BK, u0, u1, z0, z1)
        else:
            slider(BK, u0, u1, z0, z1, [(u0 + u1) / 2] if n == 2 else [], style="blind")
    fw(BK, 0, BR, 3.44, TOP, holes, (238, 236, 230), step=(0.7, 0.6), foot=False, dirt=1.6)


# --- The cafe ---------------------------------------------------------------------------------------------------------
def post(x, y, z0, z1, colour, w=0.13):
    rbox("Enamel", (x - w / 2, y - w / 2, z0), (x + w / 2, y + w / 2, z1), colour, 0.42, 0.010)


def terrace():
    """The raised floor with its steps, low wall, planter boxes, pierced wall, posts and beam."""
    zc = M.SLABS[0][0]
    px0, px1 = 6.25, 7.93                                                        # the steps
    # floor
    tiles(0.06, 0.32, BR, YG, FLOOR, 0.40, ((142, 132, 122), (134, 124, 114), (150, 140, 128)), 0.006)
    # front of the left bay: a rendered foot, grey boxes on it
    f = Facet((0.0, 0.25), (px0, 0.25))
    fw(f, 0, px0, 0.0, FLOOR, colour=BEIGE, step=(0.5, 0.3))
    G.poly("Stucco", [(0, 0.25, FLOOR), (px0, 0.25, FLOOR), (px0, 0.36, FLOOR), (0, 0.36, FLOOR)], dirty(BEIGE, 0.2), 0.2, want=Z)
    box("Stucco", (px0 - 0.10, 0.25, 0.0), (px0, YG * 0.5, FLOOR), BEIGE, 0.14, "X")
    grey = (164, 166, 168)
    for a, b in ((0.26, 2.20), (2.24, 4.18), (4.22, 6.14)):
        rbox("Enamel", (a, 0.12, 0.44), (b, 0.52, M.PLANTER[0]), tone(grey, 0.02), 0.6, 0.012, True)
        box("Ground", (a + 0.03, 0.15, M.PLANTER[0] - 0.02), (b - 0.03, 0.49, M.PLANTER[0] - 0.015), (90, 72, 54), 0.95, "Z")
        hedge(a + 0.02, 0.15, b - 0.02, 0.50, M.PLANTER[0] - 0.02, M.PLANTER[1] - M.PLANTER[0] + 0.02, 230, 0.085, greens=[(70, 108, 52), (84, 124, 60), (98, 140, 68), (60, 94, 46)])
    # the low wall on 8th Street, its fern box
    fw(SO, SU(2.80), SU(0.28), 0.0, BASE, colour=PINKISH, paint=[(SU(2.8), SU(0.28), 0, 0.0, BEIGE)], step=(0.5, 0.35))
    ins = Facet((0.16, 0.28), (0.16, 2.8))
    ins.quad("Stucco", 0, 2.52, FLOOR, BASE, 0.0, dirty(PINKISH, 0.1))
    box("Stucco", (0, 0.28, 0.0), (0.16, 2.8, BASE), PINKISH, 0.14, "yZ")
    rbox("Enamel", (-0.02, 1.44, BASE), (0.24, 2.70, BASE + 0.24), (20, 84, 58), 0.5, 0.01)
    fern(0.10, 1.55, 2.62, BASE + 0.25)
    spiky((0.42, 0.78, FLOOR), 1.05, 34)
    spiky((0.40, 0.62, FLOOR), 0.75, 20)
    box("Stucco", (0.0, 2.66, BASE), (0.16, 2.80, 3.03), PINKISH, 0.14, "xXyY")
    # the steps between their cheeks
    for k in range(3):
        z, y0 = FLOOR - 0.173 * k, 0.34 - 0.30 * k
        slab(rect(px0 + 0.01, y0 - 0.02, px1 - 0.01, 0.42), 0.0, z, tone((176, 168, 156), 0.03), (150, 142, 130))
    for x0, x1 in ((px0 - 0.02, px0 + 0.16), (px1 - 0.13, px1 + 0.21)):
        for y0, y1, z in ((0.06, 0.62, FLOOR), (-0.32, 0.06, 0.30)):
            rbox("Stucco", (x0, y0, 0.0), (x1, y1, z), dirty(BEIGE, 0.08), 0.18, 0.015)
        xm = (x0 + x1) / 2
        z0, y0 = FLOOR + 0.86, 0.30
        line = [(xm, 0.98, z0), (xm, y0, z0), (xm, -0.46, 0.84), (xm, -0.46, 0.02)]
        for a, b in zip(line[:-1], line[1:]):
            beam(a, b, 0.052, 0.052, (176, 178, 172), alpha=0.42)
        beam((xm, 0.98, FLOOR), (xm, 0.98, z0), 0.05, 0.05, (176, 178, 172), alpha=0.42)
        beam((xm, -0.02, 0.28), (xm, -0.02, 1.13), 0.045, 0.045, (176, 178, 172), alpha=0.42)
    # the pierced wall before the right bay
    x0, x1, y0, zt = M.WALL_R
    f, t = Facet((x0, y0), (x1, y0)), 0.13
    a0, n = 8.67 - CELL / 2 - x0, 24
    lo = 1.40 - CELL * 3.5
    a1 = a0 + CELL * n
    c = (232, 229, 220)
    fw(f, 0, x1 - x0, 0, lo, colour=c, step=(0.5, 0.3))
    fw(f, 0, x1 - x0, lo + CELL * 4, zt, colour=c, foot=False)
    f.quad("Stucco", 0, x1 - x0, FLOOR, lo, -t, c, want=(0, 0, -1))
    f.quad("Stucco", 0, x1 - x0, lo + CELL * 4, zt, -t, c, want=(0, 0, -1))
    pierced(f, a0, n, lo, 4, -t, 0.0, c)
    margin(f, 0, a0, lo, 4, -t, 0, c, True)
    margin(f, a1, x1 - x0, lo, 4, -t, 0, c, False)
    f.box("Stucco", 0, x1 - x0, zt, zt + 0.004, -t, 0, dirty(c, 0.12), 0.16, "oiT")
    box("Stucco", (x0, y0, 0), (x1, y0 + t, zt), c, 0.14, "xX")
    fr = Facet((x1, y0 + t), (x1, YB))
    fw(fr, 0, YB - y0 - t, 0.0, zt, colour=c)
    box("Stucco", (x1 - 0.12, y0 + t, FLOOR), (x1, YB, zt), c, 0.14, "xZ")
    # NO TRESPASSING plates
    plate(f, 0.02, 0.41, 1.15, 1.44, 0.004)
    plate(SO, SU(1.47), SU(1.0), 0.88, 1.18, 0.004)
    # posts and the green beam under the balcony
    for (x, y), col, zf in zip(M.POSTS, (DKGREEN, DKGREEN, BRGREEN, BRGREEN, DKGREEN), (0.0, BASE, FLOOR, FLOOR, 0.0)):
        post(x, y, zf, 3.26 if col is BRGREEN else zc - 0.01, col)
    rbox("Enamel", (-0.42, 0.02, 3.25), (W - 0.02, 0.44, zc - 0.002), (24, 66, 48), 0.5, 0.01, True)
    box("Enamel", (px0 - 0.1, 0.05, 3.235), (px1 + 0.1, 0.40, 3.25), (150, 140, 90), 0.5, "zyxX")
    # the terrace's ceiling, with its lamps, spots and ducts
    G.poly("Stucco", [(0, YS, zc), (BR, YS, zc), (BR, YG, zc), (0, YG, zc)], (226, 222, 212), 0.14, want=-Z)
    for x in np.arange(0.7, 13.4, 1.35):
        box("Stucco", (x, 0.46, zc - 0.12), (x + 0.10, YG, zc), (220, 216, 206), 0.14, "xXz")
    for x, y in ((1.2, 0.95), (2.3, 1.3), (3.6, 0.95), (4.9, 1.35), (9.6, 0.8), (11.3, 0.8), (12.8, 0.8)):
        tube("Enamel", [(x, y, zc), (x, y, zc - 0.20)], 0.012, INK, 0.5, 5)
        tube("Enamel", [(x - 0.02, y + 0.03, zc - 0.20), (x + 0.05, y - 0.08, zc - 0.33)], [0.035, 0.05], INK, 0.5, 8)
        q = V3(x + 0.052, y - 0.083, zc - 0.334)
        G.poly("Neon", [q + V3(0.04 * math.cos(t), 0.036 * math.sin(t), 0.016 * math.sin(t)) for t in np.linspace(0, 2 * PI, 9)[:-1]], (255, 220, 168), 0.5, want=(0.2, -0.3, -1))


def plate(f, u0, u1, z0, z1, d):
    """A NO TRESPASSING plate."""
    f.box("Enamel", u0, u1, z0, z1, 0, d, (240, 240, 236), 0.35, "olrTB")
    w, h = u1 - u0, z1 - z0
    sign("NO TRESPASSING", f.place(u0 + 0.03 * w, z1 - h * 0.24, d + 0.001), h * 0.13, w * 0.94, "Arial Black.ttf", (30, 40, 34), depth=0.001)
    for k in range(5):
        f.quad("Enamel", u0 + w * 0.12, u1 - w * RNG.uniform(0.12, 0.25), z1 - h * (0.36 + 0.085 * k), z1 - h * (0.32 + 0.085 * k), d + 0.002, (130, 134, 130), 0.5)
    f.quad("Enamel", u0 + 0.03 * w, u1 - 0.03 * w, z0 + h * 0.05, z0 + h * 0.20, d + 0.002, (24, 32, 36), 0.4)
    sign("POLICE", f.place(u0 + 0.06 * w, z0 + h * 0.08, d + 0.003), h * 0.09, w * 0.24, "Arial Black.ttf", (240, 240, 236), depth=0.001)


def fern(x, y0, y1, z):
    """Boston fern spilling over the low wall."""
    greens = [(96, 140, 50), (116, 158, 62), (80, 122, 44), (134, 170, 78)]

    def one():
        a, r = RNG.uniform(0, 2 * PI), RNG.random() ** 0.6
        y = (y0 + y1) / 2 + (y1 - y0) / 2 * RNG.uniform(-1, 1)
        o = V3(math.cos(a), math.sin(a) * 0.5, 0.5 - r * 0.9)
        return V3(x + 0.34 * r * math.cos(a), y + 0.2 * r * math.sin(a), z + 0.27 * (1 - r ** 2) - 0.16 * r ** 3), o, 0.65 + 0.35 * r
    sprigs(one, 0.22, 420, greens, "frond", 0.4)
    clump((x, (y0 + y1) / 2, z + 0.02), 0.16, (y1 - y0) / 2, 0.14, 120, 0.12, greens=[(60, 96, 38), (72, 110, 44)])


def spiky(at, h, n, colour=(74, 112, 50)):
    """A clump of sword leaves."""
    at = np.array(at, float)
    for k in range(n):
        a = 2.4 * k + RNG.uniform(-0.3, 0.3)
        out = h * RNG.uniform(0.15, 0.62)
        o = V3(math.cos(a), math.sin(a))
        s = V3(-math.sin(a), math.cos(a)) * 0.022
        hh = h * RNG.uniform(0.6, 1.05)
        pts = [at, at + o * out * 0.35 + Z * hh * 0.6, at + o * out * 0.8 + Z * hh * 0.95, at + o * out * 1.25 + Z * hh * 0.92]
        c = tone(colour, 0.14, 0.04)
        for (p, q), (w0, w1) in zip(zip(pts[:-1], pts[1:]), ((0.8, 1.0), (1.0, 0.7), (0.7, 0.0))):
            v = [p - s * w0, p + s * w0, q + s * w1, q - s * w1] if w1 else [p - s * w0, p + s * w0, q]
            flat(v, c, "Leaf", 0.1, 0.0015, want=Z)


def medallion(f, u, z, r, d):
    """THE TONY HOTEL SOUTH BEACH: a white ring with letters round it, on the door's glass."""
    c = (226, 232, 230)
    for r0, r1 in ((r * 0.95, r), (r * 0.62, r * 0.66)):
        for a, b in zip(np.linspace(0, 2 * PI, 33)[:-1], np.linspace(0, 2 * PI, 33)[1:]):
            f.poly("Enamel", [(u + r0 * math.cos(a), z + r0 * math.sin(a), d), (u + r1 * math.cos(a), z + r1 * math.sin(a), d), (u + r1 * math.cos(b), z + r1 * math.sin(b), d), (u + r0 * math.cos(b), z + r0 * math.sin(b), d)], c, 0.4)

    def ring(word, a0, a1, up=True):
        n = len(word)
        for i, ch in enumerate(word):
            if ch == " ":
                continue
            a = a0 + (a1 - a0) * (i + 0.5) / n
            s, co = math.sin(a), math.cos(a)
            rr = r * (0.73 if up else 0.88)
            t = (s, -co) if up else (-s, co)                                      # along the word
            o = (co, s) if up else (-co, -s)                                      # its up
            h, w = r * 0.15, r * 0.13
            place = lambda p, q, dd=0.0, rr=rr, t=t, o=o, co=co, s=s, w=w: f.at(u + co * rr + t[0] * (p - w / 2) + o[0] * q, z + s * rr + t[1] * (p - w / 2) + o[1] * q, d + dd)  # noqa: E731
            sign(ch, place, h, w * (0.4 if ch == "I" else 1), "Arial Black.ttf", c, depth=0.0008)
    ring("THE TONY HOTEL", math.radians(200), math.radians(-20))
    ring("SOUTH BEACH", math.radians(222), math.radians(318), False)
    for x, h in ((-0.20, 0.30), (-0.07, 0.46), (0.07, 0.46), (0.20, 0.30)):
        f.quad("Enamel", u + r * (x - 0.025), u + r * (x + 0.025), z - r * h, z + r * h, d, c, 0.4)
    f.quad("Enamel", u - r * 0.26, u + r * 0.26, z - r * 0.03, z + r * 0.03, d + 0.0004, c, 0.4)


def inside():
    """The rooms behind the open fronts: orange walls, a bar, red chairs, lanterns, screens."""
    zc = 3.20
    wall_, dark = (188, 108, 58), (70, 52, 42)

    def shell(x0, y0, x1, y1, c, back, holes=()):
        box("Stone", (x0, y0, FLOOR), (x1, y1, FLOOR + 0.004), (124, 98, 78), 0.2, "Z")
        G.poly("Stucco", [(x0, y0, zc), (x1, y0, zc), (x1, y1, zc), (x0, y1, zc)], dark, 0.14, want=-Z)
        for f, col, hs in ((Facet((x0, y1), (x1, y1)), back, ()), (Facet((x0, y0), (x0, y1)), c, holes), (Facet((x1, y1), (x1, y0)), c, ())):
            us = [0.0] + [v for h in hs for v in h[:2]] + [f.L]
            for k, (a, b) in enumerate(zip(us[:-1], us[1:])):
                for z0, z1 in (((FLOOR, zc),) if k % 2 == 0 else ((FLOOR, hs[k // 2][2]), (hs[k // 2][3], zc))):
                    f.quad("Stucco", a, b, z0, z1, 0.0, col)
            top = FLOOR + 0.95 if not hs else hs[0][2] - 0.02
            f.quad("Stucco", 0, f.L, FLOOR, top, 0.012, (96, 62, 44), 0.3)
            f.box("Enamel", 0, f.L, top, top + 0.05, 0.0, 0.03, (74, 48, 34), 0.4, "oTB")
    yb = 9.10                                                                    # (the wide window on 8th Street looks into it too)
    shell(0.2, YG + 0.02, 9.078, yb, wall_, (190, 108, 58), [(3.38 - YG - 0.02, 8.85 - YG - 0.02, 0.88, 2.92)])
    shell(9.10, 1.42, 13.55, 7.6, (150, 84, 54), (96, 60, 44))
    # the bar along the back of the right room, bottles behind it
    rbox("Enamel", (9.6, 5.4, FLOOR), (13.2, 5.9, FLOOR + 1.06), (72, 42, 28), 0.4, 0.02)
    rbox("Enamel", (9.5, 5.3, FLOOR + 1.06), (13.3, 6.0, FLOOR + 1.12), (120, 76, 48), 0.25, 0.012, True)
    f = Facet((9.3, 7.58), (13.4, 7.58))
    for z in (1.15, 1.55, 1.95):
        f.box("Enamel", 0.2, 3.9, FLOOR + z, FLOOR + z + 0.03, 0, 0.24, (58, 38, 28), 0.4, "oTB")
        for u in np.arange(0.3, 3.8, 0.13):
            p = f.at(u + RNG.uniform(-0.02, 0.02), 0, 0.12)
            h = RNG.uniform(0.20, 0.29)
            c = RNG.choice([(120, 70, 30), (60, 90, 50), (190, 190, 180), (150, 40, 30), (200, 150, 60), (40, 50, 80)])
            lathe("Enamel", (p[0], p[1]), [(0.036, FLOOR + z + 0.03), (0.036, FLOOR + z + h * 0.65), (0.012, FLOOR + z + h * 0.8), (0.012, FLOOR + z + h), (0.0, FLOOR + z + h)], c, 0.15, 6)
    f.box("Neon", 0.25, 3.85, FLOOR + 2.30, FLOOR + 2.33, 0.02, 0.04, (255, 170, 90), 0.5, "oB")
    for x, y in ((10.0, 4.8), (10.9, 4.8), (11.8, 4.8), (12.7, 4.8)):
        redchair(x, y, PI / 2, 0.74)
    for x, y in ((10.15, 2.35), (11.5, 1.95), (12.6, 2.9), (11.3, 3.5)):
        dining(x, y)
    for x, y in ((1.3, 3.7), (3.0, 3.6), (4.6, 4.3), (2.1, 5.4), (4.1, 5.9), (5.6, 6.2), (1.2, 7.1), (3.1, 7.4), (6.6, 4.7), (5.0, 8.0)):
        dining(x, y)
    for x, y, z in ((4.14, 4.4, 2.45), (4.5, 5.6, 2.42), (2.4, 4.6, 2.42), (1.2, 5.6, 2.42), (1.5, 7.6, 2.42), (3.4, 7.2, 2.45), (6.6, 6.0, 2.42), (7.4, 7.8, 2.42), (10.6, 3.2, 2.5), (12.2, 3.4, 2.5), (11.4, 4.9, 2.45)):
        lathe("Neon", (x, y), [(0.0, z - 0.13), (0.10, z - 0.12), (0.17, z - 0.05), (0.18, z + 0.03), (0.12, z + 0.11), (0.0, z + 0.13)], (255, 176, 92), 0.5, 12)
        tube("Enamel", [(x, y, z + 0.13), (x, y, zc)], 0.006, INK, 0.5, 4)
    for f, u, z in ((Facet((0.2, yb - 0.02), (8.95, yb - 0.02)), 3.6, 2.35), (Facet((13.55, 7.6), (13.55, 1.42)), 3.0, 2.3), (Facet((9.10, 1.42), (9.10, 7.6)), 2.2, 2.3)):
        f.box("Enamel", u, u + 1.0, z, z + 0.58, 0.02, 0.06, INK, 0.3, "olrTB")               # television sets
        f.quad("Neon", u + 0.02, u + 0.98, z + 0.02, z + 0.56, 0.061, (96, 150, 120), 0.5)
        f.quad("Neon", u + 0.06, u + 0.60, z + 0.05, z + 0.22, 0.062, (170, 196, 230), 0.5)
    f = Facet((0.2, yb - 0.01), (8.95, yb - 0.01))
    for u, z, w, h in ((1.0, 1.75, 0.7, 0.9), (2.3, 1.85, 0.5, 0.7), (5.4, 1.7, 0.9, 0.7), (6.9, 1.8, 0.55, 0.8)):   # framed front pages
        f.box("Enamel", u, u + w, z, z + h, 0, 0.03, (40, 30, 24), 0.4, "olrTB")
        f.quad("Enamel", u + 0.05, u + w - 0.05, z + 0.05, z + h - 0.05, 0.031, tone((214, 204, 184), 0.06), 0.5)


def redchair(x, y, yaw, h=0.45):
    c, s = math.cos(yaw), math.sin(yaw)
    f = Facet((x + s * 0.21, y - c * 0.21), (x - s * 0.21, y + c * 0.21))
    z, red = FLOOR, tone((168, 32, 34), 0.08)
    f.box("Enamel", 0.0, 0.42, z + h - 0.08, z + h, -0.2, 0.2, red, 0.35, "oilrTB")
    f.box("Enamel", 0.01, 0.41, z + h, z + h + 0.44, -0.24, -0.18, red, 0.35, "oilrT")
    for u in (0.03, 0.39):
        for d in (-0.2, 0.18):
            f.tube("Enamel", [(u, z, d), (u, z + h - 0.06, d)], 0.013, INK, 0.4, 4)


def dining(x, y):
    lathe("Enamel", (x, y), [(0.0, FLOOR + 0.71), (0.40, FLOOR + 0.71), (0.40, FLOOR + 0.75), (0.0, FLOOR + 0.75)], (206, 202, 192), 0.35, 16)
    tube("Enamel", [(x, y, FLOOR), (x, y, FLOOR + 0.72)], 0.035, INK, 0.4, 6)
    setting(x, y, FLOOR + 0.75, 0.24)
    a = RNG.uniform(-0.3, 0.3)
    for t in (0, PI):
        redchair(x + 0.60 * math.cos(a + t), y + 0.60 * math.sin(a + t), a + t + PI)


def backs(f, u0, u1, z0, z1, d, w, colour):
    """The inner faces of a frame_, which has none."""
    for a, b, za, zb in ((u0, u0 + w, z0, z1), (u1 - w, u1, z0, z1), (u0 + w, u1 - w, z0, z0 + w), (u0 + w, u1 - w, z1 - w, z1)):
        f.quad("Enamel", a, b, za, zb, d, colour, 0.4, want=(0, 0, -1))


def cafe_front():
    """The glass front under the balcony (its panes left out, the kit's glass is opaque): white framed sliders, one open; the hotel's double door; the pier; the open windows."""
    zc, zh = M.SLABS[0][0], 2.98
    white = (238, 238, 232)
    f, d = FG, 0.0
    # the soffit wall over the glass
    f.quad("Stucco", 0, 9.08, zh, zc, d, (232, 228, 218))
    f.box("Enamel", 0.66, 9.0, zh - 0.02, zh + 0.05, d, d + 0.05, white, 0.4, "oTB")
    f.box("Stucco", 0.0, 0.67, FLOOR, zh, d - 0.1, d + 0.02, (236, 232, 224), 0.14, "oir")
    f.box("Enamel", 0.66, 9.0, FLOOR, FLOOR + 0.07, d - 0.03, d + 0.05, white, 0.4, "oT")
    for k, (a, b) in enumerate(M.GLASS):
        for x0, x1 in ((a - 0.06, a), (b, b + 0.055)):
            f.box("Enamel", x0, x1, FLOOR + 0.07, zh - 0.02, d - 0.05, d + 0.045, tone(white, 0.015), 0.4, "oilr")
    f.box("Enamel", 1.62, 1.77, FLOOR, zh, d - 0.05, d + 0.03, white, 0.4, "oilr")
    f.box("Enamel", 2.54, 2.84, FLOOR, zh, d - 0.05, d + 0.03, white, 0.4, "oilr")
    f.box("Enamel", 3.60, 3.77, FLOOR, zh, d - 0.05, d + 0.03, white, 0.4, "oilr")
    for u, z0, z1 in ((1.10, 1.02, 2.38), (3.15, 1.64, 2.34)):                       # the orange tubes standing behind the glass
        f.tube("Neon", [(u, z0, 0.012), (u, z1, 0.012)], 0.013, (255, 84, 44), 1.0, 5)
    for k in range(17):                                                         # a slatted blind behind the first light
        f.quad("Enamel", 0.86, 1.50, 1.66 + 0.043 * k, 1.68 + 0.043 * k, 0.004, (176, 176, 168), 0.4)
    # the pillar with its plaques
    f.box("Stucco", M.PILLAR[0], M.PILLAR[1], FLOOR, zh, d - 0.15, d + 0.05, (238, 236, 228), 0.12, "olri")       # (its back shows through the 8th Street windows)
    f.box("Enamel", 4.60, 4.83, 1.97, 2.27, d + 0.05, d + 0.062, (24, 92, 60), 0.35, "olrTB")
    for k in range(4):
        f.quad("Enamel", 4.63, 4.80, 2.20 - 0.055 * k, 2.225 - 0.055 * k, d + 0.063, (224, 232, 226), 0.4)
    f.box("Enamel", 4.61, 4.82, 1.66, 1.93, d + 0.05, d + 0.062, (214, 214, 206), 0.4, "olrTB")
    for k in range(7):
        f.quad("Enamel", 4.63, 4.80, 1.68 + 0.033 * k, 1.69 + 0.033 * k, d + 0.063, (120, 120, 116), 0.4)
    # fixed light, double door with its medallions, side lights
    for a, b in ((4.89, 5.93), (7.80, 8.32), (8.40, 9.085)):
        frame_(f, a, b, FLOOR + 0.02, zh - 0.02, d - 0.02, 0.055, 0.06, white)
        backs(f, a, b, FLOOR + 0.02, zh - 0.02, d - 0.02, 0.055, white)
    dz = 2.72
    f.box("Enamel", 5.93, 7.80, dz, dz + 0.07, d - 0.02, d + 0.06, white, 0.4, "oTB")
    for a, b, s in ((5.95, 6.86, 1), (6.88, 7.77, -1)):
        frame_(f, a, b, FLOOR + 0.01, dz, d - 0.01, 0.105, 0.05, white)
        backs(f, a, b, FLOOR + 0.01, dz, d - 0.01, 0.105, white)
        f.box("Enamel", a + 0.10, b - 0.10, FLOOR + 0.01, FLOOR + 0.24, d - 0.01, d + 0.035, white, 0.4, "oT")
        f.box("Enamel", a + 0.10, b - 0.10, FLOOR + 0.98, FLOOR + 1.03, d, d + 0.03, white, 0.4, "oTB")
        u = b - 0.05 if s > 0 else a + 0.05
        f.tube("Enamel", [(u, FLOOR + 0.95, d + 0.04), (u, FLOOR + 0.95, d + 0.09), (u, FLOOR + 1.25, d + 0.09), (u, FLOOR + 1.25, d + 0.04)], 0.012, (190, 190, 186), 0.3, 6)
        medallion(f, (a + b) / 2, 1.94, 0.235, d + 0.008)
    # the yellow board and the date sign on the return beside the door
    g = Facet((6.02, 1.02), (7.0, 1.02))
    # the pier with its framed sign, the return to the door
    px0, px1, py = M.PIER
    pf = Facet((px0, py), (BR, py))
    u = lambda x: x - px0  # noqa: E731
    fw(pf, 0, u(px1), FLOOR, zc, colour=(236, 233, 224), foot=False)
    pf.quad("Stucco", u(px1), u(BR), 2.53, zc, 0, (232, 229, 220))
    pr = Facet((px0, YG), (px0, py))
    pr.quad("Stucco", 0, pr.L, FLOOR, zc, 0, (226, 222, 212))
    pf.box("Enamel", 0.28, 1.03, 2.20, 2.55, 0, 0.035, (52, 50, 48), 0.45, "olrTB")
    pf.quad("Enamel", 0.31, 1.00, 2.23, 2.52, 0.036, (74, 72, 70), 0.6)
    letters(pf.place(0.35, 2.385, 0.038), NEWS + CAFE, 0.62 / 1346, colour=(196, 196, 190))
    sign("RAW BAR", pf.place(0.50, 2.255, 0.038), 0.065, 0.32, "Arial Black.ttf", (190, 40, 36), depth=0.002)
    pf.box("Enamel", 0.10, 0.20, 2.62, 2.85, 0, 0.07, (190, 34, 30), 0.35, "olrTB")          # the fire bell
    pf.box("Enamel", 0.06, 0.14, 2.02, 2.16, 0, 0.05, INK, 0.45, "olrTB")
    # the open windows: a head, a stub sill behind the pierced wall, the folded leaves
    a, b = u(px1), u(M.FOLD)
    rev(pf, a, b, FLOOR, 2.53, 0, -0.18, (232, 229, 220), bottom=False)
    pf.box("Enamel", a, b, 2.47, 2.53, -0.12, 0.02, white, 0.4, "oB")
    for k in range(5):
        x = M.FOLD - 0.10 - 0.075 * k
        fl = Facet((x, py + 0.02 - 0.72), (x, py + 0.02))
        fl.box("Enamel", 0, 0.05, 1.02, 2.47, -0.018, 0.018, white, 0.4, "oilrTB")
        fl.box("Enamel", 0.67, 0.72, 1.02, 2.47, -0.018, 0.018, white, 0.4, "oilrTB")
        for z in (1.02, 2.41):
            fl.box("Enamel", 0.05, 0.67, z, z + 0.06, -0.018, 0.018, white, 0.4, "oiTB")
        fl.quad("Glass", 0.05, 0.67, 1.08, 2.41, 0.004, (120, 140, 138), room(False, "dark"))
        fl.quad("Glass", 0.05, 0.67, 1.08, 2.41, -0.004, (120, 140, 138), room(False, "dark"), want=(0, 0, -1))
    pf.quad("Stucco", b, u(BR), FLOOR, 2.53, 0, (228, 228, 222))
    # the red neon in the passage, the yellow board with the date
    pr.tube("Neon", [(0.45, 1.93, 0.02), (0.55, 1.82, 0.02), (0.65, 1.93, 0.02)], 0.012, (255, 60, 48), 1.0, 5)
    pr.tube("Neon", [(0.72, 1.82, 0.02), (0.72, 1.93, 0.02), (0.82, 1.92, 0.02), (0.82, 1.88, 0.02), (0.72, 1.87, 0.02), (0.83, 1.82, 0.02)], 0.012, (255, 60, 48), 1.0, 5)
    g = Facet((5.62, 1.55), (6.18, 1.55))
    g.box("Enamel", 0, 0.60, 2.10, 2.42, -0.012, 0.012, (206, 152, 48), 0.45, "oilrTB")
    letters(g.place(0.06, 2.30, 0.014), NEWS + CAFE, 0.48 / 1346, colour=(60, 40, 24))
    g.box("Enamel", 0, 0.60, 1.84, 2.08, -0.012, 0.012, (32, 32, 32), 0.45, "oilrTB")
    sign("31 AUG 2026", g.place(0.03, 1.91, 0.014), 0.10, 0.54, "Arial Black.ttf", (226, 222, 206), depth=0.001)
    for x in (5.64, 6.18):
        tube("Enamel", [(x, 1.55, 2.42), (x, 1.55, zc)], 0.005, INK, 0.5, 4)
    # behind the terrace the body goes on: the north side of the ground floor
    fw(EA, 1.20, D, 0.0, 3.44, [(3.2, 5.6, 1.0, 2.6), (9.0, 10.0, 0.0, 2.2)], (238, 234, 226), step=(0.9, 0.7), dirt=1.5)
    rev(EA, 3.2, 5.6, 1.0, 2.6, 0, -0.14, WHITE)
    slider(EA, 3.2, 5.6, 1.0, 2.6, [4.4], style="dark")
    rev(EA, 9.0, 10.0, 0.0, 2.2, 0, -0.12, WHITE, bottom=False)
    EA.quad("Enamel", 9.0, 10.0, 0, 2.2, -0.12, (150, 150, 144), 0.45)
    EA.box("Enamel", 9.86, 9.90, 0.95, 1.1, -0.12, -0.06, STEEL, 0.3, "olrTB")


def neon_name():
    """The white letters over the steps: open channel letters edged with glass tubes, on two rails."""
    x0, x1, z = M.SIGN
    f = Facet((x0, 0.30), (x1, 0.30))
    s = (x1 - x0) / 1346
    letters(f.place(0, z + 0.02, 0.0), NEWS + CAFE, s, depth=0.07, colour=(250, 249, 244), side=(226, 226, 222), kind="Neon", alpha=0.42, tube_=(255, 252, 244))
    for zz in (z + 0.06, z + 0.20):
        tube("Enamel", [(x0 - 0.02, 0.33, zz), (x1 + 0.02, 0.33, zz)], 0.009, (190, 190, 186), 0.45, 5)
    for x in (x0 + 0.25, (x0 + x1) / 2, x1 - 0.25):
        tube("Enamel", [(x, 0.33, z + 0.06), (x, 0.33, 3.25)], 0.007, (190, 190, 186), 0.45, 5)


def canvas():
    """The two winding awnings: green cloth, a white bar, a long scalloped valance bound in rust, the cafe's name."""
    q = M.AWNING
    f = F0
    ze = q["z"] - q["drop"]
    for (a, b), (la, lb, lz) in zip(M.AWNINGS, M.LETTERS):
        n = round((b - a) / 0.30)
        w = (b - a) / n
        f.box("Enamel", a - 0.05, b + 0.05, q["z"] - 0.09, q["z"] + 0.08, -0.02, 0.16, (24, 74, 54), 0.4, "olrTB")
        m = 6
        for k in range(n):
            u0, u1 = a + w * k, a + w * (k + 1)
            c = tone(GREEN, 0.02, 0.005)
            P = lambda t: (q["z"] - q["drop"] * t - 0.028 * math.sin(PI * t), 0.10 + (q["out"] - 0.10) * t)  # noqa: E731
            for j in range(m):
                (za, da), (zb, db) = P(j / m), P((j + 1) / m)
                pts = [(u0, zb, db), (u1, zb, db), (u1, za, da), (u0, za, da)]
                f.poly("Fabric", pts, c, 0.5, want=(0, 1, 0.2))
                f.poly("Fabric", [(p[0], p[1] - 0.004, p[2]) for p in pts], c * 0.9, 0.5, want=(0, -1, -0.2))
            zv, lo = ze - 0.04, q["hang"] - 0.045
            arc = [((u0 + u1) / 2 + w / 2 * math.cos(t), zv - lo + 0.045 - 0.05 * math.sin(t) ** 0.8) for t in np.linspace(0, PI, 9)]
            for d, s in ((0.002, 1), (-0.002, -1)):
                f.poly("Fabric", [(p[0], p[1], q["out"] + d) for p in [(u0, zv), (u1, zv)] + arc], c, 0.5, want=(0, 0, s))
                for p0, p1 in zip(arc[:-1], arc[1:]):
                    f.poly("Fabric", [(p0[0], p0[1], q["out"] + d * 2), (p1[0], p1[1], q["out"] + d * 2), (p1[0], p1[1] + 0.012, q["out"] + d * 2), (p0[0], p0[1] + 0.012, q["out"] + d * 2)], (136, 72, 54), 0.5, want=(0, 0, s))
        f.box("Enamel", a - 0.02, b + 0.02, ze - 0.045, ze + 0.042, q["out"] - 0.05, q["out"] + 0.012, (246, 246, 243), 0.35, "oilrTB")
        for u, s in ((a + 0.45, 1), (b - 0.45, -1)):                               # the folding arms and their white joints
            el = (u + s * 0.62, q["z"] - 0.24, 0.86)
            f.tube("Enamel", [(u, q["z"] - 0.12, 0.10), el], 0.026, (240, 240, 236), 0.35, 7)
            f.tube("Enamel", [el, (u + s * 0.05, ze - 0.02, q["out"] - 0.05)], 0.022, (240, 240, 236), 0.35, 7)
            f.box("Enamel", u - 0.05, u + 0.05, q["z"] - 0.17, q["z"] + 0.05, 0.10, 0.19, (240, 240, 236), 0.35, "olrTB")
        letters(f.place(la, lz, q["out"] + 0.0055), NEWS + CAFE, (lb - la) / 1346, colour=(246, 246, 242), kind="Fabric", alpha=0.5)


# --- 8th Street's ground floor --------------------------------------------------------------------------------------
def leaf_window(f, u0, u1, z0, z1, n, mid=(1.41, 1.60), d=-0.12, lit=False, see=False):
    """The cafe's windows: tall lights over curtained ones, a broad rail between."""
    fr = tone((226, 224, 216), 0.02)
    frame_(f, u0, u1, z0, z1, d - 0.02, 0.06, 0.08, fr)
    ins = "oTB" + "i" * see
    f.box("Enamel", u0 + 0.06, u1 - 0.06, mid[0], mid[1], d - 0.02, d + 0.05, fr, 0.4, ins)
    if see:                                                                      # its back, seen across the room
        for a, b, za, zb in ((u0, u0 + 0.06, z0, z1), (u1 - 0.06, u1, z0, z1), (u0, u1, z0, z0 + 0.06), (u0, u1, z1 - 0.06, z1)):
            f.quad("Enamel", a, b, za, zb, d - 0.02, fr, 0.4, want=(0, 0, -1))
        f.quad("Enamel", u0 + 0.06, u1 - 0.06, z0 + 0.06, mid[0], d - 0.006, (206, 198, 180), 0.6, want=(0, 0, -1))
    for k in range(n[-1] if isinstance(n, list) else n):
        xs = n[:-1] if isinstance(n, list) else [j / n for j in range(1, n)]
        x = [0.0] + list(xs) + [1.0]
        a, b = u0 + 0.06 + (u1 - u0 - 0.12) * x[k], u0 + 0.06 + (u1 - u0 - 0.12) * x[k + 1]
        if k:
            f.box("Enamel", a - 0.03, a + 0.03, z0 + 0.06, z1 - 0.06, d - 0.02, d + 0.045, fr, 0.4, "olr" + "i" * see)
        if not see:
            pane(f, a, b, mid[1], z1 - 0.06, d, room(lit, "dark"), (84, 96, 94))
        pane(f, a, b, z0 + 0.06, mid[0], d, room(lit or see, "curtain"), (150, 156, 150))


def side_canvas(y0, y1, colour, words=None, out=0.85, z=3.27, drop=0.62, tag=None):
    """A fixed awning on 8th Street, canvas ends, a scalloped valance."""
    u0, u1 = SU(y1), SU(y0)
    awning(SO, u0, u1, z, drop, out, colour, valance=0.23, scallop=0.055, frame=tuple(int(v * 0.86) for v in colour), width=0.17, ends=True)
    if words:
        sign(words, SO.place(u0 + 0.16, z - drop - 0.155, out + 0.004), 0.105, u1 - u0 - 0.32, "Arial Black.ttf", (34, 34, 78), depth=0.0015, kind="Fabric", alpha=0.5, slant=0.16)
        n = math.hypot(drop, out)
        slope = lambda p, q, d=0.0: SO.at((u0 + u1) / 2 - 0.5 + p, z - drop * 0.68 + q * drop / n + d * out / n + 0.004, out * 0.68 - q * out / n + d * drop / n + 0.01)  # noqa: E731
        sign("WYNWOOD", slope, 0.17, 0.52, "Arial Black.ttf", (34, 34, 78), depth=0.0015, kind="Fabric", alpha=0.5, slant=0.1)
        sign("WALLS", lambda p, q, d=0.0: slope(p + 0.56, q - 0.03, d), 0.23, 0.44, "Arial Black.ttf", (34, 34, 78), depth=0.0015, kind="Fabric", alpha=0.5, slant=-0.1)
    if tag:
        letters(SO.place((u0 + u1) / 2 - 0.27, z - drop - 0.15, out + 0.004), NEWS + CAFE, 0.54 / 1346, colour=(206, 222, 210), kind="Fabric", alpha=0.5)


def side_ground():
    """8th Street below the first eyebrow: the cafe's windows, the back rooms, the museum shop's yellow canvas."""
    y0, y1, zb, zh = M.OPENING
    holes = [(SU(y1), SU(0.0), BASE, zh)]
    ws = []
    for a, b, k in M.SHOP:
        z0, z1 = {"wide": (0.88, 2.92), "three": (0.92, 2.92), "slot": (0.92, 2.92), "shutter": (0.03, 2.60)}[k]
        ws.append((SU(b), SU(a), z0, z1, k))
    ws += [(SU(28.78), SU(26.12), 0.96, 2.90, "shop3"), (SU(32.94), SU(32.02), 0.06, 2.90, "door"), (SU(30.92), SU(30.14), 0.96, 2.86, "slot2"), (SU(37.70), SU(34.13), 0.96, 2.92, "shop4")]
    holes += [w[:4] for w in ws]
    y_end = SU(0.28)
    fw(SO, 0, SU(1.254), 0.0, 3.44, holes + [(SU(2.8), y_end, 0, BASE)], PINKISH, [(0, SU(2.8), 0, M.BAND, BEIGE)], step=(0.45, 0.45), dirt=1.4)
    fw(SO, SU(1.254), SU(0.0), zh, 3.44, colour=(238, 234, 226), foot=False)
    SO.poly("Stucco", [(SU(y1), zh, 0), (SU(0.0), zh, 0), (SU(0.0), zh, -0.16), (SU(y1), zh, -0.16)], PINKISH, 0.14, want=(0, -1, 0))
    SO.quad("Stucco", SU(y1), SU(0.0), zh, 3.44, -0.16, (232, 228, 218), want=(0, 0, -1))
    for u0, u1, z0, z1, k in ws:
        rev(SO, u0, u1, z0, z1, 0, -0.205 if k == "wide" else -0.14, dirty(PINKISH, 0.03))
        SO.box("Stucco", u0 - 0.03, u1 + 0.03, z0 - 0.045, z0, -0.02, 0.03, dirty(WHITE, 0.12), 0.14, "olrTB")
        if k == "wide":
            leaf_window(SO, u0, u1, z0, z1, [0.128, 0.345, 0.64, 0.866, 5], see=True)
        elif k == "three":
            leaf_window(SO, u0, u1, z0, z1, [0.27, 0.74, 3], lit=u0 > SU(18))
        elif k == "slot":
            leaf_window(SO, u0, u1, z0, z1, 1, (0.93, 0.985) if u0 > SU(13) else (1.42, 1.60))
        elif k == "shutter":
            for j in range(22):
                z = z0 + (z1 - z0) * j / 22
                SO.box("Enamel", u0, u1, z + 0.006, z + (z1 - z0) / 22, -0.10, -0.085 + 0.012 * (j % 2 == 0), tone((206, 196, 178), 0.02), 0.5, "oTB")
        elif k in ("shop3", "shop4"):
            n = int(k[-1])
            fixed(SO, u0, u1, z0, z1, n, 1, None, (186, 178, 164), -0.12, 0.05, "dark", 0.055)
            words = ["PRINTS", "BOOKS", "FIGURES"][::-1] if n == 3 else ["DECOR", "CULTURE", "COLLECTIBLES", "GIFTS"]
            for j, t in enumerate(words):
                a = u0 + 0.055 + (u1 - u0 - 0.11) * (j + 1) / n - 0.10
                ln = min(1.5, 0.125 * len(t))
                sign(t, lambda p, q, d=0.0, a=a: SO.at(a - q, z0 + 0.10 + p, -0.105 + d), 0.105, ln, "Arial.ttf", (232, 234, 230), depth=0.0012)
            # shelves with goods, seen close behind the glass
            for j in range(n * 4):
                a = u0 + 0.15 + (u1 - u0 - 0.3) * RNG.random()
                h = RNG.uniform(0.12, 0.34)
                SO.quad("Enamel", a, a + RNG.uniform(0.08, 0.2), z0 + 0.06, z0 + 0.06 + h, -0.107, tone(RNG.choice([(150, 60, 50), (70, 90, 130), (190, 160, 90), (90, 80, 76), (180, 180, 172)]), 0.1), 0.4)
        elif k == "slot2":
            fixed(SO, u0, u1, z0, z1, 1, 1, None, (186, 178, 164), -0.12, 0.05, "dark", 0.055)
        elif k == "door":
            frame_(SO, u0, u1, z0, z1, -0.14, 0.05, 0.06, (150, 138, 120))
            SO.box("Enamel", u0 + 0.05, u1 - 0.05, 2.28, 2.34, -0.14, -0.08, (150, 138, 120), 0.4, "oTB")
            SO.quad("Glass", u0 + 0.05, u1 - 0.05, 2.34, z1 - 0.05, -0.12, (90, 100, 98), room(True, "dark"))
            frame_(SO, u0 + 0.06, u1 - 0.06, z0 + 0.02, 2.27, -0.135, 0.09, 0.05, (168, 156, 136))
            SO.quad("Glass", u0 + 0.14, u1 - 0.14, z0 + 0.10, 2.19, -0.12, (90, 100, 98), room(True, "dark"))
            SO.box("Enamel", u0 + 0.14, u1 - 0.14, 1.03, 1.09, -0.13, -0.085, (168, 156, 136), 0.4, "oTB")
            SO.tube("Enamel", [(u1 - 0.17, 0.95, -0.09), (u1 - 0.17, 0.95, -0.05), (u1 - 0.17, 1.35, -0.05), (u1 - 0.17, 1.35, -0.09)], 0.012, STEEL, 0.3, 6)
            SO.quad("Enamel", u0 + 0.25, u0 + 0.45, 1.45, 1.72, -0.114, (226, 226, 220), 0.4)
    for k, (a, b) in enumerate(M.CANVAS):
        side_canvas(a, b, M.SAND if k == 3 else GREEN, tag=(k in (0, 2, 5)))
    for a, b in M.WYNWOOD:
        side_canvas(a, b, M.YELLOW, "STREET ART MUSEUM SHOP")
    # the accessible entrance's plate, a vent, sconces, cameras, conduit
    SO.box("Enamel", SU(3.21), SU(2.91), 0.90, 1.34, 0, 0.012, (30, 70, 132), 0.4, "olrTB")
    for a, b in zip(np.linspace(-2.6, 1.0, 9)[:-1], np.linspace(-2.6, 1.0, 9)[1:]):
        SO.poly("Enamel", [(SU(3.06) + r_ * math.cos(t), 1.17 + r_ * math.sin(t), 0.013) for r_, t in ((0.047, a), (0.07, a), (0.07, b), (0.047, b))], (236, 240, 244), 0.4)
    SO.quad("Enamel", SU(3.075), SU(3.045), 1.18, 1.27, 0.0135, (236, 240, 244), 0.4)
    SO.quad("Enamel", SU(3.05), SU(2.99), 1.19, 1.215, 0.0135, (236, 240, 244), 0.4)
    for k in range(3):
        SO.quad("Enamel", SU(3.17), SU(2.95), 1.03 - 0.04 * k, 1.05 - 0.04 * k, 0.013, (226, 232, 240), 0.4)
    lathe_vent = [(SU(3.07) + 0.07 * math.cos(t), 1.77 + 0.07 * math.sin(t), 0.004) for t in np.linspace(0, 2 * PI, 17)[:-1]]
    SO.poly("Enamel", lathe_vent, (96, 90, 84), 0.8)
    for y in (3.02, 9.28, 16.6, 25.3, 33.62):
        SO.tube("Enamel", [(SU(y), 2.72, 0.02), (SU(y) + 0.10, 2.64, 0.16)], [0.045, 0.055], (222, 222, 216), 0.4, 8)
    SO.tube("Enamel", [(SU(3.24), 2.80, 0.018), (SU(3.24), 3.22, 0.018), (SU(3.18), 3.30, 0.018), (SU(1.0), 3.30, 0.018)], 0.012, (226, 220, 210), 0.5, 5)
    SO.box("Enamel", SU(1.62), SU(1.42), 3.18, 3.30, 0.0, 0.09, (232, 232, 228), 0.4, "olrTB")
    for y in (12.99, 20.0, 27.3):
        SO.tube("Enamel", [(SU(y), 3.0, 0.02), (SU(y), 3.40, 0.02)], 0.011, (214, 206, 196), 0.5, 5)


# --- Behind, and the roof -------------------------------------------------------------------------------------------
def alley():
    """Ocean Court's side: a service door under a half-dome of canvas, louvres, shutters, pipes."""
    c = (232, 228, 218)
    holes = [(BU(2.97), BU(1.14), 1.50, 3.06), (BU(7.5), BU(6.1), 0.0, 1.95), (BU(10.0), BU(9.0), 1.95, 3.10), (BU(13.2), BU(11.0), 0.05, 2.90)]
    fw(BK, 0, BR, 0.0, 3.44, holes, c, step=(0.6, 0.5), dirt=1.7)
    fw(BK, 0, BR, -0.45, 0.0, colour=(176, 168, 156), step=(1.5, 0.5), dirt=0.6)
    fw(SO, 0, 3.0, -0.2, 0.0, colour=(176, 168, 156), step=(1.5, 0.5), dirt=0.6)
    for h in holes:
        rev(BK, *h, 0, -0.14, c)
    u0, u1, z0, z1 = holes[0]
    frame_(BK, u0, u1, z0, z1, -0.12, 0.07, 0.09, (238, 238, 234))
    for a, b in ((u0 + 0.07, (u0 + u1) / 2 - 0.03), ((u0 + u1) / 2 + 0.03, u1 - 0.07)):
        BK.quad("Enamel", a, b, z0 + 0.07, z1 - 0.07, -0.10, (124, 146, 146), 0.18)
    BK.box("Enamel", (u0 + u1) / 2 - 0.035, (u0 + u1) / 2 + 0.035, z0 + 0.07, z1 - 0.07, -0.12, -0.05, (238, 238, 234), 0.4, "olr")
    u0, u1, z0, z1 = holes[1]
    frame_(BK, u0, u1, 0.0, z1, -0.12, 0.06, 0.07, (120, 104, 92))
    BK.quad("Enamel", u0 + 0.06, u1 - 0.06, 0.02, z1 - 0.06, -0.09, (134, 112, 98), 0.5)
    BK.quad("Enamel", u1 - 0.32, u1 - 0.18, 1.0, 1.6, -0.088, (60, 66, 66), 0.2)
    lathe("Enamel", tuple(BK.at(u0 + 0.16, 0, -0.05)[:2]), [(0.0, 0.92), (0.028, 0.94), (0.028, 0.98), (0.0, 1.0)], (190, 160, 90), 0.3, 8)
    # the half-dome
    uc, r, zz = (u0 + u1) / 2, 0.92, 1.98
    n, m = 10, 5
    pt_ = lambda i, j: BK.at(uc - r * math.cos(PI * i / n) * math.cos(PI / 2 * j / m), zz + 0.10 + 0.62 * math.sin(PI / 2 * j / m), 0.02 + r * 0.78 * math.sin(PI * i / n) * math.cos(PI / 2 * j / m))  # noqa: E731
    mid = BK.at(uc, zz, 0.0)
    cl = (182, 172, 156)
    for i in range(n):
        for j in range(m):
            q = [pt_(i, j), pt_(i + 1, j), pt_(i + 1, j + 1), pt_(i, j + 1)]
            q = q if j < m - 1 else q[:3]
            o = sum(q) / len(q) - mid
            G.poly("Fabric", q, tone(cl, 0.02), 0.5, want=o)
            G.poly("Fabric", [p - o * 0.006 for p in q], L(cl) * 0.8, 0.5, want=-o)
        a, b = pt_(i, 0), pt_(i + 1, 0)
        o = (a + b) / 2 - mid
        o[2] = 0
        G.poly("Fabric", [a, b, b - Z * 0.2, a - Z * 0.2], cl, 0.5, want=o)
        G.poly("Fabric", [p - o * 0.006 for p in (a, b, b - Z * 0.2, a - Z * 0.2)], L(cl) * 0.8, 0.5, want=-o)
    sign("HOTEL", lambda p, q, d=0.0: BK.at(uc - 0.25 + p, zz - 0.05 + q, 0.02 + r * 0.78 + d), 0.10, 0.5, "Arial Black.ttf", (88, 78, 70), depth=0.002)
    u0, u1, z0, z1 = holes[2]
    frame_(BK, u0, u1, z0, z1, -0.10, 0.05, 0.08, (150, 148, 140))
    for k in range(14):
        z = z0 + 0.06 + (z1 - z0 - 0.1) * k / 14
        BK.poly("Enamel", [(u0 + 0.05, z, -0.05), (u1 - 0.05, z, -0.05), (u1 - 0.05, z + 0.07, -0.10), (u0 + 0.05, z + 0.07, -0.10)], tone((150, 148, 140), 0.03), 0.5, want=(0, 0.4, 1))
    u0, u1, z0, z1 = holes[3]
    for j in range(26):
        z = z0 + (z1 - z0) * j / 26
        BK.box("Enamel", u0, u1, z + 0.006, z + (z1 - z0) / 26, -0.11, -0.095 + 0.012 * (j % 2 == 0), tone((186, 184, 176), 0.02), 0.5, "oTB")
    BK.box("Enamel", u0 - 0.05, u1 + 0.05, z1, z1 + 0.32, 0, 0.30, (196, 194, 186), 0.5, "olrTB")
    # louvred gate, hood, meters, pipes, conduit, camera
    for k in range(9):
        BK.box("Enamel", BU(9.5) + 0.11 * k, BU(9.5) + 0.11 * k + 0.05, 0.05, 0.95, 0.02, 0.05, (60, 60, 58), 0.5, "olrT")
    pipe = (214, 212, 204)
    BK.tube("Enamel", [(BU(10.95), 0.0, 0.07), (BU(10.95), 9.7, 0.07)], 0.05, pipe, 0.5, 8)
    BK.tube("Enamel", [(BU(5.4), 0.3, 0.09), (BU(5.4), 2.75, 0.09), (BU(5.5), 2.95, 0.09), (BU(6.0), 3.02, 0.09), (BU(10.6), 3.05, 0.09)], 0.055, pipe, 0.5, 8)
    BK.box("Enamel", BU(5.7), BU(5.1), 2.50, 2.72, 0.0, 0.42, (206, 204, 196), 0.5, "olrTB")
    BK.tube("Enamel", [(BU(0.05), 3.25, 0.02), (BU(0.05), 3.90, 0.02), (BU(9.4), 3.62, 0.02)], 0.012, (196, 190, 180), 0.5, 5)
    BK.box("Enamel", BU(0.42), BU(0.32), 3.12, 3.22, 0, 0.16, INK, 0.4, "olrTB")
    for x in (8.15, 8.55):
        BK.box("Enamel", BU(x) - 0.16, BU(x) + 0.16, 0.95, 1.45, 0, 0.13, (170, 172, 168), 0.5, "olrTB")
        p = BK.at(BU(x), 1.32, 0.14)
        BK.poly("Glass", [(BU(x) + 0.08 * math.cos(t), 1.30 + 0.08 * math.sin(t), 0.135) for t in np.linspace(0, 2 * PI, 13)[:-1]], (120, 130, 130), 0.9)


def roofs():
    """The white roof, its parapets, the stair and lift house, the rows of small condensers."""
    G.poly("Stucco", [(0.0, YB + 0.0, ROOF), (BR, YB, ROOF), (BR, D, ROOF), (0, D, ROOF)], STYLE.roof, 0.3, want=Z)
    t = 0.20
    for f, a, b in ((SO, 0, SU(YB)), (EA, YB, D), (BK, 0, BR)):
        f.quad("Stucco", a, b, ROOF, TOP, -t, dirty(WHITE, 0.2), 0.2, want=(0, 0, -1))
        f.box("Stucco", a, b, TOP, TOP + 0.05, -t - 0.02, 0.025, dirty(WHITE, 0.14), 0.16, "oilrTB")
    f = Facet((0, YB), (BR, YB))
    f.quad("Stucco", 0, t, ROOF, TOP, 0, WHITE)
    f.quad("Stucco", BR - t, BR, ROOF, TOP, 0, WHITE)
    for x, y0, y1 in ((3.3, 5.0, 33.0), (10.2, 13.0, 33.0)):                           # walkway mats
        for y in np.arange(y0, y1, 0.95):
            box("Stone", (x, y, ROOF), (x + 0.75, y + 0.88, ROOF + 0.02), tone((168, 168, 164), 0.05), 0.3, "xXyYZ")
    for y in np.arange(6.0, 12.0, 0.95):
        box("Stone", (4.3, y, ROOF), (5.05, y + 0.88, ROOF + 0.02), tone((168, 168, 164), 0.05), 0.3, "xXyYZ")
    bulkhead(8.6, 5.2, 13.2, 11.6, ROOF, 2.75, WHITE)
    g = Facet((8.6, 11.6), (8.6, 5.2))
    g.box("Enamel", 3.8, 4.8, ROOF + 0.05, ROOF + 2.1, 0, 0.04, (150, 150, 146), 0.45, "olrT")
    for k, x in enumerate((5.4, 7.2, 8.6)):                                           # small condensers on rails
        for i in range(7 if k else 6):
            y = 14.0 + 1.35 * i
            for s in (0.12, 0.62):
                box("Enamel", (x - 0.05, y + s, ROOF), (x + 0.45, y + s + 0.05, ROOF + 0.12), (120, 120, 116), 0.5, "xXyYZ")
            rbox("Enamel", (x, y, ROOF + 0.12), (x + 0.36, y + 0.82, ROOF + 0.70), tone((214, 214, 206), 0.03), 0.5, 0.012, True)
            q = V3(x - 0.004, y + 0.36, ROOF + 0.41)
            G.poly("Enamel", [q + V3(0, 0.23 * math.cos(v), 0.23 * math.sin(v)) for v in np.linspace(0, 2 * PI, 15)[:-1]], (70, 72, 72), 0.6, want=(-1, 0, 0))
            tube("Enamel", [(x + 0.36, y + 0.1, ROOF + 0.3), (x + 0.5, y + 0.1, ROOF + 0.05), (x + 0.75, y + 0.1, ROOF + 0.04)], 0.018, (60, 60, 60), 0.7, 5)
    for x, y, w, d, h in ((5.2, 25.4, 2.0, 1.2, 1.3), (8.2, 25.8, 1.7, 1.2, 1.2), (6.2, 29.4, 2.4, 1.6, 1.5), (9.0, 30.6, 1.4, 1.1, 1.1)):
        rooftop(x, y, ROOF, w, d, h)
    beam((6.2, 26.6, ROOF + 0.35), (6.4, 29.4, ROOF + 0.35), 0.45, 0.35, (200, 200, 194), alpha=0.5)
    for x, y, h in ((2.0, 9.0, 0.6), (11.8, 17.0, 0.7), (1.8, 21.0, 0.6), (12.0, 27.5, 0.8), (4.0, 35.5, 0.6), (9.6, 36.0, 0.9)):
        lathe("Enamel", (x, y), [(0.05, ROOF), (0.05, ROOF + h), (0.0, ROOF + h)], (198, 198, 192), 0.5, 8)
    lathe("Enamel", (3.0, 31.6), [(0.30, ROOF), (0.30, ROOF + 0.35), (0.38, ROOF + 0.37), (0.38, ROOF + 0.55), (0.0, ROOF + 0.62)], (204, 204, 198), 0.5, 16)


# --- The pavement cafe ------------------------------------------------------------------------------------------------
def setting(x, y, z, r, n=2):
    """Plates with rolled white napkins, glasses, a small pot."""
    for k in range(n):
        a = 2 * PI * k / n + RNG.uniform(-0.25, 0.25)
        c, s = math.cos(a), math.sin(a)
        p = V3(x + r * c, y + r * s, z)
        t = V3(-s, c)
        q = [p + t * 0.10 + V3(c, s) * 0.045, p - t * 0.10 + V3(c, s) * 0.045, p - t * 0.10 - V3(c, s) * 0.045, p + t * 0.10 - V3(c, s) * 0.045]
        for a_, b_ in zip(q, q[1:] + q[:1]):
            G.poly("Enamel", [a_ + Z * 0.004, b_ + Z * 0.004, (b_ - p) * 0.7 + p + Z * 0.034, (a_ - p) * 0.7 + p + Z * 0.034], (244, 243, 238), 0.7, want=(a_ + b_) / 2 - p + Z * 0.05)
        G.poly("Enamel", [(v - p) * 0.7 + p + Z * 0.034 for v in q], (248, 247, 242), 0.7, want=Z)
        lathe("Enamel", tuple((p + t * 0.17)[:2]), [(0.030, z + 0.002), (0.034, z + 0.115), (0.0, z + 0.10)], (206, 218, 220), 0.08, 7)
    lathe("Enamel", (x + 0.02, y - 0.02), [(0.034, z), (0.036, z + 0.06), (0.0, z + 0.06)], (80, 60, 48), 0.3, 7)


def folding(x, y, yaw, z=0.03):
    """A folding chair: crossed black iron, brown slats."""
    c, s = math.cos(yaw), math.sin(yaw)
    f = Facet((x + s * 0.20, y - c * 0.20), (x - s * 0.20, y + c * 0.20))
    h, w = 0.45, 0.40
    for u in (0.0, w):
        tube("Enamel", [f.at(u, z, 0.24), f.at(u, z + h * 0.52, 0.0), f.at(u, z + h, -0.17), f.at(u, z + 0.86, -0.235)], 0.011, INK, 0.45, 5)
        tube("Enamel", [f.at(u * 0.94 + 0.012, z, -0.27), f.at(u * 0.94 + 0.012, z + h * 0.52, 0.02), f.at(u * 0.94 + 0.012, z + h - 0.01, 0.19)], 0.010, INK, 0.45, 5)
    for zz, d in ((0.10, 0.19), (0.10, -0.215)):
        f.tube("Enamel", [(0.0, z + zz, d), (w, z + zz, d)], 0.008, INK, 0.45, 4)
    for k in range(6):
        d = 0.19 - 0.066 * k
        f.box("Enamel", 0.005, w - 0.005, z + h, z + h + 0.014, d - 0.050, d, tone(SLAT, 0.10, 0.02), 0.5, "oilrTB")
    for k in range(3):
        zz = z + 0.665 + 0.066 * k
        d = -0.198 - 0.018 * k
        f.box("Enamel", 0.0, w, zz, zz + 0.052, d - 0.004, d + 0.009, tone(SLAT, 0.10, 0.02), 0.5, "oilrTB")


def caned(x, y, yaw, z=0.03):
    """A bent cane chair with a tall oval back, woven grey."""
    c, s = math.cos(yaw), math.sin(yaw)
    f = Facet((x + s * 0.22, y - c * 0.22), (x - s * 0.22, y + c * 0.22))
    cane, h = tone(CANE, 0.06), 0.45
    wv = tone(WEAVE, 0.05)
    for u, d0, d1 in ((0.05, 0.17, 0.22), (0.39, 0.17, 0.22), (0.05, -0.17, -0.25), (0.39, -0.17, -0.25)):
        q = 0.02 if u < 0.2 else -0.02
        tube("Enamel", [f.at(u + q, z + h - 0.02, d0), f.at(u - q, z, d1)], 0.015, cane, 0.45, 5, caps=False)
    f.tube("Enamel", [(0.06, z + 0.24, 0.19), (0.38, z + 0.24, 0.19), (0.38, z + 0.24, -0.20), (0.06, z + 0.24, -0.20)], 0.009, cane, 0.45, 4, True)
    e = lambda k: -0.19 - 0.12 * (k / 0.47) ** 1.2  # noqa: E731
    half = lambda k: 0.20 * (1 - (abs(k - 0.18) / 0.315) ** (2.6 if k > 0.18 else 4.0)) ** 0.42  # noqa: E731
    ks = [0.0, 0.10, 0.20, 0.30, 0.38, 0.44, 0.48]
    edge = [(0.22 - half(k), z + h + k, e(k)) for k in ks] + [(0.22, z + h + 0.495, e(0.495))] + [(0.22 + half(k), z + h + k, e(k)) for k in ks[::-1]]
    tube("Enamel", [f.at(*q) for q in edge], 0.017, wv, 0.5, 5, caps=False)
    for a, b in zip(ks[:-1], ks[1:]):
        q = [(0.22 - half(a), z + h + a, e(a)), (0.22 + half(a), z + h + a, e(a)), (0.22 + half(b), z + h + b, e(b)), (0.22 - half(b), z + h + b, e(b))]
        f.poly("Enamel", q, L(wv) * 0.94, 0.7)
        f.poly("Enamel", [(u, v, d - 0.010) for u, v, d in q], L(wv) * 0.94, 0.7, want=(0, 0, -1))
    for k in np.arange(0.05, 0.46, 0.041):                                        # its weave: darker lines across both faces
        w = half(k) - 0.014
        for dd, n in ((0.003, 1), (-0.013, -1)):
            f.poly("Enamel", [(0.22 - w, z + h + k, e(k) + dd), (0.22 + w, z + h + k, e(k) + dd), (0.22 + w, z + h + k + 0.011, e(k + 0.011) + dd), (0.22 - w, z + h + k + 0.011, e(k + 0.011) + dd)], L(wv) * 0.62, 0.7, want=(0, 0, n))
    seat = [(0.05, -0.20), (0.39, -0.20), (0.43, -0.10), (0.42, 0.14), (0.35, 0.215), (0.09, 0.215), (0.02, 0.14), (0.01, -0.10)]
    f.poly("Enamel", [(u, z + h + 0.012, d) for u, d in seat], L(wv), 0.7, want=(0, 1, 0))
    f.poly("Enamel", [(u, z + h - 0.02, d) for u, d in seat], L(wv) * 0.7, 0.7, want=(0, -1, 0))
    for (a, b), (c_, d) in zip(seat, seat[1:] + seat[:1]):
        f.poly("Enamel", [(a, z + h - 0.02, b), (c_, z + h - 0.02, d), (c_, z + h + 0.012, d), (a, z + h + 0.012, b)], cane, 0.5, want=((a + c_) / 2 - 0.22, 0, (b + d) / 2))


def stone_table(x, y, r=0.40, z=0.03, dark=False):
    c = tone((58, 62, 66) if dark else (196, 192, 184), 0.03)
    lathe("Enamel", (x, y), [(0.0, z + 0.70), (r, z + 0.70), (r + 0.010, z + 0.72), (r, z + 0.742), (0.0, z + 0.742)], c, 0.35, 24)
    if dark:
        for k in range(4):
            a = PI / 4 + PI / 2 * k
            tube("Enamel", [(x + 0.27 * math.cos(a), y + 0.27 * math.sin(a), z), (x + 0.03 * math.cos(a), y + 0.03 * math.sin(a), z + 0.36), (x + 0.24 * math.cos(a), y + 0.24 * math.sin(a), z + 0.70)], 0.012, INK, 0.45, 5)
    else:
        lathe("Enamel", (x, y), [(0.24, z), (0.24, z + 0.025), (0.05, z + 0.05), (0.032, z + 0.09), (0.032, z + 0.70)], INK, 0.45, 12)
    setting(x, y, z + 0.742, r * 0.62, 4 if dark and RNG.random() < 0.4 else 2)


def party(x, y, kinds, yaw=0.0, r=0.40, dark=False):
    """A table and its chairs: kinds, one letter a chair (f folding, c caned) round from yaw."""
    stone_table(x, y, r, dark=dark)
    for k, ch in enumerate(kinds):
        a = yaw + 2 * PI * k / len(kinds) + RNG.uniform(-0.10, 0.10)
        q = r + 0.27 + RNG.uniform(-0.05, 0.10)
        (folding if ch == "f" else caned)(x + q * math.cos(a), y + q * math.sin(a), a + PI + RNG.uniform(-0.2, 0.2))


def brolly(x, y, r=1.23, zr=2.40, zt=2.80, bulbs=True):
    """A square green market umbrella, 2.45 m, eight ribs, no valance; bulbs strung below it."""
    pole = (206, 208, 204)
    tip = [V3(x + r * a, y + r * b, zr) for a, b in ((-1, -1), (0, -1.0), (1, -1), (1.0, 0), (1, 1), (0, 1.0), (-1, 1), (-1.0, 0))]
    tip = [p + Z * (0.045 if k % 2 else 0.0) for k, p in enumerate(tip)]
    top = V3(x, y, zt)
    m = 5
    for k in range(8):
        a, b = tip[k], tip[(k + 1) % 8]
        c = tone(GREEN, 0.02, 0.006)
        n = np.cross(b - a, top - a)
        n = n if n[2] > 0 else -n
        s = 3
        P = lambda i, j: (lambda t, u: a + (b - a) * u + (top - a - (b - a) * u) * t - Z * (0.035 * math.sin(PI * min(1, t * 1.05)) + 0.055 * math.sin(PI * u) * (1 - t) ** 1.5))(i / m, j / s)  # noqa: E731
        for i in range(m):
            for j in range(s):
                q = [P(i, j), P(i, j + 1), P(i + 1, j + 1), P(i + 1, j)]
                q = q if i < m - 1 else q[:2] + [top]
                G.poly("Fabric", q, c, 0.5, want=Z)
                G.poly("Fabric", [v - Z * 0.006 for v in q], c * 0.85, 0.5, want=-Z)
        rib = [a - Z * 0.030, a + (top - a) * 0.5 - Z * 0.075, top - Z * 0.10]
        tube("Enamel", rib, 0.010, pole, 0.45, 5)
        tube("Enamel", [a + (top - a) * 0.52 - Z * 0.085, (x, y, zr - 0.18)], 0.008, pole, 0.45, 5)
        G.poly("Enamel", [a + V3(math.cos(t), math.sin(t)) * 0.022 - Z * 0.022 for t in np.linspace(0, 2 * PI, 7)[:-1]], pole, 0.4, want=-Z)
        if bulbs and k % 2 == 0:
            q = tip[(k + 2) % 8]
            pa, pb = a + (top - a) * 0.10 - Z * 0.10, q + (top - q) * 0.10 - Z * 0.10
            hub = V3(x, y, zr + 0.02)
            for p0, p1, cnt in ((pa, pb, 5), (pa, hub, 4)):
                line = [p0 + (p1 - p0) * t - Z * 0.09 * math.sin(PI * t) for t in np.linspace(0, 1, cnt + 1)]
                tube("Enamel", line, 0.0035, INK, 0.6, 3, caps=False)
                for v in line[1:-1]:
                    lathe("Neon", (v[0], v[1]), [(0.0, v[2] - 0.075), (0.021, v[2] - 0.055), (0.016, v[2] - 0.02), (0.0, v[2] - 0.012)], (255, 214, 140), 0.5, 5)
    lathe("Enamel", (x, y), [(0.027, 0.05), (0.027, zt - 0.02), (0.0, zt - 0.02)], pole, 0.35, 10)
    lathe("Enamel", (x, y), [(0.0, zt - 0.014), (0.075, zt - 0.012), (0.06, zt + 0.03), (0.022, zt + 0.055), (0.018, zt + 0.085), (0.0, zt + 0.09)], (224, 222, 214), 0.4, 10)
    lathe("Enamel", (x, y), [(0.40, 0.03), (0.41, 0.06), (0.39, 0.115), (0.07, 0.13), (0.05, 0.16), (0.05, 0.42), (0.0, 0.42)], (170, 168, 160), 0.7, 22)


def easel(x, y, yaw, big=1.0):
    """A silver menu easel: a tilted white sheet with cut corners in a pale blue frame, on two steel legs."""
    c, s = math.cos(yaw), math.sin(yaw)
    f = Facet((x - 0.36 * c, y - 0.36 * s), (x + 0.36 * c, y + 0.36 * s))
    tilt = 0.52
    P = lambda u, v, d=0.0: f.at(0.36 + (u - 0.36) * big, 0.62 + v * big * math.cos(tilt) + d * math.sin(tilt), -v * big * math.sin(tilt) + d * math.cos(tilt) + 0.24)  # noqa: E731
    way = P(0, 0, 1) - P(0, 0, 0)

    def cut(m, q):
        return [(m + q, m), (0.72 - m - q, m), (0.72 - m, m + q), (0.72 - m, 0.86 - m - q), (0.72 - m - q, 0.86 - m), (m + q, 0.86 - m), (m, 0.86 - m - q), (m, m + q)]
    o = cut(0, 0.07)
    G.poly("Enamel", [P(u, v, 0.0) for u, v in o], (150, 166, 196), 0.35, want=way)
    G.poly("Enamel", [P(u, v, -0.035) for u, v in o], (120, 122, 124), 0.4, want=-way)
    ctr = P(0.36, 0.43, -0.017)
    for a, b in zip(o, o[1:] + o[:1]):
        G.poly("Enamel", [P(*a, 0), P(*b, 0), P(*b, -0.035), P(*a, -0.035)], (176, 182, 196), 0.35, want=(P(*a) + P(*b)) / 2 - ctr)
    G.poly("Enamel", [P(u, v, 0.003) for u, v in cut(0.045, 0.05)], (246, 246, 244), 0.25, want=way)
    pl = lambda u, v, d=0.0: P(u, v, 0.005 + d)  # noqa: E731
    sign("SPECIALS", lambda u, v, d=0.0: pl(0.23 + u, 0.66 + v, d), 0.055, 0.26, "Arial Black.ttf", (54, 66, 92), depth=0.001)
    for u, v, w, h, col in ((0.12, 0.46, 0.13, 0.10, (120, 70, 90)), (0.31, 0.47, 0.13, 0.10, (150, 150, 70)), (0.49, 0.45, 0.13, 0.11, (190, 90, 60)), (0.14, 0.22, 0.16, 0.12, (180, 80, 50)), (0.42, 0.22, 0.16, 0.12, (90, 120, 60))):
        G.poly("Enamel", [pl(u + w / 2 + w / 2 * math.cos(t), v + h / 2 + h / 2 * math.sin(t)) for t in np.linspace(0, 2 * PI, 11)[:-1]], col, 0.4, want=way)
        for k in range(3):
            G.poly("Enamel", [pl(u, v - 0.022 - 0.016 * k), pl(u + w * 0.9, v - 0.022 - 0.016 * k), pl(u + w * 0.9, v - 0.014 - 0.016 * k), pl(u, v - 0.014 - 0.016 * k)], (120, 120, 124), 0.5, want=way)
    for u in (0.27, 0.45):
        f.box("Enamel", u - 0.02, u + 0.02, 0.05, 0.95, 0.02, 0.06, (196, 198, 200), 0.3, "oilrT")
    f.box("Enamel", 0.05, 0.67, 0.03, 0.065, -0.20, 0.32, (150, 152, 154), 0.4, "oilrT")


def host_stand():
    x0, x1, y0, y1, zt = 7.95, 8.55, -3.05, -2.47, 1.20
    rbox("Enamel", (x0, y0, 0.03), (x1, y1, zt), (60, 60, 57), 0.5, 0.012)
    f = Facet((x0, y0), (x1, y0))
    s = 0.40 / 700
    for fat, d, c in ((0.030, 0.012, (52, 64, 190)), (0.022, 0.016, (246, 246, 250))):
        letters(f.place(0.10, 0.90, d), NEWS, s, depth=0.0, colour=c, fat=fat)
        letters(f.place(0.09, 0.72, d), CAFE, s, x0=784, depth=0.0, colour=c, fat=fat)
    letters(f.place(0.10, 0.90, 0.0175), NEWS, s, colour=(34, 36, 66))
    letters(f.place(0.09, 0.72, 0.0175), CAFE, s, x0=784, colour=(34, 36, 66))
    rbox("Enamel", (x0 + 0.26, y0 + 0.12, zt), (x0 + 0.52, y0 + 0.16, zt + 0.10), (240, 240, 238), 0.4, 0.004)


def tub(x, y):
    """A galvanised tub with a clusia bush."""
    st = tone((186, 188, 190), 0.02)
    prof = [(0.44, 0.03)] + [(0.455 + 0.006 * (k % 2), 0.05 + 0.065 * k) for k in range(8)] + [(0.485, 0.53), (0.485, 0.56), (0.45, 0.56), (0.44, 0.48), (0.0, 0.48)]
    lathe("Enamel", (x, y), prof, st, 0.35, 28)
    bush((x, y, 0.84), (0.47, 0.47, 0.36), greens=[(110, 158, 44), (132, 178, 58), (90, 136, 38), (150, 190, 76)], size=0.24, kind="broad", cover=3.0)


def drum(x, y, z, yaw, r=0.31, foot=None, hang=None):
    """A black drum-cage fan: on its post, or hung."""
    ink = (34, 34, 36)
    if foot is not None:
        tube("Enamel", [(x, y + 0.10, foot + 0.03), (x, y + 0.10, z)], 0.026, ink, 0.4, 7)
        lathe("Enamel", (x, y + 0.10), [(0.27, foot), (0.27, foot + 0.05), (0.07, foot + 0.07), (0.0, foot + 0.07)], ink, 0.5, 16)
    if hang is not None:
        tube("Enamel", [(x, y + 0.05, z + r * 0.7), (x, y + 0.05, hang)], 0.014, ink, 0.4, 6)
    c, s = math.cos(yaw), math.sin(yaw)
    f = Facet((x - r * c, y - r * s), (x + r * c, y + r * s))
    P = lambda a, q, d: (r + a * math.cos(q), z + a * math.sin(q), d)  # noqa: E731
    for a, b in zip(np.linspace(0, 2 * PI, 19)[:-1], np.linspace(0, 2 * PI, 19)[1:]):       # the drum
        q = [P(r, a, -0.012), P(r, b, -0.012), P(r, b, 0.162), P(r, a, 0.162)]
        m = (a + b) / 2
        f.poly("Enamel", q, ink, 0.4, want=(math.cos(m), math.sin(m), 0))
        f.poly("Enamel", [(r + (u - r) * 0.994, z + (v - z) * 0.994, d) for u, v, d in q], ink, 0.4, want=(-math.cos(m), -math.sin(m), 0))
    for d in (-0.01, 0.16):
        for rr in (r, r * 0.68, r * 0.36):
            f.tube("Enamel", [P(rr, t, d) for t in np.linspace(0, 2 * PI, 17)[:-1]], 0.009 if rr == r else 0.0035, ink, 0.4, 3, True)
        for t in np.linspace(0, 2 * PI, 13)[:-1]:
            f.tube("Enamel", [P(r * 0.15, t, d), P(r, t, d)], 0.003, ink, 0.4, 3)
    for k in range(4):
        t = PI / 2 * k + 0.4
        q = [P(0.03, t, 0.06), P(r * 0.86, t, 0.045), P(r * 0.88, t + 0.62, 0.085), P(0.03, t + 0.9, 0.085)]
        for v in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
            f.poly("Enamel", v, (188, 190, 192), 0.3)
            f.poly("Enamel", [(u, w, d - 0.0015) for u, w, d in v], (188, 190, 192), 0.3, want=(0, 0, -1))
    f.tube("Enamel", [(r, z, -0.12), (r, z, 0.10)], 0.055, ink, 0.4, 9)


def garden():
    """The furniture out on the walk, as in the August 2026 views."""
    for x, y in M.UMBRELLAS:
        brolly(x, y)
    for x, y in M.TUBS:
        tub(x, y)
    easel(0.04, -2.62, -0.42, 0.74)
    easel(8.92, -3.22, 0.05, 0.84)
    host_stand()
    for q in ((0.98, -2.05, "fc", 1.5, 0.40), (1.40, -0.60, "cc", 0.0, 0.40), (3.10, -0.75, "cc", 0.1, 0.40), (3.05, -2.05, "fff", 0.6, 0.40), (4.75, -0.75, "cc", 0.0, 0.40), (5.35, -2.00, "fcf", 0.2, 0.40), (3.2, -3.55, "ff", 1.3, 0.38), (6.35, -3.35, "ff", 0.1, 0.38)):
        party(*q)
    for q in ((9.40, -0.86, "ccc", 0.4, 0.40), (10.42, -2.55, "ffff", 0.75, 0.42, True), (11.05, -1.15, "cc", 0.0, 0.38), (12.95, -1.12, "cc", 0.0, 0.40), (12.72, -2.55, "ffff", 0.7, 0.42, True), (14.75, -1.55, "ff", 0.4, 0.38), (14.95, -3.10, "fff", 0.4, 0.40, True), (16.35, -1.35, "cc", 1.2, 0.40)):
        party(*q)
    drum(8.00, -0.48, 1.66, -0.10, 0.30, foot=0.03)
    drum(14.05, 0.42, 1.60, 0.15, 0.31, foot=0.03)
    for x, y, z, a in ((0.62, 0.62, 2.55, 0.35), (2.55, 0.75, 2.62, -0.1), (4.55, 0.75, 2.62, 0.1), (5.75, 0.75, 2.60, 0.2), (8.42, 0.55, 2.78, -0.35), (13.45, 0.55, 2.28, 0.25)):
        drum(x, y, z, a, 0.27, hang=3.42)
    # the next garden's edge: hanging green, a clipped hedge
    bush((15.05, 1.15, 1.35), (0.95, 0.75, 1.25), greens=[(74, 116, 44), (92, 138, 54), (112, 158, 66), (60, 98, 38)], size=0.36, kind="lance", cover=3.0, low=-0.9)
    bush((16.35, 1.75, 1.15), (0.75, 0.7, 1.05), greens=[(74, 116, 44), (92, 138, 54), (60, 98, 38)], size=0.34, kind="lance", cover=2.8, low=-0.9)
    hedge(14.35, 2.3, 17.2, 3.0, 0.03, 0.95, 120, 0.11, greens=[(84, 128, 46), (104, 150, 58), (68, 108, 40)])


# --- Palms, beds, signs ---------------------------------------------------------------------------------------------
def lit_wire(at, r, z0, z1, pitch=0.46):
    """A string of small lamps wound up a trunk: at(z) -> its middle."""
    n = int((z1 - z0) / pitch * 9)
    pts = []
    for k in range(n + 1):
        z = z0 + (z1 - z0) * k / n
        a = 2 * PI * k / 9
        pts.append(at(z) + V3(math.cos(a), math.sin(a)) * (r(z) + 0.008))
    tube("Enamel", pts, 0.007, (26, 34, 30), 0.6, 3, caps=False)
    for p, a in zip(pts[::3], range(0, n + 1, 3)):
        o = V3(math.cos(2 * PI * a / 9), math.sin(2 * PI * a / 9))
        tube("Neon", [p + o * 0.004, p + o * 0.016 - Z * 0.028], 0.008, (255, 226, 170), 0.5, 4)


def fan_palm(x, y, h, lx, ly):
    """A Washingtonia: a tall fibrous trunk, a round loose head of split fans with hanging threads, a beard of dead ones."""
    b, top = V3(x, y, -0.05), V3(x + lx, y + ly, h)
    at = lambda z: b + (top - b) * ((z + 0.05) / (h + 0.05)) + V3(lx, ly) * -0.3 * ((z + 0.05) / (h + 0.05)) * (1 - (z + 0.05) / (h + 0.05))  # noqa: E731
    rad = lambda z: 0.165 + 0.10 * math.exp(-max(z, 0) / 0.42) - 0.045 * z / h  # noqa: E731
    sides, z = 16, -0.05
    ds = [V3(math.cos(2 * PI * q / sides), math.sin(2 * PI * q / sides)) for q in range(sides + 1)]
    ds[-1] = ds[0]
    crack = [RNG.choice((0.55, 0.8, 1.0, 1.0, 1.15)) for _ in range(sides)]

    def ring(dark):                                                              # each corner's bulge and colour: fibres that run on upward, scars across
        q = [(1.0 + 0.04 * RNG.uniform(-1, 1), tone((166, 150, 132), 0.12, 0.03) * dark * (0.35 * RNG.uniform(0.6, 1.2) + 0.65 * crack[m])) for m in range(sides)]
        return q + q[:1]
    was, scar = ring(1.0), False
    while z < h:
        z1 = min(h, z + (RNG.uniform(0.022, 0.03) if scar else RNG.uniform(0.09, 0.14)))
        new = ring(0.66 if not scar else 1.05)
        for i, (u, v) in enumerate(zip(ds[:-1], ds[1:])):
            G.poly("Enamel", [at(z) + u * rad(z) * was[i][0], at(z) + v * rad(z) * was[i + 1][0], at(z1) + v * rad(z1) * new[i + 1][0], at(z1) + u * rad(z1) * new[i][0]],
                   [was[i][1], was[i + 1][1], new[i + 1][1], new[i][1]], 0.95, normals=[u, v, v, u], want=u + v)
        if RNG.random() < 0.5:
            crack[RNG.randrange(sides)] = RNG.choice((0.55, 0.8, 1.0, 1.15))
        z, was, scar = z1, new, not scar
    for _ in range(2100):                                                        # short upright cracks, close together where people pass
        z = 0.05 + (h - 0.3) * RNG.random() ** 1.7
        a, hh, ww = RNG.uniform(0, 2 * PI), RNG.uniform(0.018, 0.060), RNG.uniform(0.0014, 0.0042)
        o, q = V3(math.cos(a), math.sin(a)), V3(-math.sin(a), math.cos(a)) * ww
        lo, hi = at(z) + o * rad(z) * 1.030, at(z + hh) + o * rad(z + hh) * 1.030
        G.poly("Enamel", [lo - q * 0.4, lo + q, hi + q * 0.5, hi - q], tone((104, 90, 77), 0.22, 0.02), 0.95, want=o)
    lit_wire(at, lambda q: rad(q) * 1.03, 0.45, h - 0.6, 0.24)
    clump(tuple(top + Z * 0.1), 0.24, 0.24, 0.45, 160, 0.18, greens=[(150, 124, 84), (130, 104, 70), (170, 146, 102)])
    n = 50
    for k in range(n):
        a = 2.39996 * k + RNG.uniform(-0.25, 0.25)
        t = k / (n - 1)
        dead = t > 0.71
        el = math.radians(80 - 112 * (t / 0.71) ** 0.9) if not dead else math.radians(RNG.uniform(-86, -58))
        el += math.radians(RNG.uniform(-9, 9))
        stem = RNG.uniform(0.80, 1.18) * (0.72 if dead else RNG.choice((1.0, 1.0, 0.52)))
        o = V3(math.cos(a), math.sin(a))
        p0 = top + Z * (0.62 - 0.75 * t) + o * 0.06
        d0 = o * math.cos(el) + Z * math.sin(el)
        p1 = p0 + d0 * stem - Z * 0.10 * math.cos(el)
        green = [(134, 158, 66), (150, 172, 78), (120, 146, 58), (166, 184, 92), (176, 172, 88)][k % 5] if not dead else [(188, 166, 118), (166, 142, 98), (202, 182, 136)][k % 3]
        tube("Enamel", [p0, (p0 + p1) / 2 + Z * 0.03, p1], [0.020, 0.014, 0.010], (156, 160, 92) if not dead else (150, 126, 86), 0.6, 4)
        fwd = d0 - Z * (0.30 if not dead else 0.1)
        fwd /= np.linalg.norm(fwd)
        side = np.cross(fwd, Z)
        side = side / np.linalg.norm(side) if np.linalg.norm(side) > 0.1 else V3(-math.sin(a), math.cos(a))
        up = np.cross(side, fwd)
        up = up if up[2] >= 0 else -up
        roll = RNG.uniform(-0.75, 0.75)                                          # each blade hangs its own way
        side, up = side * math.cos(roll) + up * math.sin(roll), up * math.cos(roll) - side * math.sin(roll)
        r = RNG.uniform(0.95, 1.18) * (0.8 if dead else 1.0) * (0.75 if k < 4 else 1.0)
        cnt = 21
        ragged = RNG.random() < 0.62
        spread = math.radians(112 if not dead else 55)
        for i in range(cnt):
            q = (i + 0.5) / cnt * 2 - 1
            th = spread * q
            v = fwd * math.cos(th) + side * math.sin(th)
            pleat = up * (0.16 * abs(q) + 0.04)
            ln = r * (1 - 0.30 * abs(q) ** 2) * RNG.uniform(0.88, 1.06)
            w = np.cross(v, up)
            w = w / np.linalg.norm(w) * (0.036 if not dead else 0.024) * r
            m1 = p1 + (v + pleat) * ln * 0.50
            droop = RNG.uniform(0.10, 0.30)
            e = m1 + (v + pleat * 0.2) * ln * 0.26 - Z * droop * 0.45 * ln
            tip = e + v * ln * 0.10 - Z * ln * droop * 1.1
            c = tone(green, 0.12, 0.04)
            tilt = up * 0.016 * (1 if i % 2 else -1)
            for j, pc in enumerate(([p1, m1 - w + tilt, m1 + w - tilt], [m1 - w + tilt, m1 + w - tilt, e + w * 0.45, e - w * 0.45], [e - w * 0.45, e + w * 0.45, tip])):
                cc = c if j < 2 else c * 0.35 + L((190, 160, 104)) * 0.65
                nn = up + Z * 0.5
                G.poly("Leaf", pc, cc, 0.1, normals=[nn / np.linalg.norm(nn)] * len(pc), want=up)
                G.poly("Leaf", [u - up * 0.0015 for u in pc], cc * 0.86, 0.1, want=-up)
            if i % 2 == 1 and not dead:                                            # a pale thread from its tip
                strip(tip, RNG.uniform(0.15, 0.50), 0.009, o, (206, 176, 122))
            if not dead and k > 2 and ragged and (i < 5 or i > cnt - 6 or i % 3 == 0):      # an old fan's dry ends hang in long pale strips
                strip(e + (tip - e) * RNG.random(), RNG.uniform(0.45, 1.15), RNG.uniform(0.012, 0.024), o, RNG.choice(((222, 190, 142), (206, 166, 116), (190, 140, 92), (228, 204, 164))))


def strip(p, ln, w, o, col):
    """A dry strip of leaf hanging from p, ln long, seen from both sides."""
    q = V3(-o[1], o[0]) + V3(RNG.uniform(-0.5, 0.5), RNG.uniform(-0.5, 0.5))
    q = q / np.linalg.norm(q) * w
    sway = V3(RNG.uniform(-0.09, 0.09), RNG.uniform(-0.09, 0.09)) + o * 0.05
    c = tone(col, 0.14, 0.03)
    a, b, d = p, p - Z * ln * 0.42 + sway, p - Z * ln * 0.78 + sway * 0.7
    f = p - Z * ln + sway * 1.3
    face = np.cross(q, Z)
    for sg in (1, -1):
        n = face / np.linalg.norm(face) * sg
        for pc in ([a - q * 0.5, a + q * 0.5, b + q, b - q], [b - q, b + q, d + q * 0.7, d - q * 0.7], [d - q * 0.7, d + q * 0.7, f]):
            G.poly("Leaf", [u + n * 0.0008 for u in pc], c, 0.1, want=n)


def clipped(one, size, n, greens, jitter, upright=0.0):
    """The kit's sprigs() for a clipped bed: pointed leaves, light and dark within each card so that none reads as a star;
    upright: the share of cards that stand, their leaves pointing up."""
    for _ in range(int(n)):
        row, col, cols = deco_kit.SPRIGS["lance" if RNG.random() < 0.6 else "small"]
        p, o, sh = one()
        p, o = np.array(p, float), np.array(o, float)
        o /= np.linalg.norm(o)
        if RNG.random() < upright:
            q = RNG.uniform(0, 2 * PI)
            d = V3(math.cos(q), math.sin(q), RNG.uniform(0.25, 0.9)) + o * 0.3
        else:
            d = o + np.array([RNG.gauss(0, jitter) for _ in range(3)])
        d /= np.linalg.norm(d)
        t = np.cross(d, [RNG.gauss(0, 1) for _ in range(3)])
        t /= np.linalg.norm(t)
        b = np.cross(d, t)
        h = size * RNG.uniform(0.85, 1.12) / 2
        big = 0.5 + 0.25 * math.sin(p[0] * 1.9 + 1.3 * p[1]) + 0.25 * math.sin(p[1] * 3.1 - 0.7 * p[0])
        c = (L(greens[0]) * (1 - big) + L(greens[1]) * big) * RNG.uniform(0.86, 1.08) * sh
        if RNG.random() < 0.035:                                                 # a dry twig here and there
            c = L((150, 122, 84)) * sh
        cs = [c * RNG.choice((0.30, 0.55, 0.85, 1.15, 1.5)) for _ in range(4)]
        u0, v0 = (col + RNG.randrange(cols) + 0.01) / 4, (3 - row + 0.01) / 4
        soft = o * 0.65 + d * 0.5
        G.poly("Sprig", [p - t * h - b * h, p + t * h - b * h, p + t * h + b * h, p - t * h + b * h], cs, 1.0, normals=[soft / np.linalg.norm(soft)] * 4, want=o,
               uv=[(u0, v0), (u0 + 0.245, v0), (u0 + 0.245, v0 + 0.245), (u0, v0 + 0.245)])


def low_bed(outline, h, greens=None, edging=None, size=0.10):
    """A clipped bed over any plan outline [(x, y)], anticlockwise."""
    greens = greens or [(154, 176, 84), (172, 192, 100)]
    k = (0.10 / size) ** 2
    n = len(outline)
    c = np.mean(np.array(outline), 0)
    o = [np.array(p, float) for p in outline]
    inn = [p + (c - p) / np.linalg.norm(c - p) * 0.07 for p in o]
    prism("Leaf", [tuple(p) for p in inn], 0.0, h - 0.055, (104, 130, 52), 0.1)
    per = [math.dist(o[i], o[(i + 1) % n]) for i in range(n)]
    tri = [(c, o[i], o[(i + 1) % n]) for i in range(n)]
    ar = [abs(np.cross(b - a, d - a)) / 2 for a, b, d in tri]
    ph = RNG.uniform(0, 6)

    def top_():
        a, b, d = RNG.choices(tri, ar)[0]
        r1, r2 = math.sqrt(RNG.random()), RNG.random()
        p = a * (1 - r1) + b * r1 * (1 - r2) + d * r1 * r2
        deep = RNG.random() ** 2 * 0.035
        lump = 0.012 * math.sin(p[0] * 2.7 + ph) * math.cos(p[1] * 3.1)
        return (p[0], p[1], h + lump - deep), (0, 0, 1), 1 - 5 * deep

    def edge_():
        i = RNG.choices(range(n), per)[0]
        t, v, deep = RNG.random(), RNG.random(), RNG.random() ** 2 * 0.05
        p = o[i] + (o[(i + 1) % n] - o[i]) * t
        e = o[(i + 1) % n] - o[i]
        q = V3(e[1], -e[0]) / np.linalg.norm(e)
        return (p[0] - q[0] * (deep + 0.05 * v ** 3), p[1] - q[1] * (deep + 0.05 * v ** 3), h * v), (q[0], q[1], 0.35), (1 - 6 * deep) * (0.6 + 0.4 * v)
    deep = lambda f: (lambda p, w, s: (np.array(p) - np.array(w) * 0.035, w, s * 0.74))(*f())  # noqa: E731
    for f, m in ((top_, sum(ar)), (edge_, sum(per) * h)):
        clipped(lambda f=f: deep(f), size * 1.7, m * 56 * k, [tuple(v * 0.72 for v in g) for g in greens], 0.3)
        clipped(f, size * 1.0, m * 290 * k, greens, 0.6, 0.55)
    if edging:                                                                   # scalloped pink brick set on edge
        for i in range(n):
            if edging != "all" and i not in edging:
                continue
            m = max(1, round(per[i] / 0.17))
            e = (o[(i + 1) % n] - o[i]) / per[i]
            q = np.array([e[1], -e[0]])
            for k in range(m):
                p = o[i] + e * per[i] * (k + 0.5) / m + q * 0.07
                pts = [(p + e * 0.08 * math.cos(t) * -1, 0.03 + 0.085 * math.sin(t)) for t in np.linspace(0, PI, 7)]
                col = tone((196, 132, 118), 0.10, 0.03)
                for s in (1, -1):
                    G.poly("Stone", [(*(v + q * 0.03 * s), z) for v, z in pts], col, 0.25, want=(*(q * s), 0))
                for (v0, z0), (v1, z1) in zip(pts[:-1], pts[1:]):
                    G.poly("Stone", [(*(v0 - q * 0.03), z0), (*(v0 + q * 0.03), z0), (*(v1 + q * 0.03), z1), (*(v1 - q * 0.03), z1)], col, 0.25, want=(0, 0, 1))


def round_corners(pts, r, n=4):
    out = []
    for i in range(len(pts)):
        a, b, c = np.array(pts[i - 1], float), np.array(pts[i], float), np.array(pts[(i + 1) % len(pts)], float)
        rr = min(r, np.linalg.norm(a - b) * 0.45, np.linalg.norm(c - b) * 0.45)
        p, q = b + (a - b) / np.linalg.norm(a - b) * rr, b + (c - b) / np.linalg.norm(c - b) * rr
        for t in np.linspace(0, 1, n + 1):
            out.append(tuple((1 - t) ** 2 * p + 2 * t * (1 - t) * b + t * t * q))
    return out


GREY_FROM = 2.0                         # Ocean Drive's grey concrete begins here, the corner is rose


def street():
    """The walks to both kerbs, the beds with their palms, the signs on posts, the bin and the rack."""
    st = G.d.setdefault("Stone", ([], [], [], []))
    n0 = len(st[0])
    walk_round(M.LOT[2], M.LOT[3], 0.24, 0.0, False, 1.0, M.ROSE, 1.52, painted=60.0, paint=M.KERB_YELLOW)
    rose, grey = L(M.ROSE), L(M.GREY_WALK)
    i = n0
    while i < len(st[0]):                                                       # grey slabs under the cafe, rose round the corner and up 8th Street
        j = i + 3
        while j < len(st[0]) and np.allclose(st[0][j], st[0][i], atol=1e-4):
            j += 3
        v = np.array(st[0][i:j])
        q = (v.min(0) + v.max(0)) / 2
        c = np.array(st[2][i][:3])
        if abs(c[1] / c[0] - rose[1] / rose[0]) < 0.06 and c[2] / c[0] > 0.4 and q[0] > GREY_FROM - 0.25 * (q[1] + 3.0) and q[1] < 0.3:
            k = RNG.uniform(0.95, 1.05)
            for n in range(i, j):
                st[2][n] = (*(np.array(st[2][n][:3]) * grey / rose * k), st[2][n][3])
        i = j
    # the paving goes on beside the house, to the next garden
    tiles(BR, 0.26, M.LOT[2], 7.0, 0.03, 1.2, (M.GREY_WALK,), 0.01)
    tiles(BR, 7.0, M.LOT[2] - 1.1, 25.7, 0.02, 1.6, ((176, 170, 160),), 0.01)
    box("Stucco", (M.LOT[2] - 0.14, 3.0, 0.0), (M.LOT[2], 7.0, 1.3), (226, 222, 212), 0.14, "xXyYZ")
    # the bed at the corner of Ocean Drive (its outer edge set out to the game's kerb)
    low_bed(round_corners([(0.45, -5.55), (1.75, -7.85), (6.35, -7.85), (7.25, -5.9), (6.5, -4.72), (1.55, -4.72)], 0.9), 0.60, size=0.060, edging=[k for k in range(30) if k < 3 or k > 13])
    fan_palm(M.FAN_PALM[0] + 0.04, M.FAN_PALM[1] - 0.03, *M.FAN_PALM[2:])
    # 8th Street's, in white gravel
    prism("Stone", round_corners([(-5.2, -0.35), (-2.35, -0.35), (-2.35, 6.75), (-5.2, 6.75)], 0.4, 3), 0.0, 0.05, (226, 224, 218), 0.45)
    for _ in range(1500):
        x, y = RNG.uniform(-5.12, -2.43), RNG.choice((RNG.uniform(5.42, 6.67), RNG.uniform(5.42, 6.67), RNG.uniform(-0.27, 0.2)))
        r, a, z = RNG.uniform(0.018, 0.038), RNG.uniform(0, PI), 0.05
        ring = [V3(x + r * RNG.uniform(0.7, 1.1) * math.cos(a + q), y + r * RNG.uniform(0.5, 0.9) * math.sin(a + q), z - 0.004) for q in (0, 1.3, 2.6, 3.9, 5.1)]
        tip = V3(x, y, z + r * RNG.uniform(0.45, 0.8))
        c = tone((238, 236, 230), 0.12, 0.02)
        for u, v in zip(ring, ring[1:] + ring[:1]):
            G.poly("Stone", [u, v, tip], c, 0.45, want=(u + v) / 2 - V3(x, y, z - 0.02))
    low_bed(round_corners([(-5.05, 0.15), (-2.62, 0.15), (-2.62, 5.45), (-5.05, 5.45)], 0.45, 3), 0.50, size=0.068)
    for x, y, h, lx, ly in M.COCONUTS:
        coconut(x, y, h, (lx, ly), 3.7, 20)
        big = 0.9 + 0.025 * h
        at = lambda z, x=x, y=y, h=h, lx=lx, ly=ly: (lambda t: V3(x + lx * t - 0.55 * lx * t * (1 - t), y + ly * t - 0.55 * ly * t * (1 - t), z))((z + 0.05) / (h + 0.05))  # noqa: E731
        lit_wire(at, lambda z, h=h, big=big: (0.17 * math.exp(-z / 0.45) + 0.125 - 0.035 * z / h) * big * 1.03, 0.6, h - 0.7, 0.30)
    # posts and their signs
    galv = (168, 170, 170)
    for x, y, zt in ((1.68, -6.56, 3.22), (4.69, -6.50, 3.18), (10.12, -4.21, 2.62)):
        box("Enamel", (x - 0.028, y - 0.028, 0.0), (x + 0.028, y + 0.028, zt), galv, 0.4, "xXyYZ")
        for z in np.arange(0.7, zt, 0.11):
            for f in (Facet((x - 0.03, y - 0.028), (x + 0.03, y - 0.028)), Facet((x + 0.028, y - 0.03), (x + 0.028, y + 0.03))):
                f.quad("Enamel", 0.024, 0.036, z, z + 0.012, 0.0006, (40, 40, 40), 0.6)
    box("Enamel", (1.646, -7.02, 2.72), (1.714, -6.10, 3.02), (26, 26, 28), 0.4)
    for f, s in ((Facet((1.65, -6.10), (1.65, -7.02)), -1), (Facet((1.71, -7.02), (1.71, -6.10)), 1)):       # ONE WAY, up 8th Street
        a, b = (0.06, 0.86) if s < 0 else (0.86, 0.06)
        w = (b - a)
        f.poly("Enamel", [(a, 2.87, 0.005), (a + w * 0.17, 2.98, 0.005), (a + w * 0.17, 2.76, 0.005)], (240, 240, 238), 0.4)
        f.poly("Enamel", [(a + w * 0.17, 2.81, 0.005), (b, 2.81, 0.005), (b, 2.93, 0.005), (a + w * 0.17, 2.93, 0.005)], (240, 240, 238), 0.4)
        sign("ONE WAY", f.place(min(a + w * 0.24, b + abs(w) * 0.06), 2.835, 0.006), 0.07, abs(w) * 0.64, "Arial Black.ttf", (26, 26, 28), depth=0.001)
    f = Facet((4.875, -6.855), (4.61, -6.12))                                       # STOP HERE for people crossing: its face to the north
    f.box("Enamel", 0, 0.78, 2.26, 3.14, -0.004, 0.004, (238, 238, 236), 0.4, "oilrTB")
    f.quad("Enamel", 0.004, 0.776, 2.264, 3.136, -0.0055, (150, 152, 152), 0.35, want=(0, 0, -1))
    f.poly("Enamel", [(0.39 + 0.19 * math.cos(PI / 8 + PI / 4 * k), 2.90 + 0.19 * math.sin(PI / 8 + PI / 4 * k), 0.006) for k in range(8)], (186, 30, 36), 0.35)
    sign("STOP", f.place(0.255, 2.86, 0.007), 0.085, 0.27, "Arial Black.ttf", (244, 244, 242), depth=0.001)
    sign("HERE", f.place(0.10, 2.56, 0.006), 0.075, 0.24, "Arial Black.ttf", (30, 30, 32), depth=0.001)
    sign("FOR", f.place(0.12, 2.45, 0.006), 0.075, 0.18, "Arial Black.ttf", (30, 30, 32), depth=0.001)
    f.tube("Enamel", [(0.52, 2.34, 0.006), (0.56, 2.48, 0.006), (0.55, 2.60, 0.006), (0.62, 2.48, 0.006), (0.66, 2.34, 0.006)], 0.012, (30, 30, 32), 0.4, 4)
    g = Facet((9.98, -4.365), (10.305, -4.10))                                      # the valet's
    g.box("Enamel", 0, 0.42, 2.14, 2.60, -0.004, 0.004, (240, 240, 238), 0.4, "oilrTB")
    red = (200, 60, 56)
    for t, z, h, w in (("VALET", 2.49, 0.055, 0.28), ("PARKING", 2.40, 0.055, 0.34), ("24 HOURS", 2.325, 0.045, 0.30), ("15 MIN MAX", 2.255, 0.045, 0.34)):
        sign(t, g.place(0.21 - w / 2, z, 0.005), h, w, "Arial Black.ttf", red, depth=0.001)
    g.box("Enamel", 0.10, 0.27, 2.205, 2.222, 0.004, 0.006, red, 0.4, "o")
    g.poly("Enamel", [(0.27, 2.193, 0.006), (0.32, 2.2135, 0.006), (0.27, 2.234, 0.006)], red, 0.4)
    # the slatted green bin and the bicycle rack at the corner
    x, y = -3.25, -0.62
    green = (46, 90, 70)
    lathe("Enamel", (x, y), [(0.26, 0.03), (0.27, 0.09), (0.25, 0.10), (0.25, 0.92), (0.0, 0.90)], (16, 40, 32), 0.6, 20)
    for t in np.linspace(0, 2 * PI, 31)[:-1]:
        c, s = math.cos(t), math.sin(t)
        tube("Enamel", [(x + 0.272 * c, y + 0.272 * s, 0.08), (x + 0.285 * c, y + 0.285 * s, 0.86), (x + 0.36 * c, y + 0.36 * s, 1.02)], 0.013, green, 0.45, 4)
    for z, r in ((0.10, 0.285), (0.86, 0.30), (1.02, 0.37)):
        tube("Enamel", [(x + r * math.cos(t), y + r * math.sin(t), z) for t in np.linspace(0, 2 * PI, 25)[:-1]], 0.018, green, 0.45, 5, True)
    x, y = -2.9, -1.52
    tube("Enamel", [(x, y - 0.23, 0.03), (x, y - 0.23, 0.62)] + [(x, y - 0.23 * math.cos(t), 0.62 + 0.23 * math.sin(t)) for t in np.linspace(0.3, PI - 0.3, 7)] + [(x, y + 0.23, 0.62), (x, y + 0.23, 0.03)], 0.026, STEEL, 0.3, 8)
    box("Enamel", (x - 0.008, y - 0.21, 0.36), (x + 0.008, y + 0.21, 0.44), STEEL, 0.3, "xXzZ")
    for s in (-0.23, 0.23):
        lathe("Enamel", (x, y + s), [(0.06, 0.03), (0.06, 0.042), (0.0, 0.042)], STEEL, 0.35, 10)
    # yellow bumps where the walk meets the crossing
    for i in range(6):
        for j in range(3):
            a, r0 = math.radians(196 + 9.0 * i), 2.30 - 0.42 * j
            cx, cy = -5.37 + 3.0, -8.78 + 3.0
            q = [(cx + r * math.cos(t), cy + r * math.sin(t), 0.037) for r, t in ((r0, a), (r0, a + math.radians(8.7)), (r0 - 0.40, a + math.radians(8.7)), (r0 - 0.40, a))]
            G.poly("Stone", q, tone((242, 204, 134), 0.03), 0.25, want=Z)
    # the alley's red step and yellow bollards
    box("Stone", (5.5, D, -0.3), (8.4, D + 1.2, -0.02), (176, 92, 70), 0.3, "xXyYZ")
    for x in (5.9, 7.9):
        lathe("Enamel", (x, D + 1.05), [(0.065, -0.05), (0.065, 0.92), (0.045, 0.97), (0.0, 0.985)], (226, 164, 38), 0.45, 12)


def model():
    was = 0
    for part in (screens, slabs, upper, terrace, inside, cafe_front, neon_name, canvas, side_ground, alley, roofs, garden, street):
        part()
        now = sum(G.count().values())
        print("PART %-15s %7d" % (part.__name__, now - was))
        was = now
    n = G.count()
    print("TRIANGLES", sum(n.values()), n, "LIGHTS", len(M.lights()))


c_ = M.CAMERAS
VIEWS = standard_views(W, 12.5, D)
VIEWS.update(
    day=dict(eye=(-13.5, -14.0, 2.4), at=(6.4, 3.0, 4.3), fov=50),
    front=dict(eye=(W / 2, -30.0, 4.2), at=(W / 2, 0, 4.9), fov=30),
    street=dict(eye=(19.0, -6.4, 1.7), at=(5.0, -0.4, 3.2), fov=62),
    close=dict(eye=(5.6, -7.6, 1.65), at=(8.4, 0.6, 2.4), fov=58),
    left=dict(eye=(-14.6, 7.0, 5.6), at=(0.0, 16.5, 4.4), fov=78),
    right=dict(eye=(34.0, -9.0, 14.0), at=(BR, 14.0, 5.0), fov=46),
    back=dict(eye=(-7.0, 52.0, 9.0), at=(7.0, 38.0, 4.0), fov=62),
    above=dict(eye=(-16.0, -20.0, 32.0), at=(7.0, 14.0, 3.0), fov=50),
    corner=dict(eye=(-7.0, -10.5, 1.7), at=(3.0, 0.8, 3.2), fov=60),
    zfan=dict(eye=(12.5, -14.5, 6.5), at=(5.2, -5.3, 9.0), fov=40),
    match=c_["F90"], **{"m" + k: v for k, v in c_.items()})

if __name__ == "__main__":
    run(model, VIEWS)
