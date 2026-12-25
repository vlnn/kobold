import os

import pytest
from hoard import api
from hoard.items import Item

from kobold import selection
from kobold.query import parsed


def titles(typed: str, ctx) -> list:
    query = parsed(typed)
    rows = api.filter(selection.kind_for(query), selection.asked(query), ctx).rows
    return sorted(row.title for row in rows if isinstance(row, Item))


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("", ["Dhalgren", "Nova", "Ubik"]),
        ("+nook", ["Ubik"]),
        ("+vault", ["Dhalgren"]),
        ("+library", ["Dhalgren", "Nova"]),
        ("+library -vault", ["Nova"]),
        ("+vault +library", ["Dhalgren"]),
        ("-nook", ["Dhalgren", "Nova"]),
        ("+untagged", ["Dhalgren", "Nova", "Ubik"]),
        ("-untagged", []),
        ("delany +library", ["Dhalgren", "Nova"]),
        ("delany +nook", []),
        ("nook", []),
        ("update", []),
    ],
)
def test_filters_narrow_a_search_and_command_words_are_only_words(shelved, typed, expected):
    assert titles(typed, shelved) == expected, f"{typed!r} should find {expected}"


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("", {"books": 3, "to_nook": 2, "done": 1, "list": 3, "fix": 1, "cover": 2, "explain": 1, "remove": 1}),
        ("+library -vault", {"books": 1, "to_nook": 1, "list": 1}),
        ("zzzz", {}),
    ],
)
def test_the_census_counts_what_each_action_could_take(shelved, typed, expected):
    assert dict(selection.census(parsed(typed), shelved)) == expected, f"{typed!r} should offer {expected}"


def test_a_book_is_found_by_its_id(shelved):
    nova = next(row for row in api.filter(selection.kind_for(parsed("nova")), "found nova", shelved).rows if isinstance(row, Item))
    assert selection.book(nova.id, shelved).title == "Nova", "a row should be found again whatever list it came from"
    assert selection.book("no such id", shelved) is None, "an unknown id should find nothing"


def test_a_batch_takes_only_the_filtered_books(shelved, kobo):
    query = parsed("+library -vault")
    message = api.act(selection.acting_on(query), "to_nook", [selection.batch(query)], shelved, follow_up=lambda then: None)
    assert message == "To the nook: Nova", "only the library book the vault lacks should move"
    assert os.path.exists(kobo / "01_Fiction/02_Sci-Fi/dhalgren.epub"), "the vault book the filter left out should stay"


def test_fixing_one_book_plans_only_its_steps(shelved):
    dhalgren = next(
        row for row in api.filter(selection.kind_for(parsed("dhalgren")), "found dhalgren", shelved).rows if isinstance(row, Item)
    )
    everything_else = api.plan(selection.fixing(lambda found: False), "", shelved)
    its_own = api.plan(selection.fixing(selection.only(dhalgren.id)), "", shelved)
    assert everything_else == [], "a plan that keeps no book should have no step, junk included"
    assert {step.id for step in its_own} <= {dhalgren.id}, "a plan for one book should not touch another"


@pytest.mark.parametrize(
    ("typed", "expected"),
    [("", ["Dhalgren", "Nova", "Ubik"]), ("delany", ["Dhalgren", "Nova"]), ("+nook", ["Ubik"]), ("delany -vault", ["Nova"]), ("zzzz", [])],
)
def test_every_book_of_a_search_is_gathered(shelved, typed, expected):
    gathered = sorted(found.entity.title for found in selection.gathered(parsed(typed), shelved))
    assert gathered == expected, f"{typed!r} should gather {expected}"
