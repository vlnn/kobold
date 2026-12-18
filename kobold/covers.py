from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path

from hoard.contract import Change

from kobold import coverfile, coverlookup, pictures
from kobold.paths import relative_path
from kobold.places import coverable, device_sightings
from kobold.roots import device_root

COVER = "cover"
KEPT = "cover-undo"
PICKS = "coverpick"
PICKED = "picked"
ICONS = "icons"
MOST_KEPT = 60


def lookups_for(ctx) -> coverlookup.Lookups:
    return coverlookup.Lookups()


def picks_of(book: str, ctx) -> Path:
    return Path(ctx.cache) / PICKS / book


def pick(book: str, picture: str, ctx) -> None:
    folder = picks_of(book, ctx)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / PICKED).write_text(picture, encoding="utf-8")


def picked(book: str, ctx) -> bytes:
    try:
        return Path((picks_of(book, ctx) / PICKED).read_text(encoding="utf-8")).read_bytes()
    except OSError:
        return b""


def forget_picks(book: str, ctx) -> None:
    shutil.rmtree(picks_of(book, ctx), ignore_errors=True)


def fitting(candidates: list, title: str, authors: str) -> list:
    return [candidate for candidate in candidates if coverlookup.is_same_book(candidate, title, authors)]


def good(pictures_found) -> bytes:
    return next((picture for picture in pictures_found if not pictures.flaw_of(picture)), b"")


def looked_up(title: str, authors: str, look: coverlookup.Lookups) -> bytes:
    try:
        return good(look.picture(candidate.url) for candidate in fitting(look.search(title, authors), title, authors))
    except (OSError, ValueError) as error:
        print(f"cover: {title}: {error!r}", file=sys.stderr)
        return b""


def copies(found) -> list:
    paths = (Path(sighting.locator) for sighting in device_sightings(found))
    return [path for path in paths if coverfile.takes_a_cover(path) and path.is_file()]


def is_poor(path: Path) -> bool:
    return bool(pictures.flaw_of(coverfile.current(path)))


def kept_folder(ctx) -> Path:
    return Path(ctx.data) / KEPT


def thinned(folder: Path, most: int = MOST_KEPT) -> None:
    by_age = sorted(folder.iterdir(), key=lambda kept: kept.stat().st_mtime, reverse=True)
    for old in by_age[most:]:
        old.unlink()


def kept(path: Path, book: str, ctx) -> str:
    folder = kept_folder(ctx)
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{book}-{time.time_ns()}{path.suffix}"
    shutil.copyfile(path, folder / name)
    thinned(folder)
    return name


def given(path: Path, picture: bytes, book: str, root: Path, ctx) -> list:
    if coverfile.current(path) == picture:
        return []
    name = kept(path, book, ctx)
    try:
        coverfile.write_cover(path, picture)
    except (OSError, ValueError) as error:
        print(f"cover: {path.name}: {error!r}", file=sys.stderr)
        (kept_folder(ctx) / name).unlink()
        return []
    return [Change(book, COVER, [relative_path(path, root), name], [relative_path(path, root), None])]


def forget_thumbnail(book: str, ctx) -> None:
    # hoard writes a book's thumbnail once and would go on showing the old cover
    for shown in (Path(ctx.cache) / ICONS).glob(f"{book}.*"):
        shown.unlink()


def covered(found, ctx, root: Path, look: coverlookup.Lookups) -> list:
    book, paths = found.entity.id, copies(found)
    chosen = picked(book, ctx)
    wanting = paths if chosen else [path for path in paths if is_poor(path)]
    picture = chosen or (looked_up(found.entity.title, found.entity.fields[0], look) if wanting else b"")
    if not picture:
        return []
    forget_picks(book, ctx)
    forget_thumbnail(book, ctx)
    return [change for path in wanting for change in given(path, picture, book, root, ctx)]


def cover(founds, ctx) -> list:
    root, look = Path(device_root(ctx)), lookups_for(ctx)
    return [change for found in founds if coverable(found) for change in covered(found, ctx, root, look)]


def uncover(change: Change, root: Path, ctx) -> None:
    rel_path, name = change.before
    saved = kept_folder(ctx) / name
    if saved.is_file() and (root / rel_path).is_file():
        os.replace(saved, root / rel_path)
        forget_thumbnail(change.id, ctx)


def undo(changes, ctx) -> None:
    root = Path(device_root(ctx))
    for change in reversed(list(changes)):
        uncover(change, root, ctx)
