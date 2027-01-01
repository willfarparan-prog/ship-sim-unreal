"""The real buildings and streets of a few city blocks, from the local
OpenStreetMap extract (Tools/roads/fetch.sh), for a neighbourhood model
(Tools/landmarks/collins_12th.py).

  Tools/roads/.venv/bin/python -I Tools/landmarks/osm_block.py collins_12th

Writes Tools/landmarks/blocks/<name>.json (kept in git), in the game's metres
(x east, z south). Map data (c) OpenStreetMap contributors, Open Database
License.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(os.path.dirname(HERE), "roads"))

import osmium  # noqa: E402

import extract  # noqa: E402  (Tools/roads: the game's projection and road sizes)

# Each block: its corner (game x, z), the frame's +a (north along the avenue) and
# +b (into the lots, west) in game x-z, and the rectangle kept (a0, b0, a1, b1).
BLOCKS = {
    "collins_12th": {"origin": (-1398.81, -2234.78), "a": (0.158704, -0.987326), "b": (-0.987326, -0.158704),
                     "area": (-180.0, -105.0, 190.0, 200.0), "box": (25.778, -80.138, 25.790, -80.126)},
}


class Block(osmium.SimpleHandler):
    def __init__(self, spec):
        super().__init__()
        self.spec = spec
        self.buildings, self.streets = [], []

    def local(self, x, z):
        dx, dz = x - self.spec["origin"][0], z - self.spec["origin"][1]
        return (dx * self.spec["a"][0] + dz * self.spec["a"][1], dx * self.spec["b"][0] + dz * self.spec["b"][1])

    def near(self, pts, margin=0.0):
        a0, b0, a1, b1 = self.spec["area"]
        return any(a0 - margin <= a <= a1 + margin and b0 - margin <= b <= b1 + margin
                   for a, b in (self.local(x, z) for x, z in pts))

    def project(self, nodes):
        south, west, north, east = self.spec["box"]
        ll = [(n.lat, n.lon) for n in nodes]
        if not any(south <= la <= north and west <= lo <= east for la, lo in ll):
            return None
        return [[round(v, 2) for v in extract.project(la, lo)] for la, lo in ll]

    def area(self, a):  # closed ways and multipolygons alike
        t = a.tags
        if "building" not in t and "building:part" not in t:
            return
        for ring in a.outer_rings():
            pts = self.project(ring)
            if not pts:
                continue
            pts = pts[:-1]
            cx, cz = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            if not self.near([(cx, cz)]):
                continue
            keep = ("name", "height", "building:levels", "building", "building:part", "addr:housenumber", "addr:street")
            self.buildings.append({"id": a.orig_id(), "tags": {k: t.get(k) for k in keep if k in t}, "xz": pts})

    def way(self, w):
        kind = w.tags.get("highway")
        if kind not in extract.KINDS and kind != "service":
            return
        try:
            pts = self.project([n.location for n in w.nodes])
        except osmium.InvalidLocationError:
            return
        if not pts or not self.near(pts, 40.0):
            return
        if kind == "service":
            half = sidewalk = 0.0
            half = 2.6  # an alley
        else:
            shaped = extract.shape({"kind": extract.KINDS[kind], "tags": {k: w.tags.get(k) for k in
                                    ("lanes", "oneway", "bridge", "layer", "name", "width", "junction", "sidewalk",
                                     "parking:lane:both", "parking:lane:left", "parking:lane:right", "parking:both",
                                     "parking:left", "parking:right", "dual_carriageway", "embankment") if k in w.tags},
                                    "pts": [(n.ref, n.location.lat, n.location.lon) for n in w.nodes]})
            half = shaped[4]
            sidewalk = max(sum(shaped[6]), sum(shaped[7])) if len(shaped) > 7 else 3.0
        self.streets.append({"name": w.tags.get("name", ""), "kind": kind, "half": round(half, 2),
                             "walk": round(sidewalk, 2), "xz": pts})


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "collins_12th"
    spec = BLOCKS[name]
    handler = Block(spec)
    handler.apply_file(os.path.join(extract.OSM, "florida-latest.osm.pbf"), locations=True, idx="flex_mem")
    out = {"source": "(c) OpenStreetMap contributors, ODbL", "origin": spec["origin"], "a": spec["a"], "b": spec["b"],
           "area": spec["area"], "buildings": sorted(handler.buildings, key=lambda b: b["id"]), "streets": handler.streets}
    os.makedirs(os.path.join(HERE, "blocks"), exist_ok=True)
    path = os.path.join(HERE, "blocks", name + ".json")
    with open(path, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print("%s: %d buildings, %d streets -> %s" % (name, len(out["buildings"]), len(out["streets"]), path))


if __name__ == "__main__":
    main()
