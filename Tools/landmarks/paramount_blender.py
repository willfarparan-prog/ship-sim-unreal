"""Models Paramount Miami Worldcenter (paramount.py has its dimensions and sources)
in Blender and writes what the game takes: triangles by landmark material with
their colours.

  blender -b --factory-startup -P Tools/landmarks/paramount_blender.py [-- --render day night street match ...]

Writes models/paramount_geo.npz and, with --render, pictures of exactly that data to
Saved/Landmarks/paramount/ (and paramount.blend there, to look round it).

The tower is an oval walked in equal arc-length segments (1.5 m). For each storey
and segment: on the balcony side (west and north) a white slab with a glass
balustrade and floor-to-ceiling glass behind; on the glass side (south and east)
cobalt curtain wall with a white slab edge, and cantilevered notch balconies in a
checkerboard near the silhouette. The shaft ends along a tilted plane (the fascia
sweeps from low on the glass side to high on the balcony side); the crown oval
stands on it, with glass below and a white picket rim above.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paramount as PM  # noqa: E402
from kit import lin  # noqa: E402

PROJECT = os.path.dirname(os.path.dirname(HERE))
SHOTS = os.path.join(PROJECT, "Saved", "Landmarks", "paramount")

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
RNG = random.Random(2019)
Z = np.array([0.0, 0.0, 1.0])


# --- Triangle store ---------------------------------------------------------------------
class Geo:
    def __init__(self):
        self.d = {}
        self._lin = {}

    def colour(self, c):
        if c not in self._lin:
            self._lin[c] = lin(c)
        return self._lin[c]

    def quad(self, kind, pts, want, colour, alpha=0.1, shade=1.0, ns=None, uv=None, vscale=1.0):
        """A quad facing `want`; ns = optional smooth normals per point."""
        p = [np.asarray(q, float) for q in pts]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        if np.linalg.norm(n) < 1e-9:
            n = np.cross(p[2] - p[0], p[3] - p[0])
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            return
        n /= ln
        idx = [0, 1, 2, 3]
        if np.dot(n, want) < 0:
            idx = [3, 2, 1, 0]
            n = -n
        p = [p[k] for k in idx]
        nn = [np.asarray(ns[k], float) for k in idx] if ns is not None else [n] * 4
        if uv is not None:
            uvs = [uv[k] for k in idx]
        elif abs(n[2]) > 0.7:
            uvs = [(q[0], q[1]) for q in p]
        else:
            t = np.array([-n[1], n[0], 0.0])
            uvs = [(float(q @ t), q[2] * vscale) for q in p]
        rgb = [v * shade for v in self.colour(colour)]
        e = self.d.setdefault(kind, ([], [], [], []))
        for tri in ((0, 1, 2), (0, 2, 3)):
            for k in tri:
                e[0].append(p[k])
                e[1].append(nn[k])
                e[2].append(rgb + [alpha])
                e[3].append(uvs[k])

    def tris(self):
        return sum(len(v[0]) // 3 for v in self.d.values())

    def arrays(self):
        return {k: [np.array(a, float) for a in v] for k, v in self.d.items() if v[0]}


G = Geo()


def jitter(c, amount=0.02):
    f = 1.0 + RNG.uniform(-amount, amount)
    return (min(255, int(c[0] * f)), min(255, int(c[1] * f)), min(255, int(c[2] * f)))


def box(kind, lo, hi, colour, alpha, faces="xXyYzZ", shade=1.0):
    lo, hi = np.array(lo, float), np.array(hi, float)
    for ch in faces:
        ax = "xyz".index(ch.lower())
        high = ch.isupper()
        o = [0, 1, 2]
        o.remove(ax)
        pts = []
        for (i, j) in ((0, 0), (1, 0), (1, 1), (0, 1)):
            p = lo.copy()
            p[ax] = hi[ax] if high else lo[ax]
            p[o[0]] = (hi if i else lo)[o[0]]
            p[o[1]] = (hi if j else lo)[o[1]]
            pts.append(p)
        want = np.zeros(3)
        want[ax] = 1.0 if high else -1.0
        G.quad(kind, pts, want, colour, alpha, shade)


def lit(r, on=0.55):
    return (r * 7.31 + 0.17) % 1.0 >= 1.0 - on


def room(want):
    for _ in range(64):
        r = 0.79 + 0.21 * RNG.random()
        if lit(r) == want:
            return r
    return r


# --- The oval -----------------------------------------------------------------------------
_b = math.radians(PM.AXIS_BEARING)
E1 = np.array(list(PM.enu_vec(math.cos(_b), -math.sin(_b))) + [0.0])      # the minor axis (east-ish)
E2 = np.array(list(PM.enu_vec(math.sin(_b), math.cos(_b))) + [0.0])       # the major axis (north-ish)
C = np.array(list(PM.CENTRE) + [0.0])
A, B = PM.A_MINOR, PM.B_MAJOR
NSEG = 114


def _arc_params(n):
    ts = np.linspace(0, 2 * math.pi, 6001)
    x, y = A * np.cos(ts), B * np.sin(ts)
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    want = np.linspace(0, s[-1], n + 1)
    return np.interp(want, s, ts), want


TS, SS = _arc_params(NSEG)


def ept(t, off, z):
    a, b = A - off, B - off
    xy = C + a * math.cos(t) * E1 + b * math.sin(t) * E2
    return np.array([xy[0], xy[1], z])


def enorm(t, off=0.0):
    a, b = A - off, B - off
    v = math.cos(t) / a * E1 + math.sin(t) / b * E2
    v = v / np.linalg.norm(v)
    return np.array([v[0], v[1], 0.0])


def in_zone(t, lo, hi):
    """Whether compass-like parameter t (degrees) is in [lo, hi] going counter-clockwise."""
    t = math.degrees(t) % 360.0
    lo, hi = lo % 360.0, hi % 360.0
    return (lo <= t <= hi) if lo <= hi else (t >= lo or t <= hi)


BALCONY_ZONE = (55.0, 185.0)
T_HIGH = math.radians(130.0)


def zcut(t):
    return PM.SHAFT_TOP_HIGH - PM.SWEEP * (1 - math.cos(t - T_HIGH)) / 2


def vface(kind, i, off, z0, z1, colour, alpha, shade=1.0, smooth=True, tilt=0.0, v=None):
    t0, t1 = TS[i], TS[i + 1]
    pts = [ept(t0, off, z0), ept(t1, off, z0), ept(t1, off, z1), ept(t0, off, z1)]
    n0, n1 = enorm(t0, off), enorm(t1, off)
    if tilt:
        n0 = n0 + Z * RNG.uniform(-tilt, tilt)
        n1 = n1 + Z * RNG.uniform(-tilt, tilt)
        n0, n1 = n0 / np.linalg.norm(n0), n1 / np.linalg.norm(n1)
    want = enorm((t0 + t1) / 2, off)
    v0, v1 = v if v else (z0, z1)
    uv = [(SS[i], v0), (SS[i + 1], v0), (SS[i + 1], v1), (SS[i], v1)]
    G.quad(kind, pts, want, colour, alpha, shade, ns=[n0, n1, n1, n0] if smooth else None, uv=uv)


def vstrip(t, off, z0, z1, w, kind, colour, alpha, out=0.03):
    """A narrow vertical strip (a mullion) on the oval at parameter t, standing `out` proud of the glass."""
    p, q = ept(t - 1e-3, off, 0), ept(t + 1e-3, off, 0)
    tan = (q - p) / np.linalg.norm(q - p)
    n = enorm(t, off)
    c = ept(t, off, 0) + n * out
    a, b = c - tan * w / 2, c + tan * w / 2
    G.quad(kind, [a + Z * z0, b + Z * z0, b + Z * z1, a + Z * z1], n, colour, alpha, ns=[n] * 4, uv=[(0, z0), (w, z0), (w, z1), (0, z1)])


def _h(a, b):
    return (math.sin(a * 12.9898 + b * 78.233) * 43758.5453) % 1.0


_UNITS = {}


def unit_alpha(i, f, zone):
    """One room-light alpha for a whole unit (three segments wide, one storey), so a lit apartment
    lights all its panes alike; some stacks and some floors are livelier than others."""
    key = (zone, i // 3, f)
    if key not in _UNITS:
        p = 0.30 * (0.45 + 1.1 * _h(i // 3, 7 + zone)) * (0.55 + 0.9 * _h(f, 3))
        _UNITS[key] = room(RNG.random() < min(0.7, max(0.04, p)))
    return _UNITS[key]


def storey_v(f, z0, zb, zt):
    """The curtain wall's v: 3.2 m to a storey, so the shader's per-storey shading follows ours."""
    k = 3.2 / PM.FL
    return ((f - 1) * 3.2 + (zb - z0) * k, min(f * 3.2 - 0.002, (f - 1) * 3.2 + (zt - z0) * k))


def hface(kind, i, off0, off1, z, colour, alpha, up=True, shade=1.0):
    t0, t1 = TS[i], TS[i + 1]
    pts = [ept(t0, off0, z), ept(t1, off0, z), ept(t1, off1, z), ept(t0, off1, z)]
    G.quad(kind, pts, Z if up else -Z, colour, alpha, shade)


def tower():
    names = {"glass": 0, "slab": 0, "bay": 0}
    # a rooftop platform and the fascia
    for i in range(NSEG):
        tm = (TS[i] + TS[i + 1]) / 2
        bal = in_zone(tm, *BALCONY_ZONE)
        notch = (in_zone(tm, -32, 32) or in_zone(tm, 232, 300)) and not bal
        zc = zcut(tm)
        for f in range(1, PM.FLOORS + 1):
            z0 = PM.PODIUM_H + (f - 1) * PM.FL
            z1 = z0 + PM.FL
            if z0 > zc - 0.35:
                break
            zt = min(z1, zc)
            if bal:
                off = PM.BALCONY
                # the white slab (top, outer edge, underside) and its glass balustrade
                th = 0.30
                hface("Stucco", i, 0.0, off, z0, jitter(PM.CONCRETE), 0.10)
                vface("Stucco", i, 0.0, z0 - th, z0, jitter(PM.CONCRETE), 0.10)
                hface("Stucco", i, 0.0, off, z0 - th, PM.CONCRETE, 0.16, up=False, shade=0.8)
                vface("Curtain", i, 0.12, z0, z0 + 1.1, PM.GLASS_RAIL, 0.02, tilt=0.012)
                if i % 3 == 0:
                    t0 = TS[i]
                    box("Stucco", tuple(ept(t0, 0.15, z0) - [0.05, 0.05, 0]), tuple(ept(t0, 0.15, z0 + 1.1) + [0.05, 0.05, 0]),
                        PM.CONCRETE, 0.1, "xXyY")
                # the glass wall
                ztop = zt - (th if zt == z1 else 0)
                vface("Curtain", i, off, z0, ztop, jitter(PM.GLASS, 0.06), unit_alpha(i, f, 0), tilt=0.02,
                      v=storey_v(f, z0, z0, ztop))
                names["slab"] += 1
                for tt in ((TS[i], True),) if i % 3 == 0 else ((TS[i], False),):
                    vstrip(tt[0], off, z0, ztop, 0.14 if tt[1] else 0.06, "Stucco" if tt[1] else "Bronze",
                           PM.CONCRETE if tt[1] else PM.LOUVRE, 0.1 if tt[1] else 1.0)
            else:
                off = 0.35
                eb = 0.55
                vface("Stucco", i, 0.15, z0 - 0.2, z0 + eb - 0.2, jitter(PM.CONCRETE, 0.015), 0.10)
                hface("Stucco", i, 0.15, off, z0 + eb - 0.2, PM.CONCRETE, 0.10)
                vface("Curtain", i, off, z0 + eb - 0.2, zt, jitter(PM.GLASS, 0.06), unit_alpha(i, f, 1), tilt=0.02,
                      v=storey_v(f, z0, z0 + eb - 0.2, zt))
                for tt in ((TS[i], True),) if i % 3 == 0 else ((TS[i], False),):
                    vstrip(tt[0], off, z0 + eb - 0.2, zt, 0.14 if tt[1] else 0.06, "Stucco" if tt[1] else "Bronze",
                           PM.CONCRETE if tt[1] else PM.LOUVRE, 0.1 if tt[1] else 1.0)
                names["glass"] += 1
                # cantilevered notch balconies in a checkerboard, three storeys tall and three segments wide
                g = (f - 1) // 3
                if notch and g % 2 == 0 and (i // 3) % 3 == (g // 2) % 3 and zt == z1:
                    out = -1.3
                    hface("Stucco", i, out, off, z0, PM.CONCRETE, 0.10)
                    vface("Stucco", i, out, z0 - 0.28, z0, PM.CONCRETE, 0.10)
                    hface("Stucco", i, out, off, z0 - 0.28, PM.CONCRETE, 0.16, up=False, shade=0.8)
                    vface("Curtain", i, out + 0.1, z0, z0 + 1.1, PM.GLASS_RAIL, 0.02)
                    if i % 3 in (0, 2) and (f - 1) % 3 == 0:
                        ti = TS[i] if i % 3 == 0 else TS[i + 1]
                        for dz, hh in ((0.0, 3 * PM.FL),):
                            n = enorm(ti)
                            tan = np.array([-n[1], n[0], 0.0])
                            for sgn in (-1, 1):
                                a0, a1 = ept(ti, out, z0) + tan * 0.12 * sgn, ept(ti, off, z0) + tan * 0.12 * sgn
                                G.quad("Stucco", [a0, a1, a1 + Z * hh, a0 + Z * hh], tan * sgn, PM.CONCRETE, 0.10)
                    names["bay"] += 1
    # the shaft's top: the white fascia, sweeping, and the roof inside it
    for i in range(NSEG):
        tm = (TS[i] + TS[i + 1]) / 2
        zc0, zc1 = zcut(TS[i]), zcut(TS[i + 1])
        t0, t1 = TS[i], TS[i + 1]
        ins = PM.CROWN_INSET
        out = -0.2
        # fascia: outer face 1.3 m deep under the cut, the top between the outer edge and the crown
        pts = [ept(t0, out, zc0 - 1.3), ept(t1, out, zc1 - 1.3), ept(t1, out, zc1), ept(t0, out, zc0)]
        G.quad("Stucco", pts, enorm(tm, out), PM.CONCRETE, 0.08, ns=[enorm(t0), enorm(t1), enorm(t1), enorm(t0)])
        pts = [ept(t0, out, zc0), ept(t1, out, zc1), ept(t1, ins, zc1), ept(t0, ins, zc0)]
        G.quad("Stucco", pts, Z, PM.CONCRETE, 0.10)
        G.quad("Neon", [ept(t0, 0.0, zc0 - 1.45), ept(t1, 0.0, zc1 - 1.45), ept(t1, 0.0, zc1 - 1.33), ept(t0, 0.0, zc0 - 1.33)],
               enorm(tm), PM.LED, 0.5)
        pts = [ept(t0, out, zc0 - 1.3), ept(t1, out, zc1 - 1.3), ept(t1, 0.4, zc1 - 1.3), ept(t0, 0.4, zc0 - 1.3)]
        G.quad("Stucco", pts, -Z, PM.CONCRETE, 0.16, shade=0.8)
    print("TOWER segments", names)


def crown():
    ins = PM.CROWN_INSET
    fence = PM.ROOF - 7.4
    for i in range(NSEG):
        t0, t1 = TS[i], TS[i + 1]
        tm = (t0 + t1) / 2
        zc = (zcut(t0) + zcut(t1)) / 2
        # glass between the fascia and the picket rim, floor by floor with slab lines
        z = zcut(t0)
        r = room(RNG.random() < 0.5)
        vface("Curtain", i, ins, min(zcut(t0), zcut(t1)), fence, PM.GLASS, r, tilt=0.012)
        # the rim: white fins with dark glass behind
        vface("Curtain", i, ins + 0.25, fence, PM.ROOF - 0.5, (30, 60, 100), 0.5)
        for k in range(3):
            tf = t0 + (t1 - t0) * (k + 0.5) / 3
            n = enorm(tf, ins)
            tan = np.array([-n[1], n[0], 0.0])
            p0 = ept(tf, ins, fence)
            lo = p0 - tan * 0.05
            for sgn, (a, b2) in ((1, (-0.05, 0.05)),):
                pass
            c = [ept(tf, ins, fence) - tan * 0.05, ept(tf, ins, fence) + tan * 0.05]
            top = PM.ROOF - 0.3
            bk = n * -0.2
            # front face
            G.quad("Stucco", [c[0], c[1], c[1] + Z * (top - fence), c[0] + Z * (top - fence)], n, PM.CONCRETE, 0.08)
            # the two sides
            for sgn, base in ((-1, c[0]), (1, c[1])):
                G.quad("Stucco", [base, base + bk, base + bk + Z * (top - fence), base + Z * (top - fence)],
                       tan * sgn, PM.CONCRETE, 0.08, shade=0.85)
        # the cap: an outer band and the white coping
        vface("Stucco", i, ins - 0.1, PM.ROOF - 0.5, PM.ROOF + 0.35, PM.CONCRETE, 0.08)
        hface("Stucco", i, ins - 0.1, ins + 0.5, PM.ROOF + 0.35, PM.CONCRETE, 0.10)
        # the wall below the fence where it is exposed (a white band marks each crown storey)
        for f in range(0, 12):
            zb = zcut(tm) + f * PM.FL * 0.9
            if zb < fence - 0.6:
                vface("Stucco", i, ins - 0.05, zb, zb + 0.4, PM.CONCRETE, 0.10)
    # the roof: a platform, a plunge pool, a glass pavilion and plant
    za = PM.ROOF - 1.0
    ring = [ept(t, ins + 0.6, za) for t in np.linspace(0, 2 * math.pi, 73)[:-1]]
    ctr = np.array([C[0], C[1], za])
    for k in range(len(ring)):
        a, b = ring[k], ring[(k + 1) % len(ring)]
        G.quad("Ground", [ctr, a, b, b], Z, (206, 202, 192), 0.40)
    L = E2 * 1.0
    pool = [ctr + E2 * s + E1 * u + Z * 0.02 for s, u in ((-14, -4.0), (-14, 4.0), (-5, 4.0), (-5, -4.0))]
    G.quad("Curtain", pool, Z, (46, 160, 200), 0.02)
    # the pavilion: glass walls, a flat white roof
    lo_s, hi_s, hu = 2.0, 16.0, 4.6
    corners = [ctr + E2 * s + E1 * u for s, u in ((lo_s, -hu), (lo_s, hu), (hi_s, hu), (hi_s, -hu))]
    for k in range(4):
        a, b = corners[k], corners[(k + 1) % 4]
        n = np.cross(b - a, Z)
        n /= np.linalg.norm(n)
        if np.dot(n, (a + b) / 2 - ctr) < 0:
            n = -n
        G.quad("Curtain", [a, b, b + Z * 3.4, a + Z * 3.4], n, (60, 96, 140), room(True), ns=None)
    G.quad("Stucco", [c + Z * 3.4 for c in corners], Z, PM.CONCRETE, 0.10)
    for s in (-1.5, 5.0, 8.0):
        lo = ctr + E2 * (-18 + s) + E1 * 8
        box("Bronze", tuple(lo), tuple(lo + np.array([1.4, 1.4, 1.6])), (170, 170, 172), 1.0, "xXyYzZ")


# --- The podium ----------------------------------------------------------------------------
def _outward(poly):
    area = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))
    return 1.0 if area > 0 else -1.0


def ear_clip(poly):
    idx = list(range(len(poly)))
    out = []
    sg = _outward(poly)

    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def inside(p, a, b, c):
        d1, d2, d3 = cross(a, b, p), cross(b, c, p), cross(c, a, p)
        neg = d1 < 0 or d2 < 0 or d3 < 0
        pos = d1 > 0 or d2 > 0 or d3 > 0
        return not (neg and pos)

    guard = 0
    while len(idx) > 3 and guard < 5000:
        guard += 1
        for k in range(len(idx)):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if cross(poly[a], poly[b], poly[c]) * sg <= 1e-9:
                continue
            if any(inside(poly[j], poly[a], poly[b], poly[c]) for j in idx if j not in (a, b, c)):
                continue
            out.append((a, b, c))
            idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        out.append(tuple(idx))
    return out


def podium():
    poly = [np.array(p) for p in PM.PODIUM]
    sg = _outward(PM.PODIUM)
    H = PM.PODIUM_H
    zg, zb = PM.GROUND_H, PM.BAY_Z0
    for k in range(len(poly)):
        p, q = poly[k], poly[(k + 1) % len(poly)]
        d = q - p
        L = float(np.linalg.norm(d))
        if L < 0.4:
            continue
        d /= L
        n2 = np.array([d[1], -d[0]]) * (1 if sg > 0 else -1)      # outward
        # check outward by the centroid
        cen = np.mean(poly, axis=0)
        if np.dot(n2, (p + q) / 2 - cen) < 0:
            n2 = -n2
        n = np.array([n2[0], n2[1], 0.0])
        tan = np.array([d[0], d[1], 0.0])

        def P(u, o, z):
            return np.array([p[0], p[1], 0.0]) + tan * u + n * o + Z * z

        def wall(u0, u1, o, z0, z1, kind, colour, alpha, shade=1.0):
            G.quad(kind, [P(u0, o, z0), P(u1, o, z0), P(u1, o, z1), P(u0, o, z1)], n, colour, alpha, shade)

        west = n[1] < -0.5
        north = n[0] < -0.5
        south = n[0] > 0.5
        # the retail storey: columns every ~9 m with glass between, a header band
        nm = max(1, round(L / 9.0))
        for m in range(nm):
            u0, u1 = L * m / nm, L * (m + 1) / nm
            cw = 0.9
            wall(u0 + cw, u1 - cw, -0.6, 0.0, zg - 0.9, "Curtain", PM.GLASS, room(RNG.random() < 0.55) if RNG.random() < 0.6 else 0.0)
            for uu in (u0, u1 - cw):
                wall(uu, uu + cw, 0.0, 0.0, zg, "Stucco", jitter(PM.PODIUM_C), 0.12)
            wall(u0, u1, 0.0, zg - 0.9, zg, "Stucco", PM.PODIUM_C, 0.12)
            # the soffit above the recessed glass
        wall(0, L, 0.0, zg, zb, "Stucco", jitter(PM.PODIUM_C), 0.16)
        # a louvre strip under the bays
        wall(0.6, L - 0.6, 0.05, zb - 3.0, zb - 1.4, "Bronze", PM.LOUVRE, 1.0)
        # the faceted bays: skewed window boxes with louvre panels
        if (west or north or south) and L > 3.0:
            nb = max(1, round(L / 3.4))
            for m in range(nb):
                u0, u1 = L * m / nb, L * (m + 1) / nb
                o0, o1 = RNG.uniform(0.1, 1.2), RNG.uniform(0.1, 1.2)
                for sty in range(3):
                    z0 = zb + sty * (H - zb) / 3
                    z1 = z0 + (H - zb) / 3 - 0.35
                    a0, a1 = P(u0, o0, z0), P(u1, o1, z0)
                    b1, b0 = P(u1, o1, z1), P(u0, o0, z1)
                    fn = np.cross(a1 - a0, b0 - a0)
                    fn /= np.linalg.norm(fn)
                    if np.dot(fn, n) < 0:
                        fn = -fn
                    uw = (u1 - u0)
                    # glass over two thirds, louvre over one
                    g1 = a0 + (a1 - a0) * 0.64
                    h1 = b0 + (b1 - b0) * 0.64
                    G.quad("Curtain", [a0 + (a1 - a0) * 0.06 + Z * 0.2, g1 + Z * 0.2, h1 - Z * 0.2, b0 + (b1 - b0) * 0.06 - Z * 0.2],
                           fn, jitter(PM.GLASS, 0.06), room(_h(k, m * 3 + sty) < 0.3),
                           uv=[(0, sty * 3.2 + 0.1), (1, sty * 3.2 + 0.1), (1, sty * 3.2 + 3.0), (0, sty * 3.2 + 3.0)])
                    G.quad("Bronze", [g1 + Z * 0.2, a1 - (a1 - a0) * 0.04 + Z * 0.2, b1 - (b1 - b0) * 0.04 - Z * 0.2, h1 - Z * 0.2],
                           fn, PM.LOUVRE, 1.0)
                    # white surround: sill, hood and the two cheeks
                    G.quad("Stucco", [a0, a1, a1 + fn * 0.0 + Z * 0.2, a0 + Z * 0.2], fn, PM.PODIUM_C, 0.1)
                    G.quad("Stucco", [b0 - Z * 0.2, b1 - Z * 0.2, b1, b0], fn, PM.PODIUM_C, 0.1)
                    G.quad("Stucco", [a0, a1, P(u1, 0, z0), P(u0, 0, z0)], -Z, PM.PODIUM_C, 0.16, shade=0.75)
                    G.quad("Stucco", [b0, b1, P(u1, 0, z1), P(u0, 0, z1)], Z, PM.PODIUM_C, 0.1)
                    for (ua, oa) in ((u0, o0), (u1, o1)):
                        sd = tan * (1 if ua == u1 else -1)
                        G.quad("Stucco", [P(ua, oa, z0), P(ua, 0, z0), P(ua, 0, z1), P(ua, oa, z1)], sd, PM.PODIUM_C, 0.1, shade=0.8)
                # the wall behind the bays
                G.quad("Stucco", [P(u0, 0, zb), P(u1, 0, zb), P(u1, 0, H), P(u0, 0, H)], n, PM.PODIUM_C, 0.18)
        else:
            wall(0, L, 0.0, zb, H, "Stucco", jitter(PM.PODIUM_C), 0.16)
        # coping
        wall(0, L, 0.0, H, H + 1.1, "Stucco", PM.PODIUM_C, 0.12)
    # roof deck: pale pavers
    for (a, b, c) in ear_clip([tuple(p) for p in poly]):
        tri = [np.array([poly[j][0], poly[j][1], H + 0.02]) for j in (a, b, c)]
        G.quad("Ground", [tri[0], tri[1], tri[2], tri[2]], Z, (196, 192, 184), 0.45)
    # big white piers at the corners of the base
    for p in poly[:1] + poly[10:13]:
        box("Stucco", (p[0] - 0.7, p[1] - 0.7, 0.0), (p[0] + 0.7, p[1] + 0.7, zg), PM.PODIUM_C, 0.12, "xXyY")


def ground():
    x0, x1, y0, y1 = -9.0, PM.W + 9.0, -6.0, 0.0
    G.quad("Ground", [(x0, y0, 0.02), (x1, y0, 0.02), (x1, y1, 0.02), (x0, y1, 0.02)], Z, (170, 165, 156), 0.45)


def model():
    tower()
    crown()
    podium()
    ground()
    print("TRIANGLES", G.tris(), {k: len(v[0]) // 3 for k, v in G.d.items()})


def export(data):
    os.makedirs(os.path.join(HERE, "models"), exist_ok=True)
    np.savez_compressed(PM.GEOMETRY, **{kind + s: v.astype(np.float32)
                                        for kind, arrays in data.items() for s, v in zip(("_P", "_N", "_C", "_U"), arrays)})
    print("GEOMETRY", {k: len(v[0]) // 3 for k, v in data.items()}, "total", sum(len(v[0]) // 3 for v in data.values()))


# --- Pictures of that data -----------------------------------------------------------------
class Nodes:
    def __init__(self, kind):
        self.m = bpy.data.materials.new(kind)
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.bsdf = self.nt.nodes["Principled BSDF"]

    def new(self, type, **values):
        n = self.nt.nodes.new(type)
        for k, v in values.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, *inputs):
        n = self.new("ShaderNodeMath", operation=op)
        for i, v in enumerate(inputs):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]


def preview_material(kind, night):
    g = Nodes(kind)
    b = g.bsdf
    col = g.new("ShaderNodeAttribute", attribute_name="col")
    colour, alpha = col.outputs["Color"], col.outputs["Alpha"]
    b.inputs["Roughness"].default_value = {"Stucco": 0.8, "Ground": 0.9, "Bronze": 0.5}.get(kind, 0.5)
    base = colour
    if kind == "Curtain":
        b.inputs["Roughness"].default_value = 0.04
        b.inputs["Specular IOR Level"].default_value = 0.4
        dark = g.new("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        dark.inputs[0].default_value = 1.0
        g.link(colour, dark.inputs[6])
        dark.inputs[7].default_value = (0.55, 0.6, 0.75, 1)
        base = dark.outputs[2]
        if night:
            frac = g.math("FRACT", g.math("MULTIPLY_ADD", alpha, 7.31, 0.17))
            on = g.math("GREATER_THAN", frac, 0.45)
            on = g.math("MULTIPLY", on, g.math("GREATER_THAN", alpha, 0.04))
            warm = g.new("ShaderNodeRGB")
            warm.outputs[0].default_value = (1.0, 0.62, 0.30, 1)
            cool = g.new("ShaderNodeRGB")
            cool.outputs[0].default_value = (1.0, 0.82, 0.58, 1)
            pick = g.math("GREATER_THAN", g.math("FRACT", g.math("MULTIPLY", alpha, 13.7)), 0.6)
            mix = g.new("ShaderNodeMix", data_type="RGBA")
            g.link(pick, mix.inputs[0])
            g.link(warm.outputs[0], mix.inputs[6])
            g.link(cool.outputs[0], mix.inputs[7])
            g.link(mix.outputs[2], b.inputs["Emission Color"])
            g.link(g.math("MULTIPLY", on, 2.2), b.inputs["Emission Strength"])
    elif kind == "Neon":
        b.inputs["Emission Color"].default_value = (0.55, 0.75, 1.0, 1)
        b.inputs["Emission Strength"].default_value = 6.0 if night else 0.0
    elif kind == "Bronze":
        b.inputs["Metallic"].default_value = 0.3
    g.link(base, b.inputs["Base Color"])
    return g.m


def picture_scene(data, night):
    for o in list(scene.collection.objects):
        bpy.data.objects.remove(o)
    for kind, (P, N, C_, U) in data.items():
        n = len(P) // 3
        me = bpy.data.meshes.new(kind)
        me.from_pydata([tuple(v) for v in P], [], [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(n)])
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        attr.data.foreach_set("color", C_.astype(np.float32).ravel())
        layer = me.uv_layers.new(name="uv")
        layer.data.foreach_set("uv", U.astype(np.float32)[np.array([l.vertex_index for l in me.loops])].ravel())
        me.materials.append(preview_material(kind, night))
        o = bpy.data.objects.new(kind, me)
        scene.collection.objects.link(o)
    for name, quad, c in (("ground", (-900, -900, 900, 900, -0.05), 0.12), ("road", (-30, -400, -6, 400, -0.03), 0.05)):
        x0, y0, x1, y1, z = quad
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
        o = bpy.data.objects.new(name, me)
        scene.collection.objects.link(o)
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (c, c, c, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
        me.materials.append(m)
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    scene.world = world
    nt = world.node_tree
    bg = nt.nodes["Background"]
    if not night:
        sky = nt.nodes.new("ShaderNodeTexSky")
        for t in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "NISHITA"):
            try:
                sky.sky_type = t
                break
            except TypeError:
                continue
        sky.sun_elevation = math.radians(45)
        sky.sun_rotation = math.radians(150)
        sky.sun_disc = False
        nt.links.new(sky.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 1.0
        d = bpy.data.lights.new("sun", "SUN")
        d.energy, d.color, d.angle = 3.0, (1.0, 0.95, 0.86), math.radians(0.53)
        o = bpy.data.objects.new("sun", d)
        scene.collection.objects.link(o)
        e, n = PM.enu_vec(0.5, -0.6)
        o.rotation_euler = (-Vector((e, n, 0.7))).to_track_quat("-Z", "Y").to_euler()
    else:
        bg.inputs["Color"].default_value = (0.010, 0.014, 0.040, 1)
        for L in PM.lights():
            if L["kind"] == "rect":
                d = bpy.data.lights.new("a", "AREA")
                d.shape = "RECTANGLE"
                d.size, d.size_y = L["width"], L["height"]
                d.energy, d.color = L["lumens"] * 0.22, lin(L["colour"])
                o = bpy.data.objects.new("a", d)
                scene.collection.objects.link(o)
                o.location = L["at"]
                o.rotation_euler = Vector(L["aim"]).to_track_quat("-Z", "Y").to_euler()


def camera(eye, at, fov, size):
    d = bpy.data.cameras.new("cam")
    d.sensor_fit = "VERTICAL"
    d.angle_y = math.radians(fov)
    d.clip_end = 6000
    o = bpy.data.objects.new("cam", d)
    scene.collection.objects.link(o)
    o.location = eye
    o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = o
    scene.render.resolution_x, scene.render.resolution_y = size


def street_view(lat, lon, heading, pitch, fov, h=2.5, size=(1491, 812)):
    """A Street View panorama's camera: position, compass heading, pitch up, vertical fov."""
    x, y = PM.to_frame(lat, lon)
    hd, pt = math.radians(heading), math.radians(pitch)
    fx, fy = PM.enu_vec(math.sin(hd) * math.cos(pt), math.cos(hd) * math.cos(pt))
    eye = (x, y, h)
    return eye, (x + fx * 100, y + fy * 100, h + math.sin(pt) * 100), fov, size


def render(name, samples):
    import addon_utils
    addon_utils.enable("cycles")
    cp = bpy.context.preferences.addons["cycles"].preferences
    cp.compute_device_type = "METAL"
    cp.get_devices()
    for d in cp.devices:
        d.use = d.type == "METAL"
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.cycles.transparent_max_bounces = 16
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.4
    scene.render.filepath = os.path.join(SHOTS, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


def at_enu(e, n, z):
    """A point east/north of the tower's centre, in the frame."""
    f = PM.enu_vec(e, n)
    return (PM.CENTRE[0] + f[0], PM.CENTRE[1] + f[1], z)


VIEWS = {
    "day": (at_enu(-260, -320, 60), at_enu(0, 0, 105), 38, (1200, 1500)),
    "street": (at_enu(-48, -45, 2.0), at_enu(0, 0, 95), 70, (1200, 1500)),
    "base": (at_enu(-45, -75, 2.0), at_enu(-8, -20, 20), 70, (1500, 1000)),
    "crown": (at_enu(-120, -150, 170), at_enu(0, 0, 195), 28, (1200, 1400)),
    "aerial": (at_enu(-110, 120, 330), at_enu(0, 0, 40), 36, (1600, 1000)),
    "match": street_view(25.7819, -80.1918735, 0, 45, 90),
    "match2": street_view(25.7828642, -80.1930428, 95, 40, 80),
    "match3": street_view(25.7839707, -80.1923009, 170, 30, 90),
}


def main():
    model()
    data = G.arrays()
    export(data)
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--render" not in args:
        return
    os.makedirs(SHOTS, exist_ok=True)
    wanted = [a for a in args if a != "--render"]
    samples = 64
    for night in (False, True):
        names = [w for w in wanted if w.startswith("night") == night]
        if not names:
            continue
        picture_scene(data, night)
        for name in names:
            view = name[6:] if name.startswith("night_") else ("day" if name == "night" else name)
            camera(*VIEWS[view])
            render(name, samples)
    picture_scene(data, False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SHOTS, "paramount.blend"))


main()
