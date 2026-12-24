from __future__ import annotations

import os
import shutil
import time

from hoard import api
from hoard.contract import Context
from hoard.items import Item

from kobold import KIND, demo, demobooks, opened

SWITCH = "demo"
CACHE = "alfred_workflow_cache"
ENTERED = "Demo library: {} classics on a made-up reader · type demo and ↩ to leave"
LEFT = "Demo library: left · your own books are back"


def settings_in(environ) -> Context:
    data, cache = environ[demo.DATA], environ[CACHE]
    os.makedirs(data, exist_ok=True)
    os.makedirs(cache, exist_ok=True)
    return Context(data=data, cache=cache, config=dict(environ))


def no_follow_up(_query: str) -> None:
    return None


def acted(verb: str, arg: str, ctx) -> None:
    api.act(KIND, verb, [arg], ctx, follow_up=no_follow_up)


def book_called(title: str, ctx) -> Item:
    return next(row for row in api.filter(KIND, title, ctx).rows if isinstance(row, Item) and row.title == title)


def genre_choice(book: Item, genre: str, ctx):
    return next(row for row in api.filter(KIND, f"tag #{book.id} {genre}", ctx).rows if row.title == genre)


def tag(title: str, genre: str, ctx) -> None:
    acted("set_tag", genre_choice(book_called(title, ctx), genre, ctx).id, ctx)


def tag_the_picked(ctx) -> None:
    for book in demobooks.BOOKS:
        if book.genre:
            tag(book.title, book.genre, ctx)


def finish(title: str, ctx) -> None:
    acted("done", book_called(title, ctx).id, ctx)


def note_the_opened(ctx, now: float) -> None:
    for title, hours in demobooks.OPENED_HOURS_AGO.items():
        opened.note(book_called(title, ctx).id, ctx, at=int(now - hours * demobooks.HOUR))


def stage(ctx, now: float | None = None) -> None:
    api.update(KIND, ctx)
    tag_the_picked(ctx)
    finish(demobooks.FINISHED, ctx)
    note_the_opened(ctx, time.time() if now is None else now)


def cleared(environ) -> str:
    folder = demo.folder_of(environ)
    shutil.rmtree(folder, ignore_errors=True)
    return folder


def enter(environ) -> str:
    demobooks.lay_out(cleared(environ))
    demo.mark(environ)
    demo.redirect(environ)
    stage(settings_in(environ))
    return ENTERED.format(sum(bool(book.title) for book in demobooks.BOOKS))


def leave(environ) -> str:
    demo.restore(environ)
    cleared(environ)
    return LEFT


def switch(environ=os.environ) -> str:
    return leave(environ) if demo.is_on(environ) else enter(environ)
