"""Films as animated PNG: any browser plays them, and writing one needs no other program."""

import struct
import zlib
from collections.abc import Iterable
from pathlib import Path


def _chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def write_film(file: Path, frames: Iterable[bytes], width: int, height: int, per_second: int) -> None:
    """Write frames of red, green and blue bytes, row by row from the top; it plays again and again."""
    body = b""
    count = number = 0
    for frame in frames:
        rows = b"".join(b"\0" + frame[at : at + 3 * width] for at in range(0, len(frame), 3 * width))
        if len(frame) != 3 * width * height:
            raise ValueError("A frame has another size than the film.")
        body += _chunk(b"fcTL", struct.pack(">IIIIIHHBB", number, width, height, 0, 0, 1, per_second, 0, 0))
        number += 1
        packed = zlib.compress(rows, 9)
        if count == 0:
            body += _chunk(b"IDAT", packed)
        else:
            body += _chunk(b"fdAT", struct.pack(">I", number) + packed)
            number += 1
        count += 1
    if count == 0:
        raise ValueError("A film has at least one frame.")
    head = _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    file.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + head
        + _chunk(b"acTL", struct.pack(">II", count, 0))
        + body
        + _chunk(b"IEND", b"")
    )
