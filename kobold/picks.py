from __future__ import annotations

import re
import sys
from pathlib import Path

from hoard import api

from kobold import KIND

FILE = "atlas.pick"
LENGTH = 10
SEARCH = "+picked"
ID = re.compile(rf"\b[0-9a-f]{{{LENGTH},}}\b")


# only what can be the start of an id is kept: the rest of a link is anyone's words
def read(sent: str) -> tuple:
    return tuple(found[:LENGTH] for found in ID.findall(sent.lower()))


def file_in(ctx) -> Path:
    return Path(api.settings(KIND, ctx).data) / FILE


def keep(sent: str, ctx=None) -> None:
    file_in(ctx).parent.mkdir(parents=True, exist_ok=True)
    file_in(ctx).write_text(" ".join(read(sent)), encoding="utf-8")


def ids(ctx=None) -> frozenset:
    try:
        return frozenset(read(file_in(ctx).read_text(encoding="utf-8")))
    except OSError:
        return frozenset()


def is_picked(found, among: frozenset) -> bool:
    return found.entity.id[:LENGTH] in among


# the atlas can only follow a link: the link runs this, which keeps the books and prints the search the window opens with
def main(argv: list) -> None:
    keep(argv[0] if argv else "", api.context(KIND, None))
    sys.stdout.write(SEARCH)


if __name__ == "__main__":
    main(sys.argv[1:])
