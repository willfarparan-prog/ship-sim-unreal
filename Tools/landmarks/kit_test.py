"""A made-up hotel that exercises deco_kit.py (not in the game)."""
import deco
W, D = 15.52, 24.0
H = 11.2
NEON_BRIGHTNESS = 9.0
OSM_WAYS = [380861927]
SITE = {"front_south": [-1280.85, -2293.84], "front_north": [-1278.40, -2309.17], "back_hint": [-1300.0, -2304.0]}
WALL, TRIM, AQUA = (246, 236, 206), (250, 249, 244), (120, 196, 190)


def lights():
    q = deco.Lights()
    for z in (3.35, 6.65):
        q.wash(0.5, W - 0.5, z + 0.12, (90, 160, 255), 26)
    q.down(W / 2, -1.2, 3.0, 8, 1.6)
    return q


def props():
    return [deco.palm(1.0, -5.2, 2.0), deco.palm(14.0, -5.4, 2.2, 80)]


def build():
    return deco.load(__name__, lights(), props())
