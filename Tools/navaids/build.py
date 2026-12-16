"""Write the aids to navigation of South Florida and the Bahamas to
Content/Data/navaids.json for the game: channel buoys and beacons, daybeacons,
special marks and lighthouses, plus the channel centrelines for the chart.

    Tools/roads/fetch.sh                        # the map extracts and pyosmium
    Tools/roads/.venv/bin/python -I Tools/navaids/build.py

Two sources:
  osm   every aid to navigation in OpenStreetMap in the game area (lat 24.4 to
        27.3, lon -81 to -76): lateral and special buoys and beacons, minor and
        major lights, cardinal marks, daymarks, safe-water buoys, lighthouses.
        The map data is (c) OpenStreetMap contributors, Open Database License.
  mock  stand-in marks laid along the real channels (CHANNELS below, routes
        from memory of the charts, so approximate), every few hundred metres
        either side, staggered, numbered from seaward: US and Bahamian waters
        are IALA-B, red (even) on the right going in, green (odd) on the left.
        A mock mark is left out where a real one of the same colour is near.

Every mark must lie in the game's water (Content/Data/world.json "coast"):
buoys at least BUOY_CLEAR from the shore, beacons BEACON_CLEAR; a mark that
fails is nudged (a mock mark towards its channel, a real one to the nearest
good water) or dropped. Lighthouses stand where they are, land or reef.
Nothing within KEEP_OFF of world.json's own buoys (drawn separately), and no
two marks closer than MIN_GAP.

navaids.json:
  {"credit": ..., "marks": [{"x", "z" (game metres, x east, z south),
    "kind": buoy|beacon|lighthouse, "colour": red|green|yellow|safe|white,
    "lit", "light", "period", "lightColour", "range", "num", "name",
    "src": osm|mock}],
   "channels": [{"name", "half", "pts": [[x, z], ...]}]}
"""
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict

import osmium

HERE = os.path.dirname(os.path.abspath(__file__))
ROADS = os.path.join(os.path.dirname(HERE), "roads")
sys.path.insert(0, ROADS)
from extract import OSM, PROJECT, project  # noqa: E402

OUT = os.path.join(PROJECT, "Content", "Data", "navaids.json")
WORLD = os.path.join(PROJECT, "Content", "Data", "world.json")
CREDIT = "Aids to navigation: (c) OpenStreetMap contributors, ODbL; mock channel marks laid along the real channels"
BOX = (24.4, -81.0, 27.3, -76.0)  # south, west, north, east
BUOY_CLEAR = 15.0  # m: a buoy at least this far from the shore
BEACON_CLEAR = 4.0  # m: a beacon's pile at least this far
NUDGE_OSM = 80.0  # m: the farthest a real mark is moved into water
KEEP_OFF = 250.0  # m: nothing this near world.json's buoys
MIN_GAP = 40.0  # m: between any two marks
SAME_SIDE = 250.0  # m: a mock mark is left out if a real one of its colour is this near
SNAP_LIGHTHOUSE = 1200.0  # m: a land lighthouse this near the game's shore, but in its water, is moved ashore
REEF = ("Fowey Rocks", "Alligator Reef", "Carysfort Reef")  # lighthouses built on the reef, in the water

# --- Channels -------------------------------------------------------------------
# pts: (lat, lon) from seaward (or, for the ICW, north to south: its "inbound"
# runs south along Florida's east coast, red on the mainland side).
# kind: buoy (ship channels, open water) or beacon (piled marks in the bay and
# the ICW). off: marks this far either side of the centreline; step: between
# marks on one side (the two sides staggered by half of it). first: the number
# of the first green (odd) mark; reds start one higher. lit: "all" or "third".
# Confidence in each route (from memory of the NOAA / Bahamas charts) in the
# comment after it.
CHANNELS = [
    # Miami ------------------------------------------------------------------------
    dict(name="Government Cut", region="Miami", game="dredged", half=80, off=95, step=500, kind="buoy",
         first=9, lit="all", same_side=450),  # the game's own dredged channel inside the jetties, x < 300,
    # on to the port along the south side of Dodge and Lummus Island (Fishermans Channel, whose lights OSM
    # has some 200 m south of the game's channel: mock marks of their colour give way within 450 m).
    # The real Main Channel, north of the islands, falls on the game's PortMiami, so it is left out.
    dict(name="Bakers Haulover Inlet", region="Miami", half=25, off=35, step=220, kind="buoy", first=1, lit="third",
         pts=[(25.8995, -80.1140), (25.8998, -80.1190), (25.9000, -80.1230), (25.9010, -80.1265)]),  # high
    dict(name="Biscayne Bay ICW (Haulover to MacArthur)", region="Miami", half=30, off=45, step=800,
         kind="beacon", first=1, lit="third",
         pts=[(25.9060, -80.1290), (25.8980, -80.1300), (25.8880, -80.1390), (25.8740, -80.1500),
              (25.8600, -80.1580), (25.8460, -80.1640), (25.8300, -80.1690), (25.8120, -80.1730),
              (25.7980, -80.1780), (25.7880, -80.1840)]),  # medium: down the middle of north Biscayne Bay
    dict(name="Miami ICW (Brickell to Rickenbacker)", region="Miami", half=30, off=45, step=550,
         kind="beacon", first=1, lit="third",
         pts=[(25.7880, -80.1840), (25.7820, -80.1809), (25.7790, -80.1823), (25.7759, -80.1838),
              (25.7718, -80.1836), (25.7700, -80.1815),
              (25.7650, -80.1810), (25.7600, -80.1850), (25.7560, -80.1900), (25.7490, -80.1980),
              (25.7420, -80.2060)]),  # medium: past Bayfront Park, the Miami River mouth and east of Brickell
    # Key (OpenStreetMap's line to 25.7718 N; the game's shore here is the real one, Tools/coast), under the
    # Powell (Rickenbacker) bridge
    dict(name="Biscayne Bay ICW (Rickenbacker to Featherbed Bank)", region="Miami", half=30, off=45, step=900,
         kind="beacon", first=1, lit="third",
         pts=[(25.7420, -80.2060), (25.7300, -80.2150), (25.7150, -80.2240), (25.6950, -80.2330),
              (25.6650, -80.2420), (25.6300, -80.2500), (25.5950, -80.2560), (25.5600, -80.2600)]),  # medium
    dict(name="Biscayne Bay ICW (Featherbed Bank to Card Sound)", region="Miami", half=30, off=45, step=900,
         kind="beacon", first=1, lit="third",
         pts=[(25.5600, -80.2600), (25.5300, -80.2640), (25.5000, -80.2720), (25.4700, -80.2830),
              (25.4400, -80.2960), (25.4150, -80.3100), (25.3950, -80.3250)]),  # medium-low south of 25.5N
    dict(name="Miami River", region="Miami", half=20, off=28, step=180, kind="beacon", first=1, lit="third",
         pts=[(25.7725, -80.1800), (25.7718, -80.1836), (25.7705, -80.1873)]),  # high: from the ICW north of
    # Brickell Key to the mouth (OpenStreetMap's line); upriver, as on the chart, no marks
    dict(name="Bear Cut", region="Miami", half=25, off=35, step=300, kind="buoy", first=1, lit="third",
         xz=[(-2200, 2950), (-3300, 2860), (-3950, 2920), (-4600, 2780), (-5200, 2600)]),  # the real cut
    # (25.725 N) is on the game's Key Biscayne, whose islands are smaller: laid through the game's gap between
    # Virginia Key and Key Biscayne instead, sea to bay. Crandon Marina's channel (OSM has its daybeacons,
    # 25.721-25.727 N, -80.158) is on the game's land too, so it is left out.
    dict(name="Dinner Key Channel", region="Miami", half=20, off=28, step=300, kind="beacon", first=1,
         lit="third", extend=1500, pts=[(25.7150, -80.2160), (25.7200, -80.2230), (25.7240, -80.2290),
                                       (25.7265, -80.2325)]),  # medium-low
    # (extend: the game's shore lies farther in than the real one here, so the channel runs on to it)
    dict(name="Coconut Grove Channel", region="Miami", half=18, off=25, step=300, kind="beacon", first=1,
         lit="third", extend=1500, pts=[(25.7080, -80.2250), (25.7140, -80.2330), (25.7190, -80.2390),
                                       (25.7215, -80.2425)]),
    # low
    # Broward and Palm Beach ----------------------------------------------------------
    dict(name="Port Everglades Entrance", region="Broward/Palm Beach", half=75, off=90, step=450, kind="buoy",
         first=1, lit="all",
         pts=[(26.0928, -80.0870), (26.0932, -80.0960), (26.0935, -80.1040), (26.0935, -80.1100),
              (26.0930, -80.1160)]),  # high: due west through the jetties to the turning basin
    dict(name="Hillsboro Inlet", region="Broward/Palm Beach", half=20, off=30, step=200, kind="buoy", first=1,
         lit="third", pts=[(26.2550, -80.0730), (26.2565, -80.0775), (26.2575, -80.0810), (26.2585, -80.0850)]),
    # medium-high
    dict(name="Boca Raton Inlet", region="Broward/Palm Beach", half=20, off=30, step=200, kind="buoy", first=1,
         lit="third", pts=[(26.3350, -80.0650), (26.3357, -80.0690), (26.3362, -80.0720), (26.3368, -80.0750)]),
    # high
    dict(name="Lake Worth Inlet", region="Broward/Palm Beach", half=60, off=75, step=400, kind="buoy", first=1,
         lit="all", pts=[(26.7718, -80.0260), (26.7722, -80.0320), (26.7726, -80.0375), (26.7720, -80.0430),
                         (26.7700, -80.0485)]),  # high: through the jetties, south of Peanut Island to the port
    # Bahamas --------------------------------------------------------------------------
    dict(name="Bimini Harbour", region="Bahamas", half=25, off=35, step=400, kind="beacon", first=1, lit="third",
         pts=[(25.6985, -79.3080), (25.7005, -79.2995), (25.7045, -79.2935), (25.7150, -79.2920),
              (25.7260, -79.2945)]),  # medium: in past South Bimini's point, north up the harbour
    dict(name="Freeport Harbour", region="Bahamas", half=60, off=75, step=500, kind="buoy", first=1, lit="all",
         pts=[(26.5000, -78.7795), (26.5090, -78.7790), (26.5150, -78.7782), (26.5215, -78.7765)]),  # high
    dict(name="Bell Channel (Port Lucaya)", region="Bahamas", half=25, off=35, step=350, kind="beacon", first=1,
         lit="third", pts=[(26.4985, -78.6290), (26.5025, -78.6315), (26.5065, -78.6335), (26.5100, -78.6355)]),
    # medium-low
    dict(name="West End (Old Bahama Bay)", region="Bahamas", half=20, off=28, step=250, kind="beacon", first=1,
         lit="third", pts=[(26.7030, -79.0030), (26.7050, -78.9990), (26.7062, -78.9962)]),  # low
    dict(name="Nassau Harbour", region="Bahamas", half=60, off=75, step=600, kind="buoy", first=1, lit="all",
         pts=[(25.0960, -77.3610), (25.0895, -77.3535), (25.0840, -77.3465), (25.0810, -77.3390),
              (25.0795, -77.3290), (25.0785, -77.3180), (25.0775, -77.3060)]),  # medium-high: west entrance
    # past the Paradise Island light, then east along the harbour
    dict(name="Chub Cay", region="Bahamas", half=20, off=28, step=300, kind="beacon", first=1, lit="third",
         pts=[(25.4030, -77.9030), (25.4090, -77.9042), (25.4135, -77.9050)]),  # low
]

# Safe-water (fairway) buoys off the big inlets: (name, lat, lon, light, period)
SAFE = [
    ("Port Everglades Lighted Buoy PE", 26.0925, -80.0790, "Mo(A)", 8.0),
    ("Lake Worth Inlet Lighted Buoy LW", 26.7717, -80.0190, "Mo(A)", 8.0),
]

# Lighthouses: name, lat, lon, light, period, range (None: unlit). Used for the
# ones OSM lacks and to fill in the light where OSM has none.
LIGHTHOUSES = [
    ("Cape Florida Light", 25.6663, -80.1557, "Fl", 6.0, 7),
    ("Fowey Rocks Light", 25.5905, -80.0966, "Fl", 10.0, 15),
    ("Hillsboro Inlet Light", 26.2592, -80.0807, "Fl(2)", 20.0, 28),
    ("Jupiter Inlet Light", 26.9486, -80.0820, "Fl(2)", 30.0, 25),
    ("Alligator Reef Light", 24.8518, -80.6188, "Fl(4)", 60.0, 16),
    ("Carysfort Reef Light", 25.2217, -80.2114, "Fl(3)", 60.0, 15),
    ("Boca Chita Lighthouse", 25.5247, -80.1761, None, None, None),
    ("Great Isaac Light", 26.0282, -79.0888, "Fl", 15.0, 23),
    ("Great Stirrup Cay Light", 25.8235, -77.9008, "Fl(2)", 20.0, 22),
    ("Paradise Island Light", 25.0869, -77.3514, "Fl", 5.0, 13),
    ("Hole-in-the-Wall Light (Abaco)", 25.8617, -77.1839, "Fl", 10.0, 23),
    ("Elbow Reef Light (Hope Town)", 26.5397, -76.9621, "Fl(5)", 15.0, 23),
    ("Gun Cay Light", 25.5740, -79.2965, "Fl", 10.0, 15),
    ("Little Harbour Lighthouse", 26.3303, -76.9953, None, None, None),
]


# --- Geometry --------------------------------------------------------------------
class Coast:
    """The game's land polygons, with a z-band index for inside tests and a
    cell index of the shore edges for distances."""
    BAND = 500.0
    CELL = 1000.0

    def __init__(self, world):
        self.edges = []  # (ax, az, bx, bz, shore?)
        self.bands = defaultdict(list)
        self.cells = defaultdict(list)
        for poly in world["coast"]:
            p = poly["pts"]
            n = len(p) // 2
            cut = set(int(i) for i in poly.get("cut") or [])
            for i in range(n):
                j = (i + 1) % n
                e = (p[2 * i], p[2 * i + 1], p[2 * j], p[2 * j + 1], i not in cut)
                k = len(self.edges)
                self.edges.append(e)
                for b in range(int(math.floor(min(e[1], e[3]) / self.BAND)), int(math.floor(max(e[1], e[3]) / self.BAND)) + 1):
                    self.bands[b].append(k)
                if e[4]:
                    for cx in range(int(math.floor(min(e[0], e[2]) / self.CELL)), int(math.floor(max(e[0], e[2]) / self.CELL)) + 1):
                        for cz in range(int(math.floor(min(e[1], e[3]) / self.CELL)), int(math.floor(max(e[1], e[3]) / self.CELL)) + 1):
                            self.cells[(cx, cz)].append(k)

    def land(self, x, z):
        """Inside any polygon: count crossings of a ray towards +x (even-odd per
        polygon; the polygons don't overlap, so the total's parity will do)."""
        crossings = 0
        for k in self.bands.get(int(math.floor(z / self.BAND)), ()):
            ax, az, bx, bz, _ = self.edges[k]
            if (az > z) != (bz > z):
                if ax + (z - az) * (bx - ax) / (bz - az) > x:
                    crossings += 1
        return crossings % 2 == 1

    def shore_dist(self, x, z, limit=2000.0):
        """Distance to the nearest shore edge, up to limit."""
        best = limit
        r = int(math.ceil(limit / self.CELL))
        cx0, cz0 = int(math.floor(x / self.CELL)), int(math.floor(z / self.CELL))
        seen = set()
        for cx in range(cx0 - r, cx0 + r + 1):
            for cz in range(cz0 - r, cz0 + r + 1):
                for k in self.cells.get((cx, cz), ()):
                    if k in seen:
                        continue
                    seen.add(k)
                    ax, az, bx, bz, _ = self.edges[k]
                    dx, dz = bx - ax, bz - az
                    l2 = dx * dx + dz * dz
                    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / l2))
                    best = min(best, math.hypot(x - ax - t * dx, z - az - t * dz))
        return best

    def nearest_shore(self, x, z, limit):
        """The nearest point of the shore within limit, or None."""
        best = None
        r = int(math.ceil(limit / self.CELL))
        cx0, cz0 = int(math.floor(x / self.CELL)), int(math.floor(z / self.CELL))
        for cx in range(cx0 - r, cx0 + r + 1):
            for cz in range(cz0 - r, cz0 + r + 1):
                for k in self.cells.get((cx, cz), ()):
                    ax, az, bx, bz, _ = self.edges[k]
                    dx, dz = bx - ax, bz - az
                    l2 = dx * dx + dz * dz
                    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / l2))
                    px, pz = ax + t * dx, az + t * dz
                    d = math.hypot(x - px, z - pz)
                    if d <= limit and (best is None or d < best[0]):
                        best = (d, px, pz)
        return best

    def ok(self, x, z, clear):
        return not self.land(x, z) and self.shore_dist(x, z, clear + 1) >= clear


def polyline(pts):
    """Cumulative lengths of a polyline."""
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return s


def at(pts, cum, s):
    """Point and unit direction at distance s along the polyline."""
    for i in range(len(pts) - 1):
        if s <= cum[i + 1] or i == len(pts) - 2:
            a, b = pts[i], pts[i + 1]
            L = cum[i + 1] - cum[i]
            t = 0.0 if L == 0 else (s - cum[i]) / L
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), ((b[0] - a[0]) / L, (b[1] - a[1]) / L)


def turns(pts, cum, min_deg=20.0):
    """Distances along the polyline of its bends sharper than min_deg."""
    out = []
    for i in range(1, len(pts) - 1):
        a = math.atan2(pts[i][1] - pts[i - 1][1], pts[i][0] - pts[i - 1][0])
        b = math.atan2(pts[i + 1][1] - pts[i][1], pts[i + 1][0] - pts[i][0])
        d = abs((b - a + math.pi) % (2 * math.pi) - math.pi)
        if math.degrees(d) > min_deg:
            out.append(cum[i])
    return out


def wet_part(coast, pts, step=20.0):
    """The channel from where it first reaches the game's water to where it
    next runs onto land (the coarse coast closes some real channels)."""
    cum = polyline(pts)
    s, start, end = 0.0, None, cum[-1]
    while s <= cum[-1]:
        (x, z), _ = at(pts, cum, s)
        wet = not coast.land(x, z)
        if start is None and wet:
            start = s
        elif start is not None and not wet:
            end = s - step
            break
        s += step
    if start is None or end - start < 100:
        return []
    out = [at(pts, cum, start)[0]]
    out += [p for p, c in zip(pts, cum) if start < c < end]
    out.append(at(pts, cum, end)[0])
    return out


def region_of(lat, lon):
    if lon > -79.5:
        return "Bahamas"
    if lat > 26.95:
        return "Treasure Coast"
    if lat > 25.95:
        return "Broward/Palm Beach"
    if lat < 25.35:
        return "Florida Keys"
    return "Miami"


# --- OpenStreetMap -------------------------------------------------------------------
AIDS = {"buoy_lateral", "beacon_lateral", "light_minor", "light_major", "beacon_special_purpose",
        "buoy_special_purpose", "beacon_cardinal", "buoy_cardinal", "daymark", "buoy_safe_water",
        "beacon_safe_water", "beacon_isolated_danger", "buoy_isolated_danger", "landmark", "lighthouse"}
COLOURS = {"red": "red", "green": "green", "black": "green", "yellow": "yellow", "white": "white"}


def read_osm():
    found = {}
    s, w, n, e = BOX
    for name in ("florida-latest.osm.pbf", "bahamas-latest.osm.pbf"):
        fp = osmium.FileProcessor(os.path.join(OSM, name)).with_locations("flex_mem").with_filter(
            osmium.filter.KeyFilter("seamark:type", "man_made"))
        for o in fp:
            t = {tag.k: tag.v for tag in o.tags}
            if not (t.get("seamark:type") in AIDS or t.get("man_made") == "lighthouse"):
                continue
            if o.is_node():
                lat, lon = o.location.lat, o.location.lon
            elif o.is_way():
                pts = [(nd.lat, nd.lon) for nd in o.nodes if nd.location.valid()]
                if not pts:
                    continue
                if len(pts) > 2 and pts[0] == pts[-1]:
                    pts = pts[:-1]
                lat, lon = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            else:
                continue
            if s <= lat <= n and w <= lon <= e:
                found[(o.type_str(), o.id)] = (lat, lon, t)
    return list(found.values())


def light_of(t):
    """(character, period, colour, range) of a mark's (first) light, or None."""
    for pre in ("seamark:light:", "seamark:light:1:"):
        char = t.get(pre + "character")
        if char:
            group = t.get(pre + "group", "")
            if group and group != "1" and "(" not in char:
                char = "%s(%s)" % (char, group)
            colour = COLOURS.get(t.get(pre + "colour", "white").split(";")[0], "white")
            try:
                period = float(t.get(pre + "period", ""))
            except ValueError:
                period = {"Q": 1.0, "VQ": 0.5}.get(char)  # quick flashes: once a second
            try:
                rng = int(round(float(t.get(pre + "range", ""))))
            except ValueError:
                rng = None
            return char, period, colour, rng
    return None


NUM = re.compile(r"(?:Light|Daybeacon|Beacon|Buoy)\s+([0-9]+[A-Z]?|[A-Z]{1,2})$", re.I)


def osm_mark(lat, lon, t):
    """A mark from OSM tags, or (None, reason)."""
    typ = t.get("seamark:type", "")
    name = t.get("seamark:name") or t.get("name") or ""
    light = light_of(t)
    if t.get("man_made") == "lighthouse" or typ == "light_major" and t.get("seamark:light:category") != "aero":
        kind, colour = "lighthouse", "white"
    elif typ == "landmark":
        return None, "landmark (not a lighthouse)"
    elif t.get("seamark:light:category") in ("aero", "leading"):
        return None, "aero or leading light"
    elif typ in ("buoy_lateral", "beacon_lateral"):
        kind = "buoy" if typ == "buoy_lateral" else "beacon"
        colour = None
        for key in (typ + ":colour", "seamark:%s:colour" % typ, "seamark:daymark:colour",
                    "seamark:beacon_lateral:colour", "seamark:buoy_lateral:colour"):
            c = t.get(key)
            if c:
                colour = COLOURS.get(c.split(";")[0])
                break
        if colour is None:
            cat = t.get("seamark:%s:category" % typ) or t.get("seamark:beacon_lateral:category") or ""
            colour = {"starboard": "red", "port": "green", "preferred_channel_starboard": "red",
                      "preferred_channel_port": "green"}.get(cat)
        if colour is None and light and light[2] in ("red", "green"):
            colour = light[2]
        if colour is None:
            colour = "?"  # settled from the nearest channel, below
    elif typ in ("buoy_special_purpose", "beacon_special_purpose"):
        kind = "buoy" if typ.startswith("buoy") else "beacon"
        c = (t.get("seamark:%s:colour" % typ) or "yellow").split(";")[0]
        colour = "yellow" if c == "yellow" else "white"
    elif typ in ("buoy_cardinal", "beacon_cardinal", "buoy_isolated_danger", "beacon_isolated_danger"):
        kind = "buoy" if typ.startswith("buoy") else "beacon"
        colour = "yellow" if "cardinal" in typ else "red"
    elif typ in ("buoy_safe_water", "beacon_safe_water"):
        kind, colour = ("buoy" if typ.startswith("buoy") else "beacon"), "safe"
    elif typ == "daymark":
        kind = "beacon"
        colour = COLOURS.get((t.get("seamark:daymark:colour") or "white").split(";")[0], "white")
    elif typ == "light_minor":
        kind = "beacon"
        colour = light[2] if light else "white"
    else:
        return None, "not an aid (%s)" % typ
    m = {"lat": lat, "lon": lon, "kind": kind, "colour": colour, "src": "osm"}
    if light:
        m.update(lit=True, light=light[0], lightColour=light[2])
        if light[1]:
            m["period"] = light[1]
        if light[3]:
            m["range"] = light[3]
    else:
        m["lit"] = False
    if name:
        m["name"] = name
        g = NUM.search(name.strip())
        if g:
            m["num"] = g.group(1)
    return m, None


# --- Building ---------------------------------------------------------------------------
def main():
    world = json.load(open(WORLD))
    coast = Coast(world)
    keep_off = [(b["x"], b["z"]) for b in world["buoys"]]
    report = Counter()
    notes = []

    # Real marks.
    print("reading OpenStreetMap ...")
    osm = []
    for lat, lon, t in read_osm():
        m, why = osm_mark(lat, lon, t)
        if m is None:
            report["osm skipped: " + why] += 1
            continue
        m["x"], m["z"] = project(lat, lon)
        m["region"] = region_of(lat, lon)
        osm.append(m)

    # Lighthouses: merge OSM's (one per light) with the table.
    lights = [m for m in osm if m["kind"] == "lighthouse"]
    osm = [m for m in osm if m["kind"] != "lighthouse"]
    merged = []
    for m in sorted(lights, key=lambda m: -len(m)):  # the best-tagged first
        if any(math.hypot(m["x"] - q["x"], m["z"] - q["z"]) < 200 for q in merged):
            report["osm lighthouse duplicates merged"] += 1
            continue
        merged.append(m)
    for name, lat, lon, char, period, rng in LIGHTHOUSES:
        x, z = project(lat, lon)
        near = [q for q in merged if math.hypot(q["x"] - x, q["z"] - z) < 400]
        if near:
            q = near[0]
            q["name"] = name
            if not q.get("lit") and char:
                q.update(lit=True, light=char, period=period, lightColour="white", range=rng)
            elif q.get("lit") and "range" not in q and rng:
                q["range"] = rng
        else:
            q = {"x": x, "z": z, "lat": lat, "lon": lon, "kind": "lighthouse", "colour": "white", "src": "mock",
                 "name": name, "region": region_of(lat, lon), "lit": bool(char)}
            if char:
                q.update(light=char, period=period, lightColour="white", range=rng)
            merged.append(q)
            notes.append("lighthouse from the table (not in OSM): " + name)
    for q in merged:
        if not q.get("lit"):
            notes.append("lighthouse left unlit (light unknown or inactive): %s (%.4f, %.4f)" % (
                q.get("name", "unnamed"), q["lat"], q["lon"]))

    # Channels in game coordinates.
    channels = []
    for ch in CHANNELS:
        if ch.get("game") == "dredged":
            pts = [tuple(p) for p in world["dredged"][0]["pts"]][::-1]  # seaward first
            # cut at x = 300 (the tutorial's buoys lie east of it)
            out = []
            for a, b in zip(pts, pts[1:]):
                if a[0] > 300 >= b[0]:
                    t = (a[0] - 300) / (a[0] - b[0])
                    out.append((300.0, a[1] + t * (b[1] - a[1])))
                if b[0] <= 300:
                    out.append(b)
            pts = out
        elif "xz" in ch:
            pts = [tuple(map(float, p)) for p in ch["xz"]]
        else:
            pts = [project(lat, lon) for lat, lon in ch["pts"]]
        if ch.get("extend"):
            (ax, az), (bx, bz) = pts[-2], pts[-1]
            L = math.hypot(bx - ax, bz - az)
            pts.append((bx + (bx - ax) / L * ch["extend"], bz + (bz - az) / L * ch["extend"]))
        channels.append((ch, wet_part(coast, pts)))

    # Settle OSM lateral marks without a colour from the nearest channel's side.
    for m in osm:
        if m["colour"] != "?":
            continue
        best = None
        for ch, pts in channels:
            cum = polyline(pts)
            for i in range(len(pts) - 1):
                (ax, az), (bx, bz) = pts[i], pts[i + 1]
                dx, dz = bx - ax, bz - az
                L2 = dx * dx + dz * dz
                if L2 == 0:
                    continue
                t = max(0.0, min(1.0, ((m["x"] - ax) * dx + (m["z"] - az) * dz) / L2))
                px, pz = ax + t * dx, az + t * dz
                d = math.hypot(m["x"] - px, m["z"] - pz)
                if best is None or d < best[0]:
                    side = (m["x"] - px) * (-dz) + (m["z"] - pz) * dx  # > 0: right of the way in
                    best = (d, "red" if side > 0 else "green", ch["name"])
        if best and best[0] < 150:
            m["colour"] = best[1]
            report["osm lateral colour from channel side (%s)" % best[2]] += 1
        else:
            m["colour"] = None

    # Pairs of real marks with no colour and no channel near: a gate across a
    # channel whose line runs between them. Seen in south Biscayne Bay
    # (Homestead Bayfront Park): the channel runs west into the park, red north.
    loose = [m for m in osm if m["colour"] is None]
    for m in loose:
        partner = min((q for q in loose if q is not m), key=lambda q: math.hypot(q["x"] - m["x"], q["z"] - m["z"]), default=None)
        if partner and math.hypot(partner["x"] - m["x"], partner["z"] - m["z"]) < 80:
            # the channel runs across the pair; going in means heading towards the nearer shore
            mx, mz = (m["x"] + partner["x"]) / 2, (m["z"] + partner["z"]) / 2
            gx, gz = partner["x"] - m["x"], partner["z"] - m["z"]
            # the two ways across the gate; going in heads to the nearer land
            ways = [(-gz, gx), (gz, -gx)]
            inward = min(ways, key=lambda w: coast.shore_dist(mx + w[0] / math.hypot(*w) * 300, mz + w[1] / math.hypot(*w) * 300, 3000))
            # m is right of the way in if cross(inward, m - mid) points right (right normal r = (-dz, dx))
            r = (-inward[1], inward[0])
            side = (m["x"] - mx) * r[0] + (m["z"] - mz) * r[1]
            m["colour"] = "red" if side > 0 else "green"
            report["osm lateral colour from its pair (a gate)"] += 1
    for m in osm:
        if m["colour"] is None:
            m["colour"] = "white"
            report["osm lateral of unknown colour, drawn white"] += 1
            notes.append("OSM lateral mark with no colour, category or channel near, drawn white: %s (%.4f, %.4f)" % (
                m["kind"], m["lat"], m["lon"]))

    # Mock marks.
    mock = []
    chan_out = []
    regions = [(m["x"], m["z"], m["region"]) for m in osm + merged]
    for ch, pts in channels:
        if len(pts) < 2:
            notes.append("channel entirely on the game's land, left out: " + ch["name"])
            continue
        chan_out.append({"name": ch["name"], "half": ch["half"], "pts": [[round(x, 1), round(z, 1)] for x, z in pts]})
        regions.append((pts[0][0], pts[0][1], ch["region"]))
        cum = polyline(pts)
        bends = turns(pts, cum)
        step, off = ch["step"], ch["off"]
        for colour, sign, s0, n0 in (("green", -1, 0.25 * step, ch["first"]), ("red", 1, 0.75 * step, ch["first"] + 1)):
            k = 0
            s = s0
            while s <= cum[-1] - 0.1 * step:
                (px, pz), (dx, dz) = at(pts, cum, s)
                nx, nz = -dz * sign, dx * sign  # right normal (-dz, dx) for red, left for green
                num = n0 + 2 * k
                at_turn = any(abs(s - b) < 0.6 * step for b in bends)
                if ch["kind"] == "buoy":
                    lit = ch["lit"] == "all" or at_turn or k % 2 == 0
                else:
                    lit = at_turn or (k + (1 if colour == "red" else 0)) % 3 == 0
                m = {"kind": ch["kind"], "colour": colour, "src": "mock", "num": str(num), "region": ch["region"],
                     "same": ch.get("same_side", SAME_SIDE),
                     "lit": lit, "chan": ch["name"], "px": px, "pz": pz, "nx": nx, "nz": nz, "off": off}
                if lit:
                    m.update(light="Q" if at_turn else "Fl", period=1.0 if at_turn else 4.0, lightColour=colour,
                             range=4 if ch["kind"] == "buoy" else 3)
                m["x"], m["z"] = px + nx * off, pz + nz * off
                mock.append(m)
                k += 1
                s += step
    for name, lat, lon, char, period in SAFE:
        x, z = project(lat, lon)
        mock.append({"x": x, "z": z, "kind": "buoy", "colour": "safe", "src": "mock", "lit": True, "light": char,
                     "period": period, "lightColour": "white", "range": 6, "name": name, "num": name.split()[-1],
                     "region": region_of(lat, lon)})

    # Mock marks stay out of the other channels' fairways (where two cross).
    def seg_dist(x, z, pts):
        best = 1e9
        for (ax, az), (bx, bz) in zip(pts, pts[1:]):
            dx, dz = bx - ax, bz - az
            l2 = dx * dx + dz * dz
            t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / l2))
            best = min(best, math.hypot(x - ax - t * dx, z - az - t * dz))
        return best
    kept = []
    for m in mock:
        if m.get("chan") and any(ch["name"] != m["chan"] and len(pts) > 1 and seg_dist(m["x"], m["z"], pts) < ch["half"] + 10
                                 for ch, pts in channels):
            report["mock left out: in another channel's fairway"] += 1
            continue
        kept.append(m)
    mock = kept

    # Mock marks give way to real ones of the same colour.
    real = defaultdict(list)
    for m in osm:
        real[m["colour"]].append(m)
    kept = []
    for m in mock:
        if any(math.hypot(q["x"] - m["x"], q["z"] - m["z"]) < m.get("same", SAME_SIDE) for q in real[m["colour"]]):
            report["mock left out: a real mark of its colour near"] += 1
            continue
        kept.append(m)
    mock = kept

    # Validation: water, clearance from the shore.
    def place(m):
        clear = BUOY_CLEAR if m["kind"] == "buoy" else BEACON_CLEAR
        if coast.ok(m["x"], m["z"], clear):
            return "ok"
        if m["src"] == "mock" and "px" in m:
            for f in (0.85, 0.7, 0.55, 1.2, 1.4):
                x, z = m["px"] + m["nx"] * m["off"] * f, m["pz"] + m["nz"] * m["off"] * f
                if coast.ok(x, z, clear):
                    m["x"], m["z"] = x, z
                    return "nudged"
            return "dropped"
        # a real mark: the nearest good water within NUDGE_OSM
        for r in range(10, int(NUDGE_OSM) + 1, 10):
            best = None
            for a in range(0, 360, 15):
                x = m["x"] + r * math.cos(math.radians(a))
                z = m["z"] + r * math.sin(math.radians(a))
                if coast.ok(x, z, clear):
                    d = coast.shore_dist(x, z, 200)
                    if best is None or d < best[0]:
                        best = (d, x, z)  # the spot hugging the shore least far out of place
            if best:
                m["x"], m["z"] = best[1], best[2]
                return "nudged"
        return "dropped"

    marks = []
    for m in osm + mock:
        res = place(m)
        report["%s %s: %s" % (m["src"], "buoy" if m["kind"] == "buoy" else "beacon", res)] += 1
        if res == "dropped":
            report["dropped on land / too near the shore (%s, %s)" % (m["src"], m["region"])] += 1
            continue
        if res == "nudged":
            report["nudged (%s, %s)" % (m["src"], m["region"])] += 1
        marks.append(m)
    # Lighthouses stand where they are, on land or reef; one built on land that
    # the coarse coast leaves in the water near its island is moved onto it.
    for q in merged:
        if coast.land(q["x"], q["z"]):
            continue
        name = q.get("name", "unnamed")
        near = None if any(r in name for r in REEF) else coast.nearest_shore(q["x"], q["z"], SNAP_LIGHTHOUSE)
        if near is None and not q.get("lit"):
            report["lighthouse dropped: unlit, would stand in open water"] += 1
            notes.append("lighthouse left out (unlit, and its cay is not in the game's coast): " + name)
            q["drop"] = True
            continue
        if near:
            d, px, pz = near
            ux, uz = (px - q["x"]) / d, (pz - q["z"]) / d
            for extra in range(20, 200, 10):
                if coast.land(px + ux * extra, pz + uz * extra):
                    q["x"], q["z"] = px + ux * extra, pz + uz * extra
                    break
            report["lighthouse moved onto the game's land"] += 1
            notes.append("lighthouse moved %.0f m onto the game's land: %s" % (d + extra, name))
        else:
            report["lighthouse left standing in the game's water"] += 1
            notes.append("lighthouse left in the game's water (%s): %s" % (
                "reef light" if any(r in name for r in REEF) else "%.0f m off the game's shore" % coast.shore_dist(q["x"], q["z"], 9000), name))
    marks = [q for q in merged if not q.get("drop")] + marks

    # Away from world.json's buoys, and apart from each other (lighthouses, then
    # real marks, then mock marks win).
    rank = {"lighthouse": 0}
    marks.sort(key=lambda m: (rank.get(m["kind"], 1), 0 if m["src"] == "osm" else 1))
    final = []
    grid = defaultdict(list)
    for m in marks:
        if any(math.hypot(m["x"] - bx, m["z"] - bz) < KEEP_OFF for bx, bz in keep_off):
            report["dropped: within %d m of world.json's buoys (%s)" % (KEEP_OFF, m["src"])] += 1
            continue
        cx, cz = int(m["x"] // 100), int(m["z"] // 100)
        clash = None
        for i in range(cx - 1, cx + 2):
            for j in range(cz - 1, cz + 2):
                for q in grid[(i, j)]:
                    if math.hypot(q["x"] - m["x"], q["z"] - m["z"]) < MIN_GAP:
                        clash = q
        if clash is not None:
            # a gate of two real marks too close: spread them apart, if the water allows
            d = math.hypot(clash["x"] - m["x"], clash["z"] - m["z"])
            if m["src"] == "osm" and clash["src"] == "osm" and d > 1 and clash["colour"] != m["colour"]:
                ux, uz = (m["x"] - clash["x"]) / d, (m["z"] - clash["z"]) / d
                x, z = clash["x"] + ux * MIN_GAP, clash["z"] + uz * MIN_GAP
                clear = BUOY_CLEAR if m["kind"] == "buoy" else BEACON_CLEAR
                if coast.ok(x, z, clear) and all(math.hypot(q["x"] - x, q["z"] - z) >= MIN_GAP
                                                  for i in range(cx - 1, cx + 2) for j in range(cz - 1, cz + 2) for q in grid[(i, j)]):
                    m["x"], m["z"] = x, z
                    report["nudged apart to %d m (osm gate)" % MIN_GAP] += 1
                    clash = None
            if clash is not None:
                report["dropped: within %d m of another mark (%s)" % (MIN_GAP, m["src"])] += 1
                continue
        final.append(m)
        grid[(int(m["x"] // 100), int(m["z"] // 100))].append(m)

    # Write.
    keys = ("x", "z", "kind", "colour", "lit", "light", "period", "lightColour", "range", "num", "name", "src")
    out_marks = []
    for m in sorted(final, key=lambda m: (m["z"], m["x"])):
        o = {}
        for k in keys:
            if k not in m or m[k] is None:
                continue
            if k in ("light", "period", "lightColour", "range") and not m.get("lit"):
                continue
            v = m[k]
            if k in ("x", "z"):
                v = round(v, 1)
            elif k == "period":
                v = round(float(v), 1)
            o[k] = v
        out_marks.append(o)
    doc = {"credit": CREDIT, "marks": out_marks, "channels": chan_out}
    with open(OUT, "w") as f:
        f.write('{"credit": %s,\n"marks": [\n' % json.dumps(CREDIT))
        f.write(",\n".join(json.dumps(o, separators=(",", ":")) for o in out_marks))
        f.write('\n],\n"channels": [\n')
        f.write(",\n".join(json.dumps(c, separators=(",", ":")) for c in chan_out))
        f.write("\n]}\n")
    json.loads(open(OUT).read())  # still valid

    # Summary.
    print("\nvalidation and merging:")
    for k, v in sorted(report.items()):
        print("  %-70s %5d" % (k, v))
    print("\nmarks by kind / colour / source:")
    for k, v in sorted(Counter((m["kind"], m["colour"], m["src"]) for m in final).items()):
        print("  %-10s %-7s %-5s %5d" % (k[0], k[1], k[2], v))
    print("\nmarks by region:")
    for k, v in sorted(Counter(m["region"] for m in final).items()):
        print("  %-22s %5d" % (k, v))
    print("\nmock marks kept per channel:")
    per = Counter(m.get("chan") for m in final if m.get("chan"))
    for ch, _ in channels:
        print("  %-55s %4d" % (ch["name"], per[ch["name"]]))
    print("\nlit %d of %d" % (sum(1 for m in final if m.get("lit")), len(final)))
    for n in notes:
        print("  note:", n)
    print("\n%d marks, %d channels -> %s (%d bytes)" % (len(out_marks), len(chan_out), OUT, os.path.getsize(OUT)))
    return doc


if __name__ == "__main__":
    main()
