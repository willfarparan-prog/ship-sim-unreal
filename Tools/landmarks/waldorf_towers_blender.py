"""The Waldorf Towers, 860 Ocean Drive, in Blender: sizes and sources are in waldorf_towers.py.

  Tools/landmarks/bl.sh waldorf_towers [--reuse] [--draft] [--audit] --render day front street close night night_street ninth match
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import waldorf_towers as M  # noqa: E402
from deco_kit import *  # noqa: E402,F403
from deco_kit import G, RNG, deco, np, math, PI, Z, _font_shapes  # noqa: E402

W, D, H = M.W, M.D, M.H
S1_, S2_, S3_ = M.SOFFIT
L1_, L2_, L3_ = M.SILL
T2, T3 = S2_ + M.LEDGE_H[1], S3_ + M.LEDGE_H[2]
C0, C1 = M.CANOPY["z0"], M.CANOPY["z1"]
FLOOR, RAIL = M.PORCH["floor"], M.PORCH["rail"]
PY, PB, PX = M.PORCH["y"], M.PORCH["back"], M.PORCH["left"]
X0, Y0, Y1 = M.RECESS
begin(M, seed=1937, wall=M.WHITE, trim=M.ORANGE, frame=M.FRAME, lit=0.5, drips=(S2_, S3_, H))

RING = lambda r: [(0, Y0), (0, 0), (W, 0, r), (W, D), (M.JOG, D), (M.JOG, Y1), (X0, Y1), (X0, Y0)]  # noqa: E731
BODY, BASE = Path.plan(RING(M.R_CORNER)), Path.plan(RING(M.R_BASE))
# points on them: along the south wall by y, the front by x, 9th Street by y, the back by x
south = lambda y, P=BODY: P.S(0, Y0 - y)  # noqa: E731
front = lambda x, P=BODY: P.S(1, x)  # noqa: E731
ninth = lambda y, P=BODY: P.S(2, y)  # noqa: E731
rear = lambda x, P=BODY: P.S(3, W - x)  # noqa: E731
back_s = lambda y, P=BODY: P.S(4, D - y)  # noqa: E731
court = lambda y, P=BODY: P.S(6, Y1 - y)  # noqa: E731
DRUM0, DRUM1 = front(W - M.R_CORNER), ninth(M.R_CORNER + 0.06)


# --- Windows ---------------------------------------------------------------------------------------------
def behind():
    return room(None, RNG.choices(("curtain", "dark", "blind"), (55, 25, 20))[0])


def pair(f, u0, u1, z0, z1, alpha=None, d=0.0, rows=4, panes=2, **_):
    """The hotel's window: two sashes of small panes either side of a wide post."""
    a = behind() if alpha is None else alpha
    m, h = (u0 + u1) / 2, 0.055
    casement(f, u0, m - h, z0, z1, ((1.0, panes),), rows, a, d=d)
    casement(f, m + h, u1, z0, z1, ((1.0, panes),), rows, a, d=d)
    f.box("Enamel", m - h, m + h, z0, z1, d - 0.02, d + 0.075, tone(M.FRAME, 0.02, 0.005), 0.42, "olr")


def single(f, u0, u1, z0, z1, alpha=None, d=0.0, rows=4, panes=2, **_):
    casement(f, u0, u1, z0, z1, ((1.0, panes),), rows, behind() if alpha is None else alpha, d=d)


def bath(f, u0, u1, z0, z1, alpha=None, d=0.0, **_):
    hung(f, u0, u1, z0, z1, 1, (2, 2), alpha, d=d)


def doors_(f, u0, u1, z0, z1, leaves=2, transom=0.0, *a, d=0.0, **k):
    """The kit's glazed doors, with their meeting strips (its 8 mm gaps show the leaves' hollow edges)."""
    glass_doors(f, u0, u1, z0, z1, leaves, transom, *a, d=d, **k)
    w, zt = (u1 - u0 - 0.11) / leaves, (z1 - transom - 0.03) if transom else z1 - 0.055
    for j in range(leaves + 1):
        u = u0 + 0.055 + w * j
        f.box("Enamel", u - 0.007, u + 0.007, z0, zt, d, d + 0.058, (150, 150, 148), 0.4, "olr")


def slope(path, h, depth=0.10):
    """The painted slope at the foot of a window hole."""
    band(path, h[0] + 0.004, h[1] - 0.004, [(0.018, h[2] - 0.035), (0.022, h[2] - 0.005), (-depth, h[2] + 0.028)], (206, 208, 204), caps=False)


def corner_window(z0, z1, shelf):
    """Two flat panels meeting at a thick post, between stepped cheeks in the drum's colour."""
    a, b, mid = DRUM0, DRUM1, (DRUM0 + DRUM1) / 2
    w1, w2 = 0.085, 0.165
    c = L(M.DRUM)
    for s0, s1, s2, left in ((a, a + w1, a + w2, True), (b, b - w1, b - w2, False)):
        lo, hi = min(s0, s1), max(s0, s1)
        strip(BODY, lo, hi, z0, z1, -0.05, "Stucco", c)
        end_s(BODY, s0, z0, z1, -0.05, 0, "Stucco", c * 0.96, 0.12, not left)
        lo, hi = min(s1, s2), max(s1, s2)
        strip(BODY, lo, hi, z0, z1, -0.10, "Stucco", c)
        end_s(BODY, s1, z0, z1, -0.10, -0.05, "Stucco", c * 0.96, 0.12, not left)
        end_s(BODY, s2, z0, z1, -0.24, -0.10, "Stucco", c * 0.96, 0.12, not left)
    p, m, q = (BODY.P(s, 0, d)[:2] for s, d in ((a + w2, -0.14), (mid, -0.09), (b - w2, -0.14)))
    alpha = room(True, "curtain")
    for f in (Facet(p, m), Facet(m, q)):
        casement(f, 0, f.L, z0 + 0.02, z1, ((1.0, 2),), 4, alpha)
        f.box("Enamel", 0, f.L, z0, z0 + 0.05, 0, 0.09, M.FRAME, 0.42, "oTB")
    n = BODY.N(mid)[:2]
    t = np.array([-n[1], n[0]])
    f = Facet(m - t * 0.095 - n * 0.02, m + t * 0.095 - n * 0.02)
    f.box("Enamel", 0, f.L, z0, z1, 0, 0.11, tone(M.FRAME, 0.02), 0.42, "olr")
    inner = [tuple(q - n * 0.1), tuple(m - n * 0.1), tuple(p - n * 0.1)]
    rim = BODY.outline(0, a, b)
    deck(rim + inner, z1, M.ORANGE, down=True)
    if shelf:                                                               # the 2nd floor's wall stands out past the drum
        rim = BASE.outline(0.0, front(W - M.R_CORNER - 0.02, BASE), ninth(M.R_CORNER + 0.08, BASE))
    deck(rim + inner, z0 + 0.002, M.ORANGE if shelf else M.DRUM, alpha=0.2)


# --- The walls ---------------------------------------------------------------------------------------------
def walls():
    G0 = 1.84
    F = M.FRONT
    # what is open in the walls
    base, body = [], []
    up = ((L2_, S2_), (L3_, S3_))
    makes = []
    for i, (a, b) in enumerate(M.SIDE):
        make = pair if b - a > 1.2 else single
        if i >= 3:
            h = (ninth(a, BASE), ninth(b, BASE), L1_, S1_)
            base.append(h)
            makes.append((BASE, h, make))
        for z0, z1 in up:
            h = (ninth(a), ninth(b), z0, z1)
            body.append(h)
            makes.append((BODY, h, make))
    for i, (a, b) in enumerate(M.BATH):
        for P, z0, z1 in ((BASE, M.SILL_BATH[0], S1_), (BODY, M.SILL_BATH[1], S2_), (BODY, M.SILL_BATH[2], S3_)):
            if P is BASE and i == 0:
                continue
            h = (ninth(a, P), ninth(b, P), z0, z1)
            (base if P is BASE else body).append(h)
            makes.append((P, h, bath))
    for k, (a, b) in F.items():
        for z0, z1 in up:
            h = (front(a), front(b), z0, z1)
            body.append(h)
            makes.append((BODY, h, pair))
    # the south side and its light court, the back's south return: estimates, hidden by Caffe Milano
    for at, spans in ((south, ((3.0, 4.45), (6.4, 7.85))), (court, ((12.2, 13.6), (16.0, 17.4), (19.3, 19.9), (21.6, 23.0), (25.8, 27.2))), (back_s, ((31.0, 32.4), (35.2, 36.6)))):
        for a, b in spans:
            for P, z0, z1 in ((BASE, L1_, S1_ - 0.05), (BODY, L2_, S2_), (BODY, L3_, S3_)):
                h = (at(b, P), at(a, P), z0, z1)
                (base if P is BASE else body).append(h)
                makes.append((P, h, pair if b - a > 1 else bath))
    # the back: windows under rounded hoods either side of the stair's open landings (alley panos)
    stair = []
    for j, (P, z0, z1) in enumerate(((BASE, 2.20, 3.78), (BODY, 5.40, 6.95), (BODY, 8.45, 9.98))):
        for a, b, make in ((10.66, 11.52, single), (2.17, 3.05, single), (9.24, 9.66, bath), (5.70, 6.12, bath)):
            lo = z0 if make is single else z0 + 0.62
            h = (rear(b, P), rear(a, P), lo, z1)
            (base if P is BASE else body).append(h)
            makes.append((P, h, make))
    for z0, z1 in ((3.12, C0), (C0, 5.60), (6.25, 8.55), (9.35, 11.1)):
        P = BASE if z1 < 5.7 else BODY
        stair.append((P, rear(8.42, P), rear(6.82, P), z0, z1))
        (base if P is BASE else body).append(stair[-1][1:])
    base += [(rear(8.42, BASE), rear(7.70, BASE), 0, 2.55), (rear(7.52, BASE), rear(6.82, BASE), 0, 2.55)]
    # ground floor on 9th Street
    side = [(ninth(a, BASE), ninth(b, BASE), 1.12, 3.23) for a, b in M.NARROW]
    pic = (ninth(M.PICTURE[0], BASE), ninth(M.PICTURE[1], BASE), M.PICTURE[2], M.PICTURE[3])
    door = (ninth(M.SIDE_DOOR[0], BASE), ninth(M.SIDE_DOOR[1], BASE), 0, M.SIDE_DOOR[2])
    low = [(ninth(a, BASE), ninth(b, BASE), 0.35, 1.34) for a, b, _ in M.BASEMENT]
    ground = base + side + [pic, door] + low

    far = ninth(D, BASE)
    paint = [(0, BASE.length, 0, 3.95, M.PEACH), (0, far, 3.9, C0, M.PEACH)]
    wall(BASE, ninth(G0, BASE), BASE.length, 0, C0, ground, paint=paint, drips=(C0,))
    wall(BASE, 0, south(G0, BASE), 0, C0, ground, paint=paint, drips=(C0,))
    wall(BASE, 0, BASE.length, C0, L2_, base, foot=False, drips=())
    drum = [(DRUM0, DRUM1, L2_, M.BLOCKS[0], M.DRUM)]
    bay = [(front(M.PIL_L[1]), front(M.PIL_R[0]), T2, H, M.REED)]
    corner = [(DRUM0, DRUM1, L2_, S2_), (DRUM0, DRUM1, L3_, S3_)]
    strip(BASE, 0, BASE.length, -0.35, 0.001, 0.0, "Stucco", M.PEACH, 0.3)                  # below the ground, wherever that lies
    glass = (DRUM0, DRUM1, *M.BLOCKS)
    wall(BODY, 0, BODY.length, L2_, H, body + corner + [glass], paint=drum + bay, foot=False)

    for P, h, make in makes:
        reveal(P, h, 0.13)
        f = P.facet(h[0], h[1], -0.12)
        make(f, 0, f.L, h[2], h[3])
        slope(P, h)
    corner_window(L2_, S2_, True)
    corner_window(L3_, S3_, False)
    # glass block at the head of the drum
    reveal(BODY, glass, 0.03, M.DRUM)
    n, last = 12, None
    for k in range(n):
        f = BODY.facet(DRUM0 + (DRUM1 - DRUM0) * k / n, DRUM0 + (DRUM1 - DRUM0) * (k + 1) / n, -0.025)
        if last:                                                                     # the upright joint between two of them
            a, b = last.at(last.L - 0.006, 0, 0), f.at(0.006, 0, 0)
            G.poly("Stucco", [a + Z * M.BLOCKS[0], b + Z * M.BLOCKS[0], b + Z * M.BLOCKS[1], a + Z * M.BLOCKS[1]], (196, 194, 186), 0.2, want=last.N + f.N)
        last = f
        block_wall(f, 0, f.L, *M.BLOCKS, size=0.19, colour=(176, 198, 192))
    # reeding: the drum and the middle bay
    for z0, z1 in ((T2, L3_), (T3, M.BLOCKS[0])):
        flutes(BODY, DRUM0 + 0.01, DRUM1 - 0.01, z0, z1, 17, 0.034, M.DRUM)
    c0, c1 = front(M.PIL_L[1]), front(M.PIL_R[0])
    flutes(BODY, c0, c1, T2, L3_ - 0.13, 12, 0.045, M.REED)
    flutes(BODY, c0, c1, T3, M.REED_TOP, 12, 0.045, M.REED)
    for a, b, top, c in ((c0, c1, M.REED_TOP, M.REED), (front(M.PIL_L[0]), c0, M.PILASTER_TOP, M.PILASTER), (c1, front(M.PIL_R[1]), M.PILASTER_TOP, M.PILASTER)):
        if c is M.REED:
            wall(BODY, a, b, H, top, (), c, foot=False)
        strip(BODY, a, b, M.ROOF, top, -0.24, "Stucco", dirty(M.WHITE, 0.2), 0.2, out=False)
        for s, left in ((a, True), (b, False)):
            end_s(BODY, s, H - 0.1, top, -0.24, 0.0, "Stucco", c, 0.15, left)
        flat_s(BODY, a, b, -0.24, 0.0, top, "Stucco", c, 0.2)
    # pilasters: pale faces, peach returns, orange caps
    for a, b in (M.PIL_L, M.PIL_R):
        a, b = front(a), front(b)
        for z0, z1 in ((L2_, S2_), (T2, S3_), (T3, M.PILASTER_TOP)):
            wall(BODY, a, b, z0, z1, (), M.PILASTER, d=M.PIL_OUT, foot=False, drips=(z1,))
            for s, left in ((a, True), (b, False)):
                end_s(BODY, s, z0, z1, 0, M.PIL_OUT, "Stucco", M.PEACH, 0.12, left)
        flat_s(BODY, a, b, 0.0, M.PIL_OUT, M.PILASTER_TOP, "Stucco", M.PILASTER, 0.2)
        cap(a, b, M.PILASTER_TOP, 0.05)
    # the moulded sill under the middle window of the 3rd floor
    a, b = front(5.62), front(7.99)
    band(BODY, a, b, [(0, L3_ - 0.12), (0.12, L3_ - 0.12), (0.12, L3_ - 0.075), (0.17, L3_ - 0.07), (0.17, L3_ + 0.03), (0.155, L3_ + 0.045), (0, L3_ + 0.05)], M.ORANGE)
    for k in range(13):
        s = a + 0.09 + (b - a - 0.18) * k / 12
        p = BODY.P(s, 0, 0.06)
        lathe("Stucco", p[:2], [(0.0, L3_ - 0.21), (0.05, L3_ - 0.19), (0.075, L3_ - 0.121), (0.0, L3_ - 0.121)], M.ORANGE, 0.12, 8)
    # the stair's landings at the back
    for P, a, b, z0, z1 in stair:
        if z0 == C0:
            continue
        top = 5.60 if z0 < 4 else z1
        for s, left in ((a, False), (b, True)):
            end_s(P, s, z0, top, -1.3, 0, "Stucco", M.PEACH, 0.2, left)
        strip(P, a, b, z0, top, -1.3, "Stucco", dirty(M.PEACH, 0.3), 0.3)
        flat_s(P, a, b, -1.3, 0, z0, "Stucco", (150, 140, 130), 0.4)
        flat_s(P, a, b, -1.3, 0, top, "Stucco", M.PEACH, 0.3, down=True)
        box_s(P, a - 0.2, b + 0.2, z0 - 0.14, z0, 0, 0.12, "Stucco", M.ORANGE)
        ledge_top = top if z0 < 4 else z0 + 0.95
        f = P.facet(a, b, -0.03)
        for k in range(15):
            f.tube("Enamel", [(f.L * (k + 0.5) / 15, z0 + 0.06, 0), (f.L * (k + 0.5) / 15, ledge_top, 0)], 0.009, (236, 236, 232), 0.4, 5)
        for z in ((z0 + 0.06, ledge_top) if z0 > 4 else (z0 + 0.06, z0 + 0.95)):
            f.tube("Enamel", [(0, z, 0), (f.L, z, 0)], 0.015, (236, 236, 232), 0.4, 6)
    ground_floor(side, pic, door, low)
    alley()


def cap(a, b, z, out=-0.05, h=0.05, back=-0.24):
    """The parapet's thin orange coping; on the front it stands back from the edge, so that it
    shows from across the street and not from under the wall (D and A)."""
    band(BODY, a, b, ([(0, z)] if out > 0 else []) + [(out, z), (out, z + h - 0.01), (out - 0.01, z + h), (back, z + h), (back, z)], M.ORANGE)


def ground_floor(side, pic, door, low):
    for h in side:                                                          # a sash over glass block
        reveal(BASE, h, 0.16, M.PEACH)
        f = BASE.facet(h[0], h[1], -0.15)
        hung(f, 0, f.L, 1.64, h[3], 1, (1, 1), room(True, "curtain"), M.FRAME, meet=0.58)
        f.box("Enamel", 0, f.L, 1.58, 1.65, -0.02, 0.10, M.FRAME, 0.42, "oTB")
        block_wall(f, 0.03, f.L - 0.03, h[2] + 0.03, 1.58, 0.172, (170, 190, 184), 0.02)
        frame_(f, 0, f.L, h[2], 1.60, 0.0, 0.035, 0.05, (190, 194, 190))
        slope(BASE, h, 0.14)
    reveal(BASE, pic, 0.12, M.PEACH)
    f = BASE.facet(pic[0], pic[1], -0.11)
    fixed(f, 0, f.L, pic[2], pic[3], 1, 1, room(False, "dark"), (150, 146, 138))
    f.box("Enamel", 0.05, f.L - 0.05, pic[2] + 0.05, pic[2] + 0.42, 0.013, 0.016, (92, 104, 98), 0.25, "oT")
    slope(BASE, pic, 0.10)
    for h, (_, _, text) in zip(low, M.BASEMENT):                            # the basement shop
        reveal(BASE, h, 0.13, M.PEACH)
        f = BASE.facet(h[0], h[1], -0.12)
        fixed(f, 0, f.L, h[2], h[3], 1, 1, room(False, "dark"), (96, 98, 100), edge=0.04)
        sign(text, f.place(0.16 + 0.08 * RNG.random(), h[3] - 0.22, 0.035), 0.14, f.L - 0.42, "Arial Bold.ttf", face=(255, 60, 40), depth=0.012, kind="Neon", alpha=0.5)
        u = 0.12
        while u < f.L - 0.35:                                               # posters
            w, hh = RNG.uniform(0.20, 0.36), RNG.uniform(0.24, 0.42)
            c = RNG.choice([(250, 214, 40), (246, 244, 236), (210, 60, 44), (244, 236, 210), (70, 110, 170), (250, 220, 60)])
            z = h[2] + 0.10 + RNG.uniform(0, 0.12)
            f.box("Enamel", u, u + w, z, z + hh, 0.014, 0.02, c, 0.5, "olrT")
            for k in range(4):
                q = u + 0.03
                f.quad("Enamel", q, q + (w - 0.06) * RNG.uniform(0.5, 1), z + hh * (0.18 + 0.19 * k), z + hh * (0.18 + 0.19 * k) + 0.022, 0.022, RNG.choice([(40, 40, 44), (190, 40, 36), (60, 60, 66)]), 0.5)
            u += w + RNG.uniform(0.10, 0.45)
        slope(BASE, h, 0.10)
    f = BASE.facet(ninth(M.MARKET[0], BASE), ninth(M.MARKET[1], BASE), 0)
    f.box("Enamel", 0, f.L, M.MARKET[2], M.MARKET[3], 0, 0.05, (238, 238, 234), 0.4)
    sign("FRESH", f.place(0.18, 0.80, 0.05), 0.22, f.L - 0.36, face=(204, 40, 36), depth=0.008, sw=0.16)
    sign("MARKET", f.place(0.18, 0.47, 0.05), 0.22, f.L - 0.36, face=(34, 96, 60), depth=0.008, sw=0.16)
    # the side door: four steps up in a recess
    a, b, _, top = door
    deep, up, n = 1.42, 0.66, 4
    for s, left in ((a, False), (b, True)):
        end_s(BASE, s, 0, top, -deep, 0, "Stucco", dirty(M.PEACH, 0.06), 0.14, left)
    flat_s(BASE, a, b, -deep, 0, top, "Stucco", dirty(M.PEACH, 0.05), 0.12, down=True)
    for k in range(n):
        z, d0 = up * (k + 1) / n, -0.10 - 0.29 * k
        strip(BASE, a, b, z - up / n, z, d0, "Stone", (86, 98, 92), 0.3)
        flat_s(BASE, a, b, -deep if k == n - 1 else d0 - 0.29, d0 + 0.015, z, "Stone", (104, 116, 108), 0.3)
    flat_s(BASE, a, b, -0.10, 0.0, 0.03, "Stone", M.WALK, 0.2)
    f = BASE.facet(a, b, -deep)
    f.quad("Stucco", 0, f.L, up, top, 0, M.PEACH)
    f.box("Enamel", 0.12, 0.50, up, top - 0.35, 0.0, 0.05, (240, 240, 236), 0.4)
    f.box("Enamel", 0.17, 0.45, up + 0.08, top - 0.45, 0.05, 0.056, (246, 206, 60), 0.4)
    for k in range(9):
        f.box("Enamel", 0.19, 0.43, up + 0.14 + k * 0.215, up + 0.29 + k * 0.215, 0.056, 0.060, ((196, 74, 40), (150, 92, 48), (222, 150, 60))[k % 3], 0.4, "o")
        f.quad("Enamel", 0.20, 0.42, up + 0.30 + k * 0.215, up + 0.325 + k * 0.215, 0.058, (60, 40, 30), 0.4)
    doors_(f, 0.52, 1.50, up, top - 0.30, 1, 0.42, (240, 240, 236), alpha=room(True, "dark"), d=0.0)
    f.box("Enamel", 1.52, 1.84, up, top - 0.35, 0.0, 0.05, (240, 240, 236), 0.4)
    for k in range(6):
        f.box("Enamel", 1.56, 1.80, up + 0.12 + k * 0.33, up + 0.40 + k * 0.33, 0.05, 0.056, ((226, 60, 44), (246, 244, 238), (236, 120, 50))[k % 3], 0.4)
    for s, sg in ((a, 1), (b, -1)):                                          # white handrails
        p = lambda d, z: BASE.P(s + sg * 0.07, z, d)  # noqa: E731
        tube("Enamel", [p(-1.05, up + 0.86), p(-0.98, up + 0.86), p(-0.06, 0.92), p(0.16, 0.92), p(0.20, 0.86)], 0.019, (238, 238, 234), 0.35, 8)
        for d, z in ((-0.95, up + 0.83), (-0.12, 0.93)):
            tube("Enamel", [p(d, z), BASE.P(s, z - 0.04, d)], 0.012, (238, 238, 234), 0.35, 6)
    lamp(BASE.facet(ninth(8.35, BASE), ninth(8.75, BASE)), 0.2, 2.35, "tube", metal=(196, 160, 120))
    # small things on the wall: the round plate by the porch, a floodlight, vents, the downpipe
    p = BASE.P(ninth(2.12, BASE), 0, 0)
    f = BASE.facet(ninth(2.0, BASE), ninth(2.24, BASE))
    f.shape("Bronze", [circle(0.12, 1.92, 0.10, 20)], 0.02, (92, 74, 52), 0.3, back=0.0)
    del p
    for y in (10.25, 17.6, 26.7, 32.0):
        f = BODY.facet(ninth(y - 0.19), ninth(y + 0.19))
        f.box("Enamel", 0, f.L, 11.24, 11.38, 0, 0.018, (232, 230, 222), 0.6)
        for k in range(3):
            f.quad("Enamel", 0.03 + 0.115 * k, 0.12 + 0.115 * k, 11.26, 11.36, 0.0195, (150, 148, 140), 0.8)
    q = [BODY.P(ninth(38.12), z, 0.07) for z in (H - 0.35, T3 + 0.05)] + [BODY.P(ninth(38.12), z, 0.07) for z in (9.0, 6.0, 3.0, 0.15)]
    tube("Enamel", q, 0.05, (236, 230, 222), 0.6, 10)
    f = BODY.facet(ninth(37.95), ninth(38.3))
    f.box("Enamel", 0.02, 0.33, H - 0.36, H - 0.10, 0, 0.16, (236, 230, 222), 0.6)


def alley():
    """Ocean Court: hoods, gates, meters, pipes (K1, K2)."""
    for P, z in ((BASE, 3.95), (BODY, 7.10), (BODY, 10.12)):
        for a, b in ((8.55, 11.85), (1.95, 6.62)):
            ledge(P, rear(b, P), rear(a, P), z, z + 0.20, 0.42, M.ORANGE)
    for x0, x1 in ((7.70, 8.42), (6.82, 7.52)):                              # iron gates
        a, b = rear(x1, BASE), rear(x0, BASE)
        reveal(BASE, (a, b, 0, 2.55), 0.4, M.PEACH)
        f = BASE.facet(a, b, -0.38)
        f.quad("Stucco", 0, f.L, 0, 2.55, 0, (60, 54, 50), 0.4)
        f = BASE.facet(a, b, -0.08)
        frame_(f, 0, f.L, 0.03, 2.52, -0.02, 0.04, 0.04, (28, 28, 30))
        for k in range(8):
            f.box("Enamel", 0.05 + (f.L - 0.1) * k / 8, 0.09 + (f.L - 0.1) * k / 8, 0.07, 2.48, -0.01, 0.01, (28, 28, 30), 0.5, "olr")
        f.box("Enamel", 0.04, f.L - 0.04, 1.9, 1.95, -0.012, 0.014, (28, 28, 30), 0.5, "oTB")
    F = BASE.facet(rear(W - 0.1, BASE), rear(M.JOG + 0.1, BASE))
    U = lambda x: W - 0.1 - x  # noqa: E731
    for x0, x1, z0, z1, d, c in ((5.55, 6.05, 1.95, 2.55, 0.18, (196, 198, 198)), (0.72, 1.25, 0.6, 1.55, 0.22, (238, 200, 168)), (-0.32, 0.42, 0.25, 1.9, 0.25, (238, 200, 168)), (3.6, 5.1, 0.0, 1.25, 0.05, (238, 200, 168)), (1.9, 2.9, 0.0, 0.95, 0.05, (238, 200, 168))):
        F.box("Enamel", U(x1), U(x0), z0, z1, 0, d, c, 0.6)
    F.shape("Enamel", [circle(U(0.98), 1.12, 0.15, 18)], 0.26, (150, 160, 166), 0.3, back=0.2)
    for x, z0, r in ((1.0, 1.55, 0.045), (0.25, 1.9, 0.06)):
        tube("Enamel", [F.at(U(x), z0, 0.08), F.at(U(x), 7.0, 0.08), F.at(U(x), 9.4, 0.08)], r, (232, 196, 168), 0.6, 8)
    for pts in ([(1.55, 3.4), (2.0, 3.4), (2.0, 2.05), (4.6, 2.05), (4.6, 2.85), (8.0, 2.75)], [(9.8, 2.9), (9.8, 2.6), (8.6, 2.6)]):
        tube("Enamel", [F.at(U(x), z, 0.025) for x, z in pts], 0.013, (232, 190, 156), 0.6, 6)
    for x, z in ((1.55, 3.3), (4.6, 2.9), (9.85, 2.95), (8.62, 2.62)):       # floodlights
        F.box("Enamel", U(x) - 0.12, U(x) + 0.12, z, z + 0.2, 0.02, 0.2, (206, 200, 178), 0.5)


# --- Ledges, canopy, awnings ------------------------------------------------------------------------------------
def strips(path, s0, s1, z, d):
    """The LED strips that stand on the ledges (seen from the air in the drone pictures)."""
    n = max(1, round((s1 - s0) / 1.75))
    for k in range(n):
        a = s0 + (s1 - s0) * (k + 0.10) / n
        b = s0 + (s1 - s0) * (k + 0.90) / n
        box_s(path, a, b, z, z + 0.045, d - 0.05, d, "Enamel", (150, 150, 148), 0.5, "oiTlr")
        flat_s(path, a + 0.03, b - 0.03, d - 0.042, d - 0.008, z + 0.047, "Neon", M.AQUA, 0.5)


def ledges():
    for z0, h in ((S2_, M.LEDGE_H[1]), (S3_, M.LEDGE_H[2])):
        ledge(BODY, south(9.4), ninth(37.33), z0, z0 + h, M.LEDGE_OUT, M.ORANGE)
        strips(BODY, front(0.3), ninth(37.0), z0 + h, 0.30)
    # the double moulding under the 2nd floor windows
    m0, m1 = M.MOULD[:2]
    e = (m1 - m0) / 4
    prof = [(0, m0), (0.045, m0), (0.05, m0 + 0.012), (0.05, m0 + e), (0.088, m0 + e), (0.092, m0 + e + 0.012), (0.092, m0 + 2 * e), (0.145, m0 + 2 * e), (0.15, m0 + 2 * e + 0.012), (0.15, m1 - 0.014), (0.136, m1), (0, m1 + 0.002)]
    band(BASE, south(0.16, BASE), ninth(M.MOULD[2], BASE), prof, M.ORANGE)
    flat_s(BASE, front(0, BASE), front(W - 1.6, BASE), -0.10, 0.0, m1 + 0.001, "Stucco", M.ORANGE, 0.2)


C = M.CANOPY
OUT = W + 0.25                          # the thin ledge over the 1st floor beyond the awning
EDGE = Path.plan([(-C["left"], PB + 0.1), (-C["left"], -C["front"], 0.55), (W + C["side"], -C["front"], 1.5), (W + C["side"], C["end"], 0.45), (OUT, C["end"], 0.30), (OUT, 37.36, 0.2), (W - 0.1, 37.36)], closed=False)


def canopy():
    band(EDGE, 0, EDGE.length, [(-0.02, C0), (0, C0 + 0.018), (0, C1 - 0.018), (-0.02, C1)], M.ORANGE, caps=False)
    ring = EDGE.outline(-0.02) + [(W - 0.4, 37.36), (W - 0.4, 0.4), (0.4, 0.4), (0.4, PB + 0.1)]
    deck(ring, C1, M.ORANGE, alpha=0.3)
    e = -C["left"]
    G.poly("Stucco", [(x, PB + 0.10, z) for x, z in ((0.4, C0), (e + 0.02, C0), (e, C0 + 0.018), (e, C1 - 0.018), (e + 0.02, C1), (0.4, C1))], M.ORANGE, 0.2, want=(0, 1, 0))          # its end, from behind
    deck(ring, C0, M.WHITE, down=True)
    deck(rect(0.39, 0.39, W - 0.39, PB + 0.02), C0, (240, 226, 214), down=True)
    strips(EDGE, EDGE.S(1, 0.8), EDGE.S(1, 15.0), C1, -0.75)
    strips(EDGE, EDGE.S(4, 0.7), EDGE.S(4, 28.4), C1, -0.05)
    main_awning()
    dome()


def cloth(q, c):
    """A piece of canvas, seen from both sides."""
    q = [np.array(p, float) for p in q]
    n = np.cross(q[1] - q[0], q[2] - q[0]) + (np.cross(q[2] - q[0], q[3] - q[0]) if len(q) > 3 else 0)
    n /= max(np.linalg.norm(n), 1e-9)
    n = -n if n[2] < 0 else n
    G.poly("Fabric", q, c, 0.5, want=n)
    G.poly("Fabric", [p - n * 0.004 for p in q], c * 0.94, 0.5, want=-n)


def main_awning():
    A = M.AWNING
    end = A["end"]
    up = Path.plan([(-C["left"] + 0.05, PB), (-C["left"] + 0.05, -C["front"] + 0.05, 0.5), (W + C["side"] - 0.05, -C["front"] + 0.05, 1.45), (W + C["side"] - 0.05, C["end"] - 0.05, 0.42), (W + 0.01, C["end"] - 0.05)], closed=False)
    lo = Path.plan([(-A["left"], PB), (-A["left"], -A["front"], 0.95), (W + A["side"], -A["front"], 1.9), (W + A["side"], end, 0.60), (W + 0.01, end)], closed=False)
    zt, zv, zb = C0 + 0.015, A["z"] + A["valance"], A["z"]
    k = 0
    m = 5
    light, dark = L(M.CANVAS), L(M.STRIPE)
    for g, q in zip(up.segs, lo.segs):
        n = max(1, round(max(q.ln, g.ln) / A["stripe"]))
        for j in range(n):
            c = (dark if k % 2 else light) * RNG.uniform(0.97, 1.02)
            k += 1
            e = []
            for t in (j / n, (j + 1) / n):
                a, b = up.P(g.s + g.ln * t, zt), lo.P(q.s + q.ln * t, zv)
                e.append([a + (b - a) * i / m - Z * 0.035 * math.sin(PI * i / m) for i in range(m + 1)])
            for i in range(m):
                cloth([e[0][i + 1], e[1][i + 1], e[1][i], e[0][i]], c)
            a, b = e[0][m], e[1][m]
            o = lo.N(q.s + q.ln * (j + 0.5) / n)
            sway = o * 0.012 * math.sin(k * 0.9)
            z = Z * (A["valance"] - 0.012 * math.sin(PI * ((k % 2) * 0.5)))
            for d, s in ((o * 0.002, 1), (-o * 0.002, -1)):
                G.poly("Fabric", [a - z + sway + d, b - z + sway + d, b + d, a + d], c, 0.5, want=o * s)
    metal = (206, 208, 206)
    for z, d in ((zv - 0.02, -0.02),):
        tube("Enamel", [lo.P(a, z, d, i) for i, a, b in lo.spans(0, lo.length, flat=2.0)], 0.014, metal, 0.4, 6)
    for g, q in zip(up.segs, lo.segs):
        n = max(1, round(q.ln / 1.7))
        for j in range(n):
            t = (j + 0.5) / n
            a, b = up.P(g.s + g.ln * t, zt - 0.05), lo.P(q.s + q.ln * t, zv - 0.03, -0.02)
            tube("Enamel", [a, (a + b) / 2 - Z * 0.05, b], 0.012, metal, 0.4, 6)
            tube("Enamel", [b, (a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25, zv - 0.03)], 0.012, metal, 0.4, 6)


def dome():
    """The half-dome awning over the side door."""
    yc, a, out, z0, h = 10.03, 1.17, 1.50, M.AWNING["z"] + 0.24, 0.80
    n, m = 38, 6
    se = lambda v: math.copysign(abs(v) ** 0.72, v)  # noqa: E731   (squarer than an ellipse: S1, D)
    p = lambda t, f: np.array([W + 0.01 + out * se(math.sin(t)) * math.cos(f) ** 0.8, yc - a * se(math.cos(t)) * math.cos(f) ** 0.62, z0 + h * math.sin(f)])  # noqa: E731
    light, dark = L(M.CANVAS), L(M.STRIPE)
    for k in range(n):
        t0, t1 = PI * k / n, PI * (k + 1) / n
        c = dark if k % 2 else light
        for j in range(m):
            f0, f1 = PI / 2 * j / m, PI / 2 * (j + 1) / m
            q = [p(t0, f0), p(t1, f0), p(t1, f1), p(t0, f1)]
            cloth(q if j < m - 1 else q[:3], c)
        u, v = p(t0, 0), p(t1, 0)
        o = np.array([math.sin((t0 + t1) / 2), -math.cos((t0 + t1) / 2), 0])
        for d, s in ((o * 0.002, 1), (-o * 0.002, -1)):
            G.poly("Fabric", [u - Z * 0.24 + d, v - Z * 0.24 + d, v + d, u + d], c, 0.5, want=o * s)
    for k in range(1, n, 6):
        tube("Enamel", [p(PI * k / n, PI / 2 * j / 6) - Z * 0.02 for j in range(6)], 0.011, (206, 208, 206), 0.4, 6)
    tube("Enamel", [p(PI * k / n, 0) - Z * 0.02 for k in range(n + 1)], 0.013, (206, 208, 206), 0.4, 6)


# --- Lantern, parapet, roof --------------------------------------------------------------------------------------------
def top():
    x, y = M.LANTERN
    R, Zz = M.LANTERN_R, M.LANTERN_Z
    cream = (250, 244, 230)
    a, b, r = M.CROWN
    lathe("Stucco", (x, y), [(0.5, a), (r - 0.02, a), (r, a + 0.02), (r, b - 0.02), (r - 0.02, b), (0.5, b + 0.004)], M.ORANGE, 0.12, 64)
    lathe("Stucco", (x, y), [(R["base"] + 0.04, b), (R["base"] + 0.035, b + 0.04), (R["base"], b + 0.09), (R["base"] - 0.005, Zz["pane"] - 0.05), (R["base"] - 0.02, Zz["pane"] - 0.015), (R["base"] - 0.06, Zz["pane"]), (1.42, Zz["pane"])], cream, 0.14, 64)
    for k in range(48):                                                        # its floor, seen through the panes
        t0, t1 = 2 * PI * k / 48, 2 * PI * (k + 1) / 48
        G.poly("Stucco", [(x, y, Zz["pane"] + 0.001), (x + 1.43 * math.cos(t0), y + 1.43 * math.sin(t0), Zz["pane"] + 0.001), (x + 1.43 * math.cos(t1), y + 1.43 * math.sin(t1), Zz["pane"] + 0.001)], (214, 208, 196), 0.3, want=Z)
    lathe("Stucco", (x, y), [(1.38, M.ROOF), (1.38, a + 0.01)], M.WHITE, 0.2, 40)            # what it stands on, over the roof (est)
    white = (244, 244, 240)
    for k in range(M.POSTS):
        t = 2 * PI * (k + 0.35) / M.POSTS
        o, s = np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)])
        c = np.array([x, y]) + o * (R["glass"] - 0.09)
        f = Facet(c - s * 0.062, c + s * 0.062)
        f.box("Enamel", 0, 0.124, Zz["pane"], Zz["head"], 0, 0.11, tone(white, 0.02), 0.45, "oilr")
        t2 = 2 * PI * (k + 1.35) / M.POSTS                                     # each pane's own light frame
        c2 = np.array([x, y]) + np.array([math.cos(t2), math.sin(t2)]) * (R["glass"] - 0.05)
        c1 = np.array([x, y]) + o * (R["glass"] - 0.05)
        f = Facet(c1, c2)
        for lo_, hi_ in ((Zz["pane"], Zz["pane"] + 0.045), (Zz["head"] - 0.045, Zz["head"])):
            f.box("Enamel", 0.05, f.L - 0.05, lo_, hi_, -0.03, 0.01, white, 0.45, "oiTB")
        for u in (0.062, f.L - 0.082):
            f.box("Enamel", u, u + 0.02, Zz["pane"], Zz["head"], -0.025, 0.005, white, 0.45, "oilr")
    h, sf = Zz["head"], Zz["soffit"]
    lathe("Stucco", (x, y), [(1.45, h), (R["glass"] + 0.01, h), (R["glass"] + 0.035, h + 0.03), (R["glass"] + 0.07, h + 0.13), (R["glass"] + 0.05, sf)], cream, 0.14, 64)
    for k in range(48):
        t0, t1 = 2 * PI * k / 48, 2 * PI * (k + 1) / 48
        G.poly("Stucco", [(x, y, h + 0.10), (x + 1.46 * math.cos(t0), y + 1.46 * math.sin(t0), h), (x + 1.46 * math.cos(t1), y + 1.46 * math.sin(t1), h)], (150, 146, 134), 0.3, want=-Z)
    for k in range(M.POSTS):                                                     # ribs of the ceiling
        t = 2 * PI * (k + 0.35) / M.POSTS
        tube("Enamel", [(x + 0.12 * math.cos(t), y + 0.12 * math.sin(t), h + 0.075), (x + 1.46 * math.cos(t), y + 1.46 * math.sin(t), h - 0.015)], 0.022, white, 0.6, 5)
    lathe("Neon", (x, y), [(0.0, h - 0.10), (0.13, h - 0.08), (0.16, h - 0.01), (0.12, h + 0.06)], (226, 236, 255), 0.5, 16)
    e0, e1, rr = sf, Zz["ledge"], R["ledge"]
    lathe("Stucco", (x, y), [(1.5, e0), (rr - 0.02, e0), (rr, e0 + 0.02), (rr, e1 - 0.02), (rr - 0.02, e1), (1.5, e1 + 0.01)], M.ORANGE, 0.12, 72)
    q = (Zz["top"] - e1) / 3
    prof = [(1.68, e1)]
    for k, rk in enumerate((1.68, 1.44, 1.17)):
        prof += [(rk, e1 + q * k + 0.005), (rk, e1 + q * (k + 1) - 0.025), (rk - 0.025, e1 + q * (k + 1) - 0.004)]
    prof += [(0.0, Zz["top"] + 0.03)]
    lathe("Stucco", (x, y), prof, cream, 0.16, 64)
    # parapets
    strip(BODY, 0, BODY.length, M.ROOF, H, -0.22, "Stucco", dirty(M.WHITE, 0.2), 0.2, out=False)
    flat_s(BODY, 0, front(M.PIL_L[0]), -0.22, 0.0, H, "Stucco", M.WHITE, 0.2)
    flat_s(BODY, front(M.PIL_R[1]), DRUM0, -0.22, 0.0, H, "Stucco", M.WHITE, 0.2)
    cap(front(0), front(M.PIL_L[0]), H)
    cap(front(M.PIL_R[1]), front(11.4), H)
    cap(ninth(1.5), BODY.length, H, 0.015, 0.10, -0.25)                        # flush on 9th Street
    cap(0, front(0), H, 0.015, 0.10, -0.25)
    roof(BODY, M.ROOF, 0.2, (196, 194, 188))
    bulkhead(4.0, 14.0, 8.0, 19.2, M.ROOF, 3.3, M.WHITE)
    for x_, y_, w, d_, hh in ((9.0, 8.2, 1.5, 1.1, 1.3), (9.2, 10.6, 1.1, 1.0, 1.0), (11.2, 9.0, 1.2, 1.2, 1.9), (2.0, 24.0, 1.6, 1.1, 1.2), (4.2, 24.2, 1.6, 1.1, 1.2), (9.5, 28.0, 1.8, 1.2, 1.3), (6.0, 31.5, 1.3, 1.0, 1.1)):
        rooftop(x_, y_, M.ROOF, w, d_, hh)
    tube("Enamel", [(9.4, 9.4, M.ROOF + 0.5), (8.4, 9.4, M.ROOF + 0.8), (8.0, 10.4, M.ROOF + 0.9), (8.0, 14.0, M.ROOF + 0.9)], 0.30, (170, 172, 172), 0.6, 12)
    for x_, y_ in ((2.2, 12.5), (10.8, 16.5), (3.0, 29.5), (9.0, 34.0)):
        cyl("Enamel", x_, y_, 0.08, M.ROOF, M.ROOF + 0.6, (150, 150, 148), 0.6, sides=10)


# --- Signs --------------------------------------------------------------------------------------------------------------------
def bends(loop, r=0.022):
    """A closed loop with its corners rounded, as glass is bent (and the kit's tube cannot turn a sharp one)."""
    if math.dist(loop[0], loop[-1]) < 0.012:
        loop = loop[:-1]
    out, n = [], len(loop)
    for k in range(n):
        a, b, c = (np.array(loop[(k + j) % n]) for j in (-1, 0, 1))
        u, v = a - b, c - b
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        turn = math.pi - math.acos(max(-1, min(1, u @ v / (lu * lv))))
        if turn < 0.5:
            out.append(tuple(b))
            continue
        e = min(r, 0.45 * lu, 0.45 * lv)
        p, q = b + u / lu * e, b + v / lv * e
        for t in ((0, 0.33, 0.67, 1) if turn > 1.2 else (0, 0.5, 1)):
            out.append(tuple(p * (1 - t) ** 2 + b * 2 * t * (1 - t) + q * t * t))
    return out


def letters_(text, place, h, length, face, side, depth, inset, back=False, red=True):
    """Channel letters in the hotel's grotesque, a red tube following every edge from inside it."""
    sign(text, place, h, length, M.SIGN_FONT, face=face, side=side, depth=depth)
    if back:                                                                     # they stand free: closed behind
        sign(text, lambda u, v, d: place(u, v, -d), h, length, M.SIGN_FONT, face=side, depth=0.0)
    _, loops, w = _font_shapes(text, M.SIGN_FONT)
    for lp in loops:                                                             # (outer edges run anticlockwise, holes clockwise: the letter is on the left)
        pts = [np.array([x * length / w, y * h]) for x, y in lp]
        pts = [q for k, q in enumerate(pts) if np.linalg.norm(q - pts[k - 1]) > 0.004]
        off = []
        for k, q in enumerate(pts):
            a, b = q - pts[k - 1], pts[(k + 1) % len(pts)] - q
            a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
            na, nb = np.array([-a[1], a[0]]), np.array([-b[1], b[0]])
            m = na + nb
            m /= max(np.linalg.norm(m), 1e-6)
            off.append(tuple(q + m * inset / max(0.42, float(m @ na))))
        off = bends([q for k, q in enumerate(off) if math.dist(q, off[k - 1]) > 0.012])
        if red:                                                                  # red glass by day; clear on 9th Street (D)
            tube("Enamel", [place(u, v, depth + 0.010) for u, v in off], 0.0135, (214, 52, 30), 0.35, 5, True)
        neon([place(u, v, depth + 0.022) for u, v in off], M.RED, 0.0095, True, 5)


def signs():
    q = M.SIGN_FRONT
    f = Facet((q["x0"], q["y"] + 0.08), (q["x1"], q["y"] + 0.08))
    letters_("WALDORF TOWERS HOTEL", f.place(0, q["z0"] + 0.004, 0), q["h"], f.L, (122, 96, 90), (150, 150, 150), 0.08, 0.026, True)
    q = M.SIGN_SIDE
    letters_("WALDORF TOWERS", BODY.place(ninth(q["y0"]), q["z0"], 0.04), q["h"], q["y1"] - q["y0"], (172, 182, 184), (140, 150, 152), 0.085, 0.032, red=False)


# --- The porch and the cafe ------------------------------------------------------------------------------------------------------
PINK = (238, 128, 148)
IVORY = (240, 240, 236)


def balustrade(a, b, horizontal, at, ends=(0.34, 0.34)):
    """Slab-like white balusters under a broad rail, from a to b along x (or y) with its middle at `at`."""
    def bar(u0, u1, z0, z1, half, r=0.012):
        lo, hi = ((u0, at - half), (u1, at + half)) if horizontal else ((at - half, u0), (at + half, u1))
        rbox("Stucco", (*lo, z0), (*hi, z1), IVORY, 0.14, r, True)
    bar(a, b, RAIL - 0.13, RAIL, 0.16, 0.02)
    bar(a, b, FLOOR, FLOOR + 0.05, 0.13)
    for u0, u1 in ((a, a + ends[0]), (b - ends[1], b)):
        if u1 > u0:
            bar(u0, u1, FLOOR + 0.05, RAIL - 0.13, 0.115)
    u0, u1 = a + ends[0], b - ends[1]
    n = max(1, round((u1 - u0) / 0.35))
    for k in range(1, n + 1):
        m = u0 + (u1 - u0) * (k - 0.5) / n
        bar(m - 0.085, m + 0.085, FLOOR + 0.05, RAIL - 0.13, 0.085)


def cushion(p, yaw, tilt=0.25):
    """A pink-striped cushion leaning on a chair's back."""
    fw = np.array([math.cos(yaw), math.sin(yaw), 0])
    sd = np.array([-fw[1], fw[0], 0])
    up = Z * math.cos(tilt) - fw * math.sin(tilt)
    out = fw * math.cos(tilt) + Z * math.sin(tilt)
    p = np.array(p, float)
    n, w, h = 7, 0.40, 0.36
    for k in range(n):
        c = PINK if k % 2 else (250, 246, 240)
        for j in range(3):
            q = []
            for u, v in ((k, j), (k + 1, j), (k + 1, j + 1), (k, j + 1)):
                s, t = u / n * 2 - 1, v / 3 * 2 - 1
                fat = 0.075 * (1 - abs(s) ** 3) ** 0.6 * (1 - abs(t) ** 3) ** 0.6 + 0.004
                q.append((s, t, fat))
            for sg in (1, -1):
                G.poly("Fabric", [p + sd * w / 2 * s + up * h / 2 * (t + 1) + out * f * sg for s, t, f in q], c, 0.5, want=out * sg)


def dining(x, y, z, yaw, n=2):
    """A white table with armchairs, cushions, napkins and flowers."""
    r = 0.37
    table(x, y, z, r, (246, 246, 242), (232, 232, 228), True, False)
    lathe("Enamel", (x + 0.03, y), [(0.03, z + 0.75), (0.036, z + 0.80), (0.02, z + 0.86), (0.0, z + 0.86)], (232, 230, 222), 0.3, 10)
    for k in range(2):                                                               # wine glasses
        a = RNG.uniform(0, 6.28)
        lathe("Enamel", (x + r * 0.5 * math.cos(a), y + r * 0.5 * math.sin(a)), [(0.0, z + 0.752), (0.028, z + 0.752), (0.004, z + 0.757), (0.004, z + 0.82), (0.034, z + 0.86), (0.030, z + 0.93), (0.026, z + 0.93), (0.028, z + 0.875), (0.0, z + 0.86)], (206, 216, 218), 0.08, 9)
    for k in range(n):
        a = yaw + 2 * PI * k / n
        q = r + 0.30 + RNG.uniform(-0.03, 0.07)
        cx, cy, t = x + q * math.cos(a), y + q * math.sin(a), a + PI + RNG.uniform(-0.12, 0.12)
        chair(cx, cy, t, z, IVORY, (236, 232, 224), "rattan")
        cushion((cx - 0.15 * math.cos(t), cy - 0.15 * math.sin(t), z + 0.49), t)
        px, py = x + 0.21 * math.cos(a), y + 0.21 * math.sin(a)
        box("Fabric", (px - 0.08, py - 0.08, z + 0.752), (px + 0.08, py + 0.08, z + 0.757), (246, 214, 214), 0.5, "Z")
        lathe("Enamel", (px + 0.13 * math.sin(a), py - 0.13 * math.cos(a)), [(0.0, z + 0.752), (0.033, z + 0.752), (0.036, z + 0.86), (0.030, z + 0.86), (0.028, z + 0.835), (0.0, z + 0.835)], (206, 220, 222), 0.08, 9)
    lathe("Enamel", (x - 0.10, y + 0.07), [(0.028, z + 0.752), (0.030, z + 0.785), (0.0, z + 0.785)], (226, 200, 160), 0.1, 8)
    lathe("Neon", (x - 0.10, y + 0.07), [(0.013, z + 0.785), (0.016, z + 0.80), (0.0, z + 0.83)], (255, 184, 96), 0.5, 6)         # a candle
    clump((x + 0.03, y, z + 0.93), 0.09, 0.09, 0.08, 34, 0.07, greens=[(236, 92, 120), (246, 206, 96), (250, 150, 80), (246, 226, 220), (92, 124, 60)])


def fig(x, y, z=0.03, h=1.5, pot_h=0.78, colour=(244, 244, 240)):
    """A fiddle-leaf fig in a tall tapered white pot."""
    a, b = 0.15, 0.225
    for sx, sy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        t = (-sy, sx)
        q = [(x + sx * r + t[0] * e * r, y + sy * r + t[1] * e * r, zz) for r, e, zz in ((a, -1, z), (a, 1, z), (b, 1, z + pot_h), (b, -1, z + pot_h))]
        G.poly("Enamel", q, colour, 0.35, want=(sx, sy, 0))
    rim = [(x - b, y - b, z + pot_h), (x + b, y - b, z + pot_h), (x + b, y + b, z + pot_h), (x - b, y + b, z + pot_h)]
    G.poly("Enamel", rim, colour, 0.35, want=Z)
    G.poly("Ground", [(p[0] * 0.82 + x * 0.18, p[1] * 0.82 + y * 0.18, p[2] + 0.004) for p in rim], (92, 70, 52), 0.95, want=Z)
    if RNG.random() < 0.25:                                                         # some hold tall blades instead (A)
        grass(x - 0.1, y - 0.1, x + 0.1, y + 0.1, z + pot_h - 0.05, 46, h * 0.85, ((86, 122, 60), (122, 156, 82), (70, 104, 50)))
        return
    for k in range(4):
        t = 1.6 * k + RNG.uniform(-0.4, 0.4)
        o = np.array([math.cos(t), math.sin(t), 0])
        q = np.array([x, y, z + pot_h]) + o * 0.06
        e = q + o * RNG.uniform(0.10, 0.24) + Z * h * RNG.uniform(0.60, 0.92)
        tube("Enamel", [q, (q + e) / 2 + o * 0.02, e], [0.014, 0.012, 0.007], (112, 92, 66), 0.85, 5)
        c0 = [(98, 142, 50), (122, 164, 64), (80, 122, 44), (142, 180, 82)]
        for i in range(int(9 * h)):                                                 # big leaves held up and out, cupped
            f = 0.12 + 0.9 * (i + RNG.random() * 0.6) / (9 * h)
            a = 2.4 * i + k
            v = np.array([math.cos(a), math.sin(a), 0])
            up = 0.35 + 0.9 * min(1, f)
            d = v + Z * up
            d /= np.linalg.norm(d)
            sd = np.cross(d, Z)
            sd /= np.linalg.norm(sd)
            nn = np.cross(sd, d)
            nn = nn if nn[2] > 0 else -nn
            ln = 0.30 * RNG.uniform(0.75, 1.15)
            b = q + (e - q) * f + v * 0.02
            c = tone(RNG.choice(c0), 0.12, 0.03)
            rib = [b + d * ln * u - Z * 0.10 * ln * u * u for u in (0.0, 0.3, 0.72, 1.0)]
            wd = (0.012, 0.27 * ln, 0.40 * ln, 0.05)
            for sg in (1, -1):
                for m_ in range(3):
                    qd = [rib[m_], rib[m_] + sd * sg * wd[m_] + nn * wd[m_] * 0.3, rib[m_ + 1] + sd * sg * wd[m_ + 1] + nn * wd[m_ + 1] * 0.3, rib[m_ + 1]]
                    G.poly("Leaf", qd, c, 0.1, want=nn)
                    G.poly("Leaf", [w - nn * 0.0012 for w in qd], c * 0.8, 0.1, want=-nn)


def _dir_flat():
    t = RNG.uniform(0, 2 * PI)
    return np.array([math.cos(t), math.sin(t), 0.0])


def agave(x, y, z, r=0.42, n=26, colour=(128, 158, 132)):
    for k in range(n):
        t, el = 2.4 * k, 0.25 + 1.1 * (k / n)
        o = np.array([math.cos(t) * math.cos(el), math.sin(t) * math.cos(el), math.sin(el)])
        s = np.cross(o, Z)
        s /= np.linalg.norm(s)
        nn = np.cross(s, o)
        nn = nn if nn[2] > 0 else -nn
        p = np.array([x, y, z])
        c = tone(colour, 0.12, 0.03)
        ln = r * RNG.uniform(0.85, 1.1)
        pts = [(0.0, 0.028), (0.45, 0.04), (0.8, 0.022), (1.0, 0.001)]
        for (u0, w0), (u1, w1) in zip(pts[:-1], pts[1:]):
            q = [p + o * ln * u0 - s * w0, p + o * ln * u0 + s * w0, p + o * ln * u1 + s * w1, p + o * ln * u1 - s * w1]
            G.poly("Leaf", q, c, 0.1, want=nn)
            G.poly("Leaf", [v - nn * 0.002 for v in q], c * 0.85, 0.1, want=-nn)


def hanging(x, y, z):
    """A woven lantern with a fern over it, hung from the porch ceiling."""
    tube("Enamel", [(x, y, C0), (x, y, z + 0.55)], 0.006, (60, 54, 46), 0.6, 5)
    clump((x, y, z + 0.40), 0.21, 0.21, 0.17, 110, 0.13, greens=[(64, 104, 44), (84, 128, 54), (52, 84, 38)])
    lathe("Enamel", (x, y), [(0.0, z - 0.10), (0.09, z - 0.10), (0.11, z - 0.02), (0.11, z + 0.12), (0.07, z + 0.20), (0.0, z + 0.20)], (206, 170, 110), 0.8, 12)
    for k in range(4):                                                               # its light through the weave
        lathe("Neon", (x, y), [(0.1125, z - 0.015 + 0.034 * k), (0.1125, z + 0.003 + 0.034 * k)], (255, 196, 120), 0.35, 12)


def porch():
    st0, st1 = M.PORCH["stair"]
    top_, side_ = (178, 150, 134), M.PEACH
    F2 = FLOOR
    slab([(PX, PY - 0.10), (st0, PY - 0.10), (st0, PB + 0.02), (PX, PB + 0.02)], 0.0, F2, top_, side_, "Stucco", 0.2, 0.012)
    slab([(st1, PY - 0.10), (W + 0.10, PY - 0.10), (W + 0.10, PB), (st1, PB)], 0.0, F2, top_, side_, "Stucco", 0.2, 0.012)
    n, tr = 3, 0.31
    for k in range(n):                                                             # steps cut into the porch
        z = F2 * (k + 1) / n
        y = PY - 0.10 + tr * k
        y1 = PB + 0.02 if k == n - 1 else y + tr + 0.02
        box("Stone", (st0, y, z - F2 / n), (st1, y1, z), (170, 128, 106), 0.25, "yZ")
        tube("Stone", [(st0, y + 0.004, z - 0.012), (st1, y + 0.004, z - 0.012)], 0.012, (196, 160, 138), 0.2, 6)
    tiles(PX + 0.02, PY + 0.2, W - 0.02, PB, F2 + 0.004, 0.42, ((186, 158, 140), (178, 148, 130), (194, 168, 150)), 0.006, lambda x, y: x < st0 - 0.2 or x > st1 + 0.2 or y > PY + 0.95)
    # balusters: front in two parts, the return along 9th Street, the left end
    balustrade(PX, st0, True, PY + 0.03)
    balustrade(st1, W + 0.09, True, PY + 0.03, (0.34, 0.0))
    balustrade(PY - 0.09, PB, False, W - 0.025, (0.36, 0.36))
    balustrade(PY + 0.10, PB, False, PX + 0.09, (0.3, 0.2))
    for x, y, r in ((0.30, 0.34, 0.25), (5.25, 0.34, 0.25), (8.40, 0.34, 0.25), (13.50, 0.40, 0.30)):
        cyl("Stucco", x, y, r, F2, C0, M.PEACH, 0.12, sides=32, caps="")
        m = 20
        for k in range(m):
            t = 2 * PI * k / m
            c = np.array([x + r * math.cos(t), y + r * math.sin(t)])
            tube("Stucco", [(*c, F2 + 0.16), (*c, C0 - 0.10)], r * 0.125, M.PEACH, 0.12, 6, caps=False)
        lathe("Stucco", (x, y), [(r * 1.18, F2), (r * 1.18, F2 + 0.13), (r * 1.1, F2 + 0.16), (r, F2 + 0.17)], (186, 96, 70), 0.14, 32)
        lathe("Stucco", (x, y), [(r, C0 - 0.12), (r * 1.17, C0 - 0.09), (r * 1.17, C0)], M.PEACH, 0.12, 32)
    # the wall behind: pink stucco, purple frames, the lobby doors in the middle
    B = Path.plan([(PX, PB), (W, PB)], closed=False)
    s = lambda x: x - PX  # noqa: E731
    pink = (232, 168, 186)                                                          # (rosy under the porch's lights: A)
    wins = [(s(1.40), s(2.74), F2 + 0.78, 3.35), (s(3.22), s(4.56), F2 + 0.78, 3.35), (s(8.74), s(10.30), F2 + 0.78, 3.35), (s(10.75), s(12.25), F2 + 0.12, 3.35)]
    doors = (s(5.75), s(7.95), F2, 3.40)
    bar = (s(-1.05), s(-0.05), F2 + 0.95, 3.10)
    wall(B, 0, B.length, 0, C0, wins + [doors, bar], pink, foot=False, drips=())
    purple = (150, 96, 186)
    for h in wins:
        reveal(B, h, 0.12, pink)
        f = B.facet(h[0], h[1], -0.11)
        fixed(f, 0, f.L, h[2], h[3], 2, 1, room(True, "curtain"), purple)
        box_s(B, h[0] - 0.10, h[0], h[2] - 0.1, h[3] + 0.1, 0, 0.03, "Enamel", purple, 0.45)
        box_s(B, h[1], h[1] + 0.10, h[2] - 0.1, h[3] + 0.1, 0, 0.03, "Enamel", purple, 0.45)
        box_s(B, h[0], h[1], h[3], h[3] + 0.1, 0, 0.03, "Enamel", purple, 0.45)
        box_s(B, h[0], h[1], h[2] - 0.1, h[2], 0, 0.05, "Enamel", purple, 0.45)
    reveal(B, doors, 0.15, pink)
    f = B.facet(doors[0], doors[1], -0.14)
    doors_(f, 0, f.L, F2, doors[3], 3, 0.55, (238, 236, 230), alpha=room(True, "dark"))
    reveal(B, bar, 0.45, (120, 60, 70))                                             # the bar's hatch
    f = B.facet(bar[0], bar[1], -0.45)
    f.quad("Stucco", 0, f.L, bar[2], bar[3], 0, (96, 52, 62), 0.2)
    for z in (bar[2] + 0.35, bar[2] + 0.75, bar[2] + 1.15):
        f.box("Enamel", 0.03, f.L - 0.03, z, z + 0.03, 0.02, 0.26, (236, 232, 226), 0.5)
        for k in range(8):
            p = f.at(0.09 + k * (f.L - 0.18) / 7, 0, 0.14)
            cyl("Enamel", p[0], p[1], 0.03, z + 0.03, z + RNG.uniform(0.16, 0.27), RNG.choice([(196, 44, 40), (236, 200, 120), (90, 130, 80), (210, 220, 222), (150, 80, 40)]), 0.15, sides=8)
    f = B.facet(s(12.42), s(12.80), 0.0)
    sign("860", f.place(0.02, 2.42, 0.01), 0.22, 0.34, "Futura.ttc", face=(150, 60, 48), depth=0.02)
    # the low block in the side yard the porch's left end leans on (est)
    box("Stucco", (PX, PB, -0.35), (0.0, PB + 2.2, C0 - 0.001), M.PEACH, 0.2, "xZY")
    box("Stucco", (PX, PY - 0.10, -0.35), (W, PB, 0.001), M.PEACH, 0.2, "xyX")
    # tables on the porch
    for x, y, t in ((-0.75, -0.55, 0.0), (1.55, -0.60, 0.1), (3.75, -0.55, -0.1), (10.0, -0.55, 0.05), (12.25, -0.62, 0.0), (2.2, 1.10, 0.0), (10.2, 1.08, 0.0)):
        dining(x, y, F2 + 0.004, t)
    for x, y, hh in ((0.75, 0.9, 1.5), (4.9, -0.95, 1.4), (5.05, 1.35, 1.7), (8.75, 1.25, 1.7), (11.3, 0.35, 1.9), (12.5, 0.55, 1.6), (13.0, -0.85, 1.2)):
        fig(x, y, F2, hh, 0.42, (236, 232, 224))
    broadleaf(12.75, 1.2, F2, 1.3, 9, (70, 112, 54))
    for x, y in ((0.0, -0.75), (1.9, -0.75), (3.9, -0.75), (6.4, -0.75), (8.9, -0.75), (10.9, -0.75)):
        hanging(x, y, 2.75)
    for x in (4.55, 9.15, 12.9):                                                     # black fans
        f = Facet((x - 0.25, 0.62), (x + 0.25, 0.62))
        tube("Enamel", [(x, 0.66, F2), (x, 0.66, 2.05)], 0.02, (34, 34, 36), 0.4, 8)
        lathe("Enamel", (x, 0.66), [(0.2, F2), (0.2, F2 + 0.03), (0.03, F2 + 0.06), (0.0, F2 + 0.06)], (34, 34, 36), 0.4, 14)
        for rr in (0.28, 0.19, 0.10):
            tube("Enamel", [f.at(0.25 + rr * math.cos(t), 2.05 + rr * math.sin(t), 0.06) for t in np.linspace(0, 2 * PI, 21)[:-1]], 0.006, (34, 34, 36), 0.4, 5, True)
        for k in range(4):
            t = PI / 2 * k + 0.4
            f.poly("Enamel", [(0.25, 2.05, 0.03), (0.25 + 0.24 * math.cos(t), 2.05 + 0.24 * math.sin(t), 0.03), (0.25 + 0.24 * math.cos(t + 0.7), 2.05 + 0.24 * math.sin(t + 0.7), 0.05)], (60, 60, 62), 0.4)
            f.poly("Enamel", [(0.25, 2.05, 0.0296), (0.25 + 0.24 * math.cos(t), 2.05 + 0.24 * math.sin(t), 0.0296), (0.25 + 0.24 * math.cos(t + 0.7), 2.05 + 0.24 * math.sin(t + 0.7), 0.0496)], (60, 60, 62), 0.4, want=(0, 0, -1))


def terrace():
    """The cafe on the sidewalk (pano A, D: August 2026)."""
    for x in (-1.40, 1.91, 5.23, 8.42, 11.36):                                      # (their tips: A)
        umbrella(x, -3.0, 0.03, 1.56, 2.48, (240, 242, 234), 0.18, (226, 226, 222), square=True)
    for x, y, t in ((-1.35, -2.35, 0.0), (-0.3, -3.9, 0.0), (1.9, -3.75, 0.1), (3.8, -4.15, -0.1), (2.0, -2.35, 0.0), (4.35, -2.55, 0.1), (10.1, -2.4, 0.0), (10.5, -4.1, 0.1), (11.9, -2.75, 0.0)):
        dining(x, y, 0.03, t)
    for x, y, h in ((0.55, -2.85, 1.2), (3.15, -2.75, 1.35), (5.45, -2.0, 1.3), (8.85, -2.0, 1.3), (13.35, -1.98, 1.25), (13.3, -3.5, 1.1)):
        fig(x, y, 0.03, h)
    agave(-1.75, -4.1, 0.72, 0.62, 34, (112, 142, 104))                              # the big round pot at the left end
    lathe("Stone", (-1.75, -4.1), [(0.16, 0.03), (0.30, 0.22), (0.34, 0.45), (0.27, 0.66), (0.31, 0.72), (0.0, 0.72)], (150, 146, 136), 0.3, 20)
    # the white box planter that closes the terrace at the corner: agave and bougainvillea
    rbox("Stucco", (12.95, -3.15, 0.03), (13.60, -2.25, 0.82), IVORY, 0.16, 0.015)
    agave(13.28, -2.70, 0.84, 0.55, 30)
    for dy in (-0.34, 0.34):
        clump((13.52, -2.70 + dy, 0.76), 0.15, 0.18, 0.24, 130, 0.07, greens=[(70, 104, 48), (92, 126, 58), (58, 88, 40)])
        clump((13.52, -2.70 + dy, 0.80), 0.17, 0.20, 0.27, 190, 0.034, greens=[(214, 46, 96), (232, 70, 120), (190, 36, 80)])
    # steel menu board, easel, host stand, valet sign
    f = Facet((5.55, -3.95), (6.26, -4.18))
    f.box("Enamel", 0, 0.75, 0.12, 2.05, -0.05, 0.05, (176, 178, 178), 0.25, "oilrTB")
    f.quad("Enamel", 0.10, 0.65, 0.75, 1.92, 0.052, (246, 244, 236), 0.4)
    f.quad("Enamel", 0.32, 0.43, 1.78, 1.88, 0.054, (238, 120, 60), 0.4)
    for r in range(6):
        for c in range(2):
            u = 0.14 + 0.25 * c
            f.quad("Enamel", u, u + 0.10, 0.84 + r * 0.155, 0.94 + r * 0.155, 0.054, RNG.choice([(196, 110, 60), (150, 160, 80), (226, 170, 90), (180, 60, 50)]), 0.4)
            for k in range(2):
                f.quad("Enamel", u + 0.115, u + 0.115 + RNG.uniform(0.05, 0.10), 0.87 + r * 0.155 + 0.035 * k, 0.88 + r * 0.155 + 0.035 * k, 0.054, (80, 76, 72), 0.5)
    for u in (0.06, 0.69):
        f.box("Enamel", u - 0.03, u + 0.03, 0.05, 0.12, -0.30, 0.30, (130, 132, 132), 0.3, "oilrTB")
    f = Facet((12.75, -4.35), (13.15, -3.95))
    f.box("Enamel", 0, f.L, 0.95, 1.72, -0.02, 0.02, (236, 214, 120), 0.4, "oilrTB")
    f.quad("Enamel", 0.04, f.L - 0.04, 0.99, 1.68, 0.022, (244, 244, 240), 0.4)
    for k in range(9):
        f.quad("Enamel", 0.09, f.L - 0.09 - 0.05 * (k % 3), 1.05 + 0.066 * k, 1.075 + 0.066 * k, 0.024, ((70, 90, 110), (206, 90, 80))[k % 4 == 0], 0.5)
    for u in (0.03, f.L - 0.03):
        f.tube("Enamel", [(u, 0.03, 0.12), (u, 1.72, -0.02)], 0.014, (236, 214, 120), 0.4, 6)
    f.tube("Enamel", [(f.L / 2, 0.03, -0.42), (f.L / 2, 1.6, -0.03)], 0.014, (236, 214, 120), 0.4, 6)
    lathe("Enamel", (8.9, -3.55), [(0.36, 0.03), (0.40, 0.08), (0.40, 0.98), (0.37, 1.02), (0.45, 1.03), (0.45, 1.07), (0.0, 1.08)], (150, 112, 76), 0.8, 28)
    for k in range(28):
        t = 2 * PI * k / 28
        for z in np.arange(0.10, 0.96, 0.10):
            col = tone((172, 132, 92), 0.15)                                         # a strand: proud in the middle, its ends inside the barrel
            for (e0, r0), (e1, r1) in (((-0.11, 0.394), (0.0, 0.411)), ((0.0, 0.411), (0.11, 0.394))):
                q = [(8.9 + r * math.cos(t + e), -3.55 + r * math.sin(t + e), zz) for e, r, zz in ((e0, r0, z), (e1, r1, z), (e1, r1, z + 0.06), (e0, r0, z + 0.06))]
                G.poly("Enamel", q, col, 0.85, want=(math.cos(t), math.sin(t), 0))
            for zz, up in ((z, -1), (z + 0.06, 1)):                                  # closed above and below
                G.poly("Enamel", [(8.9 + r * math.cos(t + e), -3.55 + r * math.sin(t + e), zz) for e, r in ((-0.11, 0.394), (0.0, 0.411), (0.11, 0.394))], col, 0.85, want=(0, 0, up))
    f = Facet((8.3, -4.95), (8.85, -4.95))
    f.box("Enamel", 0, 0.55, 0.62, 1.28, -0.015, 0.015, (244, 246, 248), 0.4, "oilrTB")
    sign("VALET", f.place(0.07, 0.96, 0.015), 0.13, 0.41, face=(44, 74, 130), depth=0.004, sw=0.17)
    sign("ONLY", f.place(0.11, 0.78, 0.015), 0.12, 0.33, face=(44, 74, 130), depth=0.004, sw=0.17)
    tube("Enamel", [(8.575, -4.95, 0.03), (8.575, -4.95, 0.62)], 0.02, (60, 60, 62), 0.4, 8)
    lathe("Enamel", (8.575, -4.95), [(0.22, 0.03), (0.22, 0.06), (0.03, 0.09), (0.0, 0.09)], (60, 60, 62), 0.5, 16)


BED = (5.7, -8.7, 15.2, -5.9)           # the tree bed at the kerb, x0, y0, x1, y1 (A x D)
HEDGE = M.HEDGE        # the palm's hedge bed on 9th Street (D)


def off_the_sign():
    """clear(x, y, z) for the fig: no leaf in a wall, nor between pano A's camera and the front sign."""
    q, e = M.SIGN_FRONT, M.CAMERAS["A"]["eye"]

    def clear(x, y, z):
        if y > -0.45 or (y > -2.1 and z < 4.8):
            return True
        t = (q["y"] - e[1]) / max(y - e[1], 0.3)
        return y > e[1] + 0.3 and q["x0"] - 0.3 < e[0] + (x - e[0]) * t < q["x1"] + 0.3 and q["z0"] - 0.25 < e[2] + (z - e[2]) * t < q["z0"] + q["h"] + 0.25
    return clear


def grounds():
    kx = lambda y: float(deco.kerb_x(M, y) or 18.0)  # noqa: E731
    inbed = lambda x, y, e=0.0: any(b[0] - e < x < b[2] + e and b[1] - e < y < b[3] + e for b in (BED, HEDGE))  # noqa: E731
    c = M.WALK
    x0, yb = M.LOT[0], PY - 0.09
    size = 0.76
    ky = lambda x: float(deco.kerb_y(M, x) or -9.2)  # noqa: E731
    # the front, x0 to W, then the 9th Street side and the corner between, all to the game's kerbs
    walk_to_kerb(x0, W, yb, c, size, keep=lambda x, y: not inbed(x, y, 0.2))
    def cell(q, col=c, k=0.05):
        m = (sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4)
        if inbed(*m, 0.2):
            return
        G.poly("Stone", [(*p, 0.018) for p in q], L(col) * 0.4, 0.3, want=Z)
        G.poly("Stone", [(p[0] + (0.004 if p[0] < m[0] else -0.004), p[1] + (0.004 if p[1] < m[1] else -0.004), 0.03) for p in q], tone(col, k, 0.012), 0.2, uvo=(RNG.random(), RNG.random()), want=Z)
    yellow = (222, 176, 52)
    n = round((D - yb) / size)
    for j in range(n):
        a, b = yb + (D - yb) * j / n, yb + (D - yb) * (j + 1) / n
        ka, kb = kx(a), kx(b)
        m = max(1, round((ka - 0.15 - W) / size))
        for i in range(m):
            f0, f1 = i / m, (i + 1) / m
            cell([(W + (ka - 0.15 - W) * f0, a), (W + (ka - 0.15 - W) * f1, a), (W + (kb - 0.15 - W) * f1, b), (W + (kb - 0.15 - W) * f0, b)])
        col = tone(yellow if a < 9.5 else (186, 182, 172), 0.05)
        G.poly("Stone", [(ka - 0.15, a, 0.03), (ka, a, 0.03), (kb, b, 0.03), (kb - 0.15, b, 0.03)], col, 0.2, want=Z)
        G.poly("Stone", [(ka, a, -0.14), (kb, b, -0.14), (kb, b, 0.03), (ka, a, 0.03)], col * 0.9, 0.3, want=(1, 0, 0))
        G.poly("Stone", [(ka - 0.15, a, 0.0), (kb - 0.15, b, 0.0), (kb - 0.15, b, 0.03), (ka - 0.15, a, 0.03)], col * 0.8, 0.3, want=(-1, 0, 0))
    G.poly("Stone", [(x0, yb, -0.14), (x0, ky(x0), -0.14), (x0, ky(x0), 0.018), (x0, yb, 0.018)], c, 0.3, want=(-1, 0, 0))      # the paving's left end
    ka = kx(D)
    G.poly("Stone", [(W, D, -0.14), (ka, D, -0.14), (ka, D, 0.018), (W, D, 0.018)], c, 0.3, want=(0, 1, 0))      # its end at the alley
    G.poly("Stone", [(ka - 0.15, D, 0.018), (ka, D, 0.018), (ka, D, 0.03), (ka - 0.15, D, 0.03)], (186, 182, 172), 0.3, want=(0, 1, 0))      # and the kerbs' ends
    G.poly("Stone", [(x0, ky(x0) + 0.15, 0.018), (x0, ky(x0), 0.018), (x0, ky(x0), 0.03), (x0, ky(x0) + 0.15, 0.03)], (186, 182, 172), 0.3, want=(-1, 0, 0))
    def corner(r):
        """The rounded kerb at the corner."""
        X, Y = kx(yb), ky(W + 2)
        cx, cy = X - r, Y + r
        nx, ny = max(1, round((cx - W) / size)), max(1, round((yb - cy) / size))
        for i in range(nx):
            a, b = W + (cx - W) * i / nx, W + (cx - W) * (i + 1) / nx
            for j in range(max(1, round((yb - Y - 0.15) / size))):
                m = max(1, round((yb - Y - 0.15) / size))
                p, q = Y + 0.15 + (yb - Y - 0.15) * j / m, Y + 0.15 + (yb - Y - 0.15) * (j + 1) / m
                cell([(a, p), (b, p), (b, q), (a, q)])
            col = tone(yellow, 0.05)
            G.poly("Stone", [(a, Y, 0.03), (b, Y, 0.03), (b, Y + 0.15, 0.03), (a, Y + 0.15, 0.03)], col, 0.2, want=Z)
            G.poly("Stone", [(a, Y, -0.14), (b, Y, -0.14), (b, Y, 0.03), (a, Y, 0.03)], col * 0.9, 0.3, want=(0, -1, 0))
            G.poly("Stone", [(a, Y + 0.15, 0.0), (b, Y + 0.15, 0.0), (b, Y + 0.15, 0.03), (a, Y + 0.15, 0.03)], col * 0.8, 0.3, want=(0, 1, 0))
        for j in range(ny):
            a, b = cy + (yb - cy) * j / ny, cy + (yb - cy) * (j + 1) / ny
            m = max(1, round((X - 0.15 - cx) / size))
            for i in range(m):
                p, q = cx + (X - 0.15 - cx) * i / m, cx + (X - 0.15 - cx) * (i + 1) / m
                cell([(p, a), (q, a), (q, b), (p, b)])
            col = tone(yellow, 0.05)
            G.poly("Stone", [(X - 0.15, a, 0.03), (X, a, 0.03), (X, b, 0.03), (X - 0.15, b, 0.03)], col, 0.2, want=Z)
            G.poly("Stone", [(X, a, -0.14), (X, b, -0.14), (X, b, 0.03), (X, a, 0.03)], col * 0.9, 0.3, want=(1, 0, 0))
            G.poly("Stone", [(X - 0.15, a, 0.0), (X - 0.15, b, 0.0), (X - 0.15, b, 0.03), (X - 0.15, a, 0.03)], col * 0.8, 0.3, want=(-1, 0, 0))
        m = 8
        for i in range(m):
            t0, t1 = -PI / 2 + PI / 2 * i / m, -PI / 2 + PI / 2 * (i + 1) / m
            at = lambda rr, t: (cx + rr * math.cos(t), cy + rr * math.sin(t))  # noqa: E731
            for ra, rb in ((0.0, r * 0.31), (r * 0.31, r * 0.62), (r * 0.62, r - 0.15)):
                q = [at(ra, t0), at(rb, t0), at(rb, t1), at(ra, t1)]
                q = q[1:] + q[:1] if ra else q[:3]
                G.poly("Stone", [(*p, 0.028) for p in q], tone(c, 0.04), 0.2, want=Z)
            col = tone(yellow, 0.05)
            G.poly("Stone", [(*at(r - 0.15, t0), 0.03), (*at(r, t0), 0.03), (*at(r, t1), 0.03), (*at(r - 0.15, t1), 0.03)], col, 0.2, want=Z)
            G.poly("Stone", [(*at(r, t0), -0.14), (*at(r, t1), -0.14), (*at(r, t1), 0.03), (*at(r, t0), 0.03)], col * 0.9, 0.3, want=(math.cos(t0), math.sin(t0), 0))
            G.poly("Stone", [(*at(r - 0.15, t0), 0.0), (*at(r - 0.15, t1), 0.0), (*at(r - 0.15, t1), 0.03), (*at(r - 0.15, t0), 0.03)], col * 0.8, 0.3, want=(-math.cos(t0), -math.sin(t0), 0))
    # The real corner's radius is about 2.6; the game's is square and would show outside it, so 1.0. The first
    # round only draws the same random numbers as before, to keep the hedge and the tree as they were.
    poly, G.poly = G.poly, lambda *a, **k: None
    corner(2.6)
    G.poly = poly
    then = RNG.bit_generator.state if hasattr(RNG, "bit_generator") else RNG.getstate()
    corner(1.0)
    if hasattr(RNG, "bit_generator"):
        RNG.bit_generator.state = then
    else:
        RNG.setstate(then)
    # the beds
    for b in (BED, HEDGE):
        e = 0.24
        box("Ground", (b[0] - e, b[1] - e, 0.0), (b[2] + e, b[3] + e, 0.045), (150, 128, 104), 0.95, "Z")
        o, k = 0.62, 0.05                                   # a concrete rim, wide enough to cover the cut tiles' edge
        for x0_, y0_, x1_, y1_ in ((b[0] - o, b[1] - o, b[2] + o, b[1] - e + k), (b[0] - o, b[3] + e - k, b[2] + o, b[3] + o), (b[0] - o, b[1] - e, b[0] - e + k, b[3] + e), (b[2] + e - k, b[1] - e, b[2] + o, b[3] + e)):
            G.poly("Stone", [(x0_, y0_, 0.034), (x1_, y0_, 0.034), (x1_, y1_, 0.034), (x0_, y1_, 0.034)], tone(c, 0.05), 0.3, want=Z)
    hedge(HEDGE[0], HEDGE[1], HEDGE[2], HEDGE[3], 0.03, 0.42, 150, 0.09)
    q = M.FIG
    tree(q["x"], q["y"], q["h"], q["spread"], stems=7, trunk=0.26, fork=0.36, kind="broad", size=0.38, depth=q["depth"], lobes=32, lean=q["lean"], bark=(116, 102, 86),
         greens=[(156, 178, 60), (186, 198, 74), (130, 158, 54), (98, 128, 44), (204, 196, 88)], cover=1.8, clear=off_the_sign(), rough=0.36)
    for x, y, h, lean, fr in (M.PALM, M.PALM_FIG, M.PALM_LEFT):
        coconut(x, y, h, lean, fr)
    for x, y, s in ((10.75, -7.35, 0.50), (10.05, -8.15, 0.36), (8.2, -8.05, 0.30)):            # the rocks
        lathe("Stone", (x, y), [(s, 0.0), (s * 1.05, s * 0.3), (s * 0.7, s * 0.72), (0.0, s * 0.8)], (122, 116, 106), 0.6, 9)
    # the yellow hydrant and the lamp post on 9th Street (D)
    for prof, cc in (([(0.15, 0.03), (0.15, 0.08), (0.10, 0.10), (0.10, 0.56), (0.13, 0.58), (0.13, 0.62), (0.09, 0.72), (0.03, 0.78), (0.03, 0.84), (0.0, 0.84)], (238, 192, 36)),):
        lathe("Enamel", M.HYDRANT, prof, cc, 0.4, 16)
    for t in (0.0, PI / 2, PI):
        o = np.array([math.cos(t + 2.6), math.sin(t + 2.6), 0])
        tube("Enamel", [np.array([*M.HYDRANT, 0.44]) + o * 0.08, np.array([*M.HYDRANT, 0.44]) + o * 0.19], 0.05, (238, 192, 36), 0.4, 10)
    lx, ly, lz = M.LAMP_POST                                                          # concrete, on a square foot
    for (r0, z0), (r1, z1) in (((0.27, 0.03), (0.19, 0.60)), ((0.19, 0.60), (0.12, 0.66))):
        for a in range(4):
            t = lambda r, k: (lx + r * 1.0 * (1 if k % 4 in (0, 3) else -1), ly + r * (1 if k % 4 in (0, 1) else -1))  # noqa: E731
            q = [(*t(r0, a), z0), (*t(r0, a + 1), z0), (*t(r1, a + 1), z1), (*t(r1, a), z1)]
            m = np.mean(q, axis=0)
            G.poly("Stone", q, tone((206, 202, 194), 0.03), 0.4, want=(m[0] - lx, m[1] - ly, 0.1))
    G.poly("Stone", [(lx - 0.121, ly - 0.121, 0.659), (lx + 0.121, ly - 0.121, 0.659), (lx + 0.121, ly + 0.121, 0.659), (lx - 0.121, ly + 0.121, 0.659)], (206, 202, 194), 0.4, want=Z)
    lathe("Stone", (lx, ly), [(0.112, 0.62), (0.112, 0.9), (0.105, 2.6), (0.118, 2.62), (0.118, 2.68), (0.10, 2.70), (0.070, lz), (0.0, lz)], (204, 200, 192), 0.4, 16)
    tube("Enamel", [(lx, ly, lz - 0.25), (lx + 0.9, ly, lz + 0.12), (lx + 1.7, ly, lz + 0.16)], 0.032, (186, 188, 186), 0.5, 8)
    rbox("Enamel", (lx + 1.5, ly - 0.12, lz + 0.09), (lx + 2.2, ly + 0.12, lz + 0.22), (176, 178, 176), 0.5, 0.03, True)


def model():
    for part in (walls, ledges, canopy, top, signs, porch, terrace, grounds):
        part()
        if os.environ.get("WT_COUNT"):
            print("COUNT line", part.__name__, G.count())


V = standard_views(W, H, D)
V["day"] = dict(eye=(W + 15.5, -14.5, 1.7), at=(W * 0.70, 3.0, 6.8), fov=52)
V["front"] = dict(eye=(W / 2, -36.0, 4.6), at=(W / 2, 0, 8.0), fov=31)
V["street"] = dict(eye=(-4.5, -8.1, 1.7), at=(9.0, 0.4, 4.6), fov=66)     # (past the left palm)
V["close"] = dict(eye=(W + 4.6, -7.6, 1.65), at=(W - 3.4, 0.6, 3.6), fov=60)
V["ninth"] = dict(eye=(W + 14.0, 9.0, 2.0), at=(W, 17.0, 6.0), fov=84)
V["ninth_street"] = dict(eye=(W + 3.4, 24.0, 1.65), at=(W + 0.4, 4.0, 4.2), fov=66)
V["lantern"] = dict(eye=(W + 13.0, -14.0, 7.0), at=(M.LANTERN[0], M.LANTERN[1], 13.6), fov=22)
V["porch"] = dict(eye=(1.0, -8.6, 1.65), at=(6.6, 0.0, 2.0), fov=52)
V["left"] = dict(eye=(-17.0, -19.0, 9.0), at=(4.0, 6.0, 6.5), fov=46)
V["aerial"] = dict(eye=(W + 20.0, -24.0, 31.0), at=(W * 0.5, 12.0, 6.0), fov=40)
V["back"] = dict(eye=(W * 0.4 + 9.0, D + 17.0, 13.0), at=(W * 0.5, D - 2, 5.5), fov=52)
V["over"] = dict(eye=(W * 0.5 - 24.0, 20.0, 34.0), at=(W * 0.5, 18.0, 6.0), fov=55)
V["sign"] = dict(eye=(4.2, -5.2, 4.9), at=(5.2, 0.0, 4.75), fov=50)
V["terrace_top"] = dict(eye=(6.5, -7.5, 8.5), at=(6.5, -2.0, 0.6), fov=80)
V["roof"] = dict(eye=(4.0, 14.0, 17.5), at=(11.0, 2.0, 13.0), fov=70)
V["match"] = M.CAMERAS["D"]
V["match_front"] = M.CAMERAS["A"]
V["match_porch"] = M.CAMERAS["A_porch"]
V["match_ninth"] = M.CAMERAS["S2"]
V["match_door"] = M.CAMERAS["S1"]
V["match_air"] = M.CAMERAS["B"]
V["match_lantern"] = M.CAMERAS["B_lantern"]
run(model, V)
