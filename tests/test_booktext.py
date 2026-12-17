import zipfile

import pytest

from kobold import booktext

CHAPTER = "<html><head><style>p { color: red }</style></head><body><h1>One</h1><p>Livia&rsquo;s son &amp; heir.</p></body></html>"
FB2 = (
    '<?xml version="1.0" encoding="windows-1251"?><FictionBook><description><lang>uk</lang></description>'
    "<body><p>Штірліц ішов.</p></body></FictionBook>"
)


@pytest.fixture
def epub(tmp_path):
    path = tmp_path / "book.epub"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("OEBPS/content.opf", "<package/>")
        archive.writestr("OEBPS/one.xhtml", CHAPTER)
        archive.writestr("OEBPS/two.html", "<p>Second.</p>")
    return path


def test_markup_reads_as_plain_text():
    assert booktext.plain(CHAPTER) == "One Livia\u2019s son & heir.", "tags and styles go, entities become characters"


def test_an_epub_is_read_chapter_by_chapter(epub):
    assert booktext.text_of(epub) == "One Livia\u2019s son & heir. Second.", "every markup file in the archive is part of the text"


def test_an_fb2_is_read_in_its_declared_encoding(tmp_path):
    path = tmp_path / "book.fb2"
    path.write_bytes(FB2.encode("windows-1251"))
    assert booktext.text_of(path) == "Штірліц ішов.", "the description is not text, and cp1251 should decode"


@pytest.mark.parametrize("name", ["book.pdf", "book.djvu", "book.mobi"])
def test_other_formats_have_no_text(tmp_path, name):
    (tmp_path / name).write_bytes(b"%PDF")
    assert booktext.text_of(tmp_path / name) == "", f"{name} cannot be read for names"
