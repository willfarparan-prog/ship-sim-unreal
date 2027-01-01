"""Read a .glb's vertices (no other library), for sizing the marina models.

Some models carry a few stray vertices far from the rest, which blow up their
bounding box (the fog signal building's is four times its size). trimmed_bounds
drops values cut off from the rest by a wide gap in the outer 2 % of the points,
and gives the box in Unreal's axes as Interchange imports a glb: centimetres,
X = glTF x, Y = glTF z, Z = glTF y (up).
"""
import json
import struct

import numpy as np

KIND = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def _chunks(path):
    data = open(path, "rb").read()
    if data[:4] != b"glTF":
        raise ValueError("%s: not a glb" % path)
    off, doc, binary = 12, None, b""
    while off + 8 <= len(data):
        length, kind = struct.unpack_from("<II", data, off)
        chunk = data[off + 8: off + 8 + length]
        if kind == 0x4E4F534A:
            doc = json.loads(chunk)
        elif kind == 0x004E4942:
            binary = chunk
        off += 8 + length
    return doc, binary


def _accessor(doc, binary, index):
    a = doc["accessors"][index]
    view = doc["bufferViews"][a["bufferView"]]
    kind, width = np.dtype(KIND[a["componentType"]]), WIDTH[a["type"]]
    start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = view.get("byteStride", 0) or kind.itemsize * width
    raw = np.frombuffer(binary, dtype=np.uint8, count=stride * (a["count"] - 1) + kind.itemsize * width, offset=start)
    rows = np.lib.stride_tricks.as_strided(raw, shape=(a["count"], kind.itemsize * width), strides=(stride, 1)).copy()
    return rows.view(kind).reshape(a["count"], width).astype(np.float64)


def _local(node):
    if "matrix" in node:
        return np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4)
    m[:3, :3] = r * np.array(node.get("scale", [1, 1, 1]))
    m[:3, 3] = node.get("translation", [0, 0, 0])
    return m


def points(path, most=200000):
    """The model's vertices in glTF axes (metres, Y up), every node's transform applied."""
    doc, binary = _chunks(path)
    found = []

    def walk(i, parent):
        node = doc["nodes"][i]
        m = parent @ _local(node)
        if "mesh" in node:
            for prim in doc["meshes"][node["mesh"]]["primitives"]:
                if "POSITION" in prim["attributes"]:
                    v = _accessor(doc, binary, prim["attributes"]["POSITION"])
                    found.append(v @ m[:3, :3].T + m[:3, 3])
        for child in node.get("children", []):
            walk(child, m)

    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        walk(root, np.eye(4))
    p = np.concatenate(found)
    return p[:: len(p) // most + 1] if len(p) > most else p


def _trim(v):
    v = np.sort(v)
    span = v[-1] - v[0]
    if span <= 0:
        return v[0], v[-1]
    k = max(1, int(len(v) * 0.02))
    lo, hi = 0, len(v) - 1
    for i in range(min(k, len(v) - 1)):
        if v[i + 1] - v[i] > 0.08 * span:
            lo = i + 1
    for i in range(len(v) - 1, max(len(v) - 1 - k, 0), -1):
        if v[i] - v[i - 1] > 0.08 * span:
            hi = i - 1
    return v[lo], v[hi]


def trimmed_bounds(path):
    """(min, max) in Unreal centimetres, stray vertices left out."""
    p = points(path)
    ue = np.stack([p[:, 0], p[:, 2], p[:, 1]], axis=1) * 100
    pairs = [_trim(ue[:, i]) for i in range(3)]
    return [float(a) for a, _ in pairs], [float(b) for _, b in pairs]
