"""The concrete armour units of a breakwater, which Fab has none of free: a
tetrapod and a dolos, as .glb models in Tools/rocks/models/ with a tileable
weathered-concrete picture made here.

    Tools/roads/.venv/bin/python -I Tools/rocks/armour.py

Shapes after the usual proportions (unit height; the "rocks" step of
Tools/unreal/setup.py and Game/ShipRocks size them):
- tetrapod: four tapered legs from one centre along a tetrahedron's corners,
  standing on three of them with the fourth up;
- dolos: a straight shank with a fluke across each end, the two flukes square
  to the shank and to each other, the shank about a third of the height thick.
"""
import io
import json
import math
import os
import struct

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "models")
SIDES = 20


class Mesh:
    def __init__(self):
        self.p, self.n, self.uv, self.i = [], [], [], []

    def tube(self, a, b, ra, rb, caps=(True, True), tile=1.0):
        """A tapered round bar from a (radius ra) to b (radius rb), with flat caps."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        axis = b - a
        length = float(np.linalg.norm(axis))
        w = axis / length
        u = np.cross(w, [0, 0, 1] if abs(w[2]) < 0.9 else [1, 0, 0])
        u /= np.linalg.norm(u)
        v = np.cross(w, u)
        slope = (ra - rb) / length
        base = len(self.p)
        for k in range(SIDES + 1):
            t = 2 * math.pi * k / SIDES
            d = math.cos(t) * u + math.sin(t) * v
            normal = d + slope * w
            normal /= np.linalg.norm(normal)
            for end, r, along in ((a, ra, 0.0), (b, rb, length)):
                self.p.append(end + r * d)
                self.n.append(normal)
                self.uv.append((k / SIDES * 2 * math.pi * max(ra, rb) / tile, along / tile))
        for k in range(SIDES):
            q = base + 2 * k
            self.i += [q, q + 2, q + 1, q + 1, q + 2, q + 3]
        for end, r, sign, cap in ((a, ra, -1, caps[0]), (b, rb, 1, caps[1])):
            if not cap:
                continue
            centre = len(self.p)
            self.p.append(end)
            self.n.append(sign * w)
            self.uv.append((0.5, 0.5))
            for k in range(SIDES + 1):
                t = 2 * math.pi * k / SIDES
                d = math.cos(t) * u + math.sin(t) * v
                self.p.append(end + r * d)
                self.n.append(sign * w)
                self.uv.append((0.5 + 0.5 * math.cos(t) * r / tile, 0.5 + 0.5 * math.sin(t) * r / tile))
            for k in range(SIDES):
                if sign > 0:
                    self.i += [centre, centre + 1 + k, centre + 2 + k]
                else:
                    self.i += [centre, centre + 2 + k, centre + 1 + k]

    def ball(self, c, r, tile=1.0):
        c = np.asarray(c, float)
        rings = SIDES // 2
        base = len(self.p)
        for j in range(rings + 1):
            phi = math.pi * j / rings
            for k in range(SIDES + 1):
                t = 2 * math.pi * k / SIDES
                d = np.array([math.sin(phi) * math.cos(t), math.sin(phi) * math.sin(t), math.cos(phi)])
                self.p.append(c + r * d)
                self.n.append(d)
                self.uv.append((k / SIDES * 2 * math.pi * r / tile, phi * r / tile))
        for j in range(rings):
            for k in range(SIDES):
                q = base + j * (SIDES + 1) + k
                self.i += [q, q + SIDES + 1, q + 1, q + 1, q + SIDES + 1, q + SIDES + 2]


def tetrapod():
    """Legs to a tetrahedron's corners, one straight up: it stands on the other three."""
    m = Mesh()
    up = np.array([0.0, 0.0, 1.0])
    legs = [up] + [np.array([math.sqrt(8) / 3 * math.cos(a), math.sqrt(8) / 3 * math.sin(a), -1 / 3])
                   for a in (0, 2 * math.pi / 3, 4 * math.pi / 3)]
    length, root, tip = 1.0, 0.34, 0.2
    for d in legs:
        m.tube(0.12 * d, length * d, root, tip, caps=(False, True))
    m.ball((0, 0, 0), 0.42)
    return m


def dolos():
    """A shank along x with a fluke across each end, one along z, the other along y."""
    m = Mesh()
    half, r, fluke = 0.55, 0.17, 0.55
    m.tube((-half, 0, 0), (half, 0, 0), r, r, caps=(False, False))
    m.tube((-half, 0, -fluke), (-half, 0, fluke), r * 1.05, r * 0.85)
    m.tube((half, -fluke, 0), (half, fluke, 0), r * 1.05, r * 0.85)
    m.ball((-half, 0, 0), r * 1.15)
    m.ball((half, 0, 0), r * 1.15)
    return m


def concrete_picture(size=1024, seed=7):
    """Weathered concrete that tiles: grey grain, a few pits, faint rust and algae stains."""
    rng = np.random.default_rng(seed)

    def tiled_noise(cells, amp):
        base = rng.random((cells, cells))
        img = Image.fromarray((base * 255).astype(np.uint8)).resize((size, size), Image.BICUBIC)
        # (resampling a periodic grid: wrap by rolling half a cell so the seam averages out)
        a = np.asarray(img, float) / 255
        return amp * (a - 0.5)

    tone = 0.56 + tiled_noise(4, 0.10) + tiled_noise(16, 0.06) + tiled_noise(64, 0.05) + tiled_noise(256, 0.07)
    grain = rng.normal(0, 0.035, (size, size))
    tone += grain
    # Pits: small dark holes of the aggregate.
    pits = np.zeros((size, size))
    for _ in range(2600):
        x, y = rng.integers(0, size, 2)
        r = rng.integers(1, 4)
        pits[max(0, y - r):y + r, max(0, x - r):x + r] = 1
    pits = np.asarray(Image.fromarray((pits * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), float) / 255
    tone -= 0.22 * pits
    stain = np.clip(tiled_noise(6, 1.0) * 2.2, 0, 1)
    rgb = np.stack([tone, tone * 0.985, tone * 0.95], -1)
    rgb[..., 0] += 0.04 * stain                       # rust
    rgb[..., 1] += 0.025 * np.clip(-tiled_noise(5, 1.0) * 2, 0, 1)  # algae near the waterline
    # Make it tile: blend the picture with itself shifted by half, weighted by distance to the edges.
    s = np.linspace(0, 1, size)
    w = np.minimum(s, 1 - s) * 2
    weight = np.minimum.outer(w, w)[..., None]
    shifted = np.roll(np.roll(rgb, size // 2, 0), size // 2, 1)
    rgb = rgb * weight + shifted * (1 - weight)
    img = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def write_glb(mesh, name, picture, path):
    # glTF is y up; these were made z up.
    p = np.asarray(mesh.p, np.float32)[:, [0, 2, 1]] * np.array([1, 1, -1], np.float32)
    n = np.asarray(mesh.n, np.float32)[:, [0, 2, 1]] * np.array([1, 1, -1], np.float32)
    uv = np.asarray(mesh.uv, np.float32)
    idx = np.asarray(mesh.i, np.uint32).reshape(-1, 3)[:, [0, 2, 1]].reshape(-1)  # (the flip above turned them inside out)
    blob = bytearray()
    views = []

    def add(data, target=None):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
        if target:
            views[-1]["target"] = target
        blob.extend(data)
        return len(views) - 1

    vp, vn, vt, vi = add(p.tobytes(), 34962), add(n.tobytes(), 34962), add(uv.tobytes(), 34962), add(idx.tobytes(), 34963)
    vimg = add(picture)
    doc = {
        "asset": {"version": "2.0", "generator": "ShipSim Tools/rocks/armour.py"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
        "meshes": [{"name": name, "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                                                  "indices": 3, "material": 0}]}],
        "accessors": [
            {"bufferView": vp, "componentType": 5126, "count": len(p), "type": "VEC3",
             "min": p.min(0).tolist(), "max": p.max(0).tolist()},
            {"bufferView": vn, "componentType": 5126, "count": len(n), "type": "VEC3"},
            {"bufferView": vt, "componentType": 5126, "count": len(uv), "type": "VEC2"},
            {"bufferView": vi, "componentType": 5125, "count": len(idx), "type": "SCALAR"},
        ],
        "materials": [{"name": "Concrete", "pbrMetallicRoughness": {
            "baseColorTexture": {"index": 0}, "metallicFactor": 0.0, "roughnessFactor": 0.95}}],
        "textures": [{"sampler": 0, "source": 0}],
        "samplers": [{"wrapS": 10497, "wrapT": 10497}],
        "images": [{"name": "T_ArmourConcrete", "bufferView": vimg, "mimeType": "image/jpeg"}],
        "bufferViews": views,
        "buffers": [{"byteLength": len(blob)}],
    }
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    while len(blob) % 4:
        blob.append(0)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack("<I4s", len(js), b"JSON") + js)
        f.write(struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))


def main():
    os.makedirs(OUT, exist_ok=True)
    picture = concrete_picture()
    for name, make in (("Tetrapod", tetrapod), ("Dolos", dolos)):
        m = make()
        path = os.path.join(OUT, name + ".glb")
        write_glb(m, name, picture, path)
        p = np.asarray(m.p)
        print("%s: %d triangles, %.2f x %.2f x %.2f, %s" % (name, len(m.i) // 3, *(p.max(0) - p.min(0)), path))


if __name__ == "__main__":
    main()
