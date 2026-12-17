from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

from hoard.alfred.settings import is_on

from kobold import booktext, companion
from kobold.callings import chat_of
from kobold.koreader import KOREADER_DIR
from kobold.metadata import read_book
from kobold.places import NOOK
from kobold.roots import device_root

WANTED = "KOBOLD_DICTIONARIES"
GLOSSARIES = "KOBOLD_COMPANIONS"
SHELF = "data/dict/kobold"
REMEMBERED = "companions.json"
GUESSED = "guessed"


def shelf_of(root: str) -> Path:
    return Path(root) / KOREADER_DIR / SHELF


def wanted(ctx) -> bool:
    return is_on(ctx.setting(WANTED, "1"))


def notes_path(ctx) -> Path:
    return Path(ctx.data) / REMEMBERED


def notes(ctx) -> dict:
    try:
        return json.loads(notes_path(ctx).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def note(ctx, book: str, guesses: dict) -> None:
    kept = {**notes(ctx), book: {GUESSED: guesses}}
    notes_path(ctx).parent.mkdir(parents=True, exist_ok=True)
    notes_path(ctx).write_text(json.dumps(kept, ensure_ascii=False, indent=1), encoding="utf-8")


def guesses_kept(ctx, book: str):
    return notes(ctx).get(book, {}).get(GUESSED)


def reading_of(found, path: Path) -> companion.Reading:
    language = read_book(path, path.parent).language
    return companion.Reading(found.entity.id, found.entity.title, found.entity.fields[0], language, booktext.text_of(path))


def lookups_for(ctx) -> companion.Lookups:
    return companion.Lookups(ask=chat_of(ctx))


def replaced(folder: Path, reading, subjects: list) -> int:
    shutil.rmtree(folder, ignore_errors=True)
    return len(companion.write_companion(reading, subjects, folder)) if subjects else 0


def explained(found, path: Path, ctx) -> int:
    reading = reading_of(found, path)
    if not reading.text:
        return 0
    subjects, guesses = companion.subjects_for(reading, lookups_for(ctx), ctx.setting(GLOSSARIES), guesses_kept(ctx, reading.id))
    note(ctx, reading.id, guesses)
    return replaced(shelf_of(device_root(ctx)) / reading.id, reading, subjects)


def told(title: str, count: int) -> None:
    print(f"dictionary: {title}: {count} articles" if count else f"dictionary: {title}: nothing to explain", file=sys.stderr)


def tried(found, path: Path, ctx) -> None:
    try:
        told(found.entity.title, explained(found, path, ctx))
    except Exception as error:  # a dictionary is a nicety; a book must still arrive without one
        print(f"dictionary: {found.entity.title}: {error}", file=sys.stderr)


def explain(founds, ctx) -> list:
    for found in founds:
        if locator := found.locator_in(NOOK):
            tried(found, Path(locator), ctx)
    return []


def on_arrival(arrivals, ctx) -> None:
    if wanted(ctx):
        for found, target in arrivals:
            if os.path.isfile(target):
                tried(found, Path(target), ctx)


def sweep(founds, ctx) -> None:
    root = device_root(ctx)
    shelf = shelf_of(root) if root else None
    if not (shelf and shelf.is_dir()):
        return
    reading_now = {found.entity.id for found in founds if found.on(NOOK)}
    for folder in shelf.iterdir():
        if folder.is_dir() and folder.name not in reading_now:
            shutil.rmtree(folder, ignore_errors=True)
