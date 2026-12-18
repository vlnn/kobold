from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from typing import Callable, NamedTuple

SEARCH = "https://openlibrary.org/search.json"
PICTURE = "https://covers.openlibrary.org/b/id/{}-L.jpg"
FIELDS = "key,title,author_name,cover_i"
AGENT = "kobold (https://github.com/vlnn/kobold)"
TIMEOUT = 15
LIMIT = 6
WORD = re.compile(r"\w+")
SHORT = 3


class Candidate(NamedTuple):
    source: str
    title: str
    authors: str
    url: str


def words(text: str) -> list:
    return WORD.findall(text.casefold())


def first_author(authors: str) -> str:
    return authors.split(";")[0].strip()


def search_url(title: str, authors: str) -> str:
    asked = {"title": title, "fields": FIELDS, "limit": LIMIT}
    if first_author(authors):
        asked["author"] = " ".join(words(first_author(authors)))
    return f"{SEARCH}?{urllib.parse.urlencode(asked)}"


def candidates_from(payload: dict) -> list:
    return [
        Candidate("Open Library", doc.get("title", ""), ", ".join(doc.get("author_name", ())), PICTURE.format(doc["cover_i"]))
        for doc in payload.get("docs", ())
        if doc.get("cover_i")
    ]


def fetched(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        return answer.read()


def searched(title: str, authors: str) -> list:
    return candidates_from(json.loads(fetched(search_url(title, authors))))


class Lookups(NamedTuple):
    search: Callable = searched
    picture: Callable = fetched


def names(authors: str) -> set:
    return {word for word in words(authors) if len(word) >= SHORT}


def is_same_book(candidate: Candidate, title: str, authors: str) -> bool:
    return words(candidate.title) == words(title) and bool(names(candidate.authors) & names(authors))
