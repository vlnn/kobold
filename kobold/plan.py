from __future__ import annotations

import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from kobold.folders import genre_from_folder
from kobold.lint import all_folders
from kobold.model import Finding, Operation, Placed
from kobold.naming import Shelves, destination, shelves
from kobold.places import NOOK
from kobold.shelf import series_key

FORMAT_RANK = ("epub", "fb2", "mobi", "azw3", "azw", "pdf", "djvu")
DUPS = "_dups"
EXECUTABLE = {"move", "trash", "dups"}
GenreOf = Callable[[Placed], str]


def format_rank(fmt: str) -> int:
    return FORMAT_RANK.index(fmt) if fmt in FORMAT_RANK else len(FORMAT_RANK)


def year_of(row: Placed) -> int:
    return int(row.year) if row.year.isdigit() else 0


def in_unclassified_folder(row: Placed) -> bool:
    return not genre_from_folder(row.folder)


def preference(indexed: tuple[int, Placed]) -> tuple:
    position, row = indexed
    return (row.partial, row.place != NOOK, in_unclassified_folder(row), format_rank(row.format), -year_of(row), -row.size, position)


def prefer(rows: list[Placed]) -> Placed:
    return min(enumerate(rows), key=preference)[1]


def aside(kind: str, row: Placed, reason: str) -> Operation:
    return Operation(kind, row.rel_path, "", reason)


def losers(finding: Finding, by_path: dict[str, Placed]) -> list[Placed]:
    group = [by_path[p] for p in finding.rel_paths if p in by_path]
    winner = prefer(group)
    return [r for r in group if r is not winner]


def set_aside_duplicates(findings: list[Finding], by_path: dict[str, Placed]) -> list[Operation]:
    ops = []
    for finding in findings:
        if finding.rule == "exact_duplicate":
            ops += [aside("trash", r, "identical copy") for r in losers(finding, by_path)]
        if finding.rule == "title_duplicate":
            ops += [aside("dups", r, finding.detail) for r in losers(finding, by_path)]
    return ops


def move_reason(src: str, dst: str) -> str:
    same_folder = Path(src).parent == Path(dst).parent
    same_name = Path(src).name == Path(dst).name
    return "rename" if same_folder else "relocate" if same_name else "relocate + rename"


@dataclass(frozen=True)
class Shape:
    layout: Shelves
    series_counts: Counter


def shape_of(rows: list[Placed], folders: frozenset[str] = frozenset()) -> Shape:
    counts = Counter(series_key(r.series) for r in rows if r.series and not r.partial)
    return Shape(shelves(all_folders(r for r in rows if r.place != NOOK) | folders), counts)


def in_vault(row: Placed) -> bool:
    return row.place == "vault"


def wants_home(row: Placed, genre_of: GenreOf) -> bool:
    return in_vault(row) and not row.partial and bool(row.authors) and bool(genre_of(row))


def home_of(row: Placed, genre_of: GenreOf, shape: Shape) -> str:
    return destination(row, genre_of(row), shape.layout, shape.series_counts[series_key(row.series)])


def folded(path: str) -> str:
    return unicodedata.normalize("NFC", path).casefold()


def leading_paths(folder: str) -> list[str]:
    parts = folder.split("/")
    return ["/".join(parts[:depth]) for depth in range(1, len(parts) + 1)]


def named_in(folders: Counter) -> dict[str, Counter]:
    used: dict[str, Counter] = defaultdict(Counter)
    for folder, books in folders.items():
        for path in leading_paths(folder):
            used[folded(path)][path.rsplit("/", 1)[-1]] += books
    return used


def agreed(wanted: Counter, stands: Counter) -> str:
    votes = wanted + stands
    return min(votes, key=lambda name: (-votes[name], name not in stands, name.isupper(), name))


def spelling_of(wanted: Counter, standing: Counter) -> dict[str, str]:
    asked, stands = named_in(wanted), named_in(standing)
    return {path: agreed(asked[path], stands[path]) for path in asked}


def in_agreed_spelling(folder: str, spelling: dict[str, str]) -> str:
    return "/".join(spelling[folded(path)] for path in leading_paths(folder))


def in_one_spelling(homes: dict[str, str], standing: Counter | None = None) -> dict[str, str]:
    split = {src: dst.rpartition("/") for src, dst in homes.items()}
    spelling = spelling_of(Counter(folder for folder, _, _ in split.values()), standing or Counter())
    return {src: f"{in_agreed_spelling(folder, spelling)}/{name}" for src, (folder, _, name) in split.items()}


def spelled_as_it_stands(home: str, standing: Counter) -> str:
    return in_one_spelling({home: home}, standing)[home]


def desired(
    rows: list[Placed], genre_of: GenreOf, folders: frozenset[str] = frozenset(), standing: Counter | None = None
) -> dict[str, str]:
    shape = shape_of(rows, folders)
    return in_one_spelling({r.rel_path: home_of(r, genre_of, shape) for r in rows if wants_home(r, genre_of)}, standing)


def relocations(
    rows: list[Placed], genre_of: GenreOf, settled: set[str], folders: frozenset[str] = frozenset(), standing: Counter | None = None
) -> list[Operation]:
    wanted = {src: dst for src, dst in desired(rows, genre_of, folders, standing).items() if src not in settled}
    moving = {src for src, dst in wanted.items() if src != dst}
    occupied = {r.rel_path: r.rel_path for r in rows if r.rel_path not in moving}
    ops = []
    for src in sorted(moving):
        dst = wanted[src]
        if dst in occupied:
            ops.append(Operation("skip", src, dst, f"destination taken by {occupied[dst]}"))
            continue
        occupied[dst] = src
        ops.append(Operation("move", src, dst, move_reason(src, dst)))
    return ops


def plan(
    rows: list[Placed],
    findings: list[Finding],
    genre_of: GenreOf,
    folders: frozenset[str] = frozenset(),
    standing: Counter | None = None,
) -> list[Operation]:
    by_path = {r.rel_path: r for r in rows}
    ops = set_aside_duplicates(findings, by_path)
    settled = {o.src for o in ops}
    return ops + relocations(rows, genre_of, settled, folders=folders, standing=standing)
