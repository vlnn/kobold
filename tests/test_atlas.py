import json
import re

import pytest
from hoard.items import Head

from kobold import actions, atlas, gallery, pages, showcase, window
from kobold.gallery import Shown

NOW = 1_800_000_000.0
SIGNATURE = "0123456789abcdef0123456789abcdef"


@pytest.fixture
def demo_library(tmp_path):
    environ = {"alfred_workflow_data": str(tmp_path / "data"), "alfred_workflow_cache": str(tmp_path / "cache")}
    showcase.switch(environ)
    return showcase.settings_in(environ)


def a_book(**told) -> Shown:
    return Shown(**{"id": "b1", "title": "Ubik", "authors": "Philip K. Dick", "year": "1969", "genre": "fiction/sci-fi", **told})


def stars_in(page: str) -> list:
    return json.loads(re.search(r'<script id="stars" type="application/json">(.*?)</script>', page, re.S).group(1))


def test_every_book_of_the_demo_has_a_signature(demo_library):
    signatures = atlas.signatures(demo_library)
    assert set(signatures) == {book.id for book in gallery.books(demo_library)}, "a book is placed by the vector More like it goes by"
    assert all(re.fullmatch(r"[0-9a-f]{32}", signature) for signature in signatures.values()), "as 128 bits in hex"


def test_a_star_says_what_the_page_draws_and_tells():
    star = atlas.star(a_book(state=gallery.READ, cover="covers/b1.jpg"), SIGNATURE, 1_700_000_000.9, 512_000)
    assert star == {
        "t": "Ubik",
        "a": "Philip K. Dick",
        "w": "Dick",
        "y": 1969,
        "g": "fiction/sci-fi",
        "s": "read",
        "c": "covers/b1.jpg",
        "h": SIGNATURE,
        "m": 1_700_000_000,
        "b": 512_000,
    }, "title, author, the surname a clump is named by, year, genre, state, cover, signature, when the book came and its size"


@pytest.mark.parametrize(
    ("year", "read", "why"),
    [("1969", 1969, "a year is a number to colour by"), ("", 0, "no year is none"), ("c. 1600", 0, "nor is a guess")],
)
def test_a_year_is_a_number_or_nothing(year, read, why):
    assert atlas.star(a_book(year=year), SIGNATURE, 0)["y"] == read, why


@pytest.mark.parametrize(
    ("authors", "surname"),
    [("H. G. Wells", "Wells"), ("Wells, H.G.", "Wells"), ("Herbert George Wells", "Wells"), ("Українка, Леся", "Українка"), ("", "")],
)
def test_a_writer_spelled_several_ways_has_one_surname(authors, surname):
    assert atlas.star(a_book(authors=authors), SIGNATURE, 0)["w"] == surname, f"{authors!r} should name a clump as {surname!r}"


def test_only_the_books_with_a_signature_are_stars_in_a_steady_order():
    books = [a_book(id="b"), a_book(id="c"), a_book(id="a")]
    placed = atlas.stars(books, {"a": SIGNATURE, "b": SIGNATURE}, {"a": 3.0})
    assert [star["m"] for star in placed] == [3, 0], "by id, so that the map is the same each time; a book without a vector has no place"


def test_a_star_knows_the_size_of_its_book():
    placed = atlas.stars([a_book(id="a"), a_book(id="b")], {"a": SIGNATURE, "b": SIGNATURE}, {}, {"a": 2048})
    assert [star["b"] for star in placed] == [2048, 0], "a size the index does not know is none"


def test_the_books_of_the_demo_have_their_sizes(demo_library):
    drawn = atlas.stars(gallery.books(demo_library), atlas.signatures(demo_library), atlas.came(demo_library), atlas.sizes(demo_library))
    assert sorted(star["b"] for star in drawn) == sorted(atlas.sizes(demo_library).values()), "the size is the file's, as the index has it"
    assert sum(1 for star in drawn if star["b"] > 0) > len(drawn) / 2, "and nearly every book has one"


@pytest.mark.parametrize(
    ("value", "label", "why"),
    [
        ("", "Flat", "the map can lie flat"),
        ("y", "Year", "or rise by the year written"),
        ("m", "Added", "by when a book came"),
        ("b", "Size", "by its size"),
    ],
)
def test_the_page_offers_what_lifts_the_books(value, label, why):
    assert f'<button data-depth="{value}">{label}</button>' in atlas.page([atlas.star(a_book(), SIGNATURE, 5)], 0, NOW), why


def test_the_page_holds_the_stars_as_data():
    page = atlas.page([atlas.star(a_book(), SIGNATURE, 5)], 0, NOW)
    assert stars_in(page)[0]["t"] == "Ubik", "the browser lays the map out from what the page carries"
    assert page.startswith("<!doctype html>") and '<canvas id="sky"' in page, "and draws it on a canvas"


def test_a_title_cannot_end_the_data():
    page = atlas.page([atlas.star(a_book(title="</script><b>Ubik"), SIGNATURE, 5)], 0, NOW)
    assert "</script><b>" not in page, "a book's own words should never close the script they are carried in"
    assert stars_in(page)[0]["t"] == "</script><b>Ubik", "and should still be read back as written"


@pytest.mark.parametrize(
    ("unplaced", "said", "why"),
    [
        (0, "1 book", "a full map just counts"),
        (2, "2 not placed yet: update the index", "books without a vector are counted and explained"),
    ],
)
def test_the_page_counts_its_books(unplaced, said, why):
    assert said in atlas.page([atlas.star(a_book(), SIGNATURE, 5)], unplaced, NOW), why


def test_the_atlas_is_written_beside_the_gallery(demo_library):
    page = gallery.written(demo_library, NOW)
    drawn = stars_in((page.parent / atlas.PAGE).read_text(encoding="utf-8"))
    assert len(drawn) == len(gallery.books(demo_library)), "every book of the demo should be a star"
    assert all((page.parent / star["c"]).is_file() for star in drawn if star["c"]), "with its cover in the folder the gallery fills"


@pytest.mark.parametrize(("name", "here"), [(gallery.PAGE, "Gallery"), (atlas.PAGE, "Atlas")])
def test_each_page_leads_to_the_other(demo_library, name, here):
    text = (gallery.written(demo_library, NOW).parent / name).read_text(encoding="utf-8")
    assert f'<a href="{gallery.PAGE}"' in text and f'<a href="{atlas.PAGE}"' in text, "both pages should be one click apart"
    assert f'class="here">{here}</a>' in text, "and say which one is open"


@pytest.mark.parametrize("typed", ["atlas", "atl", "map"])
def test_the_atlas_is_an_action(demo_library, typed):
    (row,) = [row for row in actions.rows(typed, demo_library) if isinstance(row, Head) and row.name == "go:atlas"]
    assert (row.verb, row.complete) == (atlas.SHOW, ""), "↩ on the row should make the page, with no list to open"


def test_return_on_the_atlas_row_opens_the_atlas(demo_library, mocker):
    opened = mocker.patch("kobold.gallery.subprocess.Popen")
    assert window.act("default", "atlas", "head:go:atlas", ctx=demo_library) == {"finish": {}}, (
        "the browser takes over, so the window should go"
    )
    assert opened.call_args.args[0][1].endswith(f"/gallery/{atlas.PAGE}"), "and it is the atlas that opens, not the gallery"


def declared_in(script: str) -> set:
    return set(re.findall(r"^(?:function|const|let) (\w+)", pages.beside(script), re.M))


def test_the_scripts_of_the_page_share_no_name():
    layout, view = (declared_in(script) for script in atlas.SCRIPTS)
    assert layout & view == set(), "the two scripts run in one scope: a name declared twice would replace the first"
    assert not view & {"focus", "name", "top", "status", "open", "close"}, "nor should the view take a name the browser's window has"
