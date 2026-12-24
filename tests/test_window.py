import json
import os

import pytest
from hoard import api
from hoard.items import Head, Items

from kobold import KIND, absent, cells, latest, menus, scope, verbs, views, window

NOW = 1_700_100_000


def ids(document: dict) -> dict:
    return document["update"]["ids"]


def titles(document: dict) -> list:
    return [row["title.text"] for row in ids(document)["books"]["data"]["src"]]


def rows_of(document: dict) -> list:
    return ids(document)["books"]["data"]["src"]


def uid_of(ctx, typed: str, title: str, view: str = "") -> str:
    return next(row["uid"] for row in rows_of(window.search(typed, view, ctx)) if row["title.text"] == title)


def where(document: dict) -> tuple:
    variables = document["variables"]
    return variables["view"], variables["back"], variables["backview"]


def chosen_from(document: dict, text: str, ctx) -> dict:
    uid = next(row["uid"] for row in rows_of(document) if row["title.text"].startswith(text))
    return window.menu("one", "", uid, *where(document), ctx)


def notes(document: dict) -> list:
    return [row["subtitle.text"] for row in rows_of(document)]


@pytest.fixture
def workflow_environment(shelved, monkeypatch):
    monkeypatch.setenv("alfred_workflow_data", shelved.data)
    monkeypatch.setenv("alfred_workflow_cache", shelved.cache)
    for name, value in shelved.config.items():
        monkeypatch.setenv(name, value)


@pytest.fixture
def opened(mocker):
    return mocker.patch("hoard.alfred.macos.subprocess.run")


def test_an_empty_search_lists_every_book(shelved):
    assert sorted(titles(window.search("", ctx=shelved))) == ["Dhalgren", "Nova", "Ubik"], "an empty search should list the whole index"


def test_a_search_selects_its_first_row_and_shows_it(shelved):
    document = window.search("ubik", ctx=shelved)
    first = ids(document)["books"]["data"]["src"][0]
    assert ids(document)["books"]["select"] == first["uid"], "a new search should select its first row"
    assert ids(document)["d_title"]["text"] == "Ubik", "the pane should show the selected row"
    assert document["variables"]["picked"] == first["uid"], "the pulse should hear which row is selected"


@pytest.mark.parametrize(
    ("label", "text"), [("n_nook", "nook 1"), ("n_vault", "vault 1"), ("n_library", "library 2"), ("n_untagged", "untagged 3")]
)
def test_the_header_counts_each_shelf(shelved, label, text):
    assert ids(window.search("", ctx=shelved))[label]["text"] == text, f"{label} should read {text}"


def test_an_idle_search_leaves_the_pulse_alone_and_hides_the_job(shelved):
    document = window.search("", ctx=shelved)
    assert "pulse" not in document, "only a tick may stop the pulse: a search does not know a job was just started"
    assert ids(document)["job"]["colour"] == cells.CLEAR, "an idle job bar should be invisible"
    assert ids(document)["jobtext"]["text"] == "", "an idle job should say nothing"


def test_a_running_job_drives_the_bar_and_the_pulse(shelved, mocker):
    mocker.patch("hoard._worker.running", return_value=True)
    document = window.search("", ctx=shelved)
    assert document["pulse"] == {"interval": window.BEAT}, "a running job should be polled"
    assert ids(document)["jobtext"]["text"], "the job should be named beside its bar"
    assert ids(document)["job"]["colour"] == window.ACCENT, "a running job should show its bar"
    assert sorted(titles(document)) == ["Dhalgren", "Nova", "Ubik"], "the job should not take a row in the list"


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        ((Head("updating", "Updating the index…", "25 of 100 checked"),), 0.25),
        ((Head("updating", "Updating the index…", "counting files"),), 0.0),
        ((Head("updating", "Embedding…", "3 of 0 embedded"),), 0.0),
        ((), 0.0),
    ],
)
def test_the_job_bar_follows_the_count(rows, expected):
    assert window.job_of(Items(rows))["job"]["progress"] == expected, "the bar should show done over total"


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("+nook", ["Ubik"]),
        ("delany +library -vault", ["Nova"]),
        ("nook", ["No match for nook"]),
        ("done", ["No match for done"]),
        ("fix", ["Tidy the device"]),
        ("updt", ["Update the index"]),
        ("stats", ["Stats"]),
        ("ubik", ["Ubik"]),
    ],
)
def test_the_input_only_searches(shelved, typed, expected):
    assert titles(window.search(typed, ctx=shelved)) == expected, f"{typed!r} should list {expected}: no word is a command"


def test_an_action_row_comes_before_the_books_its_word_finds(shelved, mocker):
    mocker.patch("kobold.actions.matching", return_value=[next(a for a in window.actions.ACTIONS if a.name == "stats")])
    assert titles(window.search("ubik", ctx=shelved)) == ["Stats", "Ubik"], "an action a word names should be the first row of its search"


@pytest.mark.parametrize(
    ("typed", "label", "text"),
    [
        ("+nook", "n_nook", "+nook 1"),
        ("-vault dune", "n_vault", "-vault 1"),
        ("+u", "n_untagged", "+untagged 3"),
        ("+nook", "n_vault", "vault 1"),
    ],
)
def test_the_header_marks_the_filters_in_use(shelved, typed, label, text):
    assert ids(window.search(typed, ctx=shelved))[label]["text"] == text, f"{label} should read {text} while {typed!r} is typed"


def test_a_search_says_when_it_found_more_than_it_shows(shelved, mocker):
    mocker.patch("kobold.window.total_of", return_value=57)
    assert ids(window.search("delany", ctx=shelved))["status"]["text"] == "57 found · the first 2 shown", (
        "the footer should count what ⌘⇧↩ would take"
    )


@pytest.mark.parametrize(
    ("typed", "name", "expected"), [("", "nook", "+nook "), ("delany +nook", "nook", "delany "), ("+nook", "bogus", "+nook ")]
)
def test_a_click_on_a_counter_narrows_the_search(shelved, typed, name, expected):
    document = window.toggle(name, typed, ctx=shelved)
    assert ids(document)["query"]["text"] == expected, "the filter should be typed for the reader, ready for more words"
    assert document["variables"]["view"] == "", "a filter belongs to the search"


def test_return_on_a_book_lists_what_can_be_done_with_it(shelved):
    nova = uid_of(shelved, "nova", "Nova")
    document = window.menu("one", "nova", nova, ctx=shelved)
    assert where(document) == (f"menu #{nova} to_nook", "nova", ""), "the menu is a list in the window, with the search to go back to"
    assert titles(document) == [
        "To the nook",
        "Open",
        "To a list…",
        "Genre…",
        "More like it",
        "Reveal in Finder",
        "Quick Look",
        "Copy its path",
        "Every book found…",
    ], "a library book should offer what can be done with it, its usual action first"
    assert notes(document)[3] == "Nova · ⌘↩", "each row names the book and the key that skips the menu"
    assert ids(document)["books"]["select"] == rows_of(document)[0]["uid"], "↩ ↩ should do the usual thing"
    assert ids(document)["query"]["text"] == "", "the field should be free to narrow the actions"


@pytest.mark.parametrize("text", ["king\n", "ki\nng", "\nking", "ki\tng", "king\t"])
def test_a_search_that_holds_a_typed_key_is_left_to_the_keys_own_answer(shelved, text):
    assert window.search(text, ctx=shelved) == {}, "the list should not be redrawn under what ↩ or ⇥ is about to show"


@pytest.mark.parametrize("text", ["nova\n", "no\nva", "\r\nnova"])
def test_a_line_break_in_the_field_is_return_on_the_selected_row(shelved, text):
    nova = uid_of(shelved, "nova", "Nova")
    document = window.keyed(text, nova, ctx=shelved)
    assert where(document) == (f"menu #{nova} to_nook", "nova", ""), "↩ should open the book's menu, wherever the caret was"
    assert ids(document)["query"]["text"] == "", "and the field should be free to narrow the actions"


@pytest.mark.parametrize(("text", "uid", "line"), [("zzzz\n", "head:none", "zzzz"), ("zz\tzz", "head:none", "zzzz"), ("\n", "", "")])
def test_a_typed_key_with_nothing_to_do_only_mends_the_field(shelved, text, uid, line):
    assert window.keyed(text, uid, ctx=shelved) == {"update": {"ids": {"query": {"text": line}}}}, (
        f"{text!r} should leave {line!r} in the field and the list as it is"
    )


@pytest.mark.parametrize(("shown", "expected"), [("ubik", "Nova"), ("nov", "Nova"), ("nova", "Ubik"), ("nova ", "Ubik"), (None, "Ubik")])
def test_return_ahead_of_the_search_is_meant_for_what_the_line_finds_first(shelved, shown, expected):
    document = window.keyed("nova\n", uid_of(shelved, "ubik", "Ubik"), shown=shown, ctx=shelved)
    opened_for = uid_of(shelved, expected.lower(), expected)
    assert document["variables"]["view"].startswith(f"menu #{opened_for} "), (
        f"with {shown!r} listed and nova typed, ↩ should open the menu of {expected}"
    )


def test_return_ahead_of_a_narrowed_menu_does_the_entry_the_line_leaves(shelved, opened):
    menu = window.menu("one", "ubik", uid_of(shelved, "ubik", "Ubik"), ctx=shelved)
    assert window.keyed("reveal\n", rows_of(menu)[0]["uid"], *where(menu), shelved, shown="") == {"finish": {}}, (
        "the entry typed for should be done, not the one that was selected before the menu was narrowed"
    )
    assert opened.call_args.args[0][:-1] == ["open", "-R"], "which here reveals the book"


@pytest.mark.parametrize(("text", "line"), [("zzzz\n", "zzzz"), ("zz\tzz", "zzzz")])
def test_a_typed_key_that_did_nothing_takes_its_working_note_off_again(workflow_environment, text, line):
    assert window.run("typed", [text, "head:none", "", "", "", line]) == {
        "update": {"ids": {"query": {"text": line}, "hint": {"hidden": True}, "notice": window.said("")}}
    }, "the shim wrote Working… when it saw the key, so the answer should clear it"


def test_a_step_back_from_a_books_menu_stands_on_that_book(shelved):
    listed = rows_of(window.search("delany", "", shelved))
    book = next(row["uid"] for row in listed[1:] if not row["uid"].startswith("head:"))
    menu = window.menu("one", "delany", book, ctx=shelved)
    back = window.leave(*where(menu), ctx=shelved)
    assert ids(back)["books"]["select"] == book, "the cursor should be where it was, not on the first row"
    assert back["variables"]["picked"] == book, "and a tick should keep it there"


@pytest.mark.parametrize("entry", ["Genre", "More like it"])
def test_a_step_back_to_a_menu_stands_on_the_entry_that_was_opened(shelved, entry):
    menu = book_menu(shelved, "ubik", "Ubik")
    uid = next(row["uid"] for row in rows_of(menu) if row["title.text"].startswith(entry))
    back = window.leave(*where(chosen_from(menu, entry, shelved)), ctx=shelved)
    assert ids(back)["books"]["select"] == uid, f"the cursor should be back on {entry}"


def test_every_book_found_is_offered_from_a_menu_that_has_a_menu_behind_it(shelved):
    menu = book_menu(shelved, "ubik", "Ubik")
    every = next(row["uid"] for row in rows_of(menu) if row["title.text"].startswith(menus.FOR_EVERY.title))
    behind = views.behind(views.Spot("", "menu #abc open", "ubik", ""))
    document = window.act("default", "", every, menu["variables"]["view"], *behind, shelved)
    assert document["variables"]["view"] == "menu #* ubik", "the search two steps back is what every book found means"


@pytest.mark.parametrize(
    ("mode", "args", "claims"),
    [("leave", ["help", "nova", ""], 1), ("toggle", ["nook", "", ""], 1), ("copy", ["zzzz", "head:none", ""], 0), ("opened", ["nova"], 0)],
)
def test_a_key_that_rewrites_the_field_outruns_a_search_still_on_its_way(workflow_environment, mocker, mode, args, claims):
    claim = mocker.patch("kobold.window.latest.claim")
    window.run(mode, args)
    assert claim.call_count == claims, f"{mode} should {'drop' if claims else 'leave'} an older search's answer"


def test_a_tab_in_the_field_puts_the_selected_book_there(shelved):
    document = window.keyed("no\t", uid_of(shelved, "no", "Nova"), ctx=shelved)
    assert went(document) == ("", "Nova "), "⇥ should turn the line into a search for the book's title"


def test_a_typed_key_that_closes_the_window_leaves_the_field_alone(shelved, opened):
    menu = window.menu("one", "ubik", uid_of(shelved, "ubik", "Ubik"), ctx=shelved)
    assert window.keyed("\n", rows_of(menu)[0]["uid"], *where(menu), shelved) == {"finish": {}}, (
        "↩ on Open should only close the window, with no field left to mend"
    )


@pytest.mark.parametrize(
    ("typed", "view", "message"),
    [("", "", window.NEEDS_A_SEARCH), ("zzzz", "", window.NO_BOOKS), ("sci", "tag #abc", window.NEEDS_A_SEARCH)],
)
def test_the_menu_for_all_with_nothing_to_take_says_why(shelved, typed, view, message):
    assert window.menu("all", typed, "", view, ctx=shelved) == window.told(message), "the footer should say why nothing opened"


@pytest.mark.parametrize(
    ("typed", "expected"),
    [("", "Actions for: Nova"), ("fin", "Actions for: Nova")],
)
def test_a_book_menu_is_headed_with_its_book(shelved, typed, expected):
    view = f"menu #{uid_of(shelved, '', 'Nova')} to_nook"
    assert ids(window.search(typed, view, shelved))["status"]["text"] == expected, "the footer should say whose actions these are"


def test_the_menu_for_all_is_headed_with_its_search(shelved):
    document = window.menu("all", "delany", "", ctx=shelved)
    assert ids(document)["status"]["text"] == "Actions for every book found · delany", "the footer should say which books these are"


def test_a_menu_narrowed_to_nothing_says_so(shelved):
    view = f"menu #{uid_of(shelved, '', 'Nova')} to_nook"
    assert titles(window.search("zzzz", view, shelved)) == [menus.NO_SUCH.title], (
        "a menu with no entry left should not look like a list still loading"
    )


def test_a_book_menu_leads_to_the_menu_for_every_book_found(shelved):
    document = chosen_from(window.menu("one", "delany", uid_of(shelved, "delany", "Nova"), ctx=shelved), "Every book", shelved)
    assert where(document) == ("menu #* delany", "delany", ""), "the last row should do what ⌘⇧↩ does, without needing the key"


def test_every_book_found_needs_a_search_too(shelved):
    document = chosen_from(window.menu("one", "", uid_of(shelved, "", "Nova"), ctx=shelved), "Every book", shelved)
    assert document == window.told(window.NEEDS_A_SEARCH), "from home there is no search to take every book of"


def test_typing_in_the_menu_narrows_the_actions(shelved):
    view = f"menu #{uid_of(shelved, '', 'Nova')} to_nook"
    document = window.search("fin", view, shelved)
    assert (titles(document), document["variables"]["view"]) == (["Reveal in Finder"], view), (
        "typing should filter the actions, as in Alfred"
    )


@pytest.mark.parametrize(
    ("title", "offered", "withheld"),
    [
        ("Ubik", ["Open", "Finish"], ["To the nook", "Fix its place and name", "Remove"]),
        ("Dhalgren", ["To the nook", "Fix its place and name", "Remove"], ["Finish"]),
    ],
)
def test_a_menu_offers_only_what_fits_the_book(shelved, title, offered, withheld):
    shown = titles(window.menu("one", "", uid_of(shelved, "", title), ctx=shelved))
    assert [text for text in offered if text in shown] == offered, f"{title} should offer {offered}"
    assert not [text for text in withheld if text in shown], f"{title} should not offer {withheld}"


def test_a_finished_book_at_home_offers_finish_first(shelved, kobo):
    (kobo / "Nook" / "ubik.sdr" / "metadata.epub.lua").write_text('return { percent_finished = 1, summary = { status = "complete" } }')
    api.update(KIND, shelved)
    assert titles(window.menu("one", "", uid_of(shelved, "", "Ubik"), ctx=shelved))[0] == "Finish", (
        "the menu should lead with what the home row is there for"
    )


def test_to_the_nook_from_the_menu_brings_the_book_and_asks_its_genre(shelved, kobo):
    nova = uid_of(shelved, "nova", "Nova")
    document = chosen_from(window.menu("one", "nova", nova, ctx=shelved), "To the nook", shelved)
    assert any(name.startswith("Delany") for name in os.listdir(kobo / "Nook")), "Nova should be copied into the nook"
    assert ids(document)["notice"]["text"] == "To the nook: Nova", "the footer should say what happened"
    assert where(document) == (f"tag #{nova}", "nova", ""), "a book without a genre should land in the picker, the search still remembered"
    assert "genres" in ids(document)["hint"]["text"], "and the field should say what typing does now"


def test_an_action_without_a_follow_up_returns_to_the_search(shelved, mocker):
    mocker.patch("hoard.api.act", return_value="Remove: Dhalgren")
    document = chosen_from(window.menu("one", "delany", uid_of(shelved, "delany", "Dhalgren"), ctx=shelved), "Remove", shelved)
    assert (document["variables"]["view"], ids(document)["query"]["text"]) == ("", "delany"), (
        "the search should come back with what was typed"
    )
    assert ids(document)["notice"]["text"] == "Remove: Dhalgren", "and the footer should say what happened"


def test_typing_in_the_picker_narrows_the_genres(shelved):
    picker = f"tag #{uid_of(shelved, '', 'Nova')}"
    document = window.search("zzz", picker, shelved)
    assert document["variables"]["view"] == picker, "typing should stay in the picker"
    assert titles(document)[-1] == "New tag: zzz", "and offer what was typed as a new genre"


def test_picking_a_genre_returns_to_the_interrupted_search(shelved):
    picker = f"tag #{uid_of(shelved, '', 'Nova')}"
    choice = uid_of(shelved, "", "fiction/sci-fi", picker)
    document = window.menu("one", "", choice, picker, "nova", "", shelved)
    assert ids(document)["notice"]["text"] == "Tagged Nova: fiction/sci-fi", "↩ on a genre should set it"
    assert (document["variables"]["typed"], document["variables"]["view"]) == ("nova", ""), (
        "the window should go back to the interrupted search"
    )
    assert ids(document)["query"]["text"] == "nova", "and type it again"


def test_a_step_back_leaves_a_view_for_the_search_it_interrupted(shelved):
    document = window.leave("menu #abc", "nova", "", shelved)
    assert (document["variables"]["view"], ids(document)["query"]["text"]) == ("", "nova"), "← should bring the search back"


def test_a_step_back_in_a_search_closes_the_window(shelved):
    assert window.leave("", "", "", shelved) == {"finish": {}}, "one step back from the search has nowhere to go but out"


def test_fix_from_the_menu_fixes_that_book_alone(shelved, mocker):
    opened_menu = window.menu("one", "", uid_of(shelved, "", "Dhalgren"), ctx=shelved)
    act = mocker.patch("hoard.api.act", return_value="Fixed dhalgren.epub")
    document = chosen_from(opened_menu, "Fix", shelved)
    kind, verb, args = act.call_args.args[:3]
    assert (verb, args) == ("apply", ["plan:"]), "the fix should be hoard's own, so that undo knows it"
    assert kind.lint is not KIND.lint, "narrowed to the one book"
    assert ids(document)["notice"]["text"] == "Fixed dhalgren.epub", "and the footer should say so"


@pytest.mark.parametrize("entry", ["Open", "Reveal"])
def test_opening_and_revealing_close_the_window(shelved, opened, entry):
    document = chosen_from(window.menu("one", "", uid_of(shelved, "", "Ubik"), ctx=shelved), entry, shelved)
    assert document == {"finish": {}}, "the window should get out of the way of what it opened"
    assert opened.call_args.args[0][0] == "open", f"{entry} should hand the file to macOS"


def test_quick_look_from_the_menu_previews_and_returns(shelved, mocker):
    popen = mocker.patch("kobold.window.subprocess.Popen")
    document = chosen_from(window.menu("one", "ubik", uid_of(shelved, "ubik", "Ubik"), ctx=shelved), "Quick Look", shelved)
    assert popen.call_args.args[0][:2] == ["qlmanage", "-p"], "the book should be previewed"
    assert document["variables"]["view"] == "", "over the search it came from"


def test_copying_the_path_from_the_menu(shelved, kobo):
    document = chosen_from(window.menu("one", "", uid_of(shelved, "", "Ubik"), ctx=shelved), "Copy", shelved)
    assert document["copy"] == {"type": "text", "src": str(kobo / "Nook" / "ubik.epub")}, "Alfred should put the path on the clipboard"
    assert ids(document)["notice"]["text"] == window.COPIED, "and the footer should say so"


def test_a_menu_of_a_book_that_left_the_index_says_so(shelved):
    assert titles(window.search("", "menu #gone", shelved)) == [menus.GONE.title], "a stale menu should not pretend"
    assert window.act("default", "", "head:none", "menu #gone", ctx=shelved) == {}, "and ↩ there does nothing"


@pytest.mark.parametrize(
    ("typed", "view", "message"), [("", "", window.NEEDS_A_SEARCH), ("", "stats", window.NEEDS_A_SEARCH), ("zzzz", "", window.NO_BOOKS)]
)
def test_the_menu_for_all_needs_books_a_search_found(shelved, typed, view, message):
    assert window.menu("all", typed, "", view, ctx=shelved) == window.told(message), "⌘⇧↩ should never take the whole library by accident"


def test_the_menu_for_all_pictures_the_books_beside_it(shelved):
    shown = ids(window.menu("all", "delany", "", ctx=shelved))
    assert [shown[pane]["hidden"] for pane in window.PANES] == [True, True, False, True], "the covers should take the pane"
    grid, count, _ = shown["mosaicpane"]["components"]
    assert (len(grid["components"]), count["text"]) == (2, "2 books"), "one cover for each Delany, and how many they are"
    assert window.menu("all", "delany", "", ctx=shelved)["update"]["relayout"] is True, "new components need laying out"


def test_a_book_menu_keeps_the_book_pane(shelved):
    shown = ids(window.menu("one", "", uid_of(shelved, "", "Nova"), ctx=shelved))
    assert [shown[pane]["hidden"] for pane in window.PANES] == [False, True, True, True], "one book needs no mosaic"


def test_shift_return_lists_what_can_be_done_with_every_book_found(shelved):
    document = window.menu("all", "delany", "", ctx=shelved)
    assert where(document) == ("menu #* delany", "delany", ""), "the menu remembers which books it is for"
    assert list(zip(titles(document), notes(document)))[:5] == [
        ("To the nook", "2 of the 2 books found"),
        ("To one list…", "2 of the 2 books found"),
        ("Fix places and names", "1 of the 2 books found"),
        ("Find covers for those without a good one", "1 of the 2 books found"),
        ("Remove", "1 of the 2 books found"),
    ], "each row should count what it would take"
    assert titles(document)[5:] == ["Tag all 2 without a genre…", "Genre for all 2…"], "then the genres"


@pytest.mark.parametrize(
    ("typed", "expected"), [("+untagged", "Tag all 3 without a genre…"), ("delany +library", menus.NO_GENRE_FOR_PLACES)]
)
def test_one_genre_for_all_is_offered_only_where_one_batch_can_set_it(shelved, typed, expected):
    assert titles(window.menu("all", typed, "", ctx=shelved))[-1] == expected, f"{typed!r} should end its menu with {expected}"


def test_a_place_filter_withholds_the_genre_for_all(shelved):
    document = window.menu("all", "+library", "", ctx=shelved)
    assert notes(document)[-1] == menus.WHY_NOT, "the row should say why"
    assert chosen_from(document, menus.NO_GENRE_FOR_PLACES, shelved) == {}, "and ↩ on it does nothing"


def test_to_the_nook_for_all_takes_only_what_the_filters_found(shelved, kobo):
    document = chosen_from(window.menu("all", "+library -vault", "", ctx=shelved), "To the nook", shelved)
    assert ids(document)["notice"]["text"] == "To the nook: Nova", "only the book the device lacks should be imported"
    assert os.path.exists(kobo / "01_Fiction" / "02_Sci-Fi" / "dhalgren.epub"), "the vault book should stay where it is"


def test_genre_for_all_opens_the_picker_for_them(shelved):
    document = chosen_from(window.menu("all", "delany", "", ctx=shelved), "Genre for all", shelved)
    assert where(document) == ("tag #**delany", "0:delany", "menu #* delany"), (
        "one genre should be picked for every Delany, with the menu behind"
    )
    assert titles(document)[0] == "Retag all 2", "and the picker should say how many it will tag"


def book_menu(ctx, typed: str, title: str, view: str = "") -> dict:
    return window.menu("one", typed, uid_of(ctx, typed, title, view), view, ctx=ctx)


@pytest.mark.parametrize(("entry", "opened_view"), [("Genre", "tag #{}"), ("More like it", "like #{}")])
def test_a_step_back_from_what_a_menu_opened_returns_to_the_menu(shelved, entry, opened_view):
    menu = book_menu(shelved, "ubik", "Ubik")
    shown = chosen_from(menu, entry, shelved)
    assert shown["variables"]["view"] == opened_view.format(uid_of(shelved, "ubik", "Ubik")), f"{entry} should open its list"
    back = window.leave(*where(shown), ctx=shelved)
    assert where(back) == where(menu), "← should lead to the menu that opened it, which still knows its search"
    assert titles(back) == titles(menu), "with its entries as they were"


def test_two_steps_back_from_a_picker_reach_the_view_behind_the_menu(shelved):
    menu = book_menu(shelved, "delany", "Nova", "stats")
    back = window.leave(*where(window.leave(*where(chosen_from(menu, "Genre", shelved)), ctx=shelved)), ctx=shelved)
    assert (back["variables"]["view"], ids(back)["query"]["text"]) == ("stats", "delany"), (
        "the stats the menu was opened in, narrowed as they were"
    )


def test_a_pick_in_a_picker_opened_from_a_menu_returns_to_the_search(shelved):
    picker = chosen_from(book_menu(shelved, "nova", "Nova"), "Genre", shelved)
    choice = next(row["uid"] for row in rows_of(picker) if row["title.text"] == "fiction/sci-fi")
    document = window.menu("one", "", choice, *where(picker), shelved)
    assert (document["variables"]["typed"], document["variables"]["view"]) == ("nova", ""), (
        "once the genre is set the menu has nothing left to ask"
    )


@pytest.mark.parametrize(
    ("menu", "expected"),
    [
        (views.Spot("", "menu #abc open", "delany +nook", ""), views.Spot("", "menu #abc open", "delany +nook", "")),
        (views.Spot("", "menu #abc open", "delany", "stats"), views.Spot("", "menu #abc open", "delany", "stats")),
        (views.Spot("", "menu #* 12:30", "12:30", ""), views.Spot("", "menu #* 12:30", "12:30", "")),
        (views.Spot("", "menu #abc open", "", "like #f00"), views.Spot("", "menu #abc open", "", "like #f00")),
    ],
)
def test_the_way_back_through_a_menu_keeps_the_menus_own(menu, expected):
    assert views.menu_behind(views.Spot("", "tag #abc", *views.behind(menu))) == expected, (
        f"{menu} should be found again behind what it opened"
    )


@pytest.mark.parametrize(("back", "backview"), [("nova", ""), ("delany", "stats"), ("3:abc", "like #f00")])
def test_a_view_that_no_menu_opened_has_no_menu_behind_it(back, backview):
    assert views.menu_behind(views.Spot("", "tag #abc", back, backview)) is None, f"{backview!r} is not a menu to step back to"


def test_a_book_key_in_its_menu_acts_on_that_book(shelved):
    menu = book_menu(shelved, "ubik", "Ubik")
    document = window.act("cmd", "", rows_of(menu)[0]["uid"], *where(menu), shelved)
    assert document["variables"]["view"] == f"tag #{uid_of(shelved, 'ubik', 'Ubik')}", "⌘↩ should open the genre picker for the menu's book"
    assert where(window.leave(*where(document), ctx=shelved)) == where(menu), "and a step back should return to the menu"


def test_revealing_with_its_key_in_a_menu_closes_the_window(shelved, opened):
    menu = book_menu(shelved, "ubik", "Ubik")
    assert window.act("alt", "", "", *where(menu), shelved) == {"finish": {}}, (
        "⌘⌥↩ should reveal the menu's book whatever entry is selected"
    )
    assert opened.call_args.args[0][:-1] == ["open", "-R"], "by handing its file to Finder"


@pytest.mark.parametrize(("key", "view"), [("cmd", "menu #* delany"), ("ctrl", "menu #gone open"), ("hyper", None)])
def test_a_key_a_menu_has_no_entry_for_does_nothing(shelved, key, view):
    view = view or book_menu(shelved, "ubik", "Ubik")["variables"]["view"]
    assert window.act(key, "", "", view, "delany", ctx=shelved) == {}, f"{key} in {view} should be ignored"


def test_quick_look_in_a_menu_previews_the_menus_book(shelved, kobo, mocker):
    popen = mocker.patch("kobold.window.subprocess.Popen")
    menu = book_menu(shelved, "ubik", "Ubik")
    window.look("", rows_of(menu)[0]["uid"], menu["variables"]["view"], ctx=shelved)
    assert popen.call_args.args[0] == ["qlmanage", "-p", str(kobo / "Nook" / "ubik.epub")], "⌘Y should show the book, not the entry"


@pytest.mark.parametrize("in_its_menu", [False, True])
def test_the_copy_key_copies_the_path_of_the_book_in_hand(shelved, kobo, in_its_menu):
    view = book_menu(shelved, "ubik", "Ubik")["variables"]["view"] if in_its_menu else ""
    uid = "" if in_its_menu else uid_of(shelved, "ubik", "Ubik")
    document = window.copy("ubik", uid, view, ctx=shelved)
    assert document["copy"] == {"type": "text", "src": str(kobo / "Nook" / "ubik.epub")}, "Alfred should put the path on the clipboard"
    assert ids(document) == {"notice": window.said(window.COPIED)}, "and only the footer should change"


def test_the_copy_key_does_nothing_on_a_row_without_a_file(shelved):
    assert window.copy("zzzz", "head:none", ctx=shelved) == {}, "a row that is not a file has no path to copy"


@pytest.mark.parametrize(("view", "leaves"), [("", False), ("stats", True), ("menu #abc open", True)])
def test_the_left_arrow_steps_back_everywhere_but_in_the_search(shelved, view, leaves):
    document = window.arrow_back(view, "nova", "", shelved)
    assert (document == window.leave(view, "nova", "", shelved)) is leaves, (
        f"← in {view!r} should {'step back' if leaves else 'do nothing'}"
    )
    assert bool(document) is leaves, "and in the search it should not close the window"


@pytest.mark.parametrize(("mode", "args"), [("act", ["hyper", "", "head:none"]), ("menu", ["one", "zzzz", "head:none"])])
def test_a_key_that_did_nothing_takes_its_working_note_off_again(workflow_environment, mode, args):
    assert window.run(mode, args) == window.told(""), f"{mode} writes Working… before it asks, so an empty answer should clear it"


@pytest.mark.parametrize(("typed", "hidden"), [("nova", True), ("", False)])
def test_the_hint_behind_the_field_gives_way_to_a_line(workflow_environment, typed, hidden):
    shown = ids(window.run("toggle", ["nook", typed, ""]))
    assert shown["hint"]["hidden"] is True, "a filter was typed into the field, so the hint should be out of its way"
    assert ids(window.run("leave", ["help", typed, ""]))["hint"]["hidden"] is hidden, f"back in a field that holds {typed!r}"


def test_the_line_the_window_was_opened_with_is_put_in_once_it_shows(workflow_environment):
    assert window.run("opened", ["nova"]) == {"update": {"ids": {"query": {"text": "nova"}, "hint": {"hidden": True}}}}, (
        "kb nova should show nova in the field, with the hint out of its way"
    )
    assert window.run("opened", [""]) == {}, "and an empty line leaves the field and its hint as they are"


def test_finishing_several_untagged_books_lists_them(shelved, mocker):
    opened_menu = window.menu("all", "+nook", "", ctx=shelved)
    mocker.patch("hoard.api.act", side_effect=lambda kind, verb, args, ctx, follow_up: follow_up("kb tag ") or "Finish: nothing to do")
    document = chosen_from(opened_menu, "Finish", shelved)
    assert ids(document)["query"]["text"] == "+nook +untagged", "the books that still need a genre are a search like any other"


def test_stats_fill_the_dashboard_instead_of_the_book_pane(shelved):
    shown = ids(window.search("", "stats", shelved))
    assert (shown["bookpane"]["hidden"], shown["statspane"]["hidden"]) == (True, False), "stats should swap the pane for the dashboard"
    assert shown["stats_all"]["components"], "the dashboard should have something in it"


def shown_panels(document: dict) -> list:
    return [name for name in scope.SCOPES if not ids(document)[scope.view(name)]["hidden"]]


def test_stats_open_on_the_overview(shelved):
    assert shown_panels(window.search("", "stats", shelved)) == ["all"], "the first row is the whole collection"


@pytest.mark.parametrize("name", scope.SCOPES)
def test_stats_fill_the_panel_of_every_scope(shelved, name):
    assert ids(window.search("", "stats", shelved))[scope.view(name)]["components"], (
        f"the {name} panel should be ready before the cursor gets there"
    )


@pytest.mark.parametrize(("picked", "expected"), [("head:stats:nook", "nook"), ("head:stats:vault", "vault"), ("head:stats:hoard", "all")])
def test_a_redraw_keeps_the_panel_of_the_row_under_the_cursor(shelved, picked, expected):
    document = window.tick("", picked, "stale", "", "stats", shelved)
    assert shown_panels(document) == [expected], f"the cursor on {picked} should keep the {expected} stats"


@pytest.mark.parametrize("name", scope.SCOPES)
def test_every_row_says_which_panel_to_show(shelved, name):
    assert all(scope.key(name) in row for row in rows_of(window.search("", "stats", shelved))), (
        "the selection action reads the panel to show from the row"
    )


def panel_texts(document: dict, name: str = "all") -> list:
    return [part.get("text") for part in flat(ids(document)[scope.view(name)]["components"])]


def flat(components) -> list:
    return [inner for component in components for inner in (component, *flat(component.get("components", ())))]


def test_typing_in_the_stats_narrows_them(shelved):
    document = window.search("delany", "stats", shelved)
    shown = ids(document)
    assert document["variables"]["view"] == "stats", "typing should stay in the stats"
    assert (shown["bookpane"]["hidden"], shown["statspane"]["hidden"]) == (True, False), "with the dashboard still beside"
    assert sorted(titles(document)) == ["Dhalgren", "Nova"], "the list should be the books the words found"
    assert "Shelves · 2 books" in panel_texts(document), "and the dashboard should count those books alone"


@pytest.mark.parametrize(
    ("typed", "expected"), [("+nook", "Shelves · 1 book"), ("delany -vault", "Shelves · 1 book"), ("+library", "Shelves · 2 books")]
)
def test_filters_narrow_the_stats_as_they_narrow_a_search(shelved, typed, expected):
    assert expected in panel_texts(window.search(typed, "stats", shelved)), f"{typed!r} should count {expected}"


def test_narrowed_stats_stay_on_one_panel_wherever_the_cursor_is(shelved):
    document = window.search("delany", "stats", shelved)
    assert all(not row[scope.key("all")] for row in rows_of(document)), "every found book should show the panel of the search"
    assert shown_panels(document) == ["all"], "which is the one shown"


def test_stats_of_nothing_say_so(shelved):
    document = window.search("zzzz", "stats", shelved)
    assert titles(document) == ["No match for zzzz"], "the list should say nothing matched"
    assert panel_texts(document) == ["No books found"], "and so should the dashboard"


def test_narrowed_stats_offer_no_actions(shelved):
    assert titles(window.search("stats", "stats", shelved)) == ["No match for stats"], (
        "words in the stats are a search for books, not for actions"
    )


def test_a_redraw_keeps_the_stats_narrowed(shelved):
    document = window.tick("delany", "", "stale", "", "stats", shelved)
    assert "Shelves · 2 books" in panel_texts(document), "a tick should count the same books the search did"


def test_emptying_the_field_brings_the_whole_stats_back(shelved):
    document = window.search("", "stats", shelved)
    assert "Shelves" in panel_texts(document), "with nothing typed the stats are of everything"
    assert titles(document)[1:4] == ["nook: 1", "vault: 1", "library: 2"], "and the rows are the places again"


def test_the_stats_say_they_can_be_narrowed(shelved):
    document = window.menu("one", "stats", "head:go:stats", ctx=shelved)
    assert ids(document)["hint"]["text"] == views.hint("stats"), "the field should say what typing does here"
    assert "narrow" in views.hint("stats"), "which is to narrow the stats"


@pytest.mark.parametrize(("typed", "name", "expected"), [("", "nook", "+nook "), ("delany +nook", "nook", "delany ")])
def test_a_click_on_a_counter_narrows_the_stats(shelved, typed, name, expected):
    document = window.toggle(name, typed, "stats", ctx=shelved)
    assert (document["variables"]["view"], ids(document)["query"]["text"]) == ("stats", expected), (
        "a filter clicked in the stats should stay there"
    )


def test_a_click_on_a_counter_elsewhere_still_searches(shelved):
    assert window.toggle("nook", "", "help", ctx=shelved)["variables"]["view"] == "", "only the stats keep a filter to themselves"


def test_the_counters_mark_the_filters_of_narrowed_stats(shelved):
    assert ids(window.search("+nook", "stats", shelved))["n_nook"]["text"].startswith("+nook"), "the counter should show the filter is on"


def test_a_book_in_the_stats_has_its_menu_and_comes_back(shelved):
    nova = uid_of(shelved, "delany", "Nova", "stats")
    document = window.menu("one", "delany", nova, "stats", ctx=shelved)
    assert where(document) == (f"menu #{nova} to_nook", "delany", "stats"), "the menu should remember the stats it came from"
    back = window.leave(*where(document), ctx=shelved)
    assert (back["variables"]["view"], ids(back)["query"]["text"]) == ("stats", "delany"), "← should return to the narrowed stats"


def test_the_menu_for_all_takes_the_books_of_narrowed_stats(shelved):
    document = window.menu("all", "delany", "", "stats", ctx=shelved)
    assert where(document) == ("menu #* delany", "delany", "stats"), "⌘⇧↩ should take what the stats count and remember where it was"


def test_return_on_an_action_row_opens_its_list(shelved):
    document = window.menu("one", "stats", "head:go:stats", ctx=shelved)
    assert (document["variables"]["view"], ids(document)["query"]["text"]) == ("stats", ""), (
        "↩ on Stats should open them and free the field"
    )
    assert ids(document)["statspane"]["hidden"] is False, "with the dashboard beside"


def test_help_is_a_list_of_its_own(shelved):
    assert titles(window.search("", "help", shelved))[0] == "Type to find books", "help should explain the window in the window"


def test_a_tick_with_nothing_new_leaves_the_list_alone(shelved):
    seen = window.search("", ctx=shelved)["variables"]["seen"]
    assert "books" not in ids(window.tick("", "", seen, ctx=shelved)), "an unchanged list should not be redrawn under the reader's hands"


@pytest.mark.parametrize(
    ("watch", "interval"),
    [(str(NOW + 3), 1), (str(NOW), 0), (str(NOW - 60), 0), ("0", 0), ("", 0), ("soon", 0)],
)
def test_an_idle_tick_keeps_beating_only_while_a_started_job_is_awaited(shelved, watch, interval):
    seen = window.search("", ctx=shelved)["variables"]["seen"]
    document = window.tick("", "", seen, watch, ctx=shelved, now=NOW)
    assert document["pulse"] == {"interval": interval}, f"with watch={watch!r} at {NOW} the pulse should be {interval}"


def test_a_redrawing_tick_decides_the_pulse_too(shelved):
    assert window.tick("", "", "stale", str(NOW + 3), ctx=shelved, now=NOW)["pulse"] == {"interval": window.BEAT}, (
        "a tick that redraws should still wait for the started job"
    )


def test_a_tick_with_news_redraws_and_keeps_the_selection(shelved):
    picked = uid_of(shelved, "", "Nova")
    shown = ids(window.tick("", picked, "stale", ctx=shelved))
    assert shown["books"]["select"] == picked, "a redraw should keep the row the reader was on"
    assert shown["d_title"]["text"] == "Nova", "the pane should still show that row"


def test_a_tick_selects_the_first_row_when_the_picked_one_left(shelved):
    shown = ids(window.tick("", "gone", "stale", ctx=shelved))
    assert shown["books"]["select"] == shown["books"]["data"]["src"][0]["uid"], "a vanished selection should fall to the first row"


@pytest.mark.parametrize(("key", "flag"), [("alt", ["-R"])])
def test_revealing_with_its_key_closes_the_window(shelved, opened, key, flag):
    document = window.act(key, "", uid_of(shelved, "", "Ubik"), ctx=shelved)
    assert opened.call_args.args[0][:-1] == ["open", *flag], f"{key}↩ should hand the file to macOS"
    assert document == {"finish": {}}, "the window should get out of the way of what it opened"


@pytest.mark.parametrize(
    ("key", "typed", "uid"),
    [("ctrl", "zzzz", "head:none"), ("default", "zzzz", "head:none"), ("default", "", "no such row"), ("hyper", "", "head:none")],
)
def test_a_key_the_row_does_not_offer_does_nothing(shelved, key, typed, uid):
    assert window.act(key, typed, uid, ctx=shelved) == {}, f"{key} on {uid} should be ignored"


def test_command_return_opens_the_genre_picker(shelved):
    ubik = uid_of(shelved, "", "Ubik")
    document = window.act("cmd", "", ubik, ctx=shelved)
    assert document["variables"]["view"] == f"tag #{ubik}", "⌘↩ should open the genre picker for that book"


def test_control_return_lists_books_like_it_and_typing_leaves(shelved):
    ubik = uid_of(shelved, "", "Ubik")
    document = window.act("ctrl", "ubik", ubik, ctx=shelved)
    assert document["variables"]["view"] == f"like #{ubik}", "⌃↩ should list the neighbours"
    assert document["variables"]["back"] == "ubik", "and remember the search for ←"


def test_updating_starts_the_pulse(shelved, workflow_environment, mocker):
    mocker.patch("kobold.window.time.time", return_value=NOW)
    spawn = mocker.patch("hoard._worker.spawn", return_value=True)
    document = window.menu("one", "update", "head:update", ctx=shelved)
    assert spawn.call_args.args[:2] == ("kobold", "update"), "the update should run in the background worker"
    assert ids(document)["notice"]["text"] == "Updating the index", "the footer should say the update began"
    assert document["pulse"] == {"interval": window.BEAT}, "a started job should be watched"
    assert int(document["variables"]["watch"]) > NOW, "the pulse should be told to hold on until the worker shows up"


def test_a_failing_verb_is_reported_in_the_footer(shelved, mocker):
    mocker.patch("hoard.api.act", side_effect=OSError("card gone"))
    shown = ids(window.answered(lambda: window.act("cmd", "", uid_of(shelved, "", "Nova"), ctx=shelved)))
    assert "card gone" in shown["notice"]["text"], "the reader should see why nothing happened"
    assert shown["notice"]["colour"] == window.ALARM, "and see that it is an error"


def test_quick_look_hands_the_file_to_qlmanage(shelved, mocker):
    popen = mocker.patch("kobold.window.subprocess.Popen")
    assert window.look("", uid_of(shelved, "", "Ubik"), ctx=shelved) == {}, "quick look should leave the window as it is"
    assert popen.call_args.args[0][:2] == ["qlmanage", "-p"], "the selected file should be previewed"


@pytest.mark.parametrize(
    "argv",
    [
        ["search", "ubik"],
        ["tick", "", "", "stale"],
        ["search"],
        ["menu", "one", "", "head:none"],
        ["menu", "all", "", ""],
        ["toggle", "nook", ""],
        ["toggle", "nook", "", "stats"],
        ["expand", "", "head:none"],
        ["shifted", "ubik\n", ""],
        ["leave"],
        ["dance"],
        [],
    ],
)
def test_the_script_always_prints_one_json_action(workflow_environment, capsys, argv):
    window.main(argv)
    printed = capsys.readouterr().out
    assert isinstance(json.loads(printed), dict), f"{argv} should print exactly one JSON object for Alfred to apply"


def test_a_search_overtaken_by_a_newer_one_prints_nothing(workflow_environment, shelved, capsys, mocker):
    def overtaken(*args):
        latest.claim(shelved.cache)
        return {"update": {"ids": {}}}

    mocker.patch.dict(window.MODES, {"search": overtaken})
    window.main(["search", "ubi"])
    assert json.loads(capsys.readouterr().out) == {}, "an answer to what is no longer typed should not replace the list"


def test_a_tick_is_never_held_back_by_a_search(workflow_environment, shelved, capsys, mocker):
    mocker.patch.dict(window.MODES, {"tick": lambda *args: (latest.claim(shelved.cache), {"pulse": {"interval": 0}})[1]})
    window.main(["tick", ""])
    assert json.loads(capsys.readouterr().out) == {"pulse": {"interval": 0}}, "only searches race each other"


def test_a_search_from_the_script_reaches_the_index(workflow_environment, capsys):
    window.main(["search", "ubik"])
    assert titles(json.loads(capsys.readouterr().out)) == ["Ubik"], "the script should search the same index as the tests"


def vault_files(kobo) -> list:
    return sorted(str(path.relative_to(kobo)) for path in kobo.rglob("*.epub") if "Nook" not in path.parts)


def test_a_fix_from_the_menu_moves_the_book_home_and_undo_brings_it_back(shelved, kobo):
    dhalgren = uid_of(shelved, "", "Dhalgren")
    picker = window.act("cmd", "", dhalgren, ctx=shelved)
    chosen_from(picker, "fiction/sci-fi", shelved)
    before = vault_files(kobo)
    document = chosen_from(window.menu("one", "", dhalgren, ctx=shelved), "Fix", shelved)
    assert ids(document)["notice"]["text"].startswith("Fixed Delany, Samuel R. - Dhalgren"), "the book should get its canonical name"
    assert vault_files(kobo) != before, "and move to its home"
    window.menu("one", "undo", "head:undo", ctx=shelved)
    assert vault_files(kobo) == before, "undo should bring it back"


def test_a_fix_for_all_leaves_the_books_the_filter_left_out(shelved, kobo):
    before = vault_files(kobo)
    document = window.act("default", "", "head:do:fix:", "menu #* +nook", "+nook", ctx=shelved)
    assert document == {}, "the nook is never tidied, so its menu has no fix to pick"
    assert vault_files(kobo) == before, "and the vault book was not asked about"


def test_a_tick_in_the_tidy_view_leaves_the_device_alone_while_a_job_runs(shelved, mocker):
    mocker.patch("hoard._worker.running", return_value=True)
    planned = mocker.spy(verbs, "lint")
    document = window.tick("", "", "stale", "", "fix", shelved)
    assert planned.call_count == 0, "a plan walks the device for junk: not once a second beside the update that is reading it"
    assert document["pulse"] == {"interval": window.BEAT}, "the job should still be watched"
    assert ids(document)["job"]["colour"] == window.ACCENT and "books" not in ids(document), "and only its bar redrawn"


def test_the_tidy_view_is_planned_again_once_the_job_is_over(shelved, mocker):
    planned = mocker.spy(verbs, "lint")
    document = window.tick("", "", "stale", "", "fix", shelved)
    assert planned.call_count == 1, "what the update changed should show"
    assert "books" in ids(document) and document["pulse"] == {"interval": 0}, "in a redrawn list, with the pulse at rest"


def went(document: dict) -> tuple:
    return document["variables"]["view"], ids(document)["query"]["text"]


@pytest.mark.parametrize(
    ("typed", "view", "expected"),
    [
        ("", "", ("", "Nova ")),
        ("no", "", ("", "Nova ")),
        ("delany +library", "", ("", "Nova +library ")),
        ("delany -nook", "stats", ("stats", "Nova -nook ")),
    ],
)
def test_the_arrow_puts_the_book_under_the_cursor_in_the_field(shelved, typed, view, expected):
    document = window.expand(typed, uid_of(shelved, typed, "Nova", view), view, ctx=shelved)
    assert went(document) == expected, f"→ on Nova after {typed!r} should leave {expected}"
    assert titles(document) == ["Nova"], "and the list should be that book alone"


def test_the_arrow_on_an_action_row_opens_its_list(shelved):
    assert went(window.expand("stats", "head:go:stats", ctx=shelved)) == ("stats", ""), "→ should complete Stats as ↩ does"


@pytest.mark.parametrize(("place", "counted"), [("nook", "Shelves · 1 book"), ("library", "Shelves · 2 books")])
def test_the_arrow_on_a_place_of_the_stats_narrows_them_to_it(shelved, place, counted):
    document = window.expand("", f"head:stats:{place}", "stats", ctx=shelved)
    assert went(document) == ("stats", f"+{place} "), f"→ on {place} should type its filter"
    assert counted in panel_texts(document), "and the dashboard should count that place alone"


@pytest.mark.parametrize(
    ("typed", "uid", "view"),
    [("zzzz", "head:none", ""), ("", "head:stats", "stats"), ("", "head:stats:hoard", "stats"), ("", "head:help:0", "help")],
)
def test_the_arrow_does_nothing_on_a_row_with_nothing_to_expand(shelved, typed, uid, view):
    assert window.expand(typed, uid, view, ctx=shelved) == {}, f"→ on {uid} should leave the window as it is"


def test_the_arrow_does_nothing_in_a_menu(shelved):
    nova = uid_of(shelved, "nova", "Nova")
    opened_menu = window.menu("one", "nova", nova, ctx=shelved)
    first = rows_of(opened_menu)[0]["uid"]
    assert window.expand("", first, opened_menu["variables"]["view"], ctx=shelved) == {}, "a menu entry is not something to search for"


NOVA_IN_NOOK = "Nook/Delany, Samuel R. - Nova (1968).epub"


@pytest.fixture
def nova_removed_on_the_reader(shelved, kobo) -> str:
    api.act(KIND, "to_nook", [uid_of(shelved, "", "Nova")], shelved, follow_up=lambda then: None)
    (kobo / NOVA_IN_NOOK).unlink()
    return uid_of(shelved, "", "Nova")


def test_return_on_a_book_removed_on_the_reader_brings_it_back(shelved, kobo, opened, nova_removed_on_the_reader):
    document = window.act("default", "", nova_removed_on_the_reader, ctx=shelved)
    opened.assert_not_called()
    assert (kobo / NOVA_IN_NOOK).is_file(), "↩ should do what it does for a book that is not in the nook"
    assert ids(document)["notice"]["text"] == "To the nook: Nova", "and the footer should say so"


def test_return_on_a_book_gone_for_good_updates_the_index(shelved, kobo, opened, mocker):
    spawn = mocker.patch("hoard._worker.spawn", return_value=True)
    ubik = uid_of(shelved, "", "Ubik")
    (kobo / "Nook" / "ubik.epub").unlink()
    document = window.act("default", "", ubik, ctx=shelved)
    opened.assert_not_called()
    assert spawn.call_args.args[:2] == ("kobold", "update"), "a book with no other copy should leave the list"
    assert ids(document)["notice"]["text"] == "Updating the index", "and the footer should say what is going on"


def test_return_on_a_nook_book_is_left_to_the_index_when_the_reader_is_away(shelved, kobo, opened, tmp_path, mocker):
    spawn = mocker.patch("hoard._worker.spawn", return_value=True)
    ubik = uid_of(shelved, "", "Ubik")
    kobo.rename(tmp_path / "unplugged")
    window.act("default", "", ubik, ctx=shelved)
    spawn.assert_not_called()


def menu_titles(document: dict) -> list:
    return [row["title.text"] for row in rows_of(document)]


def test_the_menu_of_a_book_removed_on_the_reader_leads_with_to_the_nook(shelved, nova_removed_on_the_reader):
    document = window.menu("one", "", nova_removed_on_the_reader, ctx=shelved)
    assert menu_titles(document)[0] == "To the nook", "opening the menu looks at the file once and offers to bring the book back"


def test_to_the_nook_picked_there_brings_the_book_back(shelved, kobo, nova_removed_on_the_reader):
    chosen_from(window.menu("one", "", nova_removed_on_the_reader, ctx=shelved), "To the nook", shelved)
    assert (kobo / NOVA_IN_NOOK).is_file(), "the copy should be back in the nook"


def test_the_menu_of_a_book_gone_for_good_leads_with_an_update(shelved, kobo):
    ubik = uid_of(shelved, "", "Ubik")
    (kobo / "Nook" / "ubik.epub").unlink()
    assert menu_titles(window.menu("one", "", ubik, ctx=shelved))[0] == "Update the index", (
        "there is nothing to bring, so the list should catch up"
    )


def test_the_menu_of_a_book_still_in_the_nook_leads_with_open(shelved):
    assert menu_titles(window.menu("one", "", uid_of(shelved, "", "Ubik"), ctx=shelved))[0] == "Open", (
        "a book that is there opens as before"
    )


@pytest.mark.parametrize(
    ("locator", "nook"),
    [
        ("{nook}/gone.fb2", "{nook}"),
        ("{nook}/gone.fb2", "{nook}/"),
        ("{nook}//gone.fb2", "{nook}"),
        ("{nook}/gone.fb2", "{nook}/../Nook"),
    ],
)
def test_a_missing_nook_file_is_gone_however_the_root_is_spelled(tmp_path, locator, nook):
    (tmp_path / "Nook").mkdir()
    placed = str(tmp_path / "Nook")
    assert absent.is_gone(locator.format(nook=placed), nook.format(nook=placed)), (
        "a trailing slash in the device root should not hide a removed book"
    )


@pytest.mark.parametrize(
    ("locator", "why"),
    [("{nook}/there.fb2", "the file is there"), ("{nook}/deeper/gone.fb2", "it is not a nook file"), ("", "there is no file to speak of")],
)
def test_a_file_is_not_gone_when(tmp_path, locator, why):
    (tmp_path / "Nook").mkdir()
    (tmp_path / "Nook" / "there.fb2").write_text("")
    placed = str(tmp_path / "Nook")
    assert not absent.is_gone(locator.format(nook=placed), placed), f"not gone when {why}"


def test_a_book_just_brought_to_the_nook_keeps_its_whole_menu_in_a_view_opened_before(shelved):
    nova = uid_of(shelved, "", "Nova")
    api.act(KIND, "to_nook", [nova], shelved, follow_up=lambda then: None)
    titles = [row.title for row in window.offered_by(views.menu_for(nova, "to_nook"), shelved)]
    assert "Dictionary…" in titles, "only a menu opened on a removed book is the short one"


DEMO_ROW = "head:go:demo"
SWITCHED = "Demo library: 25 classics on a made-up reader · type demo and ↩ to leave"


@pytest.fixture
def switch(mocker):
    return mocker.patch("kobold.showcase.switch", return_value=SWITCHED)


def test_return_on_the_demo_row_switches_and_says_so(shelved, switch):
    document = window.act("default", "demo", DEMO_ROW, ctx=shelved)
    switch.assert_called_once_with()
    assert ids(document)["notice"]["text"] == SWITCHED, "the footer should say what the switch did"
    assert ids(document)["query"]["text"] == "", "the field is cleared, so the list is home in the library switched to"


def test_the_menu_key_on_the_demo_row_switches_too(shelved, switch):
    document = window.menu("one", "demo", DEMO_ROW, ctx=shelved)
    assert ids(document)["notice"]["text"] == SWITCHED, "↩ arrives as a menu request, and the row has no menu"


def test_other_keys_do_nothing_on_the_demo_row(shelved, switch):
    assert window.act("cmd", "demo", DEMO_ROW, ctx=shelved) == {}, "⌘↩ sets a genre, and the demo row has none"
    switch.assert_not_called()


def test_the_demo_row_says_what_return_does(shelved):
    (row,) = cells.rows_of(window.actions.rows("demo", shelved))
    assert row["action"] == "↩ Switch the demo library on or off", "the side pane names the key"


@pytest.mark.parametrize(("left", "status"), [("{}", "demo library"), (None, "")])
def test_the_footer_tells_the_demo_from_the_real_library(shelved, monkeypatch, left, status):
    monkeypatch.delenv("KOBOLD_DEMO_LEFT", raising=False)
    if left is not None:
        monkeypatch.setenv("KOBOLD_DEMO_LEFT", left)
    assert ids(window.search("", ctx=shelved))["status"]["text"] == status, "demo books should not be taken for a lost library"
