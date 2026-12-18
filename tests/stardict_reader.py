import struct
from pathlib import Path


def records(raw: bytes, tail: int) -> list:
    found, at = [], 0
    while at < len(raw):
        end = raw.index(b"\0", at)
        found.append((raw[at:end].decode("utf-8"), raw[end + 1 : end + 1 + tail]))
        at = end + 1 + tail
    return found


def headwords(folder: Path, name: str) -> list:
    return [word for word, _ in records((folder / f"{name}.idx").read_bytes(), 8)]


def lookup(folder: Path, name: str) -> dict:
    body = (folder / f"{name}.dict").read_bytes()
    spans = [(word, struct.unpack(">II", tail)) for word, tail in records((folder / f"{name}.idx").read_bytes(), 8)]
    found = {word: body[offset : offset + size].decode("utf-8") for word, (offset, size) in spans}
    synonyms = folder / f"{name}.syn"
    for word, tail in records(synonyms.read_bytes() if synonyms.exists() else b"", 4):
        found[word] = found[spans[struct.unpack(">I", tail)[0]][0]]
    return found


def info(folder: Path, name: str) -> dict:
    lines = (folder / f"{name}.ifo").read_text(encoding="utf-8").splitlines()[1:]
    return dict(line.split("=", 1) for line in lines)
