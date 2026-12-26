"""Fits a photograph's camera, and unknown sizes, to points picked off it.

  Tools/roads/.venv/bin/python Tools/landmarks/solve_cam.py fit.json

fit.json:
  {"cameras": [{"size": [1456, 827], "eye": [3.1, -14.0, 2.5], "yaw": 0.1, "pitch": 0.2, "fov": 75,
                "points": [[u, v, "0", "0", "h1"], [u, v, "W", "0", "h1"], ...]}],
   "known": {"W": 15.2}, "guess": {"h1": 3.4, "z2": 6.5},
   "hold": ["fov"]}

u, v: pixels from the picture's top left. x, y, z of a point: numbers or sums of names ("W/2 - b").
eye, yaw, pitch and fov (vertical, degrees) are first guesses: deco.pano() gives them from a
Street View address. All cameras (several panoramas of one front) and the guesses are fitted
together. Give at least 4 points not on one plane if you can, more than the unknowns need;
without a known length the size is only as good as Google's camera place, so keep W known.
Prints each camera for VIEWS and the sizes with how sure they are.
"""
import json
import math
import sys

import numpy as np


def project_point(cam, size, p):
    x, y, z, yaw, pitch, roll, fov = cam
    look = np.array([math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch), math.sin(pitch)])
    right = np.array([math.cos(yaw), -math.sin(yaw), 0.0])
    up = np.cross(right, look)
    if roll:
        right, up = right * math.cos(roll) + up * -math.sin(roll), up * math.cos(roll) + right * math.sin(roll)
    d = np.asarray(p, float) - np.array([x, y, z])
    f = size[1] / 2 / math.tan(math.radians(fov) / 2)
    w = max(d @ look, 0.05)
    return size[0] / 2 + f * (d @ right) / w, size[1] / 2 - f * (d @ up) / w


def main():
    q = json.load(open(sys.argv[1]))
    names = list(q.get("guess", {}))
    hold = set(q.get("hold", []))
    keys = ["x", "y", "z", "yaw", "pitch", "roll", "fov"]
    soft = {"x": 1.5, "y": 1.5, "z": 0.35, "yaw": 0.06, "pitch": 0.06, "roll": 0.012, "fov": 2.0}     # how far a guess may drift
    start = [[*c["eye"], c.get("yaw", 0.0), c.get("pitch", 0.0), c.get("roll", 0.0), c.get("fov", 75.0)] for c in q["cameras"]]
    code = [[[compile(str(v), "point", "eval") for v in p[2:5]] for p in c["points"]] for c in q["cameras"]]
    v0 = np.array([a for s in start for a in s] + [q["guess"][n] for n in names], float)

    def errors(v, prior=True):
        known = dict(q.get("known", {}), **{n: v[7 * len(start) + i] for i, n in enumerate(names)})
        out = []
        for k, c in enumerate(q["cameras"]):
            cam = v[7 * k:7 * k + 7]
            for p, xyz in zip(c["points"], code[k]):
                pu, pv = project_point(cam, c["size"], [eval(e, {"__builtins__": {}}, known) for e in xyz])
                out += [pu - p[0], pv - p[1]]
            if prior:
                out += [(cam[i] - start[k][i]) / soft[keys[i]] * (1.0 if keys[i] not in hold else 1e4) for i in range(7)]
        return np.array(out)

    v, lam = v0.copy(), 1e-2
    e = errors(v)
    J = None
    for _ in range(300):
        J = np.stack([(errors(v + np.eye(len(v))[i] * h) - e) / h for i in range(len(v)) for h in [1e-5]], 1)
        A, g = J.T @ J, J.T @ e
        step = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-9), -g)
        e2 = errors(v + step)
        if e2 @ e2 < e @ e:
            done = np.abs(step).max() < 1e-7
            v, e, lam = v + step, e2, max(lam * 0.3, 1e-9)
            if done:
                break
        else:
            lam *= 4
            if lam > 1e12:
                break
    px = errors(v, False)
    dof = max(1, len(px) - len(names))
    s2 = max(float(px @ px) / dof, 0.25)
    cov = np.linalg.pinv(J.T @ J) * s2
    print("fit: %.2f px rms over %d points" % (math.sqrt((px @ px) / max(1, len(px) / 2)), len(px) // 2))
    k = 0
    for i, c in enumerate(q["cameras"]):
        cam = v[7 * i:7 * i + 7]
        print("camera %d: dict(eye=(%.3f, %.3f, %.3f), yaw=%.4f, pitch=%.4f, roll=%.4f, fov=%.2f, size=(%d, %d))" % (i, *cam, *c["size"]))
        for p in c["points"]:
            print("   (%6.0f, %5.0f) %-34s off %6.1f, %6.1f px" % (p[0], p[1], ", ".join(map(str, p[2:5])), px[k], px[k + 1]))
            k += 2
    for i, n in enumerate(names):
        j = 7 * len(start) + i
        print("%-10s %8.3f  +- %.3f" % (n, v[j], math.sqrt(max(cov[j, j], 0))))


if __name__ == "__main__":
    main()
