from pathlib import Path

import pytest
from hoard import api
from hoard.items import Item
from hoard.testing import make_epub

from kobold import KIND, companion, explain, views, window
from kobold.stardict import Article, write_dictionary
from kobold.wikidata import Person, Work
from tests import stardict_reader

STORY = "My grandmother Livia ruled us all, and Livia knew it. Then Castor came to Capri. " * 6
CAST = {
    "c": Person("c", "Claudius", "male", -9, mothers=("a",), roles=("character", "narrator"), human=True),
    "l": Person("l", "Livia", "female", -58, children=("a",), human=True),
    "a": Person("a", "Antonia Minor", "female", human=True),
}
PLAY = {"m": Person("m", "Castor", "male", about="a part in the play", roles=("character",), human=True)}
GRAVES, MORTIMER, NOTES = "wikidata:Q135215", "wikidata:Q9", "file:I, Claudius - notes.tsv"


@pytest.fixture
def device(tmp_path) -> Path:
    root = tmp_path / "kobo"
    make_epub(root / "Nook" / "claudius.epub", title="I, Claudius", authors=("Robert Graves",), chapters=(STORY,))
    return root


@pytest.fixture
def companions(tmp_path) -> Path:
    folder = tmp_path / "Companions"
    folder.mkdir()
    (folder / "I, Claudius - notes.tsv").write_text("Capri\tAn island.\n", encoding="utf-8")
    return folder


@pytest.fixture
def looked(wikidata_unasked, mocker):
    works = mocker.Mock(return_value=[Work("Q9", ("John Mortimer",)), Work("Q135215", ("Robert Graves",))])
    cast = mocker.Mock(side_effect=lambda work, _languages: PLAY if work == "Q9" else CAST)
    wikidata_unasked.return_value = companion.Lookups(works=works, cast=cast, family=lambda *_: CAST)
    return wikidata_unasked.return_value


@pytest.fixture
def ctx(context_with, device, companions, tmp_path, looked):
    library = tmp_path / "Library"
    library.mkdir()
    settings = context_with(KOBOLD_ROOT=str(device), KOBOLD_SOURCES=str(library), KOBOLD_COMPANIONS=str(companions))
    ctx = api.context(KIND, settings)
    api.update(KIND, ctx)
    return ctx


def book_of(ctx) -> str:
    return next(row.id for row in api.filter(KIND, "", ctx).rows if isinstance(row, Item))


def uid_of(document: dict, title: str) -> str:
    return next(row["uid"] for row in shown(document) if row["title.text"].endswith(title))


def shown(document: dict) -> list:
    return document["update"]["ids"]["books"]["data"]["src"]


def picker(ctx) -> dict:
    menu = window.menu("one", "", book_of(ctx), ctx=ctx)
    variables = menu["variables"]
    return window.menu("one", "", uid_of(menu, "Dictionary…"), variables["view"], variables["back"], variables["backview"], ctx)


def picked(ctx, document: dict, title: str) -> dict:
    variables = document["variables"]
    return window.act(
        "default", "", uid_of(document, title), variables["view"], variables.get("back", ""), variables.get("backview", ""), ctx
    )


def listed(document: dict) -> list:
    return [(row["title.text"], row["subtitle.text"]) for row in shown(document)]


def dictionary(device: Path, ctx) -> dict:
    book = book_of(ctx)
    return stardict_reader.lookup(device / "Nook" / "claudius.sdr" / "kobold", book)


def test_dictionary_in_a_books_menu_lists_its_sources(ctx):
    document = picker(ctx)
    assert document["variables"]["view"] == views.sources_for(book_of(ctx)), "the menu entry opens the sources of that book"
    variables = document["variables"]
    back = window.leave(variables["view"], variables["back"], variables["backview"], ctx)
    assert back["variables"]["view"].startswith(f"menu #{book_of(ctx)} "), "and a step back returns to the book's menu"
    assert listed(document) == [
        ("Make the dictionary", "from the 2 of 3 sources switched on"),
        ("○ Wikidata · John Mortimer", "the cast of Q9, and its narrator's family"),
        ("✓ Wikidata · Robert Graves", "the cast of Q135215, and its narrator's family"),
        ("✓ I, Claudius - notes.tsv", "from your companions folder"),
    ], "the author's work and your file are on, the other work of the title is off"


def test_return_on_a_source_switches_it_and_stays(ctx):
    document = picked(ctx, picker(ctx), "Wikidata · Robert Graves")
    assert listed(document)[2][0] == "○ Wikidata · Robert Graves", "the row should show it off now"
    assert listed(document)[0][1] == "from the 1 of 3 sources switched on", "and the first row should count again"
    assert document["update"]["ids"]["notice"]["text"] == "Off: Wikidata · Robert Graves", "the footer says what happened"
    assert document["variables"]["view"] == views.sources_for(book_of(ctx)), "the window stays with the sources"


def test_switching_twice_is_back_where_it_was(ctx):
    once = picked(ctx, picker(ctx), "Wikidata · John Mortimer")
    twice = picked(ctx, once, "Wikidata · John Mortimer")
    assert listed(twice)[1][0] == "○ Wikidata · John Mortimer", "on and off again"


def test_the_first_row_makes_the_dictionary_from_what_is_on(ctx, device):
    document = picked(ctx, picker(ctx), "Make the dictionary")
    made = dictionary(device, ctx)
    assert "Livia" in made and made["Capri"].startswith("Capri\nAn island."), "Wikidata's people and your file's entries are both in"
    assert document["variables"]["view"] == "", "the window goes back to the search"


def test_a_source_switched_off_stays_out_of_the_dictionary(ctx, device):
    picked(ctx, picked(ctx, picker(ctx), "Wikidata · Robert Graves"), "Make the dictionary")
    made = dictionary(device, ctx)
    assert "Livia" not in made and "Capri" in made, "only your file was on"


def test_the_other_work_can_be_chosen_instead(ctx, device, looked):
    switched = picked(ctx, picked(ctx, picker(ctx), "Wikidata · Robert Graves"), "Wikidata · John Mortimer")
    picked(ctx, switched, "Make the dictionary")
    assert dictionary(device, ctx)["Castor"] == "Castor\na part in the play", "the work you chose is the one that is read"
    assert [call.args[0] for call in looked.cast.call_args_list] == ["Q9"], "and the other is not even asked for"


def test_after_a_build_each_source_says_what_it_found(ctx):
    picked(ctx, picker(ctx), "Make the dictionary")
    assert listed(picker(ctx))[2:] == [
        ("✓ Wikidata · Robert Graves", "1 entry found in the book · the cast of Q135215, and its narrator's family"),
        ("✓ I, Claudius - notes.tsv", "1 entry found in the book · from your companions folder"),
    ], "so a source that gives little is seen for what it is"


def test_the_choice_is_kept_for_the_next_build(ctx, device):
    picked(ctx, picker(ctx), "I, Claudius - notes.tsv")
    api.act(KIND, "explain", [book_of(ctx)], ctx)
    assert "Capri" not in dictionary(device, ctx), "a rebuild from the menu for every book respects what you switched off"


def test_wikidata_is_asked_for_the_works_once(ctx, looked):
    picker(ctx)
    picker(ctx)
    assert looked.works.call_count == 1, "opening the sources again should not ask Wikidata again"


def test_a_file_added_later_shows_up_without_asking_wikidata(ctx, companions, looked):
    picker(ctx)
    (companions / "I, Claudius - places.tsv").write_text("Capri\tAn island.\n", encoding="utf-8")
    assert ("✓ I, Claudius - places.tsv", "from your companions folder") in listed(picker(ctx)), "the folder is read each time"
    assert looked.works.call_count == 1, "Wikidata's answer is the remembered one"


def test_a_downloaded_dictionary_is_a_source(ctx, device, companions):
    write_dictionary(
        [Article("Capri", "Island in the Bay of Naples."), Article("Arrakis", "Not here.")], companions, "I, Claudius", "Fictionary"
    )
    document = picker(ctx)
    assert ("✓ I, Claudius.ifo", "from your companions folder") in listed(document), "a StarDict dictionary named after the book is offered"
    picked(ctx, picked(ctx, document, "I, Claudius - notes.tsv"), "Make the dictionary")
    made = dictionary(device, ctx)
    assert made["Capri"].startswith("Capri\nIsland in the Bay of Naples.") and "Arrakis" not in made, "its entries the book uses are taken"


def test_a_book_with_no_sources_says_so(ctx, companions, looked):
    looked.works.return_value = []
    (companions / "I, Claudius - notes.tsv").unlink()
    assert [title for title, _ in listed(picker(ctx))] == ["No sources found"], "an empty list should explain itself"


def test_the_article_is_listed_and_can_be_switched_off(ctx, device, looked, wikidata_unasked):
    wikidata_unasked.return_value = looked._replace(
        articles=lambda works, languages: {"Q135215": [("en", "I, Claudius")]},
        linked=lambda language, title: [("Capri", "Island in the Tyrrhenian Sea, Italy"), ("Castor", "Twin of Pollux")],
    )
    document = picker(ctx)
    assert ("✓ Wikipedia (en) · I, Claudius", "what each page its article links to is, in a line") in listed(document), (
        "a row like the others"
    )
    picked(ctx, picked(ctx, document, "I, Claudius - notes.tsv"), "Make the dictionary")
    assert dictionary(device, ctx)["Castor"] == "Castor\nTwin of Pollux\n(Wikipedia)", "its pages are in the dictionary"
    picked(ctx, picked(ctx, picker(ctx), "Wikipedia (en) · I, Claudius"), "Make the dictionary")
    assert "Castor" not in dictionary(device, ctx), "and out again when it is switched off"


def test_an_offer_kept_by_an_older_kobold_is_asked_for_again(ctx, looked):
    picker(ctx)
    book = book_of(ctx)
    kept = explain.notes(ctx)[book]
    explain.noted(ctx, book, asked=kept["asked"] - 1)
    picker(ctx)
    assert looked.works.call_count == 2, "it may lack the sources this kobold has learnt of"


def test_a_fan_wiki_is_listed_switched_off_with_its_warning(ctx, companions, looked, wikidata_unasked):
    (companions / "I, Claudius.url").write_text("[InternetShortcut]\nURL=https://iclaudius.fandom.com/wiki/Livia\n", encoding="utf-8")
    api = "https://iclaudius.fandom.com/api.php"
    wikidata_unasked.return_value = looked._replace(
        site=lambda asked: "I, Claudius Wiki" if asked == api else "",
        intros=lambda asked, names: {name: (name, f"{name} was in the series. Then died.") for name in names},
    )
    row = ("○ I, Claudius Wiki · fan wiki", "the first sentence of each page the book names · may give the plot away")
    assert row in listed(picker(ctx)), "it is offered, off, and says why"


def test_a_fan_wiki_switched_on_fills_in_what_is_left(ctx, device, companions, looked, wikidata_unasked):
    (companions / "I, Claudius.url").write_text("[InternetShortcut]\nURL=https://iclaudius.fandom.com/wiki/Livia\n", encoding="utf-8")
    wikidata_unasked.return_value = looked._replace(
        site=lambda asked: "I, Claudius Wiki" if asked.endswith("fandom.com/api.php") else "",
        intros=lambda asked, names: {name: (name, f"{name} was in the series. Then died.") for name in names},
    )
    picked(ctx, picked(ctx, picker(ctx), "I, Claudius Wiki · fan wiki"), "Make the dictionary")
    made = dictionary(device, ctx)
    assert made["Castor"] == "Castor\nCastor was in the series.\n(I, Claudius Wiki)", (
        "a name nobody else explained gets the wiki's first sentence"
    )
    assert "the series" not in made["Livia"] and "the series" not in made["Capri"], (
        "Wikidata's Livia and your file's Capri are left as they were"
    )
