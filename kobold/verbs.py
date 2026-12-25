from __future__ import annotations

import os
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path, PurePosixPath

from hoard import api
from hoard.contract import TAGS, TRASH, Change, Outcome, Plan, Step

from kobold import KIND, explain, forgetting, lists, rules, series
from kobold.folders import is_genre_shelf
from kobold.genres import genre_of
from kobold.lint import exact_duplicates, title_duplicates
from kobold.model import Operation, Placed, Row
from kobold.naming import canonical_name, destination, fat_safe, known_authors, series_folder_name, shelves
from kobold.paths import beneath, nfc
from kobold.places import (
    DEVICE,
    LIBRARY,
    NOOK,
    VAULT,
    device_sightings,
    has_genre,
    is_gone,
    is_lost,
    is_still_in_nook,
    is_unfinished,
    on_device,
    stampable,
)
from kobold.plan import DUPS, EXECUTABLE, plan, spelled_as_it_stands
from kobold.roots import device_root
from kobold.scan import PARTIAL_SUFFIX, book_format, iter_junk
from kobold.shelf import normalize_title
from kobold.stamp import SUBJECTS, stamp_one, unstamp, wanted_on_done
from kobold.vault import books_by_folder, vault_folders


def reachable(found, place: str) -> str | None:
    return next((s.locator for s in found.sightings if s.storage == place and s.reachable and s.locator), None)


def book_row(entity, locator: str) -> Row:
    authors, series_label, year, _ = entity.fields
    name, index = series.parts(series_label)
    return Row(
        title=entity.title,
        authors=authors,
        series=name,
        series_index=index,
        format=book_format(Path(locator)),
        partial=locator.endswith(PARTIAL_SUFFIX),
        year=year,
        fingerprint=entity.id,
    )


def row_of(found, locator: str) -> Row:
    return book_row(found.entity, locator)


def carried_out(steps: list[Step], ctx) -> list[Change]:
    return api.carry_out(KIND, steps, ctx)


def source_of(found) -> tuple | None:
    if is_still_in_nook(found):
        return None
    if vault := reachable(found, VAULT):
        return "move", vault
    if library := reachable(found, LIBRARY):
        return "copy", library
    return None


def series_of(found) -> tuple:
    authors, label = found.entity.fields[:2]
    return series.kin(authors, series.parts(label)[0])


def lies_loose(path: str, nook: str) -> bool:
    return os.path.dirname(path) == nook


def folder_it_left(found, nook: str) -> str:
    left = (os.path.dirname(s.locator) for s in found.sightings if s.storage == NOOK and is_gone(s))
    return next((folder for folder in left if folder != nook and os.path.isdir(folder)), "")


def folder_of_its_series(mates: list, nook: str) -> str:
    return next((os.path.dirname(mate.nook_path) for mate in mates if not lies_loose(mate.nook_path, nook)), "")


# as in the vault, a series has a folder once there are two books of it; a book that is alone lies loose
def nook_folder(found, row: Row, mates: list, arriving: Counter, nook: str) -> str:
    if left := folder_it_left(found, nook):
        return left
    if stands := folder_of_its_series(mates, nook):
        return stands
    together = bool(mates) or arriving[series_of(found)] > 1
    return os.path.join(nook, fat_safe(series_folder_name(row.series))) if row.series and together else nook


def stands_in_nook(mate, book: str) -> bool:
    return mate.id != book and bool(mate.nook_path) and os.path.exists(mate.nook_path)


def nook_mates(found, shelf: list) -> list:
    authors, label = found.entity.fields[:2]
    return [mate for mate in series.mates(shelf, authors, series.parts(label)[0]) if stands_in_nook(mate, found.entity.id)]


def beside_its_series(mate, folder: str) -> Step:
    return Step("move", mate.id, mate.nook_path, os.path.join(folder, os.path.basename(mate.nook_path)), "beside its series")


def gathered_in(mates: list, folder: str, nook: str) -> list[Step]:
    return [beside_its_series(mate, folder) for mate in mates if folder != nook and lies_loose(mate.nook_path, nook)]


def bringing(found, ctx, authors: frozenset, arriving: Counter, shelf: list) -> list[Step]:
    verb, source = source_of(found)
    nook, mates = ctx.roots_of(NOOK)[0], nook_mates(found, shelf)
    row = row_of(found, source)
    folder = nook_folder(found, row, mates, arriving, nook)
    arrival = Step(verb, found.entity.id, source, os.path.join(folder, canonical_name(row, authors)), "to the nook")
    return [arrival, *gathered_in(mates, folder, nook)]


def unrepeated(steps: list[Step]) -> list[Step]:
    return list({(step.id, step.before): step for step in steps}.values())


def picker_for(founds) -> str | None:
    untagged = [found for found in founds if not has_genre(found)]
    if not untagged:
        return None
    return f"{KIND.keyword} tag #{untagged[0].entity.id} " if len(untagged) == 1 else f"{KIND.keyword} tag "


def leaving_shelf(founds, ctx) -> None:
    for found in founds:
        if found.on(VAULT) and not is_still_in_nook(found):
            rules.leaving_shelf(found, ctx)


def to_nook(founds, ctx) -> Outcome:
    authors = frozenset(known_authors(vault_folders(ctx)))
    brought = [found for found in founds if source_of(found)]
    arriving = Counter(series_of(found) for found in brought)
    shelf = series.volumes(ctx) if any(arriving) else []
    steps = {found.entity.id: bringing(found, ctx, authors, arriving, shelf) for found in brought}
    leaving_shelf(brought, ctx)
    changes = carried_out(unrepeated([step for taken in steps.values() for step in taken]), ctx)
    explain.on_arrival([(found, steps[found.entity.id][0].after) for found in brought], ctx)
    return Outcome(changes, picker_for([found for found in brought if not found.on(VAULT)]))


def list_folder(name: str, nook: str) -> str:
    return os.path.join(nook, *name.split("/")) if name else nook


def stands_on(mate, base: str, folder: str) -> bool:
    return os.path.dirname(mate.nook_path) in (base, folder)


# on a list as in the nook: two books of a series share a folder, here inside the list
def placed_on(found, row: Row, base: str, arriving: Counter, shelf: list) -> tuple:
    if not row.series:
        return base, []
    of_series = os.path.join(base, lists.series_folder(row.series))
    mates = [mate for mate in nook_mates(found, shelf) if stands_on(mate, base, of_series)]
    together = bool(mates) or arriving[series_of(found)] > 1
    return (of_series if together else base), mates


def listing(found, base: str, ctx, authors: frozenset, arriving: Counter, shelf: list) -> list[Step]:
    here = reachable(found, NOOK)
    verb, source = ("move", here) if here else (source_of(found) or (None, None))
    if not source:
        return []
    row = row_of(found, source)
    folder, mates = placed_on(found, row, base, arriving, shelf)
    target = os.path.join(folder, os.path.basename(here) if here else canonical_name(row, authors))
    arrival = [Step(verb, found.entity.id, source, target, "to the list" if here else "to the nook")] if target != source else []
    return [*arrival, *gathered_in(mates, folder, base)]


# the list was picked just before: a book of the nook moves to it, any other comes to the nook straight onto it
def to_list(founds, ctx) -> Outcome:
    base = list_folder(lists.picked(ctx), ctx.roots_of(NOOK)[0])
    authors = frozenset(known_authors(vault_folders(ctx)))
    arriving = Counter(series_of(found) for found in founds)
    shelf = series.volumes(ctx) if any(arriving) else []
    steps = {found.entity.id: listing(found, base, ctx, authors, arriving, shelf) for found in founds}
    brought = [found for found in founds if steps[found.entity.id] and not reachable(found, NOOK)]
    leaving_shelf(brought, ctx)
    changes = carried_out(unrepeated([step for taken in steps.values() for step in taken]), ctx)
    explain.on_arrival([(found, steps[found.entity.id][0].after) for found in brought], ctx)
    return Outcome(changes, picker_for([found for found in brought if not found.on(VAULT)]))


def is_on_device(mate) -> bool:
    return any(place in mate.locators for place in DEVICE)


# as the tidy plan counts: the books still read in the nook are of the series too, so the first one back waits for them in its folder
def series_count(found, shelf: list) -> int:
    authors, label = found.entity.fields[:2]
    return sum(1 for mate in series.mates(shelf, authors, series.parts(label)[0]) if is_on_device(mate))


def home_of(found, nook: str, layout, shelf: list) -> str:
    genre = found.tags[0] if found.tags else ""
    row = row_of(found, nook)
    if not genre or not row.authors:
        return ""
    return destination(row, genre, layout, series_count(found, shelf))


def home_as_it_stands(found, nook: str, layout, shelf: list, ctx) -> str:
    home = home_of(found, nook, layout, shelf)
    return spelled_as_it_stands(home, books_by_folder(ctx)) if home else ""


def filed(found, home: str, ctx, root: Path) -> list[Change]:
    if not (wanted_on_done(ctx) and stampable(found)):
        return []
    return stamp_one(found, str(root / home), ctx.standard(TAGS, found.tags[0]), root)


def finish(found, ctx, root: Path, layout, shelf: list) -> list[Change]:
    nook = reachable(found, NOOK)
    home = home_as_it_stands(found, nook, layout, shelf, ctx) if nook else ""
    if not home:
        return []
    changes = carried_out([Step("move", found.entity.id, nook, str(root / home), "finished")], ctx)
    return changes + filed(found, home, ctx, root) if changes else changes


def done(founds, ctx) -> Outcome:
    root = Path(device_root(ctx))
    layout = shelves(vault_folders(ctx))
    shelf = series.volumes(ctx) if any(series_of(found) for found in founds) else []
    changes = [change for found in founds for change in finish(found, ctx, root, layout, shelf)]
    return Outcome(changes, picker_for([found for found in founds if found.on(NOOK)]))


def set_aside(found) -> list[Step]:
    if not (found.on(LIBRARY) or is_unfinished(found)):
        return []
    copies = [locator for place in DEVICE if (locator := reachable(found, place))]
    return [Step("trash", found.entity.id, locator, None, "removed") for locator in copies]


def remove(founds, ctx) -> list[Change]:
    set_by = carried_out([step for found in founds if on_device(found) for step in set_aside(found)], ctx)
    return set_by + forgetting.forget([found for found in founds if is_lost(found)], ctx)


def undo(changes, ctx) -> None:
    root = Path(device_root(ctx))
    for change in reversed(list(changes)):
        if change.kind_of_change == SUBJECTS:
            unstamp(change, root)
    api.restore(KIND, [change for change in changes if change.kind_of_change != SUBJECTS and not forgetting.is_forgetting(change)], ctx)


def placed_row(found, sighting, root: Path) -> Placed:
    rel = nfc(beneath(sighting.locator, str(root)))
    return Placed(
        **asdict(row_of(found, sighting.locator)),
        rel_path=rel,
        folder=PurePosixPath(rel).parent.as_posix(),
        place=sighting.storage,
        size=sighting.size or 0,
        norm_title=normalize_title(found.entity.title),
    )


def device_rows(founds, root: Path) -> list[Placed]:
    return [placed_row(found, sighting, root) for found in founds for sighting in device_sightings(found)]


def genre_reader(founds, ctx) -> Callable[[Placed], str]:
    tags = {found.entity.id: found.tags[0] for found in founds if found.tags}
    return lambda row: genre_of(ctx, tags.get(row.fingerprint, ""), row.folder)


def books_left_out(rows: list[Placed], ctx) -> Counter:
    return books_by_folder(ctx) - Counter(row.folder for row in rows if row.place == VAULT)


def tidy_plan(founds, ctx, rows: list[Placed], root: Path) -> list[Operation]:
    findings = [*exact_duplicates(rows), *title_duplicates(rows)]
    operations = plan(rows, findings, genre_reader(founds, ctx), frozenset(vault_folders(ctx)), books_left_out(rows, ctx))
    return [op for op in operations if op.kind in EXECUTABLE]


def tidy_step(op: Operation, ids: dict[str, str], root: Path) -> Step:
    if op.kind == "trash":
        return Step("trash", ids[op.src], str(root / op.src), None, op.reason)
    if op.kind == "dups":
        return Step("move", ids[op.src], str(root / op.src), str(root / TRASH / DUPS / op.src), op.reason)
    return Step("move", ids[op.src], str(root / op.src), str(root / op.dst), op.reason)


def tidy_steps(founds, ctx, root: Path) -> list[Step]:
    rows = device_rows(founds, root)
    ids = {row.rel_path: row.fingerprint for row in rows}
    return [tidy_step(op, ids, root) for op in tidy_plan(founds, ctx, rows, root)]


def junk_step(path: Path) -> Step:
    return Step("trash", "", str(path), None, f"{path.name}: not a book")


def book_steps(founds, ctx) -> list[Step]:
    return tidy_steps(founds, ctx, Path(device_root(ctx)))


# an empty genre folder is a shelf: the book that left it for the nook is filed back by its name
def is_empty_shelf(path: Path, root: Path) -> bool:
    return path.is_dir() and is_genre_shelf(path.relative_to(root).as_posix())


def junk_steps(ctx) -> list[Step]:
    root, nook = Path(device_root(ctx)), Path(ctx.roots_of(NOOK)[0])
    return [junk_step(path) for path in iter_junk(root, (nook,)) if not is_empty_shelf(path, root)]


def lint(founds, ctx) -> Plan:
    return Plan((*book_steps(founds, ctx), *junk_steps(ctx)))
