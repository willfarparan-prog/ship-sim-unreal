"""Summarises a bench.sh run: the frame, game-thread, render-thread and GPU
times, and each ShipSim scope, over the picture run's measuring window
(4 to 11.5 s of its clock, the window the game's own fps line uses, which the
game marks with MeasureStart/MeasureEnd CSV events).

Usage: summary.py <run folder> [more run folders...]   (several: side by side)
"""
import csv
import os
import re
import sys

csv.field_size_limit(1 << 30)  # the EVENTS column can be long

MAIN = ["FrameTime", "GameThreadTime", "RenderThreadTime", "GPUTime", "RHIThreadTime"]


def load(folder):
    path = os.path.join(folder, "profile.csv")
    rows, marks, inside = [], [], False
    if os.path.exists(path):
        with open(path, newline="") as f:
            lines = list(csv.reader(f))
        # A finished capture repeats the full header row at the end (stats seen
        # later add columns), then a metadata row starting with "[".
        heads = [i for i, row in enumerate(lines) if "FrameTime" in row]
        head = lines[heads[-1]] if heads else []
        for i, row in enumerate(lines):
            if i in heads or not row or row[0].startswith("["):
                continue
            events = row[head.index("EVENTS")] if "EVENTS" in head and head.index("EVENTS") < len(row) else ""
            if "MeasureStart" in events:
                inside = True
            if "MeasureEnd" in events:
                inside = False
            marks.append(inside)
            vals = {}
            for k, v in zip(head, row):
                try:
                    vals[k] = float(v)
                except ValueError:
                    pass  # EVENTS text, or empty
            rows.append(vals)
    log = os.path.join(folder, "run.log")
    fps = gpu = None
    if os.path.exists(log):
        with open(log, errors="replace") as f:
            for line in f:
                m = re.search(r"SHIPSIM ([\d.]+) frames a second, GPU ([\d.]+) ms", line)
                if m:
                    fps, gpu = float(m.group(1)), float(m.group(2))
    # The frames between the game's MeasureStart and MeasureEnd events.
    picked = [r for r, inside in zip(rows, marks) if inside]
    return picked, fps, gpu


def stats(rows, key):
    vals = sorted(r[key] for r in rows if key in r)
    if not vals:
        return None
    mean = sum(vals) / len(vals)
    p95 = vals[min(len(vals) - 1, int(0.95 * len(vals)))]
    return mean, p95


def main():
    runs = [(os.path.basename(os.path.normpath(f)), *load(f)) for f in sys.argv[1:]]
    keys = list(MAIN)
    extra = set()
    for _, rows, _, _ in runs:
        for r in rows:
            extra.update(k for k in r if k.startswith("ShipSim/") or (k.startswith("GPU/") and r[k] > 0.15))
    keys += sorted(extra)
    print("%-28s" % "ms (mean / p95)" + "".join("%22s" % name[:21] for name, *_ in runs))
    print("%-28s" % "frames in window" + "".join("%22d" % len(rows) for _, rows, _, _ in runs))
    print("%-28s" % "game's fps line" + "".join("%22s" % ("%.1f fps %.1f ms" % (fps, gpu) if fps else "-") for _, _, fps, gpu in runs))
    for k in keys:
        cells = []
        for _, rows, _, _ in runs:
            s = stats(rows, k)
            cells.append("%22s" % ("%.3f / %.3f" % s if s else "-"))
        print("%-28s" % k.replace("ShipSim/GameThread/", "  ")[:28] + "".join(cells))


if __name__ == "__main__":
    main()
