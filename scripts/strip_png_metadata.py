# SPDX-License-Identifier: GPL-3.0-or-later
"""Remove every PNG chunk except IHDR, PLTE, tRNS, IDAT and IEND (text, EXIF,
time, color profile...), in place, without touching the pixels:

    python scripts/strip_png_metadata.py docs/images/*.png

Standard library only, so Blender's Python can import it (render_showcase.py).
The kept chunks are copied byte for byte; the result is checked before the
file is replaced: same decompressed image data, only the kept chunks left.
"""

import os
import struct
import sys
import zlib

SIGNATURE = b"\x89PNG\r\n\x1a\n"
KEEP = (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND")


def chunks(data):
    """(type, raw chunk bytes) for each chunk; raises on a damaged file."""
    if data[:8] != SIGNATURE:
        raise ValueError("not a PNG file")
    i = 8
    while i < len(data):
        length, ctype = struct.unpack(">I4s", data[i:i + 8])
        raw = data[i:i + 12 + length]
        if len(raw) != 12 + length or zlib.crc32(raw[4:-4]) != struct.unpack(">I", raw[-4:])[0]:
            raise ValueError(f"damaged chunk {ctype!r}")
        yield ctype, raw
        i += 12 + length


def pixels(data):
    """Header + decompressed image stream: equal values = equal pixels."""
    parts = dict.fromkeys(KEEP, b"")
    for ctype, raw in chunks(data):
        if ctype in parts:
            parts[ctype] += raw[8:-4]
    return parts[b"IHDR"], parts[b"PLTE"], parts[b"tRNS"], zlib.decompress(parts[b"IDAT"])


def strip(path):
    """Strip one file in place; returns (old size, new size, removed chunk types)."""
    with open(path, "rb") as f:
        old = f.read()
    found = [ctype for ctype, _ in chunks(old)]
    new = SIGNATURE + b"".join(raw for ctype, raw in chunks(old) if ctype in KEEP)

    assert {ctype for ctype, _ in chunks(new)} <= set(KEEP)
    assert pixels(new) == pixels(old), "pixels changed"

    if new != old:
        tmp = path + ".tmp"  # write then rename: the original survives a failed write
        with open(tmp, "wb") as f:
            f.write(new)
        os.replace(tmp, path)
    removed = sorted({c.decode() for c in found if c not in KEEP})
    return len(old), len(new), removed


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python scripts/strip_png_metadata.py FILE.png [FILE2.png ...]")
    for p in sys.argv[1:]:
        old_size, new_size, removed = strip(p)
        print(f"{p}: {old_size} -> {new_size} bytes, removed {removed or 'nothing'}")
