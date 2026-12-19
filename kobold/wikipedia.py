from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request

from kobold.wikidata import AGENT

ENTITIES = "https://www.wikidata.org/w/api.php"
SITE = "https://{}.wikipedia.org/w/api.php"
TIMEOUT = 20
MOST_ASKED = 6
PER_ASKING = "max"
ASIDE = re.compile(r"\s*\([^)]*\)$")


def http_get(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        return answer.read().decode("utf-8")


def site_of(language: str) -> str:
    return f"{language}wiki"


def articles_url(works: list, languages: tuple) -> str:
    asked = {
        "action": "wbgetentities",
        "ids": "|".join(works),
        "props": "sitelinks",
        "sitefilter": "|".join(site_of(language) for language in languages),
        "format": "json",
    }
    return f"{ENTITIES}?{urllib.parse.urlencode(asked)}"


def articles_of(entity: dict, languages: tuple) -> list:
    links = entity.get("sitelinks", {})
    return [(language, links[site_of(language)]["title"]) for language in languages if site_of(language) in links]


def articles_from(answer: dict, languages: tuple) -> dict:
    return {work: articles_of(entity, languages) for work, entity in answer.get("entities", {}).items()}


def fetch_articles(works: list, languages: tuple, get=http_get) -> dict:
    return articles_from(json.loads(get(articles_url(works, languages))), languages) if works else {}


def linked_url(language: str, title: str, onward: dict) -> str:
    asked = {
        "action": "query",
        "format": "json",
        "generator": "links",
        "titles": title,
        "gplnamespace": 0,
        "gpllimit": PER_ASKING,
        "prop": "description",
        **onward,
    }
    return f"{SITE.format(language)}?{urllib.parse.urlencode(asked)}"


def linked_from(answer: dict) -> list:
    pages = answer.get("query", {}).get("pages", {}).values()
    return sorted((page["title"], page["description"]) for page in pages if page.get("title") and page.get("description"))


def fetch_linked(language: str, title: str, get=http_get) -> list:
    found, onward = [], {}
    for _ in range(MOST_ASKED):
        answer = json.loads(get(linked_url(language, title, onward)))
        found += linked_from(answer)
        onward = answer.get("continue", {})
        if not onward:
            break
    return sorted(dict(found).items())


def plain(title: str) -> str:
    return ASIDE.sub("", title)
