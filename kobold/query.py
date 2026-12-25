from __future__ import annotations

from typing import NamedTuple

from kobold.places import LIBRARY, NOOK, VAULT

UNTAGGED = "untagged"
PICKED = "picked"
PLACES = (NOOK, VAULT, LIBRARY)
FILTERS = (*PLACES, UNTAGGED)
# what a search can ask for; the window counts FILTERS in its footer, and the picked have no counter there
ASKABLE = (*FILTERS, PICKED)

WANTED, UNWANTED = "+", "-"
SIGNS = (WANTED, UNWANTED)
ASKED = {WANTED: True, UNWANTED: False}


class Query(NamedTuple):
    words: str = ""
    on: tuple = ()
    off: tuple = ()
    untagged: bool | None = None
    picked: bool | None = None


def is_filter(token: str) -> bool:
    return len(token) > 1 and token[0] in SIGNS


def named(token: str) -> str | None:
    begun = [name for name in ASKABLE if name.startswith(token[1:].lower())]
    return begun[0] if len(begun) == 1 else None


def signs(typed: str) -> dict:
    return {named(token): token[0] for token in typed.split() if is_filter(token) and named(token)}


def filters_of(typed: str) -> str:
    return " ".join(token for token in typed.split() if is_filter(token))


def words_of(typed: str) -> str:
    return " ".join(token for token in typed.split() if not is_filter(token))


def parsed(typed: str) -> Query:
    chosen = signs(typed)
    return Query(
        words_of(typed),
        tuple(place for place in PLACES if chosen.get(place) == WANTED),
        tuple(place for place in PLACES if chosen.get(place) == UNWANTED),
        ASKED.get(chosen.get(UNTAGGED)),
        ASKED.get(chosen.get(PICKED)),
    )


def is_narrowed(query: Query) -> bool:
    return bool(query.on or query.off) or query.untagged is not None or query.picked is not None


def is_bare(query: Query) -> bool:
    return not query.words and not is_narrowed(query)


def names(token: str, name: str) -> bool:
    return is_filter(token) and named(token) == name


def toggled(typed: str, name: str) -> str:
    tokens = typed.split()
    kept = [token for token in tokens if not names(token, name)]
    return " ".join(kept if len(kept) < len(tokens) else [*tokens, WANTED + name])
