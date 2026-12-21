import shutil
from pathlib import Path

import pytest
from hoard import api
from hoard.items import Item
from hoard.testing import make_epub

from kobold import KIND, pulling

BABEL_HOME = "Delany, Samuel R/Delany, Samuel R. - Babel-17 (1966).epub"
DELANY = ("Samuel R. Delany",)


@pytest.fixture
def device(tmp_path) -> Path:
    root = tmp_path / "kobo"
    make_epub(root / "Nook" / "ubik.epub", title="Ubik", authors=("Philip K Dick",), date="1969", chapters=("Ubik text.",))
    return root


@pytest.fixture
def library(tmp_path) -> Path:
    root = tmp_path / "library"
    make_epub(root / "Delany" / "Nova.epub", title="Nova", authors=DELANY, date="1968", chapters=("Nova text.",))
    return root


@pytest.fixture
def downloads(tmp_path) -> Path:
    root = tmp_path / "Downloads"
    make_epub(root / "babel.epub", title="Babel-17", authors=DELANY, date="1966", chapters=("Babel text.",))
    return root


@pytest.fixture
def trash(tmp_path, mocker) -> Path:
    folder = tmp_path / "Trash"
    mocker.patch("kobold.pulling.trash_folder", return_value=str(folder))
    return folder


@pytest.fixture
def ctx(context_with, device, library, downloads, trash):
    return context_with(KOBOLD_ROOT=str(device), KOBOLD_SOURCES=str(library), KOBOLD_INBOXES=str(downloads))


def files(root: Path) -> list:
    return sorted(str(path.relative_to(root)) for path in root.rglob("*") if path.is_file())


def tree(*roots: Path) -> dict:
    return {str(path): path.read_bytes() for root in roots for path in sorted(root.rglob("*")) if path.is_file()}


def books(ctx) -> dict:
    return {row.title: row for row in api.filter(KIND, "", ctx).rows if isinstance(row, Item)}


def undo(ctx) -> str:
    return api.act(KIND, "undo", [], ctx)


def test_an_update_moves_a_new_book_into_its_author_folder_of_the_library(ctx, library, downloads):
    api.update(KIND, ctx)
    assert files(library) == [BABEL_HOME, "Delany/Nova.epub"], "the book should be filed under its author, by its canonical name"
    assert files(downloads) == [], "the folder it arrived in should not keep a copy"


def test_a_pulled_book_is_listed_in_the_library_by_the_same_update(ctx, library):
    api.update(KIND, ctx)
    assert books(ctx)["Babel-17"].locator == str(library / BABEL_HOME), "the index should know the book where it now is"


def test_a_book_the_library_already_holds_goes_to_the_trash(ctx, library, downloads, trash):
    api.update(KIND, ctx)
    shutil.copy(library / "Delany" / "Nova.epub", downloads / "nova again.epub")
    api.update(KIND, ctx)
    assert files(trash) == ["nova again.epub"], "the redundant copy should be set aside where the Mac can restore it"
    assert files(library) == [BABEL_HOME, "Delany/Nova.epub"], "the library should keep the one copy it had"


def test_two_copies_arriving_together_leave_one_in_the_library(ctx, library, downloads, trash):
    shutil.copy(downloads / "babel.epub", downloads / "babel (1).epub")
    api.update(KIND, ctx)
    assert files(library) == [BABEL_HOME, "Delany/Nova.epub"], "the first copy should be filed"
    assert files(trash) == ["babel.epub"], "the second copy of the same text should go to the trash"


@pytest.mark.parametrize(
    "name, why",
    [
        ("nova.epub.part", "an unfinished download is still being written"),
        ("notes.txt", "a file that is not a book is none of kobold's business"),
        (".hidden.epub", "a hidden file is left alone"),
    ],
)
def test_what_is_not_a_finished_book_stays_where_it_is(ctx, downloads, name, why):
    (downloads / name).write_bytes(b"not a book yet")
    api.update(KIND, ctx)
    assert files(downloads) == [name], why


def test_a_book_without_an_author_waits_in_its_folder_and_is_still_listed(ctx, downloads):
    make_epub(downloads / "nameless.epub", title="Nameless", authors=(), chapters=("No author.",))
    api.update(KIND, ctx)
    assert files(downloads) == ["nameless.epub"], "there is no author folder to file it under yet"
    assert books(ctx)["Nameless"].locator == str(downloads / "nameless.epub"), "it should be found where it waits"


def test_a_book_in_a_subfolder_is_pulled_and_the_emptied_folder_goes(ctx, library, downloads):
    make_epub(downloads / "bundle" / "deep" / "triton.epub", title="Triton", authors=DELANY, date="1976", chapters=("Triton text.",))
    api.update(KIND, ctx)
    assert "Delany, Samuel R/Delany, Samuel R. - Triton (1976).epub" in files(library), "books are pulled from any depth"
    assert list(downloads.iterdir()) == [], "a folder the pull emptied should not be left behind"
    assert downloads.is_dir(), "the folder books arrive in should stay"


def test_a_different_book_of_the_same_name_gets_a_number(ctx, library):
    make_epub(library / BABEL_HOME, title="Babel-17", authors=DELANY, date="1966", chapters=("Another edition.",))
    api.update(KIND, ctx)
    assert "Delany, Samuel R/Delany, Samuel R. - Babel-17 (1966) (2).epub" in files(library), "a pull should never write over a book"


def test_the_library_and_the_device_inside_an_arrival_folder_are_not_pulled_from(context_with, tmp_path, trash):
    home = tmp_path / "Books"
    make_epub(home / "babel.epub", title="Babel-17", authors=DELANY, date="1966", chapters=("Babel text.",))
    make_epub(home / "library" / "Delany" / "Nova.epub", title="Nova", authors=DELANY, date="1968", chapters=("Nova text.",))
    make_epub(home / "kobo" / "Nook" / "ubik.epub", title="Ubik", authors=("Philip K Dick",), date="1969", chapters=("Ubik text.",))
    ctx = context_with(KOBOLD_ROOT=str(home / "kobo"), KOBOLD_SOURCES=str(home / "library"), KOBOLD_INBOXES=str(home))
    api.update(KIND, ctx)
    kept = ["kobo/Nook/ubik.epub", "library/Delany/Nova.epub", f"library/{BABEL_HOME}"]
    assert files(home) == sorted(kept), "only the loose book should move: the library is not refiled and the reader is not emptied"


def test_a_folder_inside_the_library_feeds_it_too(context_with, device, library, trash):
    make_epub(library / "new" / "babel.epub", title="Babel-17", authors=DELANY, date="1966", chapters=("Babel text.",))
    ctx = context_with(KOBOLD_ROOT=str(device), KOBOLD_SOURCES=str(library), KOBOLD_INBOXES=str(library / "new"))
    api.update(KIND, ctx)
    api.update(KIND, ctx)
    make_epub(library / "new" / "triton.epub", title="Triton", authors=DELANY, date="1976", chapters=("Triton text.",))
    api.update(KIND, ctx)
    api.update(KIND, ctx)
    assert files(library) == [
        "Delany, Samuel R/Delany, Samuel R. - Babel-17 (1966).epub",
        "Delany, Samuel R/Delany, Samuel R. - Triton (1976).epub",
        "Delany/Nova.epub",
    ], "a book waiting inside the library is filed, not taken for a copy of itself"
    assert files(trash) == [], "nothing was redundant"


def test_a_book_that_waits_in_a_folder_inside_the_library_is_not_its_own_copy(context_with, device, library, trash):
    make_epub(library / "new" / "nameless.epub", title="Nameless", authors=(), chapters=("No author.",))
    ctx = context_with(KOBOLD_ROOT=str(device), KOBOLD_SOURCES=str(library), KOBOLD_INBOXES=str(library / "new"))
    api.update(KIND, ctx)
    api.update(KIND, ctx)
    assert files(trash) == [], "a book the index saw waiting should go on waiting, not to the trash"
    assert (library / "new" / "nameless.epub").is_file(), "it stays until it has an author"


def test_undo_puts_back_what_the_update_pulled(ctx, library, downloads, trash):
    api.update(KIND, ctx)
    shutil.copy(library / "Delany" / "Nova.epub", downloads / "nova again.epub")
    make_epub(downloads / "triton.epub", title="Triton", authors=DELANY, date="1976", chapters=("Triton text.",))
    before = tree(library, downloads, trash)
    api.update(KIND, ctx)
    assert undo(ctx) == "Undid Pull into the library", "undo should name the pull"
    assert tree(library, downloads, trash) == before, "the pulled book and the trashed copy should be back, byte for byte"


def test_a_pull_that_was_undone_is_not_made_again(ctx, library, downloads):
    api.update(KIND, ctx)
    undo(ctx)
    api.update(KIND, ctx)
    assert files(downloads) == ["babel.epub"], "undoing a pull means no: the book waits where it arrived"
    assert books(ctx)["Babel-17"].locator == str(downloads / "babel.epub"), "and is still listed there"


def test_a_held_back_book_that_arrives_again_is_pulled(ctx, library, downloads):
    api.update(KIND, ctx)
    undo(ctx)
    (downloads / "babel.epub").rename(downloads / "babel-17.epub")
    api.update(KIND, ctx)
    assert files(library) == [BABEL_HOME, "Delany/Nova.epub"], "a renamed file is a new arrival"
    assert pulling.held_back(api.context(KIND, ctx)) == set(), "a file that is gone should not be remembered"


def test_an_update_with_nothing_to_pull_leaves_no_batch(ctx):
    api.update(KIND, ctx)
    api.update(KIND, ctx)
    undo(ctx)
    assert undo(ctx) == "Nothing to undo", "only the update that pulled something should be in the journal"


def test_without_arrival_folders_an_update_moves_nothing(context_with, device, library, downloads, trash):
    ctx = context_with(KOBOLD_ROOT=str(device), KOBOLD_SOURCES=str(library))
    before = tree(library, downloads)
    api.update(KIND, ctx)
    assert tree(library, downloads) == before, "pulling is only for the folders named in the setting"
    assert "Babel-17" not in books(ctx), "and a folder that is not named is not read"


def test_a_file_that_cannot_be_moved_does_not_stop_the_others(ctx, library, downloads, mocker, capsys):
    make_epub(downloads / "triton.epub", title="Triton", authors=DELANY, date="1976", chapters=("Triton text.",))
    real = shutil.move
    mocker.patch("shutil.move", side_effect=lambda source, target: real(source, target) if "triton" in source else fail())
    api.update(KIND, ctx)
    assert files(downloads) == ["babel.epub"], "the book that failed should stay where it was"
    assert "Delany, Samuel R/Delany, Samuel R. - Triton (1976).epub" in files(library), "the other should still be pulled"
    assert "pull: " in capsys.readouterr().err, "the failure should be logged for worker.log"


def fail():
    raise OSError("read-only")
