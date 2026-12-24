import pytest
from hoard.items import Head

from kobold import actions, guide, views


def names(typed: str) -> list:
    return [action.name for action in actions.matching(typed)]


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("update", ["update"]),
        ("upd", ["update"]),
        ("updt", ["update"]),
        ("UPDATE", ["update"]),
        ("refresh", ["update"]),
        ("sta", ["stats", "std"]),
        ("sts", ["stats"]),
        ("std", ["std"]),
        ("spell", ["std"]),
        ("und", ["undo"]),
        ("tidy", ["fix"]),
        ("rnd", ["rnd"]),
        ("rand", ["rnd"]),
        ("hlp", ["help"]),
        ("demo", ["demo"]),
        ("dem", ["demo"]),
        ("showcase", ["demo"]),
        ("?", ["help"]),
        ("up", []),
        ("date", []),
        ("delany", []),
        ("", []),
    ],
)
def test_an_action_is_found_by_a_rough_spelling_of_its_name(typed, expected):
    assert names(typed) == expected, f"{typed!r} should offer {expected}"


def test_an_action_row_opens_its_list(shelved):
    (row,) = actions.rows("stats", shelved)
    assert (row.name, row.complete) == ("go:stats", "stats"), "↩ on the row should open the stats"


@pytest.mark.parametrize(("typed", "verb"), [("update", "update"), ("und", None)])
def test_an_action_that_needs_no_list_is_hoards_own_row(shelved, typed, verb):
    (row,) = actions.rows(typed, shelved)
    assert isinstance(row, Head) and row.verb == verb, f"{typed!r} should offer the row that runs on ↩"


def test_the_demo_row_switches_on_return(shelved):
    (row,) = actions.rows("demo", shelved)
    assert (row.name, row.verb, row.complete) == ("go:demo", "demo", ""), "↩ on the row should switch, with no list to open"


def test_an_action_among_other_words_is_only_a_word(shelved):
    assert actions.rows("update delany", shelved) == (), "two words are a search, not an action"


def test_an_action_the_setup_lacks_is_not_offered(shelved):
    assert actions.rows("model", shelved) == (), "without a model server there is nothing to choose"


def test_help_lists_the_keys_and_then_the_actions(shelved):
    rows = guide.rows(shelved)
    assert rows[0].name == "help:0", "the keys come first"
    assert {"go:stats", "go:fix", "update"} <= {row.name for row in rows}, "and every action can be started from the help"


@pytest.mark.parametrize(
    ("then", "expected"),
    [("tag #abc ", ("tag #abc", "")), ("like #abc", ("like #abc", "")), ("tag ", ("", "+nook +untagged")), ("std #k ", ("std #k", ""))],
)
def test_a_follow_up_becomes_a_view(then, expected):
    assert views.of_follow_up(then) == expected, f"{then!r} should lead to {expected}"


@pytest.mark.parametrize(
    ("view", "typed", "expected"),
    [("stats", "", "stats"), ("stats", "dune", "stats"), ("tag #abc", "sci", "tag #abc"), ("like #abc", "x", ""), ("", "x", "")],
)
def test_typing_leaves_a_view_that_typing_cannot_narrow(view, typed, expected):
    assert views.kept(view, typed) == expected, f"typing {typed!r} in {view!r} should leave {expected!r}"


def test_the_last_book_read_has_neighbours_to_offer(shelved):
    (row,) = actions.rows("similar", shelved)
    assert row.complete == "like", "a bare like starts from the book KOReader opened last"
