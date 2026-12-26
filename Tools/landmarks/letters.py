"""Sign letters for Tools/landmarks: a bold geometric sans (the 1930s Miami Beach
sign style), each letter as centre lines in a box 1 tall, and what a sign makes
of them: the channel letter's body, and the neon tube bent round its outline.
"""
import math

import numpy as np

from kit import arc, offset_polyline, stroke_outline, unit


def ellipse(cx, cy, rx, ry, a0, a1, steps=None):
    steps = steps or max(3, int(abs(a1 - a0) / 6))
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / steps))) for i in range(steps + 1)]


def glyph(ch, sw, wide=0.78):
    """(advance width, [(centre line, closed)]) for one letter, 1 tall, stroke sw wide."""
    h = sw / 2
    w = wide
    l, r, b, t = h, w - h, h, 1 - h
    m = 0.5
    if ch == "C":
        return w, [(ellipse(w / 2, m, w / 2 - h, m - h, 48, 312), False)]
    if ch == "O":
        return w, [(ellipse(w / 2, m, w / 2 - h, m - h, 0, 360)[:-1], True)]
    if ch == "L":
        w = wide * 0.78
        return w, [([(l, t), (l, b), (w - h, b)], False)]
    if ch == "N":
        return w, [([(l, b), (l, t), (w - h, b), (w - h, t)], False)]
    if ch == "Y":
        return w, [([(l, t), (w / 2, 0.46), (w - h, t)], False), ([(w / 2, 0.46), (w / 2, b)], False)]
    if ch == "H":
        return w, [([(l, b), (l, t)], False), ([(r, b), (r, t)], False), ([(l, 0.52), (r, 0.52)], False)]
    if ch == "T":
        return w, [([(h, t), (w - h, t)], False), ([(w / 2, t), (w / 2, b)], False)]
    if ch == "E":
        w = wide * 0.8
        return w, [([(w - h, t), (l, t), (l, b), (w - h, b)], False), ([(l, 0.52), (w - h - 0.06, 0.52)], False)]
    if ch == "A":
        w = wide * 1.02
        return w, [([(h, b), (w / 2, t), (w - h, b)], False), ([(w * 0.26, 0.36), (w * 0.74, 0.36)], False)]
    if ch == "R":
        bowl = [(l, t), (w * 0.52, t)] + ellipse(w * 0.52, 0.735, r - w * 0.52, t - 0.735, 90, -90)[1:] + [(l, 0.47)]
        return w, [([(l, b), (l, t)], False), (bowl, False), ([(w * 0.45, 0.47), (r, b)], False)]
    if ch == "P":
        bowl = [(l, t), (w * 0.52, t)] + ellipse(w * 0.52, 0.735, r - w * 0.52, t - 0.735, 90, -90)[1:] + [(l, 0.47)]
        return w, [([(l, b), (l, t)], False), (bowl, False)]
    if ch == "K":
        return w, [([(l, b), (l, t)], False), ([(r, t), (l + 0.02, 0.42)], False), ([(w * 0.36, 0.58), (r, b)], False)]
    if ch == "I":
        w = sw * 1.5
        return w, [([(w / 2, b), (w / 2, t)], False)]
    if ch == "M":
        w = wide * 1.3
        return w, [([(l, b), (l + 0.05, t), (w / 2, 0.34), (w - h - 0.05, t), (w - h, b)], False)]
    if ch == "S":
        w = wide * 0.86
        ry = (t - m) / 2
        rx = w / 2 - h
        return w, [(ellipse(w / 2, m + ry, rx, ry, 30, 270) + ellipse(w / 2, m - ry, rx, ry, 90, -150)[1:], False)]
    if ch == "U":
        cy = 0.34
        return w, [([(l, t), (l, cy)] + ellipse(w / 2, cy, w / 2 - h, cy - h, 180, 360)[1:] + [(r, t)], False)]
    if ch == "D":
        x = w * 0.42
        return w, [([(l, b), (l, t), (x, t)] + ellipse(x, m, r - x, m - h, 90, -90)[1:-1] + [(x, b)], True)]
    if ch == "F":
        w = wide * 0.76
        return w, [([(w - h, t), (l, t), (l, b)], False), ([(l, 0.52), (w - h - 0.05, 0.52)], False)]
    if ch == "W":
        w = wide * 1.36
        return w, [([(h, t), (w * 0.28, b), (w / 2, 0.7), (w * 0.72, b), (w - h, t)], False)]
    if ch == " ":
        return wide * 0.45, []
    if ch == "B":
        w = wide * 0.9
        top = [(l, t), (w * 0.55, t)] + ellipse(w * 0.55, 0.76, r - 0.04 - w * 0.55, t - 0.76, 90, -90)[1:] + [(l, 0.52)]
        bot = [(l, 0.52), (w * 0.58, 0.52)] + ellipse(w * 0.58, 0.265 + h / 2, r - w * 0.58, 0.52 - 0.265 - h / 2, 90, -90)[1:] + [(l, b)]
        return w, [([(l, b), (l, t)], False), (top, False), (bot, False)]
    if ch == "V":
        return w, [([(h, t), (w / 2, b), (w - h, t)], False)]
    if ch == "Z":
        w = wide * 0.9
        return w, [([(h, t), (w - h, t), (h, b), (w - h, b)], False)]
    # Script lower case, for signs like "The": an x-height of 0.62, rounded, slanted a little.
    if ch == "h":
        w = wide * 0.86
        x = 0.62
        hump = [(l, x * 0.55)] + ellipse(w / 2, x * 0.55, w / 2 - h, x - h - x * 0.55, 180, 0)[1:] + [(r, b)]
        return w, [([(l + 0.12, t), (l, b)], False), (hump, False)]
    if ch == "e":
        w = wide * 0.8
        x = 0.62
        cy = x / 2
        loop = [(l, cy), (r, cy)] + ellipse(w / 2, cy, w / 2 - h, cy - h, 0, 300)[1:]
        return w, [(loop, False)]
    if ch == "X":
        return w, [([(h, t), (w - h, b)], False), ([(w - h, t), (h, b)], False)]
    raise ValueError("no letter %r" % ch)


def tube_loops(line, closed, sw, inset=0.32):
    """The neon's path round one stroke: closed loops just inside its edges."""
    d = sw / 2 * (1 - inset)
    if closed:
        pts = list(line)
        outer = offset_polyline(pts + [pts[0], pts[1]], d)[1:-1]
        inner = offset_polyline(pts + [pts[0], pts[1]], -d)[1:-1]
        return [outer + [outer[0]], inner + [inner[0]]]
    left = offset_polyline(line, d)
    right = offset_polyline(line, -d)
    # Round the ends: a half circle round each end point.
    p0, p1 = np.asarray(line[0], float), np.asarray(line[-1], float)
    t0 = unit(np.asarray(line[1], float) - p0)
    t1 = unit(p1 - np.asarray(line[-2], float))
    a1 = math.degrees(math.atan2(t1[1], t1[0]))
    a0 = math.degrees(math.atan2(t0[1], t0[0]))
    cap1 = arc(p1[0], p1[1], d, a1 + 90, a1 - 90)[1:-1]
    cap0 = arc(p0[0], p0[1], d, a0 - 90, a0 - 270)[1:-1]
    loop = list(left) + cap1 + list(right[::-1]) + cap0
    return [loop + [loop[0]]]


def lay_out(text, sw, gap=0.16, wide=0.78):
    """The letters of a word side by side: [(x offset, glyph strokes)], total width."""
    out, x = [], 0.0
    for i, ch in enumerate(text):
        adv, strokes = glyph(ch, sw, wide)
        out.append((x, strokes))
        x += adv + (gap if i < len(text) - 1 else 0)
    return out, x


def channel_letter(mesh, strokes, place, depth, face_colour, neon_colour, sw, tube_r, return_colour=None, sides=6, step=0.06, mat="Paint"):
    """One channel letter on a wall. place(u, v, d) -> world point: u across the
    letter, v up, d out from the wall (0 at the wall). The body stands depth out;
    the neon runs round each stroke just off its face."""
    return_colour = return_colour or face_colour
    for line, closed in strokes:
        outer, holes = stroke_outline(line, sw, closed)
        _extrude(mesh, outer, holes, place, 0.0, depth, face_colour, return_colour, mat)
        for loop in tube_loops(line, closed, sw):
            path = [place(u, v, depth + tube_r * 1.6) for u, v in _dense(loop, step)]
            mesh.tube(path, tube_r, "Neon", neon_colour, 1.0, sides=sides, closed=True)
            # The glass housings' standoffs are too small to see; the tube's back
            # electrodes too. The tube alone reads as the sign.


def _dense(loop, step):
    """A polyline with no gap longer than step (in letter units)."""
    out = [loop[0]]
    for a, b in zip(loop[:-1], loop[1:]):
        a, b = np.asarray(a, float), np.asarray(b, float)
        n = max(1, int(np.linalg.norm(b - a) / step))
        for i in range(1, n + 1):
            out.append(tuple(a + (b - a) * i / n))
    return out


def _extrude(mesh, outer, holes, place, d0, d1, face, side, mat="Paint"):
    """A flat letter shape (letter units) pushed out from d0 to d1 through place()."""
    import mapbox_earcut as earcut
    from kit import _area
    rings = [np.asarray(outer, float)] + [np.asarray(h, float) for h in holes]
    rings = [r if _area(r) * (1 if i == 0 else -1) > 0 else r[::-1] for i, r in enumerate(rings)]
    verts = np.concatenate(rings)
    ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    idx = earcut.triangulate_float64(verts, ends).reshape(-1, 3)
    P = lambda p, d: place(p[0], p[1], d)
    for i, j, k in idx:
        a, b, c = verts[i], verts[j], verts[k]
        if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0:
            b, c = c, b
        mesh.tri(P(a, d1), P(b, d1), P(c, d1), mat, face, 0.45 if mat == "Paint" else 0.1)
    for ring in rings:
        n = len(ring)
        for q in range(n):
            a, b = ring[q], ring[(q + 1) % n]
            mesh.quad(P(a, d0), P(b, d0), P(b, d1), P(a, d1), mat, side, 0.5 if mat == "Paint" else 0.1)
