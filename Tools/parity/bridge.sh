#!/bin/sh
# Build the sim core's bridge console on its own and check its radar, chart,
# dials and words against the browser's. (Regenerate the references with
# Tools/export/bridge.mjs; see Tools/export/bridge-page.js.) Give a folder to
# also write each pair of pictures: Tools/parity/bridge.sh ~/Desktop/bridge
cd "$(dirname "$0")/../.." || exit 2
OUT="${TMPDIR:-/tmp}/shipsim-bridge"
clang++ -std=c++20 -O2 -ffp-contract=off -pthread -Wall -Wextra -Wshadow -ISource/ShipSim/SimCore Tools/parity/bridge.cpp Source/ShipSim/SimCore/*.cpp -o "$OUT" || exit 2
exec "$OUT" "$PWD" "$@"
