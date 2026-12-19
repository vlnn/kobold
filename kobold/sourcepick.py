from __future__ import annotations

from pathlib import Path

from hoard.items import Head

from kobold import booktext, companion, explain
from kobold.metadata import read_book

BUILD = "build"
ON, OFF = "✓", "○"
NOTHING = Head(
    "none",
    "No sources found",
    "Wikidata has no work of this title · a glossary or dictionary named after the book, in the companions folder, would be one",
)


def read_from(locator: str | None) -> tuple:
    # a wiki is guessed from the series and proved by the names in the text, so the file is read
    try:
        path = Path(locator)
        told = read_book(path, path.parent)
        return told.language, booktext.text_of(path), told.series
    except Exception:  # an unreadable or absent book still has its other sources
        return "", "", ""


def offered(book: str, title: str, authors: str, locator: str | None, ctx) -> list:
    kept = explain.sources_kept(ctx, book)
    told = ("", "", "") if kept else read_from(locator)
    return explain.sources_for(ctx, companion.Reading(book, title, authors, *told))


def counted(source: companion.Source, found: dict) -> str:
    return f"{companion.counted(found[source.key])} found in the book" if source.key in found else ""


def source_row(source: companion.Source, choices: dict, found: dict) -> Head:
    mark = ON if companion.is_on(source, choices) else OFF
    return Head(source.key, f"{mark} {source.title}", " · ".join(filter(None, (counted(source, found), source.note))))


def build_row(sources: list, choices: dict) -> Head:
    on = sum(companion.is_on(source, choices) for source in sources)
    return Head(BUILD, "Make the dictionary", f"from the {on} of {len(sources)} sources switched on")


def rows(book: str, title: str, authors: str, locator: str | None, ctx) -> tuple:
    sources = offered(book, title, authors, locator, ctx)
    if not sources:
        return (NOTHING,)
    choices, found = explain.choices_of(ctx, book), explain.found_last(ctx, book)
    return (build_row(sources, choices), *(source_row(source, choices, found) for source in sources))


def switched(book: str, key: str, title: str, authors: str, locator: str | None, ctx) -> str:
    source = next((each for each in offered(book, title, authors, locator, ctx) if each.key == key), None)
    if source is None:
        return ""
    return f"{'On' if explain.switched(ctx, book, source) else 'Off'}: {source.title}"
