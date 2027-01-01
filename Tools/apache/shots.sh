#!/bin/zsh
# Pictures of the Apache in the game: Tools/apache/shots.sh <label> [game flags...]
#   Tools/apache/shots.sh side -ShipLook=90 -ShipPitch=4 -ShipZoom=0.6
#   Tools/apache/shots.sh run -ShipThrottle=1 -ShipFilmAt=30 -ShipLighting=Realistic
#   Tools/apache/shots.sh helm helm                (the first word "helm": the chase, bow and helm views)
# Writes Saved/Apache/shots/<label>/*.png and run.log. -ShipLook swings the camera round her (0 astern).
cd "${0:A:h}/../.." || exit 2
UE="${SHIPSIM_UE:-$HOME/Desktop/Will Personal/Wills Game EXP/UE_5.8}"
LABEL="${1:?usage: shots.sh <label> [helm] [flags...]}"; shift
FILM=(-ShipSeaFilm=1 -ShipFilmAt=14)
if [[ "$1" == helm ]]; then FILM=(-ShipQuick); shift; fi
OUT="$PWD/Saved/Apache/shots/$LABEL"
mkdir -p "$OUT"
rm -f "$OUT"/*.png(N)
"$UE/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "$PWD/ShipSim.uproject" -game -windowed \
  -ResX=1600 -ResY=1000 -nosplash -unattended "-ShipShots=$OUT" "-abslog=$OUT/run.log" -ShipAt=9000,-1300 \
  -ShipBoat=4 -ShipWeather=0 -ShipSea=1 -ShipClock=0 -ShipTraffic=0 -ShipNoHud "$@" $FILM -ShipHour=10 > /dev/null 2>&1
for P in "$OUT"/*.png(N); do echo "$P"; done
grep -hE "SHIPSIM (frames|[0-9.]+ frames)|Error: .*(apache|Apache)|Warning: .*(apache|Apache)" "$OUT/run.log" 2>/dev/null | head
