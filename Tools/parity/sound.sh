#!/bin/sh
# Build the sim core's sound on its own and check it against the browser's: the
# pitches and levels it asks for, the VHF, and how loud the samples come out.
# (Regenerate the references with: node Tools/export/sound.mjs, and
# Tools/export/sound-page.js in a browser.) Give a folder to also write .wav
# files to listen to: Tools/parity/sound.sh ~/Desktop/ship-sounds
cd "$(dirname "$0")/../.." || exit 2
OUT="${TMPDIR:-/tmp}/shipsim-sound"
clang++ -std=c++20 -O2 -ffp-contract=off -pthread -Wall -Wextra -Wshadow -ISource/ShipSim/SimCore Tools/parity/sound.cpp Source/ShipSim/SimCore/*.cpp -o "$OUT" || exit 2
exec "$OUT" "$PWD" "$@"
