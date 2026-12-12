#!/bin/sh
# Download the trees from Poly Haven (CC0: no conditions) as glTF into
# Tools/plants/polyhaven/ (not in git), for Tools/unreal/setup.py's "plants"
# step to import. (The palms come from the user's own folder: see the README.)
#   island_tree_01..03   broadleaf trees, 8-12 m (Rob Tuytel, Rico Cilliers)
#   searsia_lucida       a dense bush, about 3 m (James Ray Cock, Jenelle van Heerden)
cd "$(dirname "$0")" || exit 2
mkdir -p polyhaven
UA="shipsim-texture-fetch"
for a in island_tree_01 island_tree_02 island_tree_03 searsia_lucida; do
	mkdir -p "polyhaven/$a"
	curl -fsSL -A "$UA" "https://api.polyhaven.com/files/$a" -o "polyhaven/$a/files.json" || { echo "failed: $a"; exit 1; }
	# Each file of the 2k glTF: "<url> <path>" lines.
	python3 -I -c 'import json,sys
g = json.load(open(sys.argv[1]))["gltf"]["2k"]["gltf"]
print(g["url"], g["url"].rsplit("/", 1)[1])
for rel, f in g.get("include", {}).items(): print(f["url"], rel)
# The leaves cut-out, which the glTF leaves out.
d = json.load(open(sys.argv[1]))
for k, v in d.items():
    if k.lower().endswith("alpha") and "2k" in v:
        u = v["2k"]["jpg"]["url"]
        print(u, "textures/" + u.rsplit("/", 1)[1])' "polyhaven/$a/files.json" |
	while read -r url rel; do
		[ -s "polyhaven/$a/$rel" ] && continue
		mkdir -p "$(dirname "polyhaven/$a/$rel")"
		curl -fsSL -A "$UA" -o "polyhaven/$a/$rel" "$url" || { echo "failed: $rel"; exit 1; }
	done || exit 1
	echo "got $a"
done
