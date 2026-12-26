#!/bin/sh
# How each boat handles, old forces against new, its stability and natural
# periods, long time steps, and the new numbers against handling-targets.json.
# Options (see handling.cpp): --only <boat>, --targets <file>,
# --telemetry <boat> <turn|stop|rough|zigzag|param|broach|beam|lie|lieballast|headsea|flood|flood2> <file.csv>.
cd "$(dirname "$0")/../.." || exit 2
OUT="${TMPDIR:-/tmp}/shipsim-handling"
clang++ -std=c++20 -O2 -Wall -Wextra -Wshadow -ISource/ShipSim/SimCore Tools/parity/handling.cpp Source/ShipSim/SimCore/*.cpp -o "$OUT" || exit 2
exec "$OUT" "$PWD" "$@"
