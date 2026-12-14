#!/usr/bin/env python3
"""Plot a telemetry CSV (the game's -ShipTelemetry=<file>, or
Tools/parity/handling.sh --telemetry ...) as one SVG page of stacked panels.
Needs nothing beyond Python itself.

    python3 Tools/perf/plot_telemetry.py run.csv [-o run.svg] [panels...]

Each panel is a comma-separated list of columns, e.g. speed_kn,sog_kn or
roll,pitch. Without panels it draws a standard set: speed, attitude, helm,
the track, and the forces and roll moments by source. Open the SVG in a
browser.
"""
import csv
import math
import sys

DEFAULT = [
    "speed_kn,sog_kn",
    "heading",
    "roll,pitch",
    "rudder_deg",
    "helm,throttle,engine",
    "rpm",
    "resistance_fz,thrust_fz,rudder_fz,waves_fz,wind_fz",
    "hull_fx,rudder_fx,wind_fx,waves_fx,thrust_fx",
    "buoyancy_mz,damping_mz,hull_mz,rudder_mz,wind_mz,stabilisers_mz,waves_mz",
    "wet,slam_kn",
]
COLOURS = ["#2563eb", "#dc2626", "#16a34a", "#d97706", "#7c3aed", "#0891b2", "#db2777", "#4b5563"]
W, PANEL_H, LEFT, RIGHT, GAP = 1100, 150, 70, 180, 34


def nice_ticks(lo, hi, n=4):
    if hi <= lo:
        hi = lo + 1
    step = 10 ** math.floor(math.log10((hi - lo) / n))
    for m in (1, 2, 5, 10):
        if (hi - lo) / (step * m) <= n:
            step *= m
            break
    t = math.ceil(lo / step) * step
    out = []
    while t <= hi + 1e-9:
        out.append(round(t, 10))
        t += step
    return out


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    src = args.pop(0)
    out = src.rsplit(".", 1)[0] + ".svg"
    if "-o" in args:
        i = args.index("-o")
        out = args[i + 1]
        del args[i:i + 2]
    panels = args or DEFAULT
    with open(src, newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("no rows in " + src)
        return 1
    cols = rows[0].keys()
    t = [float(r["t"]) for r in rows]
    t0, t1 = t[0], t[-1] if t[-1] > t[0] else t[0] + 1
    # Keep the SVG small: at most about 2000 points a line.
    every = max(1, len(rows) // 2000)

    svg = []
    track = "x" in cols and "z" in cols
    height = len(panels) * (PANEL_H + GAP) + (420 if track else 0) + 40
    svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" font-family="Helvetica, Arial, sans-serif" font-size="11">')
    svg.append(f'<rect width="{W}" height="{height}" fill="white"/>')
    svg.append(f'<text x="{LEFT}" y="20" font-size="14" font-weight="bold">{src}</text>')
    y0 = 36
    for panel in panels:
        names = [c for c in panel.split(",") if c in cols]
        if not names:
            continue
        series = {c: [float(r[c]) for r in rows] for c in names}
        lo = min(min(v) for v in series.values())
        hi = max(max(v) for v in series.values())
        if hi - lo < 1e-9:
            lo, hi = lo - 1, hi + 1
        pad = 0.05 * (hi - lo)
        lo, hi = lo - pad, hi + pad
        x = lambda tt: LEFT + (tt - t0) / (t1 - t0) * (W - LEFT - RIGHT)
        y = lambda v: y0 + PANEL_H - (v - lo) / (hi - lo) * PANEL_H
        svg.append(f'<rect x="{LEFT}" y="{y0}" width="{W - LEFT - RIGHT}" height="{PANEL_H}" fill="none" stroke="#ccc"/>')
        for tick in nice_ticks(lo, hi):
            svg.append(f'<line x1="{LEFT}" x2="{W - RIGHT}" y1="{y(tick):.1f}" y2="{y(tick):.1f}" stroke="#eee"/>')
            svg.append(f'<text x="{LEFT - 6}" y="{y(tick) + 4:.1f}" text-anchor="end" fill="#555">{tick:g}</text>')
        if lo < 0 < hi:
            svg.append(f'<line x1="{LEFT}" x2="{W - RIGHT}" y1="{y(0):.1f}" y2="{y(0):.1f}" stroke="#999"/>')
        for i, c in enumerate(names):
            pts = " ".join(f"{x(t[j]):.1f},{y(series[c][j]):.1f}" for j in range(0, len(rows), every))
            colour = COLOURS[i % len(COLOURS)]
            svg.append(f'<polyline fill="none" stroke="{colour}" stroke-width="1.3" points="{pts}"/>')
            svg.append(f'<text x="{W - RIGHT + 10}" y="{y0 + 14 + 14 * i}" fill="{colour}">{c}</text>')
        y0 += PANEL_H + GAP
    # Time axis under the last panel.
    for tick in nice_ticks(t0, t1, 10):
        xx = LEFT + (tick - t0) / (t1 - t0) * (W - LEFT - RIGHT)
        svg.append(f'<text x="{xx:.1f}" y="{y0 - GAP + 14}" text-anchor="middle" fill="#555">{tick:g} s</text>')
    if track:
        xs = [float(r["x"]) for r in rows]
        zs = [float(r["z"]) for r in rows]
        span = max(max(xs) - min(xs), max(zs) - min(zs), 1)
        size = 380
        cx, cz = (max(xs) + min(xs)) / 2, (max(zs) + min(zs)) / 2
        px = lambda v: LEFT + size / 2 + (v - cx) / span * size
        pz = lambda v: y0 + 20 + size / 2 + (v - cz) / span * size  # south down the page
        svg.append(f'<text x="{LEFT}" y="{y0 + 10}" font-weight="bold">Track (north up), {span:.0f} m across</text>')
        svg.append(f'<rect x="{LEFT}" y="{y0 + 20}" width="{size}" height="{size}" fill="none" stroke="#ccc"/>')
        pts = " ".join(f"{px(xs[j]):.1f},{pz(zs[j]):.1f}" for j in range(0, len(rows), every))
        svg.append(f'<polyline fill="none" stroke="{COLOURS[0]}" stroke-width="1.5" points="{pts}"/>')
        svg.append(f'<circle cx="{px(xs[0]):.1f}" cy="{pz(zs[0]):.1f}" r="4" fill="{COLOURS[2]}"/>')
        svg.append(f'<circle cx="{px(xs[-1]):.1f}" cy="{pz(zs[-1]):.1f}" r="4" fill="{COLOURS[1]}"/>')
    svg.append("</svg>")
    with open(out, "w") as f:
        f.write("\n".join(svg))
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
