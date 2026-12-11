#!/bin/zsh
# Copy Epic's mannequin (Manny) and its motion-captured clips out of the engine
# into Content/Characters/Mannequins, where the walker (Game/ShipWalker) finds
# them. They are the engine's own files, so git leaves them out: run this once
# after a fresh clone, or after an engine update.
#
#   zsh Tools/walker/install.sh
set -e
UE="${SHIPSIM_UE:-$HOME/Desktop/Will Personal/Wills Game EXP/UE_5.8}"
HERE="${0:A:h}/../.."
FROM="$UE/Templates/TemplateResources/High/Characters/Content/Mannequins"
TO="$HERE/Content/Characters/Mannequins"
[[ -d "$FROM" ]] || { echo "No mannequin in $FROM (set SHIPSIM_UE to the engine folder)"; exit 1; }
mkdir -p "$TO/Anims"
for Part in Meshes Rigs Materials Textures; do rsync -a "$FROM/$Part/" "$TO/$Part/"; done
rsync -a "$FROM/Anims/Unarmed/" "$TO/Anims/Unarmed/"
echo "Mannequin copied to $TO"
