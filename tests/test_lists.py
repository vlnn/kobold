from __future__ import annotations

import pytest
from hoard import api

from kobold import KIND, listpick, lists, selection, showcase, window
from kobold.places import UNFINISHED, offers
from kobold.query import parsed
from tests import test_series
from tests.test_series import DEAD_CITY, NAMES, SUNS, TORON, TOWERS, nook_of
from tests.test_verbs import act, books, found_of, tag, tree
from tests.test_window import ids, rows_of, uid_of

reader = test_series.reader
shelf = test_series.shelf

HEROES, COMICS, NARRATORS = "Tarzan and superheroes", "Tarzan and superheroes/Comics", "Unreliable narrator books"
UBIK = "ubik.epub"


def listed(ctx, name: str, *titles: str) -> str:
    lists.pick(name, ctx)
    return act(ctx, lists.TO_LIST, *titles)


def list_of(ctx, title: str) -> str:
    return lists.of_found(found_of(ctx, title), ctx)


def subtitle_of(ctx, title: str) -> str:
    return books(ctx)[title].subtitle


@pytest.mark.parametrize(
    ("typed", "name", "why"),
    [
        ("Tarzan and superheroes", "Tarzan and superheroes", "a name is kept as typed"),
        ("  Heroes /  Comics ", "Heroes/Comics", "a slash makes a sublist, spaces around it aside"),
        ("Heroes//Comics/", "Heroes/Comics", "empty parts are dropped"),
        ("../Vault", "Vault", "a list cannot lead out of the nook"),
        ("What? Who: me", "What_ Who_ me", "what a card cannot name is replaced"),
        (" / ", "", "nothing typed names no list"),
    ],
)
def test_a_list_name(typed, name, why):
    assert lists.named(typed) == name, why


@pytest.mark.parametrize(
    ("folder", "series", "name", "why"),
    [
        ("", "", "", "a book loose in the nook is on no list"),
        ("Unreliable narrator books", "", "Unreliable narrator books", "a folder of the nook is a list"),
        ("Heroes/Comics", "", "Heroes/Comics", "a folder in a folder is a sublist"),
        ("Fall of the Towers", "Fall of the Towers", "", "a folder a series shares is no list"),
        ("Heroes/Fall of the Towers", "Fall of the Towers", "Heroes", "a series on a list keeps its own folder there"),
    ],
)
def test_the_list_of_a_folder(folder, series, name, why):
    assert lists.of_folder(folder, series) == name, why


def test_a_nook_book_goes_onto_a_new_list(shelf, reader):
    listed(shelf, NARRATORS, "Ubik")
    assert nook_of(reader) == [f"{NARRATORS}/{UBIK}"], "the book should move into a folder named after the list"


def test_a_sublist_is_a_folder_in_a_folder(shelf, reader):
    listed(shelf, COMICS, "Ubik")
    assert nook_of(reader) == [f"{COMICS}/{UBIK}"], "a slash in the name should make a sublist"


def test_a_book_from_the_vault_or_the_library_comes_to_the_nook_onto_the_list(shelf, reader):
    listed(shelf, HEROES, DEAD_CITY, "Nova")
    assert nook_of(reader) == [f"{HEROES}/Delany, Samuel R. - Nova (1968).epub", f"{HEROES}/{NAMES[DEAD_CITY]}", UBIK], (
        "books that were not in the nook should be brought straight onto the list, under their full names"
    )
    assert (reader / "Nook" / HEROES / NAMES[DEAD_CITY]).with_suffix(".sdr").is_dir(), "with the reading progress a vault book had"


def test_a_book_moves_from_one_list_to_another(shelf, reader):
    listed(shelf, HEROES, "Ubik")
    listed(shelf, NARRATORS, "Ubik")
    assert nook_of(reader) == [f"{NARRATORS}/{UBIK}"], "a book is on one list at a time"
    assert not (reader / "Nook" / HEROES).exists(), "and a list goes when its last book leaves"


def test_a_book_is_taken_off_its_list(shelf, reader):
    listed(shelf, HEROES, "Ubik")
    listed(shelf, lists.NO_LIST, "Ubik")
    assert nook_of(reader) == [UBIK], "off the list a book lies loose in the nook again"


def test_a_book_already_there_is_left_alone(shelf, reader):
    listed(shelf, HEROES, "Ubik")
    before = tree(reader)
    listed(shelf, HEROES, "Ubik")
    assert tree(reader) == before, "putting a book on the list it is on should change nothing"


def test_undo_takes_a_book_back_off_the_list(shelf, reader):
    before = tree(reader)
    listed(shelf, HEROES, "Ubik", DEAD_CITY)
    api.act(KIND, "undo", [], shelf)
    assert tree(reader) == before, "one undo should put every book back where it was"


def test_two_books_of_a_series_share_their_folder_on_the_list(shelf, reader):
    listed(shelf, HEROES, DEAD_CITY, TORON)
    assert nook_of(reader) == [f"{HEROES}/{TOWERS}/{NAMES[DEAD_CITY]}", f"{HEROES}/{TOWERS}/{NAMES[TORON]}", UBIK], (
        "a series keeps its own folder inside the list"
    )
    assert list_of(shelf, DEAD_CITY) == HEROES, "and its books are on the list, not on a sublist named after the series"


def test_the_next_book_of_a_series_joins_it_on_its_list(shelf, reader):
    listed(shelf, HEROES, DEAD_CITY, TORON)
    act(shelf, "to_nook", SUNS)
    assert f"{HEROES}/{TOWERS}/{NAMES[SUNS]}" in nook_of(reader), "To the nook should bring a book to where its series stands"


def test_a_row_says_which_list_its_book_is_on(shelf):
    listed(shelf, COMICS, "Ubik")
    assert "list: Tarzan and superheroes / Comics" in subtitle_of(shelf, "Ubik"), "the row should name the list, a sublist after its list"
    assert "list:" not in subtitle_of(shelf, DEAD_CITY), "a book on no list should say nothing of lists"


def test_the_lists_are_counted_with_their_sublists_under_them(shelf):
    listed(shelf, COMICS, "Ubik")
    listed(shelf, NARRATORS, DEAD_CITY, TORON)
    assert listpick.counted(shelf) == {HEROES: 0, COMICS: 1, NARRATORS: 2}, (
        "a list that only holds a sublist is still a list one can put a book on"
    )


def picker_titles(ctx, title: str, typed: str = "") -> list:
    return [row["title.text"] for row in rows_of(window.search(typed, lists.view_for(books(ctx)[title].id), ctx))]


def test_the_picker_offers_the_lists_there_are(shelf):
    listed(shelf, COMICS, DEAD_CITY)
    listed(shelf, NARRATORS, TORON)
    assert picker_titles(shelf, "Ubik") == ["Tarzan and superheroes", "Tarzan and superheroes / Comics", "Unreliable narrator books"], (
        "every list and sublist, in the order of their names"
    )


def test_the_picker_offers_to_take_a_listed_book_off(shelf):
    listed(shelf, NARRATORS, "Ubik")
    assert picker_titles(shelf, "Ubik")[0] == lists.OFF, "a book on a list can be taken off it, first of all"


@pytest.mark.parametrize(
    ("typed", "first", "why"),
    [
        ("Detectives", "New list: Detectives", "a name that is no list yet makes one"),
        ("unreliable narrator books", "Unreliable narrator books", "a list is found whatever the case"),
        ("unrel", "New list: unrel", "a part of a name could be a new list, offered before the ones it narrows to"),
        (
            "Unreliable narrator books / Sci-Fi",
            "New list: Unreliable narrator books / Sci-Fi",
            "a sublist of a list is made by naming both",
        ),
    ],
)
def test_typing_in_the_picker_names_a_list(shelf, typed, first, why):
    listed(shelf, NARRATORS, TORON)
    assert picker_titles(shelf, "Ubik", typed)[0] == first, why


def pressed(ctx, title: str, typed: str, choice: str) -> dict:
    view = lists.view_for(books(ctx)[title].id)
    return window.act("default", typed, uid_of(ctx, typed, choice, view), view, ctx=ctx)


def test_return_in_the_picker_puts_the_book_on_the_list(shelf, reader):
    document = pressed(shelf, "Ubik", "Detectives", "New list: Detectives")
    assert nook_of(reader) == [f"Detectives/{UBIK}"], "↩ on a list should move the book there"
    assert ids(document)["notice"]["text"].endswith("on Detectives"), "and the footer should say where it went"
    assert document["variables"]["view"] == "", "and the window should be back at the search"


def test_return_on_off_the_list_takes_the_book_off_and_says_so(shelf, reader):
    listed(shelf, HEROES, "Ubik")
    document = pressed(shelf, "Ubik", "", lists.OFF)
    assert nook_of(reader) == [UBIK], "↩ on the first row should take the book off its list"
    assert ids(document)["notice"]["text"].endswith("off the list"), "and the footer should say so"


def test_the_menu_of_a_book_leads_to_the_picker(shelf):
    for title in ("Ubik", DEAD_CITY, "Nova"):
        book = books(shelf)[title]
        entries = [row["title.text"] for row in rows_of(window.menu("one", title, book.id, ctx=shelf))]
        assert lists.LABEL in entries, f"{title} should offer a list, in the nook or on its way there"


def test_every_book_found_can_go_onto_one_list(shelf, reader):
    view = lists.view_for_all("towers")
    window.act("default", "Trilogies", uid_of(shelf, "Trilogies", "New list: Trilogies", view), view, ctx=shelf)
    assert len([path for path in nook_of(reader) if path.startswith(f"Trilogies/{TOWERS}/")]) == 3, (
        "a list picked for a search should take every book found"
    )


def test_finishing_a_book_takes_it_off_its_list(shelf, reader):
    listed(shelf, HEROES, "Ubik")
    tag(shelf, "Ubik", "fiction/sci-fi")
    act(shelf, "done", "Ubik")
    assert nook_of(reader) == [], "a finished book goes to the vault as from anywhere in the nook"
    assert [found.entity.title for found in selection.gathered(parsed("+nook"), shelf)] == [], "and the list is empty of it"


def test_the_menu_for_every_book_found_leads_to_the_picker(shelf):
    menu = window.menu("all", "towers", "", ctx=shelf)
    uid = next(row["uid"] for row in rows_of(menu) if row["title.text"] == lists.FOR_ALL)
    picker = window.act("default", "", uid, menu["variables"]["view"], "towers", ctx=shelf)
    assert picker["variables"]["view"] == lists.view_for_all("towers"), "To one list… should open the lists for the books of the search"


def test_an_unfinished_download_is_offered_no_list(shelf):
    whole = found_of(shelf, "Ubik")
    half = whole._replace(entity=whole.entity._replace(fields=(*whole.entity.fields[:-1], f"epub {UNFINISHED}")))
    assert "list" in offers(whole) and "list" not in offers(half), "half a file is not for reading, on a list or off"


@pytest.fixture
def demo_library(tmp_path):
    environ = {"alfred_workflow_data": str(tmp_path / "data"), "alfred_workflow_cache": str(tmp_path / "cache")}
    showcase.switch(environ)
    return showcase.settings_in(environ)


def test_the_window_lists_a_book_with_the_settings_alfred_gives_it(demo_library):
    view = lists.view_for(uid_of(demo_library, "frankenstein", "Frankenstein"))
    window.act("default", "Monsters", uid_of(demo_library, "Monsters", "New list: Monsters", view), view, ctx=demo_library)
    (row,) = [row for row in rows_of(window.search("frankenstein", ctx=demo_library)) if row["title.text"] == "Frankenstein"]
    assert "list: Monsters" in row["subtitle.text"], "the window is given settings, not a ready context: the picker should work from them"
    assert [row["title.text"] for row in rows_of(window.search("", view, demo_library))][:2] == [lists.OFF, "Monsters"], (
        "and the picker should then offer to take the book off, and the list it is on"
    )


def test_with_no_list_yet_the_picker_says_how_to_make_one(shelf):
    assert picker_titles(shelf, "Ubik") == [listpick.NONE_YET.title], "an empty picker should not look broken"


def test_a_book_brought_onto_a_list_gets_the_genre_kobold_is_sure_of(demo_library):
    moreau = "The Island of Doctor Moreau"
    view = lists.view_for(uid_of(demo_library, "moreau", moreau))
    document = window.act("default", "Monsters", uid_of(demo_library, "Monsters", "New list: Monsters", view), view, ctx=demo_library)
    (row,) = [row for row in rows_of(window.search("moreau", ctx=demo_library)) if row["title.text"] == moreau]
    assert row["subtitle.text"].startswith("fiction/sci-fi · list: Monsters"), (
        "a book that comes to the nook by a list is settled as by To the nook"
    )
    assert document["variables"]["view"] == "", "so no genre is asked for"
