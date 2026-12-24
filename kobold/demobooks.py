from __future__ import annotations

import base64
import os
import struct
import time
import zipfile
import zlib
from typing import NamedTuple
from xml.sax.saxutils import escape, quoteattr

from kobold import pictures

DEVICE = "kobo"
LIBRARY = "library"
DOWNLOADS = "downloads"
NOOK = "00_Nook"
SCI_FI = "01_Fiction/01_Sci-Fi"
CLASSICS = "01_Fiction/02_Classics"
MYSTERY = "01_Fiction/03_Mystery"
SCIENCE = "02_Nonfiction/01_Science"
PHILOSOPHY = "02_Nonfiction/02_Philosophy"
HOLMES = f"{MYSTERY}/Doyle, Arthur Conan/Sherlock Holmes"
DAY = 86400
HOUR = 3600
DAYS_BETWEEN_ARRIVALS = 3


PLAIN = "plain"
BARE = ""
COVERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "democovers")
HOLMES_SUBJECTS = (
    "Holmes, Sherlock (Fictitious character)--Fiction",
    "Private investigators--England--Fiction",
    "Detective and mystery stories",
)


class Copy(NamedTuple):
    place: str
    path: str


class Reading(NamedTuple):
    percent: float
    status: str = "reading"
    hours_ago: int = 2
    rating: int = 0
    note: str = ""


class Demo(NamedTuple):
    title: str
    author: str
    year: str
    copies: tuple
    about: str
    subjects: tuple = ()
    series: str = ""
    number: str = ""
    genre: str = ""
    reading: Reading | None = None
    cover: str = PLAIN
    language: str = "en"


BOOKS = (
    Demo(
        "The Mysterious Island",
        "Jules Verne",
        "1875",
        (Copy(DEVICE, f"{NOOK}/Verne, Jules - The Mysterious Island (1875).epub"), Copy(LIBRARY, "Verne/mysterious island.epub")),
        "Five Americans escape the Civil War by balloon and are cast away on an island in the Pacific that keeps a secret.",
        ("FICTION / Science Fiction", "Science fiction", "Adventure stories", "Castaways--Fiction", "Islands of the Pacific--Fiction"),
        genre="fiction/sci-fi",
        reading=Reading(0.42),
        cover="the-mysterious-island",
    ),
    Demo(
        "Pride and Prejudice",
        "Jane Austen",
        "1813",
        (Copy(DEVICE, f"{NOOK}/Austen, Jane - Pride and Prejudice (1813).epub"),),
        "Elizabeth Bennet and Mr Darcy misjudge each other across a season of balls, visits and letters.",
        ("FICTION / Classics", "England--Fiction", "Young women--Fiction", "Love stories", "Sisters--Fiction", "Courtship--Fiction"),
        genre="fiction/classics",
        reading=Reading(1, "complete", hours_ago=20, rating=5, note="Every turn of the plot arrives by letter. Read it for those."),
        cover="pride-and-prejudice",
    ),
    Demo(
        "Dracula",
        "Bram Stoker",
        "1897",
        (Copy(DEVICE, f"{NOOK}/Stoker, Bram - Dracula (1897).epub"), Copy(LIBRARY, "Stoker, Bram/Dracula.epub")),
        "Letters and diaries follow a Transylvanian count to England and the hunt that drives him back.",
        ("FICTION / Classics", "Dracula, Count (Fictitious character)--Fiction", "Transylvania (Romania)--Fiction", "Vampires--Fiction"),
        genre="fiction/classics",
        reading=Reading(1, "complete", hours_ago=70, rating=4, note="The diaries carry it; the last chase is over too soon."),
        cover="dracula",
    ),
    Demo(
        "Frankenstein",
        "Mary Shelley",
        "1818",
        (Copy(DEVICE, f"{NOOK}/frankenstein.epub"),),
        "A young student of natural philosophy makes a living creature and abandons it.",
        ("FICTION / Horror", "Horror tales", "Gothic fiction (Literary genre)", "Scientists--Fiction", "Monsters--Fiction"),
        reading=Reading(0.08, hours_ago=30),
        cover="frankenstein",
    ),
    Demo(
        "Лісова пісня",
        "Леся Українка",
        "1911",
        (Copy(DEVICE, f"{NOOK}/Українка, Леся - Лісова пісня (1911).fb2"),),
        "Драма-феєрія про лісову мавку та сільського хлопця, що грає на сопілці.",
        reading=Reading(0.73, hours_ago=5),
        language="uk",
    ),
    Demo(
        "The War of the Worlds",
        "H. G. Wells",
        "1898",
        (
            Copy(DEVICE, f"{SCI_FI}/Wells, H. G./Wells, H. G. - The War of the Worlds (1898).epub"),
            Copy(LIBRARY, "Wells, H. G/The War of the Worlds.epub"),
        ),
        "Cylinders from Mars land in Surrey, and a narrator walks through an England the invaders have emptied.",
        ("FICTION / Science Fiction", "Science fiction", "War stories", "Martians--Fiction", "Mars (Planet)--Fiction"),
        genre="fiction/sci-fi",
        cover="the-war-of-the-worlds",
    ),
    Demo(
        "The Time Machine",
        "Herbert George Wells",
        "1895",
        (Copy(DEVICE, f"{SCI_FI}/time machine.epub"),),
        "An inventor rides his machine to the year 802,701 and finds the Eloi and the Morlocks.",
        ("FICTION / Science Fiction", "Time travel--Fiction"),
        cover="the-time-machine",
    ),
    Demo(
        "Journey to the Centre of the Earth",
        "Verne, Jules",
        "1864",
        (
            Copy(DEVICE, f"{SCI_FI}/Verne, Jules/Verne, Jules - Journey to the Centre of the Earth (1864).epub"),
            Copy(DEVICE, f"{CLASSICS}/journey_to_the_centre.fb2"),
        ),
        "A Hamburg professor, his nephew and an Icelandic guide go down a volcano towards the centre of the Earth.",
        (
            "FICTION / Science Fiction",
            "Science fiction",
            "Adventure stories",
            "Earth (Planet)--Core--Fiction",
            "Voyages, Imaginary--Fiction",
        ),
        genre="fiction/sci-fi",
        cover="journey-to-the-center-of-the-earth",
    ),
    Demo(
        "A Study in Scarlet",
        "Arthur Conan Doyle",
        "1887",
        (Copy(DEVICE, f"{HOLMES}/Doyle, Arthur Conan - A Study in Scarlet (Sherlock Holmes 01) (1887).epub"),),
        "Dr Watson takes rooms in Baker Street and watches his new companion solve a murder in an empty house.",
        ("FICTION / Mystery & Detective", *HOLMES_SUBJECTS, "England--Fiction"),
        "Sherlock Holmes",
        "1",
        genre="fiction/mystery",
        cover="a-study-in-scarlet",
    ),
    Demo(
        "The Sign of the Four",
        "Arthur Conan Doyle",
        "1890",
        (Copy(DEVICE, f"{HOLMES}/Doyle, Arthur Conan - The Sign of the Four (Sherlock Holmes 02) (1890).epub"),),
        "A yearly pearl, a hidden treasure and a chase down the Thames bring Holmes a second case.",
        ("FICTION / Mystery & Detective", *HOLMES_SUBJECTS),
        "Sherlock Holmes",
        "2",
        genre="fiction/mystery",
        cover="the-sign-of-the-four",
    ),
    Demo(
        "The Hound of the Baskervilles",
        "A. C. Doyle",
        "1902",
        (Copy(LIBRARY, "Doyle/The Hound of the Baskervilles.epub"),),
        "A family legend of a spectral hound brings Holmes and Watson to Dartmoor.",
        (
            "FICTION / Mystery & Detective",
            *HOLMES_SUBJECTS,
            "Dogs--Fiction",
            "Blessing and cursing--Fiction",
            "Dartmoor (England)--Fiction",
        ),
        "Sherlock Holmes",
        "5",
        cover="the-hound-of-the-baskervilles",
    ),
    Demo(
        "Great Expectations",
        "Charles Dickens",
        "1861",
        (Copy(DEVICE, f"{CLASSICS}/Dickens, Charles/Dickens, Charles - Great Expectations (1861).epub"),),
        "The orphan Pip comes into money from an unknown benefactor and learns what it costs him.",
        ("FICTION / Classics", "Orphans--Fiction", "England--Fiction", "Revenge--Fiction", "Bildungsromans", "Benefactors--Fiction"),
        genre="fiction/classics",
        cover="great-expectations",
    ),
    Demo(
        "Захар Беркут",
        "Іван Франко",
        "1883",
        (Copy(DEVICE, f"{CLASSICS}/Франко, Іван/Франко, Іван - Захар Беркут (1883).fb2"),),
        "Карпатська громада тринадцятого століття боронить свою долину від монгольського війська.",
        ("prose_history",),
        genre="fiction/classics",
        language="uk",
    ),
    Demo(
        "Zakhar Berkut",
        "Franko, Ivan",
        "1883",
        (Copy(LIBRARY, "Franko, Ivan/Zakhar Berkut.epub"),),
        "A Carpathian community of the thirteenth century holds its valley against a Mongol army.",
        ("FICTION / Historical",),
    ),
    Demo(
        "On the Origin of Species",
        "Charles Darwin",
        "1859",
        (Copy(DEVICE, f"{SCIENCE}/Darwin, Charles/Darwin, Charles - On the Origin of Species (1859).pdf"),),
        "",
        genre="nonfiction/science",
        cover="the-origin-of-species",
    ),
    Demo(
        "Meditations",
        "Marcus Aurelius",
        "",
        (Copy(DEVICE, f"{PHILOSOPHY}/Aurelius, Marcus/Aurelius, Marcus - Meditations.mobi"),),
        "",
        genre="nonfiction/philosophy",
        cover="meditations",
    ),
    Demo(
        "The Island of Doctor Moreau",
        "H. G. Wells",
        "1896",
        (Copy(LIBRARY, "Wells, H. G/The Island of Doctor Moreau.epub"),),
        "A shipwrecked man lands on an island where a surgeon reshapes animals into people.",
        (
            "FICTION / Science Fiction",
            "Science fiction",
            "Shipwreck survival--Fiction",
            "Animal experimentation--Fiction",
            "Islands--Fiction",
        ),
        cover="the-island-of-doctor-moreau",
    ),
    Demo(
        "The Invisible Man",
        "H. G. Wells",
        "1897",
        (Copy(LIBRARY, "Wells, H. G/The Invisible Man.epub"),),
        "A stranger wrapped in bandages takes a room at a village inn, and his experiment comes out.",
        ("FICTION / Science Fiction", "Science fiction", "Psychological fiction", "Scientists--Fiction"),
        cover="the-invisible-man",
    ),
    Demo(
        "The First Men in the Moon",
        "H.G. Wells",
        "1901",
        (Copy(LIBRARY, "Wells, H. G/First Men in the Moon.fb2"),),
        "A businessman and a physicist reach the Moon in a sphere that gravity cannot hold, and meet the Selenites.",
        ("sf",),
        cover="the-first-men-in-the-moon",
    ),
    Demo(
        "Around the World in Eighty Days",
        "Jules Verne",
        "1872",
        (Copy(LIBRARY, "Verne/Around the World in Eighty Days.epub"),),
        "Phileas Fogg bets his fortune that he can circle the globe in eighty days, and sets off the same evening.",
        ("FICTION / Action & Adventure", "Voyages around the world--Fiction"),
        cover="around-the-world-in-eighty-days",
    ),
    Demo(
        "Alice's Adventures in Wonderland",
        "Lewis Carroll",
        "1865",
        (Copy(LIBRARY, "Carroll, Lewis/Alice's Adventures in Wonderland.epub"),),
        "A girl follows a white rabbit down a hole into a country of riddles, croquet and a trial over tarts.",
        ("JUVENILE FICTION / Fantasy & Magic", "Fantasy"),
        cover="alices-adventures-in-wonderland",
    ),
    Demo(
        "Moby-Dick",
        "Herman Melville",
        "1851",
        (Copy(LIBRARY, "Melville, Herman/Moby-Dick.epub"),),
        "Ishmael signs on to the whaler Pequod, whose captain hunts one white whale.",
        ("FICTION / Classics", "Whaling--Fiction", "Sea stories", "Ship captains--Fiction", "Adventure stories", "Whales--Fiction"),
        cover="moby-dick",
    ),
    Demo(
        "Adventures of Huckleberry Finn",
        "Mark Twain",
        "1884",
        (Copy(LIBRARY, "Twain, Mark/Adventures of Huckleberry Finn.epub"),),
        "A boy and a runaway slave drift down the Mississippi on a raft.",
        ("FICTION / Classics", "Voyages and travels--Fiction", "Slavery--Fiction", "Mississippi River--Fiction", "Missouri--Fiction"),
        cover=BARE,
    ),
    Demo(
        "Кобзар",
        "Тарас Шевченко",
        "1840",
        (Copy(LIBRARY, "Шевченко/Кобзар.fb2"),),
        "Перша збірка поезій Тараса Шевченка.",
        ("poetry",),
        language="uk",
    ),
    Demo(
        "The Picture of Dorian Gray",
        "Oscar Wilde",
        "1890",
        (Copy(DOWNLOADS, "the-picture-of-dorian-gray.epub"),),
        "A portrait grows old and marked while the young man it shows does not.",
        ("FICTION / Classics", "Appearance (Philosophy)--Fiction", "Conduct of life--Fiction", "Portraits--Fiction"),
        cover="the-picture-of-dorian-gray",
    ),
    Demo(
        "",
        "",
        "",
        (Copy(DOWNLOADS, "7_815203.epub"),),
        "A file that names neither its title nor its author, as downloads sometimes arrive.",
        cover=BARE,
    ),
)

LOOSE = (
    Copy(DEVICE, "01_Fiction/FSCK0000.REC"),
    Copy(DEVICE, "02_Nonfiction/notes.txt"),
    Copy(DEVICE, f"{SCI_FI}/Wells, H. G. - The Sleeper Awakes (1899).epub.part"),
)
FINISHED = "Dracula"
OPENED_HOURS_AGO = {"The War of the Worlds": 9, "A Study in Scarlet": 50}

FILLER = "This is a demo copy made by kobold to show what it does. It holds none of the book's text."
STUBS = {".pdf": b"%PDF-1.4\n", ".mobi": b"\x00" * 60 + b"BOOKMOBI"}
SIDECAR = 'return {{ ["percent_finished"] = {percent}, ["summary"] = {{ {summary} }} }}\n'

CONTAINER = """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>
"""
OPF = """<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" xmlns:dc="http://purl.org/dc/elements/1.1/" version="2.0" unique-identifier="uid">
  <metadata>
{metadata}
  </metadata>
  <manifest>
{manifest}
  </manifest>
  <spine><itemref idref="text"/></spine>
</package>
"""
CHAPTER = """<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{title}</title></head>
<body><h1>{title}</h1><p>{text}</p></body></html>
"""
FB2 = """<?xml version="1.0" encoding="utf-8"?>
<FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0" xmlns:l="http://www.w3.org/1999/xlink">
  <description>
    <title-info>
{info}
    </title-info>
    <publish-info><year>{year}</year></publish-info>
  </description>
  <body><section><title><p>{title}</p></title><p>{text}</p></section></body>
{binary}
</FictionBook>
"""

WIDTH = 360
HEIGHT = 540
MARGIN = 36
BAND = range(HEIGHT // 6, HEIGHT // 6 + HEIGHT // 4)
PALE = (240, 232, 214)
CLOTHS = (
    (122, 44, 40),
    (38, 70, 83),
    (42, 87, 60),
    (94, 58, 100),
    (150, 96, 34),
    (52, 58, 94),
    (110, 82, 60),
    (24, 100, 110),
)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
TRUECOLOUR_8_BIT = (8, 2, 0, 0, 0)
NO_FILTER = b"\x00"


def cloth_of(title: str) -> tuple:
    return CLOTHS[zlib.crc32(title.encode()) % len(CLOTHS)]


def plain_row(cloth: tuple) -> bytes:
    return bytes(cloth) * WIDTH


def labelled_row(cloth: tuple) -> bytes:
    return bytes(cloth) * MARGIN + bytes(PALE) * (WIDTH - 2 * MARGIN) + bytes(cloth) * MARGIN


def cover_rows(cloth: tuple) -> list:
    return [labelled_row(cloth) if y in BAND else plain_row(cloth) for y in range(HEIGHT)]


def png_chunk(name: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))


def png(rows: list) -> bytes:
    header = struct.pack(">IIBBBBB", WIDTH, len(rows), *TRUECOLOUR_8_BIT)
    pixels = zlib.compress(b"".join(NO_FILTER + row for row in rows))
    return PNG_SIGNATURE + png_chunk(b"IHDR", header) + png_chunk(b"IDAT", pixels) + png_chunk(b"IEND", b"")


def plain_cover(title: str) -> bytes:
    return png(cover_rows(cloth_of(title)))


def cover_file(name: str) -> str:
    return os.path.join(COVERS, f"{name}.jpg")


def bundled_cover(name: str) -> bytes:
    with open(cover_file(name), "rb") as handle:
        return handle.read()


def cover_of(book: Demo) -> bytes:
    if book.cover == BARE:
        return b""
    return plain_cover(book.title) if book.cover == PLAIN else bundled_cover(book.cover)


def cover_name(cover: bytes) -> str:
    return f"cover.{pictures.kind_of(cover)}"


def text_of(book: Demo) -> str:
    return " ".join(part for part in (book.about, FILLER) if part)


def element(tag: str, value: str | None, **attributes: str) -> str:
    named = "".join(f" {name}={quoteattr(given)}" for name, given in attributes.items())
    return f"    <{tag}{named}/>" if value is None else f"    <{tag}{named}>{escape(value)}</{tag}>"


def present(lines: list) -> str:
    return "\n".join(line for line in lines if line)


def opf_metadata(book: Demo) -> str:
    return present(
        [
            element("dc:identifier", f"kobold-demo:{book.title or book.about}", id="uid"),
            element("dc:title", book.title) if book.title else "",
            element("dc:creator", book.author) if book.author else "",
            element("dc:language", book.language),
            element("dc:date", book.year) if book.year else "",
            *(element("dc:subject", subject) for subject in book.subjects),
            element("dc:description", book.about),
            element("meta", None, name="calibre:series", content=book.series) if book.series else "",
            element("meta", None, name="calibre:series_index", content=book.number) if book.number else "",
            element("meta", None, name="cover", content="cover-image") if book.cover != BARE else "",
        ]
    )


def cover_item(cover: bytes) -> str:
    return element("item", None, **{"id": "cover-image", "href": f"images/{cover_name(cover)}", "media-type": pictures.media_type(cover)})


def opf_manifest(cover: bytes) -> str:
    return present(
        [
            element("item", None, **{"id": "text", "href": "text.xhtml", "media-type": "application/xhtml+xml"}),
            cover_item(cover) if cover else "",
        ]
    )


def chapter_of(book: Demo) -> str:
    return CHAPTER.format(title=escape(book.title or "Untitled"), text=escape(text_of(book)))


def write_epub(path: str, book: Demo) -> None:
    cover = cover_of(book)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        archive.writestr("META-INF/container.xml", CONTAINER)
        archive.writestr("OEBPS/content.opf", OPF.format(metadata=opf_metadata(book), manifest=opf_manifest(cover)))
        archive.writestr("OEBPS/text.xhtml", chapter_of(book))
        if cover:
            archive.writestr(f"OEBPS/images/{cover_name(cover)}", cover)


def given_and_last(author: str) -> tuple:
    given, _, last = author.rpartition(" ")
    return given, last


def fb2_author(author: str) -> str:
    given, last = given_and_last(author)
    return f"    <author>{element('first-name', given).strip()}{element('last-name', last).strip()}</author>"


def fb2_coverpage(cover: bytes) -> str:
    return f'    <coverpage><image l:href="#{cover_name(cover)}"/></coverpage>' if cover else ""


def fb2_info(book: Demo) -> str:
    return present(
        [
            *(element("genre", subject) for subject in book.subjects),
            fb2_author(book.author),
            element("book-title", book.title),
            f"    <annotation><p>{escape(book.about)}</p></annotation>",
            element("lang", book.language),
            fb2_coverpage(cover_of(book)),
            element("sequence", None, name=book.series, number=book.number) if book.series else "",
        ]
    )


def fb2_binary(cover: bytes) -> str:
    encoded = base64.b64encode(cover).decode()
    return f'  <binary id="{cover_name(cover)}" content-type="{pictures.media_type(cover)}">{encoded}</binary>' if cover else ""


def write_fb2(path: str, book: Demo) -> None:
    filled = FB2.format(
        info=fb2_info(book), year=escape(book.year), title=escape(book.title), text=escape(text_of(book)), binary=fb2_binary(cover_of(book))
    )
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(filled)


def sidecar_folder(path: str) -> str:
    return f"{os.path.splitext(path)[0]}.sdr"


def write_sidecar_cover(path: str, cover: bytes) -> None:
    os.makedirs(sidecar_folder(path), exist_ok=True)
    with open(os.path.join(sidecar_folder(path), cover_name(cover)), "wb") as handle:
        handle.write(cover)


# a pdf or a mobi cannot hold a cover: KOReader, and kobold after it, take cover.* in the sidecar
def write_stub(path: str, book: Demo) -> None:
    with open(path, "wb") as handle:
        handle.write(STUBS.get(os.path.splitext(path)[1], b""))
    if book.cover != BARE:
        write_sidecar_cover(path, cover_of(book))


WRITERS = {".epub": write_epub, ".fb2": write_fb2}


def path_of(folder: str, copy: Copy) -> str:
    return os.path.join(folder, copy.place, *copy.path.split("/"))


def written(path: str, book: Demo) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    WRITERS.get(os.path.splitext(path)[1], write_stub)(path, book)
    return path


def dated(path: str, at: float) -> None:
    os.utime(path, (at, at))


def sidecar_of(path: str) -> str:
    return os.path.join(sidecar_folder(path), f"metadata{os.path.splitext(path)[1]}.lua")


def lua_quoted(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def summary_of(reading: Reading) -> str:
    rated = [f'["rating"] = {reading.rating}'] if reading.rating else []
    noted = [f'["note"] = {lua_quoted(reading.note)}'] if reading.note else []
    return ", ".join([*noted, *rated, f'["status"] = "{reading.status}"'])


def write_reading(path: str, reading: Reading, now: float) -> None:
    sidecar = sidecar_of(path)
    os.makedirs(os.path.dirname(sidecar), exist_ok=True)
    with open(sidecar, "w", encoding="utf-8") as handle:
        handle.write(SIDECAR.format(percent=reading.percent, summary=summary_of(reading)))
    dated(sidecar, now - reading.hours_ago * HOUR)


def is_being_read(copy: Copy) -> bool:
    return copy.place == DEVICE and copy.path.startswith(f"{NOOK}/")


def arrived(order: int, now: float) -> float:
    return now - (order + 1) * DAYS_BETWEEN_ARRIVALS * DAY


def lay_out_book(folder: str, book: Demo, order: int, now: float) -> None:
    for copy in book.copies:
        path = written(path_of(folder, copy), book)
        dated(path, arrived(order, now))
        if book.reading and is_being_read(copy):
            write_reading(path, book.reading, now)


def lay_out(folder: str, now: float | None = None) -> None:
    moment = time.time() if now is None else now
    for place in (DEVICE, LIBRARY, DOWNLOADS):
        os.makedirs(os.path.join(folder, place), exist_ok=True)
    for order, book in enumerate(BOOKS):
        lay_out_book(folder, book, order, moment)
    for copy in LOOSE:
        written(path_of(folder, copy), Demo("", "", "", (), "", cover=BARE))
