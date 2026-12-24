from __future__ import annotations

import os
from pathlib import Path

from kobold.naming import fat_safe, series_folder_name
from kobold.places import NOOK

TO_LIST = "list"
VIEW = "list"
EVERY = "#*"
LABEL = "To a list…"
FOR_ALL = "To one list…"
NO_LIST = ""
OFF = "Off the list"
NEW = "New list: {}"
TOLD = "list: {}"
ON = "{} · on {}"
TAKEN_OFF = "{} · off the list"
SHOWN_AS = " / "
PICKED = "list.pick"
NUMBERED = " #"


def named(typed: str) -> str:
    parts = (fat_safe(part.strip()) for part in typed.split("/"))
    return "/".join(part for part in parts if part)


def shown(name: str) -> str:
    return name.replace("/", SHOWN_AS)


def series_folder(series: str) -> str:
    return fat_safe(series_folder_name(series)) if series else ""


# a folder of the nook is a list, a folder in it a sublist; the folder a series shares is the series' own, not a list
def of_folder(folder: str, series: str) -> str:
    parts = [part for part in folder.split("/") if part not in ("", ".")]
    return "/".join(parts[:-1] if parts and parts[-1] == series_folder(series) else parts)


def series_named_in(label: str) -> str:
    name, _, _ = label.rpartition(NUMBERED)
    return name or label


def folder_in_nook(locator: str, nook: str) -> str:
    return Path(os.path.relpath(os.path.dirname(locator), nook)).as_posix()


def of_found(found, ctx) -> str:
    locator = found.locator_in(NOOK)
    return of_folder(folder_in_nook(locator, ctx.roots_of(NOOK)[0]), series_named_in(found.entity.fields[1])) if locator else NO_LIST


def told(found, ctx) -> str:
    name = of_found(found, ctx)
    return TOLD.format(shown(name)) if name else ""


def said(message: str, name: str) -> str:
    return ON.format(message, shown(name)) if name else TAKEN_OFF.format(message)


def pick_file(ctx) -> Path:
    return Path(ctx.data) / PICKED


# the picker says where to, the verb that follows reads it: a verb is given books only
def pick(name: str, ctx) -> None:
    pick_file(ctx).parent.mkdir(parents=True, exist_ok=True)
    pick_file(ctx).write_text(name, encoding="utf-8")


def picked(ctx) -> str:
    try:
        return named(pick_file(ctx).read_text(encoding="utf-8"))
    except OSError:
        return NO_LIST


def view_for(book: str) -> str:
    return f"{VIEW} #{book}"


def view_for_all(typed: str) -> str:
    return f"{VIEW} {EVERY} {typed.strip()}".strip()


def is_view(view: str) -> bool:
    return view.split()[:1] == [VIEW]
