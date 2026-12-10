#!/bin/sh
# Build the sim core's weather on its own and check it against the browser's.
# (Regenerate the reference with: node Tools/export/weather-ref.mjs)
cd "$(dirname "$0")/../.." || exit 2
OUT="${TMPDIR:-/tmp}/shipsim-weather"
clang++ -std=c++20 -O3 -ffp-contract=off -Wall -Wextra -Wshadow -ISource/ShipSim/SimCore Tools/parity/weather.cpp Source/ShipSim/SimCore/Weather.cpp -o "$OUT" || exit 2
exec "$OUT" "$PWD"
