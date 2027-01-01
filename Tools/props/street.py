"""Where the street lights, power poles, traffic signals and bus stops really
stand (OpenStreetMap), for Game/ShipProps: Content/Data/street.bin.

    Tools/roads/fetch.sh                        # the map extracts and pyosmium
    Tools/roads/.venv/bin/python -I Tools/props/street.py

Kept: what lies within 3 km of the game's coast (as the streets are). Every
node of a minor power line (the wooden distribution poles along Miami's streets
and back lots) is a pole even where it is not tagged as one; on the big lines
only the nodes tagged power=pole are (their steel towers are left out). A span
is two poles next to each other along a line, for the wires.

The map data is (c) OpenStreetMap contributors, Open Database License.

street.bin, little-endian:
    char[4] "STR1"; int32 points, spans
    points: uint8 kind, shelter, 0, 0; float32 x, z (sim metres: x east, z south)
    spans:  int32 a, b (points)
kind: 1 street light, 2 power pole, 3 traffic signals, 4 bus stop; shelter (a bus
stop's): 1 mapped as having one, 2 as having none, 0 not said.
"""
import math
import os
import struct
import sys
import time

import osmium

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PROJECT, "Tools", "roads"))
from extract import OSM, REGIONS, Coast, STREET_BAND, project  # noqa: E402

OUT = os.path.join(PROJECT, "Content", "Data", "street.bin")
LAMP, POLE, SIGNALS, BUS = 1, 2, 3, 4
SPAN_MAX = 120  # m: a longer gap along a line is not one span (a crossing of the water, a missing pole)


class Street(osmium.SimpleHandler):
    def __init__(self, box):
        super().__init__()
        self.box = box
        self.nodes = {}  # id: (kind, lat, lon, shelter)
        self.lines = []  # [(id, lat, lon, tagged pole)], minor

    def inside(self, lat, lon):
        s, w, n, e = self.box
        return s <= lat <= n and w <= lon <= e

    def node(self, n):
        t = n.tags
        if not t:
            return
        kind = (LAMP if t.get("highway") == "street_lamp" else SIGNALS if t.get("highway") == "traffic_signals"
                else BUS if t.get("highway") == "bus_stop" else POLE if t.get("power") == "pole" else 0)
        if kind and n.location.valid() and self.inside(n.location.lat, n.location.lon):
            shelter = {"yes": 1, "no": 2}.get(t.get("shelter", ""), 0) if kind == BUS else 0
            self.nodes[n.id] = (kind, n.location.lat, n.location.lon, shelter)

    def way(self, w):
        power = w.tags.get("power")
        if power not in ("minor_line", "line"):
            return
        try:
            pts = [(nd.ref, nd.location.lat, nd.location.lon) for nd in w.nodes]
        except osmium.InvalidLocationError:
            return
        if any(self.inside(la, lo) for _, la, lo in pts):
            self.lines.append((power == "minor_line", pts))


def main():
    coast = Coast()
    points, index, spans = [], {}, set()

    def keep(nid, kind, lat, lon, shelter=0):
        if nid in index:
            return index[nid]
        x, z = project(lat, lon)
        if not coast.near(x, z, STREET_BAND):
            return None
        index[nid] = len(points)
        points.append((kind, x, z, shelter))
        return index[nid]

    for region in REGIONS:
        path = os.path.join(OSM, region + "-latest.osm.pbf")
        if not os.path.exists(path):
            sys.exit("missing %s: run Tools/roads/fetch.sh" % path)
        started = time.time()
        h = Street(REGIONS[region])
        h.apply_file(path, locations=True, idx="flex_mem")
        for nid, (kind, lat, lon, shelter) in h.nodes.items():
            keep(nid, kind, lat, lon, shelter)
        for minor, pts in h.lines:
            # The line's poles in order: every node of a minor line, the tagged ones of a big one.
            chain = [keep(nid, POLE, la, lo) if minor or h.nodes.get(nid, (0,))[0] == POLE else None for nid, la, lo in pts]
            last = None
            for i in chain:
                if i is None:
                    last = None  # a tower, or outside: the wires stop
                    continue
                if last is not None and last != i:
                    (_, ax, az, _), (_, bx, bz, _) = points[last], points[i]
                    if math.hypot(ax - bx, az - bz) <= SPAN_MAX:
                        spans.add((min(last, i), max(last, i)))
                last = i
        print("%s: %d lights, poles, signals and stops so far, %d spans, in %.0f s"
              % (region, len(points), len(spans), time.time() - started))

    with open(OUT, "wb") as f:
        f.write(b"STR1" + struct.pack("<ii", len(points), len(spans)))
        for kind, x, z, shelter in points:
            f.write(struct.pack("<BB2xff", kind, shelter, x, z))
        for a, b in sorted(spans):
            f.write(struct.pack("<ii", a, b))
    count = {k: sum(1 for p in points if p[0] == k) for k in (LAMP, POLE, SIGNALS, BUS)}
    print("%s: %d street lights, %d power poles (%d spans), %d traffic signals, %d bus stops, %.1f MB"
          % (OUT, count[LAMP], count[POLE], len(spans), count[SIGNALS], count[BUS], os.path.getsize(OUT) / 1e6))


if __name__ == "__main__":
    main()
