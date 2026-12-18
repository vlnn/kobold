from __future__ import annotations

import struct

MIN_LONG_SIDE = 300
TALLNESS = 1.1
MIN_SHORT_SIDE = 120
SQUAT, LANKY = 1.0, 2.2
DRAWN = 0.02
JPEG_FRAMES = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
COVER_KINDS = ("jpg", "png")
TYPES = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}


def kind_of(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8"):
        return "jpg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    return "webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else ""


def media_type(data: bytes) -> str:
    return TYPES.get(kind_of(data), "")


def is_cover_kind(data: bytes) -> bool:
    return kind_of(data) in COVER_KINDS


def png_size(data: bytes) -> tuple:
    return struct.unpack(">II", data[16:24])


def gif_size(data: bytes) -> tuple:
    return struct.unpack("<HH", data[6:10])


def jpeg_size(data: bytes) -> tuple:
    at = 2
    while at + 9 < len(data):
        if data[at] != 0xFF:
            at += 1
            continue
        marker, at = data[at + 1], at + 2
        if marker == 0xFF or marker == 0x01 or 0xD0 <= marker <= 0xD9:
            continue
        (length,) = struct.unpack(">H", data[at : at + 2])
        if marker in JPEG_FRAMES:
            height, width = struct.unpack(">HH", data[at + 3 : at + 7])
            return width, height
        at += length
    raise ValueError("no frame in jpeg")


def webp_size(data: bytes) -> tuple:
    chunk = data[12:16]
    if chunk == b"VP8X":
        return 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little")
    if chunk == b"VP8L":
        bits = int.from_bytes(data[21:25], "little")
        return 1 + (bits & 0x3FFF), 1 + ((bits >> 14) & 0x3FFF)
    width, height = struct.unpack("<HH", data[26:30])
    return width & 0x3FFF, height & 0x3FFF


SIZES = {"png": png_size, "jpg": jpeg_size, "gif": gif_size, "webp": webp_size}


def size_of(data: bytes) -> tuple | None:
    try:
        width, height = SIZES[kind_of(data)](data)
    except (KeyError, ValueError, struct.error, IndexError):
        return None
    return (width, height) if width and height else None


def is_nearly_blank(data: bytes, size: tuple) -> bool:
    # a flat or empty picture compresses to almost nothing: far fewer bytes than a drawn cover of its size
    return len(data) < size[0] * size[1] * DRAWN


def is_worth_showing(data: bytes) -> bool:
    size = size_of(data)
    if size is None or not is_cover_kind(data) or min(size) < MIN_SHORT_SIDE or is_nearly_blank(data, size):
        return False
    return SQUAT <= size[1] / size[0] <= LANKY


def flaw_of(data: bytes) -> str:
    if not data:
        return "no cover"
    size = size_of(data)
    if size is None:
        return "not a picture"
    width, height = size
    if max(size) < MIN_LONG_SIDE:
        return f"small, {width}×{height}"
    return "" if height >= width * TALLNESS else f"not book-shaped, {width}×{height}"
