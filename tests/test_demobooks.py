import os
from pathlib import Path

import pytest

from kobold import demo, demobooks, pictures, sidecover
from kobold.identity import fingerprint
from kobold.progress import progress_of, read_at
from kobold.reading import read_device_book

NOW = 1_700_000_000
PLACES = (demobooks.DEVICE, demobooks.LIBRARY, demobooks.DOWNLOADS)
NAMED = [book for book in demobooks.BOOKS if book.title]
COPIES = [(book, copy) for book in demobooks.BOOKS for copy in book.copies]
SEVERAL = [book for book in demobooks.BOOKS if len(book.copies) > 1 and len({copy.path.rsplit(".", 1)[1] for copy in book.copies}) == 1]
READ = [book for book in demobooks.BOOKS if book.reading]
PICTURED = [book for book in NAMED if book.cover not in (demobooks.PLAIN, demobooks.BARE)]
COVERED_COPIES = [(book, copy) for book, copy in COPIES if book.cover != demobooks.BARE]


def copy_id(pair) -> str:
    return pair[1].path.rsplit("/", 1)[-1]


@pytest.fixture(scope="module")
def laid_out(tmp_path_factory) -> Path:
    folder = tmp_path_factory.mktemp("demo")
    demobooks.lay_out(str(folder), NOW)
    return folder


def file_of(folder: Path, copy) -> Path:
    return folder / copy.place / copy.path


def test_the_demo_books_lie_in_the_places_the_demo_redirects_to():
    assert set(PLACES) <= set(demo.PLACES.values()), "every place a demo book is written to should be one the workflow is pointed at"


def test_every_named_demo_book_is_told_apart_by_its_title():
    titles = [book.title for book in NAMED]
    assert len(titles) == len(set(titles)), "staging finds a demo book by its title"


@pytest.mark.parametrize("pair", COPIES, ids=copy_id)
def test_every_copy_is_written(laid_out, pair):
    assert file_of(laid_out, pair[1]).is_file(), f"{pair[1].path} should be laid out in {pair[1].place}"


@pytest.mark.parametrize("copy", demobooks.LOOSE, ids=lambda copy: copy.path)
def test_what_tidying_sweeps_is_written_too(laid_out, copy):
    assert file_of(laid_out, copy).is_file(), f"{copy.path} should be there for the tidy plan to find"


@pytest.mark.parametrize("book", SEVERAL, ids=lambda book: book.title)
def test_copies_of_a_book_are_the_same_text(laid_out, book):
    prints = {fingerprint(file_of(laid_out, copy)) for copy in book.copies}
    assert len(prints) == 1, f"the copies of {book.title} should count as one book"


def test_different_books_are_different_texts(laid_out):
    prints = [fingerprint(file_of(laid_out, book.copies[0])) for book in demobooks.BOOKS if book.copies[0].path.endswith(".epub")]
    assert len(prints) == len(set(prints)), "no two demo books should be taken for one"


@pytest.mark.parametrize("book", READ, ids=lambda book: book.title)
def test_a_nook_book_has_the_progress_koreader_would_leave(laid_out, book):
    nook_copy = file_of(laid_out, book.copies[0])
    progress = progress_of(nook_copy)
    assert (progress.percent, progress.status) == (book.reading.percent, book.reading.status), f"{book.title} should be read that far"
    assert read_at(nook_copy) == NOW - book.reading.hours_ago * demobooks.HOUR, f"{book.title} should have been read that long ago"


def test_books_arrived_one_after_another(laid_out):
    arrivals = [os.path.getmtime(file_of(laid_out, book.copies[0])) for book in demobooks.BOOKS]
    assert arrivals == sorted(arrivals, reverse=True), "home's timeline needs books added at different times, the first listed newest"
    assert max(arrivals) < NOW, "no demo book should arrive in the future"


def test_a_plain_cover_is_a_book_shaped_png():
    cover = demobooks.plain_cover("Кобзар")
    assert cover.startswith(demobooks.PNG_SIGNATURE), "the cover should be a png"
    assert pictures.size_of(cover) == (360, 540), "the cover should be large and tall enough to count as a good one"


@pytest.mark.parametrize("book", PICTURED, ids=lambda book: book.title)
def test_a_real_cover_is_bundled_and_good_enough_to_keep(book):
    cover = demobooks.cover_of(book)
    assert pictures.kind_of(cover) == "jpg", f"the cover of {book.title} should be the bundled jpeg"
    assert pictures.flaw_of(cover) == "", f"the cover search should find nothing wrong with the cover of {book.title}"


def test_every_bundled_cover_belongs_to_a_book():
    bundled = {name[: -len(".jpg")] for name in os.listdir(demobooks.COVERS)}
    assert bundled == {book.cover for book in PICTURED}, "a picture nobody shows should not be shipped"


def test_most_demo_books_show_a_real_cover():
    assert len(PICTURED) >= 20, "the list should look like a library, not like placeholders"


@pytest.mark.parametrize("pair", COVERED_COPIES, ids=copy_id)
def test_kobold_reads_the_cover_from_every_copy(laid_out, pair):
    book = read_device_book(str(file_of(laid_out, pair[1])))
    assert book.cover == demobooks.cover_of(pair[0]), f"{pair[1].path} should show the cover of {pair[0].title}"


@pytest.mark.parametrize("pair", [pair for pair in COVERED_COPIES if pair[1].path.endswith((".pdf", ".mobi"))], ids=copy_id)
def test_a_book_that_cannot_hold_a_cover_keeps_it_in_its_sidecar(laid_out, pair):
    assert sidecover.current(file_of(laid_out, pair[1])) == demobooks.cover_of(pair[0]), "KOReader reads the cover from there"


def test_some_books_have_no_cover_to_find_one_for():
    bare = [book for book in NAMED if book.cover == demobooks.BARE]
    assert bare, "the cover search needs a book without a cover"
    assert demobooks.cover_of(bare[0]) == b"", "a book without a cover gets no picture"


def test_plain_covers_differ_between_books():
    cloths = {demobooks.cloth_of(book.title) for book in NAMED}
    assert len(cloths) > 3, "the books without a real cover should not be one colour"


@pytest.mark.parametrize("book", PICTURED, ids=lambda book: book.title)
def test_a_book_with_a_real_cover_has_real_subjects_too(book):
    assert book.subjects or not book.copies[0].path.endswith((".epub", ".fb2")), f"{book.title} should carry its record's subjects"
