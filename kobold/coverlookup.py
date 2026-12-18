from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, NamedTuple

from kobold.cyrillic import is_cyrillic

SEARCH = "https://openlibrary.org/search.json"
WIKI = "https://{}.wikipedia.org/w/api.php"
WIKI_LIMIT = 4
PICTURE = "https://covers.openlibrary.org/b/id/{}-L.jpg?default=false"
FIELDS = "key,title,author_name,cover_i"
AGENT = "kobold (https://github.com/vlnn/kobold)"
TIMEOUT = 10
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


def wiki_url(language: str, title: str, authors: str) -> str:
    asked = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": f"{title} {first_author(authors)}".strip(),
        "gsrlimit": WIKI_LIMIT,
        "prop": "pageimages|description",
        "piprop": "original",
        "pilicense": "any",
    }
    return f"{WIKI.format(language)}?{urllib.parse.urlencode(asked)}"


def wiki_candidates(payload: dict, language: str) -> list:
    pages = sorted(payload.get("query", {}).get("pages", {}).values(), key=lambda page: page.get("index", 0))
    return [
        Candidate(f"Wikipedia ({language})", page.get("title", ""), page.get("description", ""), page["original"]["source"])
        for page in pages
        if page.get("original", {}).get("source")
    ]


def languages_for(title: str) -> tuple:
    return ("uk", "ru", "en") if is_cyrillic(title) else ("en",)


def in_wikipedia(language: str, title: str, authors: str) -> list:
    try:
        return wiki_candidates(json.loads(fetched(wiki_url(language, title, authors))), language)
    except (OSError, ValueError):
        return []


def wiki_searched(title: str, authors: str) -> list:
    languages = languages_for(title)
    with ThreadPoolExecutor(len(languages)) as pool:
        found = pool.map(lambda language: in_wikipedia(language, title, authors), languages)
        return [candidate for candidates in found for candidate in candidates]


class Lookups(NamedTuple):
    search: Callable = searched
    picture: Callable = fetched
    more: Callable = wiki_searched


def names(authors: str) -> set:
    return {word for word in words(authors) if len(word) >= SHORT}


def is_same_book(candidate: Candidate, title: str, authors: str) -> bool:
    return words(candidate.title) == words(title) and bool(names(candidate.authors) & names(authors))
