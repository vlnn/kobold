import pytest

from kobold import mosaic


@pytest.mark.parametrize(
    ("count", "columns", "rows"),
    [(1, 1, 1), (2, 2, 1), (3, 3, 1), (4, 3, 2), (9, 3, 3), (40, 3, 3)],
)
def test_the_mosaic_is_as_big_as_its_covers_need(count, columns, rows):
    grid = mosaic.panel([f"/covers/{n}.png" for n in range(count)], count)[0]
    assert (grid["cols"], grid["rows"]) == (columns, rows), f"{count} covers should take {columns} by {rows}"
    assert len(grid["components"]) == min(count, mosaic.TILES), "one tile a cover, nine at most"


def test_a_book_without_a_cover_gets_the_closed_book():
    tile = mosaic.panel([None], 1)[0]["components"][0]
    assert tile["image"] == {"type": "symbol", "src": "book.closed"}, "a missing cover should not leave a hole"


@pytest.mark.parametrize(("total", "shown", "text"), [(1, 1, "1 book"), (9, 9, "9 books"), (57, 9, "57 books · 9 of them pictured")])
def test_the_mosaic_says_how_many_books_it_stands_for(total, shown, text):
    assert mosaic.panel(["/c.png"] * shown, total)[1]["text"] == text, f"{total} books should read {text!r}"


def test_no_books_no_mosaic():
    assert mosaic.panel([], 0) == [], "an empty search has nothing to picture"


def test_every_part_of_the_mosaic_has_its_own_id():
    parts = mosaic.panel(["/c.png"] * 9, 9)
    found = [part["id"] for part in parts] + [tile["id"] for tile in parts[0]["components"]]
    assert len(found) == len(set(found)), "Alfred needs every id to be unique"


def test_the_fullest_mosaic_fits_the_pane():
    grid = mosaic.panel(["/c.png"] * 9, 9)[0]["constraints"]["size"]
    assert grid["width"] <= 280 - 2 * 14, "three covers and their gaps should fit between the pane's paddings"
