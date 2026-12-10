#!/bin/sh
# Check the full-screen map's clicks, drags and zoom, and time drawing it.
# Give a folder to also write the pictures: Tools/parity/map.sh ~/Desktop/map
cd "$(dirname "$0")/../.." || exit 2
OUT="${TMPDIR:-/tmp}/shipsim-map"
clang++ -std=c++20 -O2 -ffp-contract=off -pthread -Wall -Wextra -Wshadow -ISource/ShipSim/SimCore Tools/parity/map.cpp Source/ShipSim/SimCore/*.cpp -o "$OUT" || exit 2
exec "$OUT" "$PWD" "$@"
