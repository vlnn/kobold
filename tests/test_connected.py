import json
from pathlib import Path

import pytest
from hoard import api
from hoard.items import Item
from hoard.testing import make_epub

from kobold import KIND, cells, connected, pane, window
from kobold.facts import unpacked

BUNDLE = Path(__file__).parent.parent / "workflow" / "kobold.alfredui"


@pytest.fixture
def book(tmp_path) -> Path:
    path = tmp_path / "kobo" / "Nook" / "claudius.epub"
    make_epub(path, title="I, Claudius", authors=("Robert Graves",))
    return path


def carry(book: Path, *names: str) -> None:
    folder = connected.shelf_of(book)
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).write_text("x")


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        ((), connected.MISSING),
        (("f00.terms.tsv",), connected.MISSING),
        (("f00.ifo", "f00.dict"), connected.WAITING),
        (("f00.ifo", "f00.dict", "connected.txt"), connected.IN_USE),
        (("connected.txt",), connected.MISSING),
        (("._f00.ifo",), connected.MISSING),
    ],
)
def test_the_sidecar_tells_how_far_a_dictionary_has_come(book, files, expected):
    carry(book, *files)
    assert connected.note_at(book) == expected, f"a sidecar holding {files} should read {expected!r}"


def test_a_book_with_no_sidecar_has_no_dictionary(book):
    assert connected.note_at(book) == connected.MISSING, "nothing beside the book means nothing was made"


@pytest.fixture
def ctx(context_with, book, tmp_path):
    library = tmp_path / "Calibre Library"
    make_epub(library / "Graves" / "God.epub", title="Claudius the God", authors=("Robert Graves",), chapters=("Another text.",))
    ctx = api.context(KIND, context_with(KOBOLD_ROOT=str(book.parent.parent), KOBOLD_SOURCES=str(library)))
    api.update(KIND, ctx)
    return ctx


def pane_line(ctx, title: str) -> str:
    rows = window.search(title, "", ctx)["update"]["ids"]["books"]["data"]["src"]
    return next(row["dictionary"] for row in rows if row["title.text"] == title)


@pytest.mark.parametrize(
    ("files", "expected"),
    [((), connected.MISSING), (("f00.ifo",), connected.WAITING), (("f00.ifo", "connected.txt"), connected.IN_USE)],
)
def test_a_nook_book_says_in_the_pane_whether_its_dictionary_is_connected(ctx, book, files, expected):
    carry(book, *files)
    assert pane_line(ctx, "I, Claudius") == expected, "the row carries the line the side pane shows"


def test_a_book_outside_the_nook_says_nothing_of_dictionaries(ctx):
    assert pane_line(ctx, "Claudius the God") == "", "only books being read get a dictionary"


def test_the_facts_of_a_row_carry_the_dictionary_note(ctx, book):
    carry(book, "f00.ifo", "connected.txt")
    row = next(row for row in api.filter(window.WINDOW_KIND, "claudius", ctx).rows if isinstance(row, Item) and row.title == "I, Claudius")
    assert unpacked(row.subtitle)[1]["dictionary"] == connected.IN_USE, "the note travels with the row's other facts"


def test_a_row_that_is_not_a_book_has_an_empty_dictionary_line():
    assert cells.cell("x", "t", "s", cells.symbol("doc"), "")["dictionary"] == "", "the pane line is cleared for actions and help"


def test_the_pane_puts_the_note_in_its_own_label():
    assert pane.pane_of({**pane.NOTHING, "dictionary": connected.IN_USE})["d_dictionary"] == {"text": connected.IN_USE}, (
        "d_dictionary shows it"
    )


def test_the_window_declares_the_label_and_the_selection_fills_it():
    side = (BUNDLE / "components" / "side.json").read_text(encoding="utf-8")
    selected = json.loads((BUNDLE / "actions" / "show-selected.json").read_text(encoding="utf-8"))
    assert '"d_dictionary"' in side, "the label has to exist in the pane"
    assert selected["variables"]["s_dictionary"] == "{value:self.selected.dictionary}", "moving the cursor reads the row's note"
    assert selected["src"]["update"]["ids"]["d_dictionary"] == {"text": "{var:s_dictionary}"}, "and writes it into the label"


@pytest.mark.parametrize(
    ("mark", "expected"),
    [
        ("connected\nplugin 2\nnames 150\nmarked 43\n", "✓ dictionary in use on the reader · 43 of 150 names underlined ahead"),
        ("connected\nplugin 2\nnames 150\nmarked 0\n", "✓ dictionary in use on the reader · 0 of 150 names underlined ahead"),
        ("2026-12-18 10:00\n", connected.IN_USE),
        (
            "connected\nplugin 2\nnames 150\nmarked 0\nproblem main.lua:12: attempt to index nil\n",
            f"{connected.FAILED}: main.lua:12: attempt to index nil",
        ),
    ],
)
def test_the_mark_says_what_the_plugin_did(book, mark, expected):
    carry(book, "f00.ifo")
    (connected.shelf_of(book) / connected.MARK).write_text(mark, encoding="utf-8")
    assert connected.note_at(book) == expected, f"a mark reading {mark!r} should show {expected!r}"


@pytest.mark.parametrize(
    ("mark", "expected"),
    [
        ("connected\nnames 0\nmarked 0\n", connected.OUTDATED),
        ("connected\nnames 1\nmarked 0\n", connected.OUTDATED),
        ("connected\nplugin 1\nnames 150\nmarked 43\n", connected.OUTDATED),
        ("connected\nplugin 2\nnames 0\nmarked 0\nterms f00.terms.tsv\n", f"{connected.EMPTY}: f00.terms.tsv"),
        ("connected\nplugin 2\nnames 0\nmarked 0\n", f"{connected.EMPTY}: no terms file"),
        ("connected\nplugin 3\nnames 5\nmarked 1\n", "✓ dictionary in use on the reader · 1 of 5 names underlined ahead"),
    ],
)
def test_the_mark_gives_away_an_old_plugin_or_an_empty_read(book, mark, expected):
    carry(book, "f00.ifo")
    (connected.shelf_of(book) / "connected.txt").write_text(mark, encoding="utf-8")
    assert connected.note_at(book) == expected, f"a mark reading {mark!r} should show {expected!r}"
