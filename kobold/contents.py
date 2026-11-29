from __future__ import annotations

from typing import NamedTuple

from kobold import index
from kobold.model import Book

DESCRIBED = ("Title", "Authors", "Series", "Year")
SUBJECTS, DESCRIPTION, TEXT = "Subjects", "Description", "Text"
LABELS = (*DESCRIBED, SUBJECTS, DESCRIPTION, TEXT)
SEPARATOR = "; "
EVIDENCE = "SELECT evidence FROM entities WHERE id = ?"


class Contents(NamedTuple):
    subjects: tuple = ()
    description: str = ""
    sample: str = ""


def of(book: Book) -> Contents:
    return Contents(tuple(book.subjects), book.description, book.sample)


def labelled(lines) -> str:
    return "\n".join(f"{label}: {value}" for label, value in lines if value)


def as_text(contents: Contents) -> str:
    return labelled(((SUBJECTS, SEPARATOR.join(contents.subjects)), (DESCRIPTION, contents.description), (TEXT, contents.sample)))


def sections(text: str) -> dict:
    found: dict = {}
    current = None
    for line in text.split("\n"):
        label, colon, value = line.partition(": ")
        if colon and label in LABELS:
            current, found[label] = label, value
        elif current:
            found[current] = f"{found[current]} {line.strip()}"
    return found


def of_text(text: str) -> Contents:
    read = sections(text)
    subjects = tuple(subject for subject in read.get(SUBJECTS, "").split(SEPARATOR) if subject)
    return Contents(subjects, read.get(DESCRIPTION, ""), read.get(TEXT, ""))


def evidence_of(entity_id: str, ctx) -> str:
    rows = index.rows(ctx, EVIDENCE, (entity_id,))
    return rows[0][0] or "" if rows else ""


def stored(entity_id: str, ctx) -> Contents:
    return of_text(evidence_of(entity_id, ctx))
