from __future__ import annotations

import re

ORDER_PREFIX = re.compile(r"^\d+_")
NOOK = "nook"
SET_ASIDE = {"_trash", "_dups"}
GENRE_DEPTH = 2
UNCLASSIFIED_FOLDERS = {NOOK, "inbox", "archives", "system_files", "_inbox", "_dups", "_trash", "_broken"}
STOPWORDS = {"of", "the", "a", "an", "and", "in", "on", "to", "for", "it", "is", "at", "with", "from"}


def folder_slug(name: str) -> str:
    return ORDER_PREFIX.sub("", name).lower()


def is_nook(name: str) -> bool:
    return folder_slug(name) == NOOK


def is_vault_folder(name: str) -> bool:
    return not (name.startswith(".") or name in SET_ASIDE or is_nook(name))


def looks_like_person(name: str) -> bool:
    tokens = name.split()
    return 2 <= len(tokens) <= 3 and all(t[0].isupper() for t in tokens) and not any(t.lower() in STOPWORDS for t in tokens)


def is_author_folder(name: str) -> bool:
    return ", " in name or looks_like_person(name)


def genre_segments(parts: list[str]) -> list[str]:
    segments = []
    for part in parts[:GENRE_DEPTH]:
        if is_author_folder(part):
            break
        segments.append(folder_slug(part))
    return segments


def parts_of(folder: str) -> list[str]:
    return [p for p in folder.split("/") if p not in (".", "")]


def genre_from_folder(folder: str) -> str:
    parts = parts_of(folder)
    if not parts or folder_slug(parts[0]) in UNCLASSIFIED_FOLDERS:
        return ""
    return "/".join(genre_segments(parts))


def is_genre_shelf(folder: str) -> bool:
    return 0 < len(parts_of(folder)) == len(parts_of(genre_from_folder(folder)))
