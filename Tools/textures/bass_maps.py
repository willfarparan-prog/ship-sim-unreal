"""The Bass Museum's own textures (Tools/landmarks/bass_blender.py and the game's
M_LandmarkCoursed), all our own work: noise made here, colours taken from photographs
of the building (Wikimedia Commons; Google Street View of August 2026, looked at,
nothing taken from them).

    Tools/roads/.venv/bin/python -I Tools/textures/bass_maps.py

Writes Tools/landmarks/models/bass_tex/:
    stone_c.png / stone_n.png    Florida keystone, 2.0 m a tile (1 mm a pixel): pale cream
                                 oolitic limestone, riddled with voids, shell and coral
                                 fragments, salmon iron stains; roughness in alpha
    joints_c.png / joints_n.png  the coursing, 3.76 x 1.64 m a tile: four courses of 0.40,
                                 0.46, 0.34 and 0.44 m, blocks 0.6 to 1.5 m long, each its
                                 own tone, the joints' grooves; a multiplier
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
OUT = os.path.join(TOOLS, "landmarks", "models", "bass_tex")
sys.path.insert(0, HERE)
import dyer_maps as dm  # noqa: E402

noise, mix, rgb, blobs, normal_map = dm.noise, dm.mix, dm.rgb, dm.blobs, dm.normal_map
dm.OUT = OUT


def stone():
    """2048 px over 2.0 m."""
    S = (2048, 2048)
    base = rgb(S, (222, 217, 206))
    base = mix(base, rgb(S, (238, 235, 226)), noise(S, 41, 2.0, 2, 80) * 0.5 + 0.35)
    base = mix(base, rgb(S, (204, 198, 186)), noise(S, 42, 1.7, 4, 300) * 0.35 + 0.1)
    # iron stains: salmon and ochre blotches, some with a rusty heart
    salmon = np.clip((noise(S, 43, 2.2, 2, 50) - 0.7) * 0.8, 0, 1) * np.clip(noise(S, 44, 1.4, 8, 260) * 0.5 + 0.6, 0, 1)
    base = mix(base, rgb(S, (214, 188, 168)), salmon * 0.3)
    rust = np.clip((noise(S, 45, 2.0, 3, 90) - 1.4) * 1.3, 0, 1)
    base = mix(base, rgb(S, (196, 150, 118)), rust * 0.22)
    shells = np.clip((noise(S, 46, 1.1, 24, 260) - 1.45) * 2.0, 0, 1) * np.clip(noise(S, 47, 2.0, 2, 40) + 0.4, 0, 1)
    coral = np.clip((np.abs(noise(S, 48, 1.6, 6, 120)) < 0.09) * 1.0 * np.clip(noise(S, 49, 2.0, 2, 30) - 0.3, 0, 1), 0, 1)
    colour = mix(base, rgb(S, (248, 244, 232)), shells * 0.9)
    colour = mix(colour, rgb(S, (206, 192, 168)), coral * 0.5)
    # the pores and the voids (keystone is full of them: millimetres to a couple of centimetres)
    pores = np.clip((noise(S, 50, 0.7, 60, 900) - 1.1) * 1.4, 0, 1)
    ragged = np.clip(noise(S, 51, 1.2, 40, 700) * 0.5 + 0.75, 0, 1)
    voids = blobs(S, 52, 1500, 1.5, 6) * 0.7 + blobs(S, 53, 160, 5, 18) * 0.9 + blobs(S, 54, 14, 14, 30) * 0.9
    voids = np.clip((voids * ragged - 0.1) * 1.4, 0, 1)
    colour = mix(colour, rgb(S, (150, 134, 112)), pores * 0.7)
    colour = mix(colour, rgb(S, (140, 134, 124)), voids * 0.6)
    grime = np.clip((noise(S, 55, 2.3, 1, 30) - 0.2) * 0.45, 0, 1)
    colour = mix(colour, rgb(S, (160, 152, 138)), grime * 0.3)
    colour *= (1 + noise(S, 56, 0.4, 200, 1024) * 0.035)[..., None]
    height = 0.65 + noise(S, 57, 1.9, 6, 300) * 0.06 - pores * 0.25 - voids * 0.75 + shells * 0.08
    rough = 0.86 + pores * 0.08 + voids * 0.06 - shells * 0.12
    dm.save_rgba("stone_c.png", colour, rough)
    dm.save_rgb("stone_n.png", normal_map(height, 2.0, 0.014) * 0.5 + 0.5)


def joints():
    """2048 x 896 px over 3.76 x 1.64 m."""
    Wd, H = 2048, 896
    ppm = Wd / 3.76
    courses = [0.40, 0.46, 0.34, 0.44]
    rng = np.random.default_rng(61)
    tone = np.ones((H, Wd, 3), np.float32)
    groove = np.zeros((H, Wd), np.float32)
    ys = np.arange(H)[:, None]
    xs = np.arange(Wd)[None, :]
    edges = [0]
    for c in courses:
        edges.append(edges[-1] + c / 1.64 * H)
    edges = [int(round(e)) for e in edges]
    edges[-1] = H
    warm = np.array([1.0, 0.96, 0.91], np.float32)
    grey = np.array([0.95, 0.95, 0.93], np.float32)
    for c in range(4):
        y0, y1 = edges[c], edges[c + 1]
        start = rng.uniform(0, 1.2)
        cuts, at = [start], start
        while True:
            at += rng.uniform(0.6, 1.5)
            if at > start + 3.76 - 0.6:
                break
            cuts.append(at)
        order = sorted(int(u * ppm) % Wd for u in cuts)
        for i, e in enumerate(order):
            nxt = order[(i + 1) % len(order)]
            span = ((xs - e) % Wd) < ((nxt - e) % Wd or Wd)
            span = np.broadcast_to(span, (y1 - y0, Wd))
            t = rng.uniform(0.93, 1.06)
            tint = np.ones(3, np.float32)
            r = rng.random()
            if r < 0.22:
                tint = warm * rng.uniform(0.95, 1.0)
            elif r < 0.34:
                tint = grey
            tone[y0:y1][span] = t * tint
        for e in order:
            d = np.abs(((xs - e + Wd / 2) % Wd) - Wd / 2)
            g = np.clip(1 - d / 2.4, 0, 1)
            groove[y0:y1] = np.maximum(groove[y0:y1], np.broadcast_to(g, (y1 - y0, Wd)))
    for e in edges[:-1]:
        d = np.abs(ys - e)
        groove = np.maximum(groove, np.clip(1 - d / 2.4, 0, 1) * np.ones((1, Wd)))
    d = np.abs(ys - H)
    groove = np.maximum(groove, np.clip(1 - d / 2.4, 0, 1) * np.ones((1, Wd)))
    wobble = noise((H, Wd), 62, 1.5, 4, 200) * 0.3 + 1
    groove = np.clip(groove * wobble, 0, 1)
    tone_noise = noise((H, Wd), 63, 2.0, 2, 40) * 0.025
    mult = tone * (1 + tone_noise)[..., None]
    # the joints: lime mortar, a touch darker than the stone, in shadow inside the groove
    mult = mix(mult, np.ones((H, Wd, 3), np.float32) * np.array([0.64, 0.61, 0.56], np.float32), groove * 0.9)
    dm.save_rgb("joints_c.png", mult)
    dm.save_rgb("joints_n.png", normal_map(1 - groove, 3.76, 0.007) * 0.5 + 0.5)


def main():
    os.makedirs(OUT, exist_ok=True)
    stone()
    joints()
    print("wrote", ", ".join(sorted(os.listdir(OUT))), "to", OUT)


if __name__ == "__main__":
    main()
