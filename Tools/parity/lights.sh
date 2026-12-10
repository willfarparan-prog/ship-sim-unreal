#!/bin/sh
# Build the sim core's navigation lights on their own and check them against the
# browser's. (Regenerate the reference with: node Tools/export/lights.mjs)
cd "$(dirname "$0")/../.." || exit 2
OUT="${TMPDIR:-/tmp}/shipsim-lights"
clang++ -std=c++20 -O2 -ffp-contract=off -pthread -Wall -Wextra -Wshadow -ISource/ShipSim/SimCore Tools/parity/lights.cpp Source/ShipSim/SimCore/*.cpp -o "$OUT" || exit 2
exec "$OUT" "$PWD"
