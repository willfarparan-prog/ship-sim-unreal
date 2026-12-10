#!/bin/sh
# Play the browser's tutorial runs again in C++ and compare.
cd "$(dirname "$0")/../.." || exit 2
OUT="${TMPDIR:-/tmp}/shipsim-tutorial"
clang++ -std=c++20 -O2 -Wall -Wextra -Wshadow -ISource/ShipSim/SimCore Tools/parity/tutorial.cpp Source/ShipSim/SimCore/*.cpp -o "$OUT" || exit 2
exec "$OUT" "$PWD"
