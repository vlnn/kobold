from pathlib import Path

import pytest

from kobold import sidecover
from tests import pictures_made as made

JPEG, PNG = made.jpeg(400, 600), made.png(400, 600)


@pytest.fixture
def book(tmp_path) -> Path:
    path = tmp_path / "Scan of a book.pdf"
    path.write_bytes(b"%PDF-1.4")
    return path


def test_a_book_without_a_sidecar_has_no_cover_there(book):
    assert sidecover.current(book) == b"", "no sidecar, no cover"


@pytest.mark.parametrize(("image", "name"), [(JPEG, "cover.jpg"), (PNG, "cover.png")])
def test_a_cover_is_written_where_koreader_looks_for_it(book, image, name):
    written = sidecover.write(book, image)
    assert written == book.parent / "Scan of a book.sdr" / name, "KOReader takes cover.* in the sidecar for the book's cover"
    assert sidecover.current(book) == image, "and kobold reads the same file back"


def test_a_new_cover_replaces_one_of_another_type(book):
    sidecover.write(book, JPEG)
    sidecover.write(book, PNG)
    assert [path.name for path in (book.parent / "Scan of a book.sdr").iterdir()] == ["cover.png"], (
        "two covers would leave KOReader to pick either"
    )


def test_the_rest_of_the_sidecar_is_left_alone(book):
    sidecar = book.parent / "Scan of a book.sdr"
    sidecar.mkdir()
    (sidecar / "metadata.pdf.lua").write_text("return {}")
    (sidecar / "._cover.jpg").write_bytes(b"mac")
    sidecover.write(book, JPEG)
    sidecover.clear(book)
    assert sorted(path.name for path in sidecar.iterdir()) == ["._cover.jpg", "metadata.pdf.lua"], "only the cover itself comes and goes"


@pytest.mark.parametrize("image", [b"", b"nothing", made.webp(400, 600)])
def test_what_readers_may_not_show_is_refused(book, image):
    with pytest.raises(ValueError):
        sidecover.write(book, image)
