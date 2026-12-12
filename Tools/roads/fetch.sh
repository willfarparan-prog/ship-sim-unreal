#!/bin/sh
# Download OpenStreetMap for Florida and the Bahamas from Geofabrik (about
# 680 MB) into Tools/roads/osm/, and pyosmium (to read them) into
# Tools/roads/.venv; neither is kept in git. Then Tools/roads/extract.py writes
# the roads to Content/Data/roads.bin.
#
# The map data is (c) OpenStreetMap contributors, under the Open Database
# License: https://www.openstreetmap.org/copyright
cd "$(dirname "$0")" || exit 2
mkdir -p osm
get() {  # region url
	[ -e "osm/$1.done" ] && return  # (a broken download is carried on from where it stopped)
	curl -fL --retry 5 --retry-all-errors -C - -A "shipsim-roads-fetch" -o "osm/$1-latest.osm.pbf" "$2" || { echo "failed: $1"; exit 1; }
	touch "osm/$1.done"
}
get florida https://download.geofabrik.de/north-america/us/florida-latest.osm.pbf
get bahamas https://download.geofabrik.de/central-america/bahamas-latest.osm.pbf
[ -x .venv/bin/python ] || python3 -m venv .venv || exit 1
# osmium reads the maps; Pillow and NumPy pack the road textures (Tools/textures/ground.py).
.venv/bin/pip install -q osmium pillow numpy mapbox-earcut || exit 1
ls -l osm
