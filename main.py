#!/usr/bin/env python3
"""Entry for u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1:
copy the finished front page to the output directory. Stdlib only -- no
image libraries are used at grade time. The finished 1024x1024 PNG ships
beside this file as entry.png; this program validates it and copies it
byte-for-byte to $MAKEFUN_OUTPUT_DIR.
"""
import hashlib
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "entry.png")

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EXPECTED_W, EXPECTED_H = 1024, 1024
MAX_BYTES = 1_048_576


def fail(msg):
    print("error: " + msg, file=sys.stderr)
    return 1


def read_source():
    with open(SRC, "rb") as f:
        return f.read()


def validate_png(data):
    """Check the PNG signature, the IHDR width/height, and every chunk's
    CRC32 (chunk type + chunk data)."""
    if len(data) < 33:
        return "file too short for an IHDR chunk"
    if data[:8] != PNG_SIGNATURE:
        return "bad PNG signature"
    length = struct.unpack(">I", data[8:12])[0]
    ctype = data[12:16]
    if ctype != b"IHDR" or length != 13:
        return "first chunk is not a 13-byte IHDR"
    w, h = struct.unpack(">II", data[16:24])
    if (w, h) != (EXPECTED_W, EXPECTED_H):
        return "expected %dx%d, got %dx%d" % (EXPECTED_W, EXPECTED_H, w, h)
    # Walk every chunk: [length][type][data][crc32(type+data)].
    pos = 8
    seen_iend = False
    while pos + 8 <= len(data):
        clen = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        end = pos + 8 + clen + 4
        if end > len(data):
            return "truncated %s chunk" % ctype.decode("latin-1")
        stored = struct.unpack(">I", data[end - 4:end])[0]
        actual = zlib.crc32(data[pos + 4:end - 4]) & 0xFFFFFFFF
        if stored != actual:
            return "CRC mismatch in %s chunk" % ctype.decode("latin-1")
        if ctype == b"IEND":
            seen_iend = True
            break
        pos = end
    if not seen_iend:
        return "missing IEND chunk"
    return None


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    if os.path.isfile(out_dir):
        return fail("output directory %s exists as a file" % out_dir)
    try:
        size = os.path.getsize(SRC)
    except OSError as e:
        return fail("cannot stat entry.png: %s" % e)
    if size > MAX_BYTES:
        return fail("entry.png is %d bytes, over the 1 MiB cap" % size)
    try:
        data = read_source()
    except OSError as e:
        return fail("cannot read entry.png: %s" % e)
    err = validate_png(data)
    if err:
        return fail(err)
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, "entry.png")
    with open(dest, "wb") as f:
        f.write(data)
    # Read the copy back and verify it is byte-for-byte identical.
    with open(dest, "rb") as f:
        copied = f.read()
    if hashlib.sha256(copied).hexdigest() != hashlib.sha256(data).hexdigest():
        return fail("copied entry.png does not match the source image")
    print("wrote %s (%dx%d, %d bytes, sha256 %s)"
          % (dest, EXPECTED_W, EXPECTED_H, len(data),
             hashlib.sha256(data).hexdigest()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
