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
        Candidate("Open Library", "I, Claudius", "Robert Graves", "https://covers.openlibrary.org/b/id/14656260-L.jpg"),
        Candidate("Open Library", "I, Claudius & Claudius the God", "", "https://covers.openlibrary.org/b/id/94267-L.jpg"),
    ], "works without a cover are left out, and a missing author is no author"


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
