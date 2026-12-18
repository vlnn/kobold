from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, NamedTuple

from kobold.cyrillic import is_cyrillic

SITE = "https://openlibrary.org"
SEARCH = f"{SITE}/search.json"
MOST_EDITIONS = 100
YEAR = re.compile(r"\d{4}")
MARC_LENGTH = 3
MARC = {
    "en": "eng", "uk": "ukr", "ru": "rus", "de": "ger", "fr": "fre", "es": "spa", "it": "ita", "pl": "pol",
    "pt": "por", "nl": "dut", "cs": "cze", "sv": "swe", "ja": "jpn", "zh": "chi", "be": "bel",
}  # fmt: skip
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
    key: str = ""
    language: str = ""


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
        Candidate(
            "Open Library", doc.get("title", ""), ", ".join(doc.get("author_name", ())), PICTURE.format(doc["cover_i"]), doc.get("key", "")
        )
        for doc in payload.get("docs", ())
        if doc.get("cover_i")
    ]


def fetched(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        return answer.read()


def searched(title: str, authors: str) -> list:
    return candidates_from(json.loads(fetched(search_url(title, authors))))


def marc_code(language: str) -> str:
    tag = language.strip().lower().replace("_", "-").split("-")[0]
    return tag if len(tag) == MARC_LENGTH else MARC.get(tag, "")


def preferred(title: str, language: str = "") -> tuple:
    declared = marc_code(language)
    if declared:
        return (declared,)
    return ("ukr", "rus") if is_cyrillic(title) else ("eng",)


def editions_url(work: str) -> str:
    return f"{SITE}{work}/editions.json?limit={MOST_EDITIONS}"


def first_cover(edition: dict) -> int:
    return next((cover for cover in edition.get("covers") or () if isinstance(cover, int) and cover > 0), 0)


def tongue(edition: dict) -> str:
    return next((language.get("key", "").rsplit("/", 1)[-1] for language in edition.get("languages") or ()), "")


def year_of(edition: dict) -> str:
    found = YEAR.search(str(edition.get("publish_date", "")))
    return found.group(0) if found else ""


def printed(edition: dict) -> str:
    publisher = next(iter(edition.get("publishers") or ()), "")
    return " · ".join(part for part in (publisher, year_of(edition), tongue(edition)) if part)


def edition_candidate(edition: dict) -> Candidate:
    picture = PICTURE.format(first_cover(edition))
    return Candidate("Open Library", edition.get("title", ""), printed(edition), picture, edition.get("key", ""), tongue(edition))


def own_first(wanted: tuple):
    return lambda edition: (tongue(edition) not in wanted, -int(year_of(edition) or 0))


def once_each(candidates: list) -> list:
    return list({candidate.url: candidate for candidate in reversed(candidates)}.values())[::-1]


def editions_from(payload: dict, wanted: tuple) -> list:
    covered = [edition for edition in payload.get("entries", ()) if first_cover(edition)]
    return once_each([edition_candidate(edition) for edition in sorted(covered, key=own_first(wanted))])


def editions_of(work: str, wanted: tuple) -> list:
    return editions_from(json.loads(fetched(editions_url(work))), wanted) if work else []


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
    editions: Callable = editions_of


def names(authors: str) -> set:
    return {word for word in words(authors) if len(word) >= SHORT}


def is_same_book(candidate: Candidate, title: str, authors: str) -> bool:
    return words(candidate.title) == words(title) and bool(names(candidate.authors) & names(authors))
