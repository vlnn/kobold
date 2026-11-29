import zipfile

import pytest
from hoard import api
from hoard.contract import Context

from kobold import KIND, contents, likeness, reading, rules
from kobold.contents import Contents
from kobold.metadata import read_book


@pytest.mark.parametrize(
    "written",
    [
        Contents(("Business", "Attention economy"), "Rules for focused success.", "Deep work is the ability to focus."),
        Contents(("FICTION / Science Fiction / Space Opera",), "", ""),
        Contents((), "", "Only the opening text."),
        Contents((), "A note: with a colon. Text: and a label inside.", ""),
        Contents(),
    ],
)
def test_contents_survive_being_written_as_evidence(written):
    assert contents.of_text(contents.as_text(written)) == written, "what the index keeps should read back as what the book said"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Title: Nova\nAuthors: Delany\nSubjects: Space; Opera\nText: Lorq chases a star.",
            Contents(("Space", "Opera"), "", "Lorq chases a star."),
        ),
        ("Subjects: Science\n   Fiction; Space\nDescription: One\ntwo", Contents(("Science Fiction", "Space"), "One two", "")),
        ("Title: Text: a novel\nYear: 1968", Contents()),
        ("", Contents()),
    ],
)
def test_the_evidence_of_a_book_is_read_by_its_labelled_lines(text, expected):
    assert contents.of_text(text) == expected, f"{text!r} should be read as {expected}"


def test_the_evidence_a_book_is_indexed_with_holds_its_contents(epub_file):
    book = read_book(epub_file, epub_file.parent)
    kept = contents.of_text(reading.evidence(reading.entity_of(book)))
    assert kept == Contents(tuple(book.subjects), book.description, book.sample), "the title and author lines should not get in the way"


def indexed_ids(ctx) -> dict:
    con = api.open_database(KIND, ctx)
    try:
        return dict(con.execute("SELECT title, id FROM entities"))
    finally:
        con.close()


def test_the_contents_of_an_indexed_book_come_from_the_index(shelved, mocker):
    ubik = indexed_ids(shelved)["Ubik"]
    opened = mocker.spy(zipfile, "ZipFile")
    assert contents.stored(ubik, shelved).sample.startswith("Ubik text"), "the index kept the opening text at the update"
    assert opened.call_count == 0, "and no file should be opened to get it back"


def test_a_book_the_index_does_not_know_has_no_contents(shelved):
    assert contents.stored("no such id", shelved) == Contents(), "an unknown book says nothing, and that is not an error"


def test_asking_before_there_is_an_index_makes_none(tmp_path):
    ctx = Context(data=str(tmp_path), cache=str(tmp_path))
    assert contents.stored("anything", ctx) == Contents(), "no index, no contents"
    assert list(tmp_path.iterdir()) == [], "and looking should not create one"


def test_likeness_and_subjects_of_an_indexed_book_open_no_file(shelved, kobo, mocker):
    from hoard.contract import Entity, Found, Sighting

    ubik = indexed_ids(shelved)["Ubik"]
    found = Found(
        Entity(ubik, "Ubik", ("Philip K Dick", "", "1969", "EPUB")), (Sighting(ubik, "nook", str(kobo / "Nook" / "ubik.epub"), 0.0, 0),), ()
    )
    opened = mocker.spy(zipfile, "ZipFile")
    with_text = likeness.vector(found, shelved)
    rules.subjects(found, shelved)
    assert opened.call_count == 0, "a device left asleep should stay asleep while an update works these out"
    assert with_text != likeness.vector_of(found, Contents(), shelved), "and the vector should still carry the book's text"


def test_subjects_are_derived_for_a_book_that_cannot_be_reached(shelved):
    from hoard.contract import Entity, Found, Sighting

    con = api.open_database(KIND, shelved)
    con.execute("UPDATE entities SET evidence = 'Title: Nova\nSubjects: Space; Opera' WHERE title = 'Nova'")
    con.commit()
    con.close()
    nova = indexed_ids(shelved)["Nova"]
    away = Found(
        Entity(nova, "Nova", ("", "", "", "EPUB")), (Sighting(nova, "vault", "/unplugged/nova.epub", 0.0, 0, reachable=False),), ()
    )
    assert rules.subjects(away, shelved) == "Space; Opera", "what the index read once should do, wherever the file is now"
