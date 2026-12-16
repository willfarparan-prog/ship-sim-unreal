"""The real shore of downtown Miami, Brickell and the Miami River, from OpenStreetMap,
for Tools/export/world.mjs to splice into the game's coastline:
Tools/coast/miami-river.json.

    Tools/roads/.venv/bin/python -I Tools/coast/build.py [--cache FILE]

The browser's coastline (its scripts/build-world.mjs) is Natural Earth with a
hand-traced Miami waterfront, good to about 100 m: downtown and Brickell are six
points, with no Miami River at all, the bay shore some 300 m off the real one and
Brickell Key joined to the mainland. This replaces the mainland shore between two
of those hand-traced points (25.742 N, Vizcaya, and 25.825 N, Edgewater) with
OpenStreetMap's: its coastline along Brickell, up both banks of the Miami River
(its natural=water polygon) to the salinity dam at NW 36th Street (the head of
navigation), back down, and along downtown's bayfront; plus Brickell Key as an
island. The river is cut straight across just below the dam.

It also lays the river's dredged channel (the federal project: 15 ft, 4.6 m, from
the mouth to the dam; about 150 ft wide to NW 5th Street, 125 ft to NW 27th
Avenue, 90 ft above) along OpenStreetMap's centreline, from the bay off the mouth.
The widths and the side slopes are estimates; the GEBCO depth grid is 400 m and
has nothing of the river (0 to 1 m).

The map data is (c) OpenStreetMap contributors, Open Database License.
Scanning all of Florida takes some minutes: --cache FILE keeps the box it reads
(and reads it back if the file is there).

miami-river.json (game metres, x east, z south):
  {"credit", "mainland": {"from": [x, z], "to": [x, z], "shore": [[x, z], ...]},
   "islands": [{"name", "pts": [[x, z], ...]}],
   "dredged": [{"name", "half", "depth", "slope", "pts": [[x, z], ...]}]}
  mainland.shore replaces the mainland's points strictly between "from" and
  "to" (two of its own points), running from the one to the other.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PROJECT, "Tools", "roads"))
from extract import project  # noqa: E402  (the game's projection)

PBF = os.path.join(PROJECT, "Tools", "roads", "osm", "florida-latest.osm.pbf")
OUT = os.path.join(HERE, "miami-river.json")
BOX = (25.735, 25.830, -80.270, -80.170)  # S, N, W, E

# The browser's hand-traced points the new shore runs between (lon, lat as in its
# build-world.mjs): every one of its points between them goes.
FROM = (25.742, -80.212)
TO = (25.825, -80.186)

# OpenStreetMap's mainland coastline, south to north (land on the left), split at
# the Miami River's mouth: the river's water polygon goes in between.
COAST_SOUTH = [48594253]
COAST_NORTH = [1301088909, 1301088910, 1301088914, 1301088912, 1301088906, 23867500, 22316688]
RIVER = 10054043            # natural=water, water=river: the Miami River and Miami Canal
BRICKELL_KEY = 23874279     # natural=coastline, a closed way
CENTRELINE = [913873352, 83150142, 83150152, 161883304]  # bay to the dam (river, North Fork, Miami Canal)
DAM = (25.8070, -80.2597)   # the river is cut across here, just below the salinity dam

# The browser's hand-traced PortMiami runs some 200 m further west than the real
# Dodge Island, which with the real downtown shore would leave a 40 m slot where
# the real gap is 250 m: its west end (the points between these two of its own,
# lon, lat) takes OpenStreetMap's, the stretch of this closed way west of WEST_X.
PORT = ((25.7822, -80.179), (25.7735, -80.174))
DODGE_ISLAND = 23874211
WEST_X = -6290.0

SIMPLIFY = 1.5  # m: Douglas-Peucker tolerance for the shore
MIN_GAP = 20.0  # m: slips narrower than this are filled
# The dredged channel, by reach: (up to this longitude, bottom half-width m).
REACHES = [(-80.2066, 22.9), (-80.2397, 19.0), (-180, 13.7)]  # NW 5th St, NW 27th Ave, the dam
DEPTH = 4.6   # m: 15 ft
SLOPE = 8.0   # m of run per m of rise up to the natural bed (an estimate: 2 m or so at the walls)


# --- OpenStreetMap ---------------------------------------------------------------
def read_box(cache):
    if cache and os.path.exists(cache):
        return json.load(open(cache))
    import osmium

    s, n, w, e = BOX
    ways, rels = {}, []

    class H(osmium.SimpleHandler):
        def way(self, way):
            try:
                pts = [(nd.location.lat, nd.location.lon) for nd in way.nodes]
            except osmium.InvalidLocationError:
                return
            if any(s <= a <= n and w <= o <= e for a, o in pts):
                ways[str(way.id)] = {"tags": dict(way.tags), "pts": pts, "nodes": [nd.ref for nd in way.nodes]}

        def relation(self, r):
            if r.id == RIVER:
                rels.append({"id": r.id, "tags": dict(r.tags), "members": [(m.ref, m.role) for m in r.members if m.type == "w"]})

    H().apply_file(PBF, locations=True, idx="flex_mem")
    box = {"ways": ways, "rels": rels}
    if cache:
        json.dump(box, open(cache, "w"))
    return box


def chain(ways, ids):
    """The ways joined end to end, in order: [(node, (lat, lon)), ...]."""
    out = []
    for i in ids:
        w = ways[str(i)]
        part = list(zip(w["nodes"], w["pts"]))
        if out:
            if out[-1][0] != part[0][0]:
                raise SystemExit("way %d does not follow on" % i)
            part = part[1:]
        out += part
    return out


def assemble(ways, ids):
    """The ways (any order and direction) joined into one run; ways missing from the box are skipped."""
    segs = [list(zip(ways[str(i)]["nodes"], ways[str(i)]["pts"])) for i in ids if str(i) in ways]
    runs = []
    while segs:
        cur = segs.pop(0)
        grown = True
        while grown and cur[0][0] != cur[-1][0]:
            grown = False
            for k, s in enumerate(segs):
                if s[0][0] == cur[-1][0]:
                    cur += s[1:]
                elif s[-1][0] == cur[-1][0]:
                    cur += s[::-1][1:]
                elif s[-1][0] == cur[0][0]:
                    cur = s + cur[1:]
                elif s[0][0] == cur[0][0]:
                    cur = s[::-1] + cur[1:]
                else:
                    continue
                segs.pop(k)
                grown = True
                break
        runs.append(cur)
    return max(runs, key=len)


# --- Geometry --------------------------------------------------------------------
def xz(ll):
    x, z = project(ll[0], ll[1])
    return (x, z)


def simplify(pts, tol):
    """Douglas-Peucker, keeping both ends."""
    if len(pts) < 3:
        return list(pts)
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        ax, az = pts[a]
        bx, bz = pts[b]
        dx, dz = bx - ax, bz - az
        L = math.hypot(dx, dz) or 1e-9
        best, k = -1, -1
        for i in range(a + 1, b):
            px, pz = pts[i]
            t = max(0, min(1, ((px - ax) * dx + (pz - az) * dz) / (L * L)))
            d = math.hypot(px - ax - dx * t, pz - az - dz * t)
            if d > best:
                best, k = d, i
        if best > tol:
            keep[k] = True
            stack += [(a, k), (k, b)]
    return [p for p, f in zip(pts, keep) if f]


def cross(ax, az, bx, bz, cx, cz, dx, dz):
    """Where segment a-b crosses segment c-d: (t along a-b, u along c-d) or None."""
    rx, rz, sx, sz = bx - ax, bz - az, dx - cx, dz - cz
    den = rx * sz - rz * sx
    if abs(den) < 1e-12:
        return None
    t = ((cx - ax) * sz - (cz - az) * sx) / den
    u = ((cx - ax) * rz - (cz - az) * rx) / den
    return (t, u) if 0 <= t <= 1 and 0 <= u <= 1 else None


def cut_bank(bank, p, q):
    """The bank (from the mouth upstream) up to where it first crosses the line p-q."""
    for i in range(len(bank) - 1):
        c = cross(*bank[i], *bank[i + 1], *p, *q)
        if c:
            t = c[0]
            (ax, az), (bx, bz) = bank[i], bank[i + 1]
            return bank[: i + 1] + [(ax + (bx - ax) * t, az + (bz - az) * t)]
    raise SystemExit("the cut across the river misses a bank")


def close_slips(pts, gap):
    """Fill the boat slips (and cut off the spits) narrower than gap: where two points
    of the outline a little way apart along it come within gap of each other, the ones
    between go. The game's shore reaches 7 m past the coastline: a narrow slip would
    be all shore mesh, crossed over itself."""
    out = list(pts)
    changed = True
    while changed:
        changed = False
        for i in range(len(out)):
            run = 0.0
            for j in range(i + 2, min(len(out), i + 40)):
                run += math.dist(out[j - 1], out[j])
                if math.dist(out[i], out[j]) < gap and run > 1.6 * math.dist(out[i], out[j]) + 4:
                    del out[i + 1:j]
                    changed = True
                    break
            if changed:
                break
    return out


def area(pts):
    """Shoelace area in x / -z (positive: counter-clockwise seen from above, land on the left)."""
    return sum(x1 * -z2 - x2 * -z1 for (x1, z1), (x2, z2) in zip(pts, pts[1:] + pts[:1])) / 2


def main():
    cache = sys.argv[sys.argv.index("--cache") + 1] if "--cache" in sys.argv else None
    box = read_box(cache)
    ways = box["ways"]

    # The mainland coast either side of the river. OSM's coastline runs on across
    # the mouth; the river's outline shares its last few points there (the line
    # between bay and river). The land turns up each bank where the outline leaves it.
    south = chain(ways, COAST_SOUTH)
    north = chain(ways, COAST_NORTH)
    on_south = {nd: k for k, (nd, _) in enumerate(south)}
    on_north = {nd: k for k, (nd, _) in enumerate(north)}

    # The river's outline: one open run (it goes on past the box, up the canal).
    river = [r for r in box["rels"] if r["id"] == RIVER][0]
    ring = assemble(ways, [m for m, role in river["members"] if role in ("outer", "")])
    ids = [nd for nd, _ in ring]
    i = ids.index(north[0][0])  # where the coastline crosses into the bay at the north side of the mouth
    step = 1 if i + 1 < len(ids) and ids[i + 1] in on_south else -1
    if ids[i + step] not in on_south:
        raise SystemExit("the river's outline does not meet the coastline at the mouth")
    j_s = i
    while ids[j_s + step] in on_south:
        j_s += step
    j_n = i
    while 0 <= j_n - step < len(ids) and ids[j_n - step] in on_north:
        j_n -= step
    south = south[: on_south[ids[j_s]] + 1]
    north = north[on_north[ids[j_n]]:]
    # Each bank from the mouth upstream.
    bank_s = [xz(p) for _, p in (ring[j_s::step] if step > 0 else ring[j_s::-1])]
    bank_n = [xz(p) for _, p in (ring[j_n::-step] if step > 0 else ring[j_n:])]

    # The centreline, bay to dam, and the cut square across it at the dam.
    line = [xz(p) for _, p in assemble(ways, CENTRELINE)]
    if math.dist(line[0], xz(DAM)) < math.dist(line[-1], xz(DAM)):
        line.reverse()
    dam = xz(DAM)
    k = min(range(len(line) - 1), key=lambda i: math.dist(line[i], dam))
    (ax, az), (bx, bz) = line[k], line[k + 1]
    ux, uz = (bx - ax) / math.dist(line[k], line[k + 1]), (bz - az) / math.dist(line[k], line[k + 1])
    p, q = (dam[0] - uz * 150, dam[1] + ux * 150), (dam[0] + uz * 150, dam[1] - ux * 150)
    bank_s = cut_bank(bank_s, p, q)
    bank_n = cut_bank(bank_n, p, q)
    line = line[: k + 1] + [dam]

    # South coast up to the mouth, up the south bank, across, down the north bank, on north.
    pieces = [[xz(p) for _, p in south], bank_s, bank_n[::-1], [xz(p) for _, p in north]]
    shore = []
    for piece in pieces:
        s = simplify(piece, SIMPLIFY)
        shore += s[1:] if shore and math.dist(shore[-1], s[0]) < 0.01 else s
    count = len(shore)
    shore = close_slips(shore, MIN_GAP)
    print("%d points dropped filling slips narrower than %.0f m" % (count - len(shore), MIN_GAP))
    ring_check(shore)

    # PortMiami's west end: the closed way's run west of WEST_X, in its own order
    # (counter-clockwise: north side, the end, south side, as the game's island runs).
    dodge = [xz(p) for p in ways[str(DODGE_ISLAND)]["pts"]][:-1]
    if area(dodge) < 0:
        dodge.reverse()
    k = next(i for i in range(len(dodge)) if dodge[i][0] >= WEST_X and dodge[(i + 1) % len(dodge)][0] < WEST_X)
    west = []
    while dodge[(k + 1) % len(dodge)][0] < WEST_X:
        k = (k + 1) % len(dodge)
        west.append(dodge[k])
    west = simplify(west, 3.0)

    key = [xz(p) for p in ways[str(BRICKELL_KEY)]["pts"]][:-1]
    key = simplify(key + key[:1], SIMPLIFY)[:-1]
    if area(key) < 0:
        key.reverse()

    # The dredged channel, reach by reach (each reach shares its first point with the last).
    lonlat = [project_back(x, z) for x, z in line]
    dredged, start = [], 0
    for (lon_to, half), name in zip(REACHES, ["mouth to NW 5th Street", "NW 5th Street to NW 27th Avenue",
                                               "NW 27th Avenue to the salinity dam"]):
        end = start
        while end + 1 < len(line) and lonlat[end + 1][1] > lon_to:
            end += 1
        end = min(end + 1, len(line) - 1)
        pts = simplify(line[start:end + 1], 3.0)
        dredged.append({"name": "Miami River (%s)" % name, "half": half, "depth": DEPTH, "slope": SLOPE,
                        "pts": [[round(x, 2), round(z, 2)] for x, z in pts]})
        start = end

    r2 = lambda pts: [[round(x, 2), round(z, 2)] for x, z in pts]
    out = {
        "credit": "Shore and river from OpenStreetMap (c) OpenStreetMap contributors, ODbL; Tools/coast/build.py",
        "mainland": {"from": r2([xz(FROM)])[0], "to": r2([xz(TO)])[0], "shore": r2(shore)},
        "islands": [{"name": "Brickell Key", "pts": r2(key)}],
        "reshape": [{"name": "PortMiami", "from": r2([xz(PORT[0])])[0], "to": r2([xz(PORT[1])])[0], "pts": r2(west)}],
        "dredged": dredged,
    }
    json.dump(out, open(OUT, "w"), indent=None, separators=(",", ":"))
    length = sum(math.dist(a, b) for a, b in zip(shore, shore[1:]))
    print("shore: %d points, %.1f km (river cut %.0f m wide at the dam); Brickell Key %d points; channel %d reaches, %.1f km"
          % (len(shore), length / 1000, math.dist(bank_s[-1], bank_n[-1]), len(key), len(dredged),
             sum(math.dist(a, b) for a, b in zip(line, line[1:])) / 1000))
    print("wrote", os.path.relpath(OUT, PROJECT))


def project_back(x, z):
    """(lat, lon) of a game point, near enough to tell the reaches apart (Newton on project)."""
    lat, lon = 25.77, -80.2
    for _ in range(6):
        x0, z0 = project(lat, lon)
        x1, _ = project(lat, lon + 1e-4)
        _, z1 = project(lat + 1e-4, lon)
        lon += (x - x0) / ((x1 - x0) / 1e-4)
        lat += (z - z0) / ((z1 - z0) / 1e-4)
    return lat, lon


def ring_check(pts):
    """No two edges of the new shore cross (it must stay one simple outline)."""
    n = len(pts)
    cell = 100.0
    grid = {}
    for i in range(n - 1):
        (ax, az), (bx, bz) = pts[i], pts[i + 1]
        for cx in range(int(math.floor(min(ax, bx) / cell)), int(math.floor(max(ax, bx) / cell)) + 1):
            for cz in range(int(math.floor(min(az, bz) / cell)), int(math.floor(max(az, bz) / cell)) + 1):
                grid.setdefault((cx, cz), []).append(i)
    bad = set()
    for segs in grid.values():
        for a in segs:
            for b in segs:
                if b <= a + 1:
                    continue
                if cross(*pts[a], *pts[a + 1], *pts[b], *pts[b + 1]):
                    bad.add((a, b))
    if bad:
        raise SystemExit("the shore crosses itself at %s" % sorted(bad)[:5])


if __name__ == "__main__":
    main()
