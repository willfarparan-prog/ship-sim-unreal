"""The real shore round Government Cut, from OpenStreetMap, for Tools/export/world.mjs to
splice into the game's coastline: Tools/coast/government-cut.json.

    Tools/roads/.venv/bin/python -I Tools/coast/government_cut.py [--cache FILE]

The browser's coastline is coarse here. South Beach's ocean shore runs 200 to 370 m
west of the real one from South Pointe to Mid-Beach, and South Pointe ends in a 1.6
km spike of land due east where the real north jetty (a rubble mound, 550 m, laid by
Game/ShipRocks) runs east-south-east. Fisher Island is an octagon about 250 m off.
PortMiami's east part lies 400 to 600 m north of the real Dodge Island. And there is
a 1.8 km rectangle of land, "Government Cut south jetty", where nothing stands (the
real south jetty is another 640 m rubble mound). This takes OpenStreetMap's:

- the mainland (Miami Beach) between two of the browser's points: on the bay side of
  South Beach (by the MacArthur Causeway) round South Pointe and up the ocean beach
  to where the real shore turns away from the browser's at about 25.84 N;
- Fisher Island, PortMiami (Dodge Island) and the Coast Guard base's island whole,
  the last in place of the rectangle (so no island changes its number);
- (OpenStreetMap's coastline runs out along the two jetties and back: those spurs are
  cut off, and the jetties left to Game/ShipRocks' rubble mounds;)
- Terminal Island, the MacArthur Causeway's fill (the browser's PortMiami covered it),
  as a new island after all the others.

The map data is (c) OpenStreetMap contributors, Open Database License.

government-cut.json (game metres, x east, z south):
  {"credit", "mainland": {"from": [x, z], "to": [x, z], "shore": [[x, z], ...]},
   "replace": [{"name", "rename" (or absent), "pts": [[x, z], ...]}],
   "islands": [{"name", "pts": [[x, z], ...]}]}
  mainland.shore replaces the mainland's points strictly between "from" and "to" (two
  of its own); each "replace" is the whole outline of the island of that name.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from build import close_slips, cross, ring_check, simplify, xz  # noqa: E402  (the Miami River's helpers)

PBF = os.path.join(PROJECT, "Tools", "roads", "osm", "florida-latest.osm.pbf")
WORLD = os.path.join(PROJECT, "Content", "Data", "world.json")
OUT = os.path.join(HERE, "government-cut.json")
BOX = (25.745, 25.860, -80.200, -80.110)  # S, N, W, E

# The browser's points the new Miami Beach shore runs between (game x, z): on the bay
# side by the MacArthur Causeway, and on the ocean side at Mid-Beach.
FROM = (-2484, -1259)
TO = (-395, -8564)
SOUTH_BEACH = 590778517   # natural=coastline: the bay side, round South Pointe, up the ocean beach
END_Z = -7300.0           # the real shore is followed this far north, then joins the browser's at TO
FISHER_ISLAND = 33614626  # natural=coastline, closed
DODGE_ISLAND = 23874211   # natural=coastline, closed: PortMiami
COAST_GUARD = 23911890    # natural=coastline, closed: Coast Guard Base Miami Beach's island
JETTIES = [960144936, 960144937]  # man_made=breakwater, from the land out: Government Cut's north and south jetties
TERMINAL_ISLAND = [23867497, 22316822, 587828047]  # natural=coastline: the MacArthur Causeway's fill, east of Watson Island

SIMPLIFY = 2.0  # m
MIN_GAP = 20.0  # m: slips narrower than this are filled (the shore mesh reaches 7 m out)


def read_ways(cache):
    if cache and os.path.exists(cache):
        return json.load(open(cache))
    import osmium

    s, n, w, e = BOX
    want = {SOUTH_BEACH, FISHER_ISLAND, DODGE_ISLAND, COAST_GUARD, *TERMINAL_ISLAND, *JETTIES}
    ways = {}

    class H(osmium.SimpleHandler):
        def way(self, way):
            if way.id not in want:
                return
            try:
                ways[str(way.id)] = [(nd.location.lat, nd.location.lon) for nd in way.nodes]
            except osmium.InvalidLocationError:
                pass

    H().apply_file(PBF, locations=True, idx="flex_mem")
    if cache:
        json.dump(ways, open(cache, "w"))
    return ways


def signed_area(pts):
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) / 2


def off_jetties(pts, jetties):
    """The outline without the jetties: OpenStreetMap's coastline runs out along each
    and back, which the game would draw as a spit of sand; Game/ShipRocks lays them as
    the rubble mounds they are. A point goes if it lies within 25 m of a jetty more
    than 40 m out from where it leaves the land."""
    def gone(p):
        for line in jetties:
            run = 0.0
            for (ax, az), (bx, bz) in zip(line, line[1:]):
                dx, dz = bx - ax, bz - az
                L = math.hypot(dx, dz) or 1e-9
                t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - az) * dz) / (L * L)))
                if math.hypot(ax + dx * t - p[0], az + dz * t - p[1]) < 25 and run + t * L > 40:
                    return True
                run += L
        return False
    return [p for p in pts if not gone(p)]


def ring(ll, like, jetties=()):
    """A closed way as an outline: without the jetties, simplified, slips filled,
    turned the way the game's outline (like) runs."""
    pts = [xz(p) for p in ll]
    if pts[0] == pts[-1]:
        pts = pts[:-1]
    pts = off_jetties(pts, jetties)
    pts = simplify(pts + pts[:1], SIMPLIFY)[:-1]
    pts = close_slips(pts, MIN_GAP)
    if (signed_area(pts) > 0) != (signed_area(like) > 0):
        pts.reverse()
    closed_check(pts)
    return pts


def closed_check(pts):
    """No two edges of a closed outline cross (its first and last meet, as neighbours do)."""
    n = len(pts)
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            if cross(*pts[i], *pts[(i + 1) % n], *pts[j], *pts[(j + 1) % n]):
                raise SystemExit("an outline crosses itself (edges %d and %d)" % (i, j))


def inside(x, z, pts):
    n, c = len(pts), False
    for i in range(n):
        (ax, az), (bx, bz) = pts[i], pts[(i + 1) % n]
        if (az > z) != (bz > z) and x < ax + (z - az) * (bx - ax) / (bz - az):
            c = not c
    return c


def main():
    cache = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--cache=")), None)
    ways = read_ways(cache)
    world = json.load(open(WORLD))
    polys = {p["name"]: [(p["pts"][2 * i], p["pts"][2 * i + 1]) for i in range(len(p["pts"]) // 2)] for p in world["coast"]}
    mainland = next(p for p in world["coast"] if p["region"] == "florida" and len(p["pts"]) > 1000)
    main_pts = [(mainland["pts"][2 * i], mainland["pts"][2 * i + 1]) for i in range(len(mainland["pts"]) // 2)]
    vertex = lambda q: next((i for i, p in enumerate(main_pts) if math.dist(p, q) < 1), -1)
    a, b = vertex(FROM), vertex(TO)
    if a < 0 or b < 0 or b <= a:
        raise SystemExit("the browser's points %s and %s are not on the mainland in order" % (FROM, TO))

    # Miami Beach: the real shore from the point nearest FROM, round South Pointe, north to END_Z.
    beach = [xz(p) for p in ways[str(SOUTH_BEACH)]]
    start = min(range(len(beach)), key=lambda i: math.dist(beach[i], FROM))
    tip = min(range(len(beach)), key=lambda i: math.dist(beach[i], xz((25.7642, -80.1303))))
    end = next(i for i in range(tip, len(beach)) if beach[i][1] < END_Z)
    jetties = [[xz(p) for p in ways[str(j)]] for j in JETTIES]
    shore = close_slips(simplify(off_jetties(beach[start:end + 1], jetties), SIMPLIFY), MIN_GAP)
    ring_check([main_pts[a]] + shore + [main_pts[b]])
    # (No point of it in another island.)
    for name, pts in polys.items():
        if name and any(inside(x, z, pts) for x, z in shore):
            raise SystemExit("the new Miami Beach shore runs into %s" % name)

    replace = []
    for name, way, rename in (("Fisher Island", FISHER_ISLAND, None), ("PortMiami", DODGE_ISLAND, None),
                              ("Government Cut south jetty", COAST_GUARD, "Coast Guard Base Miami Beach")):
        like = polys.get(name) or polys.get(rename)  # (world.json may have this splice in already)
        if not like:
            raise SystemExit("no island %s in the coastline" % name)
        pts = ring(ways[str(way)], like, jetties)
        r = {"name": name, "pts": [[round(x, 2), round(z, 2)] for x, z in pts]}
        if rename:
            r["rename"] = rename
        replace.append(r)
        print("%s: %d points (was %d)%s" % (name, len(pts), len(like), " as " + rename if rename else ""))
    # Terminal Island (the causeway's fill, under the browser's PortMiami before): a new
    # island, after all the others. Its three ways run end to end round it.
    loop = []
    for i in TERMINAL_ISLAND:
        part = ways[str(i)]
        if loop and loop[-1] != part[0]:
            raise SystemExit("Terminal Island's way %d does not follow on" % i)
        loop += part[1:] if loop else part
    terminal = ring(loop, polys["Fisher Island"])
    islands = [{"name": "Terminal Island", "pts": [[round(x, 2), round(z, 2)] for x, z in terminal]}]
    print("Terminal Island: %d points, added" % len(terminal))
    # The new outlines must not touch one another or the new shore.
    outlines = [[tuple(p) for p in r["pts"]] for r in replace + islands] + [[main_pts[a]] + shore + [main_pts[b]]]
    for i, p in enumerate(outlines):
        for q in outlines[i + 1:]:
            for k in range(len(p) - 1):
                for m in range(len(q) - 1):
                    if cross(*p[k], *p[k + 1], *q[m], *q[m + 1]):
                        raise SystemExit("two of the new outlines cross")

    out = {
        "credit": "Shoreline round Government Cut: (c) OpenStreetMap contributors, Open Database License",
        "mainland": {"from": list(main_pts[a]), "to": list(main_pts[b]), "shore": [[round(x, 2), round(z, 2)] for x, z in shore]},
        "replace": replace,
        "islands": islands,
    }
    json.dump(out, open(OUT, "w"), separators=(",", ":"))
    print("Miami Beach: %d of the browser's points between %s and %s replaced by %d; %s" % (
        b - a - 1, FROM, TO, len(shore), OUT))


if __name__ == "__main__":
    main()
