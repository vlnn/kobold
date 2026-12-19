from pathlib import Path

import pytest
from hoard import api
from hoard.items import Item
from hoard.testing import make_epub

from kobold import KIND, companion, connected, explain, sidecars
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


def dictionaries(device: Path) -> list:
    return sorted(ifo.stem for ifo in device.rglob("*.sdr/kobold/*.ifo"))


def carried_by(device: Path, book: str) -> Path:
    return next(device.rglob(f"*.sdr/kobold/{book}.ifo")).parent


def lookup(device: Path, book: str) -> dict:
    return stardict_reader.lookup(carried_by(device, book), book)


def test_the_dictionary_verb_installs_a_dictionary_for_a_nook_book(ctx, device, wikidata_unasked):
    wikidata_unasked.return_value = online()
    book = books(ctx)["I, Claudius"].id
    act(ctx, "explain", "I, Claudius")
    assert carried_by(device, book) == device / "Nook" / "claudius.sdr" / "kobold", "the dictionary sits in the book's own sidecar"
    assert "Claudius's maternal grandmother" in lookup(device, book)["Livia"], "it is built from the book's own text and the looked-up cast"


def test_a_book_nobody_knows_gets_no_dictionary(ctx, device):
    act(ctx, "explain", "I, Claudius")
    assert dictionaries(device) == [] and not (device / "Nook" / "claudius.sdr").exists(), "nothing found means no folder at all"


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
    assert "Claudius the God: Wikidata could not be asked: no network" in capsys.readouterr().err, "what went wrong is said, not raised"


def test_a_dictionary_travels_with_its_book(ctx, device, wikidata_unasked):
    wikidata_unasked.return_value = online()
    book = books(ctx)["I, Claudius"].id
    act(ctx, "explain", "I, Claudius")
    (device / "01_Fiction").mkdir()
    target = device / "01_Fiction" / "claudius.epub"
    (device / "Nook" / "claudius.epub").rename(target)
    sidecars.carry_sidecar(device / "Nook" / "claudius.epub", target)
    assert carried_by(device, book) == device / "01_Fiction" / "claudius.sdr" / "kobold", "wherever the sidecar goes the dictionary goes"


def test_making_it_again_replaces_what_was_there(ctx, device, wikidata_unasked):
    wikidata_unasked.return_value = online()
    book = books(ctx)["I, Claudius"].id
    act(ctx, "explain", "I, Claudius")
    (carried_by(device, book) / "stale.txt").write_text("old")
    act(ctx, "explain", "I, Claudius")
    assert not (carried_by(device, book) / "stale.txt").exists(), "a remade dictionary starts from an empty folder"


def test_the_books_reading_progress_is_left_alone(ctx, device, wikidata_unasked):
    wikidata_unasked.return_value = online()
    sidecar = device / "Nook" / "claudius.sdr"
    sidecar.mkdir()
    (sidecar / "metadata.epub.lua").write_text("return { percent_finished = 0.4 }")
    act(ctx, "explain", "I, Claudius")
    assert (sidecar / "metadata.epub.lua").read_text() == "return { percent_finished = 0.4 }", (
        "only the kobold folder in the sidecar is touched"
    )


@pytest.fixture
def guessing(ctx):
    return ctx._replace(config={**ctx.config, "KOBOLD_NAME_GUESSES": "1"})


def test_the_model_is_not_asked_unless_you_say_so(ctx, device, wikidata_unasked, mocker):
    ask = mocker.Mock(return_value={"names": [{"name": "Castor", "id": "k"}]})
    wikidata_unasked.return_value = online(ask)
    book = books(ctx)["I, Claudius"].id
    explain.note(ctx, book, {"Castor": "k"})
    act(ctx, "explain", "I, Claudius")
    ask.assert_not_called()
    assert "Castor" not in lookup(device, book), "nor is a guess from an earlier build used: it has named places as people"


def test_the_models_guesses_are_asked_once_and_kept_with_kobolds_data(guessing, device, wikidata_unasked, mocker):
    ctx = guessing
    ask = mocker.Mock(return_value={"names": [{"name": "Castor", "id": "k"}]})
    wikidata_unasked.return_value = online(ask)
    book = books(ctx)["I, Claudius"].id
    act(ctx, "explain", "I, Claudius")
    act(ctx, "explain", "I, Claudius")
    assert ask.call_count == 1, "a second build reuses what the model said"
    assert explain.notes(ctx)[book]["guessed"] == {"Castor": "k"}, "guesses live in the data folder, not in the repository"
    assert "Castor (guessed)" in lookup(device, book)["Castor"], "the guessed name is a lookup word"


def test_a_glossary_from_the_companions_folder_is_read_in(context_with, device, library, tmp_path):
    folder = tmp_path / "Companions"
    folder.mkdir()
    (folder / "I, Claudius - notes.tsv").write_text("Livia\tWife of Augustus.\n", encoding="utf-8")
    ctx = api.context(KIND, context_with(KOBOLD_ROOT=str(device), KOBOLD_SOURCES=str(library), KOBOLD_COMPANIONS=str(folder)))
    api.update(KIND, ctx)
    act(ctx, "explain", "I, Claudius")
    book = books(ctx)["I, Claudius"].id
    assert lookup(device, book)["Livia"] == "Livia\nWife of Augustus.\n(I, Claudius - notes)", (
        "a companion file alone is enough for a dictionary"
    )


def test_the_dictionary_command_is_offered_for_nook_books_only(ctx):
    offered = {row.title for row in api.filter(KIND, "dict", ctx).rows if isinstance(row, Item)}
    assert offered == {"I, Claudius", "Nameless"}, "kb dict lists what is in the nook"


def test_every_step_is_written_to_a_log_in_the_data_folder(ctx, device, wikidata_unasked):
    wikidata_unasked.return_value = online()
    act(ctx, "explain", "I, Claudius")
    log = explain.log_path(ctx).read_text(encoding="utf-8")
    assert "I, Claudius: Wikidata work Q135215: 4 listed, narrator Claudius, 4 relatives" in log, "what was found is on record"
    assert "I, Claudius: Wikidata · Robert Graves: 1 entry found in the text" in log, "and what the text held of it"
    assert f"articles in {device / 'Nook' / 'claudius.sdr' / 'kobold'}" in log, "and where the dictionary went"


def test_the_log_says_why_there_is_no_dictionary(ctx):
    act(ctx, "explain", "I, Claudius")
    log = explain.log_path(ctx).read_text(encoding="utf-8")
    assert "Wikidata has no work titled 'I, Claudius' by Robert Graves" in log, "an unknown book is named as such"
    assert "nothing to explain, no dictionary written" in log, "and the outcome is stated"


def test_a_failing_model_does_not_cost_the_dictionary(guessing, device, wikidata_unasked):
    ctx = guessing

    def broken(*_asked):
        raise RuntimeError("HTTP 400 Bad Request")

    wikidata_unasked.return_value = online(broken)
    book = books(ctx)["I, Claudius"].id
    act(ctx, "explain", "I, Claudius")
    assert "Livia" in lookup(device, book), "the people Wikidata and the text agree on are still explained"
    assert "the chat model could not be asked: HTTP 400 Bad Request" in explain.log_path(ctx).read_text(encoding="utf-8"), (
        "and the log says why"
    )
    assert "guessed" not in explain.notes(ctx).get(book, {}), "a failed question is asked again next time"


def test_a_failing_wikidata_still_leaves_the_glossary(context_with, device, library, tmp_path, wikidata_unasked):
    def offline(*_asked):
        raise OSError("no network")

    wikidata_unasked.return_value = companion.Lookups(works=offline)
    folder = tmp_path / "Companions"
    folder.mkdir()
    (folder / "I, Claudius.tsv").write_text("Livia\tWife of Augustus.\n", encoding="utf-8")
    ctx = api.context(KIND, context_with(KOBOLD_ROOT=str(device), KOBOLD_SOURCES=str(library), KOBOLD_COMPANIONS=str(folder)))
    api.update(KIND, ctx)
    act(ctx, "explain", "I, Claudius")
    assert "Wife of Augustus." in lookup(device, books(ctx)["I, Claudius"].id)["Livia"], "your own glossary needs no network"


def test_the_command_line_makes_a_dictionary_and_says_each_step(device, mocker, capsys):
    mocker.patch("kobold.explain.companion.Lookups", return_value=online())
    explain.main([str(device / "Nook" / "claudius.epub")])
    said = capsys.readouterr().out
    assert "'I, Claudius' by 'Robert Graves'" in said and "Wikidata work Q135215" in said, "the book as read and what was found for it"
    assert (device / "Nook" / "claudius.sdr" / "kobold" / "claudius.ifo").exists(), "the dictionary is written beside the book"


def test_a_remade_dictionary_has_to_be_connected_again(ctx, device, wikidata_unasked):
    wikidata_unasked.return_value = online()
    book = device / "Nook" / "claudius.epub"
    act(ctx, "explain", "I, Claudius")
    (connected.shelf_of(book) / connected.MARK).write_text("2026-12-18 10:00")
    act(ctx, "explain", "I, Claudius")
    assert connected.note_at(book) == connected.WAITING, "the reader has not seen the new dictionary yet"


def test_the_log_says_when_the_book_has_left_the_nook(ctx, device):
    (device / "Nook" / "claudius.epub").unlink()
    act(ctx, "explain", "I, Claudius")
    assert "claudius.epub is not in the nook any more" in (Path(ctx.data) / explain.LOG).read_text(), (
        "a book removed on the reader should be named as the reason"
    )


def test_the_files_macos_leaves_beside_a_dictionary_are_removed(tmp_path, mocker):
    def written(reading, subjects, folder):
        folder.mkdir(parents=True)
        for name in ("f00.ifo", "._f00.ifo", "f00.terms.tsv", "._f00.terms.tsv"):
            (folder / name).write_text("x")
        return [1]

    mocker.patch("kobold.explain.companion.write_companion", side_effect=written)
    explain.replaced(tmp_path / "kobold", None, ["a subject"])
    assert sorted(path.name for path in (tmp_path / "kobold").iterdir()) == ["f00.ifo", "f00.terms.tsv"], (
        "an older plugin takes ._f00.ifo for the dictionary, so none should be left"
    )
