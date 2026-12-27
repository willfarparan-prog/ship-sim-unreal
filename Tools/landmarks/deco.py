"""What the South Beach buildings made with deco_kit.py share outside Blender: their place in
the game, the map's outlines, the game's roads, night lights and build().

A building's module (<name>.py) keeps its sources, sizes, colours and place; <name>_blender.py
models it with deco_kit.py. Both run plain Python here: no bpy.

  Tools/roads/.venv/bin/python Tools/landmarks/deco.py osm <text or way id>   find it on the map
  Tools/roads/.venv/bin/python Tools/landmarks/deco.py near <way id> [metres] what stands round it
  Tools/roads/.venv/bin/python Tools/landmarks/deco.py plan <name>            its outline, neighbours and kerbs in its own frame

The frame: x along the front from its LEFT corner as one faces it from the street, y into the
lot (the street at -y), z up from the sidewalk. In SITE, "front_south" is that left corner and
"front_north" the right one, in game metres (x east, z south), whatever way the front looks.
"""
import json
import math
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
OSM = os.path.join(PROJECT, "Saved", "Landmarks", "south_beach_osm.json")
ROADS = os.path.join(PROJECT, "Content", "Data", "roads.bin")


def geometry(name):
    return os.path.join(HERE, "models", name + "_geo.npz")


# --- The map ------------------------------------------------------------------------------------
_OSM = None


# (Tools/roads/extract.py's projection, number for number)
D2R = math.pi / 180
LAT0, LON0 = 25.5, -78.2
_s0 = math.sin(LAT0 * D2R)
_W = 1 - 0.00669437999014 * _s0 * _s0
EARTH_R = math.sqrt(((6378137 * (1 - 0.00669437999014)) / _W ** 1.5) * (6378137 / math.sqrt(_W)))


def _tm(lat, lon):
    phi, lam = lat * D2R, (lon - LON0) * D2R
    return EARTH_R * math.atanh(math.cos(phi) * math.sin(lam)), EARTH_R * (math.atan2(math.tan(phi), math.cos(lam)) - LAT0 * D2R)


_OE, _ON = _tm(25.763, -80.117)


def project(lat, lon):
    """Game metres (x east, z south) of a place."""
    e, n = _tm(lat, lon)
    return e - _OE, -(n - _ON)


def osm():
    global _OSM
    if _OSM is None:
        with open(OSM) as f:
            _OSM = json.load(f)
        _OSM["by"] = {w["id"]: w for w in _OSM["ways"]}
    return _OSM


def way(i):
    """The outline of a map building, in game metres, without its closing point."""
    p = [project(la, lo) for la, lo in osm()["by"][int(i)]["pts"]]
    return p[:-1] if math.dist(p[0], p[-1]) < 0.01 else p


def height_of(tags):
    for k, f in (("height", 1.0), ("building:levels", 3.3), ("levels", 3.3)):
        try:
            return float(str(tags.get(k, "")).split()[0].replace("m", "")) * f + (0.8 if f > 1 else 0)
        except (ValueError, IndexError):
            continue
    return 7.0


# --- Frames -----------------------------------------------------------------------------------------
class Frame:
    """Between game metres and a building's own frame."""

    def __init__(self, site, W=None):
        a, b = np.array(site["front_south"], float), np.array(site["front_north"], float)
        self.o, self.len = a, float(np.linalg.norm(b - a))
        self.x = (b - a) / self.len
        self.y = np.array([self.x[1], -self.x[0]])          # into the lot, with the front's left corner first
        self.scale = self.len / W if W else 1.0

    def model(self, gx, gz):
        d = np.array([gx, gz], float) - self.o
        return float(d @ self.x) / self.scale, float(d @ self.y)

    def game(self, x, y):
        p = self.o + self.x * x * self.scale + self.y * y
        return float(p[0]), float(p[1])

    def compass(self, azimuth):
        """A compass direction (degrees from north) as a unit vector in the frame."""
        t = math.radians(azimuth)
        v = np.array([math.sin(t), -math.cos(t)])
        return float(v @ self.x), float(v @ self.y)


def frame(mod):
    return Frame(mod.SITE, mod.W)


def neighbours(mod, reach=110.0):
    """[(way id, outline in the frame, height)] of the map's buildings round it, its own left out."""
    F = frame(mod)
    cx, cy = mod.W / 2, mod.D / 2
    own = {int(i) for i in getattr(mod, "OSM_WAYS", [])}
    out = []
    for w in osm()["ways"]:
        if w["id"] in own or "building" not in w["tags"]:
            continue
        g = project(w["lat"], w["lon"])
        m = F.model(*g)
        if abs(m[0] - cx) > reach + mod.W / 2 or abs(m[1] - cy) > reach + mod.D / 2:
            continue
        p = [F.model(*q) for q in way(w["id"])]
        out.append((w["id"], p, height_of(w["tags"])))
    return out


_NEAR = {}


def roads(mod, reach=140.0):
    """The game's own roads near it: dicts of kind, half width, walks and points in the frame."""
    key = (mod.__name__, str(mod.SITE), reach)
    if key in _NEAR:
        return _NEAR[key]
    with open(ROADS, "rb") as f:
        d = f.read()
    nr, np_ = struct.unpack_from("<ii", d, 4)
    kind = np.dtype([("kind", "u1"), ("lanes", "u1"), ("flags", "u1"), ("layer", "i1"), ("half", "<u2"), ("style", "<u2"), ("vl", "u1"), ("sl", "u1"),
                     ("vr", "u1"), ("sr", "u1"), ("look", "u1"), ("_", "u1"), ("first", "<i4"), ("n", "<i4")])
    R = np.frombuffer(d, kind, nr, 12)
    o = 12 + nr * kind.itemsize
    x, z = np.frombuffer(d, "<f4", np_, o), np.frombuffer(d, "<f4", np_, o + 4 * np_)
    F = frame(mod)
    c = np.array(F.game(mod.W / 2, 0))
    # roads with a point within reach, or a long stretch passing by
    near = np.zeros(np_ + 1, np.int64)
    near[1:] = np.cumsum((np.abs(x - c[0]) < reach + 400) & (np.abs(z - c[1]) < reach + 400))
    out = []
    for r in R[near[R["first"] + R["n"]] > near[R["first"]]]:
        first, n = int(r["first"]), int(r["n"])
        P = np.stack([x[first:first + n], z[first:first + n]], 1).astype(float)
        q = np.concatenate([a + (b - a) * np.linspace(0, 1, 40)[:, None] for a, b in zip(P[:-1], P[1:])]) if n > 1 else P
        if np.abs(q - c).max(1).min() > reach:
            continue
        out.append(dict(kind=int(r["kind"]), lanes=int(r["lanes"]), flags=int(r["flags"]), half=int(r["half"]) / 100, left=(r["vl"] / 10, r["sl"] / 10),
                        right=(r["vr"] / 10, r["sr"] / 10), pts=[F.model(*p) for p in P]))
    _NEAR[key] = out
    return out


_KERBS = {}


def kerbs(mod, reach=70.0):
    """Lines [((x0, y0), (x1, y1))]: the road edges the game draws near the front, in the frame."""
    key = (mod.__name__, str(mod.SITE), reach)
    if key in _KERBS:
        return _KERBS[key]
    out = _KERBS[key] = []
    for r in roads(mod, reach + 40):
        for a, b in zip(r["pts"][:-1], r["pts"][1:]):
            a, b = np.array(a), np.array(b)
            ln = np.linalg.norm(b - a)
            if ln < 0.01:
                continue
            t = (b - a) / ln
            n = np.array([-t[1], t[0]])
            for s in (1, -1):
                out.append((tuple(a + n * s * r["half"]), tuple(b + n * s * r["half"])))
    return out


def kerb_y(mod, x):
    """The y of the kerb in front of the building at x: the nearest road edge toward the street."""
    best = None
    for (x0, y0), (x1, y1) in kerbs(mod):
        if min(x0, x1) - 0.01 <= x <= max(x0, x1) + 0.01 and abs(x1 - x0) > 0.5:
            y = y0 + (y1 - y0) * (x - x0) / (x1 - x0)
            if y < 0.5 and (best is None or y > best):
                best = y
    return best


def kerb_x(mod, y, right=True):
    """The x of a side street's kerb at y, right (or left) of the building."""
    best = None
    for (x0, y0), (x1, y1) in kerbs(mod):
        if min(y0, y1) - 0.01 <= y <= max(y0, y1) + 0.01 and abs(y1 - y0) > 0.5:
            x = x0 + (x1 - x0) * (y - y0) / (y1 - y0)
            ok = x > mod.W - 1 if right else x < 1
            if ok and (best is None or (x < best if right else x > best)):
                best = x
    return best


def pano(mod, url_or_lat, lon=None, heading=0.0, tilt=90.0, fov=75.0, up=2.5):
    """A Street View camera (its address bar's @lat,lon,3a,FOVy,HEADINGh,TILTt) as dict(eye, yaw,
    pitch, fov): yaw from straight in toward +x, radians. Google's place is good to about 1 m:
    refine it with solve_cam.py on a few points."""
    if isinstance(url_or_lat, str):
        import re
        s = url_or_lat
        m = re.search(r"@(-?[\d.]+),(-?[\d.]+),\d+a,([\d.]+)y(?:,([\d.]+)h)?(?:,([\d.]+)t)?", s)
        lat, lon, fov = float(m.group(1)), float(m.group(2)), float(m.group(3))
        heading, tilt = float(m.group(4) or 0), float(m.group(5) or 90)
    else:
        lat = url_or_lat
    F = frame(mod)
    x, y = F.model(*project(lat, lon))
    a, b = F.compass(heading)
    return dict(eye=(x, y, up), yaw=math.atan2(a, b), pitch=math.radians(tilt - 90), fov=fov)


# --- Night lights ----------------------------------------------------------------------------------
WARM, SOFT = (255, 210, 150), (255, 222, 172)


class Lights(list):
    """The game's lights. It has no bounced light and shows washes strongly: start low
    (a 5 m ledge strip 20 to 30 lm, a porch lamp 60 to 100, a sign's spill 5 to 15)."""

    def rect(self, at, aim, width, height, colour, lumens, reach):
        self.append(dict(kind="rect", at=[round(float(v), 3) for v in at], aim=[round(float(v), 3) for v in aim], width=round(float(width), 3),
                         height=round(float(height), 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(self, at, colour, lumens, reach):
        self.append(dict(kind="point", at=[round(float(v), 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    def wash(self, x0, x1, z, colour, lumens=25, out=0.5, reach=5.0, y=0.0):
        """A strip on a ledge of the front, lighting the wall above it."""
        self.rect(((x0 + x1) / 2, y - out, z), (0, 0.45, 1), x1 - x0, 0.08, colour, lumens, reach)

    def down(self, x, y, z, w, d, colour=WARM, lumens=80, reach=5.0):
        """A lit ceiling over a porch or under a canopy."""
        self.rect((x, y, z), (0, 0, -1), w, d, colour, lumens, reach)

    def spill(self, x0, x1, z, colour, lumens=10, out=0.7, reach=2.5, y=0.0):
        """A sign's own light on the wall behind it."""
        self.rect(((x0 + x1) / 2, y - out, z), (0, 1, 0), x1 - x0, 0.25, colour, lumens, reach)


def lift(mod, P):
    """Points raised with the game's own verge and sidewalk, which climb 5 cm from their outer edge to the
    kerb (Roads.h, kKerbFall): flat paving goes under them there. The kerb's face also comes 1.5 cm
    forward, clear of the game's."""
    up, out = np.zeros(len(P)), np.zeros((len(P), 2))
    for r in roads(mod, 60.0):
        for side, s in (("left", 1), ("right", -1)):
            wide = float(sum(r[side]))
            if wide < 0.3:
                continue
            for a, b in zip(r["pts"][:-1], r["pts"][1:]):
                a, b = np.array(a, float), np.array(b, float)
                ln = np.linalg.norm(b - a)
                if ln < 0.01:
                    continue
                t = (b - a) / ln
                n = np.array([-t[1], t[0]]) * s
                q = P[:, :2] - (a + n * r["half"])
                along, d = q @ t, q @ n                                      # d: how far behind this kerb
                on = (along > -0.3) & (along < ln + 0.3) & (d > -0.3) & (d < wide)
                more = np.where(P[:, 2] > -0.005, getattr(mod, "WALK_UP", 0.0), 0.0)  # (paving that lies at 0.0; its joints' bed stays low)
                up = np.where(on, np.maximum(up, more + 0.05 * (1 - np.maximum(d, 0) / wide)), up)
                out[on & (np.abs(d) < 0.02)] = -n * 0.015
    P = P.copy()
    P[:, 2] += up
    P[:, :2] += out
    return P


def load(name, lights, props):
    """build(): what Blender wrote as a kit.Mesh, with the lights and the game's props."""
    from kit import Mesh
    m = Mesh()
    data = np.load(geometry(name))
    for key in data.files:
        if key.endswith("_P"):
            kind = key[:-2]
            P, N, C, U = (data[kind + s].astype(float) for s in ("_P", "_N", "_C", "_U"))
            if kind == "Sprig":                                         # (Blender's v runs up, glTF's down)
                U[:, 1] = 1 - U[:, 1]
            tint = getattr(sys.modules.get(name), "GAME_TINT", {}).get(kind)
            if callable(tint):                                          # (the module's own rule for its colours, linear)
                C[:, :3] = tint(C[:, :3])
            elif tint is not None:                                      # (strong colours only: white cloth is right as it is)
                strong = C[:, :3].min(1) < 0.6 * C[:, :3].max(1)
                C[strong, :3] *= tint
            m.parts[kind] = (list(lift(sys.modules[name], P)), list(N), list(U), list(C))
    m.lights = list(lights)
    m.props = list(props)
    return m


PALM = "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm"
DATE_PALM = "/Game/Plants/DatePalm/SM_DatePalm.SM_DatePalm"


def palm(x, y, scale=2.0, yaw=0, z=-0.2, date=False):
    return {"mesh": DATE_PALM if date else PALM, "at": [round(x, 2), round(y, 2), z], "yaw": yaw, "scale": scale}


def prop(kind, x, y, yaw=0, z=0.03, scale=1.0):
    """One of Content/Data/props.json's kinds."""
    return {"kind": kind, "at": [round(x, 2), round(y, 2), z], "yaw": yaw, "scale": scale}


# --- Command line ------------------------------------------------------------------------------------
def _show(w):
    t = w["tags"]
    p = way(w["id"])
    area = abs(sum(p[i][0] * p[i - 1][1] - p[i - 1][0] * p[i][1] for i in range(len(p)))) / 2
    print(w["id"], t.get("name", "-"), "|", t.get("addr:housenumber", ""), t.get("addr:street", ""), "| h", t.get("height", "?"), "levels", t.get("building:levels", "?"),
          "| %.0f m2 | game %.1f,%.1f | %.6f,%.6f" % (area, *project(w["lat"], w["lon"]), w["lat"], w["lon"]))


def _main():
    what = sys.argv[1]
    if what == "osm":
        q = " ".join(sys.argv[2:]).lower()
        for w in osm()["ways"]:
            t = w["tags"]
            text = " ".join([str(w["id"]), t.get("name", ""), t.get("alt_name", ""), t.get("addr:housenumber", "") + " " + t.get("addr:street", "")]).lower()
            if all(b in text for b in q.split()):
                _show(w)
                for i, p in enumerate(way(w["id"])):
                    print("    %2d  %.2f, %.2f" % (i, *p))
        for n in osm()["nodes"]:
            t = n["tags"]
            if all(b in (t.get("name", "") + " " + t.get("addr:housenumber", "") + " " + t.get("addr:street", "")).lower() for b in q.split()):
                print("node", n["id"], t.get("name"), t.get("addr:housenumber", ""), t.get("addr:street", ""), "%.6f,%.6f" % (n["lat"], n["lon"]), "game %.1f,%.1f" % project(n["lat"], n["lon"]))
    elif what == "near":
        w = osm()["by"][int(sys.argv[2])]
        reach = float(sys.argv[3]) if len(sys.argv) > 3 else 60
        c = project(w["lat"], w["lon"])
        for v in sorted(osm()["ways"], key=lambda v: math.dist(project(v["lat"], v["lon"]), c)):
            if math.dist(project(v["lat"], v["lon"]), c) > reach:
                break
            _show(v)
    elif what == "plan":
        import importlib
        sys.path.insert(0, HERE)
        mod = importlib.import_module(sys.argv[2])
        F = frame(mod)
        print("front %.2f m on the ground, W %.2f, scale %.4f; +x compass %.1f, out of the front %.1f" % (
            F.len, mod.W, F.scale, math.degrees(math.atan2(F.x[0], -F.x[1])) % 360, math.degrees(math.atan2(-F.y[0], F.y[1])) % 360))
        for i in getattr(mod, "OSM_WAYS", []):
            print("way", i, " ".join("(%.2f, %.2f)" % F.model(*p) for p in way(i)))
        print("the game's kerb in front, y at x:", {x: None if kerb_y(mod, x) is None else round(kerb_y(mod, x), 2) for x in [round(mod.W * k / 6, 1) for k in range(-2, 9)]})
        ys = [round(mod.D * k / 5, 1) for k in range(6)]
        print("side street kerb right, x at y:", {y: None if kerb_x(mod, y) is None else round(kerb_x(mod, y), 2) for y in ys})
        print("side street kerb left, x at y:", {y: None if kerb_x(mod, y, False) is None else round(kerb_x(mod, y, False), 2) for y in ys})
        for i, p, h in neighbours(mod, 25):
            print("next to it: way", i, "h %.1f" % h, " ".join("(%.1f, %.1f)" % q for q in p))


if __name__ == "__main__":
    _main()
