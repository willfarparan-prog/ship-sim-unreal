#!/bin/sh
cd "$(dirname "$0")/../.." || exit 2
OUT="${TMPDIR:-/tmp}/shipsim-smoke"
clang++ -std=c++20 -O2 -Wall -Wextra -Wshadow -ISource/ShipSim/SimCore Tools/parity/smoke.cpp Source/ShipSim/SimCore/*.cpp -o "$OUT" || exit 2
exec "$OUT" "$PWD"
