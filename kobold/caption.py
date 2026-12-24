from __future__ import annotations

import os

from kobold import demo

FILE = "caption.txt"
BAND = "caption"
SHEET = "captionsheet"
FIELD = "captionfield"
PLACE = {"region": "top"}
SIZE = 22
INK = "#ffffff"
PAPER = "#000000d9"
PLATE = "#00000080"
EXAMPLE = "just one more kobold feature..."
KEYS = "↩ shows it under the list · an empty line takes it off · ⎋ leaves it as it is"
LARGE = {"size": SIZE, "weight": "semibold"}


def path_in(environ) -> str:
    return os.path.join(demo.folder_of(environ), FILE)


def kept(environ=os.environ) -> str:
    try:
        with open(path_in(environ), encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return ""


def forget(path: str) -> None:
    if os.path.isfile(path):
        os.remove(path)


def write(text: str, path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def keep(text: str, environ=os.environ) -> str:
    said = text.strip()
    if said:
        write(said, path_in(environ))
    else:
        forget(path_in(environ))
    return said


def line(text: str) -> dict:
    return {"type": "label", "text": text, "colour": INK, "font": LARGE, "textalign": "centre", "linebreak": "truncatemiddle"}


# a stack is the size of its child and the padding: the plate is as wide as the words
def plate(text: str) -> dict:
    return {"type": "view", "layout": "stack", "padding": 10, "cornerradius": 12, "background": PLATE, "components": [line(text)]}


# the band is replaced whole, never updated: a hidden component keeps its room, an empty view takes none.
# an inline view centres a child narrower than itself, at the child's own size
def band(text: str) -> dict:
    empty = {"id": BAND, "type": "view", "constraints": PLACE}
    return {**empty, "layout": "inline", "padding": 8, "components": [plate(text)]} if text else empty


def shown(text: str) -> dict:
    return {"replace": {"ids": {BAND: band(text)}}}


def handed_over() -> dict:
    return {"type": "script", "src": "scripts/window", "async": True, "args": ["captioned", f"{{value:{FIELD}.text}}"]}


def field(text: str) -> dict:
    return {
        "id": FIELD,
        "type": "textfield",
        "text": text,
        "placeholder": EXAMPLE,
        "focus": True,
        "focusring": False,
        "bordered": False,
        "background": None,
        "colour": INK,
        "font": LARGE,
        "constraints": {"region": "centre", "size": {"width": 680}},
        "events": [{"triggers": "actioned", "action": handed_over()}],
    }


def keys() -> dict:
    return {"type": "label", "text": KEYS, "colour": "secondaryLabelColor", "font": {"size": 11}, "constraints": {"region": "bottom"}}


def closing() -> dict:
    return {"sheet": {"close": SHEET}}


# the root view closes the window on ⎋; the deepest view that names a key wins it
def sheet_root(text: str) -> dict:
    return {
        "type": "view",
        "layout": "border",
        "padding": 24,
        "spacing": 12,
        "appearance": "dark",
        "background": PAPER,
        "shortcuts": [{"shortcut": "⎋", "action": {"type": "json", "src": closing()}}],
        "components": [field(text), keys()],
    }


def asking(text: str) -> dict:
    return {"sheet": {"id": SHEET, "closeonescape": True, "root": sheet_root(text)}}
