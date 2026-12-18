from __future__ import annotations

from pathlib import Path

from kobold.paths import sidecar_of
from kobold.places import NOOK

SHELF = "kobold"
MARK = "connected.txt"
IN_USE = "✓ dictionary in use on the reader"
WAITING = "○ dictionary made · open the book on the reader to connect it"
MISSING = "– no dictionary"


def shelf_of(book: Path) -> Path:
    return sidecar_of(book) / SHELF


def is_made(book: Path) -> bool:
    return any(shelf_of(book).glob("*.ifo"))


def is_connected(book: Path) -> bool:
    return (shelf_of(book) / MARK).is_file()


def note_at(book: Path) -> str:
    if not is_made(book):
        return MISSING
    return IN_USE if is_connected(book) else WAITING


def note(found) -> str:
    locator = found.locator_in(NOOK)
    return note_at(Path(locator)) if locator else ""
