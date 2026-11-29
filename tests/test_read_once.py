import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from hoard import api

from kobold import KIND
from kobold.evidence import text_sample
from kobold.metadata import read_book, read_subjects

OPENERS = {"epub": (zipfile, "ZipFile"), "fb2": (ET, "parse")}


@pytest.fixture
def book_file(request, epub_file, fb2_file) -> Path:
    return {"epub": epub_file, "fb2": fb2_file}[request.param]


def opens_of(mocker, path: Path):
    return mocker.spy(*OPENERS[path.suffix.lstrip(".")])


both_formats = pytest.mark.parametrize("book_file", ["epub", "fb2"], indirect=True)


@both_formats
def test_reading_a_book_opens_its_file_once(mocker, book_file):
    opens = opens_of(mocker, book_file)
    book = read_book(book_file, book_file.parent)
    assert opens.call_count == 1, f"fingerprint, metadata, cover and sample of {book_file.suffix} should come from one opening"
    assert book.fingerprint and book.title and book.cover and not book.broken, "one opening should still give everything"


@both_formats
def test_a_read_book_carries_the_start_of_its_text(book_file):
    book = read_book(book_file, book_file.parent)
    assert book.sample and book.sample == text_sample(book_file, book.format), "the sample should be read along with the metadata"


def test_an_unfinished_download_has_no_sample(tmp_path, epub_file):
    partial = epub_file.rename(tmp_path / "Nova.epub.part")
    assert read_book(partial, tmp_path).sample == "", "a partial file's text is not sampled"


def test_an_update_opens_every_book_once(mocker, context_with, kobo, calibre):
    opens = mocker.spy(zipfile, "ZipFile")
    api.update(KIND, api.context(KIND, context_with(KOBOLD_ROOT=str(kobo), KOBOLD_SOURCES=str(calibre))))
    counted = Counter(str(call.args[0]) for call in opens.call_args_list)
    assert len(counted) == 4, "the nook, the vault and the two library books should all be read"
    assert set(counted.values()) == {1}, f"indexing, likeness and subjects should share one opening per file, got {counted}"


@both_formats
def test_the_subjects_of_a_file_are_read_without_hashing_its_text(mocker, book_file):
    hashed = mocker.patch("kobold.metadata.fingerprint_in")
    assert read_subjects(book_file), "a stamp needs what the file says now, not what the index remembers"
    assert hashed.call_count == 0, "and nothing else about it"
