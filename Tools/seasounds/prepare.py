"""Sea sounds from the user's Cactus Sound Lab "Mediterraneo Sound Pack".

The pack is licensed to the user (Standard Fab License): its recordings may
go into the game, but not into git. This takes the two this game uses out of
the .unitypackage (a gzipped tar), makes each loop without a seam (its last
four seconds fade into its first), evens their loudness, and writes 16-bit
WAVs to Saved/SeaSounds for Tools/unreal/setup.py (SHIPSIM_STEPS=seasounds)
to import as /Game/Sound/Sea/SW_SeaCalm and SW_SeaRough.

    python3 -I Tools/seasounds/prepare.py [path/to/mediterraneo_soundpack.unitypackage]
"""
import io
import os
import site
import struct
import sys
import tarfile
import wave

sys.path.append(site.getusersitepackages())
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(PROJECT, "Saved", "SeaSounds")
PACK = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.expanduser(os.environ.get("SHIPSIM_ASSETS", "~/Desktop/Ship Sim/Assets")), "Sound", "mediterraneo_soundpack.unitypackage")

# Which recording each loop is made from (the end of its path in the package).
WANT = {
    "SW_SeaCalm": "Calm sea very close 1.wav",    # 67 s of small waves lapping
    "SW_SeaRough": "Rough sea very close 1.wav",  # 45 s of breaking seas
}
FADE = 4.0      # seconds of crossfade at the loop point
LEVEL = -20.0   # dBFS: how loud each loop is on average


def read_wav(data):
    """A RIFF WAV's samples as float32 [frames, channels], and its rate (16-bit, 24-bit or float)."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a WAV")
    pos, fmt, samples = 12, None, None
    while pos + 8 <= len(data):
        tag, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + size]
        if tag == b"fmt ":
            kind, channels, rate = struct.unpack("<HHI", body[:8])
            bits = struct.unpack("<H", body[14:16])[0]
            if kind == 0xFFFE:  # extensible: the real kind is the subformat's first two bytes
                kind = struct.unpack("<H", body[24:26])[0]
            fmt = (kind, channels, rate, bits)
        elif tag == b"data":
            samples = body
        pos += 8 + size + (size & 1)
    kind, channels, rate, bits = fmt
    if kind == 3 and bits == 32:
        x = np.frombuffer(samples, "<f4")
    elif kind == 1 and bits == 16:
        x = np.frombuffer(samples, "<i2") / 32768.0
    elif kind == 1 and bits == 24:
        b = np.frombuffer(samples[:len(samples) // 3 * 3], np.uint8).reshape(-1, 3).astype(np.int32)
        x = ((b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)) << 8 >> 8) / 8388608.0
    else:
        raise ValueError("unsupported WAV: kind %d, %d bits" % (kind, bits))
    return x[:len(x) // channels * channels].reshape(-1, channels).astype(np.float32), rate


def seamless(x, rate):
    """Loop without a click: the end fades (equal power) into the start, which is then dropped."""
    f = int(FADE * rate)
    t = np.linspace(0, np.pi / 2, f, dtype=np.float32)[:, None]
    out = x[f:].copy()
    out[-f:] = x[-f:] * np.cos(t) + x[:f] * np.sin(t)
    return out


def even(x):
    """To LEVEL dBFS on average, peaks softly held under full scale."""
    rms = float(np.sqrt(np.mean(x.astype(np.float64) ** 2)))
    x = x * (10 ** (LEVEL / 20) / max(rms, 1e-6))
    return np.tanh(x * 1.1) / np.tanh(1.1) if np.abs(x).max() > 0.9 else x


def write_wav(path, x, rate):
    with wave.open(path, "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def main():
    os.makedirs(OUT, exist_ok=True)
    # A .unitypackage holds one folder per asset: "pathname" says what it is, "asset" is the file.
    names, assets = {}, {}
    with tarfile.open(PACK, "r:gz") as tar:
        for m in tar.getmembers():
            if not m.isfile():
                continue
            folder, _, leaf = m.name.lstrip("./").rpartition("/")
            if leaf == "pathname":
                names[folder] = tar.extractfile(m).read().decode("utf-8", "replace").splitlines()[0]
            elif leaf == "asset" and m.size > 1_000_000:
                assets[folder] = m
        for out, end in WANT.items():
            folder = next((f for f, n in names.items() if n.endswith(end) and f in assets), None)
            if folder is None:
                sys.exit("%s is not in %s" % (end, PACK))
            x, rate = read_wav(tar.extractfile(assets[folder]).read())
            y = even(seamless(x, rate))
            path = os.path.join(OUT, out + ".wav")
            write_wav(path, y, rate)
            print("%s: %.1f s, %d Hz, %d channels from %s" % (path, len(y) / rate, rate, y.shape[1], end))


if __name__ == "__main__":
    main()
