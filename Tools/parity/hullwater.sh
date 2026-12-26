#!/bin/sh
# Where the water meets each hull, and the big ships' way into a long head sea.
cd "$(dirname "$0")/../.." || exit 2
OUT="${TMPDIR:-/tmp}/shipsim-hullwater"
clang++ -std=c++20 -O2 -pthread -Wall -Wextra -Wshadow -ISource/ShipSim/SimCore Tools/parity/hullwater.cpp Source/ShipSim/SimCore/*.cpp -o "$OUT" || exit 2
exec "$OUT" "$PWD"
