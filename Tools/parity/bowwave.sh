#!/bin/sh
# Play the browser's bow-wave runs again in C++ and compare.
cd "$(dirname "$0")/../.." || exit 2
OUT="${TMPDIR:-/tmp}/shipsim-bowwave"
clang++ -std=c++20 -O2 -Wall -Wextra -Wshadow -ISource/ShipSim/SimCore Tools/parity/bowwave.cpp Source/ShipSim/SimCore/*.cpp -o "$OUT" || exit 2
exec "$OUT" "$PWD"
