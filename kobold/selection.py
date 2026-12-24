from __future__ import annotations

from collections import Counter
from typing import Callable

from hoard import api
from hoard.contract import Command, Plan, everything
from hoard.items import Item

from kobold import KIND, verbs
from kobold.facts import WINDOW_KIND
from kobold.places import has_genre, offers
from kobold.query import Query

WORD = "found"
BOOKS = "books"


def keeps(query: Query) -> Callable:
    if query.untagged is None:
        return everything
    return lambda found: has_genre(found) != query.untagged


def matches(query: Query) -> Callable:
    kept = keeps(query)
    return lambda found: all(map(found.on, query.on)) and not any(map(found.on, query.off)) and kept(found)


def only(book: str) -> Callable:
    return lambda found: found.entity.id == book


def kind_for(query: Query, base=WINDOW_KIND, keep: Callable | None = None):
    # an empty verb leaves every row its own default action
    return base._replace(commands={WORD: Command("Find", "", keep or keeps(query), query.on, query.off)})


def asked(query: Query) -> str:
    return f"{WORD} {query.words}".strip()


def batch(query: Query) -> str:
    return f"batch:{asked(query)}"


def acting_on(query: Query):
    return kind_for(query, KIND)


def fixing(keep: Callable):
    def lint(founds, ctx) -> Plan:
        return Plan(tuple(verbs.book_steps([found for found in founds if keep(found)], ctx)))

    return KIND._replace(lint=lint)


def gathered(query: Query, ctx=None, keep: Callable | None = None) -> list:
    founds: list = []
    kept = keep or keeps(query)

    def noted(found) -> bool:
        wanted = kept(found)
        founds.extend([found] if wanted else [])
        return wanted

    api.filter(kind_for(query, keep=noted), asked(query), ctx)
    return founds


def census(query: Query, ctx=None) -> Counter:
    return Counter(counted for found in gathered(query, ctx) for counted in (BOOKS, *offers(found)))


def book(uid: str, ctx=None) -> Item | None:
    rows = api.filter(kind_for(Query(), keep=only(uid)), WORD, ctx).rows
    return next((row for row in rows if isinstance(row, Item)), None)
