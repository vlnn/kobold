import pytest
from hoard import api
from hoard.items import Head, Item

from kobold import KIND, settling, showcase, window

HEAD = Head("picker", "Frankenstein", "pick a tag")
HORROR = Item("choice:horror", "fiction/horror", "suggested · 80%", verb="set_tag")
SCI_FI = Item("choice:sci-fi", "fiction/sci-fi", "suggested · 90%", verb="set_tag")
CLASSICS = Item("choice:classics", "fiction/classics", "", verb="set_tag")
BOOK = Item("book", "Frankenstein", "fiction/horror? · nook", verb="open")


@pytest.mark.parametrize(
    ("rows", "leading", "why"),
    [
        ((HEAD, HORROR, CLASSICS), HORROR, "the suggested genre is the one ↩ should take"),
        ((HEAD, CLASSICS, HORROR), HORROR, "wherever it stands in the list"),
        ((HEAD, CLASSICS), None, "with no suggestion ↩ should not tag a book with whatever comes first"),
        ((HEAD, BOOK), None, "a list of books is not a picker"),
    ],
)
def test_the_suggested_genre_leads_a_picker(rows, leading, why):
    assert settling.leading(rows, typed="") == leading, why


def test_a_typed_genre_leads_once_it_is_typed():
    assert settling.leading((HEAD, CLASSICS), typed="clas") == CLASSICS, "what was typed for is what ↩ takes"


@pytest.mark.parametrize(
    ("rows", "sure", "why"),
    [
        ((HEAD, SCI_FI, CLASSICS), SCI_FI, "nine in ten is sure enough to set without asking"),
        ((HEAD, HORROR, CLASSICS), None, "eight in ten is a suggestion, and is asked about"),
        ((HEAD, CLASSICS), None, "nothing suggested, nothing set"),
    ],
)
def test_a_genre_is_sure_from_ninety_percent(rows, sure, why):
    assert settling.sure(rows) == sure, why


@pytest.fixture
def demo_library(tmp_path):
    environ = {"alfred_workflow_data": str(tmp_path / "data"), "alfred_workflow_cache": str(tmp_path / "cache")}
    showcase.switch(environ)
    return showcase.settings_in(environ)


def rows_of(document: dict) -> list:
    return document["update"]["ids"]["books"]["data"]["src"]


def selected_title(document: dict) -> str:
    chosen = document["update"]["ids"]["books"]["select"]
    return next(row["title.text"] for row in rows_of(document) if row["uid"] == chosen)


def uid_of(title: str, ctx) -> str:
    return next(row["uid"] for row in rows_of(window.search(title, ctx=ctx)) if row["title.text"] == title)


def subtitle_of(title: str, ctx) -> str:
    return next(row["subtitle.text"] for row in rows_of(window.search(title, ctx=ctx)) if row["title.text"] == title)


def sent_to_the_nook(title: str, ctx) -> dict:
    menu = window.menu("one", title, uid_of(title, ctx), ctx=ctx)
    entry = next(row["uid"] for row in rows_of(menu) if row["title.text"] == "To the nook")
    return window.act("default", "", entry, menu["variables"]["view"], menu["variables"]["back"], menu["variables"]["backview"], ctx=ctx)


def test_the_picker_opens_on_the_suggested_genre(demo_library):
    picker = window.act("cmd", "Frankenstein", uid_of("Frankenstein", demo_library), ctx=demo_library)
    assert selected_title(picker) == "fiction/horror", "↩ should take the suggestion without a ↓ first"


def test_the_picker_of_a_book_without_a_suggestion_opens_on_its_heading(demo_library):
    picker = window.act("cmd", "Лісова пісня", uid_of("Лісова пісня", demo_library), ctx=demo_library)
    assert selected_title(picker) == "Лісова пісня", "↩ there does nothing, as before"


def test_typing_in_the_picker_selects_the_first_genre_that_matches(demo_library):
    picker = window.act("cmd", "Лісова пісня", uid_of("Лісова пісня", demo_library), ctx=demo_library)
    narrowed = window.search("dra", picker["variables"]["view"], demo_library)
    assert selected_title(narrowed) == "drama", "the typed genre is under the cursor"


def test_asking_for_the_picker_of_a_book_kobold_is_sure_of_opens_it(demo_library):
    picker = window.act("cmd", "moreau", uid_of("The Island of Doctor Moreau", demo_library), ctx=demo_library)
    assert picker["variables"]["view"].startswith("tag #"), "⌘↩ asks for the picker, so the picker should open"
    assert selected_title(picker) == "fiction/sci-fi", "with the sure genre under the cursor"
    assert subtitle_of("The Island of Doctor Moreau", demo_library).startswith("fiction/sci-fi? "), "and nothing should be set before ↩"


def test_a_book_sent_to_the_nook_gets_the_genre_kobold_is_sure_of(demo_library):
    after = sent_to_the_nook("The Island of Doctor Moreau", demo_library)
    assert subtitle_of("The Island of Doctor Moreau", demo_library).startswith("fiction/sci-fi · "), "a 90% genre is set, not asked about"
    assert not after["variables"]["view"].startswith("tag"), "so no picker opens"
    assert "fiction/sci-fi" in after["update"]["ids"]["notice"]["text"], "and the footer says which genre was set"


def test_a_book_sent_to_the_nook_is_asked_about_a_genre_kobold_is_less_sure_of(demo_library):
    after = sent_to_the_nook("Zakhar Berkut", demo_library)
    assert after["variables"]["view"].startswith("tag #"), "80% is asked about"
    assert selected_title(after) == "fiction/historical", "with the suggestion under the cursor"


def test_several_books_sent_to_the_nook_get_the_genres_kobold_is_sure_of(demo_library):
    typed = "wells +library -vault -nook"
    menu = window.menu("all", typed, "", ctx=demo_library)
    entry = next(row["uid"] for row in rows_of(menu) if row["title.text"] == "To the nook")
    after = window.act(
        "default", "", entry, menu["variables"]["view"], menu["variables"]["back"], menu["variables"]["backview"], ctx=demo_library
    )
    left = [row["title.text"] for row in rows_of(after)]
    assert subtitle_of("The Invisible Man", demo_library).startswith("fiction/sci-fi · "), "the sure ones are set"
    assert "The Invisible Man" not in left and "The First Men in the Moon" in left, "and only the others are left waiting for a genre"


def book_id(title: str, ctx) -> str:
    return next(row.id for row in api.filter(KIND, title, ctx).rows if isinstance(row, Item) and row.title == title)


def in_the_nook_without_a_genre(title: str, ctx) -> None:
    api.act(KIND, "to_nook", [book_id(title, ctx)], ctx, follow_up=lambda _: None)


def place_of(title: str, ctx) -> str:
    return next(row["place.text"] for row in rows_of(window.search(title, ctx=ctx)) if row["title.text"] == title)


def finish_from_its_menu(title: str, ctx) -> dict:
    menu = window.menu("one", title, uid_of(title, ctx), ctx=ctx)
    entry = next(row["uid"] for row in rows_of(menu) if row["title.text"] == "Finish")
    where = menu["variables"]
    return window.act("default", "", entry, where["view"], where["back"], where["backview"], ctx=ctx)


def test_finish_on_a_book_whose_genre_kobold_is_sure_of_sets_it_and_files_the_book(demo_library):
    in_the_nook_without_a_genre("The Invisible Man", demo_library)
    after = finish_from_its_menu("The Invisible Man", demo_library)
    said = after["update"]["ids"]["notice"]["text"]
    assert "vault" in place_of("The Invisible Man", demo_library), "one press of Finish should be enough"
    assert "fiction/sci-fi" in said and "Finish: The Invisible Man" in said, "the footer says the genre set and the book filed"
    assert not after["variables"]["view"].startswith("tag"), "and no picker is left open"


def test_finish_on_a_book_with_a_less_sure_genre_still_asks(demo_library):
    after = finish_from_its_menu("Frankenstein", demo_library)
    assert after["variables"]["view"].startswith("tag #"), "80% is asked about before the book is filed"
    assert "nook" in place_of("Frankenstein", demo_library), "and the book waits in the nook for the answer"


def test_finish_for_every_book_found_files_the_ones_whose_genre_was_set(demo_library):
    in_the_nook_without_a_genre("The Invisible Man", demo_library)
    menu = window.menu("all", "+nook +untagged", "", ctx=demo_library)
    entry = next(row["uid"] for row in rows_of(menu) if row["title.text"] == "Finish")
    where = menu["variables"]
    window.act("default", "", entry, where["view"], where["back"], where["backview"], ctx=demo_library)
    assert "vault" in place_of("The Invisible Man", demo_library), "the book with a sure genre is filed"
    assert "nook" in place_of("Frankenstein", demo_library), "the others are not"


def test_an_action_for_some_books_leaves_the_genres_of_the_others_alone(demo_library):
    in_the_nook_without_a_genre("The Invisible Man", demo_library)
    menu = window.menu("all", "wells +library -vault -nook", "", ctx=demo_library)
    entry = next(row["uid"] for row in rows_of(menu) if row["title.text"] == "To the nook")
    where = menu["variables"]
    window.act("default", "", entry, where["view"], where["back"], where["backview"], ctx=demo_library)
    assert subtitle_of("The Island of Doctor Moreau", demo_library).startswith("fiction/sci-fi · "), "a book that was sent gets its genre"
    assert subtitle_of("The Invisible Man", demo_library).startswith("fiction/sci-fi? "), "one that was in the nook already is not touched"
