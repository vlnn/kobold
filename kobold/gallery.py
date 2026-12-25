from __future__ import annotations

import shutil
import subprocess
import time
import zlib
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote_plus

from kobold import atlas, index, pages, ratings, rules, selection, series
from kobold.naming import author_folder
from kobold.pages import counted, text
from kobold.places import DEVICE, LIBRARY, NOOK, VAULT
from kobold.progress import Progress, Review, metadata_of, read_progress, read_review
from kobold.query import parsed

SHOW = "gallery"
FOLDER = "gallery"
PAGE = "index.html"
STYLE = "gallery.css"
SCRIPTS = ("gallery.js",)
PAGES = {SHOW: PAGE, atlas.SHOW: atlas.PAGE}
COVERS = "covers"
ICONS = "icons"
READ, READING = "read", "reading"
COMPLETE = "complete"
RECENT = 12
FAVOURITE = 5
STARS = 5
HUES = 360
FILED = "SELECT id, max(at) FROM journal WHERE verb = 'done' GROUP BY id"
SEARCHES = (("O", "Open Library", "https://openlibrary.org/search?q="), ("G", "Goodreads", "https://www.goodreads.com/search?q="))
MARKS = {READ: "✓", READING: "…"}


class Shown(NamedTuple):
    id: str
    title: str
    authors: str
    year: str = ""
    genre: str = ""
    state: str = ""
    cover: str = ""
    rating: int = 0
    note: str = ""
    read_at: float = 0.0
    place: str = ""
    progress: float = 0.0
    opened_at: float = 0.0
    number: float = 0.0


class Kept(NamedTuple):
    progress: Progress
    review: Review
    at: float


NOTHING_KEPT = Kept(Progress(None, ""), Review(0, ""), 0.0)


def filed_at(ctx) -> dict:
    return dict(index.rows(ctx, FILED))


def device_paths(found) -> list:
    return [Path(s.locator) for s in found.sightings if s.storage in DEVICE and s.reachable and s.locator]


def kept_beside(book: Path) -> Kept | None:
    try:
        metadata = metadata_of(book)
        lua = metadata.read_text(encoding="utf-8")
        return Kept(read_progress(lua), read_review(lua), metadata.stat().st_mtime)
    except (OSError, UnicodeDecodeError):
        return None


# what KOReader wrote beside the book, wherever on the device the book now lies
def kept_by_koreader(found) -> Kept:
    return next((kept for path in device_paths(found) if (kept := kept_beside(path))), NOTHING_KEPT)


def state_of(found, kept: Kept, filed: dict) -> str:
    if found.entity.id in filed or kept.progress.status == COMPLETE:
        return READ
    return READING if found.on(NOOK) else ""


def read_when(found, kept: Kept, filed: dict) -> float:
    return filed.get(found.entity.id) or (kept.at if kept.progress.status == COMPLETE else 0.0)


def icon_folder(ctx) -> Path:
    return Path(ctx.cache) / ICONS


def book_of(icon: Path) -> str:
    return icon.name.partition(".")[0]


# every icon by its book, the folder read once; of two pictures of one book the first by name
def icons_in(ctx) -> dict:
    return {book_of(icon): icon for icon in sorted(icon_folder(ctx).glob("*.*"), reverse=True)}


def cover_of(book: str, icons: dict) -> str:
    return f"{COVERS}/{icons[book].name}" if book in icons else ""


# the nearest to the reader of the places a book is in
def place_of(found) -> str:
    return next((place for place in (NOOK, VAULT) if found.on(place)), LIBRARY)


def number_in_series(label: str) -> float:
    return series.number(series.parts(label)[1]) or 0.0


def shown_of(found, filed: dict, icons: dict, starred: dict, ctx) -> Shown:
    authors, in_series, year, _ = found.entity.fields
    kept = kept_by_koreader(found)
    return Shown(
        id=found.entity.id,
        title=found.entity.title,
        authors=authors,
        year=year,
        genre=rules.shelf_of(found, ctx),
        state=state_of(found, kept, filed),
        cover=cover_of(found.entity.id, icons),
        rating=starred.get(found.entity.id) or kept.review.rating,
        note=kept.review.note,
        read_at=read_when(found, kept, filed),
        place=place_of(found),
        progress=kept.progress.percent or 0.0,
        opened_at=kept.at,
        number=number_in_series(in_series),
    )


def books(ctx) -> list:
    filed, icons, starred = filed_at(ctx), icons_in(ctx), ratings.own(ctx)
    return [shown_of(found, filed, icons, starred, ctx) for found in selection.gathered(parsed(""), ctx)]


def recently_read(shown: list) -> list:
    read = [book for book in shown if book.state == READ and book.read_at]
    return sorted(read, key=lambda book: book.read_at, reverse=True)[:RECENT]


def favourites(shown: list) -> list:
    return sorted((book for book in shown if book.rating >= FAVOURITE), key=lambda book: book.read_at)


# as on a shelf: by the writer's surname, then by title; what names no writer stands at the end
def shelf_order(book: Shown) -> tuple:
    return not book.authors, author_folder(book.authors).casefold(), book.title.casefold()


def library(shown: list) -> list:
    return sorted(shown, key=shelf_order)


def stars(rating: int) -> str:
    return "★" * rating + "☆" * (STARS - rating) if rating else ""


def review_of(book: Shown) -> str:
    said = " ".join(part for part in (stars(book.rating), book.note) if part)
    return f'<p class="note">{text(said)}</p>' if said else ""


def searched(book: Shown) -> str:
    asked = quote_plus(" ".join(part for part in (book.title, book.authors) if part))
    return "".join(
        f'<a href="{text(url + asked)}" title="{name}" target="_blank" rel="noopener">{letter}</a>' for letter, name, url in SEARCHES
    )


def hue_of(book: Shown) -> int:
    return zlib.crc32(book.title.encode()) % HUES


def drawn(book: Shown) -> str:
    return f'<div class="drawn" style="--hue: {hue_of(book)}"><b>{text(book.title)}</b><i>{text(book.authors)}</i></div>'


def picture(book: Shown) -> str:
    return f'<img src="{text(book.cover)}" alt="{text(book.title)}" loading="lazy">' if book.cover else drawn(book)


def words_of(book: Shown) -> str:
    return " ".join(part for part in (book.title, book.authors, book.year, book.genre) if part).lower()


def classes_of(book: Shown) -> str:
    return " ".join(part for part in ("book", book.state, "reviewed" if book.note else "") if part)


def facts_of(book: Shown) -> str:
    return " · ".join(part for part in (book.authors, book.year, book.genre) if part)


def about(book: Shown) -> str:
    return f'<div class="about"><strong>{text(book.title)}</strong>{text(facts_of(book))}{review_of(book)}<br>{searched(book)}</div>'


def tile(book: Shown) -> str:
    return f'<li class="{classes_of(book)}" data-find="{text(words_of(book))}" tabindex="0">{picture(book)}{about(book)}</li>'


def section(name: str, heading: str, shown: list, strip: bool = False) -> str:
    if not shown:
        return ""
    tiles = "\n".join(tile(book) for book in shown)
    kind = ' class="strip"' if strip else ""
    return f'<section id="{name}"><h2>{heading}</h2><ul{kind}>\n{tiles}\n</ul></section>'


def summed(shown: list) -> str:
    read = sum(1 for book in shown if book.state == READ)
    reading = sum(1 for book in shown if book.state == READING)
    return " · ".join([counted(len(shown), "book"), f"{read} read", f"{reading} being read"])


def legend() -> str:
    marks = "".join(f"<b>{mark}</b> {state}" for state, mark in ((READ, MARKS[READ]), ("being read", MARKS[READING])))
    return f'<span class="legend">{marks}<b>●</b> review on hover</span>'


def head_of(shown: list) -> str:
    find = '<input id="find" type="search" placeholder="Filter the library" autocomplete="off">'
    return f"<header>{pages.nav(PAGE)}<small>{summed(shown)}</small>{find}{legend()}</header>"


def body_of(shown: list, now: float) -> str:
    sections = (
        section("recent", "Recently read", recently_read(shown), strip=True),
        section("favourites", "Five stars, in the order I read them", favourites(shown)),
        section("library", "Library", library(shown)),
    )
    return f"{head_of(shown)}\n{''.join(sections)}\n<footer>Made by kobold on {pages.made_on(now)}</footer>"


def page(shown: list, now: float) -> str:
    return pages.document("Library", STYLE, body_of(shown, now), SCRIPTS)


def folder_of(ctx) -> Path:
    return Path(ctx.data) / FOLDER


def with_covers(shown: list, folder: Path, ctx) -> None:
    shutil.rmtree(folder / COVERS, ignore_errors=True)
    (folder / COVERS).mkdir(parents=True)
    for book in shown:
        if book.cover:
            shutil.copyfile(icon_folder(ctx) / Path(book.cover).name, folder / book.cover)


def pages_of(shown: list, ctx, now: float) -> dict:
    return {PAGE: page(shown, now), atlas.PAGE: atlas.page_of(shown, ctx, now)}


# the gallery and the atlas are two pages of one folder, written together so that each can lead to the other
def written(ctx, now: float | None = None) -> Path | None:
    shown = books(ctx)
    if not shown:
        return None
    folder = folder_of(ctx)
    with_covers(shown, folder, ctx)
    for name, content in pages_of(shown, ctx, time.time() if now is None else now).items():
        (folder / name).write_text(content, encoding="utf-8")
    return folder / PAGE


def show(ctx, which: str = SHOW) -> str | None:
    made = written(ctx)
    if not made:
        return None
    asked = made.with_name(PAGES[which])
    subprocess.Popen(["open", str(asked)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return str(asked)
