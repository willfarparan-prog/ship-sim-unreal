"""The sport superyacht: a sleek 85 m yacht from the user's own model, made a boat.

  python3 -I Tools/superyacht/build.py [path/to/super-yacht02.fbx]

Reads the model (default $SHIPSIM_ASSETS/Boats/super_yacht02/source/super-yacht02.fbx,
with its teak picture in ../textures/1.jpg), scales it to 85 m, paints her
bottom, adds navigation lamps, and writes
  Saved/Superyacht2/boat_superyacht2.glb   the model, for Tools/unreal/setup.py
                                          (SHIPSIM_STEPS=superyacht2)
  Content/Data/Extra/superyacht2.json      her figures, measured off that shape

Needs numpy; borrows Tools/frickie's FBX reader, triangles and rays. The model
itself is not kept in git.

Working coordinates are the model's own, scaled to metres: y up from the
waterline, the bow toward -z, x to starboard. The sim wants y up from the keel
and z = 0 at the middle of the waterline: see sim().
"""
import json
import math
import os
import site
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# Her metacentric height (m). A yacht's is about 1 to 2 m, but her beam and low
# main deck need more: at 3.5 m her righting arm is gone by 59 degrees, at 2 m
# by 38, and at 1.6 she rolls over in a hard turn at 30 knots. At 4 (KG 7.0 m)
# she rolls in 7.4 s and keeps it to 66 degrees. (4.5 until M2.)
GM = float(os.environ.get("SUPERYACHT_GM", "4.0"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "frickie"))
sys.path.append(site.getusersitepackages())

import importlib.util

import numpy as np

import fbx

# Tools/frickie/build.py, under its own name: Model, Rays, split, smooth.
_spec = importlib.util.spec_from_file_location("frickie_build", os.path.join(os.path.dirname(HERE), "frickie", "build.py"))
fr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fr)

PROJECT = os.path.dirname(os.path.dirname(HERE))
WORK = os.path.join(PROJECT, "Saved", "Superyacht2")
SOURCE = os.path.join(os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets")), "Boats", "super_yacht02", "source", "super-yacht02.fbx")

ID = "superyacht2"
NAME = "Sport superyacht"
LOA = 85.0                 # metres, bow to stern
TOP_SPEED = 30             # knots: quick for a yacht her size
BOOT = (0.15, 0.45)        # the boot top above the antifouling


def paint(colour, metal=0.0, rough=0.5, glow=None, alpha=None, opacity=1.0, two=False, tex=None):
    """A material: colour as sRGB 0..255 (glTF wants linear)."""
    lin = [((c / 255 + 0.055) / 1.055) ** 2.4 if c > 10 else c / 255 / 12.92 for c in colour]
    return dict(colour=lin, metal=metal, rough=rough, glow=glow, alpha=alpha, opacity=opacity, two=two, tex=tex)


# The model's materials (by their order in the file), as they should look.
LOOK = {
    0: paint((246, 245, 242), 0.05, 0.28),            # white hull and superstructure
    1: paint((205, 207, 210), 0.85, 0.25),            # stainless rails and fittings
    2: paint((255, 255, 255), 0.0, 0.7, tex="teak"),  # teak decks
    3: paint((22, 22, 24), 0.0, 0.5),                 # black rubbing strake aft
    4: paint((255, 255, 255), 0.0, 0.7, tex="teak"),
    5: paint((14, 16, 20), 0.4, 0.08),                # the black window band
    6: paint((42, 44, 48), 0.3, 0.15),                # dark tinted glass and trim
    7: paint((14, 18, 22), 0.5, 0.05, alpha="BLEND", opacity=0.6, two=True),  # glass
    8: paint((42, 44, 48), 0.3, 0.15),
    9: paint((226, 221, 206), 0.0, 0.85),             # cushions and loungers
    10: paint((234, 234, 234), 0.05, 0.32),
    11: paint((16, 16, 18), 0.1, 0.4),
    12: paint((44, 44, 44), 0.1, 0.5),
    13: paint((105, 13, 13), 0.0, 0.5),
    14: paint((13, 119, 60), 0.0, 0.5),
    15: paint((216, 216, 216), 0.1, 0.35),            # radar domes
    16: paint((216, 216, 216), 0.1, 0.35),
    17: paint((202, 193, 168), 0.0, 0.6),
    18: paint((250, 248, 238), 0.0, 0.5),
    19: paint((150, 150, 150), 0.6, 0.3),
    20: paint((18, 18, 18), 0.0, 0.5),
    21: paint((214, 214, 214), 0.2, 0.3),
}
EXTRA_LOOK = {
    "antifoul": paint((32, 36, 44), 0.0, 0.75),        # dark grey antifouling
    "boot": paint((20, 22, 26), 0.1, 0.35),            # a black boot top
    "bronze": paint((178, 132, 72), 0.9, 0.34),
    "steel": paint((150, 154, 158), 0.85, 0.3),
    # The lamp fittings glow as the browser's do (strength 3): Game/ShipBoat
    # finds them by that.
    "lamp_red": paint((30, 30, 30), 0.05, 0.3, glow=[1, 0.023, 0.023]),
    "lamp_green": paint((30, 30, 30), 0.05, 0.3, glow=[0.016, 1, 0.091]),
    "lamp_white": paint((30, 30, 30), 0.05, 0.3, glow=[1, 1, 0.855]),
    "floor": paint((196, 186, 166), 0.0, 0.9),          # the decks inside her
}


# --- The model ---------------------------------------------------------------

def load(path):
    """Her triangles by material, in metres; and the waterline figures."""
    _, _, meshes = fbx.scene(path)
    if len(meshes) != 1 or len(meshes[0]["mats"]) != 22:
        raise SystemExit("this is not the yacht the tool was written for")
    m = meshes[0]
    V = np.array(m["V"], float)
    k = LOA / (V[:, 2].max() - V[:, 2].min())
    V *= k
    nrm, uv = np.array(m["nrm"], float), np.array(m["uv"], float)
    model = fr.Model()
    for (verts, corners), mi in zip(m["faces"], m["mat"]):
        for j in range(1, len(verts) - 1):
            ids = (0, j, j + 1)
            p = V[[verts[i] for i in ids]]
            n = nrm[[corners[i] for i in ids]]
            t = uv[[corners[i] for i in ids]].copy()
            t[:, 1] = 1 - t[:, 1]
            model.mats.setdefault(int(mi), []).append((p, n, t))
    return model


def bottom_paint(model):
    """Antifouling and a boot top over the white below the waterline."""
    hull = model.mats.pop(0)
    for tri in hull:
        if tri[0][:, 1].min() > BOOT[1]:
            model.mats.setdefault(0, []).append(tri)
            continue
        under, rest = fr.split(tri, BOOT[0])
        model.mats.setdefault("antifoul", []).extend(under)
        for t in rest:
            boot, above = fr.split(t, BOOT[1])
            model.mats.setdefault("boot", []).extend(boot)
            model.mats.setdefault(0, []).extend(above)


def floors(model):
    """Decks inside her: the model is a shell, empty below its outer decks, so
    one walking about (Tab) would drop into her hull. A floor wherever, at these
    heights, walls close round the middle and no deck is there already."""
    rays = fr.Rays([t[0] for tris in model.mats.values() for t in tris])
    every = np.concatenate([np.array([t[0] for t in tris]).reshape(-1, 3) for tris in model.mats.values()])
    for level, z0, z1 in ((4.5, every[:, 2].min(), every[:, 2].max()), (7.75, -24.0, 24.0)):
        prev = None
        for z in np.arange(z0, z1 + 0.5, 0.5):
            row = None
            below = rays.first([0.0, level + 0.6, z], [0, -1, 0])
            if below is None or level + 0.6 - below[1] > 0.9:     # no deck here yet
                walls = [rays.first([0.0, level + 0.4, z], [side, 0, 0]) for side in (-1, 1)]
                if all(w is not None for w in walls):
                    half = min(abs(walls[0][0]), abs(walls[1][0])) - 0.03
                    if half > 0.4:
                        row = (z, half)
            if row and prev:
                (za, ha), (zb, hb) = prev, row
                a, b = [-ha, level, za], [ha, level, za]
                c, d = [hb, level, zb], [-hb, level, zb]
                model.facing("floor", a, b, c, [0, 1, 0])
                model.facing("floor", a, c, d, [0, 1, 0])
            prev = row


# --- Writing the model ----------------------------------------------------------

def write_glb(path, model, sim, textures):
    """One glb, axes as Tools/export/models-page.js turns them: x = ahead."""
    blob = bytearray()
    views, accessors, materials, prims, images, texs = [], [], [], [], [], []

    def view(data, target=None):
        while len(blob) % 4:
            blob.append(0)
        v = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)}
        if target:
            v["target"] = target
        blob.extend(data)
        views.append(v)
        return len(views) - 1

    def accessor(arr, kind, ctype, target, bounds=False):
        a = {"bufferView": view(arr.tobytes(), target), "componentType": ctype, "count": len(arr), "type": kind}
        if bounds:
            a["min"], a["max"] = [float(x) for x in arr.min(0)], [float(x) for x in arr.max(0)]
        accessors.append(a)
        return len(accessors) - 1

    pictures = {}
    for index, (key, tris) in enumerate(sorted(model.mats.items(), key=lambda kv: str(kv[0]))):
        look = LOOK[key] if isinstance(key, int) else EXTRA_LOOK[key]
        pbr = {"baseColorFactor": look["colour"] + [look["opacity"]], "metallicFactor": look["metal"],
               "roughnessFactor": look["rough"]}
        if look["tex"]:
            if look["tex"] not in pictures:
                images.append({"bufferView": view(open(textures[look["tex"]], "rb").read()), "mimeType": "image/png",
                               "name": "T_%s_%s" % (ID, look["tex"])})
                texs.append({"source": len(images) - 1, "sampler": 0, "name": "T_%s_%s" % (ID, look["tex"])})
                pictures[look["tex"]] = len(texs) - 1
            pbr["baseColorTexture"] = {"index": pictures[look["tex"]]}
        mat = {"name": "boat_%s_m%d" % (ID, index), "pbrMetallicRoughness": pbr, "doubleSided": look["two"]}
        if look["glow"]:
            mat["emissiveFactor"] = look["glow"]
            mat["extensions"] = {"KHR_materials_emissive_strength": {"emissiveStrength": 3}}
        if look["alpha"]:
            mat["alphaMode"] = look["alpha"]
        materials.append(mat)

        seen, pos, nrm, uvs, idx = {}, [], [], [], []
        for p, n, uv in tris:
            for k in range(3):
                s = sim(p[k])
                P = (-s[2], s[1], s[0])
                N = n[k] / (np.linalg.norm(n[k]) + 1e-12)
                N = (-N[2], N[1], N[0])
                corner = tuple(np.round(np.concatenate([P, N, uv[k]]), 4))
                if corner not in seen:
                    seen[corner] = len(pos)
                    pos.append(P)
                    nrm.append(N)
                    uvs.append(uv[k])
                idx.append(seen[corner])
        prims.append({"attributes": {"POSITION": accessor(np.array(pos, "<f4"), "VEC3", 5126, 34962, True),
                                     "NORMAL": accessor(np.array(nrm, "<f4"), "VEC3", 5126, 34962),
                                     "TEXCOORD_0": accessor(np.array(uvs, "<f4"), "VEC2", 5126, 34962)},
                      "indices": accessor(np.array(idx, "<u4"), "SCALAR", 5125, 34963), "material": index})

    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
           "nodes": [{"name": "boat_" + ID, "mesh": 0}], "meshes": [{"name": "boat_" + ID, "primitives": prims}],
           "materials": materials, "textures": texs, "images": images,
           "samplers": [{"wrapS": 10497, "wrapT": 10497}], "accessors": accessors, "bufferViews": views,
           "buffers": [{"byteLength": len(blob)}], "extensionsUsed": ["KHR_materials_emissive_strength"]}
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))
    with open(path, "wb") as out:
        out.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(text) + 8 + len(blob)))
        out.write(struct.pack("<I4s", len(text), b"JSON") + text)
        out.write(struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))


# --- What the sim needs to know ---------------------------------------------------

def figures(model):
    hull = [t[0] for t in model.mats[0]]
    hull_rays = fr.Rays(hull)
    all_rays = fr.Rays([t[0] for tris in model.mats.values() for t in tris])
    every = np.concatenate([np.array([t[0] for t in tris]).reshape(-1, 3) for tris in model.mats.values()])

    def wl_half(z, y=0.0):
        hit = hull_rays.first([40, y, z], [-1, 0, 0])
        return max(float(hit[0]), 0.0) if hit is not None else 0.0

    # The waterline's ends, and her draught.
    zs = np.linspace(every[:, 2].min(), every[:, 2].max(), 400)
    wet = [z for z in zs if wl_half(z) > 0.05]
    bow_wl, stern_wl = min(wet), max(wet)
    L = stern_wl - bow_wl
    mid = (stern_wl + bow_wl) / 2
    T = round(-float(np.array(hull).reshape(-1, 3)[:, 1].min()), 2)

    def sim(p):
        return np.array([p[0], p[1] + T, p[2] - mid])

    def zof(s):
        return -L / 2 + s * L

    def model_z(s):
        return zof(s) + mid

    def breadth(s, y):
        """Half breadth at sim height y."""
        hit = hull_rays.first([40, y - T, min(max(model_z(s), bow_wl - 8), stern_wl - 0.05)], [-1, 0, 0])
        return max(float(hit[0]), 0.0) if hit is not None else 0.0

    def keel(s):
        hit = hull_rays.first([0.01, -30, min(max(model_z(s), bow_wl + 0.3), stern_wl - 0.05)], [0, 1, 0])
        return float(hit[1]) + T if hit is not None else T

    def bottom(x, s):
        hit = hull_rays.first([x if abs(x) > 0.01 else 0.01, -30, model_z(s)], [0, 1, 0])
        return float(hit[1]) + T if hit is not None else T

    # Her main deck sits 4.5 m above the water; aft of PLATFORM_S, the swim
    # platform at 1.75 m.
    main_deck, platform = 4.5 + T, 1.75 + T
    teak = np.array([t[0] for key in (2, 4) for t in model.mats[key]]).reshape(-1, 3)
    low = teak[np.abs(teak[:, 1] - 1.75) < 0.2]
    platform_s = float(np.clip((low[:, 2].min() - bow_wl) / L, 0.8, 0.98)) if len(low) else 0.93

    def deck(s):
        return main_deck + (platform - main_deck) * fr.smooth(platform_s - 0.01, platform_s + 0.01, s)

    def half_deck(s):
        top = min(deck(s), main_deck) - 0.4
        return max(breadth(s, top), breadth(s, top - 1.1), breadth(s, T + 1.2))

    # Watertight superstructure: half width, z from and to (sim), base, top (sim heights).
    houses = [
        dict(x=5.8, z0=-22.0 - mid, z1=22.0 - mid, base=None, top=9.8 + T, rows=8),
        dict(x=4.4, z0=-11.0 - mid, z1=12.0 - mid, base=9.8 + T, top=13.8 + T, rows=4),
    ]

    def in_house(x, z):
        return any(h["base"] is None and h["z0"] < z < h["z1"] and abs(x) < h["x"] for h in houses)

    pillars = []
    nz, nx = 18, 4
    for k in range(nz):
        s = (k + 0.5) / nz
        half = max(breadth(s, T), 0.05)
        dx = 2 * half / nx
        for j in range(nx):
            x = -half + (j + 0.5) * dx
            y = bottom(x * 0.995, s)
            capped = in_house(x, zof(s)) or s > platform_s
            pillars.append({"x": x, "y": y, "z": zof(s), "area": dx * L / nz, "top": deck(s), "house": False,
                            "capped": capped})
    columns = list(pillars)
    # Her flare: at each station, the section from the columns' side (her
    # breadth at the waterline) out to her side, up to the main deck (the sim
    # mirrors it to port). Above the water she is wider than the columns.
    flare = []
    for k in range(nz):
        s = (k + 0.5) / nz
        half = max(breadth(s, T), 0.05)
        top = min(deck(s), main_deck) - 0.1
        if top - T < 0.1:
            continue
        curve = [[half, T]] + [[max(breadth(s, T + (top - T) * t), half), T + (top - T) * t] for t in (1 / 3, 2 / 3, 1)]
        if curve[-1][0] - half >= max(0.02, 0.01 * curve[-1][0]):
            flare.append({"z": zof(s), "dz": L / nz, "pts": [[round(x, 4), round(y, 4)] for x, y in curve]})
    for h in houses:
        dz = (h["z1"] - h["z0"]) / h["rows"]
        for k in range(h["rows"]):
            z = h["z0"] + (k + 0.5) * dz
            dx = 2 * h["x"] / 4
            for j in range(4):
                x = -h["x"] + (j + 0.5) * dx
                y = h["base"] if h["base"] is not None else main_deck
                pillars.append({"x": x, "y": y, "z": z, "area": dx * dz, "top": h["top"], "house": True, "capped": True})

    # Weight and balance: the centre of gravity's height for a GM of GM metres
    # (the waterplane's inertia counts each strip's own breadth, as the sim's
    # columns do since M2).
    vol = sum(p["area"] * (T - p["y"]) for p in columns if p["y"] < T)
    kb = sum(p["area"] * (T - p["y"]) * (T + p["y"]) / 2 for p in columns if p["y"] < T) / vol
    strip = L / nz
    inertia = sum(p["area"] * (p["x"] ** 2 + (p["area"] / strip) ** 2 / 12) for p in columns if p["y"] < T)
    gm = GM
    kg = round(kb + inertia / vol - gm, 2)
    lcb = sum(p["area"] * (T - p["y"]) * p["z"] for p in columns if p["y"] < T) / vol

    # Navigation lamps: sidelights on the superstructure's sides, a stern light
    # on the transom, a masthead light on the mast.
    lamps = []

    def lamp(mat, colour, arc, at):
        model.box(mat, at, (0.22, 0.26, 0.22))
        s = sim(at)
        lamps.append({"x": float(s[0]), "y": float(s[1] - kg), "z": float(s[2] - lcb), "colour": colour, "arc": arc})

    for side, mat, colour, arc in ((-1, "lamp_red", "red", "port"), (1, "lamp_green", "green", "starboard")):
        hit = all_rays.first([side * 30, 8.0, -14.0], [-side, 0, 0])
        lamp(mat, colour, arc, hit + np.array([side * 0.15, 0, 0]))
    hit = all_rays.first([0.05, 3.2, 80], [0, 0, -1])
    lamp("lamp_white", "white", "stern", hit + np.array([-0.05, 0, 0.15]))
    top = every[np.abs(every[:, 0]) < 0.3]
    mast = top[top[:, 1].argmax()]
    lamp("lamp_white", "white", "masthead", mast + np.array([0, 0.25, 0]))

    # Twin screws and rudders under her quarters (drawn: bronze and steel).
    screw = np.array([2.7, None, stern_wl - 9.0], dtype=object)
    sy = min(bottom(2.7, (screw[2] - bow_wl) / L) - T - 0.9, -1.2)
    for side in (-1, 1):
        hub = np.array([side * 2.7, sy, screw[2]])
        model.tube("steel", hub + [0, 0.2, -6.0], hub, 0.14, 0.14, 10)
        for b in range(4):
            a = b * math.pi / 2
            tip = hub + np.array([math.cos(a) * 0.85, math.sin(a) * 0.85, 0.0])
            model.tube("bronze", hub, tip, 0.18, 0.06, 6)
        top_r = bottom(side * 2.7, (screw[2] + 2.2 - bow_wl) / L) - T
        model.foil("steel", [side * 2.7, top_r + 0.1, screw[2] + 2.2], [side * 2.7, sy - 0.9, screw[2] + 2.2],
                   [0, 0, 1], 1.6, 1.3, 0.2, 0.18)

    def points(n):
        out = []
        for k in range(n + 1):
            s = k / n
            w = breadth(s, T)
            if w < 0.05:
                out.append({"x": 0, "y": T, "z": zof(s)})
            else:
                out += [{"x": w, "y": T, "z": zof(s)}, {"x": -w, "y": T, "z": zof(s)}]
        return out

    n_fender = max(12, round(L / 1.0))
    fittings = []
    for name, s, side in (("bow", 0.015, 0), ("stern", 0.985, 0), ("fwdPort", 0.12, -1), ("fwdStbd", 0.12, 1),
                          ("midPort", 0.5, -1), ("midStbd", 0.5, 1), ("aftPort", 0.88, -1), ("aftStbd", 0.88, 1)):
        fittings.append([name, side * half_deck(s) * 0.92, deck(s), zof(s)])

    def bulwark(s):
        return 1.0 if s <= platform_s else 0.0

    def gunwale(s):
        return deck(s) + (bulwark(s) - 0.05 if bulwark(s) > 0 else 0)

    cells, capacity = [], 0.0
    ns = max(16, min(48, round(L / 1.2)))
    for i in range(ns):
        s0, s1 = 0.01 + 0.98 * i / ns, 0.01 + 0.98 * (i + 1) / ns
        sc = (s0 + s1) / 2
        hw = half_deck(sc)
        if hw < 0.2:
            continue
        for j in range(8):
            xc = (-1 + (2 * j + 1) / 8) * hw
            if in_house(xc, zof(sc)):
                continue
            area = (s1 - s0) * L * 2 * hw / 8
            cells.append([xc, zof(sc), deck(sc), area, 5 if sc < platform_s else 0.6])
            capacity += area * max(gunwale(sc) - deck(sc), 0.05)
    edges = []
    ne = max(12, min(40, round(L / 2)))
    for side in (-1, 1):
        for i in range(ne):
            s = (i + 0.5) / ne
            hw = half_deck(s)
            if hw < 0.1 or in_house(side * hw * 0.97, zof(s)):
                continue
            length = L / ne
            edges.append([side * hw, gunwale(s), zof(s), length, deck(s), 0.07 * length if bulwark(s) > 0 else 0])
    hwt = half_deck(1.0)
    if hwt > 0.3:
        for k in range(6):
            x = -hwt + (k + 0.5) * 2 * hwt / 6
            edges.append([x, gunwale(1.0), L / 2, 2 * hwt / 6, deck(1.0), 0])

    beam = round(2 * max(breadth(s, T) for s in np.linspace(0.3, 0.9, 13)), 1)
    sim_every = np.array([sim(p) for p in every])

    # The wheelhouse, behind the upper windscreen (ceiling 1.6 m above the eye,
    # the glass 6 m ahead): the superyacht's helm (her consoles and screens) is
    # set down there.
    eye = sim([0, 9.5, -14.0])
    yacht_eye = np.array([0, 8.9, -4.85])  # Content/Data/cockpits.json
    shift = eye - yacht_eye

    boat = {
        "id": ID, "name": NAME,
        "blurb": "%.0f m sport yacht · twin screws · %d kt" % (LOA, TOP_SPEED),
        "L": round(L, 2), "B": beam, "T": T, "deckBow": main_deck,
        "physics": {
            "KG": kg, "kRoll": 0.4, "kPitch": 0.26, "kYaw": 0.26,
            "bilgeKeels": {"area": 8.0, "r": round(math.hypot(beam * 0.42, kg - 1.2), 2), "cd": 5},
            "fins": {"area": 3.8, "arm": round(beam * 0.45, 2), "maxAngle": 25, "rate": 35, "zeroSpeed": 2,
                     "damping": 0.3, "hold": 0.4},
            "topSpeedKts": TOP_SPEED, "bollardPull": 1700000, "steering": "rudder", "maxSteer": 35, "steerRate": 14,
            "rudderArea": 6.0, "engineLag": 2.5,
            # A semi-planing hull: at speed her bow skims (a bow wave a fifth the
            # height a displacement hull would push), she trims 3 degrees bow up
            # and rides a little higher, and the slow ships' squat does not
            # drag her down in shallow water.
            "planing": 0.02,
            "prop": [0, sy + T, screw[2] - mid], "rudder": [0, sy - 0.4 + T, screw[2] + 2.2 - mid],
        },
        "profile": {"top": float(sim_every[:, 1].max()), "minZ": float(sim_every[:, 2].min()),
                    "maxZ": float(sim_every[:, 2].max())},
        "pillars": pillars,
        "flare": flare,
        "waterline": points(max(8, round(L / 12))),
        "fenderPoints": points(n_fender),
        "fenderStep": L / n_fender,
        "fittings": fittings,
        "deck": {"capacity": capacity, "cells": cells, "edges": edges},
        "systems": {"engines": ["Port", "Stbd"], "engineSep": 5.4, "maxRpm": 2300, "idleRpm": 600, "startTime": 3,
                    "fuel": {"litres": 260000, "burnFull": 3200}, "control": "rudder",
                    "bowThruster": {"force": 110000, "at": 0.11}, "horn": {"f": 175, "name": "horn"},
                    "anchor": {"maxDepth": 90, "chain": 240}},
        "eye": [float(v) for v in eye],
        "chase": {"dist": 150, "height": 0.22, "target": 9},
        # Off Government Cut, north-east of the superyacht, in 9 m of water.
        "spawn": {"x": -600, "z": -150, "heading": 95},
    }

    # The water against her sides (the browser's water/bowwave.js setup).
    NS, S_END, DY = 32, min(platform_s, 0.95), 0.1

    def s_at(i):
        return 0.004 + (i / NS) ** 1.7 * (S_END - 0.004)

    verts = np.array([sim(p) for t in model.mats[0] for p in t[0]]
                     + [sim(p) for t in model.mats.get("antifoul", []) + model.mats.get("boot", []) for p in t[0]])
    y0, nb = T - 2, round(5 / DY)
    stations = []
    for i in range(NS + 1):
        s = s_at(i)
        z = zof(s)
        reach = max(0.6 * max(s_at(min(i + 1, NS)) - s, s - s_at(max(i - 1, 0))) * L, 0.3)
        near = verts[np.abs(verts[:, 2] - z) < reach]
        prof = np.zeros(nb)
        bins = np.floor((near[:, 1] - y0) / DY + 0.5).astype(int)
        for b, ax in zip(bins, np.abs(near[:, 0])):
            if 0 <= b < nb and ax > prof[b]:
                prof[b] = ax
        prof = [max(prof[max(0, b - 3):min(nb - 1, b + 3) + 1]) for b in range(nb)]
        k, d = keel(s), deck(s)
        sec = [0.0, k]
        widest = 0.0
        for j in range(1, 31):
            y = k + (d - 0.05 - k) * (j / 30) ** 1.4
            widest = max(widest, breadth(s, y))
            sec += [round(widest, 4), round(y, 4)]
        ds = 0.01
        dhw = (half_deck(min(s + ds, 1)) - half_deck(max(s - ds, 0))) / (2 * ds * L)
        stations.append({"s": s, "z": z, "w": half_deck(s), "keel": k, "deck": d, "dhw": dhw, "sec": sec,
                         "profY0": y0, "prof": [round(float(v), 4) for v in prof]})
    s0 = 0.0
    while s0 < 0.5 and breadth(s0, T) <= 0.002 * L:
        s0 += 0.005
    entrance = math.atan2(max(breadth(s0 + 0.04, T) - breadth(s0, T), 0), 0.04 * L)

    extra = {
        "boat": boat,
        "bowwave": {"boats": [{"id": ID, "entrance": entrance,
                               "wake": {"width": 16, "life": 60, "spread": 0.08, "interval": 0.3}, "stations": stations}]},
        "lights": lamps,
        "cockpit": {"like": "yacht", "shift": [float(v) for v in shift]},
    }
    note = {"displacement_t": round(vol * 1.025), "KB": round(kb, 2), "BM": round(inertia / vol, 2), "KG": kg, "GM": gm,
            "L": boat["L"], "B": beam, "T": T, "waterline": [round(bow_wl, 2), round(stern_wl, 2)],
            "platform_s": round(platform_s, 3), "lamps": lamps}
    return extra, note, sim


def main():
    source = sys.argv[1] if len(sys.argv) > 1 else SOURCE
    model = load(source)
    os.makedirs(WORK, exist_ok=True)
    # The teak picture, as png (the glb says so).
    teak = os.path.join(os.path.dirname(os.path.dirname(source)), "textures", "1.jpg")
    textures = {"teak": os.path.join(WORK, "teak.png")}
    subprocess.run(["sips", "-s", "format", "png", teak, "--out", textures["teak"]], check=True, capture_output=True)
    extra, note, sim = figures(model)
    floors(model)
    bottom_paint(model)
    glb = os.path.join(WORK, "boat_%s.glb" % ID)
    write_glb(glb, model, sim, textures)
    out = os.path.join(PROJECT, "Content", "Data", "Extra", ID + ".json")
    with open(out, "w") as f:
        json.dump(extra, f, separators=(",", ":"))
    tris = sum(len(t) for t in model.mats.values())
    print("%s: %d triangles, %d materials, %.1f MB" % (glb, tris, len(model.mats), os.path.getsize(glb) / 1e6))
    print("%s: %.0f KB" % (out, os.path.getsize(out) / 1024))
    print(note)


if __name__ == "__main__":
    main()
