import json
from pathlib import Path

import pytest

from kobold import KIND, cells, guide, menus, window

SIDE = Path(__file__).parent.parent / "workflow" / "kobold.alfredui" / "components" / "side.json"


def ids(document: dict) -> dict:
    return document["update"]["ids"]


def rows_of(document: dict) -> list:
    return ids(document)["books"]["data"]["src"]


def titles(document: dict) -> list:
    return [row["title.text"] for row in rows_of(document)]


def where(document: dict) -> tuple:
    variables = document["variables"]
    return variables["view"], variables["back"], variables["backview"]


def article_texts(document: dict) -> list:
    return [part["text"] for part in ids(document)[guide.PANE]["components"]]


def uid_of_topic(title: str) -> str:
    return f"head:help:{[topic.title for topic in guide.TOPICS].index(title)}"


@pytest.mark.parametrize("topic", guide.TOPICS, ids=lambda topic: topic.title)
def test_every_topic_has_an_article_and_something_to_try(topic):
    assert topic.article and topic.examples, f"{topic.title!r} should say more than its line and show what to type"
    assert all(typed and does for typed, does in topic.examples), "an example is what to type and what it does"


def test_topic_titles_are_told_apart():
    names = [topic.title for topic in guide.TOPICS]
    assert len(names) == len(set(names)), "a line of the help is found by its title"


@pytest.mark.parametrize("verb", sorted(KIND.verbs))
def test_every_action_a_book_menu_offers_is_named_in_the_help(verb):
    label = menus.LABELS[verb].lower()
    words = [word for word in label.replace("…", "").split() if len(word) > 3]
    told = " ".join(f"{topic.title} {topic.note} {' '.join(topic.article)}" for topic in guide.TOPICS).lower()
    assert any(word in told for word in words), f"the help should mention {label!r}"


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("dictionary", ["↩ on a book", "Dictionary"]),
        ("who-is-who", ["Dictionary"]),
        ("WHO-IS-WHO", ["Dictionary"]),
        ("leave place", ["-nook  -vault  -library  -untagged"]),
        ("⇧↩ menu", ["⇧↩ or ⌘⇧↩"]),
    ],
)
def test_typing_narrows_the_help_to_lines_that_hold_every_word(shelved, typed, expected):
    assert titles(window.search(typed, "help", shelved)) == expected, f"{typed!r} should leave {expected}"


def test_the_help_stays_open_while_it_is_narrowed(shelved):
    assert window.search("genre", "help", shelved)["variables"]["view"] == "help", "typing in the help searches the help, not the books"


def test_the_actions_are_found_in_the_help_too(shelved):
    assert titles(window.search("shelves", "help", shelved)) == ["Stats"], "an action row is narrowed like a line"


def test_help_on_nothing_says_so(shelved):
    assert titles(window.search("zzzz", "help", shelved)) == ["No help on that"], "an empty help should not look broken"


@pytest.mark.parametrize(
    ("typed", "term"),
    [("? genre", "genre"), ("help  the nook ", "the nook"), ("?", ""), ("help", ""), ("helpful", ""), ("nova ?", "")],
)
def test_a_question_mark_and_words_ask_about_those_words(typed, term):
    assert guide.asked_about(typed) == term, f"{typed!r} should ask about {term!r}"


def test_asking_in_the_search_puts_the_help_lines_first(shelved):
    listed = titles(window.search("? who-is-who", "", shelved))
    assert listed == ["Dictionary"], "the line on dictionaries, and no 'No match' under it"


def test_asking_about_nothing_known_is_an_ordinary_search(shelved):
    assert titles(window.search("? zzzz", "", shelved)) == ["No match for ? zzzz"], "no help line, so the books are searched"


def test_a_help_line_says_what_return_does():
    assert cells.rows_of(guide.lines())[0]["action"] == "↩ Read more, with examples", "the side pane names the key"


def test_return_on_a_line_opens_its_article(shelved):
    opened = window.act("default", "nook", uid_of_topic("Dictionary"), "help", ctx=shelved)
    assert where(opened) == ("article 8", "nook", "help"), "the article remembers the help it was opened from"
    assert ids(opened)["query"]["text"] == "", "the field is cleared for the article"
    assert article_texts(opened)[0] == "Dictionary", "the side pane holds the article"
    assert titles(opened) == ["+nook ↩ dict ↩", "+nook ⇧↩ dict ↩"], "the rows are its examples"


def test_an_article_shows_in_the_help_pane_alone(shelved):
    opened = window.act("default", "", uid_of_topic("Genres"), "help", ctx=shelved)
    assert [ids(opened)[pane]["hidden"] for pane in window.PANES] == [True, True, True, False], "the article takes the side pane"
    assert opened["update"]["relayout"] is True, "new labels need laying out"


def test_an_article_gives_the_line_the_paragraphs_and_a_hint(shelved):
    topic = guide.TOPICS[0]
    opened = window.act("default", "", "head:help:0", "help", ctx=shelved)
    assert article_texts(opened) == [topic.title, topic.note, *topic.article, guide.EXAMPLES_HINT], "everything the topic says, in order"


def test_return_on_a_help_line_in_the_search_opens_the_article_too(shelved):
    opened = window.act("default", "? dictionary", uid_of_topic("Dictionary"), "", ctx=shelved)
    assert where(opened) == ("article 8", "? dictionary", ""), "⎋ will lead back to the search that asked"


def test_the_menu_key_on_a_help_line_reads_it(shelved):
    opened = window.menu("one", "", uid_of_topic("Genres"), "help", ctx=shelved)
    assert opened["variables"]["view"].startswith("article "), "↩ arrives as a menu request, and a line has no menu"


def test_other_keys_do_nothing_on_a_help_line(shelved):
    assert window.act("cmd", "", "head:help:0", "help", ctx=shelved) == {}, "⌘↩ sets a genre, and a help line has none"


def test_escape_from_an_article_returns_to_where_it_was_opened(shelved):
    back = window.leave("article 8", "nook", "help", ctx=shelved)
    assert (back["variables"]["view"], ids(back)["query"]["text"]) == ("help", "nook"), "the help as it was narrowed"


def test_typing_over_an_article_searches_the_help_again(shelved):
    typed = window.search("genre", "article 8", shelved)
    assert typed["variables"]["view"] == "help" and "Genres" in titles(typed), "an article is left for the help by typing"
    assert "help" in ids(typed)["query"]["placeholder"], "and the field says so"


def test_an_example_row_does_nothing_on_return(shelved):
    assert window.act("default", "", "head:example:0", "article 8", ctx=shelved) == {}, "an example is to read, not to run"


def test_an_article_that_does_not_exist_is_no_crash(shelved):
    assert titles(window.search("", "article 99", shelved)) == ["No help on that"], "a stale view should say so"


def test_the_help_pane_is_declared_in_the_window():
    declared = json.loads(SIDE.read_text(encoding="utf-8"))
    panes = {part.get("id"): part for part in declared["components"]}
    assert panes[guide.PANE]["hidden"] is True, "the pane must exist, hidden, before a script fills it"


@pytest.mark.parametrize("topic", guide.TOPICS, ids=lambda topic: topic.title)
def test_every_part_of_an_article_has_its_own_id(topic):
    parts = [part["id"] for part in guide.panel(topic)]
    assert len(parts) == len(set(parts)), "an id repeated in the pane would be filled twice"
