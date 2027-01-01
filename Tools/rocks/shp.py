"""A small reader for ESRI shapefiles (.shp with its .dbf): polylines and polygons,
enough for NOAA's ESI shoreline layer without GDAL.

    for parts, record in read("esil"):  # parts: lists of (x, y); record: {field: value}
"""
import struct


def fields(dbf):
    """The .dbf's field names and widths, and where its records start."""
    head = dbf.read(32)
    count, header, size = struct.unpack("<IHH", head[4:12])
    out = []
    while True:
        d = dbf.read(32)
        if d[:1] == b"\r":
            break
        name = d[:11].split(b"\0")[0].decode("latin-1")
        out.append((name, d[11:12].decode("latin-1"), d[16]))
    dbf.seek(header)
    return count, size, out


def records(path):
    with open(path + ".dbf", "rb") as dbf:
        count, size, spec = fields(dbf)
        for _ in range(count):
            row = dbf.read(size)
            at, rec = 1, {}
            for name, kind, width in spec:
                v = row[at:at + width].decode("latin-1").strip()
                at += width
                if kind in "NF" and v:
                    try:
                        v = float(v)
                    except ValueError:
                        pass
                rec[name] = v
            yield rec


def shapes(path):
    with open(path + ".shp", "rb") as shp:
        shp.seek(100)
        while True:
            head = shp.read(8)
            if len(head) < 8:
                return
            _, length = struct.unpack(">ii", head)
            body = shp.read(2 * length)
            kind = struct.unpack("<i", body[:4])[0]
            if kind not in (3, 5, 13, 15, 23, 25):  # (polyline, polygon, with Z or M)
                yield []
                continue
            nparts, npoints = struct.unpack("<ii", body[36:44])
            starts = list(struct.unpack("<%di" % nparts, body[44:44 + 4 * nparts])) + [npoints]
            at = 44 + 4 * nparts
            xy = struct.unpack("<%dd" % (2 * npoints), body[at:at + 16 * npoints])
            yield [[(xy[2 * i], xy[2 * i + 1]) for i in range(starts[p], starts[p + 1])] for p in range(nparts)]


def read(path):
    return zip(shapes(path), records(path))
