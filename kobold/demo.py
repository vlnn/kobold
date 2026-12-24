from __future__ import annotations

import json
import os

from hoard.alfred.settings import data_folder

KIND_NAME = "kobold"
FOLDER = "demo"
MARKER = "on"
LEFT = "KOBOLD_DEMO_LEFT"
DATA = "alfred_workflow_data"
PLACES = {
    "KOBOLD_ROOT": "kobo",
    "KOBOLD_SOURCES": "library",
    "KOBOLD_INBOXES": "downloads",
    DATA: "data",
    "alfred_workflow_cache": "cache",
}
GENRES = (
    "drama",
    "fiction/adventure",
    "fiction/classics",
    "fiction/fantasy",
    "fiction/historical",
    "fiction/horror",
    "fiction/mystery",
    "fiction/sci-fi",
    "nonfiction/philosophy",
    "nonfiction/science",
    "poetry",
)
FIXED = {"KOBOLD_KEEP_VAULT": "", "KOBOLD_DICTIONARIES": "0", "KOBOLD_GENRES": "\n".join(GENRES)}
SIGN = "demo library"


def is_redirected(environ) -> bool:
    return LEFT in environ


def restore(environ) -> None:
    for name, value in json.loads(environ.pop(LEFT, "{}")).items():
        if value is None:
            environ.pop(name, None)
        else:
            environ[name] = value


def real(environ) -> dict:
    settings = dict(environ)
    restore(settings)
    return settings


def real_data(environ) -> str:
    return data_folder(real(environ), KIND_NAME)


def folder_of(environ) -> str:
    return os.path.join(real_data(environ), FOLDER)


def marker_of(environ) -> str:
    return os.path.join(folder_of(environ), MARKER)


def is_on(environ) -> bool:
    return is_redirected(environ) or os.path.isfile(marker_of(environ))


def mark(environ) -> None:
    os.makedirs(folder_of(environ), exist_ok=True)
    with open(marker_of(environ), "w", encoding="utf-8"):
        pass


def unmark(environ) -> None:
    if os.path.isfile(marker_of(environ)):
        os.remove(marker_of(environ))


def places_in(folder: str) -> dict:
    return {**{name: os.path.join(folder, inside) for name, inside in PLACES.items()}, **FIXED}


def redirect(environ) -> None:
    if is_redirected(environ) or not is_on(environ):
        return
    settings = places_in(folder_of(environ))
    left = {name: environ.get(name) for name in settings}
    environ.update(settings)
    environ[LEFT] = json.dumps(left)


def sign(environ=os.environ) -> str:
    return SIGN if is_redirected(environ) else ""
