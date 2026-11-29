from __future__ import annotations

import os
import posixpath
from collections import Counter

from hoard.contract import Context

from kobold import index
from kobold.lint import ancestors
from kobold.paths import SIDECAR_SUFFIX, beneath, nfc
from kobold.places import VAULT
from kobold.roots import device_root

BOOKS = "SELECT locator FROM sightings WHERE storage = ? AND locator IS NOT NULL"


def vault_paths(ctx: Context) -> list[str]:
    root = device_root(ctx)
    return [nfc(path) for (locator,) in index.rows(ctx, BOOKS, (VAULT,)) if (path := beneath(locator, root))]


def is_shelf(entry: os.DirEntry) -> bool:
    return entry.is_dir() and not entry.name.startswith(".") and not entry.name.endswith(SIDECAR_SUFFIX)


def shelves_under(root: str) -> list[str]:
    top = nfc(os.path.basename(root))
    return [top, *(f"{top}/{nfc(entry.name)}" for entry in os.scandir(root) if is_shelf(entry))]


def shelf_folders(ctx: Context) -> set[str]:
    return {folder for root in ctx.roots_of(VAULT) if os.path.isdir(root) for folder in shelves_under(root)}


def book_folders(ctx: Context) -> set[str]:
    return {folder for lying_in in books_by_folder(ctx) for folder in ancestors(lying_in)}


def vault_folders(ctx: Context) -> set[str]:
    return book_folders(ctx) | shelf_folders(ctx)


def vault_names(ctx: Context) -> list[str]:
    return [posixpath.basename(path) for path in vault_paths(ctx)]


def books_by_folder(ctx: Context) -> Counter:
    return Counter(posixpath.dirname(path) for path in vault_paths(ctx))
