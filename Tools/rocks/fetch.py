"""Fetch the surveys the rocks are placed from, into Tools/rocks/src/ (not kept in git).

    Tools/roads/.venv/bin/python -I Tools/rocks/fetch.py

- Florida's hard bottom, from the Unified Florida Reef Tract Map (Florida Fish and
  Wildlife Conservation Commission, FWRI; public): the patches of limestone pavement,
  patch reef, aggregate reef, ridge, rubble and scattered coral and rock, as GeoJSON
  pages of 2000 (src/fwc/page-N.geojson), from FWC's open map service.
- Florida's shoreline types come from NOAA's Environmental Sensitivity Index (ESI),
  South Florida 2013: download SouthFlorida_2013_Shapefiles.zip from
  https://response.restoration.noaa.gov (Maps and spatial data, ESI GIS data) into
  src/ (curl -L -o Tools/rocks/src/SouthFlorida_2013_Shapefiles.zip <link>).

Then Tools/rocks/build.py makes Content/Data/rocks.bin. Run again any time: pages
already fetched stay.
"""
import json
import os
import subprocess
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src")
FWC = ("https://gis.myfwc.com/hosting/rest/services/Open_Data/"
       "Unified_Florida_Reef_Tract_Benthic_Habitat/MapServer/16/query")
HARD = ("Pavement", "Individual or Aggregated Patch Reef", "Aggregate Reef", "Reef Rubble", "Ridge",
        "Scattered Coral/Rock in Unconsolidated Sediment")
BOX = "-81.3,24.4,-79.9,26.95"  # Tools/roads/extract.py REGIONS["florida"]: lon, lat, lon, lat
PAGE = 2000


def query(**extra):
    args = {
        "where": "ClassLv1 IN (%s)" % ",".join("'%s'" % c for c in HARD),
        "geometry": BOX, "geometryType": "esriGeometryEnvelope", "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
    }
    args.update(extra)
    url = FWC + "?" + urllib.parse.urlencode(args)
    # (curl: the system's certificates; python.org's Python comes without them)
    return subprocess.run(["/usr/bin/curl", "-sS", "--fail", "--max-time", "600", url],
                          check=True, capture_output=True).stdout


def main():
    out = os.path.join(SRC, "fwc")
    os.makedirs(out, exist_ok=True)
    count = json.loads(query(returnCountOnly="true", f="json"))["count"]
    pages = (count + PAGE - 1) // PAGE
    for n in range(pages):
        path = os.path.join(out, "page-%d.geojson" % n)
        if os.path.exists(path):
            continue
        body = query(outFields="OBJECTID,ClassLv1,ClassLv3", outSR="4326", orderByFields="OBJECTID",
                     resultOffset=str(n * PAGE), resultRecordCount=str(PAGE),
                     maxAllowableOffset="0.00002", geometryPrecision="6", f="geojson")
        doc = json.loads(body)
        if "features" not in doc:
            raise SystemExit("page %d: %s" % (n, str(doc)[:300]))
        with open(path + ".part", "wb") as f:
            f.write(body)
        os.replace(path + ".part", path)
        print("page %d of %d: %d patches" % (n + 1, pages, len(doc["features"])))
    print("%d hard-bottom patches in %s" % (count, out))
    esi = os.path.join(SRC, "SouthFlorida_2013_Shapefiles.zip")
    print("ESI shoreline: " + ("have it" if os.path.exists(esi) else "download SouthFlorida_2013_Shapefiles.zip into " + SRC))


if __name__ == "__main__":
    main()
