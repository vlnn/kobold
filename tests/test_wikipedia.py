import json
from urllib.parse import parse_qs, urlparse

import pytest

from kobold import wikipedia

SITELINKS = {
    "entities": {
        "Q135215": {"sitelinks": {"enwiki": {"title": "I, Claudius"}, "ruwiki": {"title": "Я, Клавдий (книга)"}}},
        "Q9": {"sitelinks": {}},
    },
    "success": 1,
}
FIRST = {
    "continue": {"gplcontinue": "167245|0|Consumer_Price_Index", "continue": "gplcontinue||"},
    "query": {
        "pages": {
            "2078405": {"title": "Athenodorus Cananites", "description": "Greek Stoic philosopher (c. 74 BC – 7 AD)"},
            "1116517": {"title": "Agrippinilla"},
            "295223": {"title": "Capri", "description": "Island in the Tyrrhenian Sea, Italy"},
        }
    },
}
SECOND = {
    "query": {"pages": {"1": {"title": "Sejanus", "description": "Roman soldier"}, "295223": {"title": "Capri", "description": "Island"}}}
}


def asked(url: str) -> dict:
    return {key: value[0] for key, value in parse_qs(urlparse(url).query).items()}


def test_the_articles_of_several_works_are_asked_for_at_once():
    url = wikipedia.articles_url(["Q135215", "Q9"], ("uk", "en"))
    assert asked(url)["ids"] == "Q135215|Q9" and asked(url)["sitefilter"] == "ukwiki|enwiki", "one question for every work and language"


def test_each_work_gives_its_articles_in_the_order_of_the_languages():
    assert wikipedia.articles_from(SITELINKS, ("ru", "uk", "en")) == {
        "Q135215": [("ru", "Я, Клавдий (книга)"), ("en", "I, Claudius")],
        "Q9": [],
    }, "a language without an article is left out, a work without any has none"


def test_no_works_is_no_question():
    def never(url):
        raise AssertionError("nothing to ask about")

    assert wikipedia.fetch_articles([], ("en",), get=never) == {}, "an empty list asks nothing"


def test_pages_without_a_description_are_left_out():
    assert wikipedia.linked_from(FIRST) == [
        ("Athenodorus Cananites", "Greek Stoic philosopher (c. 74 BC – 7 AD)"),
        ("Capri", "Island in the Tyrrhenian Sea, Italy"),
    ], "a line about the page is the whole point"


def test_a_long_list_of_links_is_read_to_its_end():
    urls = []

    def get(url):
        urls.append(url)
        return json.dumps(FIRST if len(urls) == 1 else SECOND)

    found = wikipedia.fetch_linked("en", "I, Claudius", get=get)
    assert [title for title, _ in found] == ["Athenodorus Cananites", "Capri", "Sejanus"], "both answers, each page once"
    assert asked(urls[1])["gplcontinue"] == "167245|0|Consumer_Price_Index", "the second question goes on from where the first stopped"
    assert urlparse(urls[0]).netloc == "en.wikipedia.org" and asked(urls[0])["titles"] == "I, Claudius", "asked of the article's own wiki"


def test_an_answer_that_never_ends_is_given_up_on():
    asked_times = []

    def get(url):
        asked_times.append(url)
        return json.dumps(FIRST)

    wikipedia.fetch_linked("en", "I, Claudius", get=get)
    assert len(asked_times) == wikipedia.MOST_ASKED, "a wiki that keeps saying there is more is not followed for ever"


@pytest.mark.parametrize(
    ("title", "expected"),
    [("Aquila (Roman)", "Aquila"), ("Clemens (impostor)", "Clemens"), ("Capri", "Capri"), ("I, Claudius (TV series)", "I, Claudius")],
)
def test_what_tells_one_page_from_another_is_not_part_of_the_name(title, expected):
    assert wikipedia.plain(title) == expected, f"{title} should be looked for as {expected}"
