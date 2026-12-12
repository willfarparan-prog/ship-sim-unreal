"""Pack the Megascans surfaces the roads use into Tools/textures/ground/ (not in
git), for Tools/unreal/setup.py's "roads" step to import:

    Tools/roads/.venv/bin/python -I Tools/textures/ground.py [folder of scans]

The scans are your own downloads (Fab / Quixel Megascans, under their licence:
they stay out of git), by default from $SHIPSIM_ASSETS/Textures. Each surface becomes
two 1024 x 1024 PNGs:
    T_<name>_C  colour (the scan's base colour, with half its AO) and roughness in alpha
    T_<name>_N  normal, DirectX (the scans are OpenGL: green flipped)
Needs Pillow and NumPy (Tools/roads/fetch.sh puts them in Tools/roads/.venv).
"""
import glob
import os
import sys

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "ground")
SIZE = 1024

# name: (the scan's folder name starts with, what it is in the game, metres it covers)
SURFACES = {
    "AspMain": ("asphalt_road_tiggcjdo", "fresh fine asphalt: motorways to tertiary roads, bridge decks", 2),
    "AspStreet": ("fine_road_viciaalew", "older, greyer asphalt: residential streets", 4),
    "Walk": ("dirty_sidewalk_tiles_ugyicfmew", "concrete sidewalk slabs", 2),
    "Walk2": ("stone_pavement_ug4kbdus", "newer concrete sidewalk slabs, mixed in", 1),
    "Pavers": ("herringbone_pavers_tlujfcykw", "concrete pavers: downtown and South Beach sidewalks", 2),
    "Lawn": ("grass_cut_pjxmz0", "mown grass: Miami's swales, medians", 1),
    "Wild": ("wild_grass_pjwgw0", "rough grass: motorway and causeway verges, the Bahamas", 1),
    "Concrete": ("concrete_floor_tk4lcgjcw", "bridge parapets, decks' edges, undersides", 2),
    "OldConcrete": ("old_concrete_rm5kiwp0", "weathered concrete: bridge piers", 0.42),
}


def load(folder, part, mode):
    found = glob.glob(os.path.join(folder, "*_%s.jpg" % part))
    if not found:
        return None
    image = Image.open(found[0])
    image.draft(mode, (SIZE, SIZE))  # JPEG: decode at a fraction of 8K
    return image.convert(mode).resize((SIZE, SIZE), Image.LANCZOS)


def main():
    source = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets")), "Textures")
    os.makedirs(OUT, exist_ok=True)
    for name, (prefix, what, metres) in SURFACES.items():
        folders = sorted(f for f in glob.glob(os.path.join(source, prefix + "*")) if os.path.isdir(f))
        if not folders:
            print("missing %s (%s): no %s* in %s" % (name, what, prefix, source))
            continue
        folder = folders[0]
        colour = np.asarray(load(folder, "BaseColor", "RGB"), dtype=np.float32) / 255
        ao = load(folder, "AO", "L")
        if ao is not None:
            colour *= (0.5 + 0.5 * np.asarray(ao, dtype=np.float32) / 255)[..., None]
        rough = load(folder, "Roughness", "L")
        rough = np.asarray(rough, dtype=np.float32) / 255 if rough is not None else np.full(colour.shape[:2], 0.8, np.float32)
        rgba = np.dstack([colour, rough])
        Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, "T_%s_C.png" % name))
        normal = np.asarray(load(folder, "Normal", "RGB"), dtype=np.uint8).copy()
        normal[..., 1] = 255 - normal[..., 1]
        Image.fromarray(normal, "RGB").save(os.path.join(OUT, "T_%s_N.png" % name))
        print("%-12s %-40s %s m  <- %s" % (name, what, metres, os.path.basename(folder)))


if __name__ == "__main__":
    main()
