#!/bin/sh
# Download the beach's sand and the landmarks' textures from Poly Haven (CC0: no conditions) into
# Tools/textures/polyhaven/ (not in git), for Tools/unreal/setup.py's "beach"
# step to import. Each: colour, DirectX normal, AO/roughness/metal, height.
#   aerial_beach_03   a raked beach, tractor tracks and footprints, 20 m (Rob Tuytel)
#   sand_03           dry trampled beach sand, 2 m (Charlotte Baglioni)
#   damp_beach_sand   damp compact beach sand, 2 m (Dimitrios Savva)
cd "$(dirname "$0")" || exit 2
mkdir -p polyhaven
get() {  # asset map resolution
	f="$1_$2_$3.jpg"
	[ -s "polyhaven/$f" ] || curl -fsSL -A "shipsim-texture-fetch" -o "polyhaven/$f" \
		"https://dl.polyhaven.org/file/ph-assets/Textures/jpg/$3/$1/$f" || { echo "failed: $f"; exit 1; }
}
get aerial_beach_03 diff 4k
get aerial_beach_03 nor_dx 4k
get aerial_beach_03 arm 2k
get aerial_beach_03 disp 2k
for a in sand_03 damp_beach_sand; do
	for m in diff nor_dx arm disp; do get $a $m 2k; done
done
# The landmarks' surfaces (Tools/landmarks, packed by Tools/textures/ground.py):
#   white_stucco    painted stucco: the walls, 2 m (Amal Kumar)
#   rough_concrete  a fine pitted grain: the painted keystone, 1.23 m (Dimitrios Savva)
#   terrazzo_tiles  speckled terrazzo: the lobby and cafe floors, 2 m (Amal Kumar)
for a in white_stucco rough_concrete terrazzo_tiles; do
	for m in diff nor_dx arm; do get $a $m 2k; done
done
ls -l polyhaven
