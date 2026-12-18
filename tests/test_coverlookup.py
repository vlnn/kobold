from urllib.parse import parse_qs, urlparse

import pytest

from kobold import coverlookup
from kobold.coverlookup import Candidate

ANSWER = {
    "docs": [
        {"author_name": ["Robert Graves"], "cover_i": 14656260, "key": "/works/OL5036952W", "title": "I, Claudius"},
        {"author_name": ["Robert Graves"], "key": "/works/OL1W", "title": "I, Claudius"},
        {"cover_i": 94267, "key": "/works/OL7708514W", "title": "I, Claudius & Claudius the God"},
    ]
}


def cover(number: int) -> str:
    return f"https://covers.openlibrary.org/b/id/{number}-L.jpg?default=false"


def asked(title: str, authors: str) -> dict:
    return {key: value[0] for key, value in parse_qs(urlparse(coverlookup.search_url(title, authors)).query).items()}


@pytest.mark.parametrize(
    ("authors", "author"),
    [
        ("Graves, Robert", "graves robert"),
        ("Samuel R. Delany", "samuel r delany"),
        ("Дік, Філіп; Желязни, Роджер", "дік філіп"),
        ("", None),
    ],
)
def test_the_search_asks_by_title_and_the_first_authors_name_words(authors, author):
    query = asked("I, Claudius", authors)
    assert query["title"] == "I, Claudius", "the title should be asked as it is"
    assert query.get("author") == author, f"the author words should be {author!r}"


def test_an_answer_gives_a_candidate_for_each_work_with_a_cover():
    found = coverlookup.candidates_from(ANSWER)
    assert found == [
        Candidate("Open Library", "I, Claudius", "Robert Graves", cover(14656260), "/works/OL5036952W"),
        Candidate("Open Library", "I, Claudius & Claudius the God", "", cover(94267), "/works/OL7708514W"),
    ], "works without a cover are left out, a missing author is no author, and each keeps its key for its editions"


@pytest.mark.parametrize(
    ("title", "authors", "same", "why"),
    [
        ("I, Claudius", "Graves, Robert", True, "title and a name agree"),
        ("i claudius", "Robert von Ranke Graves", True, "case and punctuation do not matter"),
        ("I, Claudius", "Mortimer, John", False, "it is someone else's book"),
        ("Claudius the God", "Graves, Robert", False, "it is another title"),
        ("I, Claudius", "", False, "a book without an author cannot be told apart"),
    ],
)
def test_a_candidate_is_the_same_book_only_when(title, authors, same, why):
    candidate = Candidate("Open Library", "I, Claudius", "Robert Graves", "u")
    assert coverlookup.is_same_book(candidate, title, authors) == same, f"same book: {same} because {why}"


WIKI_ANSWER = {
    "query": {
        "pages": {
            "8333783": {"title": "I, Claudius (film)", "index": 3, "original": {"source": "film.jpg"}, "description": "British film"},
            "167245": {
                "title": "I, Claudius",
                "index": 1,
                "original": {"source": "novel.jpg"},
                "description": "1934 novel by Robert Graves",
            },
            "99": {"title": "Robert Graves", "index": 2},
        }
    }
}


def test_wikipedia_pages_with_a_picture_become_candidates_in_search_order():
    assert coverlookup.wiki_candidates(WIKI_ANSWER, "en") == [
        Candidate("Wikipedia (en)", "I, Claudius", "1934 novel by Robert Graves", "novel.jpg"),
        Candidate("Wikipedia (en)", "I, Claudius (film)", "British film", "film.jpg"),
    ], "the best match first, pages without a picture left out, each with what the page is about"


@pytest.mark.parametrize("payload", [{}, {"batchcomplete": ""}, {"query": {}}])
def test_an_empty_wikipedia_answer_gives_no_candidates(payload):
    assert coverlookup.wiki_candidates(payload, "en") == [], "nothing found is an empty list"


@pytest.mark.parametrize(
    ("title", "languages"),
    [("I, Claudius", ("en",)), ("Сімнадцять спалахів весни", ("uk", "ru", "en")), ("Князь Света", ("uk", "ru", "en"))],
)
def test_a_cyrillic_title_is_looked_up_in_the_ukrainian_and_russian_wikipedias_too(title, languages):
    assert coverlookup.languages_for(title) == languages, f"{title} should be asked in {languages}"


def test_wikipedia_is_asked_for_any_picture_by_title_and_author():
    url = urlparse(coverlookup.wiki_url("uk", "Нова", "Ділейні, Семюел"))
    query = {key: value[0] for key, value in parse_qs(url.query).items()}
    assert url.netloc == "uk.wikipedia.org", "each language has its own wiki"
    assert query["gsrsearch"] == "Нова Ділейні, Семюел", "title and first author are the search"
    assert query["pilicense"] == "any", "book covers are non-free pictures, which the default leaves out"


def edition(number: int, title: str, publisher: str = "", date: str = "", covers=None, language: str = "") -> dict:
    told = {
        "key": f"/books/OL{number}M",
        "title": title,
        "publishers": [publisher] if publisher else [],
        "publish_date": date,
        "covers": covers,
    }
    return {**told, "languages": [{"key": f"/languages/{language}"}]} if language else told


EDITIONS = {
    "entries": [
        edition(1, "I, Claudius", "Vintage Books", "1961", [14656260, 6982506], "eng"),
        edition(2, "I, Claudius", "Methuen", "1971", None, "eng"),
        edition(3, "Yo, Claudio", "Alianza Editorial", "1998", [15110476], "spa"),
        edition(4, "I, Claudius", "Books on Tape, Inc.", "March 1, 1993", [-1, 463165]),
        edition(5, "I Claudius", "Penguin Books", "November 1992", [92945], "eng"),
        edition(6, "I, Claudius", covers=[14656260], language="eng"),
    ]
}


def shown(candidates: list) -> list:
    return [(candidate.title, candidate.authors, candidate.language) for candidate in candidates]


def test_each_edition_with_a_cover_is_a_candidate_saying_who_printed_it_when_and_in_what_language():
    assert shown(coverlookup.editions_from(EDITIONS, ("eng",))) == [
        ("I Claudius", "Penguin Books · 1992 · eng", "eng"),
        ("I, Claudius", "Vintage Books · 1961 · eng", "eng"),
        ("Yo, Claudio", "Alianza Editorial · 1998 · spa", "spa"),
        ("I, Claudius", "Books on Tape, Inc. · 1993", ""),
    ], "the book's own language first, newest first within it; no cover, no row; the same picture once"


def test_another_language_puts_its_editions_first():
    assert shown(coverlookup.editions_from(EDITIONS, ("spa",)))[0] == ("Yo, Claudio", "Alianza Editorial · 1998 · spa", "spa"), (
        "a Spanish book should be offered its Spanish cover before the rest"
    )


def test_an_edition_shows_its_first_real_cover():
    urls = [candidate.url for candidate in coverlookup.editions_from(EDITIONS, ("eng",))]
    assert cover(14656260) in urls and cover(6982506) not in urls, "one picture per edition"
    assert cover(463165) in urls, "a placeholder number before the real one is passed over"


@pytest.mark.parametrize("payload", [{}, {"entries": []}, {"entries": [{"title": "bare"}, {"covers": None}, {"covers": [-1]}]}])
def test_editions_without_covers_give_nothing(payload):
    assert coverlookup.editions_from(payload, ("eng",)) == [], "nothing to show is an empty list"


@pytest.mark.parametrize(
    ("title", "language", "wanted"),
    [
        ("I, Claudius", "en", ("eng",)),
        ("I, Claudius", "en-GB", ("eng",)),
        ("Я, Клавдій", "uk", ("ukr",)),
        ("Я, Клавдий", "ru_RU", ("rus",)),
        ("Ich, Claudius", "ger", ("ger",)),
        ("Я, Клавдій", "", ("ukr", "rus")),
        ("I, Claudius", "", ("eng",)),
        ("I, Claudius", "tlh", ("tlh",)),
        ("I, Claudius", "xx", ("eng",)),
    ],
)
def test_the_wanted_language_is_the_books_own_or_guessed_from_its_title(title, language, wanted):
    assert coverlookup.preferred(title, language) == wanted, f"{title!r} declared as {language!r} should prefer {wanted}"


def test_a_works_editions_are_asked_for_by_its_key():
    assert coverlookup.editions_url("/works/OL5036952W") == "https://openlibrary.org/works/OL5036952W/editions.json?limit=100", (
        "the listing of a work's editions"
    )
