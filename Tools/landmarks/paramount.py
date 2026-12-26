"""Paramount Miami Worldcenter, 851 NE 1st Avenue, Miami: Elkus Manfredi, 2019. A
58/60-storey (210 m) condominium tower on a 9-storey podium of retail and garage,
with an amenity deck at about 27 m. The tower is an oval of blue glass and white
balconies; its shaft ends in a white fascia that sweeps up from the glass side
to the balcony side, and a smaller oval crown with a picket-fence rim.

Its geometry is modelled in Blender (paramount_blender.py, which writes
models/paramount_geo.npz); this holds its dimensions, place and lights, and
hands the mesh to build.py.

  blender -b --factory-startup -P Tools/landmarks/paramount_blender.py -- --render day night street match
  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py paramount

Sources
  - podium: OpenStreetMap way 992535952 (58 levels, 210 m: its outline is the
    podium, 44 x 92 m, with the two recesses on the NE 1st Avenue side);
  - the tower's plan: Google Maps satellite (Aug 2026), an oval about 40 x 66 m
    whose long axis is about 3 degrees east of north, scaled by the podium's
    outline (OSM) and NE 8th Street's position (0.17-0.18 m a pixel);
  - heights: 210 m (OSM, Wikipedia: 700 ft); the podium and amenity deck about
    27 m ("90 ft above the street", the developer); 9 podium storeys, 51 tower
    storeys at 3.52 m;
  - the shaft and crown: Wikimedia Commons "Paramount Miami Worldcenter Dec 2021",
    "Paramount Worldcenter, Miami FL December 2022", "March 2019" (Phillip Pessar,
    CC BY 2.0), Google Street View (Aug-Oct 2026) from 54 NE 9th St, 119 NE 8th
    St and 1001 NE 1st Ave;
  - the podium's bays: Commons "Paramount Miami Worldcenter January 2020" and
    Street View from 125 NE 10th St: faceted white bay windows with louvre
    panels on the top three storeys, plain white garage wall with a louvre
    strip under them, glazed retail at the foot.
Estimates: which sides carry balconies (the west and north) and which carry
glass (south and east) and where the glass side's notch balconies sit; the
sweep of the crown's fascia; the storey height; the crown's rooftop; every
depth (balconies 1.9 m, bays 0.9-1.4 m); colours (white concrete, cobalt glass).

The frame: x south along the NE 1st Avenue face from its north-west corner,
y east into the lot, z up from the sidewalk (metres).
"""
import math
import os

import numpy as np

from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
GEOMETRY = os.path.join(HERE, "models", "paramount_geo.npz")

# --- Frame: from latitude/longitude ----------------------------------------------------
LAT0, LON0 = 25.782847, -80.192068          # the podium's north-west corner
_KE, _KN = 100200.0, 110950.0               # metres a degree east, north
_SW = (25.782016, -80.192043)
_ux, _uy = (_SW[1] - LON0) * _KE, (_SW[0] - LAT0) * _KN
W = 92.39                                    # the NE 1st Avenue face (north-west to south-west corner)
_L = math.hypot(_ux, _uy)
XHAT = (_ux / _L, _uy / _L)                  # (east, north) of the frame's x
YHAT = (-XHAT[1], XHAT[0])                   # y: east-ish


def to_frame(lat, lon):
    e, n = (lon - LON0) * _KE, (lat - LAT0) * _KN
    return (e * XHAT[0] + n * XHAT[1], e * YHAT[0] + n * YHAT[1])


def enu_vec(e, n):
    return (e * XHAT[0] + n * XHAT[1], e * YHAT[0] + n * YHAT[1])


# --- The podium (OSM way 992535952) -----------------------------------------------------
_OSM = [(25.782847, -80.192068), (25.782819, -80.191899), (25.782847, -80.191899), (25.782851, -80.191635),
        (25.782626, -80.191628), (25.782625, -80.191651), (25.782437, -80.191648), (25.782308, -80.191645),
        (25.782106, -80.191642), (25.782104, -80.191626), (25.782028, -80.191627), (25.782023, -80.191817),
        (25.782016, -80.192043), (25.782135, -80.192052), (25.782149, -80.19204), (25.782207, -80.19199),
        (25.782302, -80.192038), (25.78236, -80.192056), (25.782437, -80.192066), (25.782476, -80.192064),
        (25.782572, -80.192033), (25.782648, -80.192001), (25.78272, -80.192064)]
PODIUM = [to_frame(a, b) for a, b in _OSM]
D = 44.0                                     # the podium's depth (east-west)

PODIUM_H = 27.4                              # roof of the amenity deck
GROUND_H = 6.4                               # the glazed retail storey
BAY_Z0 = 18.6                                # the faceted bays: the top three storeys

# --- The tower ------------------------------------------------------------------------
CENTRE = to_frame(25.782437, -80.191854)
AXIS_BEARING = 3.0                           # long axis, degrees east of north
A_MINOR, B_MAJOR = 20.6, 33.0                # semi-axes of the outer edge (balcony tips)
FL = 3.52
FLOORS = 51                                  # above the deck
SHAFT_TOP_HIGH = PODIUM_H + FLOORS * FL      # 206.9 on the balcony side
SWEEP = 10.5                                 # the glass side's shaft ends this much lower
ROOF = 210.0
BALCONY = 1.9
CROWN_INSET = 2.4

# --- Colours (sRGB) ----------------------------------------------------------------------
CONCRETE = (234, 234, 230)
PODIUM_C = (226, 226, 222)
GREY = (118, 122, 126)
GLASS = (24, 62, 126)
GLASS_RAIL = (150, 190, 205)
LOUVRE = (98, 100, 102)
WARM = (255, 205, 150)
LED = (170, 205, 255)

# --- How build.py places it -----------------------------------------------------------------
# front_south is where x = 0 and front_north where x = W: x runs south here, so that
# the frame stays right-handed with y into the lot (the east).
SITE = {"front_south": [-7479.34, -2316.95], "front_north": [-7478.23, -2224.57],
        "back_hint": [-7433.18, -2272.12]}
LOT = [-9.0, -9.0, W + 9.0, D + 3.0]
FOOTPRINT = [0.0, 0.0, W, D]
NEON_BRIGHTNESS = 6.0
PREVIEWS = {
    "front": dict(eye=(W / 2 + 10, -420.0, 105.0), at=(W / 2 + 10, 0, 105.0), fov=30, night=False),
    "threequarter": dict(eye=(-300.0, -330.0, 40.0), at=(W / 2, 20.0, 100.0), fov=38, night=False),
}


def lights():
    """[dict], in the frame: the retail glow on NE 1st Avenue and NE 8th Street, the crown's wash."""
    out = []

    def rect(at, aim, width, height, colour, lumens, reach):
        out.append(dict(kind="rect", at=[round(v, 3) for v in at], aim=list(aim), width=round(width, 3),
                        height=round(height, 3), colour=list(colour), lumens=lumens, reach=reach))

    for k in range(8):
        rect((6.0 + k * 11.0, -0.3, 4.2), (0, -0.6, -0.5), 4.0, 1.0, WARM, 300, 12.0)
    return out


def build():
    """The Blender geometry as a kit.Mesh, with the lights."""
    m = Mesh()
    data = np.load(GEOMETRY)
    for name in data.files:
        if not name.endswith("_P"):
            continue
        kind = name[:-2]
        P, N, C, U = (data[kind + s].astype(float) for s in ("_P", "_N", "_C", "_U"))
        m.parts[kind] = (list(P), list(N), list(U), list(C))
    m.lights = lights()
    return m
