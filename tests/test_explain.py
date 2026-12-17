from pathlib import Path

import pytest
from hoard import api
from hoard.items import Item
from hoard.testing import make_epub

from kobold import KIND, companion, explain
from kobold.wikidata import Person, Work
from tests import stardict_reader

STORY = "My grandmother Livia ruled us all, and Livia knew it. Then Castor came. " * 6
CAST = {
    "c": Person("c", "Claudius", "male", -9, mothers=("a",), roles=("character", "narrator"), human=True),
    "l": Person("l", "Livia", "female", -58, children=("a",), human=True),
    "a": Person("a", "Antonia Minor", "female", human=True),
    "k": Person("k", "Drusus Julius Caesar", "male", human=True),
}


def online(ask=None) -> companion.Lookups:
    return companion.Lookups(works=lambda *_: [Work("Q135215", ("Robert Graves",))], cast=lambda *_: CAST, family=lambda *_: CAST, ask=ask)


@pytest.fixture
def device(tmp_path) -> Path:
    root = tmp_path / "kobo"
    make_epub(root / "Nook" / "claudius.epub", title="I, Claudius", authors=("Robert Graves",), chapters=(STORY,))
    make_epub(root / "Nook" / "nameless.epub", title="Nameless", authors=(), chapters=("No author.",))
    return root


@pytest.fixture
def library(tmp_path) -> Path:
    root = tmp_path / "Calibre Library"
    make_epub(root / "Graves" / "God.epub", title="Claudius the God", authors=("Robert Graves",), chapters=("Two years on. " + STORY,))
    return root


@pytest.fixture
def ctx(context_with, device, library):
    ctx = api.context(KIND, context_with(KOBOLD_ROOT=str(device), KOBOLD_SOURCES=str(library)))
    api.update(KIND, ctx)
    return ctx


def books(ctx) -> dict:
    return {row.title: row for row in api.filter(KIND, "", ctx).rows if isinstance(row, Item)}


def act(ctx, verb: str, title: str) -> None:
    api.act(KIND, verb, [books(ctx)[title].id], ctx)


def shelf(device: Path) -> Path:
    return device / ".adds" / "koreader" / "data" / "dict" / "kobold"


def dictionaries(device: Path) -> list:
    return sorted(folder.name for folder in shelf(device).iterdir()) if shelf(device).is_dir() else []


def lookup(device: Path, book: str) -> dict:
    return stardict_reader.lookup(shelf(device) / book, book)


def test_the_dictionary_verb_installs_a_dictionary_for_a_nook_book(ctx, device, wikidata_unasked):
    wikidata_unasked.return_value = online()
    book = books(ctx)["I, Claudius"].id
    act(ctx, "explain", "I, Claudius")
    assert dictionaries(device) == [book], "the dictionary sits in KOReader's folder under the book's id"
    assert "Claudius's maternal grandmother" in lookup(device, book)["Livia"], "it is built from the book's own text and the looked-up cast"
    assert (shelf(device) / book / f"{book}.books.txt").read_text(encoding="utf-8") == "I, Claudius\n", "the plugin finds it by the title"


def test_a_book_nobody_knows_gets_no_dictionary(ctx, device):
    act(ctx, "explain", "I, Claudius")
    assert dictionaries(device) == [], "nothing found on Wikidata and no glossary means no folder at all"


def test_a_book_sent_to_the_nook_gets_its_dictionary_on_the_way(ctx, device, wikidata_unasked):
    wikidata_unasked.return_value = online()
    act(ctx, "to_nook", "Claudius the God")
    arrived = books(ctx)["Claudius the God"].id
    assert arrived in dictionaries(device) and "Livia" in lookup(device, arrived), "arriving in the nook is when a dictionary is made"


def test_the_setting_switches_that_off(context_with, device, library, wikidata_unasked):
    wikidata_unasked.return_value = online()
    ctx = api.context(KIND, context_with(KOBOLD_ROOT=str(device), KOBOLD_SOURCES=str(library), KOBOLD_DICTIONARIES="0"))
    api.update(KIND, ctx)
    act(ctx, "to_nook", "Claudius the God")
    assert dictionaries(device) == [], "with the setting off a book arrives without a dictionary"


def test_a_failing_lookup_does_not_stop_a_book_arriving(ctx, device, wikidata_unasked, capsys):
    def offline(*_asked):
        raise OSError("no network")

    wikidata_unasked.return_value = companion.Lookups(works=offline)
    act(ctx, "to_nook", "Claudius the God")
    assert "Claudius the God" in {path.stem.split(" - ")[-1].split(" (")[0] for path in (device / "Nook").glob("*.epub")}, (
        "the book is in the nook"
    )
    assert "dictionary: Claudius the God: no network" in capsys.readouterr().err, "what went wrong is said, not raised"


def test_a_dictionary_leaves_with_its_book(ctx, device, wikidata_unasked):
    wikidata_unasked.return_value = online()
    act(ctx, "explain", "I, Claudius")
    (shelf(device) / "long-gone").mkdir()
    (device / "Nook" / "claudius.epub").unlink()
    api.update(KIND, ctx)
    assert dictionaries(device) == [], "a dictionary whose book is no longer in the nook is cleared away at the next update"


def test_a_dictionary_of_a_book_still_being_read_stays(ctx, device, wikidata_unasked):
    wikidata_unasked.return_value = online()
    book = books(ctx)["I, Claudius"].id
    act(ctx, "explain", "I, Claudius")
    api.update(KIND, ctx)
    assert dictionaries(device) == [book], "an update keeps the dictionaries of nook books"


def test_the_models_guesses_are_asked_once_and_kept_with_kobolds_data(ctx, device, wikidata_unasked, mocker):
    ask = mocker.Mock(return_value={"names": [{"name": "Castor", "id": "k"}]})
    wikidata_unasked.return_value = online(ask)
    book = books(ctx)["I, Claudius"].id
    act(ctx, "explain", "I, Claudius")
    act(ctx, "explain", "I, Claudius")
    assert ask.call_count == 1, "a second build reuses what the model said"
    assert explain.notes(ctx)[book] == {"guessed": {"Castor": "k"}}, "guesses live in the data folder, not in the repository"
    assert "Castor (guessed)" in lookup(device, book)["Castor"], "the guessed name is a lookup word"


def test_a_glossary_from_the_companions_folder_is_read_in(context_with, device, library, tmp_path):
    folder = tmp_path / "Companions"
    folder.mkdir()
    (folder / "I, Claudius - notes.tsv").write_text("Livia\tWife of Augustus.\n", encoding="utf-8")
    ctx = api.context(KIND, context_with(KOBOLD_ROOT=str(device), KOBOLD_SOURCES=str(library), KOBOLD_COMPANIONS=str(folder)))
    api.update(KIND, ctx)
    act(ctx, "explain", "I, Claudius")
    book = books(ctx)["I, Claudius"].id
    assert lookup(device, book)["Livia"] == "<b>Livia</b><br>Wife of Augustus.<br><i>I, Claudius - notes</i>", (
        "a companion file alone is enough for a dictionary"
    )


def test_the_dictionary_command_is_offered_for_nook_books_only(ctx):
    offered = {row.title for row in api.filter(KIND, "dict", ctx).rows if isinstance(row, Item)}
    assert offered == {"I, Claudius", "Nameless"}, "kb dict lists what is in the nook"
