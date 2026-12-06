#!/usr/bin/env python3
"""Entry for u-nenkmaulana98-ops-today-s-news-in-one-image-sum-up-b7b495f1.

Copies the finished front page to the output directory. Standard library
only -- no image libraries are used at grade time, and nothing is drawn
here. The finished 1024x1024 PNG ships beside this file as entry.png;
this program validates it thoroughly and copies it byte-for-byte to
$MAKEFUN_OUTPUT_DIR/entry.png.

Validation performed before any copy:
  * PNG signature (the 8 magic bytes)
  * first chunk is a 13-byte IHDR declaring 1024x1024, 8-bit, colour
    type 2 (truecolour RGB), compression method 0, filter method 0,
    interlace method 0
  * every chunk's CRC32 over its type + data
  * at least one IDAT chunk carrying image data
  * an IEND chunk that ends the file, with no trailing bytes after it
  * total file size within the 1 MiB cap

After the copy, the output file is read back and compared by SHA-256
with the source, so the graded bytes are provably identical to the
shipped image. Any failure prints a clear error to stderr and exits 1.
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
EXPECTED_BIT_DEPTH = 8
EXPECTED_COLOR_TYPE = 2  # truecolour RGB
MAX_BYTES = 1_048_576


def fail(msg):
    """Print an error to stderr and return the failure exit code."""
    print("error: " + msg, file=sys.stderr)
    return 1


def read_source():
    with open(SRC, "rb") as f:
        return f.read()


def check_ihdr(data):
    """Validate the PNG signature and the IHDR chunk. Returns an error
    string, or None when the header is exactly as expected."""
    if len(data) < 33:
        return "file too short for an IHDR chunk"
    if data[:8] != PNG_SIGNATURE:
        return "bad PNG signature"
    length = struct.unpack(">I", data[8:12])[0]
    if data[12:16] != b"IHDR" or length != 13:
        return "first chunk is not a 13-byte IHDR"
    w, h, depth, ctype, comp, filt, inter = struct.unpack(">IIBBBBB", data[16:29])
    if (w, h) != (EXPECTED_W, EXPECTED_H):
        return "expected %dx%d, got %dx%d" % (EXPECTED_W, EXPECTED_H, w, h)
    if depth != EXPECTED_BIT_DEPTH:
        return "expected 8-bit depth, got %d" % depth
    if ctype != EXPECTED_COLOR_TYPE:
        return "expected colour type 2 (RGB), got %d" % ctype
    if comp != 0 or filt != 0 or inter != 0:
        return "unexpected IHDR methods: compression %d, filter %d, interlace %d" % (
            comp, filt, inter)
    return None


def walk_chunks(data):
    """Walk every chunk, verifying each CRC32. Returns (error, info)
    where info names the chunks seen and whether image data exists."""
    pos = 8
    chunks = []
    seen_idat = False
    seen_iend = False
    idat_payload = bytearray()
    while pos + 8 <= len(data):
        clen = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        end = pos + 8 + clen + 4
        if end > len(data):
            return ("truncated %s chunk" % ctype.decode("latin-1"), None)
        stored = struct.unpack(">I", data[end - 4:end])[0]
        actual = zlib.crc32(data[pos + 4:end - 4]) & 0xFFFFFFFF
        if stored != actual:
            return ("CRC mismatch in %s chunk" % ctype.decode("latin-1"), None)
        chunks.append((ctype.decode("latin-1"), clen))
        if ctype == b"IDAT":
            seen_idat = True
            idat_payload += data[pos + 8:end - 4]
        if ctype == b"IEND":
            seen_iend = True
            if end != len(data):
                return ("trailing bytes after IEND chunk", None)
            break
        pos = end
    if not seen_idat:
        return ("no IDAT chunk found", None)
    if not seen_iend:
        return ("missing IEND chunk", None)
    # The CRCs prove the bytes are intact; decompressing the concatenated
    # IDAT payload proves the compressed image data itself is well-formed.
    try:
        raw = zlib.decompress(bytes(idat_payload))
    except zlib.error as e:
        return ("IDAT payload does not decompress: %s" % e, None)
    expected_raw = EXPECTED_H * (1 + EXPECTED_W * 3)
    if len(raw) != expected_raw:
        return ("decompressed image is %d bytes, expected %d for 1024x1024 RGB"
                % (len(raw), expected_raw), None)
    return (None, {"chunks": chunks})


def validate_png(data):
    """Run every check. Returns (error, info)."""
    err = check_ihdr(data)
    if err:
        return (err, None)
    return walk_chunks(data)


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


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
    err, info = validate_png(data)
    if err:
        return fail(err)
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, "entry.png")
    with open(dest, "wb") as f:
        f.write(data)
    # Read the copy back and verify it is byte-for-byte identical.
    with open(dest, "rb") as f:
        copied = f.read()
    if sha256_hex(copied) != sha256_hex(data):
        return fail("copied entry.png does not match the source image")
    chunk_list = ", ".join(
        "%s(%d)" % (name, size) for name, size in info["chunks"])
    print("wrote %s (%dx%d, %d bytes, sha256 %s)"
          % (dest, EXPECTED_W, EXPECTED_H, len(data), sha256_hex(data)))
    print("chunks: %s" % chunk_list)
    return 0


if __name__ == "__main__":
    sys.exit(main())
