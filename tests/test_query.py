import pytest

from kobold import query
from kobold.query import Query, is_bare, parsed, signs, toggled


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("", Query()),
        ("delany epub", Query("delany epub")),
        ("delany +nook", Query("delany", on=("nook",))),
        ("+library heinlein -vault -nook", Query("heinlein", on=("library",), off=("nook", "vault"))),
        ("+untagged", Query(untagged=True)),
        ("-untagged pohl", Query("pohl", untagged=False)),
        ("+lib +u", Query(on=("library",), untagged=True)),
        ("+NOOK", Query(on=("nook",))),
        ("+nook -nook", Query(off=("nook",))),
        ("+shelf dune", Query("dune")),
        ("+ dune -", Query("+ dune -")),
        ("nook", Query("nook")),
        ("sci-fi", Query("sci-fi")),
    ],
)
def test_a_search_comes_apart_into_words_and_filters(typed, expected):
    assert parsed(typed) == expected, f"{typed!r} should be read as {expected}"


@pytest.mark.parametrize(
    ("typed", "bare"), [("", True), ("  ", True), ("+x", True), ("dune", False), ("+nook", False), ("-untagged", False)]
)
def test_only_a_search_without_words_and_filters_is_bare(typed, bare):
    assert is_bare(parsed(typed)) is bare, f"{typed!r} should {'be' if bare else 'not be'} the home list"


@pytest.mark.parametrize(
    ("typed", "name", "expected"),
    [
        ("", "nook", "+nook"),
        ("delany", "library", "delany +library"),
        ("delany +library", "library", "delany"),
        ("+lib delany", "library", "delany"),
        ("-nook delany", "nook", "delany"),
        ("+nook", "untagged", "+nook +untagged"),
    ],
)
def test_a_click_on_a_counter_toggles_its_filter(typed, name, expected):
    assert toggled(typed, name) == expected, f"toggling {name} in {typed!r} should give {expected!r}"


def test_signs_say_which_filters_are_on():
    assert signs("+nook -vault dune") == {"nook": "+", "vault": "-"}, "the header should know which counters to mark"


@pytest.mark.parametrize(
    ("typed", "expected"),
    [("delany +nook", "+nook"), ("+nook dune -vault", "+nook -vault"), ("dune", ""), ("", ""), ("a + b", "")],
)
def test_the_filters_of_a_search_are_told_from_its_words(typed, expected):
    assert query.filters_of(typed) == expected, f"{typed!r} should keep {expected!r} as its filters"
