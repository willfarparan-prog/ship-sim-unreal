"""Gather the marina models downloaded from Fab into the assets folder.

    python3 -I Tools/marinas/gather.py [download folder]

Each model of assets.json, downloaded from its Fab page (Download, then the
.glb where there is one) into ~/Downloads (or the folder given), is moved to
$SHIPSIM_ASSETS/Fab/Marinas/<slug>/ (default ~/Desktop/Ship Sim/Assets), a .zip
unpacked there, with CREDIT.txt beside it (the models are CC BY: their authors
must be credited). Then setup.py's "marinas" step imports them.
"""
import json
import os
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets"))


def unpack(archive, into):
    """Unzip, refusing any member that would land outside `into`."""
    root = os.path.realpath(into)
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            target = os.path.realpath(os.path.join(root, member.filename))
            if not target.startswith(root + os.sep) and target != root:
                raise ValueError("%s: %s would land outside %s" % (archive, member.filename, into))
        z.extractall(root)


def main():
    downloads = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/Downloads")
    table = json.load(open(os.path.join(HERE, "assets.json")))
    have, missing = 0, []
    for a in table["assets"]:
        folder = os.path.join(ASSETS, table["folder"], a["slug"])
        source = os.path.join(folder, "source")
        os.makedirs(source, exist_ok=True)
        kept = os.path.join(source, a["file"])
        fresh = os.path.join(downloads, a["file"])
        if os.path.exists(fresh):
            shutil.move(fresh, kept)
        if not os.path.exists(kept):
            missing.append(a["slug"])
            continue
        if kept.lower().endswith(".zip"):
            unpack(kept, source)
        with open(os.path.join(folder, "CREDIT.txt"), "w") as f:
            f.write('"%s" by %s, https://www.fab.com/listings/%s\nLicence: Creative Commons Attribution (CC BY 4.0), free on Fab.\n'
                    % (a["title"], a["by"], a["uid"]))
        have += 1
    print("%d of %d gathered into %s" % (have, len(table["assets"]), os.path.join(ASSETS, table["folder"])))
    if missing:
        print("not downloaded yet: " + ", ".join(missing))


if __name__ == "__main__":
    main()
