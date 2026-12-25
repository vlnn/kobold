from __future__ import annotations

import json

from kobold import index, pages
from kobold.naming import author_folder

SHOW = "atlas"
PAGE = "atlas.html"
STYLE = "atlas.css"
SCRIPTS = ("atlas_layout.js", "atlas_view.js")
# the vectors More like it goes by; with several models, the one that has placed the most books
SIGNED = """
SELECT id, hex(sig) FROM vectors WHERE sig IS NOT NULL AND model = (
    SELECT model FROM vectors WHERE sig IS NOT NULL GROUP BY model ORDER BY count(*) DESC, model LIMIT 1
)
"""
CAME = "SELECT id, mtime FROM entities"
SIZES = "SELECT id, size FROM entities"
UNPLACED = "{} not placed yet: update the index"
COLOURS = (("genre", "Genre"), ("age", "Age"), ("state", "Read"), ("place", "Place"), ("stars", "Stars"))
ORDERS = (("y", "by year written"), ("m", "by date added"), ("r", "by date read"))
DEPTHS = (
    ("", "flat"),
    ("y", "by year written"),
    ("m", "by date added"),
    ("b", "by file size"),
    ("p", "by how far read"),
    ("k", "by stars"),
    ("o", "by last opened"),
    ("n", "by place in series"),
)
ONLY = (
    ("", "every book"),
    ("odd", "odd genre among its kin"),
    ("twins", "twins"),
    ("path", "read, in order"),
    ("unopened", "unopened ground"),
    ("loved", "five stars"),
)
HOW = (
    "drag to move, scroll to zoom, click a book to keep it or a name to pick its clump, ⌥-drag to pick the books in a box"
    " · lifted off the map: drag to turn, ⇧-drag to move"
)
IN_KOBOLD = "alfred://runtrigger/com.anokhin.kobold/atlas/?argument="


def signatures(ctx) -> dict:
    return {book: signature.lower() for book, signature in index.rows(ctx, SIGNED)}


def came(ctx) -> dict:
    return dict(index.rows(ctx, CAME))


def sizes(ctx) -> dict:
    return dict(index.rows(ctx, SIZES))


def year_of(told: str) -> int:
    return int(told) if told.isdigit() else 0


def surname_of(authors: str) -> str:
    return author_folder(authors).partition(",")[0]


def star(book, signature: str, came_at: float, size: int = 0) -> dict:
    return {
        "i": book.id,
        "t": book.title,
        "a": book.authors,
        "w": surname_of(book.authors),
        "y": year_of(book.year),
        "g": book.genre,
        "s": book.state,
        "c": book.cover,
        "h": signature,
        "m": int(came_at),
        "b": size,
        "l": book.place,
        "p": round(100 * book.progress),
        "k": book.rating,
        "o": int(book.opened_at),
        "n": int(book.number),
        "r": int(book.read_at),
    }


# in the order of the ids: the layout starts from a seed, so the same books make the same map
def stars(shown: list, signed: dict, came_at: dict, sized: dict | None = None) -> list:
    placed = sorted((book for book in shown if book.id in signed), key=lambda book: book.id)
    return [star(book, signed[book.id], came_at.get(book.id) or 0, (sized or {}).get(book.id) or 0) for book in placed]


# JSON in a script element: only a closing tag could end it early
def carried(data: list) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def summed(count: int, unplaced: int) -> str:
    return " · ".join([pages.counted(count, "book"), *([UNPLACED.format(unplaced)] if unplaced else [])])


def chosen_by(name: str, options: tuple) -> str:
    buttons = "".join(f'<button data-{name}="{value}">{label}</button>' for value, label in options)
    return f'<span class="choice" id="{name}">{buttons}</span>'


def picker(name: str, choices: tuple) -> str:
    options = "".join(f'<option value="{value}">{label}</option>' for value, label in choices)
    return f'<select id="{name}">{options}</select>'


# what is lit when not every book is: how many, the way to kobold with them, one book put in the middle, and the way back
def bar() -> str:
    parts = '<span id="told"></span><button id="around"></button><a id="send" href="#">Open in kobold</a><button id="unpick">Clear</button>'
    return f'<div id="lit" hidden data-kobold="{IN_KOBOLD}">{parts}</div>'


def head_of(count: int, unplaced: int) -> str:
    find = '<input id="find" type="search" placeholder="Find a book" autocomplete="off">'
    play = f'<button id="play" title="Watch the library grow">▶</button>{picker("order", ORDERS)}<span id="when"></span>'
    choices = chosen_by("colour", COLOURS) + picker("depth", DEPTHS) + picker("only", ONLY)
    return f"<header>{pages.nav(PAGE)}<small>{summed(count, unplaced)}</small>{find}{choices}{play}</header>"


def body_of(placed: list, unplaced: int, now: float) -> str:
    data = f'<script id="stars" type="application/json">{carried(placed)}</script>'
    made = f"<footer>Made by kobold on {pages.made_on(now)} · {HOW}</footer>"
    return f'{head_of(len(placed), unplaced)}\n<canvas id="sky"></canvas><div id="card" hidden></div>{bar()}\n{made}\n{data}'


def page(placed: list, unplaced: int, now: float) -> str:
    return pages.document("Atlas", STYLE, body_of(placed, unplaced, now), SCRIPTS)


def page_of(shown: list, ctx, now: float) -> str:
    placed = stars(shown, signatures(ctx), came(ctx), sizes(ctx))
    return page(placed, len(shown) - len(placed), now)
