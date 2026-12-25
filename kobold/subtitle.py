from __future__ import annotations

import posixpath
from pathlib import Path

from hoard.contract import Context, Found

from kobold import lists, ratings
from kobold.genres import genre_of
from kobold.paths import beneath
from kobold.places import NOOK, VAULT
from kobold.progress import progress_label
from kobold.roots import device_root
from kobold.seen import asleep, recall


def vault_folder(found: Found, ctx: Context) -> str:
    locator = found.locator_in(VAULT)
    return posixpath.dirname(beneath(locator, device_root(ctx))) if locator else ""


def first_tag(found: Found) -> str:
    return found.tags[0] if found.tags else ""


def progress_seen(locator: str, ctx: Context) -> str:
    seen = recall(ctx)
    return seen.progress.get(locator, "") if seen else ""


def progress_at(locator: str, ctx: Context) -> str:
    return progress_seen(locator, ctx) if asleep(ctx, NOOK) else progress_label(Path(locator))


def reading(found: Found, ctx: Context) -> str:
    locator = found.locator_in(NOOK)
    return progress_at(locator, ctx) if locator else ""


NEEDS_GENRE = "needs a genre"


def shelf(found: Found, ctx: Context) -> str:
    genre = genre_of(ctx, first_tag(found), vault_folder(found, ctx))
    if genre:
        return genre
    if found.suggested:
        return f"{found.suggested}?"
    return NEEDS_GENRE if found.on(NOOK) else ""


def subtitle(found: Found, ctx: Context) -> str:
    given = ratings.stars(ratings.of(found.entity.id, ctx))
    parts = (shelf(found, ctx), found.places, lists.told(found, ctx), given, reading(found, ctx), *found.entity.fields)
    return " · ".join(part for part in parts if part)
