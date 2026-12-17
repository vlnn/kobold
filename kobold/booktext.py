from __future__ import annotations

import re
import zipfile
from html import unescape
from pathlib import Path

MARKUP = (".xhtml", ".html", ".htm")
DECLARED = re.compile(rb'encoding=["\']([\w-]+)["\']')
TAG = re.compile(r"<[^>]*>")
UNSEEN = re.compile(r"<(script|style|binary|description)\b.*?</\1>", re.DOTALL | re.IGNORECASE)
SPACES = re.compile(r"\s+")


def decoded(raw: bytes) -> str:
    declared = DECLARED.search(raw[:200])
    encoding = declared.group(1).decode("ascii") if declared else "utf-8"
    try:
        return raw.decode(encoding, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")


def zipped_documents(path: Path) -> list:
    with zipfile.ZipFile(path) as archive:
        return [decoded(archive.read(name)) for name in archive.namelist() if name.lower().endswith(MARKUP)]


def documents(path: Path) -> list:
    if path.suffix.lower() == ".epub":
        return zipped_documents(path)
    if path.suffix.lower() in (".fb2", *MARKUP):
        return [decoded(path.read_bytes())]
    return []


def plain(markup: str) -> str:
    return SPACES.sub(" ", unescape(TAG.sub(" ", UNSEEN.sub(" ", markup)))).strip()


def text_of(path: Path) -> str:
    return " ".join(plain(document) for document in documents(path))
