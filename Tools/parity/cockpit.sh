#!/bin/sh
# Draw every helm instrument face with the sim core's port of the browser's
# cockpit/draw.js and time it. Give a folder to also write each face as a
# .png (words shown as marks): Tools/parity/cockpit.sh ~/Desktop/faces
cd "$(dirname "$0")/../.." || exit 2
OUT="${TMPDIR:-/tmp}/shipsim-cockpit"
clang++ -std=c++20 -O2 -ffp-contract=off -pthread -Wall -Wextra -Wshadow -ISource/ShipSim/SimCore Tools/parity/cockpit.cpp Source/ShipSim/SimCore/*.cpp -o "$OUT" || exit 2
exec "$OUT" "$PWD" "$@"
