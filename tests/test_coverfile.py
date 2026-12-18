import zipfile
from pathlib import Path

import pytest
from hoard.testing import make_epub, make_fb2

from kobold import coverfile
from kobold.identity import fingerprint
from kobold.metadata import read_book
from tests import pictures_made as made

OLD, NEW = made.jpeg(100, 150), made.png(400, 600)


def epub(tmp_path, **given) -> Path:
    return Path(make_epub(tmp_path / "book.epub", title="Nova", authors=("Samuel R. Delany",), chapters=("Text.",), **given))


def fb2(tmp_path, **given) -> Path:
    return Path(make_fb2(tmp_path / "book.fb2", title="Nova", body="Text.", **given))


MAKERS = {
    "epub without a cover": lambda tmp: epub(tmp),
    "epub 2 with a cover": lambda tmp: epub(tmp, cover=OLD),
    "epub 3 with a cover": lambda tmp: epub(tmp, cover=OLD, cover_style="properties"),
    "fb2 without a cover": lambda tmp: fb2(tmp),
    "fb2 with a cover": lambda tmp: fb2(tmp, cover=OLD),
    "fb2 in windows-1251": lambda tmp: fb2(tmp, encoding="windows-1251"),
}


@pytest.fixture(params=MAKERS, ids=list(MAKERS))
def book(request, tmp_path) -> Path:
    return MAKERS[request.param](tmp_path)


def test_a_written_cover_is_the_one_the_book_shows(book):
    coverfile.write_cover(book, NEW)
    assert coverfile.current(book) == NEW, "kobold's own reader should find the new picture as the cover"


def test_writing_a_cover_keeps_the_book_the_same_book(book):
    before, told = fingerprint(book), read_book(book, book.parent)
    coverfile.write_cover(book, NEW)
    after = read_book(book, book.parent)
    assert fingerprint(book) == before, "the text is untouched, so the index should know it as the same book"
    assert (after.title, after.authors) == (told.title, told.authors), "and its title and authors should read as before"


def test_writing_twice_leaves_one_cover(book):
    coverfile.write_cover(book, OLD)
    coverfile.write_cover(book, NEW)
    assert coverfile.current(book) == NEW, "the second picture should replace the first"
    assert book.read_bytes().count(b"kobold-cover") <= 4, "without a second item, meta or binary of kobold's"


def test_an_epub_keeps_every_other_file(tmp_path):
    book = epub(tmp_path, cover=OLD)
    with zipfile.ZipFile(book) as zf:
        before = {name: zf.read(name) for name in zf.namelist() if "cover" not in name and not name.endswith(".opf")}
    coverfile.write_cover(book, NEW)
    with zipfile.ZipFile(book) as zf:
        assert {name: zf.read(name) for name in before} == before, "chapters and the container should be byte for byte as they were"
        assert zf.namelist()[0] == "mimetype", "and the mimetype should still come first"


def test_an_epub_cover_of_another_type_is_declared_as_such(tmp_path):
    book = epub(tmp_path, cover=OLD)
    coverfile.write_cover(book, NEW)
    with zipfile.ZipFile(book) as zf:
        assert 'media-type="image/png"' in zf.read("OEBPS/content.opf").decode(), "the manifest should name the new picture's type"


@pytest.mark.parametrize("image", [b"", b"<html>no</html>", made.webp(400, 600), made.gif(400, 600)])
def test_what_is_not_a_picture_is_refused(tmp_path, image):
    book = epub(tmp_path)
    before = book.read_bytes()
    with pytest.raises(ValueError):
        coverfile.write_cover(book, image)
    assert book.read_bytes() == before, "the book should be left as it was"


@pytest.mark.parametrize(("name", "takes"), [("a.epub", True), ("a.fb2", True), ("a.pdf", False), ("a.mobi", False)])
def test_only_epub_and_fb2_take_a_cover(name, takes):
    assert coverfile.takes_a_cover(Path(name)) == takes, f"{name} should {'take' if takes else 'not take'} a cover"
