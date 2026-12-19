from __future__ import annotations

import struct
import sys
from html.parser import HTMLParser
from pathlib import Path

from kobold import booktext, stardict

BLOCKS = ("p", "dt", "dd", "h1", "h2", "h3", "h4", "h5", "h6", "li", "div")
HEADINGS = ("h2", "h3", "h4", "h5", "h6")
BOLD = ("b", "strong")
TERM_WORDS = 6
TERM_LENGTH = 60
BODY_LENGTH = 700
SHORTEST_BODY = 15
EDGES = " \t\n:—–-.,;"
FURNITURE = ("introduction", "contents", "preface", "foreword", "glossary", "index", "notes", "acknowledgments", "appendix", "chapter")


class Blocks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.found: list = []
        self.kind = ""
        self.text: list = []
        self.lead: list = []
        self.in_lead = False

    def close_block(self) -> None:
        text = " ".join("".join(self.text).split())
        if self.kind and text:
            self.found.append((self.kind, text, " ".join("".join(self.lead).split())))
        self.kind, self.text, self.lead, self.in_lead = "", [], [], False

    def handle_starttag(self, tag, attrs):
        if tag in BLOCKS:
            self.close_block()
            self.kind = tag
        elif tag in BOLD and self.kind and not "".join(self.text).strip():
            self.in_lead = True

    def handle_endtag(self, tag):
        if tag in BLOCKS:
            self.close_block()
        elif tag in BOLD:
            self.in_lead = False

    def handle_data(self, data):
        if self.kind:
            self.text.append(data)
            if self.in_lead:
                self.lead.append(data)


def blocks_of(markup: str) -> list:
    parser = Blocks()
    parser.feed(markup)
    parser.close_block()
    return parser.found


def is_term(text: str) -> bool:
    return 0 < len(text) <= TERM_LENGTH and len(text.split()) <= TERM_WORDS


def shortened(body: str) -> str:
    if len(body) <= BODY_LENGTH:
        return body
    cut = body[:BODY_LENGTH]
    return cut[: cut.rfind(". ") + 1] or cut.rstrip() + "…"


def defined(blocks: list) -> list:
    pairs = zip(blocks, blocks[1:])
    return [
        (term, shortened(body)) for (kind, term, _), (next_kind, body, _) in pairs if kind == "dt" and next_kind == "dd" and is_term(term)
    ]


def led(blocks: list) -> list:
    found = []
    for kind, text, lead in blocks:
        body = text[len(lead) :].strip(EDGES)
        if kind in ("p", "li", "div") and is_term(lead.strip(EDGES)) and len(body) >= SHORTEST_BODY:
            found.append((lead.strip(EDGES), shortened(body)))
    return found


def is_furniture(heading: str) -> bool:
    return heading.lower().split()[0].strip(EDGES) in FURNITURE


def headed(blocks: list) -> list:
    pairs = zip(blocks, blocks[1:])
    return [
        (term.strip(EDGES), shortened(body))
        for (kind, term, _), (next_kind, body, _) in pairs
        if kind in HEADINGS and next_kind == "p" and is_term(term) and not is_furniture(term) and len(body) >= SHORTEST_BODY
    ]


def entries_in(markup: str) -> list:
    blocks = blocks_of(markup)
    return defined(blocks) + led(blocks) or headed(blocks)


def tabbed(text: str) -> list:
    rows = (line.split("\t", 1) for line in text.splitlines() if "\t" in line)
    return [(term.strip(), body.strip()) for term, body in rows if term.strip() and body.strip()]


def from_dictionary(path: Path) -> list:
    try:
        return [(word, text) for word, text in stardict.read_dictionary(path) if word and text]
    except (OSError, ValueError, struct.error) as error:
        print(f"dictionary: {path.name}: {error}", file=sys.stderr)
        return []


def entries_of(path: Path) -> list:
    if path.suffix.lower() == stardict.IFO:
        return from_dictionary(path)
    if path.suffix.lower() in (".tsv", ".txt"):
        return tabbed(path.read_text(encoding="utf-8"))
    found: dict = {}
    for document in booktext.documents(path):
        for term, body in entries_in(document):
            found.setdefault(term, body)
    return list(found.items())
