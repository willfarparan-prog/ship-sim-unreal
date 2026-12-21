"""Paint the buff brick of the Olympia Building (Tools/landmarks/olympia.py) into
Tools/textures/ground/ beside the scans (not in git), for Tools/unreal/setup.py's
"landmarks" step:

    Tools/roads/.venv/bin/python -I Tools/textures/olympia_maps.py

T_Brick_C (colour, roughness in alpha) and T_Brick_N, 1024 x 1024, tiling, 1.26 m
wide by 1.242 m high: six bricks (0.21 m with the joint) by eighteen courses
(0.069 m), stretcher bond, each brick its own tone from the building's own
photographs (Street View, October 2026): yellow-tan, with the odd darker
burnt brick and paler one, a pale lime mortar, a little grime in the joints.
"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from postoffice import N, mix, noise, rgb, save  # noqa: E402


def brick():
    y, x = np.mgrid[0:N, 0:N] / N
    cols, rows = 6, 18
    rng = np.random.default_rng(1925)
    tones = np.array([(228, 196, 154), (218, 186, 146), (234, 202, 162), (208, 176, 138),
                      (224, 192, 150), (238, 208, 170), (196, 164, 128), (242, 214, 178)], float) / 255
    weights = np.array([3, 3, 3, 2, 3, 1.5, 0.7, 0.8])
    pick = rng.choice(len(tones), (rows, cols), p=weights / weights.sum())
    shade = rng.uniform(0.92, 1.07, (rows, cols))
    row = np.minimum((y * rows).astype(int), rows - 1)
    u = (x + (row % 2) * 0.5 / cols) * cols
    col = np.floor(u).astype(int) % cols
    fu, fv = u % 1.0, (y * rows) % 1.0
    colour = tones[pick[row, col]] * shade[row, col][..., None]
    # a faint tonal drift across the wall, and a fine sand grain on each face
    colour = colour * (1 + 0.05 * noise(2, 1.5, 1, 12))[..., None]
    colour = colour * (1 + 0.045 * noise(3, 0.9, 40, 400))[..., None]
    # the mortar: 0.008 m across a 0.21 m brick, 0.008 over a 0.069 course
    jx = np.minimum(fu, 1 - fu) * 0.21
    jy = np.minimum(fv, 1 - fv) * 0.069
    joint = np.clip((0.0042 - np.minimum(jx, jy)) / 0.0016, 0, 1)
    mortar = mix(rgb((208, 198, 176)), rgb((150, 140, 122)), np.clip(noise(4, 1.2, 4, 120) * 0.35 + 0.35, 0, 1))
    colour = mix(colour, mortar, joint)
    # the faces' arrises are a touch lighter, their middles a touch darker (a worn edge)
    edge = np.clip(1 - np.minimum(jx, jy) / 0.012, 0, 1) * (1 - joint)
    colour = colour * (1 + 0.05 * edge)[..., None]
    rough = 0.86 + noise(5, 1.4, 4, 200) * 0.03 + joint * 0.06
    height = (1 - joint) * 0.85 + noise(6, 1.2, 30, 300) * 0.04 + 0.1
    save("Brick", colour, rough, height, 1.26, 0.012)


if __name__ == "__main__":
    brick()
