from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path

from hoard.alfred.settings import is_on
from hoard.contract import Change

from kobold import index
from kobold.paths import relative_path
from kobold.places import DEVICE
from kobold.progress import SUMMARY, metadata_of, read_review, values_blanked
from kobold.roots import device_root

RATE = "rate"
VIEW = "rate"
RATED = "rated"
MOST = 5
FILE = "ratings.json"
PICKED = "rating.pick"
ON_DONE = "KOBOLD_RATE_ON_DONE"
AFTER_FINISH = "finished"
FINISHED = "finished"
ASKED = "how was it?"
LABEL = "Rate…"
NO_RATING = "no rating"
SAID = "{} · {}"
FILED = "SELECT 1 FROM journal WHERE verb = 'done' AND id = ? LIMIT 1"
RATING_LINE = re.compile(r'[ \t]*\[?"?rating"?\]?\s*=\s*\d+\s*,?[ \t]*\n?')
OPENING = re.compile(r"return\s*\{")
IN_SUMMARY = '\n        ["rating"] = {},'
AS_SUMMARY = '\n    ["summary"] = {{\n        ["rating"] = {},\n    }},'


def stars(given: int) -> str:
    return "★" * given + "☆" * (MOST - given) if given else ""


def said(message: str, given: int) -> str:
    return SAID.format(message, stars(given) or NO_RATING)


def file_in(ctx) -> Path:
    return Path(ctx.data) / FILE


# read again only when the file has changed: a list asks for every row
@lru_cache(maxsize=4)
def as_written(path: str, changed_at: int) -> dict:
    try:
        with open(path, encoding="utf-8") as kept:
            return {book: int(given) for book, given in json.load(kept).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def changed_at(path: Path) -> int:
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return 0


# kobold's own record of the stars: the one that counts, whatever the reader has
def own(ctx) -> dict:
    changed = changed_at(file_in(ctx))
    return dict(as_written(str(file_in(ctx)), changed)) if changed else {}


def of(book: str, ctx) -> int:
    return own(ctx).get(book, 0)


def keep(given: dict, ctx) -> None:
    file_in(ctx).parent.mkdir(parents=True, exist_ok=True)
    file_in(ctx).write_text(json.dumps({book: stars_ for book, stars_ in given.items() if stars_}, indent=1), encoding="utf-8")


def pick_file(ctx) -> Path:
    return Path(ctx.data) / PICKED


# the picker says how many, the verb that follows reads it: a verb is given books only
def pick(given: int, ctx) -> None:
    pick_file(ctx).parent.mkdir(parents=True, exist_ok=True)
    pick_file(ctx).write_text(str(given), encoding="utf-8")


def picked(ctx) -> int:
    try:
        return max(0, min(MOST, int(pick_file(ctx).read_text(encoding="utf-8"))))
    except (OSError, ValueError):
        return 0


def with_summary(lua: str, given: int) -> str:
    opening = OPENING.search(lua)
    return lua[: opening.end()] + AS_SUMMARY.format(given) + lua[opening.end() :] if opening else lua


def rated_in(inside: str, given: int) -> str:
    there = RATING_LINE.search(values_blanked(inside))
    without = inside[: there.start()] + inside[there.end() :] if there else inside
    return IN_SUMMARY.format(given) + without if given else without


# the stars as KOReader's book status page keeps them, in the summary of the sidecar; the rest of the file is left as it is
def with_rating(lua: str, given: int) -> str:
    if read_review(lua).rating == given:
        return lua
    summary = SUMMARY.search(lua)
    if not summary:
        return with_summary(lua, given)
    start, end = summary.span(1)
    return lua[:start] + rated_in(lua[start:end], given) + lua[end:]


def sidecars(found) -> list:
    books = [Path(s.locator) for s in found.sightings if s.storage in DEVICE and s.reachable and s.locator]
    return [metadata_of(book) for book in books if metadata_of(book).is_file()]


def read(sidecar: Path) -> str:
    try:
        return sidecar.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def on_reader(found) -> int:
    return next((given for sidecar in sidecars(found) if (given := read_review(read(sidecar)).rating)), 0)


# into the sidecar only where the reader made one: what it had is returned, for undo
def copied_beside(sidecar: Path, given: int) -> int | None:
    lua = read(sidecar)
    written = with_rating(lua, given)
    if not lua or written == lua:
        return None
    sidecar.write_text(written, encoding="utf-8")
    return read_review(lua).rating


def beside(found, given: int, ctx) -> dict:
    had = {sidecar: copied_beside(sidecar, given) for sidecar in sidecars(found)}
    root = Path(device_root(ctx)) if had else None
    return {relative_path(sidecar, root): before for sidecar, before in had.items() if before is not None}


def rated(found, given: int, kept: dict, ctx) -> list:
    book, before = found.entity.id, kept.get(found.entity.id, 0)
    copied = beside(found, given, ctx)
    if before == given and not copied:
        return []
    kept[book] = given
    return [Change(book, RATED, {"own": before, "beside": copied}, {"own": given})]


# the stars were picked just before
def rate(founds, ctx) -> list:
    given, kept = picked(ctx), own(ctx)
    changes = [change for found in founds for change in rated(found, given, kept, ctx)]
    keep(kept, ctx)
    return changes


def unrated(change: Change, kept: dict, ctx) -> None:
    kept[change.id] = change.before["own"]
    for rel_path, before in change.before["beside"].items():
        sidecar = Path(device_root(ctx)) / rel_path
        if sidecar.is_file():
            sidecar.write_text(with_rating(read(sidecar), before), encoding="utf-8")


def undo(changes, ctx) -> None:
    kept = own(ctx)
    for change in reversed(list(changes)):
        unrated(change, kept, ctx)
    keep(kept, ctx)


def was_filed(book: str, ctx) -> bool:
    return bool(index.rows(ctx, FILED, (book,)))


# only a book that was read is rated: one filed with Finish, one the reader calls finished, or one that has its stars already
def is_read(found, reading: str, ctx) -> bool:
    return reading == FINISHED or bool(of(found.entity.id, ctx)) or was_filed(found.entity.id, ctx)


def asks_on_done(ctx) -> bool:
    return is_on(ctx.setting(ON_DONE, "1"))


def view_for(book: str, after_finish: bool = False) -> str:
    return f"{VIEW} #{book} {AFTER_FINISH}" if after_finish else f"{VIEW} #{book}"


def is_view(view: str) -> bool:
    return view.split()[:1] == [VIEW]


def is_after_finish(view: str) -> bool:
    return view.split()[2:3] == [AFTER_FINISH]
