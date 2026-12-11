"""Write the roads of South Florida and the Bahamas (OpenStreetMap) to
Content/Data/roads.bin for the game (Source/ShipSim/SimCore/Roads).

    Tools/roads/fetch.sh                        # the map extracts and pyosmium
    Tools/roads/.venv/bin/python -I Tools/roads/extract.py

Every road a car can use, from motorways to residential streets, minus
tunnels; residential streets only near the coast (where they can be seen from
the water). Each road gets its width, lanes and markings here, from its OSM tags
or the usual US sizes; the game fits them to its own coastline.

The map data is (c) OpenStreetMap contributors, Open Database License.

Each road is drawn its full width: the carriageway kerb to kerb (lanes,
shoulders, parking), then either side a verge (Miami's grass swales, the
motorways' rough grass, a divided road's median half) and a sidewalk.

roads.bin, little-endian:
    char[4] "RDS2"; int32 roads, points
    roads:  uint8 kind, lanes, flags; int8 layer; uint16 half carriageway (cm),
            style; uint8 verge left, sidewalk left, verge right, sidewalk right
            (decimetres, left and right of the way of travel), look, 0;
            int32 first point, point count                       (22 bytes each)
    points: float32 x[points]; float32 z[points] (sim metres: x east, z south,
            from Government Cut); uint8 junction[points] (decimetres: the half
            carriageway of the widest other road meeting there, 0 if none);
            uint8 sides[points] (where those roads leave: 1 left, 2 right)
kind: 0 motorway, 1 trunk, 2 primary, 3 secondary, 4 tertiary, 5 link, 6 street.
flags: 1 one way, 2 bridge, 4 causeway (or embankment), 8 roundabout.
style: 1 centre line (two way), 2 edge lines, 4 one-way lane lines.
look: 1 left verge rough grass (else lawn), 2 right verge rough, 4 brick
pavers for the sidewalks (else concrete).
"""
import json
import math
import os
import struct
import sys
import time

import osmium

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
OSM = os.path.join(HERE, "osm")
OUT = os.path.join(PROJECT, "Content", "Data", "roads.bin")

# Regions kept [south, west, north, east]: Florida from the middle Keys to
# Jupiter, and all the Bahamas.
REGIONS = {
    "florida": (24.4, -81.3, 26.95, -79.9),
    "bahamas": (23.4, -79.4, 27.4, -75.4),
}
KINDS = {
    "motorway": 0, "trunk": 1, "primary": 2, "secondary": 3, "tertiary": 4,
    "motorway_link": 5, "trunk_link": 5, "primary_link": 5, "secondary_link": 5, "tertiary_link": 5,
    "residential": 6, "unclassified": 6, "living_street": 6,
}
STREET_BAND = 3000  # m: residential streets this near the game's coast

# --- The browser's projection (world/geo.js), number for number ---------------
D2R = math.pi / 180
LAT0, LON0 = 25.5, -78.2
_A, _E2 = 6378137, 0.00669437999014
_s0 = math.sin(LAT0 * D2R)
_W = 1 - _E2 * _s0 * _s0
EARTH_R = math.sqrt(((_A * (1 - _E2)) / _W ** 1.5) * (_A / math.sqrt(_W)))


def _tm(lat, lon):
    phi, lam = lat * D2R, (lon - LON0) * D2R
    return EARTH_R * math.atanh(math.cos(phi) * math.sin(lam)), EARTH_R * (math.atan2(math.tan(phi), math.cos(lam)) - LAT0 * D2R)


_OE, _ON = _tm(25.763, -80.117)


def project(lat, lon):
    e, n = _tm(lat, lon)
    return e - _OE, -(n - _ON)


# --- Reading OSM --------------------------------------------------------------
def number(text):
    try:
        return float(str(text).split(";")[0].strip().split(" ")[0])
    except ValueError:
        return None


class Roads(osmium.SimpleHandler):
    def __init__(self, box):
        super().__init__()
        self.box = box
        self.ways = []

    def way(self, w):
        tags = w.tags
        kind = KINDS.get(tags.get("highway", ""))
        if kind is None or tags.get("area") == "yes" or tags.get("tunnel", "no") in ("yes", "building_passage"):
            return
        s, west, n, e = self.box
        try:
            pts = [(nd.ref, nd.location.lat, nd.location.lon) for nd in w.nodes]
        except osmium.InvalidLocationError:
            return
        if len(pts) < 2 or not any(s <= la <= n and west <= lo <= e for _, la, lo in pts):
            return
        self.ways.append({"id": w.id, "kind": kind, "tags": {k: tags.get(k) for k in (
            "highway", "lanes", "oneway", "bridge", "layer", "name", "width", "embankment", "junction", "sidewalk",
            "parking:lane:both", "parking:lane:left", "parking:lane:right", "parking:both", "parking:left", "parking:right",
            "dual_carriageway") if k in tags},
            "pts": pts})


def read(region):
    path = os.path.join(OSM, region + "-latest.osm.pbf")
    if not os.path.exists(path):
        sys.exit("missing %s: run Tools/roads/fetch.sh" % path)
    started = time.time()
    handler = Roads(REGIONS[region])
    handler.apply_file(path, locations=True, idx="flex_mem")
    print("%s: %d roads in %.0f s" % (region, len(handler.ways), time.time() - started))
    return handler.ways


# --- Sizes and markings -------------------------------------------------------
# US sizes (FDOT and Miami-Dade's usual): lane widths; the shoulders and gutters
# kerb to kerb; then each side's verge and sidewalk (m), and whether the verge
# is rough grass (motorways, ramps) or lawn (the swales of Miami's streets).
LANE_WIDTH = {0: 3.66, 1: 3.5, 2: 3.35, 3: 3.35, 4: 3.2, 5: 3.66, 6: 3.0}
SHOULDERS = {0: 4.2, 1: 1.2, 2: 0.9, 3: 0.8, 4: 0.6, 5: 3.4, 6: 1.0}
#        verge, sidewalk, rough
SIDES = {0: (4.0, 0.0, True), 1: (2.0, 1.8, False), 2: (1.2, 2.0, False), 3: (1.2, 1.8, False),
         4: (1.5, 1.5, False), 5: (2.5, 0.0, True), 6: (2.4, 1.5, False)}
# A divided road's ways are each one way: the median is the verge on the left.
MEDIAN_HALF = {0: 1.0, 1: 2.5, 2: 2.0}
PARKING = 2.4  # m, a parking lane
# Where the sidewalks are brick pavers and wide, with no swale [south, west,
# north, east]: South Beach, and downtown Miami with Brickell.
PAVERS = [(25.765, -80.145, 25.795, -80.125), (25.755, -80.200, 25.790, -80.183)]
BAHAMAS = (23.4, -79.4, 27.4, -75.4)


def inside(box, lat, lon):
    return box[0] <= lat <= box[2] and box[1] <= lon <= box[3]


def parking_sides(tags):
    """Parking lanes on the (left, right) of the way, from its tags."""
    def parks(value):
        return value is not None and value not in ("no", "none", "no_parking", "no_stopping", "separate", "fire_lane")
    both = tags.get("parking:lane:both") or tags.get("parking:both")
    left = tags.get("parking:lane:left") or tags.get("parking:left") or both
    right = tags.get("parking:lane:right") or tags.get("parking:right") or both
    return parks(left), parks(right)


def shape(way):
    """kind, lanes, flags, layer, half carriageway (m), style, (verge, sidewalk) left
    and right, look for one road."""
    kind, tags = way["kind"], way["tags"]
    oneway = tags.get("oneway") in ("yes", "1", "-1", "true") or kind == 0 or tags.get("junction") == "roundabout"
    lanes = number(tags.get("lanes"))
    if not lanes or lanes < 1:
        lanes = {0: 3, 1: 2 if oneway else 4, 2: 2 if oneway else 4, 3: 2, 4: 2, 5: 1, 6: 1 if oneway else 2}[kind]
    lanes = int(min(max(round(lanes), 1), 8))
    park_l, park_r = parking_sides(tags)
    width = number(tags.get("width"))
    if not width or not 2.5 <= width <= 60:
        width = lanes * LANE_WIDTH[kind] + SHOULDERS[kind] + PARKING * (park_l + park_r)
    width = max(width, 4.5)
    flags = 1 if oneway else 0
    bridge = tags.get("bridge", "no") not in ("no", "0", "false")
    if bridge:
        flags |= 2
    name = (tags.get("name") or "").lower()
    causeway = "causeway" in name or tags.get("embankment") == "yes"
    if causeway:
        flags |= 4
    if tags.get("junction") == "roundabout":
        flags |= 8
    layer = number(tags.get("layer"))
    layer = int(min(max(layer or 0, -3), 5))
    style = 0
    if kind <= 4 and not oneway:
        style |= 1
    if kind <= 3 or kind == 5:
        style |= 2
    if oneway and lanes > 1 and kind <= 5:
        style |= 4

    # Either side of the carriageway.
    lat, lon = way["pts"][len(way["pts"]) // 2][1:]
    verge, walk, rough = SIDES[kind]
    look = 0
    if any(inside(box, lat, lon) for box in PAVERS) and kind != 0 and kind != 5:
        # Downtown and South Beach: wide sidewalks, the main roads' of pavers, little grass.
        verge, walk = 0.6, 3.0 if kind <= 4 else 2.0
        if kind <= 4:
            look |= 4
    elif inside(BAHAMAS, lat, lon) and kind not in (0, 5):
        # Nassau and the Out Islands: rough grass, few sidewalks.
        verge, walk, rough = 1.5, 1.2 if kind <= 2 else 0.0, True
    left = [verge, walk]
    right = [verge, walk]
    divided = oneway and kind in MEDIAN_HALF and (lanes >= 2 or tags.get("dual_carriageway") == "yes") and tags.get("junction") != "roundabout"
    if divided:
        left = [MEDIAN_HALF[kind], 0.0]
    sidewalk = tags.get("sidewalk")
    if sidewalk in ("no", "none"):
        left[1] = right[1] = 0.0
    elif sidewalk == "left":
        right[1] = 0.0
    elif sidewalk == "right":
        left[1] = 0.0
    if bridge:
        # Bridges: a narrow concrete edge, no grass; the parapet does the rest.
        left, right = [0.0, 0.6 if left[1] == 0 else 1.5], [0.0, 0.6 if right[1] == 0 else 1.5]
        look &= ~4
    elif causeway:
        left, right, rough = [3.0, 0.0], [3.0, 0.0], True
    if rough:
        look |= 3
    elif divided and kind == 0:
        look |= 1
    return kind, lanes, flags, layer, min(width / 2, 25.0), style, left, right, look


# --- The game's coast, to keep only the streets near it ---------------------
class Coast:
    CELL = 2000

    def __init__(self):
        world = json.load(open(os.path.join(PROJECT, "Content", "Data", "world.json")))
        self.grid = {}
        for poly in world["coast"]:
            p = poly["pts"]
            cut = set(poly.get("cut", []))
            n = len(p) // 2
            for i in range(n):
                if i in cut:
                    continue
                ax, az, bx, bz = p[2 * i], p[2 * i + 1], p[2 * ((i + 1) % n)], p[2 * ((i + 1) % n) + 1]
                for cx in range(int(math.floor((min(ax, bx) - STREET_BAND) / self.CELL)), int(math.floor((max(ax, bx) + STREET_BAND) / self.CELL)) + 1):
                    for cz in range(int(math.floor((min(az, bz) - STREET_BAND) / self.CELL)), int(math.floor((max(az, bz) + STREET_BAND) / self.CELL)) + 1):
                        self.grid.setdefault((cx, cz), []).append((ax, az, bx, bz))

    def near(self, x, z, r):
        for ax, az, bx, bz in self.grid.get((int(math.floor(x / self.CELL)), int(math.floor(z / self.CELL))), ()):
            dx, dz = bx - ax, bz - az
            l2 = dx * dx + dz * dz
            t = min(max(((x - ax) * dx + (z - az) * dz) / l2, 0), 1) if l2 > 0 else 0
            if (x - ax - dx * t) ** 2 + (z - az - dz * t) ** 2 <= r * r:
                return True
        return False


def simplify(xs, zs, keep, tol):
    """Douglas-Peucker over each run between the points that must stay."""
    n = len(xs)
    out = [False] * n
    out[0] = out[-1] = True
    for i in range(n):
        if keep[i]:
            out[i] = True
    anchors = [i for i in range(n) if out[i]]
    stack = [(anchors[k], anchors[k + 1]) for k in range(len(anchors) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        ax, az, bx, bz = xs[a], zs[a], xs[b], zs[b]
        dx, dz = bx - ax, bz - az
        l = math.hypot(dx, dz)
        worst, at = -1, -1
        for i in range(a + 1, b):
            d = abs((xs[i] - ax) * dz - (zs[i] - az) * dx) / l if l > 1e-9 else math.hypot(xs[i] - ax, zs[i] - az)
            if d > worst:
                worst, at = d, i
        if worst > tol:
            out[at] = True
            stack += [(a, at), (at, b)]
    return [i for i in range(n) if out[i]]


def main():
    ways = {}
    for region in REGIONS:
        for w in read(region):
            ways[w["id"]] = w  # a road in both extracts is kept once
    ways = list(ways.values())
    coast = Coast()

    # Streets far inland can't be seen from the water.
    kept = []
    for w in ways:
        w["xz"] = [project(la, lo) for _, la, lo in w["pts"]]
        if w["kind"] == 6 and not any(coast.near(x, z, STREET_BAND) for x, z in w["xz"][:: max(1, len(w["xz"]) // 6)] + [w["xz"][-1]]):
            continue
        w["shape"] = shape(w)
        kept.append(w)
    print("%d roads kept of %d (streets only within %d m of the coast)" % (len(kept), len(ways), STREET_BAND))

    # Junctions: a node three or more arms meet at. Each road through it is two
    # arms, a road ending there one. The markings stop short of it, and each
    # road's verges and sidewalks stop at the kerb of the others there, on the
    # side they leave it by.
    arms, at = {}, {}
    for k, w in enumerate(kept):
        ids = [p[0] for p in w["pts"]]
        for i, nid in enumerate(ids):
            arms[nid] = arms.get(nid, 0) + (1 if i in (0, len(ids) - 1) else 2)
            at.setdefault(nid, []).append((k, i))

    def side_of(w, i, x, z):
        """1 if (x, z) is left of road w's way of travel at its point i, 2 if right."""
        xz = w["xz"]
        a, b = xz[max(i - 1, 0)], xz[min(i + 1, len(xz) - 1)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        dx, dz = x - xz[i][0], z - xz[i][1]
        # Right of the way of travel is (-tz, tx) with x east and z south.
        return 2 if dx * -tz + dz * tx > 0 else 1

    roads, xs_all, zs_all, junction, sides = [], [], [], [], []
    for k, w in enumerate(kept):
        ids = [p[0] for p in w["pts"]]
        xs = [p[0] for p in w["xz"]]
        zs = [p[1] for p in w["xz"]]
        jr, js = [0.0] * len(ids), [0] * len(ids)
        for i, nid in enumerate(ids):
            if arms[nid] < 3:
                continue
            for k2, i2 in at[nid]:
                if k2 == k:
                    continue
                other = kept[k2]
                jr[i] = max(jr[i], other["shape"][4])
                for j in (i2 - 1, i2 + 1):
                    if 0 <= j < len(other["xz"]):
                        js[i] |= side_of(w, i, *other["xz"][j])
        idx = simplify(xs, zs, [r > 0 for r in jr], 0.4)
        kind, lanes, flags, layer, half, style, left, right, look = w["shape"]
        dm = lambda m: min(255, int(round(m * 10)))
        roads.append(struct.pack("<BBBbHHBBBBBBii", kind, lanes, flags, layer, int(round(half * 100)), style,
                                 dm(left[0]), dm(left[1]), dm(right[0]), dm(right[1]), look, 0, len(xs_all), len(idx)))
        for i in idx:
            xs_all.append(xs[i])
            zs_all.append(zs[i])
            junction.append(dm(jr[i]))
            sides.append(js[i])

    blob = b"RDS2" + struct.pack("<ii", len(roads), len(xs_all)) + b"".join(roads)
    blob += struct.pack("<%df" % len(xs_all), *xs_all) + struct.pack("<%df" % len(zs_all), *zs_all) + bytes(junction) + bytes(sides)
    open(OUT, "wb").write(blob)
    length = {}
    for w in kept:
        k = w["shape"][0]
        length[k] = length.get(k, 0) + sum(math.hypot(w["xz"][i + 1][0] - w["xz"][i][0], w["xz"][i + 1][1] - w["xz"][i][1]) for i in range(len(w["xz"]) - 1))
    names = ["motorway", "trunk", "primary", "secondary", "tertiary", "link", "street"]
    print("wrote %s: %d roads, %d points, %.1f MB" % (os.path.relpath(OUT, PROJECT), len(roads), len(xs_all), len(blob) / 1e6))
    print("  " + ", ".join("%s %.0f km" % (names[k], length[k] / 1000) for k in sorted(length)))


if __name__ == "__main__":
    main()
