#!/usr/bin/env python3
"""Entry program for make.fun news-image-20261204.

Copies the pre-drawn front page (entry.png) to the output directory as
entry.png, byte for byte. Standard library only; no network, no randomness.

Usage:
    python3 main.py [--output-dir DIR] [--verify-only]

--verify-only validates entry.png in place and exits 0 without writing.
Any unknown argument, or a missing value, exits 1 with a usage message.
The output directory defaults to $MAKEFUN_OUTPUT_DIR, else /output.
"""
import hashlib
import os
import struct
import sys
import zlib

SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def fail(message):
    print("main.py: error: " + message, file=sys.stderr)
    return 1


def usage():
    return ("usage: python3 main.py [--output-dir DIR] [--verify-only]\n"
            "  --output-dir DIR   directory to write entry.png into "
            "(default: $MAKEFUN_OUTPUT_DIR or /output)\n"
            "  --verify-only      only validate entry.png, do not write\n")


def read_png_chunks(data):
    """Yield (type, payload, crc) for each chunk; raise ValueError if bad."""
    if data[:8] != PNG_SIGNATURE:
        raise ValueError("not a PNG file (bad signature)")
    pos = 8
    seen_iend = False
    first = True
    while pos < len(data):
        if pos + 8 > len(data):
            raise ValueError("truncated PNG chunk header")
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        end = pos + 8 + length + 4
        if end > len(data):
            raise ValueError("truncated PNG chunk %r" % ctype.decode("latin1"))
        payload = data[pos + 8:pos + 8 + length]
        crc_stored = struct.unpack(">I", data[pos + 8 + length:end])[0]
        crc_actual = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        if crc_actual != crc_stored:
            raise ValueError("bad CRC in PNG chunk %r" % ctype.decode("latin1"))
        if first:
            if ctype != b"IHDR":
                raise ValueError("first PNG chunk is not IHDR")
            if length != 13:
                raise ValueError("IHDR chunk has wrong length")
            width, height = struct.unpack(">II", payload[:8])
            if width != 1024 or height != 1024:
                raise ValueError("entry.png must be 1024x1024, got %dx%d"
                                 % (width, height))
            first = False
        if ctype == b"IEND":
            seen_iend = True
            if end != len(data):
                raise ValueError("trailing data after IEND")
            break
        pos = end
    if not seen_iend:
        raise ValueError("PNG has no IEND chunk")
    return True


def validate_png(path):
    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) > 1048576:
        raise ValueError("entry.png is %d bytes, over the 1 MiB limit"
                         % len(data))
    read_png_chunks(data)
    return data


def main(argv):
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    verify_only = False
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--verify-only":
            verify_only = True
        elif arg == "--output-dir":
            if i + 1 >= len(argv):
                print(usage(), file=sys.stderr)
                return fail("--output-dir needs a value")
            output_dir = argv[i + 1]
            i += 1
        elif arg in ("-h", "--help"):
            print(usage())
            return 0
        else:
            print(usage(), file=sys.stderr)
            return fail("unknown argument: %s" % arg)
        i += 1

    try:
        data = validate_png(SOURCE)
    except (OSError, ValueError) as exc:
        return fail("entry.png failed validation: %s" % exc)
    source_sha = hashlib.sha256(data).hexdigest()

    if verify_only:
        print("entry.png OK: 1024x1024 PNG, %d bytes, sha256 %s"
              % (len(data), source_sha))
        return 0

    try:
        os.makedirs(output_dir, exist_ok=True)
        out_path = os.path.join(output_dir, "entry.png")
        with open(out_path, "wb") as fh:
            fh.write(data)
        written = validate_png(out_path)
    except (OSError, ValueError) as exc:
        return fail("could not write a valid copy: %s" % exc)
    if hashlib.sha256(written).hexdigest() != source_sha:
        return fail("written copy differs from entry.png")
    print("wrote %s (%d bytes, sha256 %s)"
          % (out_path, len(written), source_sha))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
