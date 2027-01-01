"""The building kit for Tools/landmarks: triangles by material, shapes, letters, glb.

Every landmark is built in its own frame, metres, z up: x along the front (left
to right as you face it from the street), y back into the lot (the front wall at
y = 0, the building toward +y), z = 0 at the sidewalk. Each triangle belongs to
one of the materials below and carries a vertex colour (its paint, sRGB given,
stored linear) whose alpha says something to that material (MATERIALS). UVs are
world metres, projected along the face's main axis, so a texture tiles at the
same scale everywhere.
"""
import json
import math
import struct

import numpy as np

# The landmark materials (Tools/unreal/setup.py, step "landmarks", makes each):
#   Stucco  painted stucco over masonry: colour = paint; alpha = how weathered (0..1)
#   Paint   smooth painted metal or wood: colour = paint; alpha = roughness
#   Glass   window glass: colour = tint; alpha = which room light (0..1, a random per pane)
#   Neon    a lit tube or lamp: colour = what it glows; alpha = 1 tube, 0.5 bulb/LED strip
#   Fabric  awnings and umbrellas, both sides of the cloth: colour = cloth
#   Stone   keystone (oolite) cladding: colour = paint over it; alpha = how weathered
#   Ground  the game's ground scans, by alpha (GROUND): colour = a tint over the scan
#   Pane    a hotel window with depth behind the glass (uv: metres from its middle; metres over its
#           sill + 8 x its half width in decimetres, + 32 if tall); alpha = which room (as Glass)
#   Curtain a tower's curtain-wall glass: reflects the sky by day, rooms lit at night;
#           colour = the glass's tint; alpha = which room (as Glass), storeys 3.2 m
#   Marble, Coral, Tile, Bronze  painted surfaces (Tools/textures/postoffice.py): pink veined
#           marble, coral limestone, glazed blue-green roof tile (uv: metres along, down the
#           slope), dark statuary bronze: colour = a tint over the texture
#   Block   glass blocks: colour = tint; alpha = a random per block
#   Casement  a steel window with venetian blinds behind: alpha = which room (as Glass)
#   Leaf    palm fronds, grass, shrubs, both sides: colour = the leaf
#   Enamel  Paint with its colour connected (Paint's is not, so it renders black):
#           colour = paint; alpha = roughness
#   Shop    a window showing a modelled, rendered room (uv: into the rooms' atlas,
#           webster_interiors.py): alpha = how brightly it glows at night
#   Ashlar  cut keystone blocks (dyer_maps.py): the stone, its joints by alpha (1 a wall,
#           0 carving), weathering by place as Plaster's: colour = a tint over the stone
#   Coursed keystone in 0.4 m courses (bass_maps.py), no weathering atlas (it is baked into the
#           vertex colour): the stone, its joints by alpha (1 a wall, 0 carving): colour = a tint
#   Terracotta  barrel roof tile (uv: metres along the eave, up the slope): colour = a tint
#   Plaster painted stucco with its weathering painted by place (webster_maps.py):
#           colour = paint; uv: metres (x, -z), side walls (100 + y, -z), flat tops (200 + x, y)
#   Brick   buff brick in stretcher bond (olympia_maps.py), 1.26 x 1.242 m a tile (uv: metres): colour = a tint
#   Quarry  the Cultural Center's plaza tile (cultural_maps.py), 4.2672 m a repeat (uv: metres): colour = a tint
#   Foliage cards of scanned leaves, cut out (uv: into webster_maps.py's leaf.png)
#   Sprig   cards of leafy twigs, cut out, both sides (uv: into deco_sprigs.py's sprigs.png): colour = the leaf
MATERIALS = ["Stucco", "Paint", "Glass", "Neon", "Fabric", "Stone", "Ground", "Curtain",
             "Marble", "Coral", "Tile", "Bronze", "Block", "Casement", "Leaf", "Enamel",
             "Shop", "Plaster", "Foliage", "Ashlar", "Terracotta", "Brick", "Coursed", "BlockDim", "Quarry", "Clear", "Lobby", "Pane", "Sprig"]

# Ground's alpha: which surface (Tools/unreal/setup.py's lm_ground_material).
GROUND = {
    "lawn": 0.05,       # mown grass (white = the scan's own green)
    "pavers": 0.25,     # concrete pavers, herringbone
    "concrete": 0.45,   # concrete slabs: paths, a seawall's cap
    "flagstone": 0.65,  # coral stone laid as crazy paving, mortar joints between
    "rock": 0.82,       # rough oolite: boulders, cut blocks, gravel
    "mulch": 0.95,      # bark mulch, soil
}


def lin(c):
    """sRGB 0..255 to linear 0..1."""
    return [((x / 255 + 0.055) / 1.055) ** 2.4 if x > 10 else x / 255 / 12.92 for x in c[:3]]


def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


class Mesh:
    """Triangles by material: position, normal, uv (metres) and colour at each corner."""

    def __init__(self):
        self.parts = {m: ([], [], [], []) for m in MATERIALS}
        self.lights = []   # [{kind, at, ...}] for the game (Content/Data/landmarks.json)
        self.props = []    # [{kind, at, yaw, scale}]: the game's own props (Content/Data/props.json) placed here

    # --- Triangles ---------------------------------------------------------------
    def tri(self, a, b, c, mat, colour, alpha=1.0, na=None, nb=None, nc=None, uv=None):
        a, b, c = (np.asarray(v, float) for v in (a, b, c))
        flat = np.cross(b - a, c - a)
        length = np.linalg.norm(flat)
        if length < 1e-12:
            return
        flat /= length
        if uv is None:
            uv = [self._uv(v, flat) for v in (a, b, c)]
        rgba = lin(colour) + [float(alpha)]
        P, N, U, C = self.parts[mat]
        for v, n, t in ((a, na, uv[0]), (b, nb, uv[1]), (c, nc, uv[2])):
            P.append(v)
            N.append(flat if n is None else unit(n))
            U.append(t)
            C.append(rgba)
        if mat in ("Fabric", "Leaf"):
            # Canvas is thin: its other side too, facing the other way (the material
            # is one-sided, so each side is lit as itself).
            for v, n, t in ((a, na, uv[0]), (c, nc, uv[2]), (b, nb, uv[1])):
                P.append(v)
                N.append(-flat if n is None else -unit(n))
                U.append(t)
                C.append(rgba)

    @staticmethod
    def _uv(v, n):
        """World-metre UVs, projected along the face's main axis (u along the wall, v up)."""
        ax = np.abs(n)
        if ax[2] >= ax[0] and ax[2] >= ax[1]:
            return (v[0], v[1])
        if ax[0] >= ax[1]:
            return (v[1] * (1 if n[0] > 0 else -1), -v[2])
        return (v[0] * (-1 if n[1] > 0 else 1), -v[2])

    def quad(self, a, b, c, d, mat, colour, alpha=1.0, **kw):
        """a b c d anticlockwise seen from the front."""
        self.tri(a, b, c, mat, colour, alpha, **kw)
        self.tri(a, c, d, mat, colour, alpha, **kw)

    # --- Shapes -------------------------------------------------------------------
    def box(self, lo, hi, mat, colour, alpha=1.0, skip=()):
        """An axis-aligned box from corner lo to hi; skip: faces to leave out
        ('-x', '+x', '-y', '+y', '-z', '+z')."""
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        if x1 - x0 < 1e-6 or y1 - y0 < 1e-6 or z1 - z0 < 1e-6:
            return
        faces = {
            "-y": ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)),
            "+y": ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)),
            "-x": ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)),
            "+x": ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)),
            "-z": ((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)),
            "+z": ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)),
        }
        for k, f in faces.items():
            if k not in skip:
                self.quad(*f, mat, colour, alpha)

    def prism(self, outline, z0, z1, mat, colour, alpha=1.0, holes=(), sides=True, top=True, bottom=True, smooth=None):
        """A flat shape in plan (outline anticlockwise in x-y, holes clockwise or
        not, either works) from z0 up to z1. smooth: an angle (degrees) under
        which the side normals are shared between edges (round ends)."""
        import mapbox_earcut as earcut
        rings = [np.asarray(outline, float)] + [np.asarray(h, float) for h in holes]
        rings = [r if _area(r) * (1 if i == 0 else -1) > 0 else r[::-1] for i, r in enumerate(rings)]
        verts = np.concatenate(rings)
        ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
        idx = earcut.triangulate_float64(verts, ends).reshape(-1, 3)
        for i, j, k in idx:
            a, b, c = verts[i], verts[j], verts[k]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0:
                b, c = c, b
            if top:
                self.tri((*a, z1), (*b, z1), (*c, z1), mat, colour, alpha)
            if bottom:
                self.tri((*a, z0), (*c, z0), (*b, z0), mat, colour, alpha)
        if sides:
            for ring in rings:
                self.wall_ring(ring, z0, z1, mat, colour, alpha, smooth)

    def wall_ring(self, ring, z0, z1, mat, colour, alpha=1.0, smooth=None):
        """The sides of a closed ring (anticlockwise = facing out) from z0 to z1."""
        k = len(ring)
        normals = []
        for i in range(k):
            a, b = ring[i], ring[(i + 1) % k]
            d = unit(np.asarray(b) - np.asarray(a))
            normals.append(np.array([d[1], -d[0], 0.0]))
        run = 0.0
        for i in range(k):
            a, b = np.asarray(ring[i], float), np.asarray(ring[(i + 1) % k], float)
            seg = np.linalg.norm(b - a)
            n = normals[i]
            na = nb = n
            if smooth is not None:
                prev, nxt = normals[i - 1], normals[(i + 1) % k]
                if math.degrees(math.acos(np.clip(np.dot(prev, n), -1, 1))) < smooth:
                    na = unit(prev + n)
                if math.degrees(math.acos(np.clip(np.dot(nxt, n), -1, 1))) < smooth:
                    nb = unit(nxt + n)
            uv = [(run, -z0), (run + seg, -z0), (run + seg, -z1), (run, -z1)]
            self.tri((*a, z0), (*b, z0), (*b, z1), mat, colour, alpha, na, nb, nb, uv=uv[:3])
            self.tri((*a, z0), (*b, z1), (*a, z1), mat, colour, alpha, na, nb, na, uv=[uv[0], uv[2], uv[3]])
            run += seg

    def slab_x(self, outline, x0, x1, mat, colour, alpha=1.0, holes=(), smooth=None):
        """A flat shape drawn in the y-z plane (outline given as (y, z)) from x0 to x1."""
        self._slab(outline, holes, x0, x1, mat, colour, alpha, (1, 2, 0), smooth)

    def slab_y(self, outline, y0, y1, mat, colour, alpha=1.0, holes=(), smooth=None):
        """A flat shape drawn in the x-z plane (outline given as (x, z)) from y0 to y1:
        a sign or a letter on a front wall (y0 toward the street)."""
        self._slab(outline, holes, y0, y1, mat, colour, alpha, (0, 2, 1), smooth)

    def _slab(self, outline, holes, d0, d1, mat, colour, alpha, axes, smooth):
        sub = Mesh()
        sub.prism(outline, d0, d1, mat, colour, alpha, holes=holes, smooth=smooth)
        P, N, U, C = sub.parts[mat]
        out = self.parts[mat]
        ia, ib, ic = axes  # where the plan's x, y and z go
        flip = _parity(axes)
        for t in range(0, len(P), 3):
            tri = [P[t], P[t + 1], P[t + 2]]
            nrm = [N[t], N[t + 1], N[t + 2]]
            moved, mn = [], []
            for p, n in zip(tri, nrm):
                q, m = np.zeros(3), np.zeros(3)
                q[ia], q[ib], q[ic] = p[0], p[1], p[2]
                m[ia], m[ib], m[ic] = n[0], n[1], n[2]
                moved.append(q)
                mn.append(m)
            if flip:
                moved = [moved[0], moved[2], moved[1]]
                mn = [mn[0], mn[2], mn[1]]
            fn = unit(np.cross(moved[1] - moved[0], moved[2] - moved[0]))
            for q, m in zip(moved, mn):
                out[0].append(q)
                out[1].append(m)
                out[2].append(self._uv(q, fn))
                out[3].append(C[t])

    def tube(self, path, r, mat, colour, alpha=1.0, sides=8, closed=False, caps=True):
        """A round tube along a 3D polyline (a neon tube, a rail)."""
        pts = [np.asarray(p, float) for p in path]
        if closed and np.linalg.norm(pts[0] - pts[-1]) < 1e-9:
            pts = pts[:-1]
        n = len(pts)
        if n < 2:
            return
        tangents = []
        for i in range(n):
            if closed:
                t = unit(pts[(i + 1) % n] - pts[i - 1])
            else:
                t = unit(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
            tangents.append(t)
        # A frame carried along the path (parallel transport).
        up = np.array([0, 0, 1.0]) if abs(tangents[0][2]) < 0.9 else np.array([1.0, 0, 0])
        frames = []
        u = unit(np.cross(tangents[0], up))
        for i in range(n):
            t = tangents[i]
            u = unit(u - np.dot(u, t) * t)
            if np.linalg.norm(u) < 1e-6:
                u = unit(np.cross(t, up))
            frames.append((u, np.cross(t, u)))
        # (Neon is bent in smooth curves, so the rings need no mitre.)
        rings = []
        for i in range(n):
            u, v = frames[i]
            ring = []
            for s in range(sides):
                f = 2 * math.pi * s / sides
                d = math.cos(f) * u + math.sin(f) * v
                ring.append((pts[i] + r * d, d))
            rings.append(ring)
        segs = n if closed else n - 1
        for i in range(segs):
            A, B = rings[i], rings[(i + 1) % n]
            for s in range(sides):
                s1 = (s + 1) % sides
                self.tri(A[s][0], A[s1][0], B[s1][0], mat, colour, alpha, A[s][1], A[s1][1], B[s1][1])
                self.tri(A[s][0], B[s1][0], B[s][0], mat, colour, alpha, A[s][1], B[s1][1], B[s][1])
        if caps and not closed:
            for ring, t, sign in ((rings[0], tangents[0], -1), (rings[-1], tangents[-1], 1)):
                c = pts[0] if sign < 0 else pts[-1]
                for s in range(sides):
                    s1 = (s + 1) % sides
                    if sign > 0:
                        self.tri(c, ring[s][0], ring[s1][0], mat, colour, alpha)
                    else:
                        self.tri(c, ring[s1][0], ring[s][0], mat, colour, alpha)

    def light(self, **kw):
        self.lights.append(kw)

    def count(self):
        return sum(len(p[0]) // 3 for p in self.parts.values())

    # --- Out ---------------------------------------------------------------------
    def write_glb(self, path, name):
        """One mesh, a primitive per material (named as MATERIALS), glTF axes (y up)."""
        blob = bytearray()
        views, accessors, prims, mats = [], [], [], []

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

        total = 0
        for m, (P, N, U, C) in self.parts.items():
            if not len(P):
                continue
            pos = gltf(np.array(P))
            nrm = gltf(np.array(N))
            uv1 = getattr(self, "extra_uv", {}).get(m)
            channels = [pos, nrm, np.array(U), np.array(C)]
            if uv1 is not None:
                channels.append(np.asarray(uv1))
            corners = np.round(np.concatenate(channels, 1), 5)
            unique, index = np.unique(corners, axis=0, return_inverse=True)
            index = index.reshape(-1)
            n = unique[:, 3:6]
            n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
            attributes = {
                "POSITION": accessor(unique[:, 0:3].astype("<f4"), "VEC3", 5126, 34962, True),
                "NORMAL": accessor(n.astype("<f4"), "VEC3", 5126, 34962),
                "TEXCOORD_0": accessor(unique[:, 6:8].astype("<f4"), "VEC2", 5126, 34962),
                "COLOR_0": accessor(unique[:, 8:12].astype("<f4"), "VEC4", 5126, 34962),
            }
            if uv1 is not None:
                attributes["TEXCOORD_1"] = accessor(unique[:, 12:14].astype("<f4"), "VEC2", 5126, 34962)
            mats.append({"name": "M_Landmark" + m, "doubleSided": False,
                         "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.8}})
            prims.append({"attributes": attributes, "indices": accessor(index.astype("<u4"), "SCALAR", 5125, 34963),
                          "material": len(mats) - 1})
            total += len(index) // 3
        doc = {"asset": {"version": "2.0", "generator": "Tools/landmarks"}, "scene": 0,
               "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
               "meshes": [{"name": name, "primitives": prims}], "materials": mats,
               "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": 0}]}
        blob.extend(b"\0" * (-len(blob) % 4))
        doc["buffers"][0]["byteLength"] = len(blob)
        text = json.dumps(doc, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        with open(path, "wb") as out:
            out.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(text) + 8 + len(blob)))
            out.write(struct.pack("<I4s", len(text), b"JSON") + text)
            out.write(struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
        return total


def gltf(v):
    """z up (x, y, z) to glTF's y up, both right-handed."""
    v = np.asarray(v, float)
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)


def _area(r):
    x, y = r[:, 0], r[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def _parity(axes):
    """Whether moving plan axes (x, y, z) to `axes` mirrors the shape."""
    perm = list(axes)
    inv = 0
    for i in range(3):
        for j in range(i + 1, 3):
            inv += perm[i] > perm[j]
    return inv % 2 == 1


# --- Outlines (2D) --------------------------------------------------------------

def arc(cx, cy, r, a0, a1, steps=None):
    """Points on a circle from angle a0 to a1 (degrees, anticlockwise if a1 > a0)."""
    steps = steps or max(2, int(abs(a1 - a0) / 7.5))
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / steps))) for i in range(steps + 1)]


def rounded_rect(x0, y0, x1, y1, r, corners=(True, True, True, True)):
    """Anticlockwise; corners: (x0y0, x1y0, x1y1, x0y1) rounded or square."""
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    out = []
    spec = [((x0 + r, y0 + r), 180, 270, (x0, y0)), ((x1 - r, y0 + r), 270, 360, (x1, y0)),
            ((x1 - r, y1 - r), 0, 90, (x1, y1)), ((x0 + r, y1 - r), 90, 180, (x0, y1))]
    for (c, a0, a1, sq), round_it in zip(spec, corners):
        if round_it and r > 1e-6:
            out += arc(c[0], c[1], r, a0, a1)
        else:
            out.append(sq)
    return out


def offset_polyline(pts, d):
    """A polyline moved sideways by d (left of its direction), mitred."""
    pts = [np.asarray(p, float) for p in pts]
    out = []
    for i in range(len(pts)):
        if i == 0:
            t = unit(pts[1] - pts[0])
        elif i == len(pts) - 1:
            t = unit(pts[-1] - pts[-2])
        else:
            t1, t2 = unit(pts[i] - pts[i - 1]), unit(pts[i + 1] - pts[i])
            t = unit(t1 + t2)
            if np.linalg.norm(t) < 1e-6:
                t = t1
        n = np.array([-t[1], t[0]])
        scale = 1.0
        if 0 < i < len(pts) - 1:
            t1 = unit(pts[i] - pts[i - 1])
            scale = 1 / max(np.dot(n, np.array([-t1[1], t1[0]])), 0.3)
        out.append(pts[i] + n * d * scale)
    return out


def stroke_outline(pts, w, closed=False):
    """The outline of a stroke of width w along a polyline: (outer, holes)."""
    if closed:
        outer = offset_polyline(pts + [pts[0], pts[1]], w / 2)[1:-1]
        inner = offset_polyline(pts + [pts[0], pts[1]], -w / 2)[1:-1]
        a = _area(np.asarray(outer))
        return (outer, [inner]) if abs(a) > abs(_area(np.asarray(inner))) else (inner, [outer])
    left = offset_polyline(pts, w / 2)
    right = offset_polyline(pts, -w / 2)
    return left + right[::-1], []
