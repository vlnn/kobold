from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

VERSION = "2.4.2"
PLAIN = "m"


@dataclass(frozen=True)
class Article:
    headword: str
    text: str
    synonyms: tuple = ()


def ascii_lowered(raw: bytes) -> bytes:
    return bytes(byte + 32 if 65 <= byte <= 90 else byte for byte in raw)


def stardict_order(word: str) -> tuple:
    raw = word.encode("utf-8")
    return ascii_lowered(raw), raw


def in_order(articles) -> list:
    return sorted(articles, key=lambda article: stardict_order(article.headword))


def definitions(ordered: list) -> bytes:
    return b"".join(article.text.encode("utf-8") for article in ordered)


def index_record(word: str, offset: int, size: int) -> bytes:
    return word.encode("utf-8") + b"\0" + struct.pack(">II", offset, size)


def index(ordered: list) -> bytes:
    records, offset = [], 0
    for article in ordered:
        size = len(article.text.encode("utf-8"))
        records.append(index_record(article.headword, offset, size))
        offset += size
    return b"".join(records)


def synonym_pairs(ordered: list) -> list:
    headwords = {article.headword for article in ordered}
    pairs = {(synonym, position) for position, article in enumerate(ordered) for synonym in article.synonyms if synonym not in headwords}
    return sorted(pairs, key=lambda pair: (stardict_order(pair[0]), pair[1]))


def synonyms(pairs: list) -> bytes:
    return b"".join(word.encode("utf-8") + b"\0" + struct.pack(">I", position) for word, position in pairs)


def info(title: str, words: int, synonym_count: int, index_size: int) -> str:
    counted = [f"synwordcount={synonym_count}"] if synonym_count else []
    lines = [
        "StarDict's dict ifo file",
        f"version={VERSION}",
        f"bookname={title}",
        f"wordcount={words}",
        *counted,
        f"idxfilesize={index_size}",
        f"sametypesequence={PLAIN}",
    ]
    return "\n".join(lines) + "\n"


def write_dictionary(articles, folder: Path, name: str, title: str) -> Path:
    ordered = in_order(articles)
    pairs = synonym_pairs(ordered)
    index_bytes = index(ordered)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.dict").write_bytes(definitions(ordered))
    (folder / f"{name}.idx").write_bytes(index_bytes)
    if pairs:
        (folder / f"{name}.syn").write_bytes(synonyms(pairs))
    ifo = folder / f"{name}.ifo"
    ifo.write_text(info(title, len(ordered), len(pairs), len(index_bytes)), encoding="utf-8")
    return ifo
