from __future__ import annotations

import os
from pathlib import Path

import pytest
from hoard import api
from hoard.testing import make_epub

from kobold import KIND, menus, ratings, series, window
from tests.test_verbs import act, books, tag, tree
from tests.test_window import ids, rows_of, titles, where

DELANY = ("Samuel R. Delany",)
TOWERS = "Fall of the Towers"
SHELF = Path("01_Fiction") / "02_Sci-Fi" / "Delany, Samuel R" / TOWERS
DEAD_CITY, TORON, SUNS = "Out of the Dead City", "The Towers of Toron", "City of a Thousand Suns"
VOLUMES = ((DEAD_CITY, "1", "1963"), (TORON, "2", "1964"), (SUNS, "3", "1965"))
NAMES = {title: f"Delany, Samuel R. - {title} ({TOWERS} 0{index}) ({year}).epub" for title, index, year in VOLUMES}
SIDECAR = "metadata.epub.lua"


def volume(folder: Path, title: str, index: str, year: str) -> None:
    make_epub(
        folder / NAMES[title], title=title, authors=DELANY, date=year, series=TOWERS, series_index=index, chapters=(f"{title} text.",)
    )


@pytest.fixture
def reader(tmp_path) -> Path:
    root = tmp_path / "kobo"
    make_epub(root / "Nook" / "ubik.epub", title="Ubik", authors=("Philip K Dick",), date="1969", chapters=("Ubik text.",))
    for title, index, year in VOLUMES:
        volume(root / SHELF, title, index, year)
    sidecar = (root / SHELF / NAMES[DEAD_CITY]).with_suffix(".sdr")
    sidecar.mkdir()
    (sidecar / SIDECAR).write_text("return { percent_finished = 0.4 }")
    return root


@pytest.fixture
def shelf(context_with, reader, tmp_path):
    library = tmp_path / "Books"
    make_epub(library / "Delany" / "Nova.epub", title="Nova", authors=DELANY, date="1968", chapters=("Nova text.",))
    (library / "Delany" / NAMES[TORON]).write_bytes((reader / SHELF / NAMES[TORON]).read_bytes())
    ctx = api.context(KIND, context_with(KOBOLD_ROOT=str(reader), KOBOLD_SOURCES=str(library)))
    api.update(KIND, ctx)
    return ctx


def nook_of(reader: Path) -> list:
    return sorted(str(path.relative_to(reader / "Nook")) for path in (reader / "Nook").rglob("*.epub"))


def in_folder(*volumes: str, folder: str = TOWERS) -> list:
    return [f"{folder}/{NAMES[title]}" for title in volumes]


@pytest.mark.parametrize(
    ("label", "expected"),
    [("Fall of the Towers #2", ("Fall of the Towers", "2")), ("Fall of the Towers", ("Fall of the Towers", "")), ("", ("", ""))],
)
def test_a_series_label_is_a_name_and_a_number(label, expected):
    assert series.parts(label) == expected, f"{label!r} should read as {expected}"


@pytest.mark.parametrize(("index", "expected"), [("2", 2.0), ("02", 2.0), ("1.5", 1.5), ("3-4", 3.0), ("", None), ("two", None)])
def test_a_series_number_is_read_for_its_order(index, expected):
    assert series.number(index) == expected, f"{index!r} should sort as {expected}"


def test_the_first_book_of_a_series_comes_to_the_nook_as_any_book_does(shelf, reader):
    act(shelf, "to_nook", DEAD_CITY)
    assert nook_of(reader) == [NAMES[DEAD_CITY], "ubik.epub"], "one book of a series needs no folder"


def test_the_second_book_of_a_series_makes_its_folder_and_takes_the_first_along(shelf, reader):
    act(shelf, "to_nook", DEAD_CITY)
    assert act(shelf, "to_nook", TORON) == f"To the nook: {TORON}", "the notification should name the book that was asked for"
    assert nook_of(reader) == [*in_folder(DEAD_CITY, TORON), "ubik.epub"], "the series should stand together, as it does in the vault"
    kept = (reader / "Nook" / TOWERS / NAMES[DEAD_CITY]).with_suffix(".sdr") / SIDECAR
    assert kept.is_file(), "and the first book's reading progress should move with it"


def test_undo_takes_the_series_folder_apart_again(shelf, reader):
    act(shelf, "to_nook", DEAD_CITY)
    before = tree(reader)
    act(shelf, "to_nook", TORON)
    api.act(KIND, "undo", [], shelf)
    assert tree(reader) == before, "one undo should send the second book back and put the first where it was"
    assert not (reader / "Nook" / TOWERS).exists(), "and leave no empty folder behind"


def test_books_of_a_series_that_come_together_share_a_folder(shelf, reader):
    act(shelf, "to_nook", DEAD_CITY, TORON, SUNS)
    assert nook_of(reader) == [*in_folder(SUNS, DEAD_CITY, TORON), "ubik.epub"], "a series brought at once should not lie loose"


def test_a_book_in_a_folder_of_ones_own_is_a_nook_book(shelf, reader):
    make_epub(reader / "Nook" / "Holiday" / "babel.epub", title="Babel-17", authors=DELANY, date="1966", chapters=("Babel text.",))
    api.update(KIND, shelf)
    assert books(shelf)["Babel-17"].verb == "open", "a book in any folder of the nook is being read"
    act(shelf, "to_nook", "Nova")
    assert "Holiday/babel.epub" in nook_of(reader), "and nothing moves it out of the folder it was put in"


def test_a_series_joins_the_folder_one_of_its_books_was_put_in(shelf, reader):
    act(shelf, "to_nook", DEAD_CITY)
    (reader / "Nook" / "Holiday").mkdir()
    (reader / "Nook" / NAMES[DEAD_CITY]).rename(reader / "Nook" / "Holiday" / NAMES[DEAD_CITY])
    api.update(KIND, shelf)
    act(shelf, "to_nook", TORON)
    assert nook_of(reader) == [*in_folder(DEAD_CITY, TORON, folder="Holiday"), "ubik.epub"], (
        "the series is where its book already is, not in a second folder"
    )


def test_a_book_removed_on_the_reader_comes_back_to_its_series(shelf, reader):
    act(shelf, "to_nook", DEAD_CITY, TORON)
    (reader / "Nook" / TOWERS / NAMES[TORON]).unlink()
    (reader / "Nook" / TOWERS / NAMES[DEAD_CITY]).unlink()
    Path(reader / "Nook" / TOWERS / "left.sdr").mkdir()
    act(shelf, "to_nook", TORON)
    assert nook_of(reader) == [*in_folder(TORON), "ubik.epub"], "a book returns to the folder it left, beside what it left there"


def test_finishing_a_book_leaves_the_rest_of_its_series_in_their_folder(shelf, reader):
    act(shelf, "to_nook", DEAD_CITY, TORON)
    tag(shelf, DEAD_CITY, "fiction/sci-fi")
    assert act(shelf, "done", DEAD_CITY) == f"Finish: {DEAD_CITY}", "a book in a series folder should be finished like any other"
    assert (reader / SHELF / NAMES[DEAD_CITY]).is_file(), "it should go home to its series in the vault"
    assert nook_of(reader) == [*in_folder(TORON), "ubik.epub"], "the book still being read stays where it is"


def read_in_the_nook(ctx, *titles: str) -> None:
    act(ctx, "to_nook", *titles)
    for title in titles:
        tag(ctx, title, "fiction/sci-fi")


@pytest.mark.parametrize(
    ("finished", "why"),
    [
        ((DEAD_CITY,), "the first book back should wait in the series folder for the ones still read, as the tidy plan has it"),
        ((DEAD_CITY, TORON, SUNS), "books finished together should all go to the series folder, the last one too"),
    ],
)
def test_a_series_read_in_the_nook_goes_back_to_its_folder(shelf, reader, finished, why):
    read_in_the_nook(shelf, DEAD_CITY, TORON, SUNS)
    act(shelf, "done", *finished)
    assert [title for title in finished if not (reader / SHELF / NAMES[title]).is_file()] == [], why


def test_finishing_the_last_book_of_a_series_removes_its_folder(shelf, reader):
    act(shelf, "to_nook", DEAD_CITY, TORON)
    for title in (DEAD_CITY, TORON):
        tag(shelf, title, "fiction/sci-fi")
    act(shelf, "done", DEAD_CITY, TORON)
    assert not (reader / "Nook" / TOWERS).exists(), "an empty series folder should not stay in the nook"


def test_a_series_is_read_from_the_index_and_never_from_the_card(shelf, reader, mocker):
    dead_city = books(shelf)[DEAD_CITY].id
    looked = mocker.spy(os.path, "exists")
    coming = series.to_bring(shelf, dead_city)
    assert [volume.title for volume in coming] == [DEAD_CITY, TORON, SUNS], "the index knows the series"
    assert not [call.args[0] for call in looked.call_args_list if str(reader) in str(call.args[0])], "a sleeping card should be left asleep"


def test_a_reader_that_is_not_connected_has_no_books_to_bring(shelf, reader, tmp_path):
    dead_city = books(shelf)[DEAD_CITY].id
    reader.rename(tmp_path / "unplugged")
    api.update(KIND, shelf)
    assert [volume.title for volume in series.to_bring(shelf, dead_city)] == [TORON], "only the copy the library holds can come"


@pytest.fixture
def two_writers(shelf, reader):
    make_epub(
        reader / "Nook" / "tales.epub",
        title="Tales",
        authors=("Edgar Allan Poe",),
        series="Collected Works",
        series_index="1",
        chapters=("Tales text.",),
    )
    make_epub(
        reader / SHELF.parent / "essays.epub",
        title="Essays",
        authors=DELANY,
        series="Collected Works",
        series_index="2",
        chapters=("Essays text.",),
    )
    api.update(KIND, shelf)
    return shelf


def test_a_series_name_two_writers_share_is_two_series(two_writers, reader):
    act(two_writers, "to_nook", "Essays")
    assert "tales.epub" in nook_of(reader), "another writer's book of that name should stay where it lies"
    assert entry(menu_of(two_writers, "Tales", "tales"), menus.LABELS[menus.SERIES]) is None, "and should not offer the other's books"
    assert series.following(two_writers, books(two_writers)["Tales"].id) is None, "nor come next after them"


@pytest.fixture
def two_editions(shelf, reader):
    make_epub(
        reader / SHELF / "toron-again.epub", title="Towers of Toron", authors=DELANY, series=TOWERS, series_index="2", chapters=("Reset.",)
    )
    api.update(KIND, shelf)
    return shelf


def test_two_editions_of_a_volume_are_one_place_in_the_series(two_editions):
    assert entry(menu_of(two_editions, DEAD_CITY), menus.LABELS[menus.SERIES])["subtitle.text"] == f"3 books of {TOWERS}", (
        "a series of three should bring three books, however many files it has"
    )
    act(two_editions, "to_nook", DEAD_CITY, TORON)
    assert series.following(two_editions, books(two_editions)[DEAD_CITY].id) is None, (
        "a volume that is in the nook is not offered in another edition"
    )


@pytest.mark.parametrize(
    ("authors", "name", "expected"),
    [
        ("Samuel R. Delany", "The Fall of the Towers", ("delany, samuel r.", "fall of the towers")),
        ("Samuel R. Delany; Someone Else", "Fall of the Towers", ("delany, samuel r.", "fall of the towers")),
        ("Samuel R. Delany", "", ()),
    ],
)
def test_a_series_is_known_by_its_first_writer_and_its_name(authors, name, expected):
    assert series.kin(authors, name) == expected, f"{name!r} by {authors} should be kept as {expected}"


def uid(ctx, title: str) -> str:
    return books(ctx)[title].id


def menu_of(ctx, title: str, typed: str = "towers") -> dict:
    return window.menu("one", typed, uid(ctx, title), ctx=ctx)


def entry(document: dict, title: str) -> dict | None:
    return next((row for row in rows_of(document) if row["title.text"] == title), None)


def test_a_book_of_a_series_offers_to_bring_the_series(shelf):
    offered = entry(menu_of(shelf, TORON), menus.LABELS[menus.SERIES])
    assert offered is not None, "a book with others of its series outside the nook should offer them together"
    assert offered["subtitle.text"] == f"3 books of {TOWERS}", "and say how many would come"
    assert titles(menu_of(shelf, TORON))[:3] == ["To the nook", "Open", menus.LABELS[menus.SERIES]], "before what changes the book"


@pytest.mark.parametrize(("title", "typed"), [("Ubik", "ubik"), ("Nova", "nova")])
def test_a_book_without_a_series_does_not_offer_one(shelf, title, typed):
    assert entry(menu_of(shelf, title, typed), menus.LABELS[menus.SERIES]) is None, f"{title} has no series to bring"


def test_a_series_that_is_all_in_the_nook_is_not_offered_again(shelf):
    act(shelf, "to_nook", DEAD_CITY, TORON, SUNS)
    assert entry(menu_of(shelf, TORON), menus.LABELS[menus.SERIES]) is None, "nothing of the series is left to bring"


def test_a_nook_book_offers_the_rest_of_its_series(shelf):
    act(shelf, "to_nook", DEAD_CITY)
    offered = entry(menu_of(shelf, DEAD_CITY), menus.LABELS[menus.SERIES])
    assert offered["subtitle.text"] == f"2 books of {TOWERS}", "the books still on the shelf should be counted, not the one in hand"


def test_bringing_the_series_brings_every_book_of_it(shelf, reader):
    menu = menu_of(shelf, TORON)
    document = window.menu("one", "", entry(menu, menus.LABELS[menus.SERIES])["uid"], *where(menu), shelf)
    assert nook_of(reader) == [*in_folder(SUNS, DEAD_CITY, TORON), "ubik.epub"], "the whole series should be in the nook, in its folder"
    assert ids(document)["notice"]["text"] == "To the nook: 3 books", "the footer should say how many came"
    assert (document["variables"]["typed"], document["variables"]["view"]) == ("towers", ""), "and the window is back in the search"


# these are about what follows a Finish; the stars it asks for first have their own tests
def unasked(ctx):
    return ctx._replace(config={**ctx.config, ratings.ON_DONE: "0"})


def finished(ctx, title: str) -> dict:
    tag(ctx, title, "fiction/sci-fi")
    menu = menu_of(ctx, title)
    return window.menu("one", "", entry(menu, "Finish")["uid"], *where(menu), unasked(ctx))


def test_finishing_a_book_of_a_series_offers_the_next_one(shelf):
    act(shelf, "to_nook", DEAD_CITY)
    document = finished(shelf, DEAD_CITY)
    assert where(document) == (f"menu #{uid(shelf, TORON)} to_nook", "towers", ""), "the next book's menu should open, over the search"
    assert titles(document)[0] == "To the nook", "with ↩ bringing it"
    assert ids(document)["notice"]["text"] == f"Finish: {DEAD_CITY} · next in {TOWERS}", "and the footer should say why it opened"
    assert ids(document)["status"]["text"] == f"Actions for: {TORON}", "and whose actions these are"


@pytest.mark.parametrize(
    ("in_the_nook", "read", "why"),
    [
        ((DEAD_CITY, TORON), DEAD_CITY, "the next one is in the nook already"),
        ((SUNS,), SUNS, "the last book of a series has no next"),
    ],
)
def test_finishing_without_a_next_book_to_bring_returns_to_the_search(shelf, in_the_nook, read, why):
    act(shelf, "to_nook", *in_the_nook)
    document = finished(shelf, read)
    assert (document["variables"]["typed"], document["variables"]["view"]) == ("towers", ""), why


def test_a_book_that_could_not_be_finished_offers_nothing(shelf):
    menu = menu_of(shelf, "Ubik", "ubik")
    document = window.menu("one", "", entry(menu, "Finish")["uid"], *where(menu), shelf)
    assert document["variables"]["view"] == f"tag #{uid(shelf, 'Ubik')}", "a book without a genre goes to the picker, as before"


def test_a_book_finished_with_the_genre_of_the_shelf_it_left_offers_the_next_one(shelf, reader):
    act(shelf, "to_nook", DEAD_CITY)
    menu = menu_of(shelf, DEAD_CITY)
    document = window.menu("one", "", entry(menu, "Finish")["uid"], *where(menu), unasked(shelf))
    said = ids(document)["notice"]["text"]
    assert nook_of(reader) == ["ubik.epub"], "kobold is sure of the genre a book left its shelf with, so Finish files it"
    assert where(document) == (f"menu #{uid(shelf, TORON)} to_nook", "towers", ""), "and a finished book offers the next of its series"
    assert f"Finish: {DEAD_CITY}" in said and said.endswith(f"next in {TOWERS}"), "the footer says what was filed and why the menu opened"
    assert "nothing to do" not in said, "the refusal that the genre made moot is not repeated"


@pytest.mark.parametrize(
    ("title", "expected"),
    [(DEAD_CITY, TORON), (TORON, SUNS), (SUNS, None), ("Ubik", None)],
)
def test_the_next_book_of_a_series_is_the_next_number(shelf, title, expected):
    book = books(shelf)[title]
    following = series.following(shelf, book.id)
    assert (following.title if following else None) == expected, f"after {title} comes {expected}"
