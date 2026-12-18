from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from hoard.items import Head, Item

from kobold import coverlookup, covers, pictures

SET = "set_cover"
FOUND = "found.json"
FOLDER = "KOBOLD_COVERS"
MOST_OWN = 12
MOST_PRINTED = 12
WORKS_OPENED = 2
AT_ONCE = 8
NOTHING = Head(
    "none", "No covers found", "Open Library and Wikipedia have none under this title · pictures in the covers folder are offered too"
)


def is_usable(picture: bytes) -> bool:
    return pictures.is_cover_kind(picture) and pictures.size_of(picture) is not None


def measured(picture: bytes) -> str:
    width, height = pictures.size_of(picture)
    return f"{width}×{height}"


def saved(picture: bytes, folder: Path, number: int) -> str:
    path = folder / f"{number}.{pictures.kind_of(picture)}"
    path.write_bytes(picture)
    return str(path)


def described(candidate: coverlookup.Candidate, picture: bytes) -> str:
    return " · ".join(part for part in (candidate.title, candidate.authors, measured(picture)) if part)


def asked(search, *about) -> list:
    try:
        return search(*about)
    except (OSError, ValueError) as error:
        print(f"cover: {about[0]}: {error!r}", file=sys.stderr)
        return []


def pictured(candidate: coverlookup.Candidate, look: coverlookup.Lookups) -> bytes:
    try:
        return look.picture(candidate.url)
    except (OSError, ValueError):
        return b""


def printed_as(work: coverlookup.Candidate, wanted: tuple, look: coverlookup.Lookups) -> list:
    return asked(look.editions, work.key, wanted)


def expanded(works: list, title: str, authors: str) -> list:
    return (covers.fitting(works, title, authors) or works)[:WORKS_OPENED]


def candidates(title: str, authors: str, wanted: tuple, look: coverlookup.Lookups, pool) -> list:
    works, pages = pool.map(lambda search: asked(search, title, authors), (look.search, look.more))
    editions = pool.map(lambda work: printed_as(work, wanted, look), expanded(works, title, authors))
    printed = [edition for answer in editions for edition in answer]
    return coverlookup.once_each(printed + works)[:MOST_PRINTED] + pages


def safely_looked_up(title: str, authors: str, wanted: tuple, look: coverlookup.Lookups, folder: Path) -> list:
    # the window waits for this, so the sources and then the pictures are fetched side by side
    with ThreadPoolExecutor(AT_ONCE) as pool:
        offered = candidates(title, authors, wanted, look, pool)
        drawn = zip(offered, pool.map(lambda candidate: pictured(candidate, look), offered))
        shown = [(candidate, picture) for candidate, picture in drawn if pictures.is_worth_showing(picture)]
    return [[candidate.source, described(candidate, picture), saved(picture, folder, n)] for n, (candidate, picture) in enumerate(shown)]


def newest(folder: Path) -> list:
    try:
        files = [path for path in folder.iterdir() if path.is_file() and not path.name.startswith(".")]
    except OSError:
        return []
    return sorted(files, key=lambda path: path.stat().st_mtime, reverse=True)


def own(folder: str) -> list:
    if not folder:
        return []
    shown = ((path, path.read_bytes()) for path in newest(Path(os.path.expanduser(folder))))
    sized = ([path.name, f"your picture · {measured(picture)}", str(path)] for path, picture in shown if is_usable(picture))
    return [row for row, _ in zip(sized, range(MOST_OWN))]


def gathered(book: str, title: str, authors: str, wanted: tuple, ctx, look: coverlookup.Lookups) -> list:
    folder = covers.picks_of(book, ctx)
    try:
        return json.loads((folder / FOUND).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        folder.mkdir(parents=True, exist_ok=True)
    offered = safely_looked_up(title, authors, wanted, look, folder)
    (folder / FOUND).write_text(json.dumps(offered, ensure_ascii=False), encoding="utf-8")
    return offered


def rows(book: str, title: str, authors: str, locator: str | None, ctx) -> tuple:
    wanted = coverlookup.preferred(title, covers.language_at(Path(locator)) if locator else "")
    offered = gathered(book, title, authors, wanted, ctx, covers.lookups_for(ctx)) + own(ctx.setting(FOLDER))
    items = tuple(Item(f"cover:{n}", name, note, icon, icon, SET) for n, (name, note, icon) in enumerate(offered))
    return items or (NOTHING,)
