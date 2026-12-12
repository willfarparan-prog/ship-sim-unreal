"""Write the paved ground of South Florida and the Bahamas (OpenStreetMap) to
Content/Data/paved.bin for the game (Source/ShipSim/SimCore/Roads, PavedSet):
the surface parking lots near the coast, the ports' yards (PortMiami's whole
island is one) and airport aprons, and the concrete piers out over the water.

    Tools/roads/fetch.sh                        # the map extracts and pyosmium
    Tools/roads/.venv/bin/python -I Tools/roads/paved.py

The map data is (c) OpenStreetMap contributors, Open Database License.

paved.bin, little-endian:
    char[4] "PAV1"; int32 areas, points, indices
    areas:   uint8 kind, 0, 0, 0; float32 axis (radians from sim x towards z:
             the way the lot's longest side runs); int32 first index, index
             count (triangles), first ring point, ring point count (the outline,
             one ring, for the piers' edges)                   (24 bytes each)
    points:  float32 x[points]; float32 z[points] (sim metres, as roads.bin)
    indices: int32[indices], three a triangle
kind: 0 parking lot (asphalt), 1 parking lot (concrete), 2 port yard or apron
(concrete), 3 pier (concrete).
Lots and yards are cut in triangles of 30 m at most, so the game can leave out
what falls in its (coarser) sea.
"""
import math
import os
import struct
import sys
import time

import mapbox_earcut
import numpy as np
import osmium

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from extract import OSM, PROJECT, REGIONS, STREET_BAND, Coast, project  # noqa: E402

OUT = os.path.join(PROJECT, "Content", "Data", "paved.bin")
UNPAVED = {"grass", "gravel", "unpaved", "dirt", "sand", "ground", "compacted", "fine_gravel", "grass_paver",
           "earth", "pebblestone", "shells", "mud", "woodchips", "rock"}
NOT_SURFACE = {"street_side", "lane", "underground", "multi-storey", "rooftop", "garage_boxes", "carports", "sheds"}
LONGEST = 30.0  # m: the longest side of a triangle of a lot or yard
MIN_AREA = 250.0  # m^2: smaller lots are left out


def is_port(tags):
    return tags.get("landuse") == "port" or (tags.get("landuse") == "industrial" and tags.get("industrial") == "port")


def kind_of(tags):
    surface = tags.get("surface", "")
    if tags.get("amenity") == "parking":
        if tags.get("parking", "surface") in NOT_SURFACE or surface in UNPAVED or tags.get("access") == "no":
            return None
        return 1 if surface == "concrete" else 0
    if tags.get("landuse") == "port" or (tags.get("landuse") == "industrial" and tags.get("industrial") == "port"):
        return 2
    if tags.get("aeroway") == "apron" and surface not in UNPAVED:
        return 2
    if tags.get("man_made") == "pier" and surface not in ("wood", "metal", "grass", "sand"):
        return 3
    return None


class Areas(osmium.SimpleHandler):
    def __init__(self, box):
        super().__init__()
        self.box = box
        self.areas = {}

    def area(self, a):
        kind = kind_of(a.tags)
        if kind is None:
            return
        s, w, n, e = self.box
        try:
            polys = []
            for outer in a.outer_rings():
                ring = [(nd.lat, nd.lon) for nd in outer]
                holes = [[(nd.lat, nd.lon) for nd in inner] for inner in a.inner_rings(outer)]
                polys.append((ring, holes))
        except osmium.InvalidLocationError:
            return
        if not polys or not any(s <= la <= n and w <= lo <= e for la, lo in polys[0][0]):
            return
        self.areas[(a.from_way(), a.orig_id())] = (kind, is_port(a.tags), polys)


def ring_area(xz):
    return 0.5 * sum(xz[i][0] * xz[(i + 1) % len(xz)][1] - xz[(i + 1) % len(xz)][0] * xz[i][1] for i in range(len(xz)))


def subdivide(pts, tris, longest):
    """Split each triangle's longest side until none is longer than 'longest'
    (midpoints shared, so neighbours stay joined)."""
    mid = {}

    def midpoint(a, b):
        key = (min(a, b), max(a, b))
        if key not in mid:
            mid[key] = len(pts)
            pts.append(((pts[a][0] + pts[b][0]) / 2, (pts[a][1] + pts[b][1]) / 2))
        return mid[key]

    out, stack = [], list(tris)
    while stack:
        a, b, c = stack.pop()
        sides = [(math.dist(pts[a], pts[b]), a, b, c), (math.dist(pts[b], pts[c]), b, c, a), (math.dist(pts[c], pts[a]), c, a, b)]
        length, p, q, r = max(sides)
        if length <= longest:
            out.append((a, b, c))
            continue
        m = midpoint(p, q)
        stack += [(p, m, r), (m, q, r)]
    return out


def main():
    started = time.time()
    found = {}
    for region, box in REGIONS.items():
        path = os.path.join(OSM, region + "-latest.osm.pbf")
        if not os.path.exists(path):
            sys.exit("missing %s: run Tools/roads/fetch.sh" % path)
        handler = Areas(box)
        handler.apply_file(path, locations=True, idx="flex_mem")
        found.update(handler.areas)
        print("%s: %d areas in %.0f s" % (region, len(handler.areas), time.time() - started))
    coast = Coast()

    areas, xs, zs, index = [], [], [], []
    counts, sizes = [0] * 4, [0.0] * 4
    for kind, port, polys in found.values():
        for ring, holes in polys:
            xz = [project(la, lo) for la, lo in ring]
            if len(xz) > 1 and xz[0] == xz[-1]:
                xz = xz[:-1]
            if len(xz) < 3:
                continue
            size = abs(ring_area(xz))
            if kind <= 1 and size < MIN_AREA:
                continue
            # Lots and aprons only near the coast, where they can be seen from the
            # water (a port and the piers are on it anyway).
            if kind in (0, 1) or (kind == 2 and not port):
                step = max(1, len(xz) // 8)
                if not any(coast.near(x, z, STREET_BAND) for x, z in xz[::step]):
                    continue
            hole_xz = []
            for h in holes:
                hx = [project(la, lo) for la, lo in h]
                if len(hx) > 1 and hx[0] == hx[-1]:
                    hx = hx[:-1]
                if len(hx) >= 3:
                    hole_xz.append(hx)
            flat = xz + [p for h in hole_xz for p in h]
            ends = np.cumsum([len(xz)] + [len(h) for h in hole_xz]).astype(np.uint32)
            tri = mapbox_earcut.triangulate_float64(np.array(flat, dtype=np.float64), ends)
            tris = [tuple(int(v) for v in tri[i:i + 3]) for i in range(0, len(tri), 3)]
            if not tris:
                continue
            pts = list(flat)
            if kind != 3:
                tris = subdivide(pts, tris, LONGEST)
            # The way the longest side of the outline runs.
            best, axis = -1, 0.0
            for i in range(len(xz)):
                (ax, az), (bx, bz) = xz[i], xz[(i + 1) % len(xz)]
                if math.hypot(bx - ax, bz - az) > best:
                    best, axis = math.hypot(bx - ax, bz - az), math.atan2(bz - az, bx - ax)
            base = len(xs)
            ring_first = base  # the outline is the first len(xz) points
            xs += [p[0] for p in pts]
            zs += [p[1] for p in pts]
            first = len(index)
            for t in tris:
                index += [base + t[0], base + t[1], base + t[2]]
            areas.append(struct.pack("<BBBBfiiii", kind, 0, 0, 0, axis, first, len(index) - first, ring_first, len(xz)))
            counts[kind] += 1
            sizes[kind] += size

    blob = b"PAV1" + struct.pack("<iii", len(areas), len(xs), len(index)) + b"".join(areas)
    blob += struct.pack("<%df" % len(xs), *xs) + struct.pack("<%df" % len(zs), *zs) + struct.pack("<%di" % len(index), *index)
    open(OUT, "wb").write(blob)
    names = ["asphalt lots", "concrete lots", "yards and aprons", "piers"]
    print("wrote %s: %d areas, %d triangles, %.1f MB in %.0f s" % (os.path.relpath(OUT, PROJECT), len(areas), len(index) // 3, len(blob) / 1e6, time.time() - started))
    print("  " + ", ".join("%d %s (%.2f km2)" % (counts[k], names[k], sizes[k] / 1e6) for k in range(4)))


if __name__ == "__main__":
    main()
