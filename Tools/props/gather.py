"""Gather the street, beach and dock props downloaded from Fab into the assets folder.

    python3 -I Tools/props/gather.py [--table=Tools/rocks/assets.json] [download folder]

Each model of assets.json, downloaded from its Fab page (Download, then the
.glb where there is one) into ~/Downloads (or the folder given), is moved to
$SHIPSIM_ASSETS/Fab/Props/<category>/<slug>/source/ (default ~/Desktop/Ship
Sim/Assets), a .zip unpacked there, with CREDIT.txt beside it (the models are
CC BY: their authors must be credited). Then setup.py's "props" step imports
them. Run it again any time: what is already gathered stays. --table gathers
another table's models (the rocks', into its own folder, Fab/Rocks).
"""
import json
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets"))


def inside(root, name, archive):
    target = os.path.realpath(os.path.join(root, name))
    if not target.startswith(root + os.sep) and target != root:
        raise ValueError("%s: %s would land outside %s" % (archive, name, root))


def unpack(archive, into):
    """Unpack a .zip (or, with macOS's bsdtar, a .7z or .rar), refusing any member that
    would land outside `into`; then any archive that came out of it, in turn."""
    root = os.path.realpath(into)
    if archive.lower().endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            names = z.namelist()
            for name in names:
                inside(root, name, archive)
            z.extractall(root)
    else:
        names = subprocess.run(["/usr/bin/bsdtar", "-tf", archive], check=True, capture_output=True, text=True).stdout.splitlines()
        for name in names:
            inside(root, name, archive)
        subprocess.run(["/usr/bin/bsdtar", "-xf", archive, "-C", root], check=True)
    for name in names:
        if name.lower().endswith((".zip", ".7z", ".rar")):
            nested = os.path.join(root, name)
            unpack(nested, os.path.dirname(nested))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--table=")]
    path = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--table=")), os.path.join(HERE, "assets.json"))
    downloads = os.path.expanduser(args[0] if args else "~/Downloads")
    table = json.load(open(path))
    top = os.path.join(ASSETS, table["folder"])
    have, missing = 0, []
    for a in table["assets"]:
        if "uid" not in a:
            continue  # not from Fab: your own model, or one of the marinas'
        folder = os.path.join(top, a["category"], a["slug"])
        source = os.path.join(folder, "source")
        os.makedirs(source, exist_ok=True)
        got = True
        for name in a["files"]:
            kept = os.path.join(source, name)
            fresh = os.path.join(downloads, name)
            if os.path.exists(fresh):
                shutil.move(fresh, kept)
            if not os.path.exists(kept):
                got = False
                continue
            if kept.lower().endswith(".zip") and not os.path.exists(kept + ".unpacked"):
                unpack(kept, source)
                open(kept + ".unpacked", "w").close()
        if not got:
            missing.append(a["slug"])
            continue
        with open(os.path.join(folder, "CREDIT.txt"), "w") as f:
            f.write('"%s" by %s, https://www.fab.com/listings/%s\nLicence: Creative Commons Attribution (CC BY 4.0), free on Fab.\n'
                    % (a["title"], a["by"], a["uid"]))
        have += 1
    print("%d of %d gathered into %s" % (have, sum("uid" in a for a in table["assets"]), top))
    if missing:
        print("not downloaded yet: " + ", ".join(missing))


if __name__ == "__main__":
    main()
