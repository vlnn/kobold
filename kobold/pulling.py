from __future__ import annotations

import filecmp
import json
import os
import shutil
import sys
from collections.abc import Iterator
from itertools import takewhile
from pathlib import Path
from typing import NamedTuple

from hoard.alfred.settings import is_on
from hoard.contract import Change

from kobold.naming import author_folder, canonical_name, fat_safe, known_authors
from kobold.paths import SIDECAR_SUFFIX
from kobold.places import LIBRARY, VAULT, is_unfinished
from kobold.reading import read_library_book, wanted
from kobold.roots import INBOXES_SETTING, SOURCES_SETTING, device_root, inboxes_of, is_inside
from kobold.vault import vault_folders
from kobold.verbs import book_row, reachable

PULLED, SPARED, KEPT = "pull", "spare", "keep"
KEEP_VAULT = "KOBOLD_KEEP_VAULT"
HELD = "held-back.json"
AUTHORS = "authors"
SEVERAL = "; "
FINDER_NOTES = ".DS_Store"


class Shelf(NamedTuple):
    home: str
    shelved: dict
    known: dict
    authors: frozenset


def trash_folder() -> str:
    return os.path.expanduser("~/.Trash")


def numbered(path: str, number: int) -> str:
    stem, extension = os.path.splitext(path)
    return path if number == 1 else f"{stem} ({number}){extension}"


def taken(path: str) -> list:
    names = (numbered(path, number) for number in range(1, 10_000))
    return list(takewhile(os.path.lexists, names))


def is_the_same_file(one: str, other: str) -> bool:
    return os.path.isfile(other) and filecmp.cmp(one, other, shallow=False)


def is_copied_already(source: str, target: str) -> bool:
    return any(is_the_same_file(source, standing) for standing in taken(target))


def free(path: str) -> str:
    return next(candidate for candidate in (numbered(path, number) for number in range(1, 10_000)) if not os.path.lexists(candidate))


def moved(source: str, target: str) -> str:
    landing = free(target)
    os.makedirs(os.path.dirname(landing), exist_ok=True)
    shutil.move(source, landing)
    return landing


def copied(source: str, target: str) -> str:
    landing = free(target)
    os.makedirs(os.path.dirname(landing), exist_ok=True)
    shutil.copy2(source, landing)
    return landing


def is_emptied(folder: str) -> bool:
    return os.path.isdir(folder) and not [name for name in os.listdir(folder) if name != FINDER_NOTES]


def pruned(folder: str, root: str) -> None:
    while folder != root and is_inside(folder, root) and is_emptied(folder):
        shutil.rmtree(folder)
        folder = os.path.dirname(folder)


def held_path(ctx) -> str:
    return os.path.join(ctx.data, HELD)


def held_back(ctx) -> set:
    try:
        with open(held_path(ctx), encoding="utf-8") as handle:
            return set(json.load(handle))
    except (OSError, ValueError, TypeError):
        return set()


def hold_back(paths: set, ctx) -> None:
    with open(held_path(ctx), "w", encoding="utf-8") as handle:
        json.dump(sorted(paths), handle, ensure_ascii=False)


def is_away(path: str, places: list) -> bool:
    return any(is_inside(path, place) and not os.path.isdir(place) for place in places)


def still_held(ctx, places: list) -> set:
    held = held_back(ctx)
    waiting = {path for path in held if os.path.lexists(path) or is_away(path, places)}
    if waiting != held:
        hold_back(waiting, ctx)
    return waiting


def library_sightings(found) -> list:
    return [sighting for sighting in found.sightings if sighting.storage == LIBRARY and sighting.locator]


def is_shelved(locator: str, home: str, feeding: list) -> bool:
    return is_inside(locator, home) and not any(is_inside(locator, inbox) for inbox in feeding)


def shelved_in(founds, home: str, feeding: list) -> dict:
    return {found.entity.id: s.locator for found in founds for s in library_sightings(found) if is_shelved(s.locator, home, feeding)}


def known_at(founds) -> dict:
    return {sighting.locator: found.entity for found in founds for sighting in library_sightings(found)}


def author_folders(home: str) -> set:
    return {entry.name for entry in os.scandir(home) if entry.is_dir()}


def shelf_of(founds, home: str, feeding: list, ctx) -> Shelf:
    authors = frozenset(known_authors(vault_folders(ctx) | author_folders(home)))
    return Shelf(home, shelved_in(founds, home, feeding), known_at(founds), authors)


def holds(shelf: Shelf, book: str) -> bool:
    return os.path.isfile(shelf.shelved.get(book, ""))


def standard_authors(authors: str, ctx) -> str:
    return SEVERAL.join(ctx.standard(AUTHORS, name) for name in authors.split(SEVERAL))


def as_filed(entity, ctx):
    authors, *rest = entity.fields
    return entity._replace(fields=(standard_authors(authors, ctx), *rest))


def place_for(entity, path: str, shelf: Shelf, ctx) -> str:
    row = book_row(as_filed(entity, ctx), path)
    folder = author_folder(row.authors, shelf.authors)
    return os.path.join(shelf.home, fat_safe(folder), canonical_name(row, shelf.authors)) if folder else ""


def spared(entity, path: str) -> Change:
    return Change(entity.id, SPARED, path, moved(path, os.path.join(trash_folder(), os.path.basename(path))))


def filed(entity, path: str, target: str, shelf: Shelf) -> Change:
    landed = moved(path, target)
    shelf.shelved[entity.id] = landed
    return Change(entity.id, PULLED, path, landed)


def brought(path: str, shelf: Shelf, ctx) -> Change | None:
    entity = shelf.known.get(path) or read_library_book(path)
    if entity is None:
        return None
    if holds(shelf, entity.id):
        return spared(entity, path)
    target = place_for(entity, path, shelf, ctx)
    return filed(entity, path, target, shelf) if target else None


def attempted(path: str, work) -> Change | None:
    try:
        return work()
    except OSError as error:
        print(f"pull: {path}: {error!r}", file=sys.stderr)
        return None


def is_passed_by(folder: str, kept: tuple) -> bool:
    name = os.path.basename(folder)
    return name.startswith(".") or name.endswith(SIDECAR_SUFFIX) or real(folder) in kept


def arrivals(inbox: str, kept: tuple) -> Iterator[str]:
    for here, folders, names in os.walk(inbox):
        folders[:] = sorted(name for name in folders if not is_passed_by(os.path.join(here, name), kept))
        yield from (os.path.join(here, name) for name in sorted(names) if wanted(Path(here, name)))


def real(folder: str) -> str:
    return os.path.realpath(folder)


def kept_apart(home: str, ctx) -> tuple:
    return tuple(real(folder) for folder in (home, device_root(ctx)) if folder)


def is_on_the_device(inbox: str, ctx) -> bool:
    device = device_root(ctx)
    return bool(device) and is_inside(real(inbox), real(device))


def feeds(inbox: str, home: str, ctx) -> bool:
    return os.path.isdir(inbox) and real(inbox) != real(home) and not is_on_the_device(inbox, ctx)


def pulled_from(inbox: str, kept: tuple, held: set, shelf: Shelf, ctx) -> list:
    waiting = [path for path in arrivals(inbox, kept) if path not in held]
    changes = [change for change in (attempted(path, lambda path=path: brought(path, shelf, ctx)) for path in waiting) if change]
    for change in changes:
        pruned(os.path.dirname(change.before), inbox)
    return changes


def home_of(ctx) -> str:
    return next(iter(ctx.roots_of(LIBRARY)), "")


def keeps_the_vault(ctx) -> bool:
    return is_on(ctx.setting(KEEP_VAULT, "0"))


def vault_file(found) -> str:
    locator = reachable(found, VAULT) or ""
    return locator if os.path.isfile(locator) and not is_unfinished(found) else ""


def lacking(founds, held: set, shelf: Shelf) -> list:
    on_the_device = ((found, vault_file(found)) for found in founds)
    return [(found, locator) for found, locator in on_the_device if locator and locator not in held and not holds(shelf, found.entity.id)]


def kept(found, locator: str, shelf: Shelf, ctx) -> Change | None:
    target = place_for(found.entity, locator, shelf, ctx)
    if not target or holds(shelf, found.entity.id) or is_copied_already(locator, target):
        return None
    landed = copied(locator, target)
    shelf.shelved[found.entity.id] = landed
    return Change(found.entity.id, KEPT, locator, landed)


def kept_from_the_vault(founds, held: set, shelf: Shelf, ctx) -> list:
    wanted_here = lacking(founds, held, shelf) if keeps_the_vault(ctx) else []
    made = (attempted(locator, lambda found=found, locator=locator: kept(found, locator, shelf, ctx)) for found, locator in wanted_here)
    return [change for change in made if change]


def pull(founds, ctx) -> list:
    home = home_of(ctx)
    if not os.path.isdir(home):
        return []
    feeding = [inbox for inbox in inboxes_of(SOURCES_SETTING, INBOXES_SETTING)(ctx) if feeds(inbox, home, ctx)]
    if not feeding and not keeps_the_vault(ctx):
        return []
    kept_out, held = kept_apart(home, ctx), still_held(ctx, [*feeding, device_root(ctx)])
    shelf = shelf_of(founds, home, feeding, ctx)
    arrived = [change for inbox in feeding for change in pulled_from(inbox, kept_out, held, shelf, ctx)]
    return arrived + kept_from_the_vault(founds, held, shelf, ctx)


def can_go_back(change) -> bool:
    return os.path.lexists(change.after) and not os.path.lexists(change.before)


def put_back(change, home: str) -> bool:
    if not can_go_back(change):
        print(f"undo: kept {change.after}, {change.before} is taken or {change.after} is gone", file=sys.stderr)
        return False
    os.makedirs(os.path.dirname(change.before), exist_ok=True)
    shutil.move(change.after, change.before)
    pruned(os.path.dirname(change.after), home)
    return True


def taken_out(change, home: str) -> bool:
    if os.path.isfile(change.after):
        os.remove(change.after)
        pruned(os.path.dirname(change.after), home)
    return True


def reversed_one(change, home: str) -> bool:
    return taken_out(change, home) if change.kind_of_change == KEPT else put_back(change, home)


def undo(changes, ctx) -> None:
    home = home_of(ctx)
    back = {change.before for change in reversed(list(changes)) if reversed_one(change, home)}
    hold_back(held_back(ctx) | back, ctx)
