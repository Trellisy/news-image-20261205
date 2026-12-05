#!/usr/bin/env python3
"""Ship the finished one-day world overview for Saturday 5 December 2026.

The artwork itself lives beside this file as entry.png: a single
1024x1024 picture that gathers the day's reporting from around the
planet -- an F-16 down near Hormuz with its pilot rescued, a new White
House press secretary, militants seizing hostages at the Reko Diq
mine, Gambia voting, a deadly tunnel fire in Fujian, a recount
confirming Labour in New Zealand, missiles over Kyiv, an Ebola
outbreak past 12,500 cases, a 253-page House transcript, an exile
returning to Caracas, Houthi fire over Riyadh, a rising toll in
Papua, and a claim from the Reagan Forum. Thirty-nine stories from
eleven regions sit alongside thirteen hand-drawn scene cards, a
pinned world map, an hour-by-hour timeline, a strip of the day's big
numbers, two dozen further one-line items, a note on how firm each
report is, and a bar that names the previous day's stories
deliberately left out.

This program does not draw anything. The picture was already drawn,
checked by eye, and frozen; this file only carries it to the place
the grader looks, /output/entry.png (or wherever the
MAKEFUN_OUTPUT_DIR variable points), and proves the copy arrived
intact. Nothing here reaches the network, nothing depends on a
third-party package, and the same input always yields the same
output bytes.

Round 3 (2026-12-05): rounds 1 and 2 both died on the grader with
exit code 1 because the old program imported Pillow to draw the
picture at grade time -- but the grader's container is standard
library only (competition.yaml: "nothing is installed before it
runs"), so `from PIL import ...` raised ModuleNotFoundError before
any drawing happened. The font changes in round 2 were beside the
point. The fix is the pattern the 12/03 and 12/04 entries already
proved: draw offline, ship the frozen PNG in the repository, and
let this script only copy it out with the standard library.
"""

from __future__ import annotations

import os
import struct
import sys
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

# The picture this entry is judged on, kept next to this script.
SOURCE_NAME = "entry.png"

# SHA-256 of the frozen picture (the round 2 render, checked by eye
# at 1024px). If the file in the repository is ever swapped, this
# check catches it before a wrong picture is shipped.
EXPECTED_SHA256 = (
    "61b31a68faf49eb54e233bd8e289e96217658d9d797c8c05a616eb4bb921090e"
)

# Caps from the competition rules: one mebibyte, and no side longer
# than a thousand and twenty-four pixels.
MAX_FILE_BYTES = 1_048_576
MAX_SIDE_PIXELS = 1024

# The eight bytes every PNG file starts with.
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def picture_path() -> Path:
    """Where the frozen picture lives in this repository."""
    return Path(__file__).resolve().parent / SOURCE_NAME


def png_dimensions(path: Path) -> tuple[int, int]:
    """Pull width and height out of the PNG's IHDR chunk.

    The first eight bytes are the signature, the next four give the
    IHDR length, the next four spell IHDR, and then come width and
    height as two big-endian unsigned words.
    """
    with path.open("rb") as handle:
        header = handle.read(24)
    if header[:8] != PNG_MAGIC:
        raise ValueError(f"{path.name} does not start with a PNG signature")
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def fingerprint(path: Path) -> str:
    """The SHA-256 hex digest of a file, read in modest chunks."""
    digest = sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1 << 16)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def rule_warnings(path: Path) -> list[str]:
    """Flag any breach of the picture caps; a breach only warns.

    A warning never stops the run: the grader applies the caps
    itself, and this check is here so a too-large picture is
    noticed in the log instead of slipping through silently.
    """
    problems: list[str] = []
    nbytes = path.stat().st_size
    if nbytes > MAX_FILE_BYTES:
        problems.append(
            f"picture over cap: {nbytes:,} bytes, limit {MAX_FILE_BYTES:,}"
        )
    width, height = png_dimensions(path)
    if width > MAX_SIDE_PIXELS or height > MAX_SIDE_PIXELS:
        problems.append(
            f"picture over size: {width}x{height}, "
            f"limit {MAX_SIDE_PIXELS}x{MAX_SIDE_PIXELS}"
        )
    return problems


def output_directory() -> Path:
    """The folder the picture goes to, overridable for local runs."""
    return Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))


def deliver() -> int:
    """Copy the picture out and confirm the copy byte for byte.

    The copy is a plain file copy, so running this twice -- as the
    grader does -- writes identical bytes both times.
    """
    source = picture_path()
    for problem in rule_warnings(source):
        print(problem, file=sys.stderr)

    source_hash = fingerprint(source)
    if source_hash != EXPECTED_SHA256:
        print(
            f"source picture hash mismatch: got {source_hash}, "
            f"expected {EXPECTED_SHA256}",
            file=sys.stderr,
        )
        return 1

    destination_dir = output_directory()
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / SOURCE_NAME
    copyfile(source, destination)
    os.chmod(destination, 0o644)

    copy_hash = fingerprint(destination)
    if source_hash != copy_hash:
        print("copy mismatch: output differs from source", file=sys.stderr)
        return 1

    size = destination.stat().st_size
    print(f"wrote {destination} ({size} bytes, sha256 {copy_hash[:16]}...)")
    return 0


def main() -> int:
    return deliver()


if __name__ == "__main__":
    sys.exit(main())
