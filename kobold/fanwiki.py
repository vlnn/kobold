from __future__ import annotations

import json
import plistlib
import re
import urllib.parse
from pathlib import Path

from kobold.wikipedia import http_get

FANDOM = "https://{}.fandom.com/api.php"
PATHS = ("/api.php", "/w/api.php")
PER_ASKING = 50
LONGEST = 300
SHORTCUTS = (".webloc", ".url")
ADDRESS = re.compile(r"https?://[^\s\"'<>]+")
ARTICLES = ("the ", "a ", "an ")
REFERENCE = re.compile(r"<ref\b[^>]*/>|<ref\b[^>]*>.*?</ref\s*>|<!--.*?-->", re.S)
TAG = re.compile(r"<[^>]+>")
ATTACHED = re.compile(r"\[\[\s*(?:File|Image|Category|[a-z]{2,3}(?:-[a-z]+)?)\s*:[^\[\]]*(?:\[\[[^\]]*\]\][^\[\]]*)*\]\]", re.I)
LINK = re.compile(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]")
OUTSIDE = re.compile(r"\[https?://\S+\s*([^\]]*)\]")
SOUNDED = re.compile(r"\s*\((?=[^)]*[/\[ˈ])[^)]*\)")
QUOTES = re.compile(r"'{2,}")
SENTENCE_END = re.compile(r"(?<=[.!?])[\"”’)]?\s+(?=[A-ZА-ЯІЇЄҐ\"“])")
SIGNPOST = re.compile(r"\{\{\s*(?:disambig|dab)|may refer to|multiple meanings|можливі значення|может означать", re.I)
NOT_PROSE = ("*", "#", "=", ":", ";", "{|", "|", "!", "__")


def slug(name: str) -> str:
    lowered = name.casefold().strip()
    bare = next((lowered[len(article) :] for article in ARTICLES if lowered.startswith(article)), lowered)
    return "".join(letter for letter in bare if letter.isascii() and letter.isalnum())


def guesses_for(*names: str) -> list:
    return [FANDOM.format(guess) for guess in dict.fromkeys(slug(name) for name in names) if guess]


def apis_at(address: str) -> list:
    found = urllib.parse.urlsplit(address if "//" in address else f"https://{address}")
    return [f"{found.scheme}://{found.netloc}{path}" for path in PATHS] if found.netloc else []


def address_in(shortcut: Path) -> str:
    raw = shortcut.read_bytes()
    if shortcut.suffix.lower() == ".webloc":
        try:
            return str(plistlib.loads(raw).get("URL", ""))
        except (plistlib.InvalidFileException, ValueError):
            return ""
    found = ADDRESS.search(raw.decode("utf-8", "replace"))
    return found.group(0) if found else ""


def site_url(api: str) -> str:
    return f"{api}?action=query&meta=siteinfo&siprop=general&format=json"


def site_named(api: str, get=http_get) -> str:
    try:
        return json.loads(get(site_url(api))).get("query", {}).get("general", {}).get("sitename", "")
    except (OSError, ValueError):
        return ""


def intros_url(api: str, titles: list) -> str:
    asked = {
        "action": "query",
        "format": "json",
        "titles": "|".join(titles),
        "redirects": 1,
        "prop": "revisions",
        "rvprop": "content",
        "rvslots": "main",
        "rvsection": 0,
    }
    return f"{api}?{urllib.parse.urlencode(asked)}"


def asked_as(query: dict) -> dict:
    steps = [*query.get("normalized", ()), *query.get("redirects", ())]
    forward = {step["from"]: step["to"] for step in steps}

    def landed(title: str) -> str:
        seen = set()
        while title in forward and title not in seen:
            seen.add(title)
            title = forward[title]
        return title

    return landed


def wikitext_of(page: dict) -> str:
    revision = next(iter(page.get("revisions", ())), {})
    return revision.get("slots", {}).get("main", {}).get("*", revision.get("*", ""))


def intros_from(answer: dict, titles: list) -> dict:
    query = answer.get("query", {})
    written = {page["title"]: wikitext_of(page) for page in query.get("pages", {}).values() if "missing" not in page and page.get("title")}
    landed = asked_as(query)
    return {title: (landed(title), written[landed(title)]) for title in titles if written.get(landed(title))}


def batches(titles: list) -> list:
    return [titles[at : at + PER_ASKING] for at in range(0, len(titles), PER_ASKING)]


def fetch_intros(api: str, titles: list, get=http_get) -> dict:
    found = {}
    for batch in batches(titles):
        found.update(intros_from(json.loads(get(intros_url(api, batch))), batch))
    return found


def without_templates(text: str) -> str:
    kept, depth, at = [], 0, 0
    while at < len(text):
        pair = text[at : at + 2]
        if pair == "{{":
            depth, at = depth + 1, at + 2
        elif pair == "}}" and depth:
            depth, at = depth - 1, at + 2
        else:
            if not depth:
                kept.append(text[at])
            at += 1
    return "".join(kept)


def readable(wikitext: str) -> str:
    bare = ATTACHED.sub("", TAG.sub("", REFERENCE.sub("", without_templates(wikitext))))
    return SOUNDED.sub("", QUOTES.sub("", OUTSIDE.sub(r"\1", LINK.sub(r"\1", bare))))


def is_prose(line: str) -> bool:
    return bool(line) and not line.startswith(NOT_PROSE)


def is_signpost(wikitext: str) -> bool:
    return bool(SIGNPOST.search(wikitext))


def first_sentence(wikitext: str) -> str:
    if is_signpost(wikitext):
        return ""
    lines = (" ".join(line.split()) for line in readable(wikitext).splitlines())
    opening = next((line for line in lines if is_prose(line)), "")
    sentence = SENTENCE_END.split(opening, maxsplit=1)[0]
    return sentence if len(sentence) <= LONGEST else f"{sentence[:LONGEST].rsplit(' ', 1)[0]}…"
