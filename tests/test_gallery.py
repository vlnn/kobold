from pathlib import Path

import pytest
from hoard.items import Head

from kobold import actions, demobooks, gallery, showcase, window
from kobold.gallery import Shown

NOW = 1_800_000_000.0


@pytest.fixture
def demo_library(tmp_path):
    environ = {"alfred_workflow_data": str(tmp_path / "data"), "alfred_workflow_cache": str(tmp_path / "cache")}
    showcase.switch(environ)
    return showcase.settings_in(environ)


@pytest.fixture
def shown(demo_library) -> dict:
    return {book.title: book for book in gallery.books(demo_library)}


def a_book(**told) -> Shown:
    return Shown(**{"id": "b1", "title": "Ubik", "authors": "Philip K. Dick", "year": "1969", "genre": "fiction/sci-fi", **told})


def titles(books: list) -> list:
    return [book.title for book in books]


def test_every_book_of_the_library_is_shown_once(demo_library, shown):
    ids = [book.id for book in gallery.books(demo_library)]
    assert len(set(ids)) == len(ids), "copies of a book in several places should be one cover"
    assert {book.title for book in demobooks.BOOKS if book.title} <= set(shown), "and no book should be left out"


@pytest.mark.parametrize(
    ("title", "state", "why"),
    [
        ("Pride and Prejudice", gallery.READ, "a book KOReader calls complete should be read"),
        ("Dracula", gallery.READ, "so should one filed with Finish"),
        ("The Mysterious Island", gallery.READING, "a nook book should be the one being read"),
        ("The Invisible Man", "", "a book that was never opened should have no mark"),
    ],
)
def test_a_book_is_read_being_read_or_neither(shown, title, state, why):
    assert shown[title].state == state, why


def test_a_book_is_shown_with_what_the_index_knows_of_it(shown):
    book = shown["Pride and Prejudice"]
    assert (book.authors, book.year, book.genre) == ("Jane Austen", "1813", "fiction/classics"), (
        "author, year and genre should come with the cover"
    )


def test_a_review_is_the_rating_and_note_of_koreader(shown):
    assert shown["Pride and Prejudice"].rating == 5, "the stars given on the reader should be shown"
    assert shown["Pride and Prejudice"].note.startswith("Every turn"), "and so should the note written there"
    assert shown["Dracula"].note, "a review should follow its book from the nook to the vault"


def test_the_recently_read_come_newest_first(demo_library):
    assert titles(gallery.recently_read(gallery.books(demo_library))) == ["Dracula", "Pride and Prejudice"], (
        "Dracula was finished when the demo was staged, Pride and Prejudice the day before"
    )


def test_only_so_many_are_recent():
    read = [a_book(id=f"b{n}", state=gallery.READ, read_at=float(n)) for n in range(gallery.RECENT + 3)]
    assert [book.id for book in gallery.recently_read(read)] == [f"b{n}" for n in range(gallery.RECENT + 2, 2, -1)], (
        "the strip should hold the last few, newest first"
    )


def test_the_favourites_are_the_five_star_books_in_the_order_they_were_read():
    rated = [a_book(id="late", rating=5, read_at=9.0), a_book(id="four", rating=4, read_at=5.0), a_book(id="early", rating=5, read_at=2.0)]
    assert [book.id for book in gallery.favourites(rated)] == ["early", "late"], "five stars, oldest first"


def test_the_library_is_in_the_order_of_a_shelf():
    books = [
        a_book(id="4", authors="", title="Anonymous"),
        a_book(id="3", title="Ubik"),
        a_book(id="1", authors="Jane Austen", title="Emma"),
        a_book(id="2", title="A Maze of Death"),
    ]
    assert [book.id for book in gallery.library(books)] == ["1", "2", "3", "4"], "by the writer's surname, then by title, the nameless last"


@pytest.mark.parametrize(
    ("book", "wanted", "why"),
    [
        (
            a_book(cover="covers/b1.jpg"),
            '<img src="covers/b1.jpg" alt="Ubik" loading="lazy">',
            "a cover should be a picture loaded when it is scrolled to",
        ),
        (a_book(), 'class="drawn"', "a book without a cover should get a drawn one"),
        (a_book(title='<Ubik> & "Co"'), "&lt;Ubik&gt; &amp; &quot;Co&quot;", "what a book says of itself should never be read as markup"),
        (a_book(state=gallery.READ), 'class="book read"', "a read book should carry its mark"),
        (a_book(state=gallery.READING), 'class="book reading"', "and so should one being read"),
        (a_book(note="Good.", rating=4), '<p class="note">★★★★☆ Good.</p>', "a review should be there to show on hover"),
        (a_book(note="Good."), 'class="book reviewed"', "and its cover should say that there is one"),
        (a_book(), "https://openlibrary.org/search?q=Ubik+Philip+K.+Dick", "a cover should lead to Open Library"),
        (a_book(), "https://www.goodreads.com/search?q=Ubik+Philip+K.+Dick", "and to Goodreads"),
        (a_book(), 'data-find="ubik philip k. dick 1969 fiction/sci-fi"', "the filter should find a book by any of its words"),
    ],
)
def test_a_tile(book, wanted, why):
    assert wanted in gallery.tile(book), why


def test_a_section_without_books_is_left_out():
    page = gallery.page([a_book()], NOW)
    assert "Recently read" not in page and "Five stars" not in page, "an empty strip should not take room"
    assert "Library" in page and "1 book" in page, "the library is always there, counted"


def test_the_page_is_written_with_its_covers(demo_library):
    page = gallery.written(demo_library, NOW)
    text = page.read_text(encoding="utf-8")
    covers = sorted(path.name for path in (page.parent / gallery.COVERS).iterdir())
    assert page.name == "index.html" and text.startswith("<!doctype html>"), "the gallery should be one page a browser opens"
    assert covers and all(f'src="{gallery.COVERS}/{name}"' in text for name in covers), "every cover the page shows should lie beside it"
    assert "Recently read" in text and "Five stars" in text, "with the demo's finished and five-star books on top"


def test_writing_again_leaves_no_cover_of_a_book_that_is_gone(demo_library):
    page = gallery.written(demo_library, NOW)
    (page.parent / gallery.COVERS / "gone.jpg").write_bytes(b"old")
    gallery.written(demo_library, NOW)
    assert not (page.parent / gallery.COVERS / "gone.jpg").exists(), "the folder should hold this library's covers only"


def icon(ctx, name: str) -> Path:
    path = Path(ctx.cache) / gallery.ICONS / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"picture")
    return path


@pytest.mark.parametrize(
    ("names", "book", "expected", "why"),
    [
        (["b1.jpg"], "b1", "b1.jpg", "a book's icon is the file named after its id"),
        (["b1.png", "b1.jpg"], "b1", "b1.jpg", "of two pictures of one book the first by name is taken"),
        (["b10.jpg"], "b1", None, "another book's icon is not this one's"),
        ([], "b1", None, "a book without an icon has none"),
    ],
)
def test_the_icon_of_a_book(demo_library, names, book, expected, why):
    for name in names:
        icon(demo_library, name)
    found = gallery.icons_in(demo_library).get(book)
    assert (found.name if found else None) == expected, why


def test_a_library_without_icons_has_none(tmp_path):
    environ = {"alfred_workflow_data": str(tmp_path / "data"), "alfred_workflow_cache": str(tmp_path / "cache")}
    assert gallery.icons_in(showcase.settings_in(environ)) == {}, "a missing icons folder should be no covers, not an error"


def test_the_icons_folder_is_read_once_however_many_books(demo_library, mocker):
    listed = mocker.spy(gallery, "icons_in")
    gallery.written(demo_library, NOW)
    assert listed.call_count == 1, "looking the folder through for every book makes a big library wait minutes"


def test_showing_the_gallery_opens_it(demo_library, mocker):
    opened = mocker.patch("kobold.gallery.subprocess.Popen")
    page = gallery.show(demo_library)
    assert opened.call_args.args[0] == ["open", str(page)], "the page should be handed to the browser"
    assert Path(page).is_file(), "after it was written"


def test_an_empty_index_has_no_gallery(tmp_path, mocker):
    opened = mocker.patch("kobold.gallery.subprocess.Popen")
    environ = {"alfred_workflow_data": str(tmp_path / "data"), "alfred_workflow_cache": str(tmp_path / "cache")}
    assert gallery.show(showcase.settings_in(environ)) is None, "with no books there is nothing to show"
    opened.assert_not_called()


@pytest.mark.parametrize("typed", ["gallery", "gal", "covers"])
def test_the_gallery_is_an_action(demo_library, typed):
    (row,) = [row for row in actions.rows(typed, demo_library) if isinstance(row, Head) and row.name == "go:gallery"]
    assert (row.verb, row.complete) == (gallery.SHOW, ""), "↩ on the row should make the page, with no list to open"


def by_return(ctx) -> dict:
    return window.act("default", "gallery", "head:go:gallery", ctx=ctx)


def by_a_menu_request(ctx) -> dict:
    return window.menu("one", "gallery", "head:go:gallery", ctx=ctx)


@pytest.mark.parametrize(
    ("pressed", "why"), [(by_return, "↩ should make the page"), (by_a_menu_request, "↩ arrives as a menu request, and the row has no menu")]
)
def test_return_on_the_gallery_row_makes_the_page_and_closes_the_window(demo_library, mocker, pressed, why):
    opened = mocker.patch("kobold.gallery.subprocess.Popen")
    assert pressed(demo_library) == {"finish": {}}, "the browser takes over, so the window should go"
    assert opened.call_count == 1, why


def test_return_on_the_gallery_row_of_an_empty_index_says_why_nothing_opens(tmp_path, mocker):
    opened = mocker.patch("kobold.gallery.subprocess.Popen")
    environ = {"alfred_workflow_data": str(tmp_path / "data"), "alfred_workflow_cache": str(tmp_path / "cache")}
    document = by_return(showcase.settings_in(environ))
    assert document["update"]["ids"]["notice"]["text"] == window.NO_GALLERY, "the footer should say that there are no books yet"
    opened.assert_not_called()
