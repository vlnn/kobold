from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

from hoard.alfred.settings import is_on

from kobold import booktext, companion, fanwiki, wikipedia
from kobold.callings import chat_of
from kobold.connected import shelf_of
from kobold.metadata import read_book
from kobold.places import NOOK

WANTED = "KOBOLD_DICTIONARIES"
GLOSSARIES = "KOBOLD_COMPANIONS"
GUESSING = "KOBOLD_NAME_GUESSES"
REMEMBERED = "companions.json"
LOG = "dictionary.log"
GUESSED = "guessed"
CHOSEN, OFFERED, FOUND, ASKED = "sources", "offered", "found", "asked"
KINDS_KNOWN = 3


def wanted(ctx) -> bool:
    return is_on(ctx.setting(WANTED, "1"))


def notes_path(ctx) -> Path:
    return Path(ctx.data) / REMEMBERED


def notes(ctx) -> dict:
    try:
        return json.loads(notes_path(ctx).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def noted(ctx, book: str, **told) -> None:
    kept = notes(ctx)
    kept[book] = {**kept.get(book, {}), **told}
    notes_path(ctx).parent.mkdir(parents=True, exist_ok=True)
    notes_path(ctx).write_text(json.dumps(kept, ensure_ascii=False, indent=1), encoding="utf-8")


def note(ctx, book: str, guesses: dict) -> None:
    noted(ctx, book, **{GUESSED: guesses})


def guesses_kept(ctx, book: str):
    return notes(ctx).get(book, {}).get(GUESSED)


def choices_of(ctx, book: str) -> dict:
    return notes(ctx).get(book, {}).get(CHOSEN, {})


def switched(ctx, book: str, source: companion.Source) -> bool:
    now = not companion.is_on(source, choices_of(ctx, book))
    noted(ctx, book, **{CHOSEN: {**choices_of(ctx, book), source.key: now}})
    return now


def found_last(ctx, book: str) -> dict:
    return notes(ctx).get(book, {}).get(FOUND, {})


def sources_kept(ctx, book: str) -> list:
    # an offer kept by a kobold that knew fewer kinds of source is asked for anew
    kept = notes(ctx).get(book, {})
    return [companion.Source(*told) for told in kept.get(OFFERED, [])] if kept.get(ASKED) == KINDS_KNOWN else []


def is_looked_up(source: companion.Source) -> bool:
    return not source.key.startswith(companion.FILE)


def sources_for(ctx, reading: companion.Reading) -> list:
    # what was looked up is kept from the last asking; the companions folder is cheap to read again
    book = reading.id
    files = companion.file_sources(reading, ctx.setting(GLOSSARIES))
    works = [source for source in sources_kept(ctx, book) if is_looked_up(source)]
    if not works:
        works = [source for source in companion.offered(reading, lookups_for(ctx), ctx.setting(GLOSSARIES)) if is_looked_up(source)]
        noted(ctx, book, **{OFFERED: works, ASKED: KINDS_KNOWN})
    return works + files


def reading_of(found, path: Path) -> companion.Reading:
    book = read_book(path, path.parent)
    return companion.Reading(
        found.entity.id, found.entity.title, found.entity.fields[0], book.language, booktext.text_of(path), book.series
    )


def online(ask=None) -> companion.Lookups:
    return companion.Lookups(
        ask=ask, articles=wikipedia.fetch_articles, linked=wikipedia.fetch_linked, site=fanwiki.site_named, intros=fanwiki.fetch_intros
    )


def lookups_for(ctx) -> companion.Lookups:
    return online(chat_of(ctx))


def without_mac_leftovers(folder: Path) -> None:
    # on a card that is not Mac-formatted macOS writes ._name beside each file, and ._x.ifo reads as a dictionary
    for leftover in folder.glob("._*"):
        leftover.unlink()


def replaced(folder: Path, reading, subjects: list) -> int:
    if not subjects:
        return 0
    shutil.rmtree(folder, ignore_errors=True)
    written = len(companion.write_companion(reading, subjects, folder))
    without_mac_leftovers(folder)
    return written


def explained(reading: companion.Reading, path: Path, ctx, say) -> int:
    if not reading.text:
        say(f"no text could be read from {path.name}")
        return 0
    guessing = is_on(ctx.setting(GUESSING, "0"))
    lookups = lookups_for(ctx) if guessing else lookups_for(ctx)._replace(ask=None)
    kept = guesses_kept(ctx, reading.id) if guessing else {}
    made = companion.built(reading, lookups, ctx.setting(GLOSSARIES), kept, choices_of(ctx, reading.id), say)
    noted(ctx, reading.id, **{OFFERED: made.sources, FOUND: made.found, ASKED: KINDS_KNOWN})
    if guessing and made.guesses is not None:
        note(ctx, reading.id, made.guesses)
    return replaced(shelf_of(path), reading, made.subjects)


def log_path(ctx) -> Path:
    return Path(ctx.data) / LOG


def logged(ctx, title: str, lines: list) -> None:
    stamped = [f"{time.strftime('%Y-%m-%d %H:%M')}  {title}: {line}" for line in lines]
    print("\n".join(f"dictionary: {line}" for line in stamped), file=sys.stderr)
    log_path(ctx).parent.mkdir(parents=True, exist_ok=True)
    with log_path(ctx).open("a", encoding="utf-8") as log:
        log.write("".join(f"{line}\n" for line in stamped))


def outcome(count: int, path: Path) -> str:
    return f"{count} articles in {shelf_of(path)}" if count else "nothing to explain, no dictionary written"


def tried(found, path: Path, ctx) -> None:
    said: list = []
    try:
        said.append(outcome(explained(reading_of(found, path), path, ctx, said.append), path))
    except Exception as error:  # a dictionary is a nicety; a book must still arrive without one
        said.append(f"failed: {error!r}")
    logged(ctx, found.entity.title, said)


def missed(found, path: Path, ctx) -> None:
    logged(ctx, found.entity.title, [f"{path.name} is not in the nook any more: bring the book back first"])


def explain(founds, ctx) -> list:
    for found in founds:
        if locator := found.locator_in(NOOK):
            (tried if os.path.isfile(locator) else missed)(found, Path(locator), ctx)
    return []


def on_arrival(arrivals, ctx) -> None:
    if wanted(ctx):
        for found, target in arrivals:
            if os.path.isfile(target):
                tried(found, Path(target), ctx)


def reading_at(path: Path) -> companion.Reading:
    book = read_book(path, path.parent)
    return companion.Reading(path.stem, book.title, ", ".join(book.authors), book.language, booktext.text_of(path))


def arguments(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="kobold.explain", description="Make one book's dictionary and say each step.")
    parser.add_argument("book", type=Path, help="an epub or fb2 file")
    parser.add_argument("--companions", default="", help="a folder of glossaries for it")
    return parser.parse_args(argv)


def main(argv=None) -> None:
    chosen = arguments(argv)
    reading = reading_at(chosen.book)
    print(f"{reading.title!r} by {reading.authors!r}, language {reading.language!r}, {len(reading.text)} characters of text")
    subjects, _ = companion.subjects_for(reading, online(), chosen.companions, None, print)
    print(outcome(replaced(shelf_of(chosen.book), reading, subjects), chosen.book))


if __name__ == "__main__":
    main()
