#!/bin/zsh
# Double-click to sail: runs the game in its own window, without the editor.
UE="${SHIPSIM_UE:-$HOME/Desktop/Will Personal/Wills Game EXP/UE_5.8}"
HERE="${0:A:h}"
exec "$UE/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "$HERE/ShipSim.uproject" -game -windowed -ResX=1600 -ResY=1000 -nosplash
