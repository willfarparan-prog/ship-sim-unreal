"""Pull one face out of a TrueType collection (.ttc) as a plain .ttf, for Blender.

  python3 Tools/apache/ttc.py <file.ttc>                 list the faces
  python3 Tools/apache/ttc.py <file.ttc> <index> <out>   write one face
"""
import struct
import sys


def faces(data):
    tag, _, count = struct.unpack(">4sII", data[:12])
    assert tag == b"ttcf", "not a collection"
    return list(struct.unpack(">%dI" % count, data[12:12 + 4 * count]))


def tables(data, at):
    n = struct.unpack(">H", data[at + 4:at + 6])[0]
    out = []
    for i in range(n):
        tag, check, off, length = struct.unpack(">4sIII", data[at + 12 + 16 * i:at + 28 + 16 * i])
        out.append((tag, check, off, length))
    return data[at:at + 4], out


def name(data, at):
    for tag, _, off, length in tables(data, at)[1]:
        if tag != b"name":
            continue
        _, count, strings = struct.unpack(">HHH", data[off:off + 6])
        found = {}
        for i in range(count):
            pid, eid, lid, nid, ln, so = struct.unpack(">HHHHHH", data[off + 6 + 12 * i:off + 18 + 12 * i])
            if nid in (1, 2, 4) and pid == 3 and lid == 0x409:
                found[nid] = data[off + strings + so:off + strings + so + ln].decode("utf-16-be")
        return found.get(4) or "%s %s" % (found.get(1), found.get(2))


def extract(data, at, path):
    version, entries = tables(data, at)
    n = len(entries)
    head = 12 + 16 * n
    body, directory, pos = b"", [], head
    for tag, check, off, length in entries:
        chunk = data[off:off + length]
        chunk += b"\0" * (-len(chunk) % 4)
        directory.append(struct.pack(">4sIII", tag, check, pos, length))
        body += chunk
        pos += len(chunk)
    p = 1
    while p * 2 <= n:
        p *= 2
    header = version + struct.pack(">HHHH", n, p * 16, p.bit_length() - 1, n * 16 - p * 16)
    open(path, "wb").write(header + b"".join(directory) + body)


if __name__ == "__main__":
    blob = open(sys.argv[1], "rb").read()
    offsets = faces(blob)
    if len(sys.argv) == 2:
        for i, at in enumerate(offsets):
            print(i, name(blob, at))
    else:
        extract(blob, offsets[int(sys.argv[2])], sys.argv[3])
