"""Measuring the Arsht Center: Google Earth's 3D views, whose URLs state the camera, as pinhole
cameras in game metres (x east, y NORTH = -z, z up from sea level). Projects points and lines on to the
views and triangulates from several of them.

  Tools/roads/.venv/bin/python Tools/landmarks/arsht_measure.py overlay   (needs the screenshots in Saved/Landmarks/arsht/ref)
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
REF = os.path.join(PROJECT, "Saved", "Landmarks", "arsht", "ref")
sys.path.insert(0, os.path.join(PROJECT, "Tools", "roads"))
from extract import project  # noqa: E402

SIZE = (1174, 795)
VIEWS = {"b_top": (25.78776, -80.18997, 2, 260, 0, 0), "k_top": (25.78772, -80.18853, 2, 230, 0, 0)}
for h in range(0, 360, 60):
    VIEWS["b_%03d" % h] = (25.78776, -80.18997, 15, 280, h, 60)
    VIEWS["k_%03d" % h] = (25.78772, -80.18853, 15, 250, h, 60)
VIEWS.update({"c_sears_320": (25.78738, -80.18948, 15, 110, 320, 65), "c_sears_200": (25.78738, -80.18948, 15, 110, 200, 65),
              "c_plaza_top": (25.78765, -80.18925, 3, 150, 0, 0), "c_k_west": (25.78765, -80.18890, 18, 120, 90, 75),
              "c_b_east": (25.78765, -80.18960, 18, 120, 270, 75)})
FOV, CX, CY = 35.0, 587.0, 397.5
ORIGIN = np.array([-7160.0, 2850.0])       # game x, -z


def ll(lat, lon):
    x, z = project(lat, lon)
    return np.array([x, -z]) - ORIGIN


def camera(name, fov=None, cx=None, cy=None):
    lat, lon, alt, dist, head, tilt = VIEWS[name]
    e, n = ll(lat, lon)
    h, t = math.radians(head), math.radians(tilt)
    fwd = np.array([math.sin(h) * math.sin(t), math.cos(h) * math.sin(t), -math.cos(t)])
    right = np.array([math.cos(h), -math.sin(h), 0])
    up = np.cross(right, fwd)
    eye = np.array([e, n, alt]) - fwd * dist
    f = SIZE[1] / 2 / math.tan(math.radians(fov or FOV) / 2)
    return eye, fwd, right, up, f, CX if cx is None else cx, CY if cy is None else cy


def pix(name, P, **k):
    eye, fwd, right, up, f, cx, cy = camera(name, **k)
    d = np.asarray(P, float) - eye
    w = d @ fwd
    return np.stack([cx + f * (d @ right) / w, cy - f * (d @ up) / w], -1)


def ray(name, px, **k):
    eye, fwd, right, up, f, cx, cy = camera(name, **k)
    d = fwd + right * (px[0] - cx) / f - up * (px[1] - cy) / f
    return eye, d / np.linalg.norm(d)


def triangulate(obs):
    """{view: (px, py)} -> point, worst reprojection error (px)."""
    A, b = np.zeros((3, 3)), np.zeros(3)
    for v, p in obs.items():
        o, d = ray(v, p)
        M = np.eye(3) - np.outer(d, d)
        A += M
        b += M @ o
    X = np.linalg.solve(A, b)
    return X, max(np.linalg.norm(pix(v, X) - np.array(p)) for v, p in obs.items())


def at_height(name, px, z):
    o, d = ray(name, px)
    return o + d * (z - o[2]) / d[2]


def osm():
    out = {}
    for e in json.load(open(os.path.join(REF, "osm.json")))["elements"]:
        if e["id"] in (314061996, 316752905, 199543159):
            out[e["id"]] = np.array([ll(p["lat"], p["lon"]) for p in e["geometry"]])
    return out


def overlay(names, out=None, zoom=2):
    """The model's own corners (arsht.py) drawn over the views."""
    import arsht as A
    g = [0, 0, A.GROUND]
    three = lambda pts, z: [(p[0], p[1], p[2] if len(p) > 2 else z) for p in pts]  # noqa: E731
    lines = []
    add = lambda pts, col, closed=False, z=0.0: lines.append((three(list(pts) + ([pts[0]] if closed else []), z), col))  # noqa: E731
    for f in ((A.R1, A.R4, A.R3, A.R2), (A.R4, A.F1, A.F2, A.R3), (A.F1, A.F4, A.F3, A.F2), (A.B1, A.B2, A.B3, A.B4), (A.B4, A.B3, A.B5, A.B6),
              (A.B6, A.B5, A.B7, A.B8), (A.B8, A.B7, A.T1, A.T2), (A.Q1, A.Q2, A.Q3, A.Q4), (A.E0, A.E1, A.E2, A.T1), (A.C1, A.C1T, A.F4B, A.F1), (A.D1, A.D1T, A.F3B, A.F2)):
        add(f, "red", True)
    for t, c in ((A.K_B, "yellow"), (A.K_U, "cyan"), (A.K_L, "magenta"), (A.Z_2, "yellow"), (A.Z_3, "orange"), (A.Z_4, "cyan"), (A.Z_5, "magenta"), (A.Z_5C, "magenta")):
        add(t, c)
    for t in ((A.G1, A.G2, A.G2B, A.G1B), (A.H1, A.H2, A.H2B, A.H1B), (A.H2, A.H3, A.H3B, A.H2B), (A.G1, A.N1, A.N1, A.G1B)):
        add(t, "blue", True)
    x0, y0, x1, y1 = A.BOX
    for z in A.BOXZ:
        add([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "lime", True, z)
    for t, z in ((A.WALK_IN, A.WALK), (A.WALK_OUT, A.RAIL), (A.BRIDGE_N, A.RAIL), (A.BRIDGE_S, A.RAIL), (A.TERRACE_W, A.RAIL), (A.WEDGE, A.WALK), (A.TERRACE_E, A.RAIL), (A.Z_PODIUM, A.PODIUM), (A.K_PODIUM, A.PODIUM)):
        add(t, "white", False, z)
    for n in ("TN", "TS", "TW", "BT", "SHAFT", "BASE"):
        for ring, z in getattr(A, n, ()):
            add(ring, "lime", True, z)
    for n in names:
        im = Image.open(os.path.join(REF, n + ".jpg")).convert("RGB").resize((SIZE[0] * zoom, SIZE[1] * zoom))
        d = ImageDraw.Draw(im)
        eye, fwd = camera(n)[:2]
        for pts, col in lines:
            P = np.array(pts, float) + g
            for a, b in zip(P[:-1], P[1:]):
                if min((a - eye) @ fwd, (b - eye) @ fwd) > 1:
                    d.line([tuple(q * zoom) for q in pix(n, np.array([a, b]))], fill=col, width=2)
        im.crop((0, 84 * zoom, im.width, 765 * zoom)).save(os.path.join(out or REF, "o_%s.jpg" % n), quality=88)


if __name__ == "__main__" and "overlay" in sys.argv:
    overlay([a for a in sys.argv[1:] if a in VIEWS] or ["b_top", "k_top", "b_000", "k_000", "k_060", "k_180", "b_240", "b_300"],
            next((a[6:] for a in sys.argv if a.startswith("--out=")), None))
