"""Where the rocks go: Content/Data/rocks.bin, from the surveys Tools/rocks/fetch.py
gathers and the OpenStreetMap extracts of Tools/roads/fetch.sh.

    Tools/roads/.venv/bin/python -I Tools/rocks/build.py

The game's coastline (Content/Data/world.json) is a simplified one, often a few
hundred metres off the real shore, so the rocks along it can't stand where the
real ones are: instead each stretch of the game's coast takes the kind of shore
the nearest real shore is (within 250 m), every 10 m along it:
- Florida, Miami up to Boca Raton and the Keys: NOAA's Environmental Sensitivity
  Index (South Florida 2013), which surveyed every shore: riprap (6B, 8C), seawalls
  (1B, 8B; with a riprap toe when both), limestone rock (2A, 8A), shell and coral
  rubble beaches (5), sand (3A, 4), mangroves (10) and flats (7, 9).
- Elsewhere (the Bahamas, Florida north of Boca Raton), OpenStreetMap: near a beach
  sand, near mangroves none, near bare rock or a cliff limestone; any other shore
  of the Bahamas is taken for its usual limestone ironshore (marked as guessed) where
  the water is deeper than 4 m 250 m off (the windward shores); else unknown.
Breakwaters, jetties and groynes stand off the shore, so they go where OpenStreetMap
has them, of rock, or of concrete or concrete armour units ("material").
The sea bed's hard bottom goes where it is mapped: in Florida the Unified Florida
Reef Tract Map (FWC/FWRI) patches of limestone pavement, patch reef, aggregate reef
and spur and groove, ridge, rubble, scattered coral and rock; in the Bahamas the
reefs OpenStreetMap has. Only those the game's depth grid has shallower than 9 m
anywhere are kept (Game/ShipRocks places rocks down to 20 ft, 6.1 m).

rocks.bin ("RCK3", little-endian):
  int32 runs, structures, patches
  int32 coast polygons, then for each: int32 points, float64 sum of its x, of its z
              (the coast the runs were made on: the game drops the runs of any polygon
               world.json has changed since; run this again after Tools/export/world.mjs)
  runs:       int32 coast polygon, edge (its point i to i + 1); float t0, t1 along it; int32 kind
              (1 riprap, 2 limestone rock, 3 rubble beach, 4 seawall, 5 seawall with a riprap toe,
               6 mangroves, 7 sand, 8 flats, 9 limestone rock guessed)
  structures: int32 kind (1 breakwater or jetty, 2 groyne, 3 one mapped as an area), material
              (0 rock, 1 concrete, 2 concrete armour units), points; then x, z floats
  patches:    int32 kind (1 pavement, 2 patch reef, 3 aggregate reef, 4 rubble, 5 scattered coral
              and rock, 6 ridge), rings; each ring int32 points, then x, z floats
"""
import collections
import json
import math
import os
import struct
import sys
import time

import numpy as np
import osmium

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PROJECT, "Tools", "roads"))
sys.path.insert(0, HERE)
import extract  # noqa: E402  (the game's projection and the OSM extracts)
import shp      # noqa: E402

SRC = os.path.join(HERE, "src")
DATA = os.path.join(PROJECT, "Content", "Data")
REACH = 250        # m: how far the real shore may be from the game's
STEP = 10          # m: how often along the game's coast
KEEP_DEPTH = 9.0   # m: patches deeper than this everywhere are left out

RIPRAP, ROCK, RUBBLE, WALL, WALL_TOE, MANGROVE, SAND, FLATS, ROCK_GUESS = range(1, 10)
NAMES = {0: "unknown", RIPRAP: "riprap", ROCK: "limestone rock", RUBBLE: "rubble beach", WALL: "seawall",
         WALL_TOE: "seawall with riprap toe", MANGROVE: "mangroves", SAND: "sand", FLATS: "flats",
         ROCK_GUESS: "limestone rock (guessed)"}


def esi_kind(code):
    """NOAA's ESI code ("8B", or several "10D/8C", most sensitive first) as a kind of shore."""
    parts = [c.strip() for c in code.split("/") if c.strip()]
    if not parts:
        return 0
    riprap = any(c in ("6B", "8C") for c in parts)
    wall = any(c in ("1B", "8B") for c in parts)
    if riprap and wall:
        return WALL_TOE
    if riprap:
        return RIPRAP
    first = parts[0]
    if first in ("1B", "8B"):
        return WALL
    if any(c in ("1A", "2A", "8A") for c in parts):
        return ROCK
    if first in ("5", "6A"):
        return RUBBLE
    if first in ("3A", "3B", "4"):
        return SAND
    if first.startswith("10"):
        return MANGROVE
    if first in ("7", "9A", "9B", "9C"):
        return FLATS
    return 0


class Segments:
    """Line segments by 250 m cell, with a kind each: the nearest one to a point."""
    CELL = 250

    def __init__(self):
        self.cells = collections.defaultdict(list)
        self.segs = []

    def add(self, pts, kind):
        for (ax, az), (bx, bz) in zip(pts, pts[1:]):
            k = len(self.segs)
            self.segs.append((ax, az, bx, bz, kind))
            n = max(1, int(math.hypot(bx - ax, bz - az) / self.CELL) + 1)
            seen = set()
            for j in range(n + 1):
                x, z = ax + (bx - ax) * j / n, az + (bz - az) * j / n
                c = (int(x // self.CELL), int(z // self.CELL))
                if c not in seen:
                    seen.add(c)
                    self.cells[c].append(k)

    def finish(self):
        self.arr = np.asarray(self.segs, float) if self.segs else np.zeros((0, 5))

    def nearest(self, x, z, r):
        cx, cz = int(x // self.CELL), int(z // self.CELL)
        reach = int(math.ceil(r / self.CELL))
        ks = set()
        for i in range(cx - reach, cx + reach + 1):
            for j in range(cz - reach, cz + reach + 1):
                ks.update(self.cells.get((i, j), ()))
        if not ks:
            return None, 1e9
        a = self.arr[list(ks)]
        dx, dz = a[:, 2] - a[:, 0], a[:, 3] - a[:, 1]
        l2 = np.maximum(dx * dx + dz * dz, 1e-9)
        t = np.clip(((x - a[:, 0]) * dx + (z - a[:, 1]) * dz) / l2, 0, 1)
        d = np.hypot(a[:, 0] + dx * t - x, a[:, 1] + dz * t - z)
        i = int(np.argmin(d))
        return (int(a[i, 4]), float(d[i])) if d[i] <= r else (None, float(d[i]))


class Depth:
    """The game's survey grid (Content/Data/bathy.*): depth in metres, bilinear."""

    def __init__(self):
        b = json.load(open(os.path.join(DATA, "bathy.json")))
        self.w, self.h = b["w"], b["h"]
        self.x0, self.z0, self.sx, self.sz = b["minX"], b["minZ"], b["sizeX"], b["sizeZ"]
        self.d = np.fromfile(os.path.join(DATA, "bathy.bin"), np.float32, count=self.w * self.h).reshape(self.h, self.w)

    def __call__(self, x, z):
        x, z = np.asarray(x, float), np.asarray(z, float)
        fx = np.clip((x - self.x0) / self.sx * self.w - 0.5, 0, self.w - 1.001)
        fz = np.clip((z - self.z0) / self.sz * self.h - 0.5, 0, self.h - 1.001)
        i, j = np.floor(fx).astype(int), np.floor(fz).astype(int)
        tx, tz = fx - i, fz - j
        d = self.d
        return (d[j, i] * (1 - tx) + d[j, i + 1] * tx) * (1 - tz) + (d[j + 1, i] * (1 - tx) + d[j + 1, i + 1] * tx) * tz


class OSM(osmium.SimpleHandler):
    """Breakwaters and groynes; beaches, mangroves, bare rock and cliffs (their outlines);
    the Bahamas' reefs (as areas)."""

    def __init__(self, box, reefs):
        super().__init__()
        self.box, self.reefs = box, reefs
        self.structures, self.outlines, self.reef_areas = [], [], []

    def inside(self, pts):
        s, w, n, e = self.box
        return any(s <= la <= n and w <= lo <= e for la, lo in pts)

    def way(self, w):
        t = w.tags
        mm, nat = t.get("man_made"), t.get("natural")
        wanted = mm in ("breakwater", "groyne") or nat in ("beach", "bare_rock", "cliff") or \
            (nat == "wetland" and t.get("wetland") == "mangrove")
        if not wanted:
            return
        try:
            pts = [(nd.location.lat, nd.location.lon) for nd in w.nodes]
        except osmium.InvalidLocationError:
            return
        if len(pts) < 2 or not self.inside(pts):
            return
        if mm in ("breakwater", "groyne"):
            mat = t.get("material", "")
            if mat in ("steel", "metal", "oyster_reef_balls", "shell_bags", "wood"):
                return  # (sheet piling, oyster beds: not rock)
            material = 2 if mat == "concrete_block" else 1 if mat in ("concrete", "reinforced_concrete", "debris") else 0
            closed = w.nodes[0].ref == w.nodes[-1].ref and len(pts) > 3
            kind = 3 if closed and t.get("area") == "yes" else (2 if mm == "groyne" else 1)
            self.structures.append((kind, material, pts))
        else:
            kind = SAND if nat == "beach" else MANGROVE if nat == "wetland" else ROCK
            self.outlines.append((kind, pts))

    def area(self, a):
        if not self.reefs or a.tags.get("natural") != "reef":
            return
        rings = []
        try:
            for outer in a.outer_rings():
                rings.append([(n.lat, n.lon) for n in outer])
                for inner in a.inner_rings(outer):
                    rings.append([(n.lat, n.lon) for n in inner])
        except osmium.InvalidLocationError:
            return
        if rings and self.inside(rings[0]):
            self.reef_areas.append((a.tags.get("reef", ""), rings))


def ring_area(xz):
    a = np.asarray(xz)
    return 0.5 * abs(np.dot(a[:, 0], np.roll(a[:, 1], 1)) - np.dot(a[:, 1], np.roll(a[:, 0], 1)))


def simplify(xz, tol):
    """Douglas-Peucker on a ring or line (the ends kept)."""
    if len(xz) < 4:
        return xz
    keep = extract.simplify([p[0] for p in xz], [p[1] for p in xz], [False] * len(xz), tol)
    return [xz[i] for i in keep]


def main():
    started = time.time()
    world = json.load(open(os.path.join(DATA, "world.json")))
    depth = Depth()

    # --- The real shore's kinds ------------------------------------------------
    esi = Segments()
    covered = set()  # 5 km cells the ESI surveyed
    esi_path = os.path.join(SRC, "esi", "esil")
    if os.path.exists(esi_path + ".shp"):
        n = 0
        for parts, rec in shp.read(esi_path):
            kind = esi_kind(rec.get("ESI", ""))
            for p in parts:
                xz = [extract.project(lat, lon) for lon, lat in p]
                for x, z in xz[::20]:
                    covered.add((int(x // 5000), int(z // 5000)))
                if kind:
                    esi.add(xz, kind)
                    n += 1
        print("ESI: %d shoreline lines" % n)
    else:
        print("ESI: none (see Tools/rocks/fetch.py): Florida's shores from OpenStreetMap only")
    esi.finish()

    osm = Segments()
    structures, reefs = [], []
    for region, box in extract.REGIONS.items():
        path = os.path.join(extract.OSM, region + "-latest.osm.pbf")
        t0 = time.time()
        h = OSM(box, reefs=(region == "bahamas"))
        h.apply_file(path, locations=True, idx="flex_mem")
        for kind, pts in h.outlines:
            osm.add([extract.project(la, lo) for la, lo in pts], kind)
        structures += [(k, m, [extract.project(la, lo) for la, lo in pts]) for k, m, pts in h.structures]
        reefs += [(r, [[extract.project(la, lo) for la, lo in ring] for ring in rings]) for r, rings in h.reef_areas]
        print("%s: %d breakwaters and groynes, %d shore outlines, %d reefs in %.0f s" % (
            region, len(h.structures), len(h.outlines), len(h.reef_areas), time.time() - t0))
    osm.finish()

    # --- The game's coast, a stretch at a time ---------------------------------
    lat_bahamas = extract.REGIONS["bahamas"]
    runs = []
    length = collections.Counter()
    for k, poly in enumerate(world["coast"]):
        p = poly["pts"]
        cut = set(poly.get("cut", []))
        n = len(p) // 2
        for i in range(n):
            if i in cut:
                continue
            ax, az, bx, bz = p[2 * i], p[2 * i + 1], p[2 * ((i + 1) % n)], p[2 * ((i + 1) % n) + 1]
            L = math.hypot(bx - ax, bz - az)
            if L < 1:
                continue
            m = max(1, int(round(L / STEP)))
            kinds = []
            for j in range(m):
                t = (j + 0.5) / m
                x, z = ax + (bx - ax) * t, az + (bz - az) * t
                kind = 0
                if (int(x // 5000), int(z // 5000)) in covered:
                    kind, _ = esi.nearest(x, z, REACH)
                    kind = kind or 0
                if not kind:
                    near, _ = osm.nearest(x, z, 150)
                    if near:
                        kind = near
                    elif x > 40000:  # (east of the Gulf Stream: the Bahamas)
                        # Open water a couple of hundred metres off: the windward shores, worn
                        # into ironshore; the shallow banks' shores (Andros, the Bight) are flats.
                        nx, nz = -(bz - az) / L, (bx - ax) / L
                        off = max(float(depth(x + nx * 250, z + nz * 250)), float(depth(x - nx * 250, z - nz * 250)))
                        kind = ROCK_GUESS if off > 4 else 0  # (0: Game/ShipWorld's own guess, walls in town)
                kinds.append(kind)
            # Smoothed: each sample the kind most of the five round it have.
            smooth = []
            for j in range(m):
                window = collections.Counter(kinds[max(0, j - 2):j + 3])
                best = max(window.items(), key=lambda kv: (kv[1], kv[0] == kinds[j]))[0]
                smooth.append(best)
            j = 0
            while j < m:
                e = j
                while e + 1 < m and smooth[e + 1] == smooth[j]:
                    e += 1
                if smooth[j]:
                    runs.append((k, i, j / m, (e + 1) / m, smooth[j]))
                    length[smooth[j]] += (e + 1 - j) / m * L
                j = e + 1
    for kind, metres in sorted(length.items()):
        print("  %-26s %6.1f km of the game's coast" % (NAMES[kind], metres / 1000))

    # --- Breakwaters and groynes near the game's coast ----------------------------
    coast = Segments()
    for poly in world["coast"]:
        p = poly["pts"]
        xz = [(p[2 * i], p[2 * i + 1]) for i in range(len(p) // 2)]
        coast.add(xz + xz[:1], 1)
    coast.finish()
    kept_structures = []
    for kind, material, xz in structures:
        if any(coast.nearest(x, z, 2000)[0] for x, z in xz[:: max(1, len(xz) // 4)]):
            kept_structures.append((kind, material, simplify(xz, 0.5)))
    print("structures: %d of %d within 2 km of the game's coast (%d concrete, %d armour units)" % (
        len(kept_structures), len(structures), sum(s[1] == 1 for s in kept_structures), sum(s[1] == 2 for s in kept_structures)))

    # --- The hard bottom ------------------------------------------------------
    FWC = {"Pavement": 1, "Individual or Aggregated Patch Reef": 2, "Aggregate Reef": 3, "Reef Rubble": 4,
           "Scattered Coral/Rock in Unconsolidated Sediment": 5, "Ridge": 6}
    patches = []
    total = collections.Counter()
    fwc_dir = os.path.join(SRC, "fwc")
    pages = sorted(f for f in os.listdir(fwc_dir) if f.endswith(".geojson")) if os.path.isdir(fwc_dir) else []
    for f in pages:
        for feat in json.load(open(os.path.join(fwc_dir, f)))["features"]:
            kind = FWC.get((feat.get("properties") or {}).get("ClassLv1"))
            g = feat.get("geometry") or {}
            if not kind or g.get("type") not in ("Polygon", "MultiPolygon"):
                continue
            polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
            for rings_ll in polys:
                rings = [[extract.project(lat, lon) for lon, lat in ring] for ring in rings_ll]
                patches.append((kind, rings))
    for reef, rings in reefs:
        a = ring_area(rings[0])
        kind = 5 if reef in ("rock", "rocks", "stone") else (2 if a < 50000 else 3)
        patches.append((kind, rings))
    kept = []
    for kind, rings in patches:
        outer = np.asarray(rings[0])
        if len(outer) < 4:
            continue
        cx, cz = outer.mean(0)
        sample = np.vstack([outer[:: max(1, len(outer) // 24)], [[cx, cz]]])
        if float(np.min(depth(sample[:, 0], sample[:, 1]))) > KEEP_DEPTH:
            continue
        rings = [simplify([tuple(map(float, q)) for q in r], 2.0) for r in rings]
        rings = [r for r in rings if len(r) >= 4]
        if rings:
            kept.append((kind, rings))
            total[kind] += ring_area(rings[0])
    print("hard bottom: %d of %d patches shallower than %.0f m somewhere (%s)" % (
        len(kept), len(patches), KEEP_DEPTH,
        ", ".join("%s %.1f km2" % (n, total[k] / 1e6) for k, n in
                  ((1, "pavement"), (2, "patch reef"), (3, "aggregate reef"), (4, "rubble"), (5, "scattered"), (6, "ridge")))))

    out = os.path.join(DATA, "rocks.bin")
    with open(out, "wb") as f:
        f.write(b"RCK3" + struct.pack("<iii", len(runs), len(kept_structures), len(kept)))
        f.write(struct.pack("<i", len(world["coast"])))
        for p in world["coast"]:
            q = p["pts"]
            f.write(struct.pack("<idd", len(q) // 2, math.fsum(q[0::2]), math.fsum(q[1::2])))
        for k, i, t0, t1, kind in runs:
            f.write(struct.pack("<iiffi", k, i, t0, t1, kind))
        for kind, material, xz in kept_structures:
            f.write(struct.pack("<iii", kind, material, len(xz)))
            f.write(np.asarray(xz, np.float32).tobytes())
        for kind, rings in kept:
            f.write(struct.pack("<ii", kind, len(rings)))
            for r in rings:
                f.write(struct.pack("<i", len(r)))
                f.write(np.asarray(r, np.float32).tobytes())
    print("%s: %d runs, %d structures, %d patches, %.1f MB in %.0f s" % (
        out, len(runs), len(kept_structures), len(kept), os.path.getsize(out) / 1e6, time.time() - started))


if __name__ == "__main__":
    main()
