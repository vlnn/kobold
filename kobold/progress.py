from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple

from kobold.paths import sidecar_of
from kobold.timing import timed_call

PERCENT = re.compile(r'\[?"?percent_finished"?\]?\s*=\s*([0-9.]+)')
QUOTED = r'"((?:[^"\\]|\\.)*)"'
# a review may hold a brace: the summary ends at the first } that is outside its strings
SUMMARY = re.compile(r'\[?"?summary"?\]?\s*=\s*\{((?:[^{}"]|"(?:[^"\\]|\\.)*")*)\}', re.S)
STATUS = re.compile(r'\[?"?status"?\]?\s*=\s*"(\w+)"')
RATING = re.compile(r'\[?"?rating"?\]?\s*=\s*(\d+)')
NOTE = re.compile(r'\[?"?note"?\]?\s*=\s*' + QUOTED, re.S)
VALUE = re.compile(r"(=\s*)" + QUOTED, re.S)
ESCAPED = re.compile(r"\\(.)", re.S)
WRITTEN_AS = {"n": "\n", "t": "\t", "r": ""}
WORDS = {"complete": "finished", "abandoned": "abandoned"}


class Progress(NamedTuple):
    percent: float | None
    status: str


class Review(NamedTuple):
    rating: int
    note: str


def percent_in(lua: str) -> float | None:
    found = PERCENT.search(lua)
    return float(found.group(1)) if found else None


def summary_in(lua: str) -> str:
    summary = SUMMARY.search(lua)
    return summary.group(1) if summary else ""


def status_in(lua: str) -> str:
    status = STATUS.search(summary_in(lua))
    return status.group(1) if status else ""


def read_progress(lua: str) -> Progress:
    return Progress(percent_in(lua), status_in(lua))


def as_written(lua_string: str) -> str:
    return ESCAPED.sub(lambda escape: WRITTEN_AS.get(escape.group(1), escape.group(1)), lua_string)


# the stars and the note of KOReader's book status page
# a note may say "rating = 2": what stands in a string is words, not the table's own keys
def values_blanked(lua: str) -> str:
    return VALUE.sub(lambda value: value.group(1) + '"' + " " * len(value.group(2)) + '"', lua)


def read_review(lua: str) -> Review:
    summary = summary_in(lua)
    rating, note = RATING.search(values_blanked(summary)), NOTE.search(summary)
    return Review(int(rating.group(1)) if rating else 0, as_written(note.group(1)) if note else "")


def metadata_of(book: Path) -> Path:
    return sidecar_of(book) / f"metadata{book.suffix}.lua"


@timed_call("progress")
def progress_of(book: Path) -> Progress:
    metadata = metadata_of(book)
    return read_progress(metadata.read_text(encoding="utf-8")) if metadata.is_file() else Progress(None, "")


def read_at(book: Path) -> int | None:
    try:
        return int(metadata_of(book).stat().st_mtime)
    except OSError:
        return None


def label(progress: Progress) -> str:
    if progress.status in WORDS:
        return WORDS[progress.status]
    return f"{int(progress.percent * 100)}%" if progress.percent is not None else ""


def progress_label(book: Path) -> str:
    return label(progress_of(book))
