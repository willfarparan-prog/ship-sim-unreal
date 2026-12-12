#!/bin/sh
# Runs every parity check (each builds the sim core with clang) and prints one
# line each. Exits 1 if any check fails. The full output of each goes to
# $TMPDIR/shipsim-parity-logs/<name>.txt. Takes about 15 minutes (wake.sh is
# the long one).
cd "$(dirname "$0")/../.." || exit 2
LOGS="${TMPDIR:-/tmp}/shipsim-parity-logs"
mkdir -p "$LOGS"
FAILED=0
for S in Tools/parity/*.sh; do
	N=$(basename "$S" .sh)
	[ "$N" = all ] && continue
	sh "$S" > "$LOGS/$N.txt" 2>&1
	CODE=$?
	[ $CODE -ne 0 ] && FAILED=1
	printf '%-10s exit %d  %s\n' "$N" $CODE "$(tail -1 "$LOGS/$N.txt" | cut -c1-110)"
done
exit $FAILED
