from __future__ import annotations

import json
import re
from collections import defaultdict
from typing import NamedTuple

from kobold import index
from kobold.naming import author_folder
from kobold.places import LIBRARY, NOOK, VAULT
from kobold.shelf import normalize_title, series_key

NUMBERED = " #"
LEADING_NUMBER = re.compile(r"\d+(?:\.\d+)?")
AUTHORS_FIELD, SERIES_FIELD = 0, 1
SOURCES = (VAULT, LIBRARY)
# the index alone is asked, as for every keystroke: the device may be asleep, and whether it is there was noted by the last update
SIGHTED = """
SELECT e.id, e.title, e.fields_json, s.storage, s.locator, COALESCE(state.mounted, 1)
FROM entities e JOIN sightings s ON s.id = e.id LEFT JOIN storage_state state ON state.storage = s.storage
WHERE s.locator IS NOT NULL
"""


class Volume(NamedTuple):
    id: str
    title: str
    authors: str
    name: str
    index: str
    locators: dict

    @property
    def nook_path(self) -> str:
        return self.locators.get(NOOK, "")

    @property
    def can_come(self) -> bool:
        return not self.nook_path and any(place in self.locators for place in SOURCES)


def parts(label: str) -> tuple[str, str]:
    name, _, index = label.rpartition(NUMBERED)
    return (name, index) if name else (label, "")


def number(index: str) -> float | None:
    found = LEADING_NUMBER.match(index)
    return float(found.group()) if found else None


# a series is one writer's: Collected Works, or a publisher's series, names many unrelated books
def kin(authors: str, name: str) -> tuple:
    return (author_folder(authors).casefold(), series_key(name)) if series_key(name) else ()


def kin_of(volume: Volume) -> tuple:
    return kin(volume.authors, volume.name)


# two files of one book, an epub and an fb2 say, stand in one place of the series
def place_of(volume: Volume) -> tuple:
    at = number(volume.index)
    return (at is None, at or 0.0, "" if at is not None else normalize_title(volume.title))


def order(volume: Volume) -> tuple:
    return (*place_of(volume), volume.title)


def told_by(title: str, fields_json: str) -> tuple:
    fields = json.loads(fields_json)
    return (title, fields[AUTHORS_FIELD], *parts(fields[SERIES_FIELD]))


def volumes(ctx) -> list[Volume]:
    locators: dict = defaultdict(dict)
    told: dict = {}
    for book, title, fields_json, storage, locator, mounted in index.rows(ctx, SIGHTED):
        locators[book].update({storage: locator} if mounted or storage == NOOK else {})
        told[book] = told_by(title, fields_json)
    return [Volume(book, title, authors, name, at, locators[book]) for book, (title, authors, name, at) in told.items() if name]


def mates(shelf: list[Volume], authors: str, name: str) -> list[Volume]:
    wanted = kin(authors, name)
    return sorted((volume for volume in shelf if wanted and kin_of(volume) == wanted), key=order)


def with_its_series(ctx, book: str) -> tuple:
    shelf = volumes(ctx)
    own = next((volume for volume in shelf if volume.id == book), None)
    return own, (mates(shelf, own.authors, own.name) if own else [])


def lacking(series: list[Volume]) -> list[Volume]:
    held = {place_of(volume) for volume in series if volume.nook_path}
    coming = {place_of(volume): volume for volume in reversed(series) if volume.can_come}
    return [volume for place, volume in sorted(coming.items()) if place not in held]


# worth offering as a series only when it brings a book other than the one in hand
def to_bring(ctx, book: str) -> list[Volume]:
    coming = lacking(with_its_series(ctx, book)[1])
    return coming if any(volume.id != book for volume in coming) else []


def following(ctx, book: str) -> Volume | None:
    own, series = with_its_series(ctx, book)
    if own is None or number(own.index) is None:
        return None
    later = sorted({place_of(volume) for volume in series if place_of(volume) > place_of(own)})
    return next((volume for volume in lacking(series) if later and place_of(volume) == later[0]), None)
