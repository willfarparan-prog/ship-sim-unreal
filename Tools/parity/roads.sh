#!/bin/sh
# The roads against the coastline (Tools/parity/roads.cpp); with a folder, maps
# of them as PNGs there too.
cd "$(dirname "$0")/../.." || exit 2
OUT="${TMPDIR:-/tmp}/shipsim-roads"
clang++ -std=c++20 -O2 -Wall -Wextra -Wshadow -ISource/ShipSim/SimCore Tools/parity/roads.cpp Source/ShipSim/SimCore/*.cpp -o "$OUT" || exit 2
if [ -n "$1" ]; then
	mkdir -p "$1"
	"$OUT" "$PWD" "$1" || status=$?
	for f in "$1"/roads-*.ppm; do sips -s format png "$f" --out "${f%.ppm}.png" >/dev/null && rm "$f"; done
	exit ${status:-0}
fi
exec "$OUT" "$PWD"
