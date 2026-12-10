#!/bin/sh
cd "$(dirname "$0")/../.." || exit 2
OUT="${TMPDIR:-/tmp}/shipsim-wake"
clang++ -std=c++20 -O3 -ffp-contract=off -pthread -Wall -Wextra -Wshadow -ISource/ShipSim/SimCore Tools/parity/wake.cpp Source/ShipSim/SimCore/*.cpp -o "$OUT" || exit 2
exec "$OUT" .
