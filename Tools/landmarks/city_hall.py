"""Miami Beach City Hall, 1700 Convention Center Drive, Miami Beach, as it is today:
the four-storey white-concrete Brutalist-modern civic building of 1977 (the city
credits William Lane), whose upper floors step out in deep cantilevered tiers
over a recessed ground floor, with a curved drum at its north-east corner, a
sail-and-waves roundel on the entrance wall and a glass-gridded circular skylight
in the roof, behind a grassy berm and a herringbone-paved forecourt.

Its geometry is modelled in Blender (city_hall_blender.py, which writes
models/city_hall_geo.npz); this holds its dimensions, place and lights, and
hands the mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/city_hall_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py city_hall

Sources
  - footprint: OpenStreetMap way 296949744 (Bing-traced, amenity=townhall, building=office,
    no height): a rectangle 63.1 m (along Convention Center Drive) by 54.1 m with the
    north-east corner swept round in a quarter ellipse (11 m by 16.4 m) and a 3.9 m step
    in the north wall; taken here as the roof's (fascia's) outline;
  - the front, the corner and the entrance: Google Street View of August 2026 from
    Convention Center Drive (panoramas zeRUc3DsahB78TZHWsR8sQ at 1710, m4eipHrVH4_w9G7Z4vfyCg
    at 1718, Ty1ZSZkp-9opR6Knpno9SQ and gN40cDXZFigqoGH55P1c9A at 1700, 18GTaSmrix_qP2LjTwGqCQ
    at 1718), nine shots at tilts from level to 18 degrees up and fields of view of 75 and
    100 degrees, each pixel taken as a ray from the camera (fov = the URL's vertical fov,
    camera 2.5 m up) and two views of every corner triangulated (fascia top 15.07 m,
    bottom 14.2 m, the L4 floor slab's edge 11.3 to 12.35 m, the L3 windows 8.8 to 10.5 m,
    the L2 windows 4.95 to 6.5 m, the entrance's ceiling 11.3 m; residual between the two
    views 0.0 to 0.3 m); the bays' pitch 7.55 m (piers every 7.55 m from 4.6 m);
  - the sailboat roundel, the planter with its lettering, the pavers, the mural on the
    drum: the same photographs; today's colours (white-painted concrete, dark bronze-tinted
    glass, grey-pink concrete pavers, ficus hedges, royal and bismarck palms): those too;
  - the circular skylight, the penthouse boxes on the roof: Google Maps satellite imagery.
Estimates: the overhangs' depths (fascia 0, floor slab 0.65, top windows 1.35, walls 3.7
m in from the roof edge: 3 to 4 m, good to about 1 m; the roof edge itself may lie up to 3
m east of OSM's outline, so the building is set 1 m south and 3 m east of it), the south,
west and north faces (copied from the east face's bays; only the south face's first bays
and the north-east drum were seen), the portico's depth and its balconies, the ground
floor behind the berm, the roof's equipment and skylight size, the lawn berm's profile
(its crest 3 m up), the planting, the mural's drawing, everything inside.

The frame: x along the front from its south end (to the right as one faces it from
Convention Center Drive), y into the lot (west), z up from the sidewalk (metres); the
roof's fascia is the plane y = 0, its south end x = 0.
"""
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "city_hall_geo.npz")

# --- Plan (m): the fascia's outline ----------------------------------------------------
W = 48.22                 # the straight front, its south end to where the drum starts
D = 54.07                 # east face to west face
NX = 63.06                # the length of the building along the front (south face to north face)
CORNER = (48.22, 16.4)    # the north-east quarter ellipse's centre (x, y)
CORNER_A, CORNER_B = 11.0, 16.4        # its semi-axes along x and y
JOG = 3.88                # the north wall steps out by this where the drum ends (OSM)

# --- Tiers: how far each is inside the fascia's outline (m) -------------------------------
SLAB_IN = 0.65            # the L4 floor slab's edge
TOPWIN_IN = 1.35          # the top row of windows
WALL_IN = 3.7             # the walls of floors 2 and 3
BAND_IN = 3.3             # the spandrel beams, a little proud of the windows' wall
WIN_IN = 4.1              # the windows' glass
GROUND_IN = 7.0           # the ground floor's wall behind the berm

# --- Heights above the sidewalk (m) -----------------------------------------------------------
G0 = 0.35                 # ground floor's floor
L2_SILL, L2_HEAD = 4.95, 6.5
L3_SILL, L3_HEAD = 8.8, 10.5
SOFFIT = 11.3             # the underside of the L4 floor slab
SLAB_TOP = 12.36
L4_SILL, L4_HEAD = 12.5, 13.75
FASCIA = (13.95, 15.1)
ROOF = 14.2               # the roof's surface inside the fascia
BERM_TOP = 3.0            # the lawn's crest at the wall

# --- Bays ------------------------------------------------------------------------------------
PITCH = 7.55              # between pier centres
PIER0 = 4.6               # the first pier's centre along the east front
PIER_W = 0.65

# --- The entrance (x along the front) --------------------------------------------------------------
SAIL_WALL = (26.8, 33.0)  # the wall with the sailboat roundel
SAIL_C = (29.2, 6.45)     # the roundel's centre (x, z)
SAIL_R = 2.05
COL_BIG = (33.1, 34.3)    # the big square column
PORTICO = (33.0, 46.0)    # the open entrance, x from..to
PORTICO_BACK = 11.5       # its glazed back wall, inset from the fascia
SKYLIGHT = (41.1, 20.0, 10.2)    # x, y, radius

# --- Colours (sRGB) ----------------------------------------------------------------------------
WARM = (255, 196, 140)
FLOOD = (255, 226, 178)
COOL = (214, 224, 242)

# --- How build.py places it -------------------------------------------------------------------
# The model's origin (the fascia's south-east corner) in game metres: OSM's south-east corner
# moved 1 m south and 3 m east (see the estimates), x along the front (bearing 359.5 degrees).
SITE = {"front_south": [-1761.15, -3309.38], "front_north": [-1761.61, -3357.60],
        "back_hint": [-1791.15, -3309.09]}
LOT = [-5.0, -12.0, NX + 3.0, D + 1.0]
FOOTPRINT = [0.0, 0.0, NX, D]
NEON_BRIGHTNESS = 6.0

# Street View's panoramas in the model's frame (x along the front, y into the lot), for the match
PANOS = {"A": (-6.61, -11.69), "B": (3.72, -12.18), "C": (24.01, -12.33), "D": (44.61, -11.97),
         "E": (-26.81, -7.77)}
BEARING = 359.45          # the compass bearing of +x
MATCHES = {               # name: (panorama, heading, tilt, fov, the shot's file)
    "match": ("C", 270, 90, 75, "sv_C270.jpg"),
    "match_a": ("A", 300, 92, 75, "sv_A300.jpg"),
    "match_w": ("C", 270, 108, 100, "sv_C270w108.jpg"),
    "match_b": ("B", 285, 100, 100, "sv_B285w100.jpg"),
    "match_e": ("E", 345, 100, 100, "sv_E345w100.jpg"),
    "match_d": ("D", 230, 90, 75, "sv_D230.jpg"),
}

# the forecourt's furniture: lamp posts and royal palms along the sidewalk (estimated)
LAMPS = [(-3.0, -7.0), (13.0, -7.0), (30.0, -7.0), (47.0, -7.0)]
PREVIEWS = {
    "front": dict(eye=(24.0, -150.0, 7.0), at=(24.0, 0, 7.0), fov=14, night=False),
    "threequarter": dict(eye=(-30.0, -45, 2.5), at=(24, 10, 7.0), fov=44, night=False),
}


def lights():
    """[dict], in the frame: the game's lights."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    def point(at, colour, lumens, reach):
        out.append(dict(kind="point", at=[round(v, 3) for v in at], colour=list(colour), lumens=lumens, reach=reach))

    # the portico's downlights in its soffit and the lamp over the doors
    for i, x in enumerate(np.linspace(PORTICO[0] + 1.5, PORTICO[1] - 1.5, 5)):
        for y in (4.8, 8.2):
            point((x, y, SOFFIT - 0.15), WARM, 200, 9.0)
    rect((39.5, PORTICO_BACK - 0.4, 3.3), (0, -0.35, -0.2), 11.0, 0.5, WARM, 420, 8.0)
    # floods from the forecourt up the sailboat wall, the big column and the mural
    rect((SAIL_C[0], -1.5, 0.15), (0, 0.55, 1), 3.2, 0.3, FLOOD, 320, 12.0)
    rect((COL_BIG[0] + 0.6, 1.5, 0.15), (0, 0.4, 1), 1.4, 0.3, FLOOD, 190, 10.0)
    for x, y in ((46.0, 0.5), (54.0, 5.0)):
        rect((x, y, 0.15), (0.25, 0.4, 1), 3.0, 0.3, FLOOD, 600, 15.0)
    # uplights in the hedge wash the L2 and L3 walls (estimated: the real front reads evenly lit at night;
    # dimmed 300 -> 90 lm on 2026-12-23 so the front stops reading as a floodlit block)
    for x in (6.0, 14.0, 21.5):
        rect((x, WALL_IN - 1.2, BERM_TOP + 0.2), (0, 0.18, 1), 6.0, 0.3, FLOOD, 90, 10.0)
    # the sign planter's wash
    rect((38.5, -2.2, 0.6), (0, 0.3, 0.1), 4.0, 0.3, COOL, 220, 6.0)
    # the lamp posts light the forecourt
    for x, y in LAMPS:
        point((x, y, 7.6), COOL, 230, 16.0)
    return out


def build():
    """The Blender geometry as a kit.Mesh, with the lights."""
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if not name.endswith("_P"):
            continue
        kind = name[:-2]
        P, N, C = (data[kind + s].astype(float) for s in ("_P", "_N", "_C"))
        U = world_uv(P)
        m.parts[kind] = (list(P), list(N), list(U), list(C))
    m.lights = lights()
    return m


def world_uv(P):
    """World-metre UVs along each face's main axis (as kit.Mesh._uv projects them)."""
    t = P.reshape(-1, 3, 3)
    flat = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    flat = np.repeat(flat, 3, 0)
    ax = np.abs(flat)
    up = (ax[:, 2] >= ax[:, 0]) & (ax[:, 2] >= ax[:, 1])
    side = ~up & (ax[:, 0] >= ax[:, 1])
    front = ~up & ~side
    U = np.zeros((len(P), 2))
    U[up] = P[up][:, [0, 1]]
    U[side] = np.stack([P[side, 1] * np.where(flat[side, 0] > 0, 1, -1), -P[side, 2]], 1)
    U[front] = np.stack([P[front, 0] * np.where(flat[front, 1] > 0, -1, 1), -P[front, 2]], 1)
    return U
