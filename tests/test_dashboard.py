import time

import pytest
from hoard import api

from kobold import KIND, dashboard, scope, selection
from kobold.query import parsed


@pytest.fixture
def con(shelved):
    opened = api.open_database(KIND, shelved)
    yield opened
    opened.close()


def flat(components) -> list:
    return [inner for component in components for inner in (component, *flat(component.get("components", ())))]


def test_shelves_count_the_books_in_each_place(con):
    assert dashboard.shelf_counts(con) == {"nook": 1, "vault": 1, "library": 2}, "each place should count its own sightings"


def test_formats_are_counted_by_their_first_word(con):
    assert dashboard.format_counts(con) == [("EPUB", 3)], "three epubs should be one bar of three"


def test_genres_count_the_tags_set_by_hand(con, shelved):
    con.execute(
        "INSERT INTO tags VALUES ('a', 'fiction/sci-fi', 'hand', 0), ('b', 'fiction/sci-fi', 'hand', 0), ('c', 'history', 'hand', 0)"
    )
    assert dashboard.genre_counts(con) == [("fiction/sci-fi", 2), ("history", 1)], "genres should come largest first"


def test_reading_now_lists_the_nook_with_its_progress(shelved):
    assert dashboard.reading_now(shelved) == [("ubik", "40%")], "the nook book should carry the progress the last update saw"


@pytest.mark.parametrize(
    ("pairs", "expected"),
    [([("a", 4), ("b", 1)], [1.0, 0.25]), ([("a", 0)], [0.0]), ([], [])],
)
def test_bars_are_scaled_to_the_longest(pairs, expected):
    lines = dashboard.bars("x", pairs, "systemBlueColor")
    found = [part["progress"] for part in flat(lines) if part.get("type") == "progress"]
    assert found == expected, "the largest count should fill its bar and the rest follow in proportion"


def test_the_panel_names_every_component_once(con, shelved):
    ids = [part["id"] for part in flat(dashboard.panel(con, shelved)) if "id" in part]
    assert len(ids) == len(set(ids)), "Alfred needs every id in the window to be unique"


@pytest.mark.parametrize("text", ["Shelves", "nook", "vault", "library", "Reading now", "ubik", "Formats", "EPUB"])
def test_the_panel_shows(con, shelved, text):
    texts = [part.get("text") for part in flat(dashboard.panel(con, shelved))]
    assert text in texts, f"the dashboard should show {text}"


MID_NOVEMBER = time.mktime((2023, 11, 15, 12, 0, 0, 0, 0, -1))
DAY = 86400


def journalled(con, entries) -> None:
    rows = [(batch, 0, verb, book, "move", "null", "null", at, 1) for batch, (verb, book, at) in enumerate(entries, start=100)]
    con.executemany(
        "INSERT INTO journal(batch, seq, verb, id, kind_of_change, before_json, after_json, at, undoable) VALUES (?,?,?,?,?,?,?,?,?)", rows
    )


def test_finished_books_are_counted_by_the_month_they_were_filed(con):
    journalled(
        con,
        [
            ("done", "a", MID_NOVEMBER - DAY),
            ("done", "b", MID_NOVEMBER - 2 * DAY),
            ("done", "a", MID_NOVEMBER - 3 * DAY),
            ("done", "c", MID_NOVEMBER - 60 * DAY),
            ("remove", "d", MID_NOVEMBER - DAY),
            ("done", "e", MID_NOVEMBER - 400 * DAY),
        ],
    )
    assert dashboard.finished_by_month(con, MID_NOVEMBER) == [
        ("2023-06", 0),
        ("2023-07", 0),
        ("2023-08", 0),
        ("2023-09", 1),
        ("2023-10", 0),
        ("2023-11", 2),
    ], "the last six months should each count the books finished in them, a book once"


@pytest.mark.parametrize(
    ("now", "expected"),
    [(time.mktime((2024, 2, 10, 12, 0, 0, 0, 0, -1)), ["2023-09", "2023-10", "2023-11", "2023-12", "2024-01", "2024-02"])],
)
def test_the_months_run_across_a_new_year(con, now, expected):
    journalled(con, [("done", "a", now)])
    assert [month for month, _ in dashboard.finished_by_month(con, now)] == expected, (
        "six months back from February should cross into last year"
    )


def test_the_panel_shows_finished_books_once_there_are_some(con, shelved):
    assert "Finished" not in [part.get("text") for part in flat(dashboard.panel(con, shelved))], "an empty history is not worth a section"
    journalled(con, [("done", "a", time.time())])
    assert "Finished" in [part.get("text") for part in flat(dashboard.panel(con, shelved))], "a finished book should bring the section in"


@pytest.mark.parametrize("build", [dashboard.name_label, dashboard.count_label, lambda text: dashboard.heading("x", text)])
def test_every_line_of_the_panel_is_set_small(build):
    assert build("text")["font"]["size"] == "small", "the fit of the panel is counted in small lines"


def texts_of(components) -> list:
    return [part.get("text") for part in flat(components)]


def book_in(con, place: str) -> str:
    return con.execute("SELECT id FROM sightings WHERE storage = ?", (place,)).fetchone()[0]


def tagged(con, book: str, genre: str) -> None:
    con.execute("INSERT INTO tags VALUES (?, ?, 'hand', 0)", (book, genre))


@pytest.mark.parametrize(
    ("place", "expected"), [("nook", [("sci-fi", 1)]), ("vault", [("history", 1)]), (None, [("history", 1), ("sci-fi", 1)])]
)
def test_genres_of_a_place_count_only_the_books_there(con, place, expected):
    tagged(con, book_in(con, "nook"), "sci-fi")
    tagged(con, book_in(con, "vault"), "history")
    assert dashboard.genre_counts(con, place) == expected, f"genres of {place or 'everything'} should count the books sighted there"


@pytest.mark.parametrize(("place", "expected"), [("nook", [("EPUB", 1)]), ("library", [("EPUB", 2)])])
def test_formats_of_a_place_count_only_the_books_there(con, place, expected):
    assert dashboard.format_counts(con, place) == expected, f"formats of {place} should count the books sighted there"


@pytest.mark.parametrize(
    ("name", "shown", "absent"),
    [
        ("all", ["Shelves", "nook", "vault", "library", "Reading now", "Finished", "Formats"], []),
        ("nook", ["Shelves", "nook", "Reading now", "ubik", "Formats"], ["vault", "library", "Finished"]),
        ("vault", ["Shelves", "vault", "Finished", "Formats"], ["nook", "library", "Reading now", "ubik"]),
        ("library", ["Shelves", "library", "Formats"], ["nook", "vault", "Reading now", "Finished"]),
    ],
)
def test_a_panel_shows_only_what_belongs_to_its_scope(con, shelved, name, shown, absent):
    journalled(con, [("done", "a", time.time())])
    texts = texts_of(dashboard.panel(con, shelved, name))
    assert [text for text in shown if text not in texts] == [], f"the {name} panel should show {shown}"
    assert [text for text in absent if text in texts] == [], f"the {name} panel should leave out {absent}"


def test_the_panels_of_every_scope_share_no_id(con, shelved):
    ids = [part["id"] for name in scope.SCOPES for part in flat(dashboard.panel(con, shelved, name)) if "id" in part]
    assert len(ids) == len(set(ids)), "all panels live in the window at once, so their ids should not collide"


def full_panel(con, shelved, mocker, name: str) -> list:
    many = [(f"name {n}", n + 1) for n in range(dashboard.DEEP)]
    mocker.patch.object(dashboard, "reading_now", side_effect=lambda ctx, top=dashboard.TOP: [(title, "40%") for title, _ in many[:top]])
    mocker.patch.object(dashboard, "genre_counts", side_effect=lambda con, place=None, top=dashboard.TOP: many[:top])
    mocker.patch.object(dashboard, "format_counts", side_effect=lambda con, place=None, top=dashboard.TOP: many[:top])
    return dashboard.panel(con, shelved, name)


def test_no_panel_has_more_lines_than_the_fullest(con, shelved, mocker):
    journalled(con, [("done", "a", time.time())])
    longest = max(len(full_panel(con, shelved, mocker, name)) for name in scope.SCOPES)
    assert longest == dashboard.most_lines(), "the fullest panel of any scope should be what most_lines counts"


def gathered(shelved, typed: str) -> list:
    return selection.gathered(parsed(typed), shelved)


def texts_of_found(con, shelved, typed: str) -> list:
    return [part.get("text") for part in flat(dashboard.found_panel(gathered(shelved, typed), con, shelved))]


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("", {"nook": 1, "vault": 1, "library": 2}),
        ("delany", {"nook": 0, "vault": 1, "library": 2}),
        ("+nook", {"nook": 1, "vault": 0, "library": 0}),
        ("zzzz", {"nook": 0, "vault": 0, "library": 0}),
    ],
)
def test_found_books_are_counted_in_each_place(shelved, typed, expected):
    assert dashboard.shelves_of(gathered(shelved, typed)) == expected, f"{typed!r} should count {expected}"


def test_found_books_are_counted_by_format(shelved):
    assert dashboard.formats_of(gathered(shelved, "delany")) == [("EPUB", 2)], "two found epubs should be one bar of two"


def test_found_books_are_counted_by_genre(shelved):
    tagged = [found._replace(tags=tags) for found, tags in zip(gathered(shelved, ""), (("history",), ("fiction",), ("fiction", "history")))]
    assert dashboard.genres_of(tagged) == [("fiction", 2), ("history", 2)], "genres should come largest first, then by name"
    assert dashboard.genres_of(tagged, top=1) == [("fiction", 2)], "and no more of them than there is room for"


@pytest.mark.parametrize(("typed", "expected"), [("ubik", [("ubik", "40%")]), ("delany", []), ("", [("ubik", "40%")])])
def test_only_found_books_are_read_now(shelved, typed, expected):
    assert dashboard.reading_of(gathered(shelved, typed), shelved) == expected, f"{typed!r} should be reading {expected}"


def test_only_found_books_are_counted_as_finished(con, shelved):
    nova, ubik = (gathered(shelved, word)[0].entity.id for word in ("nova", "ubik"))
    journalled(con, [("done", nova, MID_NOVEMBER - DAY), ("done", ubik, MID_NOVEMBER - DAY)])
    assert dashboard.finished_by_month(con, MID_NOVEMBER, {nova})[-1] == ("2023-11", 1), (
        "a finished book outside the search should not count"
    )


@pytest.mark.parametrize(
    ("typed", "text"),
    [
        ("delany", "Shelves · 2 books"),
        ("ubik", "Shelves · 1 book"),
        ("ubik", "Reading now"),
        ("delany", "Formats"),
        ("zzzz", "No books found"),
    ],
)
def test_the_panel_of_a_search_shows(con, shelved, typed, text):
    assert text in texts_of_found(con, shelved, typed), f"the stats of {typed!r} should show {text}"


def test_the_panel_of_a_search_reads_nothing_it_did_not_find(con, shelved):
    assert "Reading now" not in texts_of_found(con, shelved, "delany"), "no found book is being read, so the section should stay out"


def test_the_panel_of_a_search_names_every_component_once(con, shelved):
    ids = [part["id"] for part in flat(dashboard.found_panel(gathered(shelved, ""), con, shelved)) if "id" in part]
    assert len(ids) == len(set(ids)), "Alfred needs every id in the window to be unique"


def test_the_panel_of_a_search_is_no_longer_than_the_fullest(con, shelved, mocker):
    many = [(f"name {n}", n + 1) for n in range(dashboard.DEEP)]
    journalled(con, [("done", found.entity.id, time.time()) for found in gathered(shelved, "")])
    mocker.patch.object(
        dashboard, "reading_of", side_effect=lambda founds, ctx, top=dashboard.TOP: [(title, "40%") for title, _ in many[:top]]
    )
    mocker.patch.object(dashboard, "genres_of", side_effect=lambda founds, top=dashboard.TOP: many[:top])
    mocker.patch.object(dashboard, "formats_of", side_effect=lambda founds, top=dashboard.TOP: many[:top])
    assert len(dashboard.found_panel(gathered(shelved, ""), con, shelved)) <= dashboard.most_lines(), (
        "the stats of a search should fit the pane the window was sized for"
    )
