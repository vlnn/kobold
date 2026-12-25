from __future__ import annotations

from hoard.items import Head, Item

from kobold import cells, lists, ratings
from kobold.query import Query
from kobold.selection import BOOKS

ONE, ALL = "one", "all"
DO = "do"
LOOK, FIX, PICK, COPY, EVERY = "look", "fix", "pick", "copy", "every"
COVER = "cover"
EXPLAIN = "explain"
SERIES = "series"
ORDER = (
    "open",
    "to_nook",
    "done",
    ratings.RATE,
    SERIES,
    lists.TO_LIST,
    PICK,
    FIX,
    "stamp",
    COVER,
    "explain",
    "remove",
    "like",
    "reveal",
    LOOK,
    COPY,
)
LABELS = {
    **cells.LABELS,
    PICK: "Genre…",
    lists.TO_LIST: lists.LABEL,
    ratings.RATE: ratings.LABEL,
    FIX: "Fix its place and name",
    "stamp": "Stamp its genre into the file",
    COVER: "Cover…",
    EXPLAIN: "Dictionary…",
    "like": "More like it",
}
KEYS = {PICK: "⌘↩", "reveal": "⌘⌥↩", "like": "⌃↩", LOOK: "⌘Y", COPY: "⌥⌘C"}
BATCHED = {
    "to_nook": "To the nook",
    "done": "Finish",
    lists.TO_LIST: lists.FOR_ALL,
    FIX: "Fix places and names",
    "stamp": "Stamp genres into the files",
    COVER: "Find covers for those without a good one",
    "explain": "Make their dictionaries",
    "remove": "Remove",
}
GENRE_HEADS = {"ask": "{} for a genre", "accept tags": "{} genres", "tag all": "{} without a genre…"}
NO_GENRE_FOR_PLACES = "One genre for all"
WHY_NOT = "not with a place or -untagged filter: a genre for all goes by the words alone"
GONE = Head("none", "This book is not in the index any more")
NOTHING = Head("none", "No books found")
NO_SUCH = Head("none", "No such action", "← goes back")
OPENING = (PICK, "like")


def entry(verb: str, title: str, note: str, arg: str) -> Head:
    return Head(f"{DO}:{verb}:{arg}", title, note, verb=verb, arg=arg)


def offered(item: Item, facts: dict, coming: tuple = ()) -> list:
    handed = {mod.verb for mod in item.mods}
    can = handed | set(facts.get("can", ())) | ({LOOK} if "open" in handed else set()) | ({COPY} if item.locator else set())
    can |= {SERIES} if coming else set()
    return [item.verb, *(verb for verb in ORDER if verb in can and verb != item.verb)]


FOR_EVERY = entry(EVERY, "Every book found…", "these actions for all the books of the search · ⌘⇧↩", "")


def own_entry(verb: str, item: Item) -> Head:
    return entry(verb, LABELS.get(verb, verb), cells.joined(item.title, KEYS.get(verb, "")), item.id)


def counted_books(count: int) -> str:
    return f"{count} book" if count == 1 else f"{count} books"


def series_entry(item: Item, coming: tuple) -> Head:
    return entry(SERIES, LABELS[SERIES], f"{counted_books(len(coming))} of {coming[0].name}", item.id)


def entry_for(verb: str, item: Item, coming: tuple) -> Head:
    return series_entry(item, coming) if verb == SERIES else own_entry(verb, item)


# coming: the books of the item's series that would come to the nook with it, when there are others than itself
def for_book(item: Item, facts: dict, coming: tuple = ()) -> tuple:
    return (*(entry_for(verb, item, coming) for verb in offered(item, facts, coming)), FOR_EVERY)


def for_removed(item: Item, lead: str) -> tuple:
    return (*(own_entry(verb, item) for verb in (lead, PICK, "like")), FOR_EVERY)


def of_found(count: int, counted) -> str:
    return f"{count} of the {counted_books(counted[BOOKS])} found"


def batch_entries(counted) -> list:
    return [entry(verb, label, of_found(counted[verb], counted), "") for verb, label in BATCHED.items() if counted[verb]]


def retag_target(query: Query) -> str:
    return "pick:#**" + "+".join(query.words.split())


def genre_entries(query: Query, counted, heads: list) -> list:
    if query.on or query.off or query.untagged is False:
        return [Head(f"{DO}:none", NO_GENRE_FOR_PLACES, WHY_NOT)]
    suggested = [entry(head.verb, GENRE_HEADS[head.name].format(head.title), head.subtitle, head.arg) for head in heads]
    if not query.words or query.untagged:
        return suggested
    every = entry(PICK, f"Genre for all {counted[BOOKS]}…", "one genre for every book found, tagged or not", retag_target(query))
    return [*suggested, every]


def genre_heads(rows) -> list:
    return [row for row in rows if isinstance(row, Head) and row.name in GENRE_HEADS]


def for_all(query: Query, counted, heads: list) -> tuple:
    return (*batch_entries(counted), *genre_entries(query, counted, heads)) if counted[BOOKS] else (NOTHING,)


def narrowed(rows: tuple, typed: str) -> tuple:
    words = typed.lower().split()
    return tuple(row for row in rows if all(word in row.title.lower() for word in words))


def entries(rows: tuple, typed: str) -> tuple:
    return narrowed(rows, typed) or (NO_SUCH,)
