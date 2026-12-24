import os

import pytest
from hoard import api
from hoard.items import Head, Item

from kobold import KIND, demo, opened, showcase


@pytest.fixture
def environ(tmp_path) -> dict:
    return {
        "alfred_workflow_data": str(tmp_path / "data"),
        "alfred_workflow_cache": str(tmp_path / "cache"),
        "KOBOLD_ROOT": "/Volumes/kobo",
    }


@pytest.fixture(scope="module")
def entered(tmp_path_factory) -> dict:
    home = tmp_path_factory.mktemp("workflow")
    environ = {"alfred_workflow_data": str(home / "data"), "alfred_workflow_cache": str(home / "cache")}
    showcase.switch(environ)
    return environ


def rows(environ: dict, typed: str) -> tuple:
    return api.filter(KIND, typed, showcase.settings_in(environ)).rows


def subtitle_of(environ: dict, title: str) -> str:
    return next(row.subtitle for row in rows(environ, title) if isinstance(row, Item) and row.title == title)


def head_titles(environ: dict, typed: str) -> list:
    return [row.title for row in rows(environ, typed) if isinstance(row, Head)]


def step_titles(environ: dict, typed: str) -> str:
    return " | ".join(f"{row.title} · {row.subtitle}" for row in rows(environ, typed))


@pytest.mark.parametrize(
    ("title", "shown", "feature"),
    [
        ("The Mysterious Island", "fiction/sci-fi · nook +library · 42%", "a tagged book being read, with a library copy"),
        ("Pride and Prejudice", "nook · finished", "a nook book KOReader closed, ready to be finished"),
        ("Frankenstein", "fiction/horror? · nook · 8%", "a nook book with a suggested genre"),
        ("Лісова пісня", "needs a genre · nook · 73%", "a nook book that cannot be finished yet"),
        ("Dracula", "fiction/classics · vault +library", "a book already finished into the vault"),
        ("The Time Machine", "fiction/sci-fi · vault", "a vault book that takes its genre from its folder"),
        ("The Hound of the Baskervilles", "Sherlock Holmes #5", "a book of a series"),
        ("The Island of Doctor Moreau", "fiction/sci-fi? · library", "a library book the device lacks"),
        ("The Picture of Dorian Gray", "library · Oscar Wilde", "a download pulled into the library"),
        ("7_815203", "library · EPUB", "a download without a name, waiting where it arrived"),
        ("The Sleeper Awakes", "unfinished", "an unfinished download on the device"),
        ("On the Origin of Species", "PDF", "a pdf described from its file name"),
        ("Meditations", "MOBI", "a mobi described from its file name"),
        ("Кобзар", "poetry? · library · Шевченко, Тарас", "a Cyrillic author filed under the surname"),
    ],
)
def test_the_demo_shows_a_book_for_each_feature(entered, title, shown, feature):
    assert shown in subtitle_of(entered, title), f"{title} should show {feature}"


@pytest.mark.parametrize(
    ("typed", "shown", "feature"),
    [
        ("fix", "relocate + rename", "a misfiled vault book for tidying to move"),
        ("fix", "Journey to the Centre of the Earth: epub, fb2", "a weaker copy of a title for tidying to set aside"),
        ("fix", "not a book", "junk for tidying to sweep"),
        ("std", "A. C. Doyle", "a spelling of a writer waiting to be made standard"),
        ("std", "Franko, Ivan ↔ Франко, Іван", "a writer in two scripts to link"),
        ("tag", "suggested", "suggested genres to accept"),
        ("undo", "Undo Finish", "a batch to undo"),
    ],
)
def test_the_demo_has_something_for_each_action(entered, typed, shown, feature):
    assert shown in step_titles(entered, typed), f"{typed!r} should offer {feature}"


def test_a_search_by_genre_finds_the_tagged_books(entered):
    found = [row.title for row in rows(entered, "sci-fi") if isinstance(row, Item)]
    assert found == ["The Mysterious Island", "The War of the Worlds", "Journey to the Centre of the Earth"], (
        "only genres set by hand are searched"
    )


def icon_of(environ: dict, title: str):
    return next(row.icon for row in rows(environ, title) if isinstance(row, Item) and row.title == title)


@pytest.mark.parametrize(
    "title",
    ["The Mysterious Island", "The War of the Worlds", "The First Men in the Moon", "On the Origin of Species", "Meditations", "Кобзар"],
)
def test_a_book_with_a_cover_is_listed_with_it(entered, title):
    assert icon_of(entered, title), f"{title} should be listed with its cover, whatever its format"


def test_a_book_without_a_cover_is_left_for_the_cover_search(entered):
    assert not icon_of(entered, "Adventures of Huckleberry Finn"), "one book should have no cover to show"


def test_books_were_opened_from_the_window(entered):
    assert len(opened.in_window(showcase.settings_in(entered))) == 2, "home's timeline should have openings as well as arrivals"


def test_the_real_places_are_never_indexed(entered):
    assert "/Volumes" not in " ".join(row.locator or "" for row in rows(entered, "") if isinstance(row, Item)), (
        "every row should be a demo file"
    )


def test_switching_enters_the_demo(environ):
    message = showcase.switch(environ)
    assert demo.is_redirected(environ), "the workflow should read the demo from this moment"
    assert os.path.isdir(environ["KOBOLD_ROOT"]) and environ["KOBOLD_ROOT"].startswith(demo.folder_of(environ)), "on a made-up device"
    assert message == "Demo library: 25 classics on a made-up reader · type demo and ↩ to leave", (
        "the footer should say what happened and how to go back"
    )


def test_switching_again_leaves_the_demo(environ):
    before = dict(environ)
    showcase.switch(environ)
    message = showcase.switch(environ)
    assert environ == before, "the real settings should be back"
    assert not os.path.exists(demo.folder_of(environ)), "and the demo books gone"
    assert message == "Demo library: left · your own books are back", "the footer should say so"


def test_the_next_keystroke_is_still_in_the_demo(environ):
    showcase.switch(environ)
    keystroke = dict(environ)
    demo.restore(keystroke)
    demo.redirect(keystroke)
    assert keystroke == environ, "a fresh process with the real settings should be redirected to the same demo"


def test_entering_again_starts_from_a_fresh_library(environ):
    showcase.switch(environ)
    os.remove(os.path.join(environ["KOBOLD_SOURCES"], "Melville, Herman", "Moby-Dick.epub"))
    showcase.switch(environ)
    showcase.switch(environ)
    assert os.path.isfile(os.path.join(environ["KOBOLD_SOURCES"], "Melville, Herman", "Moby-Dick.epub")), (
        "what a demo changed should not outlive it"
    )
