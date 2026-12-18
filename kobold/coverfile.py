from __future__ import annotations

import base64
import os
import posixpath
import re
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from kobold import pictures
from kobold.metadata import cover_href, opf_path, read_book
from kobold.scan import book_format
from kobold.stamp import METADATA_END, TITLE_INFO, fb2_encoding

OWN = "kobold-cover"
XLINK = "http://www.w3.org/1999/xlink"
MANIFEST_END = re.compile(r"</(?:[\w.-]+:)?manifest\s*>")
COVER_META = re.compile(r"""\s*<(?:[\w.-]+:)?meta\b[^>]*\bname=["']cover["'][^>]*/?>(?:\s*</(?:[\w.-]+:)?meta\s*>)?""")
COVER_PAGE = re.compile(rb"<coverpage\b[^>]*>.*?</coverpage\s*>", re.S)
COVER_IMAGE = re.compile(rb"""<image\b[^>]*?href=["']#([^"']+)["']""")
LANG = re.compile(rb"<lang\b")
BOOK_END = re.compile(rb"</FictionBook\s*>")


def current(path: Path) -> bytes:
    cover = read_book(path, path.parent).cover
    return cover[1] if cover else b""


def with_members(path: Path, members: dict) -> None:
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=".cover-", suffix=path.suffix)
    os.close(handle)
    try:
        with zipfile.ZipFile(path) as source, zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as target:
            for info in source.infolist():
                target.writestr(info, members.pop(info.filename, None) or source.read(info))
            for name, content in members.items():
                target.writestr(name, content)
        os.replace(temp, path)
    except BaseException:
        os.unlink(temp)
        raise


def item_of(href: str) -> re.Pattern:
    return re.compile(rf"""<(?:[\w.-]+:)?item\b[^>]*\bhref=["']{re.escape(href)}["'][^>]*>""")


def retyped(item: str, media: str) -> str:
    return re.sub(r"""media-type=["'][^"']*["']""", f'media-type="{media}"', item)


def with_type(opf: str, href: str, media: str) -> str:
    return item_of(href).sub(lambda found: retyped(found.group(0), media), opf, count=1)


def inserted(text: str, end: re.Pattern, piece: str) -> str:
    found = end.search(text)
    if found is None:
        raise ValueError("an opf without a manifest or metadata")
    return f"{text[: found.start()]}{piece}\n  {text[found.start() :]}"


def is_epub3(opf: str) -> bool:
    return bool(re.search(r"""<(?:[\w.-]+:)?package\b[^>]*\bversion=["']3""", opf))


def own_item(name: str, media: str, opf: str) -> str:
    marked = ' properties="cover-image"' if is_epub3(opf) else ""
    return f'  <item id="{OWN}" href="{name}" media-type="{media}"{marked}/>'


def with_own_cover(opf: str, name: str, media: str) -> str:
    named = inserted(COVER_META.sub("", opf), METADATA_END, f'  <meta name="cover" content="{OWN}"/>')
    return inserted(named, MANIFEST_END, own_item(name, media, opf))


def write_epub_cover(path: Path, image: bytes) -> None:
    with zipfile.ZipFile(path) as zf:
        member = opf_path(zf)
        opf = zf.read(member).decode("utf-8")
        names = set(zf.namelist())
    media, folder = pictures.media_type(image), posixpath.dirname(member)
    href = cover_href(ET.fromstring(opf))
    held = posixpath.normpath(posixpath.join(folder, href)) if href else ""
    if held in names:
        with_members(path, {held: image, member: with_type(opf, href, media).encode("utf-8")})
        return
    name = f"{OWN}.{pictures.kind_of(image)}"
    with_members(path, {posixpath.join(folder, name): image, member: with_own_cover(opf, name, media).encode("utf-8")})


def binary(name: str, image: bytes) -> bytes:
    return b'<binary id="%s" content-type="%s">%s</binary>' % (name.encode(), pictures.media_type(image).encode(), base64.b64encode(image))


def binary_named(name: str) -> re.Pattern:
    return re.compile(rb"""<binary\b[^>]*\bid=["']%s["'][^>]*>.*?</binary\s*>""" % re.escape(name.encode()), re.S)


def held_name(info: bytes) -> str:
    page = COVER_PAGE.search(info)
    image = COVER_IMAGE.search(page.group(0)) if page else None
    return image.group(1).decode("ascii", "replace") if image else ""


def own_page() -> bytes:
    return b'<coverpage><image xmlns:kc="%s" kc:href="#%s"/></coverpage>' % (XLINK.encode(), OWN.encode())


def with_page(info: bytes) -> bytes:
    bare = COVER_PAGE.sub(b"", info)
    lang = LANG.search(bare)
    at = lang.start() if lang else len(bare)
    return bare[:at] + own_page() + bare[at:]


def with_binary(data: bytes, image: bytes) -> bytes:
    end = BOOK_END.search(data)
    if end is None:
        raise ValueError("an fb2 without its end")
    return data[: end.start()] + binary(OWN, image) + b"\n" + data[end.start() :]


def fb2_with_cover(data: bytes, image: bytes) -> bytes:
    info = TITLE_INFO.search(data)
    if info is None:
        raise ValueError("no title-info in fb2")
    name = held_name(info.group(1))
    if name and binary_named(name).search(data):
        return binary_named(name).sub(lambda _: binary(name, image), data, count=1)
    paged = data[: info.start(1)] + with_page(info.group(1)) + data[info.end(1) :]
    return with_binary(binary_named(OWN).sub(b"", paged), image)


def write_fb2_cover(path: Path, image: bytes) -> None:
    data = path.read_bytes()
    fb2_encoding(data)
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=".cover-", suffix=path.suffix)
    with os.fdopen(handle, "wb") as out:
        out.write(fb2_with_cover(data, image))
    os.replace(temp, path)


WRITERS = {"epub": write_epub_cover, "fb2": write_fb2_cover}


def takes_a_cover(path: Path) -> bool:
    return book_format(path) in WRITERS


def write_cover(path: Path, image: bytes) -> None:
    if not pictures.is_cover_kind(image):
        raise ValueError("not a jpeg or png picture")
    WRITERS[book_format(path)](path, image)
