import base64
import zipfile
from pathlib import Path

import pytest

from kobold.model import Placed

pytest_plugins = ["hoard.testing"]


@pytest.fixture(autouse=True)
def alfred(mocker):
    return mocker.patch("hoard._requery.reopen")


def nobody(*_asked):
    return {}


def no_works(*_asked):
    return []


@pytest.fixture(autouse=True)
def wikidata_unasked(mocker):
    from kobold import companion

    offline = companion.Lookups(works=no_works, cast=nobody, family=nobody)
    return mocker.patch("kobold.explain.lookups_for", return_value=offline)


@pytest.fixture(autouse=True)
def covers_unasked(mocker):
    from kobold import coverlookup

    offline = coverlookup.Lookups(search=lambda *_: [], picture=lambda *_: b"", more=lambda *_: [], editions=lambda *_: [])
    return mocker.patch("kobold.covers.lookups_for", return_value=offline)


@pytest.fixture(autouse=True)
def no_moves_left_over():
    from kobold import sidecars

    yield
    sidecars.PENDING.clear()


BASE_ROW = {
    "title": "Deep Work",
    "authors": "Cal Newport",
    "series": "Focus",
    "series_index": "2",
    "folder": "02_NonFiction",
    "rel_path": "02_NonFiction/x.epub",
    "place": "vault",
    "format": "epub",
    "partial": False,
    "year": "2016",
    "size": 1_500_000,
    "norm_title": "deep work",
    "fingerprint": "f00",
}


def row(**overrides) -> Placed:
    return Placed(**{**BASE_ROW, **overrides})


PNG_1X1 = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")

OPF = """<?xml version="1.0"?>
<package xmlns="http://www.idpf.org/2007/opf" xmlns:dc="http://purl.org/dc/elements/1.1/" version="3.0">
  <metadata>
    <dc:title>Deep Work</dc:title>
    <dc:creator>Cal Newport</dc:creator>
    <dc:creator>Someone Else</dc:creator>
    <dc:language>en</dc:language>
    <dc:date>2016-01-05</dc:date>
    <dc:publisher>Grand Central</dc:publisher>
    <dc:subject>Business</dc:subject>
    <dc:subject>Attention economy</dc:subject>
    <dc:description>Rules for focused success in a distracted world.</dc:description>
    <meta name="calibre:series" content="Focus"/>
    <meta name="calibre:series_index" content="2"/>
    <meta name="cover" content="cover-img"/>
  </metadata>
  <manifest>
    <item id="cover-img" href="images/cover.png" media-type="image/png"/>
    <item id="text" href="text.xhtml" media-type="application/xhtml+xml"/>
  </manifest>
</package>
"""

TEXT = """<?xml version="1.0"?>
<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Chapter 1</title></head>
<body><h1>Chapter 1</h1><p>Deep work is the ability to focus without distraction on a cognitively demanding task.</p></body></html>
"""

CONTAINER = """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>
"""

FB2 = """<?xml version="1.0" encoding="utf-8"?>
<FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0" xmlns:l="http://www.w3.org/1999/xlink">
  <description>
    <title-info>
      <genre>sci_psychology</genre>
      <author><first-name>Беррес</first-name><middle-name>Фредерик</middle-name><last-name>Скиннер</last-name></author>
      <book-title>Оперантное поведение</book-title>
      <annotation><p>Что такое <emphasis>оперантное</emphasis> поведение.</p><p>Вторая глава.</p></annotation>
      <lang>ru</lang>
      <sequence name="Психология" number="3"/>
      <coverpage><image l:href="#cover.png"/></coverpage>
    </title-info>
    <publish-info><year>1971</year><publisher>Наука</publisher></publish-info>
  </description>
  <body><section><p>text</p></section></body>
  <binary id="cover.png" content-type="image/png">{cover}</binary>
</FictionBook>
"""


def write_epub(path: Path, title: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip")
        zf.writestr("META-INF/container.xml", CONTAINER)
        zf.writestr("OEBPS/content.opf", OPF.replace("Deep Work", title))
        zf.writestr("OEBPS/images/cover.png", PNG_1X1)
    return path


@pytest.fixture
def epub_file(tmp_path: Path) -> Path:
    path = tmp_path / "Newport, Cal - Deep Work (2016, GC) - libgen.li.epub"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip")
        zf.writestr("META-INF/container.xml", CONTAINER)
        zf.writestr("OEBPS/content.opf", OPF)
        zf.writestr("OEBPS/images/cover.png", PNG_1X1)
        zf.writestr("OEBPS/text.xhtml", TEXT)
    return path


@pytest.fixture
def fb2_file(tmp_path: Path) -> Path:
    path = tmp_path / "Скиннер - Оперантное поведение.fb2"
    path.write_text(FB2.format(cover=base64.b64encode(PNG_1X1).decode()), encoding="utf-8")
    return path


@pytest.fixture
def library(tmp_path: Path, epub_file: Path, fb2_file: Path) -> Path:
    (tmp_path / "00_Inbox").mkdir()
    (tmp_path / "02_NonFiction").mkdir()
    epub_file.rename(tmp_path / "02_NonFiction" / epub_file.name)
    fb2_file.rename(tmp_path / "00_Inbox" / fb2_file.name)
    (tmp_path / "00_Inbox" / "Delany, Samuel R - Nova - 2014.epub.part").write_bytes(b"")
    (tmp_path / "00_Inbox" / "Napkin.pdf").write_bytes(b"%PDF-1.4")
    return tmp_path


SCI_FI = "01_Fiction/02_Sci-Fi"


@pytest.fixture
def kobo(tmp_path) -> Path:
    from hoard.testing import make_epub

    root = tmp_path / "kobo"
    make_epub(root / "Nook" / "ubik.epub", title="Ubik", authors=("Philip K Dick",), date="1969", chapters=("Ubik text.",))
    (root / "Nook" / "ubik.sdr").mkdir()
    (root / "Nook" / "ubik.sdr" / "metadata.epub.lua").write_text("return { percent_finished = 0.4 }")
    make_epub(
        root / SCI_FI / "dhalgren.epub",
        title="Dhalgren",
        authors=("Samuel R. Delany",),
        date="1975",
        chapters=("Dhalgren text.",),
        cover=PNG_1X1,
    )
    return root


@pytest.fixture
def calibre(tmp_path, kobo) -> Path:
    import shutil

    from hoard.testing import make_epub

    root = tmp_path / "Calibre Library"
    make_epub(root / "Delany" / "Nova.epub", title="Nova", authors=("Samuel R. Delany",), date="1968", chapters=("Nova text.",))
    shutil.copy(kobo / SCI_FI / "dhalgren.epub", root / "Delany" / "Dhalgren.epub")
    return root


@pytest.fixture
def shelved(context_with, kobo, calibre):
    from hoard import api

    from kobold import KIND

    ctx = api.context(KIND, context_with(KOBOLD_ROOT=str(kobo), KOBOLD_SOURCES=str(calibre)))
    api.update(KIND, ctx)
    return ctx
