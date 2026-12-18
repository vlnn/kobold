from __future__ import annotations

from pathlib import Path

from kobold import pictures
from kobold.paths import sidecar_of

STEM = "cover"


def is_cover(path: Path) -> bool:
    return path.stem == STEM and path.is_file()


def held(book: Path) -> Path | None:
    # KOReader shows <sidecar>/cover.* as the book's cover, whatever the book's format
    try:
        return next((path for path in sorted(sidecar_of(book).iterdir()) if is_cover(path)), None)
    except OSError:
        return None


def current(book: Path) -> bytes:
    cover = held(book)
    return cover.read_bytes() if cover else b""


def clear(book: Path) -> None:
    while cover := held(book):
        cover.unlink()


def write(book: Path, image: bytes) -> Path:
    if not pictures.is_cover_kind(image):
        raise ValueError("not a jpeg or png picture")
    clear(book)
    sidecar_of(book).mkdir(exist_ok=True)
    target = sidecar_of(book) / f"{STEM}.{pictures.kind_of(image)}"
    target.write_bytes(image)
    return target
