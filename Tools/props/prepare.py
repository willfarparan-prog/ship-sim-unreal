"""Make the props ready for setup.py's "props" step.

    python3 -I Tools/props/prepare.py [--list] [--table=Tools/rocks/assets.json] [Slug ...]

For every prop of assets.json with a "role" (one to be placed) whose model is a
.glb or .gltf: a pack ("split": true, or a list of which objects to keep: a .glb
holding many objects laid out side by side) is cut into its objects, meshes whose
boxes touch seen from above being one object; any other is one object, less the
meshes "drop" names (a water plane, a base of sand). Each object goes to
Saved/Props/pieces/<slug>/<slug>_<NN>.glb holding only what it uses, its origin
on its lowest point, below its middle (or, for lamps, signals, signs and
poles, below the middle of its lowest part: the pole, not the arm). Saved/Props/pieces/pieces.json lists them with
their size and which way they reach out from the foot. An .fbx or .obj model is
listed as it is; your own lifeguard tower ("local": a .rar under
$SHIPSIM_ASSETS) is unpacked there first. An .obj that came without its .mtl
gets one ("colour": its picture), and "recolour" makes copies of one in other
colours (a red buoy from a green one); "upright" stands one up that lies on its
side. "strip" names glTF material maps to leave
out (say "normalTexture", or "pbrMetallicRoughness.metallicRoughnessTexture").
--list only says what it would do. --table: another table's models (the rocks');
"file" names a model of the project's own (Tools/rocks/models) instead of a gathered one.
"""
import json
import os
import shutil
import struct
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
ASSETS = os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets"))
OUT = os.path.join(PROJECT, "Saved", "Props", "pieces")
# The roles whose models reach out from a pole: their origin goes at the pole's foot.
FOOTED = {"light_main", "light_street", "signal", "sign", "pole"}


def source(folder, prefer=None):
    """The model of one gathered prop: the file named, else a .glb, .gltf, .fbx or .obj."""
    found = {}
    for root, _, files in sorted(os.walk(folder)):
        for f in sorted(files):
            if prefer and f == prefer:
                return os.path.join(root, f)
            ext = os.path.splitext(f)[1].lower()
            if ext in (".glb", ".gltf", ".fbx", ".obj"):
                found.setdefault(ext, os.path.join(root, f))
    for ext in (".glb", ".gltf", ".fbx", ".obj"):
        if ext in found:
            return found[ext]
    return None


def load(path):
    """A glTF's document and its one binary buffer (a .gltf's files read in)."""
    data = open(path, "rb").read()
    if path.lower().endswith(".glb"):
        size = struct.unpack("<I", data[12:16])[0]
        doc = json.loads(data[20:20 + size])
        rest = data[20 + size:]
        blob = rest[8:8 + struct.unpack("<I", rest[:4])[0]] if rest else b""
        return doc, blob
    doc = json.loads(data)
    base = os.path.dirname(path)
    # Every buffer and image file appended to one buffer.
    blob = bytearray()
    starts = []
    for b in doc.get("buffers", []):
        starts.append(len(blob))
        blob += open(os.path.join(base, b["uri"]), "rb").read()
        blob += b"\0" * (-len(blob) % 4)
    for v in doc.get("bufferViews", []):
        v["byteOffset"] = v.get("byteOffset", 0) + starts[v.get("buffer", 0)]
        v["buffer"] = 0
    for im in doc.get("images", []):
        if "uri" in im:
            raw = open(os.path.join(base, im.pop("uri").replace("%20", " ")), "rb").read()
            doc.setdefault("bufferViews", []).append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw)})
            im["bufferView"] = len(doc["bufferViews"]) - 1
            im.setdefault("mimeType", "image/png" if raw[:4] == b"\x89PNG" else "image/jpeg")
            blob += raw
            blob += b"\0" * (-len(blob) % 4)
    doc["buffers"] = [{"byteLength": len(blob)}]
    return doc, bytes(blob)


def local(node):
    if "matrix" in node:
        return np.array(node["matrix"], dtype=float).reshape(4, 4).T
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4)
    m[:3, :3] = r * np.array(node.get("scale", [1, 1, 1]))
    m[:3, 3] = node.get("translation", [0, 0, 0])
    return m


def meshes(doc):
    """Every mesh in the scene: (mesh, world matrix, box min, box max, name)."""
    out = []

    def walk(i, parent, names):
        node = doc["nodes"][i]
        m = parent @ local(node)
        name = node.get("name", "")
        if "mesh" in node:
            lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
            for p in doc["meshes"][node["mesh"]]["primitives"]:
                a = doc["accessors"][p["attributes"]["POSITION"]]
                mn, mx = np.array(a["min"], float), np.array(a["max"], float)
                for c in range(8):
                    v = m @ np.array([mx[0] if c & 1 else mn[0], mx[1] if c & 2 else mn[1], mx[2] if c & 4 else mn[2], 1])
                    lo, hi = np.minimum(lo, v[:3]), np.maximum(hi, v[:3])
            out.append((node["mesh"], m, lo, hi, names + [name]))
        for c in node.get("children", []):
            walk(c, m, names + [name])

    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        walk(root, np.eye(4), [])
    return out


def positions(doc, blob, mesh, m):
    """A mesh's vertices in the pack's space (float positions only; None if not)."""
    out = []
    for p in doc["meshes"][mesh]["primitives"]:
        a = doc["accessors"][p["attributes"]["POSITION"]]
        if a.get("componentType") != 5126 or "bufferView" not in a:
            return None
        v = doc["bufferViews"][a["bufferView"]]
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = v.get("byteStride", 12)
        raw = np.frombuffer(blob, dtype=np.uint8, count=stride * (a["count"] - 1) + 12, offset=start)
        pts = np.lib.stride_tricks.as_strided(np.frombuffer(raw.tobytes(), np.float32), shape=(a["count"], 3), strides=(stride, 4))
        out.append(pts.astype(float) @ m[:3, :3].T + m[:3, 3])
    return np.concatenate(out) if out else None


def foot(doc, blob, parts, members, lo, hi):
    """Where an object stands (x, z): under the middle of its lowest few centimetres."""
    pts = [positions(doc, blob, parts[i][0], parts[i][1]) for i in members]
    if any(p is None for p in pts):
        return (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
    pts = np.concatenate(pts)
    low = pts[pts[:, 1] <= lo[1] + 0.04 * max(hi[1] - lo[1], 1e-9)]
    if not len(low):
        return (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
    return float((low[:, 0].min() + low[:, 0].max()) / 2), float((low[:, 2].min() + low[:, 2].max()) / 2)


def crossarm(doc, blob, parts, members, lo, hi, at):
    """A utility pole's top crossarm, for the wires: which way it runs (glTF x, z),
    where along that its ends are from the foot, its height and the pole's top."""
    pts = [positions(doc, blob, parts[i][0], parts[i][1]) for i in members]
    if any(p is None for p in pts):
        return None
    pts = np.concatenate(pts)
    h = hi[1] - lo[1]
    top = pts[pts[:, 1] >= lo[1] + 0.9 * h]
    xz = top[:, [0, 2]] - np.array(at)
    out = np.hypot(xz[:, 0], xz[:, 1]) > 0.06 * h  # off the pole itself
    if out.sum() < 10:
        return None
    w, v = np.linalg.eigh(xz[out].T @ xz[out])
    u = v[:, np.argmax(w)]
    along = xz @ u
    return [float(u[0]), float(u[1]), float(along.min()), float(along.max()),
            float(np.median(top[out][:, 1]) - lo[1]), float(top[:, 1].max() - lo[1])]


def objects(parts, gap):
    """The parts grouped into objects: parts whose boxes, seen from above, touch
    (within `gap` of the pack's size) are one object. Biggest first... then by place."""
    n = len(parts)
    up = list(range(n))

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    for i in range(n):
        for j in range(i + 1, n):
            a, b = parts[i], parts[j]
            if (a[2][0] <= b[3][0] + gap and b[2][0] <= a[3][0] + gap and
                    a[2][2] <= b[3][2] + gap and b[2][2] <= a[3][2] + gap):
                up[top(i)] = top(j)
    groups = {}
    for i in range(n):
        groups.setdefault(top(i), []).append(i)
    found = []
    for members in groups.values():
        lo = np.min([parts[i][2] for i in members], axis=0)
        hi = np.max([parts[i][3] for i in members], axis=0)
        found.append((members, lo, hi))
    # In rows across the pack, as an artist lays them out.
    found.sort(key=lambda g: (round(float(g[1][2]), 1), round(float(g[1][0]), 1)))
    return found


def write(doc, blob, parts, members, lo, at, path, strip=None):
    """One object as a .glb of its own: its meshes flattened, its foot (at, x and z;
    its lowest point, lo) on the origin."""
    shift = np.eye(4)
    shift[:3, 3] = [-at[0], -lo[1], -at[1]]
    new = {"asset": {"version": "2.0", "generator": "ShipSim props prepare"}, "scene": 0}
    keep = {"meshes": {}, "materials": {}, "textures": {}, "images": {}, "samplers": {}, "accessors": {}, "bufferViews": {}}
    lists = {k: [] for k in keep}
    out = bytearray()

    strip = set(strip or ())

    def take(kind, i):
        if i in keep[kind]:
            return keep[kind][i]
        item = json.loads(json.dumps(doc[kind][i]))
        if kind == "materials" and item.get("alphaMode") == "BLEND":
            # Unreal's glTF import fails on blended materials (the model comes in plain
            # white): cut them out by their alpha instead.
            item["alphaMode"], item["alphaCutoff"] = "MASK", 0.5
        if kind == "materials":  # maps that come out wrong in Unreal (a face lit from behind, all in shade)
            for key in strip:  # "a.b": b inside a
                *path, last = key.split(".")
                at = item
                for k in path:
                    at = at.get(k, {}) if isinstance(at, dict) else {}
                if isinstance(at, dict):
                    at.pop(last, None)
        keep[kind][i] = len(lists[kind])
        lists[kind].append(item)
        if kind == "bufferViews":
            start = item.get("byteOffset", 0)
            raw = blob[start:start + item["byteLength"]]
            out.extend(b"\0" * (-len(out) % 4))
            item["byteOffset"] = len(out)
            item["buffer"] = 0
            out.extend(raw)
        elif kind == "accessors":
            if "bufferView" in item:
                item["bufferView"] = take("bufferViews", item["bufferView"])
            if "sparse" in item:
                for k in ("indices", "values"):
                    item["sparse"][k]["bufferView"] = take("bufferViews", item["sparse"][k]["bufferView"])
        elif kind == "images":
            if "bufferView" in item:
                item["bufferView"] = take("bufferViews", item["bufferView"])
        elif kind == "textures":
            if "source" in item:
                item["source"] = take("images", item["source"])
            if "sampler" in item:
                item["sampler"] = take("samplers", item["sampler"])
            for ext in item.get("extensions", {}).values():
                if "source" in ext:
                    ext["source"] = take("images", ext["source"])
        elif kind == "materials":
            def fix(o):
                if isinstance(o, dict):
                    for k, v in o.items():
                        if k.endswith("Texture") and isinstance(v, dict) and "index" in v:
                            v["index"] = take("textures", v["index"])
                        fix(v)
            fix(item)
        elif kind == "meshes":
            for p in item["primitives"]:
                p["attributes"] = {k: take("accessors", v) for k, v in p["attributes"].items()}
                if "indices" in p:
                    p["indices"] = take("accessors", p["indices"])
                if "material" in p:
                    p["material"] = take("materials", p["material"])
                for t in p.get("targets", []):
                    for k in t:
                        t[k] = take("accessors", t[k])
        return keep[kind][i]

    nodes = []
    for i in members:
        mesh, m, _, _, names = parts[i]
        world = shift @ m
        nodes.append({"name": names[-1] or "part", "mesh": take("meshes", mesh),
                      "matrix": [float(v) for v in world.T.reshape(-1)]})
    new["nodes"] = nodes
    new["scenes"] = [{"nodes": list(range(len(nodes)))}]
    for k, v in lists.items():
        if v:
            new[k] = v
    for k in ("extensionsUsed", "extensionsRequired"):
        if k in doc:
            new[k] = doc[k]
    out.extend(b"\0" * (-len(out) % 4))
    new["buffers"] = [{"byteLength": len(out)}]
    text = json.dumps(new, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(text) + 8 + len(out)))
        f.write(struct.pack("<I4s", len(text), b"JSON") + text)
        f.write(struct.pack("<I4s", len(out), b"BIN\0") + bytes(out))


def copy_obj(path, into, name, folder, colour=None, hue=None, saturation=1.0, upright=False):
    """A copy of an .obj as <into>/<name>.obj, with its .mtl and colour picture beside it:
    `colour` (a picture under the prop's folder) for one that came without an .mtl,
    or its own picture with its coloured parts turned to `hue` (degrees; the grey
    ones left as they are) and `saturation` times as strong. `upright` stands up a
    model that lies on its side (a tyre: turned a quarter about x)."""
    from PIL import Image
    os.makedirs(into, exist_ok=True)
    lines = open(path, encoding="latin-1").read().splitlines()
    used = [l.split(None, 1)[1].strip() for l in lines if l.startswith("usemtl ")]
    lib = next((l.split(None, 1)[1].strip() for l in lines if l.startswith("mtllib ")), None)
    if colour:
        picture = os.path.join(folder, colour)
        materials = {m: None for m in used} or {name: None}
    else:
        materials, current = {}, None
        for l in open(os.path.join(os.path.dirname(path), lib), encoding="latin-1").read().splitlines():
            if l.startswith("newmtl "):
                current = l.split(None, 1)[1].strip()
                materials[current] = None
            elif l.strip().startswith("map_Kd ") and current:
                materials[current] = l.strip().split(None, 1)[1]
        picture = os.path.join(os.path.dirname(path), next(v for v in materials.values() if v))
    if upright:
        def turn(l):
            if l.startswith(("v ", "vn ")):
                k, x, y, z = l.split()[:4]
                return "%s %s %.6g %s" % (k, x, -float(z), y)
            return l
        lines = [turn(l) for l in lines]
    image = Image.open(picture).convert("RGB")
    if hue is not None:
        h, s, v = [np.asarray(c, dtype=np.float32) for c in image.convert("HSV").split()]
        coloured = np.clip((s - 15) / 20, 0, 1)  # the greys stay grey
        h = np.where(coloured > 0, (hue % 360) * 256 / 360, h)
        s = np.clip(s * (1 + (saturation - 1) * coloured), 0, 255)
        image = Image.merge("HSV", [Image.fromarray(c.astype(np.uint8)) for c in (h, s, v)]).convert("RGB")
    image.save(os.path.join(into, name + "_colour.jpg"), quality=92)
    with open(os.path.join(into, name + ".mtl"), "w") as f:
        for m in materials:
            f.write("newmtl %s\nKd 1 1 1\nmap_Kd %s_colour.jpg\n\n" % (m, name))
    with open(os.path.join(into, name + ".obj"), "w", encoding="latin-1") as f:
        f.write("mtllib %s.mtl\n" % name)
        f.write("\n".join(l for l in lines if not l.startswith("mtllib ")) + "\n")
    return os.path.join(into, name + ".obj")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    listing = "--list" in sys.argv
    table = json.load(open(next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--table=")),
                                os.path.join(HERE, "assets.json"))))
    top = os.path.join(ASSETS, table["folder"])
    path_json = os.path.join(OUT, "pieces.json")
    report = json.load(open(path_json)) if os.path.exists(path_json) else {}
    for a in table["assets"]:
        if a.get("skip") or not a.get("role") or a.get("existing") or (args and a["slug"] not in args):
            continue
        target = os.path.join(OUT, a["slug"])
        if a.get("local"):
            archive = os.path.join(ASSETS, a["local"])
            print("%s: your own, from %s" % (a["slug"], archive))
            if not listing:
                os.makedirs(target, exist_ok=True)
                names = subprocess.run(["/usr/bin/bsdtar", "-tf", archive], check=True, capture_output=True, text=True).stdout.splitlines()
                for name in names:
                    full = os.path.realpath(os.path.join(target, name))
                    if not full.startswith(os.path.realpath(target) + os.sep):
                        raise ValueError("%s: %s would land outside %s" % (archive, name, target))
                subprocess.run(["/usr/bin/bsdtar", "-xf", archive, "-C", target], check=True)
                model = source(target)
                report[a["slug"]] = [{"name": a["slug"], "file": model}] if model else []
            continue
        folder = os.path.join(top, a["category"], a["slug"])
        path = os.path.join(PROJECT, a["file"]) if a.get("file") else source(folder, a.get("model"))
        if not path:
            print("%s: no model (run Tools/props/gather.py)" % a["slug"])
            continue
        if not path.lower().endswith((".glb", ".gltf")):
            print("%s: %s, as it is" % (a["slug"], os.path.basename(path)))
            report[a["slug"]] = [{"name": a["slug"], "file": path}]
            if listing:
                continue
            if a.get("colour") or a.get("recolour"):
                if os.path.isdir(target):
                    shutil.rmtree(target)
            if a.get("colour"):  # an .obj that came without its .mtl
                path = copy_obj(path, os.path.join(target, a["slug"]), a["slug"], folder, colour=a["colour"],
                                upright=a.get("upright", False))
                report[a["slug"]] = [{"name": a["slug"], "file": path}]
            for name, how in a.get("recolour", {}).items():  # the same model in another colour
                print("  %s: %s recoloured" % (name, a["slug"]))
                report[a["slug"]].append({"name": name, "file": copy_obj(path, os.path.join(target, name), name, folder, **how)})
            continue
        doc, blob = load(path)
        parts = meshes(doc)
        drop = a.get("drop", [])
        parts = [p for p in parts if not any(d in "/".join(p[4]) for d in drop)]
        lo = np.min([p[2] for p in parts], axis=0)
        hi = np.max([p[3] for p in parts], axis=0)
        if a.get("split") == "mesh":  # a pack of things standing in one another: each mesh its own
            found = sorted(([i], parts[i][2], parts[i][3]) for i in range(len(parts)))
            found = sorted(found, key=lambda f: (f[1][2], f[1][0]))
        elif a.get("split"):
            found = objects(parts, a.get("gap", 0.002) * float(np.max(hi - lo)))
        else:
            found = [(list(range(len(parts))), lo, hi)]
        want = a.get("keep") or (a["split"] if isinstance(a.get("split"), list) else range(1, len(found) + 1))
        print("%s: %d meshes, %d object%s, from %s" % (a["slug"], len(parts), len(found), "" if len(found) == 1 else "s", os.path.basename(path)))
        if not listing:
            os.makedirs(target, exist_ok=True)
            for f in os.listdir(target):
                os.remove(os.path.join(target, f))
        pieces = []
        for n, (members, glo, ghi) in enumerate(found, 1):
            names = sorted({parts[i][4][-2] if len(parts[i][4]) > 1 else parts[i][4][-1] for i in members})
            size = ghi - glo
            line = "  %02d  %7.2f x %7.2f x %7.2f  %3d meshes  %s" % (n, size[0], size[1], size[2], len(members), ", ".join(names)[:60])
            if n not in want:
                if listing:
                    print(line + "  (left out)")
                continue
            # Things that reach out over the road stand on their foot; the rest on their middle.
            at = foot(doc, blob, parts, members, glo, ghi) if a["role"] in FOOTED else ((glo[0] + ghi[0]) / 2, (glo[2] + ghi[2]) / 2)
            # Which way it reaches out from its foot (glTF x, z), as a share of its width.
            reach = [((glo[0] + ghi[0]) / 2 - at[0]), ((glo[2] + ghi[2]) / 2 - at[1])]
            print(line + "  reach %.2f, %.2f" % (reach[0], reach[1]))
            if not listing:
                name = a["slug"] if len(want) == 1 else "%s_%02d" % (a["slug"], n)
                file = os.path.join(target, name + ".glb")
                write(doc, blob, parts, members, glo, at, file, a.get("strip"))
                pieces.append({"name": name, "file": file, "size": [float(v) for v in size], "reach": [float(v) for v in reach]})
                if a["role"] == "pole":
                    arm = crossarm(doc, blob, parts, members, glo, ghi, at)
                    if arm:
                        pieces[-1]["arm"] = arm
                        print("      crossarm (%.2f, %.2f) from %.2f to %.2f m at %.2f, top %.2f" % tuple(arm))
        report[a["slug"]] = pieces
    if not listing:
        os.makedirs(OUT, exist_ok=True)
        json.dump(report, open(path_json, "w"), indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
