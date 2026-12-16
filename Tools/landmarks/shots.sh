#!/bin/zsh
# Pictures of a landmark from the game, to set beside the photographs:
#   Tools/landmarks/shots.sh <label> <look x,z> <from dx,dz> <zoom> <hour> [game flags...]
# e.g. the Colony straight on by day:
#   Tools/landmarks/shots.sh colony-day -1418.4,-1625.3 0.978,0.208 1.6 14
# Writes Saved/Landmarks/shots/<label>/film-0.png (and run.log). The chase
# camera of the speedboat stands in as a tripod: it looks at <look> (3 m up)
# from <zoom> x 22 m off in the direction <from> (sim axes: x east, z south).
cd "${0:A:h}/../.." || exit 2
UE="${SHIPSIM_UE:-$HOME/Desktop/Will Personal/Wills Game EXP/UE_5.8}"
LABEL="${1:?usage: shots.sh <label> <look x,z> <from dx,dz> <zoom> <hour> [flags...]}"
LOOK="$2" FROM="$3" ZOOM="$4" HOUR="$5"
shift 5
OUT="$PWD/Saved/Landmarks/shots/$LABEL"
rm -rf "$OUT"
mkdir -p "$OUT"
"$UE/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "$PWD/ShipSim.uproject" -game -windowed \
  -ResX=1600 -ResY=1000 -nosplash -unattended "-ShipShots=$OUT" "-abslog=$OUT/run.log" \
  "-ShipLookAt=$LOOK" "-ShipFrom=$FROM" "-ShipZoom=$ZOOM" -ShipPitch=0 -ShipSeaFilm=1 -ShipFilmAt=22 \
  -ShipBoat=4 -ShipWeather=0 "-ShipHour=$HOUR" -ShipClock=0 -ShipTraffic=0 -ShipNoHud "$@" > /dev/null 2>&1
ls "$OUT"/*.png 2>/dev/null
grep -h "SHIPSIM landmark" "$OUT/run.log" 2>/dev/null
