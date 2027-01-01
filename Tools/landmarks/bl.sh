#!/bin/zsh
# Runs a deco_kit.py building in Blender, waiting its turn: this Mac has 24 GB and several
# sessions, so at most SLOTS of these run at a time.
#   Tools/landmarks/bl.sh <name> [--reuse] [--draft] [--audit] [--save] [--render view ...]
cd "${0:A:h}/../.."
SLOTS=${SHIPSIM_BLENDERS:-2}
DIR=${TMPDIR:-/tmp}/shipsim_blender
mkdir -p $DIR
name=$1; shift
mine=
while [[ -z $mine ]]; do
  for i in {1..$SLOTS}; do
    if mkdir $DIR/$i 2>/dev/null; then mine=$DIR/$i; break; fi
    owner=$(cat $DIR/$i/pid 2>/dev/null)
    # a slot whose owner is gone is free again
    if [[ -n $owner ]] && ! kill -0 $owner 2>/dev/null; then rm -f $DIR/$i/pid; rmdir $DIR/$i 2>/dev/null; fi
  done
  [[ -z $mine ]] && sleep 3
done
echo $$ > $mine/pid
trap 'rm -f $mine/pid; rmdir $mine 2>/dev/null' EXIT INT TERM
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/${name}_blender.py -- "$@" 2>&1 |
  grep -vE "^(Fra:|Saved: |Time: |Blender |Read prefs|$)|Sample [0-9]+/|Synchronizing|Updating|Loading render kernels|Finished|Info: |glTF|Data are loaded" | tail -40
