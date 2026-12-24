from __future__ import annotations

from typing import NamedTuple

from hoard import api
from hoard.items import Head

from kobold import KIND, cells

SHORTEST = 3
GO = "go"


class Action(NamedTuple):
    name: str
    title: str
    note: str
    words: tuple
    optional: bool = False
    runs: bool = False
    verb: str = ""


ACTIONS = (
    Action("update", "Update the index", "", ("update", "refresh", "index"), runs=True),
    Action("undo", "Undo", "", ("undo",), runs=True),
    Action("stats", "Stats", "the shelves, what you are reading, genres and formats", ("stats", "statistics")),
    Action("fix", "Tidy the device", "vault books to their homes, copies and junk to the trash, empty the trash", ("fix", "tidy", "trash")),
    Action("std", "Spellings", "one name per writer and per genre", ("std", "standard", "spellings"), optional=True),
    Action("name", "Names", "the model's unsure titles and authors", ("name", "names"), optional=True),
    Action("model", "Models", "what each model server serves", ("model", "models"), optional=True),
    Action("like", "More like the last book", "neighbours of the book KOReader opened last", ("like", "similar"), optional=True),
    Action("rnd", "Random books", "ten books to stumble upon", ("rnd", "random")),
    Action(
        "demo",
        "Demo library",
        "classics on a made-up reader that show every feature · ↩ again brings your own back",
        ("demo", "showcase"),
        verb="demo",
    ),
    Action(
        "gallery",
        "Cover gallery",
        "every cover on one page in the browser: recently read, five stars, the library",
        ("gallery", "covers"),
        verb="gallery",
    ),
    Action(
        "atlas",
        "Atlas",
        "every book as a point of light on one map in the browser, alike books together",
        ("atlas", "map"),
        verb="atlas",
    ),
    Action("help", "Help", "keys, filters and actions", ("help", "keys", "?")),
)


def in_order(typed: str, word: str) -> bool:
    rest = iter(word)
    return all(letter in rest for letter in typed)


def fuzzy(typed: str, word: str) -> bool:
    typed = typed.lower()
    return typed == word or (len(typed) >= SHORTEST and typed[0] == word[0] and in_order(typed, word))


def matching(typed: str) -> list:
    return [action for action in ACTIONS if any(fuzzy(typed, word) for word in action.words)]


def heads_of(asked: str, ctx) -> list:
    return [row for row in api.filter(KIND, asked, ctx).rows if isinstance(row, Head) and not cells.is_job(row)]


def is_offered(action: Action, ctx) -> bool:
    completed = f"complete:{action.name}"
    return not action.optional or any(head.name == completed for head in heads_of(action.name[:2], ctx))


def opening(action: Action) -> Head:
    if action.verb:
        return Head(f"{GO}:{action.name}", action.title, action.note, verb=action.verb)
    return Head(f"{GO}:{action.name}", action.title, action.note, complete=action.name)


def row_of(action: Action, ctx) -> Head:
    return next(iter(heads_of(action.name, ctx)), opening(action)) if action.runs else opening(action)


def rows(typed: str, ctx=None) -> tuple:
    words = typed.split()
    found = matching(words[0]) if len(words) == 1 else []
    return tuple(row_of(action, ctx) for action in found if is_offered(action, ctx))


def every_row(ctx=None) -> tuple:
    return tuple(row_of(action, ctx) for action in ACTIONS if action.name != "help" and is_offered(action, ctx))
