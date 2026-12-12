"""Rig a still character model to walk: fit the mannequin's skeleton inside it,
weight its skin to the bones, and write a skinned glTF that Tools/unreal/setup.py
(SHIPSIM_STEPS=jason) brings in on the mannequin's own skeleton, so Epic's
motion-captured clips play on it as they are.

  python3 -I Tools/walker/rig.py [model.glb] [--height 183] [--name Jason]

Made for a single standing figure, arms hanging at its sides, facing +Z with Y
up (the glTF convention, and what image-to-3D tools write). Needs numpy.
Reads Saved/Walker/manny.json, the mannequin's skeleton (setup.py's walker step
writes it). Writes Saved/Walker/SKM_<name>.glb and, to check the fit by eye,
Saved/Walker/rig-front.png and rig-side.png: the skin coloured by the bone that
moves it most, the joints as white dots.

How: the body is cut into 1 cm slices; in each, the separate pieces (two legs,
the torso, an arm either side) tell where the limbs are, and the joints go in
the middle of them at the heights the mannequin has them (scaled). Every bone
keeps the mannequin's own axes, only turned to lie along this body's limb, so a
clip's rotations bend this body as they bend Manny's. Each bit of skin follows
the bones of its own part (an arm, a leg, the trunk) by distance to them, then
smoothed over the surface.
"""
import json
import math
import os
import site
import struct
import sys
import zlib

sys.path.append(site.getusersitepackages())
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.normpath(os.path.join(HERE, "..", ".."))
WORK = os.path.join(PROJECT, "Saved", "Walker")
DEFAULT = os.path.join(os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets")), "Characters", "jason-duval-gta-vi", "source", "Jason Duval.glb")
MANNY_HEIGHT = 180.0  # cm, the mannequin's

# --- glTF in ------------------------------------------------------------------

KINDS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
SIZES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path):
    data = open(path, "rb").read()
    magic, _, _ = struct.unpack("<4sII", data[:12])
    assert magic == b"glTF", "not a glb"
    size = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20:20 + size])
    at = 20 + size
    blen = struct.unpack("<I", data[at:at + 4])[0]
    return doc, data[at + 8:at + 8 + blen]


def accessor(doc, binary, index):
    a = doc["accessors"][index]
    view = doc["bufferViews"][a["bufferView"]]
    kind = KINDS[a["componentType"]]
    width = SIZES[a["type"]]
    start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = view.get("byteStride", 0)
    item = np.dtype(kind).itemsize * width
    if stride and stride != item:
        raw = np.frombuffer(binary, np.uint8, count=stride * a["count"], offset=start).reshape(a["count"], stride)[:, :item]
        out = np.ascontiguousarray(raw).view(kind).reshape(a["count"], width)
    else:
        out = np.frombuffer(binary, kind, count=a["count"] * width, offset=start).reshape(a["count"], width)
    return out.astype(np.float64) if kind == np.float32 else out


# --- Rotations (UE axes: X the figure's left, Y its front, Z up; cm) -----------

def q_to_m(q):
    x, y, z, w = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def m_to_q(m):
    t = np.trace(m)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4]
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        q = [s / 4, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        q = [(m[0, 1] + m[1, 0]) / s, s / 4, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
    else:
        s = math.sqrt(1 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        q = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, s / 4, (m[1, 0] - m[0, 1]) / s]
    q = np.array(q)
    return q / np.linalg.norm(q)


def between(a, b):
    """The smallest rotation taking direction a to direction b."""
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    v = np.cross(a, b)
    c = float(np.dot(a, b))
    if c < -0.9999:
        axis = np.cross(a, [1, 0, 0]) if abs(a[0]) < 0.9 else np.cross(a, [0, 1, 0])
        axis /= np.linalg.norm(axis)
        return 2 * np.outer(axis, axis) - np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


# --- The mannequin -------------------------------------------------------------

def load_manny(path):
    bones = json.load(open(path))["bones"]
    names = [b["name"] for b in bones]
    world = [(np.array(b["world"][:3]), q_to_m(b["world"][3:])) for b in bones]
    local = [np.array(b["local"][:3]) for b in bones]
    parents = []
    if all("parent" in b for b in bones):
        index = {n: i for i, n in enumerate(names)}
        return names, [index.get(b["parent"], -1) for b in bones], world, local
    # (Older files without parents: the bone whose transform carries the local offset onto the world place.)
    for i, b in enumerate(bones):
        best, err = -1, 1e9
        for j in range(i - 1, -1, -1):
            p, r = world[j]
            e = np.linalg.norm(p + r @ local[i] - world[i][0])
            if e < err:
                best, err = j, e
            if e < 0.05:
                break
        parents.append(best if i > 0 and err < 0.5 else -1)
    return names, parents, world, local


# --- Slices and their pieces ---------------------------------------------------

def pieces(xy, cell=0.5):
    """Label the separate pieces of one slice's points (8-connected on a grid, gaps under ~1 cm bridged)."""
    lo = xy.min(0)
    ij = np.floor((xy - lo) / cell).astype(int) + 2
    w, h = ij.max(0) + 3
    occ = np.zeros((w, h), bool)
    occ[ij[:, 0], ij[:, 1]] = True
    grown = occ.copy()
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            grown |= np.roll(np.roll(occ, dx, 0), dy, 1)
    big = w * h + 1
    lab = np.where(grown, np.arange(w * h).reshape(w, h), big)
    while True:
        m = lab.copy()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                m = np.minimum(m, np.roll(np.roll(lab, dx, 0), dy, 1))
        m = np.where(grown, m, big)
        if np.array_equal(m, lab):
            break
        lab = m
    ids = lab[ij[:, 0], ij[:, 1]]
    _, out = np.unique(ids, return_inverse=True)
    return out


TORSO, ARM_L, ARM_R, LEG_L, LEG_R = range(5)


def segment(P, height):
    """Each point's part of the body, and the heights where the legs and arms leave the trunk."""
    z = P[:, 2]
    part = np.full(len(P), TORSO)
    slices = {}
    for k in range(int(height) + 1):
        idx = np.nonzero(np.abs(z - k) <= 0.5)[0]
        if len(idx) < 10:
            continue
        lab = pieces(P[idx, :2])
        stats = []
        for c in range(lab.max() + 1):
            sel = idx[lab == c]
            stats.append((len(sel), P[sel, 0].mean(), P[sel, 1].mean(), sel))
        stats.sort(key=lambda s: -s[0])
        slices[k] = stats
    # The crotch: the highest slice (in the lower body) with two big pieces either side of the middle.
    crotch = 0
    for k in range(int(height * 0.25), int(height * 0.62)):
        s = slices.get(k, [])
        big = [c for c in s if c[0] > 0.12 * sum(x[0] for x in s)]
        legs = [c for c in big if abs(c[1]) < height * 0.12]
        if len(legs) >= 2 and np.sign(legs[0][1]) != np.sign(legs[1][1]):
            crotch = k
    armpit = {ARM_L: 0, ARM_R: 0}
    for k, s in slices.items():
        if k < crotch:
            legs = sorted([c for c in s if abs(c[1]) < height * 0.12][:2], key=lambda c: c[1])
            for c in s:
                if c in legs:
                    part[c[3]] = LEG_L if c[1] > 0 else LEG_R
                elif abs(c[1]) >= height * 0.07 and c[0] < s[0][0] and k > height * 0.3:  # hands reach no lower
                    part[c[3]] = ARM_L if c[1] > 0 else ARM_R
                else:  # scraps of shoe, sock or hem: the leg on their side (left on the trunk they'd stay put)
                    part[c[3]] = LEG_L if c[1] > 0 else LEG_R
        else:
            trunk = s[0]
            for c in s[1:]:
                if abs(c[1] - trunk[1]) > height * 0.06 and k < height * 0.82:
                    side = ARM_L if c[1] > 0 else ARM_R
                    part[c[3]] = side
                    armpit[side] = max(armpit[side], k)
    return part, crotch, armpit


def tidy(P, tris, part, crotch):
    """Give back to the legs any scrap marked as arm low down that the surface joins to a leg (a hem of shorts
    that sticks out beside the thigh); left on the arm it would swing with the hand and tear the mesh."""
    key = np.round(P * 20).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    n = inv.max() + 1
    lab_p = np.full(n, TORSO)
    lab_p[inv] = part
    t = inv[tris]
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    arm = np.isin(lab_p, [ARM_L, ARM_R])
    ae = e[arm[e[:, 0]] & arm[e[:, 1]]]
    comp = np.arange(n)
    while True:  # connected pieces of arm, by smallest index, with pointer jumping
        old = comp.copy()
        np.minimum.at(comp, ae[:, 0], comp[ae[:, 1]])
        np.minimum.at(comp, ae[:, 1], comp[ae[:, 0]])
        comp = comp[comp]
        if np.array_equal(comp, old):
            break
    zp = np.zeros(n)
    zp[inv] = P[:, 2]
    top = np.full(n, -1e9)
    np.maximum.at(top, comp[arm], zp[arm])
    leg = np.isin(lab_p, [LEG_L, LEG_R])
    touch = np.zeros(n, int)
    for a, b in ((e[:, 0], e[:, 1]), (e[:, 1], e[:, 0])):
        m = arm[a] & leg[b]
        touch[comp[a[m]]] = lab_p[b[m]]
    bad = arm & (top[comp] < crotch + 10) & (touch[comp] > 0)
    lab_p[bad] = touch[comp[bad]]
    moved = int(np.isin(part, [ARM_L, ARM_R]).sum() - np.isin(lab_p[inv], [ARM_L, ARM_R]).sum())
    return lab_p[inv], moved


def centre(P, sel, z, band=1.0):
    pts = P[sel & (np.abs(P[:, 2] - z) <= band)]
    if len(pts) < 5:
        pts = P[sel & (np.abs(P[:, 2] - z) <= band * 4)]
    return pts.mean(0) if len(pts) else None


# --- Fitting the joints ----------------------------------------------------------

def fit(P, part, crotch, armpit, height, manny):
    names, parents, mworld, _ = manny
    mpos = {n: mworld[i][0] for i, n in enumerate(names)}
    s = height / MANNY_HEIGHT
    T = {}
    trunk = part == TORSO

    def depth(z, f, sel=trunk):
        """A point f of the way from back to front of the trunk at height z, in the middle."""
        pts = P[sel & (np.abs(P[:, 2] - z) <= 1.0)]
        if len(pts) < 5:
            pts = P[sel & (np.abs(P[:, 2] - z) <= 3.0)]
        y0, y1 = np.percentile(pts[:, 1], [2, 98])
        return np.array([0.0, y0 + f * (y1 - y0), z])

    for n, f in [("pelvis", 0.5), ("spine_01", 0.45), ("spine_02", 0.42), ("spine_03", 0.4), ("spine_04", 0.4),
                 ("spine_05", 0.42), ("neck_01", 0.45), ("neck_02", 0.47), ("head", 0.45)]:
        T[n] = depth(mpos[n][2] * s, f)
    top = P[:, 2].max()
    head_top = np.array([0.0, T["head"][1], top])

    for side, leg, tag in ((1, LEG_L, "l"), (-1, LEG_R, "r")):
        sel = part == leg
        hip = centre(P, sel, crotch - 4)
        T["thigh_" + tag] = np.array([hip[0] * 0.9, T["pelvis"][1], mpos["thigh_l"][2] * s])
        T["calf_" + tag] = centre(P, sel, mpos["calf_l"][2] * s)
        ankle = centre(P, sel, mpos["foot_l"][2] * s + 3)
        T["foot_" + tag] = np.array([ankle[0], ankle[1], mpos["foot_l"][2] * s])
        feet = P[sel & (P[:, 2] < 6 * s)]
        y0, y1 = np.percentile(feet[:, 1], [1, 99])
        T["ball_" + tag] = np.array([feet[:, 0].mean(), y0 + 0.74 * (y1 - y0), max(1.0, mpos["ball_l"][2] * s)])
        T["toe_" + tag] = np.array([feet[:, 0].mean(), y1, 2.0])

    for side, arm, tag in ((1, ARM_L, "l"), (-1, ARM_R, "r")):
        sel = part == arm
        tips = P[sel]
        finger = tips[:, 2].min()
        shoulder_z = mpos["upperarm_l"][2] * s
        # Out to the side at shoulder height, less half the arm's thickness.
        below = P[sel & (np.abs(P[:, 2] - (armpit[arm] - 3)) <= 1)]
        radius = (np.percentile(below[:, 0], 98) - np.percentile(below[:, 0], 2)) / 2 if len(below) > 5 else 5 * s
        band = P[np.abs(P[:, 2] - shoulder_z) <= 1.0]
        edge = np.percentile(band[:, 0] * side, 99.5) * side
        x = edge - side * radius
        near = band[np.abs(band[:, 0] - x) <= radius]
        T["upperarm_" + tag] = np.array([x, near[:, 1].mean(), shoulder_z])
        T["clavicle_" + tag] = np.array([mpos["clavicle_l"][0] * s * side, T["spine_05"][1], mpos["clavicle_l"][2] * s])
        span = shoulder_z - finger
        T["lowerarm_" + tag] = centre(P, sel, shoulder_z - 0.39 * span)
        T["hand_" + tag] = centre(P, sel, shoulder_z - 0.755 * span)
        T["fingers_" + tag] = centre(P, sel, finger + 2)
    T["head_top"] = head_top
    return T


AIM = {
    "pelvis": "spine_01", "spine_01": "spine_02", "spine_02": "spine_03", "spine_03": "spine_04",
    "spine_04": "spine_05", "spine_05": "neck_01", "neck_01": "neck_02", "neck_02": "head",
    "clavicle_l": "upperarm_l", "upperarm_l": "lowerarm_l", "lowerarm_l": "hand_l",
    "clavicle_r": "upperarm_r", "upperarm_r": "lowerarm_r", "lowerarm_r": "hand_r",
    "thigh_l": "calf_l", "calf_l": "foot_l", "foot_l": "ball_l",
    "thigh_r": "calf_r", "calf_r": "foot_r", "foot_r": "ball_r",
}
SAME = {"ik_foot_l": "foot_l", "ik_foot_r": "foot_r", "ik_hand_l": "hand_l", "ik_hand_r": "hand_r", "ik_hand_gun": "hand_r"}


def skeleton(T, manny, height):
    """Every bone's place and axes on this body: the mannequin's axes, turned to lie along its limbs."""
    names, parents, mworld, mlocal = manny
    index = {n: i for i, n in enumerate(names)}
    s = height / MANNY_HEIGHT
    world = [None] * len(names)
    turn = [np.eye(3)] * len(names)
    ratio = [s] * len(names)
    for i, n in enumerate(names):
        mp, mr = mworld[i]
        p = parents[i]
        if n in SAME:
            continue
        if p < 0:
            world[i] = (np.zeros(3), np.eye(3))
            continue
        if n in AIM and n in T and AIM[n] in T:
            dm = mworld[index[AIM[n]]][0] - mp
            dj = T[AIM[n]] - T[n]
            turn[i] = between(dm, dj)
            ratio[i] = np.linalg.norm(dj) / max(np.linalg.norm(dm), 1e-6)
        else:
            turn[i] = turn[p]
            ratio[i] = ratio[p]
        if n in T:
            pos = T[n]
        else:
            pp, pr = world[p]
            pos = pp + (turn[p] @ mworld[p][1]) @ (mlocal[i] * ratio[p])
        world[i] = (pos, turn[i] @ mr)
    for n, like in SAME.items():
        if n in index and like in index:
            world[index[n]] = world[index[like]]
    return world


# --- Skin weights ------------------------------------------------------------------

def seg_dist(P, a, b):
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-9), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def weights(P, tris, part, T, armpit, crotch, names):
    index = {n: i for i, n in enumerate(names)}
    segs = {n: (T[n], T[AIM[n]]) for n in AIM if n in T and AIM[n] in T}
    # The head from the jaw up: the chin and mouth sit forward of and below the head joint.
    segs["head"] = (T["head"] + np.array([0, 4.0, -7.0]), T["head_top"])
    for tag in "lr":
        segs["hand_" + tag] = (T["hand_" + tag], T["fingers_" + tag])
        segs["ball_" + tag] = (T["ball_" + tag], T["toe_" + tag])
    trunk_bones = ["pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head",
                   "clavicle_l", "clavicle_r", "upperarm_l", "upperarm_r", "thigh_l", "thigh_r"]
    groups = {
        TORSO: trunk_bones,
        ARM_L: ["clavicle_l", "upperarm_l", "lowerarm_l", "hand_l"],
        ARM_R: ["clavicle_r", "upperarm_r", "lowerarm_r", "hand_r"],
        LEG_L: ["pelvis", "thigh_l", "calf_l", "foot_l", "ball_l"],
        LEG_R: ["pelvis", "thigh_r", "calf_r", "foot_r", "ball_r"],
    }
    used = sorted({b for g in groups.values() for b in g}, key=lambda b: index[b])
    col = {b: k for k, b in enumerate(used)}
    W = np.zeros((len(P), len(used)))
    z = P[:, 2]
    for g, bones in groups.items():
        sel = np.nonzero(part == g)[0]
        if not len(sel):
            continue
        Q = P[sel]
        for b in bones:
            d = seg_dist(Q, *segs[b])
            w = 1.0 / (d + 1.0) ** 4
            if g == TORSO and b.startswith("upperarm"):
                w *= np.clip((Q[:, 2] - (armpit[ARM_L if b.endswith("l") else ARM_R] - 4)) / 6, 0, 1)
                w *= (Q[:, 0] * (1 if b.endswith("l") else -1)) > 0
            if g == TORSO and b.startswith("thigh"):
                # Hips and seat round the top of the thigh (loose shorts can hide the crotch).
                w *= np.clip(((T[b][2] + 6) - Q[:, 2]) / 12, 0, 1)
                w *= (Q[:, 0] * (1 if b.endswith("l") else -1)) > -2
            if g == TORSO and b.startswith("clavicle"):
                w *= (Q[:, 0] * (1 if b.endswith("l") else -1)) > 0
            W[sel, col[b]] = w
    W /= np.maximum(W.sum(1, keepdims=True), 1e-12)

    # Smoothed over the surface (positions welded, so seams in the UVs don't split it).
    key = np.round(P * 20).astype(np.int64)
    _, weld, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    Wu = np.zeros((len(weld), W.shape[1]))
    np.add.at(Wu, inv, W)
    Wu /= np.maximum(Wu.sum(1, keepdims=True), 1e-12)
    t = inv[tris]
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    deg = np.bincount(e[:, 0], minlength=len(weld)).astype(float)
    for _ in range(12):
        acc = np.zeros_like(Wu)
        for c in range(Wu.shape[1]):
            acc[:, c] = np.bincount(e[:, 0], weights=Wu[e[:, 1], c], minlength=len(weld))
        Wu = 0.5 * Wu + 0.5 * acc / np.maximum(deg, 1)[:, None]
    W = Wu[inv]

    # Four bones a vertex at most.
    top = np.argsort(-W, axis=1)[:, :4]
    tw = np.take_along_axis(W, top, 1)
    tw[tw < 0.01] = 0
    tw /= np.maximum(tw.sum(1, keepdims=True), 1e-12)
    joints = np.array([index[b] for b in used])[top]
    return joints.astype(np.uint8), tw.astype(np.float32), used, W


# --- Pictures to check by eye ----------------------------------------------------------

def png(path, rgb):
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[r].tobytes() for r in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def draw(path, P, W, world, used, height, axes):
    size = 900
    img = np.zeros((size, size // 2 * (2 if axes == "front" else 1), 3), np.uint8)
    h, w, _ = img.shape
    rng = np.random.default_rng(3)
    colours = rng.integers(60, 255, (W.shape[1], 3)).astype(np.uint8)
    a = 0 if axes == "front" else 1
    scale = (h - 40) / height
    order = np.argsort(P[:, 1] * (1 if axes == "front" else -1) if axes == "front" else P[:, 0])
    Q = P[order]
    u = (w / 2 - Q[:, a] * scale * (1 if axes == "front" else -1)).astype(int).clip(0, w - 1)
    v = (h - 20 - Q[:, 2] * scale).astype(int).clip(0, h - 1)
    img[v, u] = colours[np.argmax(W[order], 1)]
    for pos, _ in world:
        if pos is None:
            continue
        uu = int(w / 2 - pos[a] * scale * (1 if axes == "front" else -1))
        vv = int(h - 20 - pos[2] * scale)
        img[max(vv - 3, 0):vv + 4, max(uu - 3, 0):uu + 4] = 255
    png(path, img)


# --- glTF out --------------------------------------------------------------------------

# Unreal brings a skinned glTF in as (x, y, z) -> (x, z, y) * 100, so a point in
# Unreal's axes goes out as (X, Z, Y) / 100.
C = np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]], float)


def out_point(p):
    return C @ p / 100.0


def out_rot(r):
    return C @ r @ C.T


def write_glb(path, doc, binary, P, N, Tn, UV, tris, joints, wts, names, parents, world):
    blobs = []
    views = []
    accessors = []

    def add(data, target=None):
        off = sum(len(b) for b in blobs)
        raw = data.tobytes() if isinstance(data, np.ndarray) else data
        raw += b"\x00" * (-len(raw) % 4)
        blobs.append(raw)
        v = {"buffer": 0, "byteOffset": off, "byteLength": len(data.tobytes() if isinstance(data, np.ndarray) else data)}
        if target:
            v["target"] = target
        views.append(v)
        return len(views) - 1

    def acc(data, ctype, kind, target=None, minmax=False):
        a = {"bufferView": add(data, target), "componentType": ctype, "count": len(data), "type": kind}
        if minmax:
            a["min"] = data.min(0).tolist()
            a["max"] = data.max(0).tolist()
        accessors.append(a)
        return len(accessors) - 1

    pos = (P @ C.T / 100).astype(np.float32)
    nor = (N @ C.T).astype(np.float32)
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
    attrs = {"POSITION": acc(pos, 5126, "VEC3", 34962, True), "NORMAL": acc(nor, 5126, "VEC3", 34962)}
    if Tn is not None:
        tan = np.concatenate([Tn[:, :3] @ C.T, Tn[:, 3:4]], 1).astype(np.float32)
        attrs["TANGENT"] = acc(tan, 5126, "VEC4", 34962)
    attrs["TEXCOORD_0"] = acc(UV.astype(np.float32), 5126, "VEC2", 34962)
    attrs["JOINTS_0"] = acc(joints, 5121, "VEC4", 34962)
    attrs["WEIGHTS_0"] = acc(wts, 5126, "VEC4", 34962)
    ind = acc(tris.reshape(-1).astype(np.uint32), 5125, "SCALAR", 34963)

    # Bones, parent first, as nodes; each one's place relative to its parent.
    mats = []
    for p, r in world:
        m = np.eye(4)
        m[:3, :3] = out_rot(r)
        m[:3, 3] = out_point(p)
        mats.append(m)
    nodes = []
    for i, n in enumerate(names):
        p = parents[i]
        local = np.linalg.inv(mats[p]) @ mats[i] if p >= 0 else mats[i]
        q = m_to_q(local[:3, :3])
        nodes.append({"name": n, "translation": local[:3, 3].tolist(), "rotation": q.tolist()})
    for i, p in enumerate(parents):
        if p >= 0:
            nodes[p].setdefault("children", []).append(i)
    ibm = np.stack([np.linalg.inv(m).T.reshape(-1) for m in mats]).astype(np.float32)  # column-major
    ibm_acc = acc(ibm, 5126, "MAT4")
    mesh_node = len(nodes)
    nodes.append({"name": "SKM_Body", "mesh": 0, "skin": 0})

    # The model's own textures and material, carried over.
    images = []
    for im in doc.get("images", []):
        v = doc["bufferViews"][im["bufferView"]]
        start = v.get("byteOffset", 0)
        images.append({"bufferView": add(binary[start:start + v["byteLength"]]), "mimeType": im.get("mimeType", "image/png")})
    out = {
        "asset": {"version": "2.0", "generator": "ShipSim Tools/walker/rig.py"},
        "scene": 0,
        "scenes": [{"nodes": [0, mesh_node]}],
        "nodes": nodes,
        "skins": [{"joints": list(range(len(names))), "inverseBindMatrices": ibm_acc, "skeleton": 0}],
        "meshes": [{"name": "Body", "primitives": [{"attributes": attrs, "indices": ind, "material": 0}]}],
        "materials": doc.get("materials", [{}])[:1],
        "textures": doc.get("textures", []),
        "samplers": doc.get("samplers", []),
        "images": images,
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": sum(len(b) for b in blobs)}],
    }
    if not out["textures"]:
        del out["textures"], out["samplers"], out["images"]
    text = json.dumps(out, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    body = b"".join(blobs)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(body)))
        f.write(struct.pack("<I4s", len(text), b"JSON") + text)
        f.write(struct.pack("<I4s", len(body), b"BIN\x00") + body)


# --- Main ---------------------------------------------------------------------------------

def main():
    args = sys.argv[1:]
    height, name = 183.0, "Jason"
    if "--height" in args:
        i = args.index("--height")
        height = float(args[i + 1])
        del args[i:i + 2]
    if "--name" in args:
        i = args.index("--name")
        name = args[i + 1]
        del args[i:i + 2]
    source = args[0] if args else DEFAULT
    manny = load_manny(os.path.join(WORK, "manny.json"))
    doc, binary = read_glb(source)
    prim = doc["meshes"][0]["primitives"][0]
    g = accessor(doc, binary, prim["attributes"]["POSITION"])
    n = accessor(doc, binary, prim["attributes"]["NORMAL"])
    tn = accessor(doc, binary, prim["attributes"]["TANGENT"]) if "TANGENT" in prim["attributes"] else None
    uv = accessor(doc, binary, prim["attributes"]["TEXCOORD_0"])
    tris = accessor(doc, binary, prim["indices"]).reshape(-1, 3).astype(np.int64)

    # Into Unreal's axes (X left, Y front, Z up), feet on the ground, the height asked for.
    flip = np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]], float)  # glTF x, z, y
    P = g @ flip.T
    N = n @ flip.T
    Tn = None if tn is None else np.concatenate([tn[:, :3] @ flip.T, tn[:, 3:4]], 1)  # two mirrorings out: w as it was
    s = height / (P[:, 2].max() - P[:, 2].min())
    P = (P - [0, 0, P[:, 2].min()]) * s
    mid = P[(P[:, 2] > height * 0.55) & (P[:, 2] < height * 0.7)]
    P -= [np.median(mid[:, 0]), np.median(mid[:, 1]), 0]

    part, crotch, armpit = segment(P, height)
    part, moved = tidy(P, tris, part, crotch)
    print("%d points of shorts taken back from the arms" % moved)
    print("crotch %.0f cm, armpits %.0f / %.0f cm; parts %s" % (crotch, armpit[ARM_L], armpit[ARM_R],
          np.bincount(part, minlength=5).tolist()))
    T = fit(P, part, crotch, armpit, height, manny)
    # The spine and neck as the mannequin has them (scaled), from this body's pelvis.
    # Guessed from the slices they zig-zag, and a clip copies Manny's rotations onto
    # each bone, so every kink bends the trunk: 20 degrees at the small of the back
    # pushed the seat out. Straight from Manny, the clips stand him as they stand Manny.
    names = manny[0]
    mp = manny[2][names.index("pelvis")][0]
    for n in ("spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head"):
        T[n] = T["pelvis"] + (manny[2][names.index(n)][0] - mp) * (height / MANNY_HEIGHT)
    for k in ("pelvis", "head", "upperarm_l", "lowerarm_l", "hand_l", "thigh_l", "calf_l", "foot_l", "ball_l"):
        print("  %-11s %6.1f %6.1f %6.1f" % ((k,) + tuple(T[k])))
    world = skeleton(T, manny, height)
    joints, wts, used, W = weights(P, tris, part, T, armpit, crotch, manny[0])
    os.makedirs(WORK, exist_ok=True)
    draw(os.path.join(WORK, "rig-front.png"), P, W, world, used, height, "front")
    draw(os.path.join(WORK, "rig-side.png"), P, W, world, used, height, "side")
    out = os.path.join(WORK, "SKM_%s.glb" % name)
    write_glb(out, doc, binary, P, N, Tn, uv, tris, joints, wts, manny[0], manny[1], world)
    json.dump({n: list(map(float, T[n])) for n in T}, open(os.path.join(WORK, "joints-%s.json" % name), "w"), indent=1)
    print("wrote %s (%d vertices, %d bones, %d weighted)" % (out, len(P), len(manny[0]), len(used)))


if __name__ == "__main__":
    main()
