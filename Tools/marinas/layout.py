"""Lay out the marinas: Content/Data/marinas.json for Game/ShipMarinas.

    Tools/roads/.venv/bin/python -I Tools/marinas/layout.py

Real marinas round the game's coast (their places from OpenStreetMap, (c)
OpenStreetMap contributors, ODbL) each get a small set of the free Fab models
of assets.json, to suit what the place is (a working harbour, a fishing camp, a
resort): a dock or a float out over the water, a boat or two alongside, a
building or two set back on the land, and props along the waterfront. No model
is used more than MAX_COPIES times in the whole world.

Needs Saved/Marinas/bounds.json, the models' sizes, written by
Tools/unreal/setup.py's "marinas" step (so: gather.py, then that step, then this).

marinas.json:
  {"credit": ..., "models": [{"slug", "mesh", "pivot": [x, y, z] (cm, the
     model's own axes: the middle of its foot), "cull" (m)}],
   "items": [{"m" (model), "x", "z" (sim m, x east, z south), "y" (m: above
     still water, or with "ground", above the ground there), "a" (radians:
     the model's +X points along sim (cos a, sin a)), "s" (scale)}],
   "sites": [{"name", "x", "z" (where its shore is), "out" (radians: toward the water), "theme",
              "dock": [from, length, width] (m off the coastline, straight out; absent if none),
              "deck": its height above the water (absent if nothing can stand on it)}],
   "keepout": [[x, z, hw, hd, angle], ...] (the buildings, kept clear of plants)}
"""
import json
import math
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(TOOLS, "roads"))
sys.path.insert(0, os.path.join(TOOLS, "navaids"))
sys.path.insert(0, HERE)
from extract import PROJECT, project  # noqa: E402
from build import Coast  # noqa: E402  (Tools/navaids/build.py)
import glb  # noqa: E402

OUT = os.path.join(PROJECT, "Content", "Data", "marinas.json")
BOUNDS = os.path.join(PROJECT, "Saved", "Marinas", "bounds.json")
FAB = os.path.join(os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets")), "Fab", "Marinas")
MAX_COPIES = 3
SEEK = 500.0  # m: how far from the marina's middle its shore may be

# The marinas (OSM leisure=marina), and what each is like.
SITES = [
    # Miami and Biscayne Bay
    ("Miami Outboard Club", 25.78212, -80.17227, "works"),
    ("Key Biscayne Yacht Club", 25.69982, -80.16993, "resort"),
    ("Crandon Marina", 25.72582, -80.15600, "fishing"),
    ("Grove Harbour Marina", 25.73015, -80.23437, "resort"),
    # Broward and Palm Beach
    ("Lauderdale Marina", 26.10346, -80.12013, "works"),
    ("Boynton Harbor Marina", 26.52845, -80.05467, "fishing"),
    ("Riviera Beach Marina", 26.77359, -80.05106, "works"),
    # The Keys and the Everglades
    ("Ocean Reef Club Marina", 25.31360, -80.27997, "resort"),
    ("Pilot House Marina", 25.08767, -80.44069, "fishing"),
    ("Snake Creek Marina", 24.95041, -80.59121, "fishing"),
    ("Scouts BSA Florida Sea Base", 24.85133, -80.73777, "camp"),
    ("Flamingo Marina", 25.14337, -80.92275, "camp"),
    # The Bahamas
    ("Bimini Blue Water Marina", 25.72486, -79.29782, "fishing"),
    ("Fisherman's Village", 25.74764, -79.28165, "fishing"),
    ("Blue Marlin Cove", 26.65297, -78.94241, "resort"),
    ("Chub Cay Marina", 25.41110, -77.90464, "resort"),
    ("Marge's Barges & Sea Charters Dock", 26.08152, -77.53628, "camp"),
    ("Stuart Cove's Marina", 25.00096, -77.52421, "works"),
    ("Hope Town Harbour", 26.53821, -76.96150, "fishing"),
]

# What each site gets, by slug: on the water (a dock or float, then boats
# alongside), on the land (buildings, then sheds), and props on the waterfront.
KITS = {
    "Miami Outboard Club": dict(dock="WoodenDeck", boats=["FishingBoat"], land=["WarehouseBuilding", "OldShed"],
                                props=["CratePile", "OilBarrel", "Pallet"]),
    "Key Biscayne Yacht Club": dict(dock="WoodenDeck", boats=["SmallBoat"], land=["BeachRestaurant"],
                                    props=["Umbrella", "DeckChair", "Bench"]),
    "Crandon Marina": dict(dock="WoodenDeck", boats=["WoodenBoat"], land=["ShipBar", "UtilityShed"],
                           props=["PicnicTable", "RopeFence", "MarineLamp"]),
    "Grove Harbour Marina": dict(dock="SeaHouse", boats=[], land=["SmallOldHouse"],
                                 props=["Bench", "Umbrella", "DeckChair"]),
    "Lauderdale Marina": dict(dock=None, boats=["FishingBoat"], land=["WarehouseBuilding", "Containers"],
                              props=["BigCrate", "OilBarrel"]),
    "Boynton Harbor Marina": dict(dock=None, boats=["SmallBoat"], land=["KeepersRow", "GardenShed"],
                                  props=["PicnicTable", "Bench", "RopeFence"]),
    "Riviera Beach Marina": dict(dock=None, boats=[], land=["FogSignalBuilding", "Containers"],
                                 props=["Pallet", "BigCrate"]),
    "Ocean Reef Club Marina": dict(dock="SeaHouse", boats=[], land=["BeachRestaurant"],
                                   props=["Umbrella", "DeckChair", "BeachProps"]),
    "Pilot House Marina": dict(dock=None, boats=["SmallBoat"], land=["ShipBar", "Hut"],
                               props=["PicnicTable", "WoodenBarrel"]),
    "Snake Creek Marina": dict(dock="DockPier", boats=["WoodenBoat"], land=["FishermansHouse"],
                               props=["WoodenBarrel", "CratePile", "MarineLamp"]),
    "Scouts BSA Florida Sea Base": dict(dock="WoodenDeck", boats=[], land=["KeepersRow"],
                                        props=["RopeFence", "BeachProps"]),
    "Flamingo Marina": dict(dock="DockPier", boats=[], land=["Hut", "OldShed"],
                            props=["WoodenBarrel", "Pallet"]),
    "Bimini Blue Water Marina": dict(dock="DockPier", boats=["FishingBoat"], land=["WoodenHouse", "GardenShed"],
                                     props=["CratePile", "OilBarrel"]),
    "Fisherman's Village": dict(dock=None, boats=["WoodenBoat"], land=["FishermansHouse", "UtilityShed"],
                                props=["Bench", "MarineLamp", "BeachProps"]),
    "Blue Marlin Cove": dict(dock="SeaHouse", boats=[], land=["WoodenHouse"], props=["DeckChair"]),
    "Chub Cay Marina": dict(dock=None, boats=[], land=["BeachRestaurant", "SmallOldHouse"],
                            props=["Umbrella", "PicnicTable"]),
    "Marge's Barges & Sea Charters Dock": dict(dock=None, boats=[], land=["FishermansHouse", "ShipBar", "OldShed"],
                                               props=["Pallet"]),
    "Stuart Cove's Marina": dict(dock=None, boats=[], land=["FogSignalBuilding", "WarehouseBuilding", "Containers"],
                                 props=["BigCrate", "OilBarrel"]),
    "Hope Town Harbour": dict(dock=None, boats=[], land=["KeepersRow", "WoodenHouse", "Hut"],
                              props=["CratePile", "WoodenBarrel"]),
}

# Per model: how far off it is still drawn (m), and for boats how deep the hull
# sits (m of the model's height under the water).
CULL = {"dock": 3500, "deck": 1500, "building": 3500, "shed": 1500, "yard": 3000, "boat": 2500, "prop": 500}
CULL_BIG_PROPS = {"BeachProps": 1200}
DRAFT = {"FishingBoat": 0.9, "SmallBoat": 0.2, "WoodenBoat": 0.25}
# Docks on piles: how far below the water their piles' feet go (m).
PILES = {"DockPier": 1.2, "SeaHouse": 1.2}
# How high each dock's deck stands above the water (m), measured off the models, for the
# props that go on it (Game/ShipProps: a ladder, a life ring). The sea house's deck is under its house.
DECK = {"WoodenDeck": 0.2, "DockPier": 2.0}


class Model:
    def __init__(self, a, b):
        self.slug, self.kind = a["slug"], a["kind"]
        self.sink = a.get("sink", 0.0)  # scans standing on a patch of their own ground: that under the sand
        lo, hi = b["min"], b["max"]
        if a.get("trim"):  # stray vertices far off: size it by the rest
            for root, _, files in os.walk(os.path.join(FAB, a["slug"])):
                if b["source"] in files:
                    lo, hi = glb.trimmed_bounds(os.path.join(root, b["source"]))
                    break
        self.pivot = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]
        ex, ey, h = (hi[0] - lo[0]) / 100, (hi[1] - lo[1]) / 100, (hi[2] - lo[2]) / 100
        how, want = a["size"]
        self.scale = want / max(ex, ey) if how == "long" else want / h
        # Sizes as placed (m): along its long side, across it, its height.
        self.long_is_y = ey > ex
        self.length, self.width = max(ex, ey) * self.scale, min(ex, ey) * self.scale
        self.height = h * self.scale

    def angle_for(self, along):
        """The model's +X angle that lays its long side along sim angle `along`."""
        return along - math.pi / 2 if self.long_is_y else along


# The shore's profile as the game draws it (SimCore/Surf.cpp ShoreRows): an
# ordinary shore runs down from the land's 2.5 m to the water about 6.5 m off
# the coastline, a sandy beach about 27.6 m off it.
WATERLINE_PLAIN, WATERLINE_BEACH = 6.5, 27.6


def beach_weight(coast, mx, mz, nx, nz):
    """How much of a sandy beach the game makes of the shore here (World::ClassifyBeaches):
    1 where four of five lines out to sea, fanned over 90 degrees, run 12 km clear of land."""
    if -1700 < mx < 100 and -600 < mz < 0:  # Government Cut's jetties are rock
        return 0.0
    clear_lines = 0
    for a in (-0.8, -0.4, 0.0, 0.4, 0.8):
        rx, rz = nx * math.cos(a) - nz * math.sin(a), nx * math.sin(a) + nz * math.cos(a)
        t, clear = 60.0, True
        while t <= 12000 and clear:
            clear = not coast.land(mx + rx * t, mz + rz * t)
            t += 500
        clear_lines += clear
    return 1.0 if clear_lines >= 4 else (0.5 if clear_lines == 3 else 0.0)


def shore_anchor(coast, x0, z0):
    """A point of the game's shore near (x0, z0) with open water in front and
    land behind, a sheltered one (not a sandy beach) where there is one:
    (x, z, tangent angle, normal angle toward the water, beach weight)."""
    best = None
    r = int(math.ceil(SEEK / coast.CELL))
    cx0, cz0 = int(math.floor(x0 / coast.CELL)), int(math.floor(z0 / coast.CELL))
    for cx in range(cx0 - r, cx0 + r + 1):
        for cz in range(cz0 - r, cz0 + r + 1):
            for k in coast.cells.get((cx, cz), ()):
                ax, az, bx, bz, _ = coast.edges[k]
                dx, dz = bx - ax, bz - az
                length = math.hypot(dx, dz)
                if length < 12:
                    continue
                tx, tz = dx / length, dz / length
                for i in range(int(length // 6)):
                    px, pz = ax + tx * (3 + 6 * i), az + tz * (3 + 6 * i)
                    d = math.hypot(px - x0, pz - z0)
                    if d > SEEK or (best and d >= best[0]):
                        continue
                    for sign in (1, -1):
                        nx, nz = -tz * sign, tx * sign
                        wet = all(not coast.land(px + nx * t, pz + nz * t) for t in (6, 20, 40))
                        dry = all(coast.land(px - nx * t, pz - nz * t) for t in (4, 20, 40))
                        # Straight enough here for a set of buildings along it.
                        side = all(coast.land(px - nx * 10 + tx * s, pz - nz * 10 + tz * s) for s in (-25, 25))
                        if wet and dry and side:
                            w = beach_weight(coast, ax + dx / 2, az + dz / 2, nx, nz)
                            # A beach only if there is no sheltered shore in reach.
                            score = d + 1000 * w
                            if not best or score < best[0]:
                                best = (score, px, pz, math.atan2(tz, tx), math.atan2(nz, nx), w)
    return best[1:] if best else None


def rect(cx, cz, along, half_l, half_w):
    c, s = math.cos(along), math.sin(along)
    return [(cx + c * u - s * v, cz + s * u + c * v) for u, v in ((half_l, half_w), (half_l, -half_w), (-half_l, -half_w), (-half_l, half_w))]


def overlaps(a, b, gap=2.0):
    """Whether two rectangles (cx, cz, along, half length, half width) come within gap metres
    of each other (separating axes)."""
    ra, rb = rect(a[0], a[1], a[2], a[3] + gap / 2, a[4] + gap / 2), rect(b[0], b[1], b[2], b[3] + gap / 2, b[4] + gap / 2)
    for angle in (a[2], a[2] + math.pi / 2, b[2], b[2] + math.pi / 2):
        ux, uz = math.cos(angle), math.sin(angle)
        pa = [x * ux + z * uz for x, z in ra]
        pb = [x * ux + z * uz for x, z in rb]
        if max(pa) < min(pb) or max(pb) < min(pa):
            return False
    return True


def main():
    table = json.load(open(os.path.join(HERE, "assets.json")))
    if not os.path.exists(BOUNDS):
        sys.exit("no %s: run Tools/unreal/setup.py's marinas step first" % BOUNDS)
    bounds = json.load(open(BOUNDS))
    world = json.load(open(os.path.join(PROJECT, "Content", "Data", "world.json")))
    coast = Coast(world)

    models, index = [], {}
    for a in table["assets"]:
        if a.get("skip"):
            continue
        if a["slug"] not in bounds:
            print("not imported: %s" % a["slug"])
            continue
        index[a["slug"]] = len(models)
        models.append(Model(a, bounds[a["slug"]]))

    used = Counter()
    items, sites, keepout, report = [], [], [], []

    def place(slug, x, z, y, a, ground):
        if slug not in index or used[slug] >= MAX_COPIES:
            return False
        m = models[index[slug]]
        items.append({"m": index[slug], "x": round(x, 2), "z": round(z, 2), "y": round(y - m.sink, 2),
                      "a": round(a, 4), "s": round(m.scale, 5), **({"ground": True} if ground else {})})
        used[slug] += 1
        return True

    for name, lat, lon, theme in SITES:
        x0, z0 = project(lat, lon)
        anchor = shore_anchor(coast, x0, z0)
        if not anchor:
            report.append("%s: no straight shore with water in front near it" % name)
            continue
        px, pz, along, out, beach = anchor
        wl = WATERLINE_PLAIN + (WATERLINE_BEACH - WATERLINE_PLAIN) * beach  # where the water starts, off the coastline
        tx, tz, nx, nz = math.cos(along), math.sin(along), math.cos(out), math.sin(out)
        at = lambda s, d: (px + tx * s + nx * d, pz + tz * s + nz * d)  # noqa: E731  (s along the shore, d out to sea)
        kit = KITS[name]
        # (cx, cz, along, half l, half w) of what is down here: the game's own buildings to begin with.
        taken = [(f[0], f[1], f[4], f[2], f[3]) for f in world["footprints"] if math.hypot(f[0] - px, f[1] - pz) < 400]
        made = []

        # On the water: the dock or float straight out from the shore, boats alongside.
        dock_w, dock_l, dock = 0.0, 0.0, None
        if kit["dock"] and kit["dock"] in index and used[kit["dock"]] < MAX_COPIES:
            m = models[index[kit["dock"]]]
            dock_l, dock_w = m.length, m.width
            start = wl - (3 if m.slug in PILES else -0.5)
            x, z = at(0, start + dock_l / 2)
            y = -PILES.get(m.slug, 0.1)
            if place(m.slug, x, z, y, m.angle_for(out), False):
                taken.append((x, z, out, dock_l / 2, dock_w / 2))
                made.append(m.slug)
                dock = [round(start, 2), round(dock_l, 2), round(dock_w, 2)]
            else:
                dock_l = 0.0
        for i, slug in enumerate(kit["boats"]):
            if slug not in index:
                continue
            m = models[index[slug]]
            if dock_l:  # alongside the dock, bow out
                side = 1 if i % 2 == 0 else -1
                x, z = at(side * (dock_w / 2 + m.width / 2 + 1.2), max(start + dock_l * 0.6, wl + m.length / 2 + 3))
                a = m.angle_for(out)
            else:  # moored along the shore
                x, z = at(14 + i * (m.length + 4), wl + m.width / 2 + 3)
                a = m.angle_for(along)
            if coast.land(x, z) or coast.shore_dist(x, z, wl + 10) < wl:
                continue
            if place(slug, x, z, -DRAFT.get(slug, 0.3), a, False):
                made.append(slug)

        # On the land: buildings set back from the water, along the shore either side of the dock.
        slots = [-(dock_w / 2 + 6), dock_w / 2 + 6, -(dock_w / 2 + 34), dock_w / 2 + 34, -(dock_w / 2 + 60), dock_w / 2 + 60]
        k = 0
        for slug in kit["land"]:
            if slug not in index or used[slug] >= MAX_COPIES:
                continue
            m = models[index[slug]]
            done = False
            for s0 in slots[k:] + slots[:k]:
                for back in ((7, 12, 20) if m.length < 40 else (10, 20, 35, 50)):
                    s = s0 - m.length / 2 if s0 < 0 else s0 + m.length / 2
                    x, z = at(s, -(back + m.width / 2))
                    corners = rect(x, z, along, m.length / 2 + 1, m.width / 2 + 1)
                    if not all(coast.land(cx, cz) and coast.shore_dist(cx, cz, 4) >= 3 for cx, cz in corners + [(x, z)]):
                        continue
                    me = (x, z, along, m.length / 2, m.width / 2)
                    if any(overlaps(me, o) for o in taken):
                        continue
                    if place(slug, x, z, -0.05, m.angle_for(along), True):
                        taken.append(me)
                        keepout.append([round(x, 2), round(z, 2), round(m.length / 2 + 1.5, 2), round(m.width / 2 + 1.5, 2), round(along, 4)])
                        made.append(slug)
                        done = True
                    break
                if done:
                    slots.remove(s0)
                    break
            k += 1

        # Props on the waterfront, 2-3 m in from the edge (inside the strip no trees grow in).
        s = dock_w / 2 + 3
        for i, slug in enumerate(kit["props"]):
            if slug not in index:
                continue
            m = models[index[slug]]
            side = -1 if i % 2 else 1
            x, z = at(side * (s + m.length / 2 + 2 * (i // 2)), -2.6 - m.width / 2 * 0.5)
            if not coast.land(x, z):
                continue
            me = (x, z, along, m.length / 2, m.width / 2)
            if any(overlaps(me, o) for o in taken):
                x, z = at(side * (s + 14 + m.length / 2), -2.6)
                me = (x, z, along, m.length / 2, m.width / 2)
                if not coast.land(x, z) or any(overlaps(me, o) for o in taken):
                    continue
            if place(slug, x, z, 0.0, m.angle_for(along + (0.3 * side if m.kind == "prop" else 0)), True):
                taken.append(me)
                made.append(slug)
        site = {"name": name, "x": round(px, 1), "z": round(pz, 1), "out": round(out, 4), "waterline": round(wl, 1), "theme": theme}
        if dock:
            site["dock"] = dock
            if kit["dock"] in DECK:
                site["deck"] = DECK[kit["dock"]]
        sites.append(site)
        report.append("%s (%s%s): %s" % (name, theme, ", beach" if beach else "", ", ".join(made) if made else "nothing fitted"))

    over = [s for s, n in used.items() if n > MAX_COPIES]
    assert not over, over
    doc = {
        "credit": table["credit"] + ": " + "; ".join('"%s" by %s' % (a["title"], a["by"]) for a in table["assets"] if a["slug"] in index)
                  + ". Marina places (c) OpenStreetMap contributors, ODbL.",
        "models": [{"slug": m.slug, "mesh": "/Game/Marinas/%s/SM_%s.SM_%s" % (m.slug, m.slug, m.slug),
                    "pivot": [round(v, 2) for v in m.pivot],
                    "cull": CULL_BIG_PROPS.get(m.slug, CULL[m.kind])} for m in models],
        "items": items,
        "sites": sites,
        "keepout": keepout,
    }
    with open(OUT, "w") as f:
        json.dump(doc, f, separators=(",", ":"))
        f.write("\n")
    for line in report:
        print(line)
    print("%d things at %d marinas; copies of each model: %s" % (len(items), len(sites),
          ", ".join("%s %d" % (s, used[s]) for s in sorted(index))))
    unused = [s for s in index if not used[s]]
    if unused:
        print("not placed anywhere: " + ", ".join(unused))
    print("wrote " + OUT)


if __name__ == "__main__":
    main()
