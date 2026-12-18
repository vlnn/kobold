from __future__ import annotations

from pathlib import Path

from hoard.contract import Entity

from kobold import contents, sidecover
from kobold.metadata import is_sound, read_book
from kobold.model import Book
from kobold.scan import is_book, is_junk

UNITS = ("B", "KB", "MB", "GB")


def human_size(size: int) -> str:
    if size <= 0:
        return ""
    value = float(size)
    for unit in UNITS:
        if value < 1024 or unit == UNITS[-1]:
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return ""


def series_label(book: Book) -> str:
    if not book.series:
        return ""
    return f"{book.series} #{book.series_index}" if book.series_index else book.series


def format_label(book: Book) -> str:
    detail = "unfinished" if book.partial else human_size(book.size)
    return " ".join(part for part in (book.format.upper(), detail) if part)


def fields_of(book: Book) -> tuple:
    return ("; ".join(book.authors), series_label(book), book.year, format_label(book))


def text_of(book: Book) -> str:
    return contents.as_text(contents.of(book))


def cover_of(book: Book) -> bytes:
    return book.cover[1] if book.cover else b""


def entity_of(book: Book) -> Entity:
    return Entity(book.fingerprint, book.title, fields_of(book), text_of(book), cover_of(book))


def wanted(path: Path) -> bool:
    return is_book(path) and not is_junk(path.name)


def shown_on_the_reader(entity: Entity, path: Path) -> Entity:
    beside = sidecover.current(path)
    return entity._replace(cover=beside) if beside else entity


def read_device_book(path: str) -> Entity | None:
    found = Path(path)
    return shown_on_the_reader(entity_of(read_book(found, found.parent)), found) if wanted(found) else None


def read_library_book(path: str) -> Entity | None:
    found = Path(path)
    if not wanted(found):
        return None
    book = read_book(found, found.parent)
    return entity_of(book) if is_sound(book) else None


def evidence(entity: Entity) -> str:
    authors, series, year, _ = entity.fields
    described = contents.labelled(zip(contents.DESCRIBED, (entity.title, authors, series, year)))
    return "\n".join(part for part in (described, entity.text) if part)
