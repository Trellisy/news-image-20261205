#!/usr/bin/env python3
"""Carry the finished 5 December news picture to the grader.

The grading container runs Python with the standard library only
(competition.yaml: "nothing is installed before it runs"), so there
is no Pillow here and nothing can be drawn at grade time. The
picture was drawn, inspected and frozen beforehand and ships in
this repository as entry.png; this script only moves it into the
directory the grader reads (MAKEFUN_OUTPUT_DIR, normally /output),
sets the copy world-readable, and proves with SHA-256 that the
copy is byte-identical to the frozen original. No network, no
third-party code, and the same input always yields the same bytes.
"""

import os
import struct
import sys
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

IMAGE_NAME = "entry.png"

# SHA-256 of the frozen picture (the round 2 render, inspected at
# 1024px). If the repository file is ever replaced without this
# value being updated with it, the run refuses to ship it.
WANT_SHA256 = "61b31a68faf49eb54e233bd8e289e96217658d9d797c8c05a616eb4bb921090e"

# Competition caps: the picture must fit in one mebibyte, and no
# side may be longer than 1024 pixels.
BYTE_CAP = 1_048_576
EDGE_CAP = 1024

# The eight bytes that open every PNG file.
PNG_HEAD = b"\x89PNG\r\n\x1a\n"


def frozen_picture() -> Path:
    """The picture file sitting beside this script."""
    return Path(__file__).resolve().parent / IMAGE_NAME


def png_size(path: Path) -> tuple[int, int]:
    """Read width and height out of the PNG IHDR chunk.

    The layout is 8 signature bytes, 4 bytes of IHDR length, the
    four letters IHDR, then width and height as big-endian
    unsigned 32-bit words.
    """
    with path.open("rb") as stream:
        head = stream.read(24)
    if head[:8] != PNG_HEAD:
        raise ValueError(f"{path.name} is not a PNG file")
    width, height = struct.unpack(">II", head[16:24])
    return width, height


def digest(path: Path) -> str:
    """SHA-256 hex digest of a file, streamed in 64 KiB blocks."""
    hasher = sha256()
    with path.open("rb") as stream:
        while True:
            block = stream.read(1 << 16)
            if not block:
                break
            hasher.update(block)
    return hasher.hexdigest()


def limit_notes(path: Path) -> list[str]:
    """Notes for any picture that breaks the competition caps.

    Notes never stop the run: the grader enforces the caps
    itself, and these lines exist so an oversize picture shows
    up in the log instead of passing quietly.
    """
    notes: list[str] = []
    size = path.stat().st_size
    if size > BYTE_CAP:
        notes.append(f"picture over byte cap: {size:,} bytes, cap {BYTE_CAP:,}")
    width, height = png_size(path)
    if width > EDGE_CAP or height > EDGE_CAP:
        notes.append(
            f"picture over edge cap: {width}x{height}, cap {EDGE_CAP}x{EDGE_CAP}"
        )
    return notes


def destination_folder() -> Path:
    """Where the picture is delivered; settable for local runs."""
    return Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))


def ship() -> int:
    """Copy the frozen picture out and prove the copy is exact.

    A plain file copy, so running this twice -- as the grader
    does -- leaves identical bytes both times.
    """
    source = frozen_picture()
    for note in limit_notes(source):
        print(note, file=sys.stderr)

    source_sum = digest(source)
    if source_sum != WANT_SHA256:
        print(
            f"source hash mismatch: found {source_sum}, want {WANT_SHA256}",
            file=sys.stderr,
        )
        return 1

    folder = destination_folder()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / IMAGE_NAME
    copyfile(source, target)
    os.chmod(target, 0o644)

    target_sum = digest(target)
    if target_sum != source_sum:
        print("copy mismatch: delivered file differs from source", file=sys.stderr)
        return 1

    size = target.stat().st_size
    print(f"delivered {target} ({size} bytes, sha256 {target_sum[:16]}...)")
    return 0


def main() -> int:
    return ship()


if __name__ == "__main__":
    sys.exit(main())
