"""The blocks round Collins Avenue and 12th Street, Miami Beach, The Marlin's
neighbours: every building OpenStreetMap has there, at its real footprint, in
one model, with the paving between them. Simpler than a landmark, so that the
street is built up round one.

Where things come from:
  - footprints and streets: OpenStreetMap (osm_block.py, blocks/collins_12th.json,
    (c) OpenStreetMap contributors, ODbL);
  - heights: OpenStreetMap's where it has them ("osm" below); otherwise Miami-
    Dade County's roof heights ("county", blocks/collins_12th_heights.json, from
    its BuildingFootprint_UBIDFolio layer) where its outline is that building's;
    otherwise counted in storeys from street-level imagery of August 2026
    ("seen"; looked at, not copied), or a typical two or three storeys (a guess);
  - fronts, colours and signs: the same imagery, for the buildings in STYLES;
    the rest are plain Art Deco in the district's pastels.

The frame: x north along Collins Avenue, y west into the lots, from The Marlin's
own front corner at 12th Street.
"""
import json
import math
import os

import numpy as np

from facades import (DARK_FRAME, FRAME, WARM, Edge, area, awning, clean, clip, face, glaze, holed, inside, lamp,
                     obox, railing, roof, sign, spread, strip)
from kit import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "blocks", "collins_12th.json")))
# The county's heights by OSM id: {"h": m, "floors": n or 0}.
_HEIGHTS = os.path.join(HERE, "blocks", "collins_12th_heights.json")
COUNTY = json.load(open(_HEIGHTS))["heights"] if os.path.exists(_HEIGHTS) else {}
ORIGIN = np.array(DATA["origin"], float)
A, B = np.array(DATA["a"], float), np.array(DATA["b"], float)


def local(x, z):
    d = np.array([x, z]) - ORIGIN
    return np.array([float(d @ A), float(d @ B)])


# --- How build.py places it ----------------------------------------------------
W = 1.0
D = 1.0
SITE = {"front_south": [float(v) for v in ORIGIN], "front_north": [float(v) for v in ORIGIN + A],
        "back_hint": [float(v) for v in ORIGIN + 40 * B]}
LOT = None          # (LOTS, FOOTPRINTS and CLEARS below, one per building)
FOOTPRINT = None
NEON_BRIGHTNESS = 9.0
PREVIEWS = {
    "corner": dict(eye=(-55, -38, 20.0), at=(20, 12, 5.0), fov=58, night=False),
    "above": dict(eye=(-150, -120, 160.0), at=(10, 40, 0.0), fov=52, night=False),
}

# --- Colours (sRGB) --------------------------------------------------------------
WHITE = (242, 241, 236)
CREAM = (240, 228, 196)
PASTELS = [(238, 236, 228), (242, 224, 196), (238, 206, 190), (204, 228, 214), (196, 216, 236), (244, 232, 180),
           (232, 214, 232), (228, 226, 218)]
TRIMS = [(120, 176, 196), (214, 136, 120), (140, 180, 150), (250, 250, 246), (196, 160, 210), (232, 178, 92)]
STONE = (222, 210, 182)      # keystone
BLUE = (164, 192, 236)       # the shops on 12th Street
BEIGE = (214, 198, 166)
TAN = (206, 172, 124)
TEAL = (44, 98, 96)
RED = (214, 34, 44)
PINK_PAVING = (200, 156, 142)
NEON_PINK = (255, 46, 190)
NEON_VIOLET = (128, 60, 255)
NEON_CYAN = (80, 226, 255)
NEON_WHITE = (214, 226, 255)

# --- The buildings seen (OSM way: how it looks) -------------------------------------
STYLES = {
    # North along Collins from The Marlin.
    255402051: dict(name="Surf Style", kind="glass", h=14.2, src="seen", wall=WHITE, sign=("SURF STYLE", RED, 0.95)),
    255402013: dict(name="The Webster", kind="webster", h=12.6, src="seen", wall=(246, 246, 242), trim=(232, 232, 226),
                    led=NEON_WHITE),
    435532156: dict(name="Kasa Impala", kind="deco", h=11.0, src="seen", wall=TAN, trim=(150, 92, 66), tile=True),
    255402160: dict(name="Kasa La Flora", kind="deco", wall=WHITE, trim=(214, 136, 120), led=NEON_PINK),
    # South of 12th Street.
    436033364: dict(name="1150 Collins", kind="balcony", h=17.7, src="osm", wall=BEIGE, trim=(232, 222, 198)),
    435748190: dict(name="Hotel Ocean", kind="deco", wall=WHITE, trim=(232, 232, 228), fins=True, led=NEON_CYAN,
                    ground="shop", awning=(30, 30, 34)),
    435847493: dict(name="1120 Collins", kind="deco", wall=CREAM, trim=(120, 176, 196), ground="shop",
                    awning=(150, 26, 34)),
    # Across Collins.
    640953799: dict(name="The Kent", kind="deco", wall=(236, 232, 222), trim=(150, 188, 156), led=NEON_VIOLET),
    827412349: dict(name="12th and Collins, south-east", kind="curved", h=16.0, src="seen", wall=(212, 214, 214),
                    ground="shop", upright=("SURF STYLE", NEON_WHITE)),
    # 12th Street and Washington Avenue.
    381111095: dict(name="1205 Washington", kind="stone", h=11.4, src="seen", wall=STONE, trim=(236, 226, 204),
                    awning=TEAL, sign=("MIAMI", (40, 40, 44), 0.75)),
    381111136: dict(name="12th Street shops", kind="shops", h=5.6, src="seen", wall=BLUE, trim=(238, 240, 244),
                    awning=(40, 82, 150)),
    381111129: dict(name="1141 Washington", kind="shops", h=5.6, src="seen", wall=(226, 222, 210), awning=(36, 36, 40)),
    381111124: dict(name="1127 Washington", kind="shops", h=8.4, src="seen", wall=(238, 210, 176), awning=(30, 110, 120)),
    381111121: dict(name="1121 Washington", kind="shops", h=5.8, src="seen", wall=WHITE, awning=(170, 30, 40)),
    381111131: dict(name="1131 Washington", kind="shops", h=5.8, src="seen", wall=(204, 228, 214), awning=(30, 30, 34)),
    381111126: dict(name="1259 Washington", kind="stone", h=10.5, src="seen", wall=(226, 214, 196), awning=(36, 36, 40)),
    436108380: dict(name="Old City Hall", kind="deco", wall=CREAM, trim=(176, 92, 60), tile=True),
}
# The new hotel at 12th and Collins' north-east corner keeps an older front: two
# parts, split at x (north) = SPLIT.
CORNER_NE = 827412348
SPLIT = 27.0
STYLES_NE = [
    dict(name="1201 Collins (the curved corner)", kind="curved", h=18.6, src="seen", wall=WHITE, ground="shop"),
    dict(name="1221 Collins (the older front)", kind="deco", h=11.6, src="seen", wall=CREAM, trim=(196, 108, 88),
         led=NEON_PINK),
]
# A surface car park (x0, y0, x1, y1): 1240 Collins, between Kasa La Flora and 13th Street.
CAR_PARK = (84.0, 0.0, 132.0, 40.0)


def landmark_lots():
    """The other landmarks' lots, as (centre, half sizes, axes): not ours to draw."""
    path = os.path.join(HERE, "..", "..", "Content", "Data", "landmarks.json")
    out = []
    for L in json.load(open(path))["landmarks"]:
        if L["name"] == "collins_12th" or not L.get("lot"):
            continue
        o, x, y, R = (np.array(L["origin"]), np.array(L["x"]), np.array(L["y"]), L["lot"])
        c = o + x * (R[0] + R[2]) / 2 + y * (R[1] + R[3]) / 2
        out.append((c, (R[2] - R[0]) / 2, (R[3] - R[1]) / 2, x, y))
    return out


def buildings():
    """[(id, ring in the frame, style)]: the landmarks left out, and a part of a
    building already there."""
    taken = landmark_lots()

    def landmark(p):
        return any(abs((p - c) @ x) < hw and abs((p - c) @ y) < hd for c, hw, hd, x, y in taken)

    found, parts = [], []
    for b in DATA["buildings"]:
        world = np.mean(np.array(b["xz"], float), 0)
        if landmark(world):
            continue
        ring = clean([local(x, z) for x, z in b["xz"]])
        if len(ring) < 3 or area(ring) < 20:
            continue
        (found if "building" in b["tags"] else parts).append((b["id"], ring, b["tags"]))
    for item in parts:
        middle = np.mean(item[1], 0)
        if not any(inside(middle, ring) for _, ring, _ in found):
            found.append(item)
    out = []
    for ident, ring, tags in found:
        if ident == CORNER_NE:
            for style, below in zip(STYLES_NE, (True, False)):
                half = clip(ring, 0, SPLIT, below)
                if len(half) >= 3:
                    out.append((ident, clean(half), dict(style)))
            continue
        style = dict(STYLES.get(ident, {}))
        style.setdefault("name", tags.get("name", ""))
        if "building:levels" in tags:
            style["levels"] = int(float(tags["building:levels"].split(";")[0]))
        measured = COUNTY.get(str(ident))
        if measured and "height" not in tags:
            style["h"], style["src"] = measured["h"], "county"
            if measured["floors"]:
                style["levels"] = measured["floors"]
        if "h" not in style:
            if "height" in tags:
                style["h"], style["src"] = float(tags["height"].split()[0]), "osm"
            elif "building:levels" in tags:
                style["h"], style["src"] = 3.3 * float(tags["building:levels"]) + 0.9, "osm levels"
            else:
                style["h"] = 4.8 if area(ring) < 90 else (8.2, 11.4, 8.2)[ident % 3]
                style["src"] = "guess"
        style.setdefault("kind", "shops" if style["h"] < 6 else "deco")
        style.setdefault("wall", PASTELS[(ident // 7) % len(PASTELS)])
        style.setdefault("trim", TRIMS[(ident // 11) % len(TRIMS)])
        out.append((ident, ring, style))
    return out


# --- Streets -----------------------------------------------------------------------
def streets():
    """[(a, b, half carriageway, sidewalk, alley, name)] in the frame."""
    out = []
    for s in DATA["streets"]:
        pts = [local(x, z) for x, z in s["xz"]]
        for a, b in zip(pts[:-1], pts[1:]):
            out.append((a, b, s["half"], s["walk"], s["kind"] == "service", s["name"]))
    return out


def toward_street(e, roads):
    """Whether a wall faces a street (not an alley) close in front of it."""
    mid = np.array(e.p(e.L / 2, 0)[:2])
    for a, b, half, walk, alley, _ in roads:
        if alley:
            continue
        d = b - a
        t = np.clip((mid - a) @ d / max(d @ d, 1e-9), 0, 1)
        to = a + d * t - mid
        dist = np.linalg.norm(to)
        if dist < half + walk + 9.0 and to @ e.n > 0.7 * dist:
            return True
    return False


# --- A building ----------------------------------------------------------------------
def build_one(m, ident, ring, style, others, roads):
    rng = np.random.default_rng((ident + int(abs(ring[0][0]) * 10)) % (2 ** 32))
    kind, H = style["kind"], style["h"]
    wall = style["wall"]
    trim = style.get("trim", WHITE)
    fine = np.linalg.norm(np.mean(ring, 0)) < 95
    parapet = 0.9
    shopped = style.get("ground") == "shop" or kind in ("shops", "stone", "glass", "curved")
    ground = 4.2 if shopped else 3.5
    if kind == "shops" and H < 6.5:
        floors, fh, ground = 0, 0.0, H - 1.4
    else:
        floors = style["levels"] - 1 if style.get("levels") else max(0, int(round((H - ground - parapet) / 3.2)))
        fh = (H - ground - parapet) / floors if floors else 0.0
        if not floors:
            ground = H - parapet
    top = ground + floors * fh

    def open_to_air(e, u):
        q = np.array(e.p(u, 0, 0.8)[:2])
        return not any(inside(q, other) for other in others)

    edges = [Edge(ring[i], ring[(i + 1) % len(ring)]) for i in range(len(ring))]
    fronts = [e for e in edges if e.L > 2.5 and toward_street(e, roads)]
    longest = max(fronts, key=lambda e: e.L) if fronts else None
    # The sign's wall: the one to Collins Avenue if there is one (it faces -y or +y).
    facing = [e for e in fronts if abs(e.n[1]) > 0.8]
    main = max(facing or fronts, key=lambda e: e.L) if fronts else None

    for e in edges:
        front = e in fronts
        L = e.L
        # --- The ground floor ---
        if front and shopped and L > 3.0:
            bays = [s for s in spread(L, 2.7 if kind != "glass" else 3.4, 0.4, 0.35) if open_to_air(e, sum(s) / 2)]
            sill, head = 0.3, ground - 1.0
            holed(m, e, 0, L, 0, ground, [(a, b, sill, head) for a, b in bays], wall, deep=0.3)
            for a, b in bays:
                glaze(m, e, a, b, sill, head, rng, fine, frame=DARK_FRAME if kind != "curved" else FRAME,
                      mullions=2, deep=0.3, lit=rng.random() < 0.8)
            if style.get("awning") and bays:
                for a, b in bays:
                    awning(m, e, a - 0.1, b + 0.1, head + 0.45, 1.25, style["awning"])
            if fine and bays:
                u0, u1 = bays[0][0], bays[-1][1]
                strip(m, e, u0, u1, ground - 0.12, 0.05, WARM)
                n = max(1, int((u1 - u0) / 7.0))
                for i in range(n):
                    lamp(m, e, u0 + (u1 - u0) * (i + 0.5) / n, head - 0.05 if not style.get("awning") else head - 0.2,
                         0.45, (u1 - u0) / n * 0.8, WARM, 260, 5.0)
        elif front and kind == "balcony":
            # Parking under the building, behind columns.
            bays = [s for s in spread(L, 3.6, 0.45, 0.3) if open_to_air(e, sum(s) / 2)]
            holed(m, e, 0, L, 0, ground, [(a, b, 0.02, ground - 0.55) for a, b in bays], wall, deep=1.2)
            for a, b in bays:
                face(m, e, a, b, 0.02, ground - 0.55, -1.2, "Stucco", (44, 42, 40), 0.9)
        else:
            bays = [s for s in spread(L, 1.3, 1.5, 0.7) if open_to_air(e, sum(s) / 2)] if ground >= 3.0 else []
            holed(m, e, 0, L, 0, ground, [(a, b, 1.1, min(2.7, ground - 0.4)) for a, b in bays], wall)
            for a, b in bays:
                glaze(m, e, a, b, 1.1, min(2.7, ground - 0.4), rng, fine and front)
        # --- The floors over it ---
        for k in range(floors):
            z0 = ground + k * fh
            width, gap, sill, tall, panes, deep = 1.5, 1.4, 0.95, 1.55, 2, 0.18
            if not front:
                width, gap = 1.2, 2.0
            elif kind == "glass":
                width, gap, sill, tall, panes = 3.2, 0.35, 0.35, fh - 0.7, 3
            elif kind == "curved":
                width, gap, sill, tall, panes = 2.6, 0.45, 0.25, fh - 0.75, 3
            elif kind == "stone":
                width, gap, sill, tall, panes = 1.15, 0.35, 0.55, fh - 1.1, 2
            elif kind == "balcony":
                width, gap, sill, tall, panes = 2.4, 1.3, 0.05, 2.35, 2
            elif kind == "webster":
                width, gap = 1.9, 1.5
            bays = [s for s in spread(L, width, gap, 0.55) if open_to_air(e, sum(s) / 2)]
            zs, zh = z0 + sill, z0 + min(sill + tall, fh - 0.2)
            holed(m, e, 0, L, z0, z0 + fh, [(a, b, zs, zh) for a, b in bays], wall, deep=deep)
            for a, b in bays:
                glaze(m, e, a, b, zs, zh, rng, fine and front, mullions=panes, deep=deep)
            if not front or L < 2.5 or not bays:
                continue
            u0, u1 = bays[0][0] - 0.3, bays[-1][1] + 0.3
            if kind in ("deco", "webster"):
                if style.get("fins") or kind == "webster":
                    for a, b in bays:
                        obox(m, e, a - 0.15, b + 0.15, zh + 0.1, zh + 0.2, 0, 0.35, "Stucco", trim, 0.2)
                else:  # a continuous eyebrow over the row
                    obox(m, e, max(0.05, u0), min(L - 0.05, u1), zh + 0.12, zh + 0.24, 0, 0.45, "Stucco", trim, 0.2)
                if style.get("led") and fine:
                    strip(m, e, max(0.05, u0), min(L - 0.05, u1), zh + 0.11, 0.42, style["led"], 0.016)
            elif kind == "curved":
                obox(m, e, -0.05, L + 0.05, z0 - 0.12, z0 + 0.16, 0, 0.55, "Stucco", WHITE, 0.15)
                if fine:
                    railing(m, e, 0.1, L - 0.1, z0 + 0.16, 0.5)
            elif kind == "glass":
                obox(m, e, 0, L, z0 - 0.1, z0 + 0.14, 0, 0.14, "Paint", (210, 214, 216), 0.35)
            elif kind == "balcony":
                for a, b in bays:
                    obox(m, e, a - 0.35, b + 0.35, z0 - 0.1, z0 + 0.06, 0, 1.15, "Stucco", trim, 0.2, back=False)
                    face(m, e, a - 0.35, b + 0.35, z0 + 0.06, z0 + 0.62, 1.12, "Stucco", trim, 0.2)
                    railing(m, e, a - 0.35, b + 0.35, z0 + 0.06, 1.14, colour=(60, 64, 68))
        # --- The parapet and its coping ---
        face(m, e, 0, L, top, H, 0.0, "Stucco", wall, 0.25)
        m.quad(e.p(L, H - parapet, -0.22), e.p(0, H - parapet, -0.22), e.p(0, H, -0.22), e.p(L, H, -0.22),
               "Stucco", wall, 0.5)
        obox(m, e, -0.04, L + 0.04, H - 0.1, H + 0.06, -0.26, 0.09, "Stucco", trim if kind != "stone" else wall, 0.2,
             back=True)
        if not front:
            continue
        if style.get("tile"):  # a red tile eave
            m.quad(e.p(0, H - 0.75, 0.55), e.p(L, H - 0.75, 0.55), e.p(L, H - 0.15, 0.0), e.p(0, H - 0.15, 0.0),
                   "Stucco", (176, 84, 52), 0.7)
        if kind == "stone" and fine:  # the row of little stones along the top
            for i in range(int(L / 0.55)):
                obox(m, e, i * 0.55 + 0.08, i * 0.55 + 0.4, H + 0.06, H + 0.3, -0.2, 0.08, "Stucco", wall, 0.4)
        if kind == "shops":  # two painted stripes
            for z in (H - 0.55, H - 0.85):
                obox(m, e, 0.1, L - 0.1, z, z + 0.14, 0, 0.04, "Stucco", trim, 0.2)
        if e is longest and kind in ("deco", "webster") and L > 7 and H > 7:
            # The stepped middle of the parapet, with its fluting.
            c = L / 2
            for half, rise in ((2.6, 0.55), (1.6, 1.05)):
                obox(m, e, c - half, c + half, H, H + rise, -0.24, 0.02, "Stucco", wall, 0.2, back=True)
                obox(m, e, c - half - 0.05, c + half + 0.05, H + rise - 0.08, H + rise + 0.04, -0.27, 0.09,
                     "Stucco", trim, 0.2, back=True)
            for i in (-1, 0, 1):
                obox(m, e, c + i * 0.55 - 0.11, c + i * 0.55 + 0.11, ground, H + 0.9, 0.0, 0.13, "Stucco", trim, 0.2)
            if style.get("led") and fine:
                strip(m, e, c - 2.6, c + 2.6, H + 0.62, 0.1, style["led"])
        if style.get("led") and fine:
            strip(m, e, 0.05, L - 0.05, H + 0.09, 0.05, style["led"])
    roof(m, ring, H - parapet, rng)

    # --- What it is known by ---
    if main is None:
        return
    mid = main.L / 2
    if kind == "webster":
        # The bowed canopy over the door, its letters round its face.
        bow = [main.p(mid + 3.1 * math.cos(math.radians(t)), 0, 1.7 * math.sin(math.radians(t)))[:2]
               for t in range(180, -1, -12)]
        if area(bow) < 0:
            bow.reverse()
        m.prism(bow, 3.55, 4.55, "Stucco", wall, 0.15)
        for t in (-2.9, -1.0, 1.0, 2.9):
            x, y, _ = main.p(mid + t, 0, 1.0 if abs(t) > 2 else 1.5)
            m.tube([(x, y, 0.0), (x, y, 3.6)], 0.13, "Stucco", wall, 0.2, sides=10)
        sign(m, main, "THE WEBSTER", mid, 3.82, 0.52, (196, 200, 204), NEON_WHITE, out=1.75, sw=0.09, tube=0.008)
        lamp(m, main, mid, 3.5, 1.0, 3.0, NEON_WHITE, 220, 4.5)
        lamp(m, main, mid, 4.7, 2.1, 4.0, NEON_WHITE, 120, 3.0, aim_out=-0.6)
    if style.get("sign"):
        text, colour, height = style["sign"]
        height = min(height, main.L / (0.75 * len(text) + 1.0))
        sign(m, main, text, mid, ground - 0.82, height, colour, colour if colour == RED else NEON_WHITE, out=0.12)
    if style.get("upright"):
        text, colour = style["upright"]
        # A blade standing out at the corner nearest 12th and Collins, its letters one under another.
        u = 0.6 if np.linalg.norm(main.p(0, 0)[:2]) < np.linalg.norm(main.p(main.L, 0)[:2]) else main.L - 0.6
        obox(m, main, u - 0.55, u + 0.55, 6.0, H + 1.6, 0, 0.3, "Stucco", (226, 228, 230), 0.15)
        z = H + 0.7
        for letter in text:
            if letter != " ":
                sign(m, main, letter, u, z, 0.72, (40, 44, 52), colour, out=0.3, tube=0.012)
                z -= 0.9
            else:
                z -= 0.4


# --- The ground between them ------------------------------------------------------------
def ground(m, roads):
    """Concrete everywhere the game draws no road or sidewalk (its own ground is
    grass), asphalt in the alleys and the car park."""
    a0, b0, a1, b1 = DATA["area"]
    a0, b0, a1, b1 = a0 + 5, max(b0, -95.0), a1 - 5, b1 - 5
    step = 1.6
    xs = np.arange(a0 + step / 2, a1, step)
    ys = np.arange(b0 + step / 2, b1, step)
    X, Y = np.meshgrid(xs, ys)
    P = np.stack([X, Y], -1)
    road = np.zeros(X.shape, bool)
    alley = np.zeros(X.shape, bool)
    for a, b, half, walk, service, _ in roads:
        d = b - a
        t = np.clip((P - a) @ d / max(d @ d, 1e-9), 0, 1)
        dist = np.linalg.norm(P - a - t[..., None] * d, axis=-1)
        if service:
            alley |= dist < half
        else:
            road |= dist < half + walk - 0.5
    x0, y0, x1, y1 = CAR_PARK
    park = (X > x0) & (X < x1) & (Y > y0) & (Y < y1)
    for mask, colour, alpha, z in ((~road & ~alley & ~park, (206, 200, 192), 0.45, -0.045),
                                   ((alley | park) & ~road, (84, 84, 88), 0.45, -0.035)):
        for j in range(len(ys)):
            i = 0
            while i < len(xs):
                if not mask[j, i]:
                    i += 1
                    continue
                k = i
                while k + 1 < len(xs) and mask[j, k + 1] and k + 1 - i < 8:
                    k += 1
                u0, u1 = xs[i] - step / 2, xs[k] + step / 2
                v0, v1 = ys[j] - step / 2, ys[j] + step / 2
                m.quad((u0, v0, z), (u1, v0, z), (u1, v1, z), (u0, v1, z), "Ground", colour, alpha)
                i = k + 1
    for i in range(int((x1 - x0 - 4) / 2.7)):  # the parking bays' lines
        for row in (y0 + 4.0, y0 + 16.0, y0 + 28.0):
            x = x0 + 2.0 + i * 2.7
            m.box((x, row, -0.035), (x + 0.1, row + 5.2, -0.025), "Stucco", (226, 226, 220), 0.6, skip=("-z",))


def palms(m):
    """Coconut palms along the avenue's sidewalk and at the car park."""
    palm = "/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm"
    spots = [(16.5, -3.3), (35.0, -3.2), (58.0, -3.4), (72.0, -3.3), (88.0, -1.6), (101.0, -1.4), (114.0, -1.7),
             (126.0, -1.5), (-24.0, -2.9), (-41.0, -3.1), (-58.0, -3.0), (-86.0, -3.2)]
    taken = landmark_lots()
    for i, (x, y) in enumerate(spots):
        w = ORIGIN + A * x + B * y     # none in front of a landmark: it brings its own planting
        if any(abs((w - c) @ ax) < hw and abs((w - c) @ ay) < hd for c, hw, hd, ax, ay in taken):
            continue
        m.props.append({"mesh": palm, "at": [x, y, -0.2], "yaw": (i * 83) % 360, "scale": 1.45 + 0.1 * (i % 4)})


LOTS = []        # filled by build(): where plants and street props give way
FOOTPRINTS = []  # filled by build(): for the chart and the props
CLEARS = [[float(v) for v in DATA["area"]]]  # the city's stand-in boxes give way over the whole block


def build():
    m = Mesh()
    roads = streets()
    made = buildings()
    rings = [ring for _, ring, _ in made]
    # The Marlin's own footprint: no windows into it.
    marlin = [np.array(q, float) for q in ((0, 0), (13.67, 0), (13.67, 40.7), (0, 40.7))]
    del LOTS[:], FOOTPRINTS[:]
    for i, (ident, ring, style) in enumerate(made):
        build_one(m, ident, ring, style, rings[:i] + rings[i + 1:] + [marlin], roads)
        lo, hi = np.min(ring, 0), np.max(ring, 0)
        FOOTPRINTS.append([round(float(v), 2) for v in (lo[0], lo[1], hi[0], hi[1])])
        LOTS.append([round(float(v), 2) for v in (lo[0] - 0.3, lo[1] - 0.3, hi[0] + 0.3, hi[1] + 0.3)])
    ground(m, roads)
    palms(m)
    sources = [s["src"] for _, _, s in made]
    print("collins_12th: %d buildings (heights: %s)" % (len(made), ", ".join(
        "%d %s" % (sources.count(k), k) for k in sorted(set(sources)))))
    return m
