#!/bin/zsh
# Times a picture run (-ShipShots) with the CSV profiler and, with TRACE=1, an
# Unreal Insights trace. Usage:
#   Tools/perf/bench.sh <label> [game flags...]     e.g. bench.sh base -ShipBoat=5 -ShipSea=2
# Writes Saved/Perf/<label>/ (pictures, profile.csv, run.log, summary.txt) and
# prints the summary (Tools/perf/summary.py). The fanless laptop drifts with
# heat: compare alternating runs, not one pair. UNCAPPED=1 runs without the
# 60 fps cap or vsync, so GPU times show the work rather than a slowed clock.
cd "${0:A:h}/../.." || exit 2
UE="${SHIPSIM_UE:-$HOME/Desktop/Will Personal/Wills Game EXP/UE_5.8}"
LABEL="${1:?usage: bench.sh <label> [game flags...]}"
shift
OUT="$PWD/Saved/Perf/$LABEL"
rm -rf "$OUT"
mkdir -p "$OUT"
touch "$OUT/.start"
ARGS=("$PWD/ShipSim.uproject" -game -windowed -ResX=1600 -ResY=1000 -nosplash -unattended
  "-ShipShots=$OUT" -csvCaptureFrames=1200 -csvGpuStats "-csvFileName=$LABEL.csv" "-abslog=$OUT/run.log")
[[ -n "$UNCAPPED" ]] && ARGS+=(-ShipMaxFps=0 -dpcvars=r.VSync=0)
[[ -n "$TRACE" ]] && ARGS+=(-trace=cpu,gpu,frame,bookmark "-tracefile=$OUT/trace.utrace")
# The same scene every run: fixed weather at 3 pm, the same traffic. (Flags
# given on the command line come first, and Unreal reads the first of a name.)
"$UE/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "${ARGS[@]}" "$@" \
  -ShipWeather=0 -ShipHour=15 -ShipTrafficSeed=1 > /dev/null 2>&1
# A boot-time capture lands in the engine's user folder under its own name.
CSV=$(find Saved/Profiling/CSV "$HOME/Library/Application Support/Epic/UnrealEngine/5.8/Saved/Profiling/CSV" \
  -name '*.csv' -newer "$OUT/.start" 2>/dev/null | head -1)
[[ -n "$CSV" ]] && mv "$CSV" "$OUT/profile.csv"
python3 -I "${0:A:h}/summary.py" "$OUT" | tee "$OUT/summary.txt"
