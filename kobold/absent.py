from __future__ import annotations

import os

from hoard.items import Item

from kobold.facts import unpacked
from kobold.places import NOOK

OPEN, BRING, UPDATE = "open", "to_nook", "update"
MARK = "removed:"


def is_in(locator: str, folder: str) -> bool:
    return os.path.normpath(os.path.dirname(locator)) == os.path.normpath(folder)


def is_gone(locator: str | None, nook: str) -> bool:
    return bool(locator) and is_in(locator, nook) and os.path.isdir(nook) and not os.path.exists(locator)


def nook_of(ctx) -> str:
    return next(iter(ctx.roots_of(NOOK)), "")


def is_removed(row, ctx) -> bool:
    return isinstance(row, Item) and is_gone(row.locator, nook_of(ctx))


def is_kept_elsewhere(row: Item) -> bool:
    return any(place != NOOK for place in unpacked(row.subtitle)[1].get("places", ()))


def marked(verb: str, stood_for: str) -> str:
    return verb if verb == stood_for else MARK + verb


def is_marked(lead: str) -> bool:
    return lead.startswith(MARK)


def unmarked(lead: str) -> str:
    return lead[len(MARK) :] if is_marked(lead) else lead


def standing_in(verb: str, row, ctx) -> str:
    # the list is drawn from the index, so only ↩ finds out that the reader has dropped a book
    if verb != OPEN or not is_removed(row, ctx):
        return verb
    return BRING if is_kept_elsewhere(row) else UPDATE
