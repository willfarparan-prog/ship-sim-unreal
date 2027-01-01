"""Builds the landmark buildings (Tools/landmarks/<name>.py) as glb models for
Unreal, their lights and places for the game, and preview pictures.

  Tools/roads/.venv/bin/python -I Tools/landmarks/build.py [names...] [--preview]

Writes
  Tools/landmarks/models/SM_<Name>.glb   kept in git (it is all our own work),
                                         brought in by Tools/unreal/setup.py's
                                         "landmarks" step
  Content/Data/landmarks.json            where each stands, the lot it clears
                                         of the city's boxes, and its lights
  Saved/Landmarks/<name>_*.png           with --preview: front, three-quarter and
                                         night-ish views from a small software
                                         renderer, to check shapes quickly
"""
import importlib
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

from kit import lin  # noqa: E402

LANDMARKS = ["colony", "carlyle", "beacon", "celino", "miami_circle", "waldorf", "marlin", "post_office", "plymouth", "collins_12th", "cardozo", "breakwater", "webster", "casa_casuarina", "dyer", "sefc", "clevelander", "olympia", "panorama", "one_thousand_museum", "paramount", "newworld", "gesu", "lincoln_1111", "burdines", "bass", "city_hall", "lincoln_road_mall", "trinity_cathedral", "essex_house", "ralston", "ingraham", "courthouse", "cultural_center", "arsht", "arsht_glass", "dupont", "delano", "freedom_tower", "miami_tower",
             "tides", "waldorf_towers", "leslie", "avalon",
             "cavalier", "starlite", "boulevard", "victor", "congress", "edison", "news_cafe", "national", "raleigh"]
OUT = os.path.join(HERE, "models")
DATA = os.path.join(PROJECT, "Content", "Data", "landmarks.json")
PREVIEW = os.path.join(PROJECT, "Saved", "Landmarks")


def main():
    names = [a for a in sys.argv[1:] if not a.startswith("--")] or LANDMARKS
    preview = "--preview" in sys.argv
    os.makedirs(OUT, exist_ok=True)
    data = json.load(open(DATA)) if os.path.exists(DATA) else {"landmarks": []}
    keep = {d["name"]: d for d in data.get("landmarks", [])}
    for name in names:
        mod = importlib.import_module(name)
        mesh = mod.build()
        title = "SM_" + "".join(p.capitalize() for p in name.split("_"))
        path = os.path.join(OUT, title + ".glb")
        tris = mesh.write_glb(path, title)
        by = {k: len(v[0]) // 3 for k, v in mesh.parts.items() if len(v[0])}
        print("%s: %d triangles (%s), %d lights -> %s" % (name, tris, ", ".join("%s %d" % kv for kv in by.items()),
                                                          len(mesh.lights), os.path.relpath(path, PROJECT)))
        (sx, sz), (nx, nz) = mod.SITE["front_south"], mod.SITE["front_north"]
        ax, az = nx - sx, nz - sz
        L = math.hypot(ax, az)
        keep[name] = {
            "name": name, "mesh": "/Game/Landmarks/%s" % title,
            # The model's frame: its origin (front south corner) in the game's
            # metres, its +x along the front (unit, game x-z), its +y into the lot.
            "origin": [sx, sz], "x": [ax / L, az / L], "y": [-az / L, ax / L] if _into(mod, sx, sz, ax / L, az / L) else [az / L, -ax / L],
            "scale_x": L / mod.W,
            # The lot it clears of the city's boxes and trees (model frame), with the sidewalk in front.
            # (A building whose back is wider than its front gives its own LOT and FOOTPRINT.)
            "lot": getattr(mod, "LOT", [-1.5, -9.0, mod.W + 1.5, mod.D + 1.0]),
            # Its own footprint (the building and its front steps), for the chart and to keep plants off.
            "footprint": getattr(mod, "FOOTPRINT", [0.0, -getattr(mod, "TERRACE_OUT", 0.0), mod.W, mod.D]),
            "neon_brightness": getattr(mod, "NEON_BRIGHTNESS", 9.0),
            "lights": mesh.lights,
            "props": mesh.props,
        }
        # A block of buildings (collins_12th.py) has one of each per building, and
        # "clears": where only the city's stand-in boxes give way.
        for key in ("lots", "footprints", "clears"):
            if getattr(mod, key.upper(), None):
                keep[name][key] = getattr(mod, key.upper())
        if preview:
            render_previews(name, mesh)
    data["landmarks"] = [keep[k] for k in sorted(keep)]
    with open(DATA, "w") as f:
        json.dump(data, f, indent=1)
    print("wrote", os.path.relpath(DATA, PROJECT))


def _into(mod, sx, sz, ux, uz):
    """Whether the front's left (-uz, ux) points into the lot: away from the
    street, i.e. toward where OSM's back corners are."""
    back = mod.SITE.get("back_hint")
    if back is None:
        # Ocean Drive is east of these lots: into the lot is westward (-x).
        return -uz < 0
    return (back[0] - sx) * -uz + (back[1] - sz) * ux > 0


# --- A small software renderer for previews -------------------------------------

def render_previews(name, mesh):
    os.makedirs(PREVIEW, exist_ok=True)
    mod = importlib.import_module(name)
    W = getattr(mod, "W", 12)
    views = getattr(mod, "PREVIEWS", None) or {
        # (Far enough back to take in the whole front: 16 degrees of view fit about 13 m across.)
        "front": dict(eye=(W / 2, -60 * max(1.0, W / 12.5), 8.0), at=(W / 2, 0, 8.0), fov=16, night=False),
        "threequarter": dict(eye=(W + 14, -24, 2.0), at=(W / 2 - 1, 2, 8.5), fov=48, night=False),
        "night": dict(eye=(-9, -22, 1.8), at=(W / 2, 2, 8.5), fov=50, night=True),
    }
    for view, v in views.items():
        img = render(mesh, **v)
        from PIL import Image
        Image.fromarray(img).save(os.path.join(PREVIEW, "%s_%s.png" % (name, view)))
        print("preview", os.path.join(PREVIEW, "%s_%s.png" % (name, view)))


def render(mesh, eye, at, fov, night, size=(900, 1100)):
    size = tuple(size)
    Wd, Ht = size
    eye, at = np.asarray(eye, float), np.asarray(at, float)
    f = at - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    focal = (Ht / 2) / math.tan(math.radians(fov) / 2)
    sun = np.array([0.45, -0.6, 0.66])
    sun /= np.linalg.norm(sun)
    img = np.zeros((Ht, Wd, 3), float)
    sky_top, sky_low = (np.array([0.02, 0.03, 0.08]), np.array([0.05, 0.06, 0.14])) if night else \
        (np.array([0.25, 0.45, 0.80]), np.array([0.70, 0.80, 0.92]))
    t = np.linspace(0, 1, Ht)[:, None]
    img[:] = (sky_top * (1 - t) + sky_low * t)[:, None, :]
    depth = np.full((Ht, Wd), np.inf)
    for mat, (P, N, U, C) in mesh.parts.items():
        if not P:
            continue
        P = np.asarray(P).reshape(-1, 3, 3)
        N = np.asarray(N).reshape(-1, 3, 3)
        C = np.asarray(C).reshape(-1, 3, 4)
        rel = P - eye
        cx, cy, cz = rel @ r, rel @ u, rel @ f
        sx = Wd / 2 + focal * cx / np.maximum(cz, 1e-3)
        sy = Ht / 2 - focal * cy / np.maximum(cz, 1e-3)
        n = N.mean(1)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        base = np.clip(C[:, :, :3].mean(1), 0, 1)
        if mat == "Ground":
            # The lawn takes the grass scan's own colour in the game (white vertex colour): green here.
            base = np.where(C[:, 0, 3:4] < 0.15, base * np.array([0.22, 0.38, 0.12]), base)
        # Textured in the game (white vertex colour): their textures' own colours here.
        textured = {"Marble": (0.66, 0.37, 0.27), "Coral": (0.55, 0.47, 0.35), "Tile": (0.07, 0.29, 0.39), "Bronze": (0.07, 0.05, 0.035)}
        if mat in textured:
            base = base * np.array(textured[mat])
        if mat == "Neon":
            colour = base * (6.0 if night else 0.9) + (0.6 if night else 0.2)
        elif mat in ("Block", "BlockDim"):
            colour = base * 0.55 + (np.array([0.8, 0.6, 0.35]) if night else 0)
        elif mat in ("Glass", "Curtain", "Casement", "Pane"):
            # lit as M_LandmarkGlass lights them (Lit 0.55)
            colour = base * 0.35 + (np.array([1.0, 0.75, 0.45]) * ((C[:, 0, 3:4] * 7.31 + 0.17) % 1.0 >= 0.45) * 0.8 if night else 0)
        else:
            lam = np.clip(n @ sun, 0, 1)[:, None]
            amb = 0.35 + 0.15 * n[:, 2:3]
            colour = base * ((0.05 + 0.25 * np.clip(-n[:, 1:2], 0, 1)) * np.array([0.2, 0.4, 1.4]) if night
                             else (amb + 0.9 * lam))
        # sRGB-ish
        colour = np.clip(colour, 0, 1) ** (1 / 2.2)
        for k in np.argsort(-cz.mean(1)):
            if (cz[k] < 0.3).any():
                continue
            x, y, z = sx[k], sy[k], cz[k]
            x0, x1 = int(max(0, math.floor(x.min()))), int(min(Wd - 1, math.ceil(x.max())))
            y0, y1 = int(max(0, math.floor(y.min()))), int(min(Ht - 1, math.ceil(y.max())))
            if x0 > x1 or y0 > y1:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
            if abs(d) < 1e-9:
                continue
            w0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / d
            w1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / d
            w2 = 1 - w0 - w1
            inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not inside.any():
                continue
            zz = 1 / (w0 / z[0] + w1 / z[1] + w2 / z[2])
            sub = depth[y0:y1 + 1, x0:x1 + 1]
            win = inside & (zz < sub)
            sub[win] = zz[win]
            img[y0:y1 + 1, x0:x1 + 1][win] = colour[k]
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)


if __name__ == "__main__":
    main()
