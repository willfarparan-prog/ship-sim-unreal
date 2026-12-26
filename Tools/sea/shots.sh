#!/bin/zsh
# Pictures of the open sea from the game, to set beside photographs of the real one:
#   Tools/sea/shots.sh <label> <sea 0-3> <view> [hour] [game flags...]
# sea: 0 calm (4 kt), 1 moderate (18 kt), 2 rough (30 kt), 3 storm (50 kt).
# view (the camera stands on its own, 9 km off South Beach, the boat out of sight):
#   deck  25 m up, 22 degrees down, away from the sun (like a ship's deck photo)
#   down  30 m up, 35 degrees down, away from the sun (looking down on the foam)
#   low   4 m up, 6 degrees down, across the waves (a small boat's view)
#   sun   as deck, but toward the sun (the glitter)
# Writes Saved/SeaLook/<label>/film-0.png and film-1.png (half a second apart)
# and run.log. Photographs to compare with go in Saved/SeaLook/reference.
cd "${0:A:h}/../.." || exit 2
UE="${SHIPSIM_UE:-$HOME/Desktop/Will Personal/Wills Game EXP/UE_5.8}"
LABEL="${1:?usage: shots.sh <label> <sea 0-3> <deck|down|low|sun> [hour] [flags...]}"
SEA="${2:?sea 0-3}" VIEW="${3:?deck, down, low or sun}" HOUR="${4:-14}"
shift 3; [[ $# -gt 0 ]] && shift
# The speedboat's chase camera is the tripod: it looks at a spot on the water
# (sim metres: x east, z south) from <zoom> x 22 m off toward <from>, pitched
# down <pitch> degrees more than its own 3.1. Miami's December afternoon sun
# is to the south-south-west, so "from" 0,1 (the camera south of the spot) looks
# north, away from it.
LOOK=9000,-1600 BOAT=9000,-1300
case "$VIEW" in
  deck) PITCH=19.3 ZOOM=2.98 FROM=0,1 ;;
  down) PITCH=31.9 ZOOM=2.37 FROM=0,1 ;;
  low)  PITCH=2.9  ZOOM=1.74 FROM=0,1 ;;
  sun)  PITCH=19.3 ZOOM=2.98 FROM=0.3,-1 ;;
  *) echo "view: deck, down, low or sun"; exit 2 ;;
esac
OUT="$PWD/Saved/SeaLook/$LABEL"
rm -rf "$OUT"
mkdir -p "$OUT"
"$UE/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "$PWD/ShipSim.uproject" -game -windowed \
  -ResX=1600 -ResY=1000 -nosplash -unattended "-ShipShots=$OUT" "-abslog=$OUT/run.log" \
  "-ShipAt=$BOAT" "-ShipLookAt=$LOOK" -ShipLookUp=0 "-ShipFrom=$FROM" "-ShipZoom=$ZOOM" "-ShipPitch=$PITCH" \
  "-ShipSea=$SEA" -ShipSeaFilm=2 -ShipFilmAt=${SHIPSIM_FILM_AT:-20} -ShipBoat=4 "-ShipHour=$HOUR" -ShipClock=0 \
  -ShipTraffic=0 -ShipNoHud "$@" > /dev/null 2>&1
ls "$OUT"/*.png 2>/dev/null
