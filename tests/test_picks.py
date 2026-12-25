from __future__ import annotations

import pytest
from hoard import api
from hoard.items import Item

from kobold import picks, selection
from kobold.query import Query, parsed
from tests.test_verbs import found_of


@pytest.mark.parametrize(
    ("sent", "kept", "why"),
    [
        ("0123456789 abcdef0123", ("0123456789", "abcdef0123"), "the atlas sends the first ten letters of each id"),
        ("ABCDEF0123", ("abcdef0123",), "in whatever case"),
        ("0123456789abcdef", ("0123456789",), "a longer id is cut to the length that is compared"),
        ("0123 nothex-----", (), "what is no id, or too short to tell books apart, is dropped"),
        ("0123456789; rm -rf ~", ("0123456789",), "and so is anything else that came in the link"),
        ("", (), "nothing sent picks nothing"),
    ],
)
def test_what_the_atlas_sent_is_read_as_ids(sent, kept, why):
    assert picks.read(sent) == kept, why


def test_what_was_picked_is_kept_for_the_search(shelved):
    picks.keep("0123456789 abcdef0123", shelved)
    assert picks.ids(shelved) == frozenset({"0123456789", "abcdef0123"}), "the window opens after the link was followed, and reads this"


def test_before_anything_was_picked_there_is_nothing(shelved):
    assert picks.ids(shelved) == frozenset(), "a missing file should be no books, not an error"


def test_following_the_link_keeps_the_books_and_says_what_to_search(shelved, capsys, mocker):
    mocker.patch("kobold.picks.api.context", return_value=shelved)
    picks.main(["0123456789"])
    assert capsys.readouterr().out == picks.SEARCH, "the script's output is what the window opens with"
    assert picks.ids(shelved) == frozenset({"0123456789"}), "and the books are kept for it"


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("+picked", Query(picked=True)),
        ("+p delany", Query("delany", picked=True)),
        ("-picked +nook", Query(on=("nook",), picked=False)),
    ],
)
def test_picked_is_a_filter_of_the_search(typed, expected):
    assert parsed(typed) == expected, f"{typed!r} should be read as {expected}"


def titles(typed: str, ctx) -> list:
    query = parsed(typed)
    rows = api.filter(selection.kind_for(query, ctx=ctx), selection.asked(query), ctx).rows
    return sorted(row.title for row in rows if isinstance(row, Item))


@pytest.mark.parametrize(
    ("picked", "typed", "expected", "why"),
    [
        (["Ubik", "Nova"], "+picked", ["Nova", "Ubik"], "the search should list the books picked on the atlas"),
        (["Ubik", "Nova"], "+picked +nook", ["Ubik"], "narrowed like any other search"),
        (["Ubik"], "-picked", ["Dhalgren", "Nova"], "or turned round"),
        ([], "+picked", [], "with nothing picked it finds nothing"),
        (["Ubik"], "", ["Dhalgren", "Nova", "Ubik"], "and a search that does not ask for them is not narrowed"),
    ],
)
def test_the_search_finds_what_was_picked(shelved, picked, typed, expected, why):
    picks.keep(" ".join(found_of(shelved, title).entity.id[: picks.LENGTH] for title in picked), shelved)
    assert titles(typed, shelved) == expected, why


def test_every_book_found_is_gathered_from_the_picked(shelved):
    picks.keep(found_of(shelved, "Ubik").entity.id, shelved)
    assert [found.entity.title for found in selection.gathered(parsed("+picked"), shelved)] == ["Ubik"], (
        "a verb for every book found should act on the picked ones only"
    )


def test_the_window_opens_on_the_picked_books(shelved):
    from kobold import window
    from tests.test_window import ids, titles

    picks.keep(found_of(shelved, "Ubik").entity.id, shelved)
    opened = window.search(picks.SEARCH, "", shelved)
    assert "Ubik" in titles(opened) and "Nova" not in titles(opened), (
        "the search the link's script prints should list the picked books in the window"
    )
    assert "n_picked" not in ids(opened), "the footer counts the places and the untagged, which have a counter there; the picked have none"


def test_every_picked_book_can_be_acted_on_at_once(shelved):
    from kobold import window
    from kobold.query import parsed

    picks.keep(found_of(shelved, "Nova").entity.id, shelved)
    assert window.ids_found(parsed(picks.SEARCH), shelved) == frozenset({found_of(shelved, "Nova").entity.id}), (
        "what is done for every book found should be done to the picked ones"
    )
