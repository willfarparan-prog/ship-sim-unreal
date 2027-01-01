"""The South Beach lifeguard towers, Miami Beach: 25 of them, from South Pointe to
about 57th Street (the last eight are Mid-Beach), each standing where it really does. The city paints each one by hand,
so no two match: a timber cabin on a stilted deck with a rail, a stair, a flag pole
and a skirt panel under the deck, in its own colours.

Their geometry is modelled in Blender (lifeguard_blender.py, which writes
models/lifeguard_geo/<n>.npz); this holds where they stand and hands each to
build_all(), which writes models/SM_Lifeguard<n>.glb and puts one landmark a tower in
Content/Data/landmarks.json (build.py's one-module-one-landmark does not fit
seventeen).

  blender -b --factory-startup -P Tools/landmarks/lifeguard_blender.py -- --render sheet day night ...
  Tools/roads/.venv/bin/python -I Tools/landmarks/lifeguard.py

Where they stand
  - OpenStreetMap's `emergency=lifeguard` ways (seventeen between South Pointe and 24th
    Street; the footprints are all the same 3.8 m square, so they say where, not what);
  - moved onto the tower itself where Esri World Imagery (nadir, today) shows OSM
    to be off: most are within 3 m; 885 (1st Street) is 17 m, 887 and 897 about 5 and
    11 m, and 912 (21st Street) 37 m, where OSM puts it on empty sand. Positions are read
    from the picture to about 1.5 m;
  - which street each is at: the towers sit at the ends of the numbered streets
    (OSM's street ends: 5th 25.77476, 8th 25.77795, 13th 25.78392 ...), and the ones
    photographed carry their number.
  - facing: the sea, along the OSM footprint's edge (8 deg south of east at the
    south end, 18 deg at 24th Street, where the beach turns).

What each looks like
  - photographed, placed by its number or its geotag: South Pointe's red and white
    lighthouse tower, the lilac one with the zigzag crown (Commons "Lifeguard stand,
    Miami Beach", OSM-tagged to it), 5th Street's white cabin with the navy sailboat
    and "MIAMI BEACH", 6th Street's green and yellow one with the rounded roof, 8th
    Street's green, yellow and orange stripes, 10th Street's round pink one (OSM
    colours it #FFC0CB), 13th Street's stars and stripes;
  - the rest are my guesses from the colour of each roof in the aerial picture, built on
    the same cabin: STYLES in lifeguard_blender.py says which is which.
Estimates: every dimension (a deck 3.6 m square, 1.8 m above the sand, a cabin 2.3 m
high: measured against the people in the photographs), the colours, the flag colours.

The frame: x to the tower's right as it faces the sea, y toward the sea, z up from the
sidewalk level (the sand is 0.15 m below it).
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
GEO_DIR = os.path.join(HERE, "models", "lifeguard_geo")

# (OSM way, street, game x, game z, facing deg (from +x toward +z), style)
# game x east, z south, metres; facing is the direction to the sea.
TOWERS = [
    (567439880, "South Pointe", -1370.3, -310.9, 1.7, "lighthouse"),
    (567439883, "1st St south", -1359.9, -525.3, 7.2, "lilac"),
    (567439885, "1st St", -1350.1, -703.0, 8.4, "peach"),
    (567439887, "2nd St", -1322.6, -946.7, 8.4, "sand"),
    (567439890, "4th St", -1301.7, -1112.6, 8.4, "coral"),
    (567439892, "5th St", -1271.4, -1293.5, 8.4, "sailboat"),
    (567439894, "6th St", -1215.6, -1481.4, 8.4, "green"),
    (567439897, "8th St", -1156.6, -1670.6, 8.4, "stripes"),
    (795003997, "10th St", -1104.1, -1924.0, 8.3, "pink_round"),
    (567439899, "12th St", -1071.8, -2163.2, 8.4, "terracotta"),
    (567439901, "13th St", -1050.6, -2328.5, 8.4, "stars"),
    (567439904, "14th St", -1019.7, -2534.8, 8.6, "white_pink"),
    (567439906, "15th St", -990.0, -2755.1, 8.4, "teal"),
    (567439907, "16th St", -945.3, -3099.1, 14.8, "round_white"),
    (567439910, "17th St", -916.5, -3273.3, 11.2, "flower"),
    (567439912, "21st St", -832.1, -3622.4, 10.5, "blue"),
    (567439914, "24th St", -742.5, -4060.2, 18.4, "tangerine"),
    # north of 24th Street: OSM's points moved onto the stands in the aerial picture. 35th and 41st
    # Street read from their signs in photographs; the others by the order along the beach
    (567439917, "30th St", -491.6, -4703.4, 14.0, "round_orange"),
    (567439919, "35th St", -389.7, -5135.8, 6.0, "navy35"),
    (567256541, "41st St", -346.7, -5552.1, 7.0, "mint41"),
    (567256540, "mid-beach 45th St", -301.9, -5854.2, 7.0, "peach45"),
    (567256539, "mid-beach 48th St", -265.4, -6165.2, 7.0, "ash"),
    (435846893, "Mid-Beach Park", -250.0, -6405.5, 3.0, "magenta"),
    (567256537, "mid-beach 53rd St", -235.4, -6641.4, 7.0, "sage"),
    (567256536, "mid-beach 57th St", -197.4, -6975.2, 7.0, "rose"),
]

# How far below the landmark frame's z = 0 (the sidewalk's outer edge, 2.8 m) the sand is.
# The game's dry beach is 2.62 to 2.72 m (Surf.cpp's ShoreRows), the dune 3.0 to 3.25.
SAND = -0.15

NEON_BRIGHTNESS = 1.0


def name(i):
    return "lifeguard_%02d" % (i + 1)


def title(i):
    return "SM_Lifeguard%02d" % (i + 1)


def lights(i):
    """The towers are dark at night: the city lights none of them. (The cabin's window glass
    shows dark.) A little warm spill, so the cabin reads, is left out on purpose."""
    return []


def build(i):
    """The Blender geometry of tower i as a kit.Mesh."""
    from kit import Mesh
    m = Mesh()
    data = np.load(os.path.join(GEO_DIR, "%02d.npz" % (i + 1)))
    for kind in data.files:
        if not kind.endswith("_P"):
            continue
        k = kind[:-2]
        P, N, C, U = (data[k + s].astype(float) for s in ("_P", "_N", "_C", "_U"))
        m.parts[k] = (list(P), list(N), list(U), list(C))
    m.lights = lights(i)
    return m


def frame(i):
    """The landmark frame of tower i for landmarks.json: origin, x (to its right, facing the
    sea) and y (the sea) as unit vectors in the game's x-z plane."""
    _, _, x, z, face, _ = TOWERS[i]
    f = (math.cos(math.radians(face)), math.sin(math.radians(face)))
    right = (-f[1], f[0])
    return [x, z], [right[0], right[1]], [f[0], f[1]]


def build_all():
    from kit import lin  # noqa: F401  (kit is imported for its sys.path side effects)
    out_dir = os.path.join(HERE, "models")
    data_path = os.path.join(PROJECT, "Content", "Data", "landmarks.json")
    data = json.load(open(data_path)) if os.path.exists(data_path) else {"landmarks": []}
    keep = {d["name"]: d for d in data.get("landmarks", [])}
    for i in range(len(TOWERS)):
        mesh = build(i)
        path = os.path.join(out_dir, title(i) + ".glb")
        tris = mesh.write_glb(path, title(i))
        origin, ax, ay = frame(i)
        keep[name(i)] = {
            "name": name(i), "mesh": "/Game/Landmarks/%s" % title(i),
            "origin": origin, "x": ax, "y": ay, "scale_x": 1.0,
            # a little round the tower: the city's boxes and trees give way, and the footprint
            # keeps plants and props off its deck and stair
            "lot": [-4.5, -4.5, 4.5, 4.5],
            "footprint": [-2.6, -2.6, 2.6, 2.6],
            "neon_brightness": NEON_BRIGHTNESS,
            "lights": mesh.lights,
            "props": [],
        }
        print("%s: %d triangles, %s (OSM %d) -> %s" % (name(i), tris, TOWERS[i][1], TOWERS[i][0], os.path.relpath(path, PROJECT)))
    data["landmarks"] = [keep[k] for k in sorted(keep)]
    with open(data_path, "w") as f:
        json.dump(data, f, indent=1)
    print("wrote", os.path.relpath(data_path, PROJECT))


if __name__ == "__main__":
    build_all()
