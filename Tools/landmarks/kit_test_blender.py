import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_test as M  # noqa: E402
from deco_kit import *  # noqa: E402,F403

begin(M, seed=3, wall=M.WALL, trim=M.TRIM, drips=(3.1, 6.4, 10.9))
P = Path.plan([(0, 0, 2.2), (M.W, 0), (M.W, M.D), (0, M.D)])


def model():
    s0 = P.S(0, 2.2)
    front = lambda x: P.S(0, x)
    wins = [(front(3.6), front(5.6), z, z + 1.5) for z in (4.3, 7.6)] + [(front(7.0), front(9.0), z, z + 1.5) for z in (4.3, 7.6)] + [(front(10.4), front(12.4), z, z + 1.5) for z in (4.3, 7.6)]
    corner = [(front(13.8), P.S(1, 1.4), z, z + 1.5) for z in (4.3, 7.6)]
    side = [(P.S(1, y), P.S(1, y + 1.4), z, z + 1.5) for y in (4, 8, 12, 16, 20) for z in (1.2, 4.3, 7.6)]
    round_ = [(P.length - 3.0, P.length - 0.3, z, z + 1.5) for z in (4.3, 7.6)]
    door = [(front(5.5), front(9.5), 0.45, 3.0)]
    port = porthole(P, front(2.6), 10.2, 0.32)
    a = [(front(10.6), front(12.6), 0.45, 1.9 + 1.0)]
    arch_top(P, front(10.6), front(12.6), 1.9)
    wall(P, 0, P.length, 0, M.H, wins + corner + side + round_ + door + a + [port], paint=[(front(0), front(M.W), 3.0, 3.3, M.AQUA)])
    for h in wins:
        window(P, h, casement)
    for h in corner + round_:
        window(P, h, casement, cols=((1.0, 1), (1.0, 1)), rows=4)
    for h in side:
        window(P, h, hung, grid=(2, 2))
    reveal(P, door[0], 0.2)
    glass_doors(P.facet(door[0][0], door[0][1], -0.2), 0, 4.0, 0.45, 3.0, 4, 0.5)
    reveal(P, a[0], 0.14)
    fixed(P.facet(a[0][0], a[0][1], -0.14), 0, 2.0, 0.45, 2.9, 2, 2)
    for z in (6.0, 9.3):
        ledge(P, front(3.0), P.S(1, 2.4), z, z + 0.16, 0.55, edge=M.AQUA)
    ledge(P, front(0.4), front(14.6), 3.05, 3.3, 1.2)
    lines(P, front(3.2), front(13), (6.6, 6.85, 7.1), colour=M.AQUA, holes=wins)
    flutes(P, front(6.2), front(6.8), 3.4, 10.8, 5)
    band(P, 0, P.length, [(0, 10.3), (0.05, 10.32), (0.05, 10.42), (0, 10.46)], M.AQUA)
    parapet(P, 0, P.length, 10.4, M.H)
    roof(P, 10.4)
    rooftop(6, 14, 10.4)
    bulkhead(9, 10, 12, 14, 10.4, 2.4)
    sign("THE TESTY", P.place(front(4.2), 9.62, 0.02), 0.5, 5.6, tube_colour=(255, 80, 120), rim=(120, 110, 90))
    sign("Cafe", P.place(front(10.4), 3.42, 0.6), 0.5, font="Brush Script.ttf", face=(240, 60, 60), tube_colour=(255, 60, 60))
    vertical("HOTEL", lambda u, z, d=0.0: P.P(front(1.2) + u, z, 0.05 + d), 8.6, 0.6, 0.8, tube_colour=(90, 230, 220))
    neon_s(P, front(3.0), P.S(1, 2.2), 9.52, (80, 200, 255), 0.6)
    slab([(0.3, -3.0), (14.7, -3.0), (14.7, 0.02), (0.3, 0.02)], 0, 0.45)
    steps(5.5, 9.5, -3.0, 0.45, 3)
    railing([(0.5, -2.9), (5.4, -2.9)], 0.45, style="deco")
    railing([(9.6, -2.9), (14.5, -2.9)], 0.45, style="bars")
    for x in (1.0, 5.2, 9.8, 14.0):
        column(x, -1.05, 0.45, 3.05)
    cafe_set(2.6, -1.8, 0.45, 2)
    cafe_set(12.2, -1.8, 0.45, 3, style="rattan")
    umbrella(2.4, -5.0, colour=(236, 90, 70))
    umbrella(11.5, -5.0, square=True)
    cafe_set(11.5, -5.0, 0.03, 4)
    chair(8.0, -4.6, 1.0, style="stool")
    awning(P.facet(front(10), front(13.4), 0), 0, 3.3, 2.95, 0.5, 0.9, (30, 110, 110), (240, 240, 236), scallop=0.06)
    planter(0.4, -3.6, 4.0, -3.1, plant="flowers")
    planter(10.4, -3.6, 14.4, -3.1, plant="grass")
    pot(5.2, -3.4, plant="topiary")
    pot(9.8, -3.4, plant="tree")
    broadleaf(0.2, -4.2, 0.03)
    menu_stand(6.8, -4.4, 0.4)
    lamp(P.facet(front(4), front(5)), 0.2, 2.3)
    lamp(P.facet(front(9.7), front(10.3)), 0.3, 2.3, "tube")
    walk_to_kerb(-1.0, 16.0, 0.0)


V = standard_views(M.W, M.H, M.D)
V['steps'] = dict(eye=(8.5, -5.5, 1.5), at=(5.4, -3.2, 0.2), fov=45)
run(model, V)
