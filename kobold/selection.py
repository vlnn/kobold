from __future__ import annotations

from collections import Counter
from typing import Callable

from hoard import api
from hoard.contract import Command, Plan, everything
from hoard.items import Item

from kobold import KIND, picks, verbs
from kobold.facts import WINDOW_KIND
from kobold.places import has_genre, offers
from kobold.query import Query

WORD = "found"
BOOKS = "books"


def by_genre(query: Query) -> list:
    return [] if query.untagged is None else [lambda found: has_genre(found) != query.untagged]


# the books picked on the atlas, read once for the whole search
def by_pick(query: Query, ctx) -> list:
    if query.picked is None:
        return []
    among = picks.ids(ctx)
    return [lambda found: picks.is_picked(found, among) == query.picked]


def keeps(query: Query, ctx=None) -> Callable:
    asked_of = [*by_genre(query), *by_pick(query, ctx)]
    return (lambda found: all(test(found) for test in asked_of)) if asked_of else everything


def matches(query: Query, ctx=None) -> Callable:
    kept = keeps(query, ctx)
    return lambda found: all(map(found.on, query.on)) and not any(map(found.on, query.off)) and kept(found)


def only(book: str) -> Callable:
    return lambda found: found.entity.id == book


def kind_for(query: Query, base=WINDOW_KIND, keep: Callable | None = None, ctx=None):
    # an empty verb leaves every row its own default action
    return base._replace(commands={WORD: Command("Find", "", keep or keeps(query, ctx), query.on, query.off)})


def asked(query: Query) -> str:
    return f"{WORD} {query.words}".strip()


def batch(query: Query) -> str:
    return f"batch:{asked(query)}"


def acting_on(query: Query, ctx=None):
    return kind_for(query, KIND, ctx=ctx)


def fixing(keep: Callable):
    def lint(founds, ctx) -> Plan:
        return Plan(tuple(verbs.book_steps([found for found in founds if keep(found)], ctx)))

    return KIND._replace(lint=lint)


def gathered(query: Query, ctx=None, keep: Callable | None = None) -> list:
    founds: list = []
    kept = keep or keeps(query, ctx)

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
