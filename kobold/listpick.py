from __future__ import annotations

from hoard.items import Head

from kobold import lists, selection
from kobold.query import parsed

IN_NOOK = "+nook"
TO = "to:{}"
MAKES = "↩ makes the list and puts {} on it"
LOOSE = "{} → loose in the nook"
HERE = "it is here"
NONE_YET = Head("none", "No lists yet", "type a name to make one · a / in it makes a sublist")


def with_those_above(name: str) -> list:
    parts = name.split("/")
    return ["/".join(parts[: depth + 1]) for depth in range(len(parts))]


# every list with the books that lie in it; a list that only holds a sublist counts none and can still take a book
def counted(ctx) -> dict:
    names = [lists.of_found(found, ctx) for found in selection.gathered(parsed(IN_NOOK), ctx)]
    known = {above for name in names if name for above in with_those_above(name)}
    return {name: names.count(name) for name in sorted(known, key=str.casefold)}


def books(count: int) -> str:
    return f"{count} book" if count == 1 else f"{count} books"


def to(name: str, title: str, note: str) -> Head:
    return Head(TO.format(name), title, note, verb=lists.TO_LIST, arg=name)


def list_row(name: str, count: int, current: str) -> Head:
    return to(name, lists.shown(name), " · ".join([books(count), *([HERE] if name == current else [])]))


def new_row(name: str, known: dict, whom: str) -> list:
    is_known = name.casefold() in {other.casefold() for other in known}
    return [to(name, lists.NEW.format(lists.shown(name)), MAKES.format(whom))] if name and not is_known else []


def off_row(current: str) -> list:
    return [to(lists.NO_LIST, lists.OFF, LOOSE.format(lists.shown(current)))] if current else []


def narrowed(rows: list, typed: str) -> list:
    words = typed.lower().split()
    return [row for row in rows if all(word in row.title.lower() for word in words)]


# what was typed names a new list first, then narrows the ones there are
def rows(typed: str, current: str, whom: str, ctx) -> tuple:
    known = counted(ctx)
    standing = [*off_row(current), *(list_row(name, count, current) for name, count in known.items())]
    return (*new_row(lists.named(typed), known, whom), *narrowed(standing, typed)) or (NONE_YET,)
