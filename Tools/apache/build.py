"""The Apache's figures for the sim, worked from the same shape the model has (hull.py).

  python3 Tools/apache/build.py

Writes Content/Data/Extra/apache.json: hull columns, waterline, deck, weights, bow wave, lamps and her
own helm (Saved/Apache/cockpit.json, which apache_blender.py writes with the model). She takes the
place of the browser's speedboat ("replaces"), keeping its id, so the career, the tutorial and the
sounds go on working; boats.json still has the old one for the parity checks against the browser.

Known of the real boat: 47 ft 2 in x 8 ft 2 in, deep V, three Keith Eickert V8s of about 800 hp on
stern drives, "went past 90 mph". Estimates: her racing weight (about 6.3 t with fuel and crew), the
height of her centre of gravity, fuel, and the cockpit sole.
The sim's frame: metres, x to starboard, y up from the keel, z aft from the middle of her length.
"""
import json
import math
import os
import struct

import hull as H

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
WORK = os.path.join(PROJECT, "Saved", "Apache")
L, B = H.L, H.B
WEIGHT = 6300.0                 # kg
KG = 0.72
TOP_KTS = 74.0                  # flat out, up on the plane, the sim runs her about 8% over this: 80 kt, 92 mph
PULL = 42000.0                  # N standing still; the sim leaves half of it at top speed
TRIM_AFT = 0.95                 # m her weight sits abaft her centre of buoyancy, level: the engines are right aft, and she
                                # lies 1.6 degrees bow up at rest, as in the photos (apache_blender.REST_TRIM)


def z_of(s):
    return L / 2 - s * L        # s runs from the transom forward


def breadth(s, y):
    """Half breadth at height y over the keel baseline."""
    s = min(max(s, 0.0), 1.0)
    k, c, sh = H.keel(s), H.chine(s), H.sheer(s)
    if y <= k:
        return 0.0
    if y <= c:
        return H.chine_half(s) * (y - k) / max(c - k, 1e-6)
    t = min((y - c) / max(sh - c, 1e-6), 1.0)
    return H.chine_half(s) + (H.half_beam(s) - H.chine_half(s)) * t


def bottom(x, s):
    k, c = H.keel(s), H.chine(s)
    return k + (c - k) * min(abs(x) / max(H.chine_half(s), 1e-6), 1.0)


def columns(T, nz=16, nx=4):
    out = []
    for i in range(nz):
        s = 1 - (i + 0.5) / nz
        half = max(breadth(s, T), 0.05)
        dx = 2 * half / nx
        for j in range(nx):
            x = -half + (j + 0.5) * dx
            out.append({"x": x, "y": bottom(x, s), "z": z_of(s), "area": dx * L / nz, "top": H.sheer(s), "house": False, "capped": False})
    return out


def volume(cols, T):
    return sum(p["area"] * max(T - p["y"], 0) for p in cols)


def draught():
    lo, hi = 0.2, 1.0
    for _ in range(50):
        T = (lo + hi) / 2
        if volume(columns(T), T) * 1025 < WEIGHT:
            lo = T
        else:
            hi = T
    return round((lo + hi) / 2, 3)


def coaming(s):
    """What keeps the sea out beside the cockpit: the shoulders, not the sheer below them."""
    open_ = H.PAD_FRONT - 0.005 < s < H.COCKPIT_FRONT
    return H.moulding(s, H.half_beam(s) - H.shoulder(s)) if open_ else H.sheer(s)


def floor(s, x):
    """The top of whatever is there to stand on."""
    b, w = H.half_beam(s), H.shoulder(s)
    inside = abs(x) < b - w * 1.1
    if inside and H.PAD_FRONT < s < 0.345:
        return H.FLOOR
    if inside and H.TAIL < s < H.HATCH_FRONT:
        return H.lid_edge(s)
    return H.moulding(s, x)


def glb_bounds():
    data = open(os.path.join(WORK, "boat_apache.glb"), "rb").read()
    doc = json.loads(data[20:20 + struct.unpack("<I", data[12:16])[0]])
    lo, hi = [1e9] * 3, [-1e9] * 3
    for m in doc["meshes"]:
        for p in m["primitives"]:
            a = doc["accessors"][p["attributes"]["POSITION"]]
            lo = [min(x, y) for x, y in zip(lo, a["min"])]
            hi = [max(x, y) for x, y in zip(hi, a["max"])]
    return lo, hi               # glb: x ahead, y up, z to starboard


def figures():
    T = draught()
    cols = columns(T)
    vol = volume(cols, T)
    lcb = sum(p["area"] * max(T - p["y"], 0) * p["z"] for p in cols) / vol
    cg = (0.0, KG, lcb + TRIM_AFT)

    nz = 16
    flare = []
    for i in range(nz):
        s = 1 - (i + 0.5) / nz
        half, top = max(breadth(s, T), 0.05), H.sheer(s) - 0.02
        curve = [[half, T]] + [[max(breadth(s, T + (top - T) * t), half), T + (top - T) * t] for t in (0.2, 0.45, 1)]
        if curve[-1][0] - half >= 0.02:
            flare.append({"z": z_of(s), "dz": L / nz, "pts": [[round(x, 4), round(y, 4)] for x, y in curve]})

    def outline(n):
        out = []
        for k in range(n + 1):
            s = 1 - k / n
            w = breadth(s, T)
            if w < 0.05:
                out.append({"x": 0, "y": T, "z": z_of(s)})
            else:
                out += [{"x": w, "y": T, "z": z_of(s)}, {"x": -w, "y": T, "z": z_of(s)}]
        return out

    fittings = []
    for name, a, side in (("bow", 0.03, 0), ("stern", 0.985, 0), ("fwdPort", 0.12, -1), ("fwdStbd", 0.12, 1),
                          ("midPort", 0.5, -1), ("midStbd", 0.5, 1), ("aftPort", 0.88, -1), ("aftStbd", 0.88, 1)):
        s = 1 - a
        x = side * H.half_beam(s) * 0.92
        fittings.append([name, x, H.moulding(s, x), z_of(s)])

    # Water on deck: eight cells across at each station, and the edges it comes over.
    cells, capacity = [], 0.0
    ns = 20
    for i in range(ns):
        s = 1 - (0.01 + 0.98 * (i + 0.5) / ns)
        hw = H.half_beam(s)
        if hw < 0.2:
            continue
        for j in range(8):
            x = (-1 + (2 * j + 1) / 8) * hw
            area = 0.98 * L / ns * 2 * hw / 8
            y = floor(s, x)
            # The well is self-draining through the transom; the rest is crowned and sheds it.
            cells.append([x, z_of(s), y, area, 12])
            capacity += area * max(coaming(s) - y, 0.05)
    edges = []
    ne = 14
    for side in (-1, 1):
        for i in range(ne):
            s = 1 - (i + 0.5) / ne
            hw = H.half_beam(s)
            if hw < 0.1:
                continue
            top = coaming(s)
            edges.append([side * hw, top, z_of(s), L / ne, max(top, H.moulding(s, hw * 0.9)), 0])
    hwt = H.half_beam(0.0)
    for k in range(6):
        x = -hwt + (k + 0.5) * 2 * hwt / 6
        edges.append([x, H.sheer(0.0), L / 2, 2 * hwt / 6, H.moulding(0.01, x), 0])

    lo, hi = glb_bounds()
    with open(os.path.join(WORK, "cockpit.json")) as f:
        helm = json.load(f)
    # Standing at the wheel, against the pad, looking over the screen.
    eye = [0.55, 2.46, z_of(0.277)]
    prop = [0, -0.16, L / 2 + 0.90]

    boat = {
        "id": "speedboat", "name": "Apache 47 #69",
        "blurb": "14.4 m offshore race boat · three 800 hp V8s · 92 mph",
        "L": round(L, 3), "B": round(B, 3), "T": T, "deckBow": H.sheer(0.95),
        "physics": {
            "KG": KG, "clrY": KG + 0.05, "trimAft": TRIM_AFT, "kRoll": 0.4, "kPitch": 0.25, "kYaw": 0.25,
            "topSpeedKts": TOP_KTS, "bollardPull": PULL, "steering": "vector", "maxSteer": 28, "steerRate": 70, "autoCenter": True,
            "engineLag": 0.8, "planing": 0.0046, "heaveDamping": 0.5, "pitchDamping": 0.6, "rollDamping": 0.9, "yawDamping": 0.25,
            "hullLift": 3, "swayDrag": 2, "prop": prop,
            "load": {"deadweight": 0.2, "cargoKG": 0.6, "cargoFloor": 0.3, "slackFSM": 0.01, "permeability": 0.6},
        },
        "profile": {"top": hi[1], "minZ": -hi[0], "maxZ": -lo[0]},
        "pillars": cols, "flare": flare, "waterline": outline(8), "fenderPoints": outline(15), "fenderStep": L / 15,
        "fittings": fittings, "deck": {"capacity": capacity, "cells": cells, "edges": edges},
        "systems": {"engines": ["Port", "Centre", "Stbd"], "engineSep": 0.47, "maxRpm": 6400, "idleRpm": 750, "startTime": 1.2,
                    "fuel": {"litres": 1500, "burnFull": 800}, "control": "outboards", "horn": {"f": 420, "name": "horn"},
                    "anchor": {"maxDepth": 40, "chain": 60}},
        "eye": eye, "chase": {"dist": 22, "height": 0.18, "target": 1.8},
        "spawn": {"heading": 180, "lat": 25.7695, "lon": -80.1435, "x": -2641.4020343494776, "z": -761.1537490602532},
    }

    # The water against her sides (as Tools/export/bowwave.mjs samples it).
    NS, S_END, DY, NB = 32, 0.94, 0.1, 50
    y0 = T - 2

    def at(i):
        return 0.004 + (i / NS) ** 1.7 * (S_END - 0.004)

    stations = []
    for i in range(NS + 1):
        a = at(i)
        s = 1 - a
        reach = max(0.6 * max(at(min(i + 1, NS)) - a, a - at(max(i - 1, 0))) * L, 0.3) / L
        prof = []
        for b in range(NB):
            y = y0 + b * DY
            near = [min(max(s + reach * f, 0.0), 1.0) for f in (-1, -0.5, 0, 0.5, 1)]
            prof.append(max(breadth(q, y) if y <= H.sheer(q) else 0.0 for q in near))
        prof = [max(prof[max(0, b - 3):b + 4]) for b in range(NB)]
        k, d = H.keel(s), H.sheer(s)
        sec, widest = [0.0, k], 0.0
        for j in range(1, 31):
            y = k + (d - 0.01 - k) * (j / 30) ** 1.4
            widest = max(widest, breadth(s, y))
            sec += [round(widest, 4), round(y, 4)]
        ds = 0.01
        dhw = (H.half_beam(max(s - ds, 0)) - H.half_beam(min(s + ds, 1))) / (2 * ds * L)
        stations.append({"s": a, "z": z_of(s), "w": H.half_beam(s), "keel": k, "deck": d, "dhw": dhw, "sec": sec,
                         "profY0": y0, "prof": [round(v, 4) for v in prof]})
    a0 = 0.0
    while a0 < 0.5 and breadth(1 - a0, T) <= 0.002 * L:
        a0 += 0.005
    entrance = math.atan2(max(breadth(1 - a0 - 0.04, T) - breadth(1 - a0, T), 0), 0.04 * L)

    # Her lamps, from the centre of gravity (Game/ShipLights): apache_blender.foredeck_fittings.
    sb, sa = 0.980, 0.040
    yb, ya = H.moulding(sb, 0) + 0.042, H.lid_edge(sa) - 0.058 + 0.69
    lamps = [(-0.04, yb, sb, "red", "port"), (0.04, yb, sb, "green", "starboard"), (0.0, ya, sa, "white", "allround")]

    extra = {
        "replaces": "speedboat", "model": "apache", "boat": boat,
        "bowwave": {"boats": [{"id": "speedboat", "entrance": entrance,
                               "wake": {"width": 2.3, "life": 18, "spread": 0.05, "interval": 0.1}, "stations": stations}]},
        "lights": [{"x": x, "y": y - cg[1], "z": z_of(s) - cg[2], "colour": c, "arc": arc} for x, y, s, c, arc in lamps],
        "cockpit": {"eye": eye, "pitch": -0.36, "scope": False, "chart": False, "mesh": "", **helm},
    }
    kb = sum(p["area"] * max(T - p["y"], 0) * (T + p["y"]) / 2 for p in cols) / vol
    bm = sum(p["area"] * p["x"] ** 2 for p in cols) / vol
    return extra, dict(T=T, tonnes=round(vol * 1.025, 2), KB=round(kb, 2), BM=round(bm, 2), GM=round(kb + bm - KG, 2), lcb=round(lcb, 2),
                       bounds=(lo, hi), cells=len(cells), capacity=round(capacity, 2), entrance=round(entrance, 3))


if __name__ == "__main__":
    extra, note = figures()
    out = os.path.join(PROJECT, "Content", "Data", "Extra", "apache.json")
    with open(out, "w") as f:
        json.dump(extra, f, separators=(",", ":"))
    print(out, os.path.getsize(out) // 1024, "KB")
    print(note)
